"""Pin all 500 benchmark IDs and freeze natural domains before a five-seed run."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .benchmark_batch import DATASET, REVISION, SPLITS
from .benchmark_pipeline import read, snapshot
from .client import sha256, write_json
from .smoke import first_frame, fit_box, pad_video, probe

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO / "outputs/natural-omni-500x5-v1"
PREVIOUS_ROOT = REPO / "outputs/natural-omni-100-families-v1"
SEEDS = [101, 202, 303, 404, 505]


def select_all(files: list[str]) -> list[dict]:
    groups = {}
    for name in files:
        parts = name.split("/")
        if len(parts) == 4 and parts[0] in SPLITS and parts[3] == "ground_truth.mp4":
            groups.setdefault((parts[0], parts[1]), []).append(parts[2])
    if Counter(split for split, _ in groups) != Counter({split: 50 for split in SPLITS}):
        raise ValueError("Expected 50 original benchmark families in each split")
    result = []
    for (split, task), ids in sorted(groups.items()):
        if sorted(ids) != [f"{n:05d}" for n in range(5)]:
            raise ValueError(f"Missing or duplicate benchmark IDs: {split}/{task}")
        family = re.match(r"[GO]-\d+", task).group()
        for number in sorted(ids):
            prefix = f"{split}/{task}/{number}"
            result.append(
                {
                    "family": family,
                    "sample": number,
                    "task": task,
                    "split": split,
                    "source_prefix": prefix,
                    "files": sorted(f for f in files if f.startswith(prefix + "/")),
                }
            )
    if len(result) != 500 or len({(s["family"], s["sample"]) for s in result}) != 500:
        raise ValueError("Expected exactly 500 distinct benchmark IDs")
    return result


def acquire(root: Path):
    from huggingface_hub import HfApi, hf_hub_download

    root.mkdir(parents=True, exist_ok=True)
    catalog_path = root / "catalog.json"
    if catalog_path.exists():
        catalog = read(catalog_path)
    else:
        info = HfApi().dataset_info(DATASET, revision=REVISION, files_metadata=True)
        if info.sha != REVISION:
            raise ValueError("Unexpected dataset revision")
        catalog = {
            "dataset": DATASET,
            "revision": REVISION,
            "selection_rule": "All original 500 benchmark IDs; retain byte-duplicate inputs.",
            "samples": select_all([f.rfilename for f in info.siblings]),
        }
        write_json(catalog_path, catalog)
    files = sorted({f for s in catalog["samples"] for f in s["files"]})

    def download(name):
        destination = root / "source" / name
        previous = PREVIOUS_ROOT / "source" / name
        if not destination.exists() and previous.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(previous, destination)
        if not destination.exists():
            hf_hub_download(
                DATASET,
                name,
                repo_type="dataset",
                revision=REVISION,
                local_dir=root / "source",
            )
        return {"path": name, "sha256": sha256(destination), "bytes": destination.stat().st_size}

    rows = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for future in as_completed(pool.submit(download, name) for name in files):
            rows.append(future.result())
            if len(rows) % 100 == 0:
                print(f"Sources: {len(rows)}/{len(files)} files", flush=True)
    write_json(root / "source-checksums.json", sorted(rows, key=lambda x: x["path"]))
    print(json.dumps({"samples": 500, "source_files": len(rows)}), flush=True)


def prepare(root: Path, domains: Path, workers: int = 4):
    source_catalog = read(root / "catalog.json")
    catalog = read(domains)
    families = {f["family"]: f for f in catalog["families"]}
    expected = {s["family"] for s in source_catalog["samples"]}
    if len(catalog["families"]) != 100 or set(families) != expected:
        raise ValueError("Natural-domain catalog must cover all 100 families exactly once")
    domain_ids = [f["domain_id"] for f in families.values()]
    if len(set(domain_ids)) != 100:
        raise ValueError("Natural-domain IDs must be unique")
    for family in families.values():
        for field in ("scene", "image_directive", "video_directive", "novelty_rationale"):
            if not family.get(field):
                raise ValueError(f"Missing natural-domain {field}")
        if len(family.get("background_details", [])) < 3:
            raise ValueError("Each natural domain needs three concrete background details")
    frozen = root / "domain-catalog.json"
    if frozen.exists() and sha256(frozen) != sha256(domains):
        raise ValueError("Frozen domain catalog changed; choose a new run root")
    if not frozen.exists():
        shutil.copy2(domains, frozen)

    def one(item):
        family, number = item["family"], item["sample"]
        native = root / "source" / item["source_prefix"] / "ground_truth.mp4"
        directory = root / "inputs" / family / number
        directory.mkdir(parents=True, exist_ok=True)
        stream = probe(native)
        box = fit_box(stream["width"], stream["height"])
        previous = PREVIOUS_ROOT / "inputs" / family / number
        if not (directory / "padded.mp4").exists():
            old_manifest = PREVIOUS_ROOT / "manifest.json"
            old = (
                next(
                    (
                        s
                        for s in read(old_manifest)["samples"]
                        if (s["family"], s["sample"]) == (family, number)
                    ),
                    None,
                )
                if old_manifest.exists()
                else None
            )
            if old and old["source_sha256"] == sha256(native) and previous.exists():
                for name in ("padded.mp4", "first.png", "first-padded.png"):
                    shutil.copy2(previous / name, directory / name)
            else:
                pad_video(native, directory / "padded.mp4", box)
                first_frame(native, directory / "first.png")
                first_frame(directory / "padded.mp4", directory / "first-padded.png")
        shutil.copy2(native.with_name("prompt.txt"), directory / "prompt.txt")
        padded = probe(directory / "padded.mp4")
        if (
            padded["frames"] != stream["frames"]
            or abs(padded["fps"] - stream["fps"]) > 0.0001
            or abs(padded["duration"] - stream["duration"]) > 0.002
        ):
            raise ValueError(f"Source clock changed: {family}/{number}")
        snapshot(directory / "padded.mp4", directory / "qa")
        domain = {
            k: v
            for k, v in families[family].items()
            if k not in {"previous_settings", "reserved_alternatives"}
        }
        return {
            **item,
            "source_sha256": sha256(native),
            "stream": stream,
            "box": box,
            "padded_sha256": sha256(directory / "padded.mp4"),
            "first_sha256": sha256(directory / "first-padded.png"),
            "native_first_sha256": sha256(directory / "first.png"),
            "source_prompt": native.with_name("prompt.txt").read_text(),
            "video_edit_eligible": 0 < stream["duration"] <= 10,
            "source_trimmed": False,
            "source_retimed": False,
            "natural_domain": domain,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        samples = list(pool.map(one, source_catalog["samples"]))
    duplicates = {}
    for item in samples:
        duplicates.setdefault(item["source_sha256"], []).append(
            f"{item['family']}/{item['sample']}"
        )
    manifest = {
        "schema_version": 1,
        "run_id": "natural-omni-500x5-v1",
        "scope": "All 500 original VBVR benchmark IDs, five seeds each: 2500 videos.",
        "dataset": DATASET,
        "revision": REVISION,
        "expected_families": 100,
        "expected_sources": 500,
        "expected_videos": 2500,
        "seeds": SEEDS,
        "seed": 202,
        "image_model": "gemini-3.1-flash-image",
        "video_model": "gemini-omni-1.1-flash",
        "analysis_model": "gemini-3.1-pro-preview",
        "analysis_fps": 8,
        "reservation_ceiling_usd": 9000,
        "reservation_note": "Internal request allowances, not Google billing or a spend cap.",
        "reference_attempt_limit": 3,
        "technical_attempt_limit": 3,
        "domain_catalog_sha256": sha256(frozen),
        "domain_catalog_frozen_before_generation": True,
        "duplicate_source_groups": [v for v in duplicates.values() if len(v) > 1],
        "samples": samples,
    }
    target = root / "manifest.json"
    if target.exists() and read(target) != manifest:
        raise ValueError("Run manifest changed; choose a separate run root")
    write_json(target, manifest)
    from .benchmark_segments import prepare as prepare_segments

    for item in samples:
        if not item["video_edit_eligible"]:
            prepare_segments(root, item["family"], item["sample"])
    seconds = sum(item["stream"]["duration"] for item in samples) * len(SEEDS)
    write_json(
        root / "preflight/coverage.json",
        {
            "families": 100,
            "sources": 500,
            "seeds": SEEDS,
            "videos": 2500,
            "long_sources": sum(not s["video_edit_eligible"] for s in samples),
            "nominal_generated_seconds": seconds,
            "video_output_only_estimate_usd": round(seconds * 5792 * 17.5 / 1_000_000, 2),
            "estimate_excludes": "Inputs, images, reviews, thinking and failed/retried requests.",
            "pricing_source": "https://ai.google.dev/gemini-api/docs/pricing",
        },
    )
    print(json.dumps(read(root / "preflight/coverage.json")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["acquire", "prepare"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument(
        "--domains", type=Path, default=REPO / "docs/natural-omni-500x5-domain-catalog-v1.json"
    )
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.command == "acquire":
        acquire(args.root)
    else:
        prepare(args.root, args.domains, args.workers)


if __name__ == "__main__":
    main()
