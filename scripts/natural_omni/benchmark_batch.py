"""Google-only, source-pinned natural transfer of two examples in every bench family."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .client import sha256, write_json
from .smoke import first_frame, fit_box, pad_video, probe

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO / "outputs/natural-omni-100-families-v1"
DATASET = "Video-Reason/VBVR-Bench-Data"
REVISION = "006728f928df27191e98c285d3e825298fb1d7cf"
SPLITS = ("In-Domain_50", "Out-of-Domain_50")


def select(files: list[str], source_hashes: dict[str, str] | None = None) -> list[dict]:
    """Select the first two distinct sample IDs in each of exactly 100 families."""
    groups = defaultdict(list)
    for name in files:
        parts = name.split("/")
        if len(parts) == 4 and parts[0] in SPLITS and parts[3] == "ground_truth.mp4":
            groups[tuple(parts[:2])].append(parts[2])
    counts = Counter(split for split, _ in groups)
    if counts != Counter({split: 50 for split in SPLITS}):
        raise ValueError(f"Expected 50 families per split; found {dict(counts)}")
    selected = []
    for (split, task), ids in sorted(groups.items()):
        if len(set(ids)) != 5:
            raise ValueError(f"Expected five distinct source samples: {split}/{task}")
        family = re.match(r"[GO]-\d+", task).group()
        unique_ids = []
        seen_hashes = set()
        for number in sorted(set(ids)):
            video_name = f"{split}/{task}/{number}/ground_truth.mp4"
            fingerprint = source_hashes.get(video_name, video_name) if source_hashes else video_name
            if fingerprint not in seen_hashes:
                unique_ids.append(number)
                seen_hashes.add(fingerprint)
        if len(unique_ids) < 2:
            raise ValueError(f"Fewer than two distinct source videos: {split}/{task}")
        for sample in unique_ids[:2]:
            prefix = f"{split}/{task}/{sample}"
            selected.append(
                {
                    "split": split,
                    "family": family,
                    "task": task,
                    "sample": sample,
                    "source_prefix": prefix,
                    "files": sorted(f for f in files if f.startswith(prefix + "/")),
                }
            )
    if len({(s["family"], s["sample"]) for s in selected}) != 200:
        raise ValueError("Family IDs are not unique across splits")
    return selected


def acquire(root: Path) -> None:
    from huggingface_hub import HfApi, hf_hub_download

    root.mkdir(parents=True, exist_ok=True)
    catalog_path = root / "catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text())
    else:
        info = HfApi().dataset_info(DATASET, revision=REVISION, files_metadata=True)
        files = [x.rfilename for x in info.siblings]
        hashes = {x.rfilename: x.lfs.sha256 if x.lfs else x.blob_id for x in info.siblings}
        selected = select(files, hashes)
        catalog = {
            "dataset": DATASET,
            "revision": info.sha,
            "selection_rule": (
                "Lexicographically first two IDs with distinct source video hashes per "
                "family, independent of output quality."
            ),
            "samples": selected,
        }
        write_json(catalog_path, catalog)
    files = sorted({f for s in catalog["samples"] for f in s["files"]})

    def download(name):
        path = hf_hub_download(
            DATASET, name, repo_type="dataset", revision=REVISION, local_dir=root / "source"
        )
        return {"path": name, "sha256": sha256(Path(path)), "bytes": Path(path).stat().st_size}

    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(download, f) for f in files]
        for future in as_completed(futures):
            results.append(future.result())
            if len(results) % 100 == 0:
                print(f"Downloaded {len(results)}/{len(files)} source files", flush=True)
    write_json(root / "source-checksums.json", sorted(results, key=lambda x: x["path"]))
    print(f"ACQUIRED {len(catalog['samples'])} samples, {len(results)} files", flush=True)


def prepare(root: Path) -> None:
    catalog = json.loads((root / "catalog.json").read_text())
    samples = []
    for item in catalog["samples"]:
        source = root / "source" / item["source_prefix"]
        dest = root / "inputs" / item["family"] / item["sample"]
        dest.mkdir(parents=True, exist_ok=True)
        native = source / "ground_truth.mp4"
        stream = probe(native)
        box = fit_box(stream["width"], stream["height"])
        if not (dest / "padded.mp4").exists():
            pad_video(native, dest / "padded.mp4", box)
            first_frame(dest / "padded.mp4", dest / "first-padded.png")
            first_frame(native, dest / "first.png")
            shutil.copy2(source / "prompt.txt", dest / "prompt.txt")
        padded = probe(dest / "padded.mp4")
        if (
            stream["frames"] != padded["frames"]
            or abs(stream["duration"] - padded["duration"]) > 0.002
            or abs(stream["fps"] - padded["fps"]) > 0.0001
        ):
            raise ValueError(f"Source clock changed: {item['source_prefix']}")
        samples.append(
            {
                **item,
                "source_sha256": sha256(native),
                "stream": stream,
                "box": box,
                "padded_sha256": sha256(dest / "padded.mp4"),
                "first_sha256": sha256(dest / "first-padded.png"),
                "native_first_sha256": sha256(dest / "first.png"),
                "source_prompt": (source / "prompt.txt").read_text(),
                "video_edit_eligible": 0 < stream["duration"] <= 10,
                "source_trimmed": False,
                "source_retimed": False,
            }
        )
    manifest = {
        "scope": (
            "100 benchmark families, two distinct source examples per family, "
            "one natural video per example."
        ),
        "dataset": DATASET,
        "revision": REVISION,
        "image_model": "gemini-3.1-flash-image",
        "video_model": "gemini-omni-1.1-flash",
        "analysis_model": "gemini-3.1-pro-preview",
        "seed": 202,
        "reservation_ceiling_usd": 900,
        "reservation_note": (
            "Internal allowance at .25/text, .50/image, 2/video; not a "
            "provider billing estimate or enforced charge cap."
        ),
        "steps": [
            "Pin two distinct original examples from every one of 100 benchmark families.",
            (
                "Inspect complete abstract videos, first and last frames, and "
                "original prompts to draft per-example mappings and events."
            ),
            (
                "Edit each abstract first frame into a coherent furnished natural "
                "scene with Google image editing."
            ),
            (
                "Review initial geometry and objects; preserve review findings "
                "independently of realism."
            ),
            (
                "Send the full source as VIDEO_0 and natural image as IMAGE_REF_0 "
                "to Google Omni edit mode."
            ),
            (
                "Decode full outputs, inspect intermediate events and actual final"
                " frames, and retain prompts and all attempts per family."
            ),
        ],
        "samples": samples,
    }
    path = root / "manifest.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise ValueError("Prepared manifest changed; use a separate run root")
    write_json(path, manifest)
    print(
        json.dumps(
            {
                "families": len({s["family"] for s in samples}),
                "samples": len(samples),
                "ineligible": [s["source_prefix"] for s in samples if not s["video_edit_eligible"]],
                "durations": dict(Counter(s["stream"]["duration"] for s in samples)),
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["acquire", "prepare"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    globals()[args.command](args.root)


if __name__ == "__main__":
    main()
