"""CPU-only pinned weight preparation for the natural checkpoint campaign."""

import argparse
import hashlib
import json
import os
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        size = os.fstat(f.fileno()).st_size
        chunk = 8 * 1024 * 1024
        # Bounded parallel read-ahead hides Ceph round-trip latency; digest bytes
        # strictly in file order. At most eight chunks (64 MiB) are buffered.
        with ThreadPoolExecutor(max_workers=4) as pool:
            pending = deque()
            offset = 0
            while offset < size or pending:
                while offset < size and len(pending) < 8:
                    length = min(chunk, size - offset)
                    pending.append((length, pool.submit(os.pread, f.fileno(), length, offset)))
                    offset += length
                length, future = pending.popleft()
                block = future.result()
                if len(block) != length:
                    raise ValueError(f"Source shortened while hashing: {path.name}")
                h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--arch", choices=["wan", "ltx"], required=True)
    args = p.parse_args()
    root = args.root
    root.mkdir(parents=True, exist_ok=True)
    campaign = json.loads((root / "checkpoint-campaign.json").read_text())
    api = HfApi(token=os.environ.get("HF_TOKEN"))
    cache = Path("/outputs/models")
    plans = [
        (
            "wan",
            "Wan-AI/Wan2.2-I2V-A14B",
            "206a9ee1b7bfaaf8f7e4d81335650533490646a3",
            cache / "Wan2.2-I2V-A14B",
        ),
        (
            "gemma",
            "google/gemma-3-12b-it-qat-q4_0-unquantized",
            "68f7ee4fbd59087436ada77ed2d62f373fdd4482",
            root / "models/gemma-3-12b-it-qat-q4_0-unquantized",
        ),
        (
            "ltx",
            "Lightricks/LTX-2.3",
            "c1521179de480464f366a98a9d9b2acc4cc097b9",
            root / "models/LTX-2.3-dev",
        ),
    ]
    receipt = {
        "models": {},
        "checkpoint_repository": campaign["repository"],
        "checkpoint_revision": campaign["revision"],
        "adapters": [],
    }
    for label, repo, revision, directory in plans:
        if (label == "wan") != (args.arch == "wan"):
            continue
        if label == "gemma":
            # Reuse already available project assets; do not attempt to download
            # gated files using another identity. The cached revision is no longer
            # reachable, so pin actual content and retain that provenance limit.
            directory = cache / "gemma-3-12b-it-qat-q4_0-unquantized"
            files = []
            revisions = set()
            for target in sorted(directory.iterdir()):
                if not target.is_file() or target.suffix not in {
                    ".json",
                    ".safetensors",
                    ".model",
                    ".jinja",
                }:
                    continue
                metadata = directory / ".cache/huggingface/download" / (target.name + ".metadata")
                if not metadata.is_file():
                    raise ValueError(f"Cached Gemma source receipt missing: {target.name}")
                rev, expected, *_ = metadata.read_text().splitlines()
                actual = sha(target)
                if len(expected) == 64:
                    verified = actual == expected
                else:
                    data = target.read_bytes()
                    verified = (
                        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                        == expected
                    )
                if not verified:
                    raise ValueError(
                        f"Cached Gemma content differs from its receipt: {target.name}"
                    )
                revisions.add(rev)
                files.append(
                    {
                        "path": target.name,
                        "sha256": actual,
                        "bytes": target.stat().st_size,
                        "mtime_ns": target.stat().st_mtime_ns,
                    }
                )
                print(
                    json.dumps({"event": "verified_cached_gemma", "file": target.name}), flush=True
                )
            if len([f for f in files if f["path"].endswith(".safetensors")]) != 5:
                raise ValueError("Expected five cached Gemma weight shards")
            receipt["models"][label] = {
                "repository": repo,
                "revision": None,
                "cache_reported_revisions": sorted(revisions),
                "directory": str(directory),
                "source_verification": (
                    "content hashes match cached download receipts; "
                    "remote cached revision unavailable"
                ),
                "files": files,
            }
            continue
        info = api.model_info(repo, revision=revision, files_metadata=True)
        files = []
        for f in info.siblings:
            name = f.rfilename
            if label == "ltx":
                selected = name == "ltx-2.3-22b-dev.safetensors"
            else:
                selected = name.endswith((".safetensors", ".pth", ".json", ".model", ".jinja"))
                selected = selected and not name.startswith(("examples/", "assets/"))
            if not selected:
                continue
            target = directory / name
            if not target.is_file():
                print(json.dumps({"event": "download", "model": label, "file": name}), flush=True)
                hf_hub_download(
                    repo,
                    name,
                    revision=revision,
                    local_dir=directory,
                    token=os.environ.get("HF_TOKEN"),
                )
            actual = sha(target)
            if f.lfs and actual != f.lfs.sha256:
                raise ValueError(f"Pinned weight hash mismatch: {label}/{name}")
            if not f.lfs:
                data = target.read_bytes()
                blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                if blob != f.blob_id:
                    raise ValueError(f"Pinned metadata hash mismatch: {label}/{name}")
            if f.size is not None and target.stat().st_size != f.size:
                raise ValueError(f"Pinned file length mismatch: {label}/{name}")
            files.append(
                {
                    "path": name,
                    "sha256": actual,
                    "bytes": target.stat().st_size,
                    "mtime_ns": target.stat().st_mtime_ns,
                }
            )
            print(json.dumps({"event": "verified", "model": label, "file": name}), flush=True)
        receipt["models"][label] = {
            "repository": repo,
            "revision": revision,
            "directory": str(directory),
            "files": files,
        }
        (root / f"model-identity-{args.arch}.partial.json").write_text(
            json.dumps(receipt, indent=2) + "\n"
        )
    for config in campaign["configurations"]:
        if config["status"] != "available":
            continue
        if config["model"].startswith("Wan") != (args.arch == "wan"):
            continue
        for artifact in config["artifacts"]:
            directory = root / "adapters"
            name = artifact["path"]
            target = Path(
                hf_hub_download(
                    campaign["repository"],
                    name,
                    revision=campaign["revision"],
                    local_dir=directory,
                    token=os.environ.get("HF_TOKEN"),
                )
            )
            if sha(target) != artifact["lfs"]["sha256"]:
                raise ValueError(f"Adapter hash mismatch: {name}")
            receipt["adapters"].append(
                {
                    "path": str(target),
                    "sha256": artifact["lfs"]["sha256"],
                    "bytes": target.stat().st_size,
                    "mtime_ns": target.stat().st_mtime_ns,
                }
            )
            print(json.dumps({"event": "verified_adapter", "file": name}), flush=True)
    (root / f"model-identity-{args.arch}.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"event": "assets_ready", "adapters": len(receipt["adapters"])}), flush=True)


if __name__ == "__main__":
    main()
