#!/usr/bin/env python3
"""Prepare reference/frozen/early-prefix evaluator controls; no model generation."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

FAMILIES = {"G-131", "O-39", "O-15", "O-58", "O-31"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def truncate(task: tuple[dict, str, str]) -> dict:
    record, root, output = task
    source = Path(root) / record["video"]["path"]
    if sha(source) != record["video"]["sha256"]:
        raise ValueError("reference changed")
    capture = cv2.VideoCapture(str(source))
    fps = capture.get(cv2.CAP_PROP_FPS)
    frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    keep = max(2, math.ceil(frames * 0.35))
    path = Path(output) / f"{record['domain']}-{record['family']}-{record['sample']}.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError("CPU control encoder unavailable")
    try:
        for _ in range(keep):
            ok, frame = capture.read()
            if not ok:
                raise ValueError("incomplete source decode")
            writer.write(frame)
    finally:
        capture.release()
        writer.release()
    return {
        "record_id": record["record_id"],
        "status": "ready",
        "video_path": str(path.resolve()),
        "video_sha256": sha(path),
        "prompt_sha256": record["prompt_sha256"],
        "first_frame_sha256": record["first_frame"]["sha256"],
        "control": "early_prefix_35_percent",
        "control_receipt": {
            "source_sha256": record["video"]["sha256"],
            "frames": keep,
            "source_frames": frames,
            "fps": fps,
            "codec": "MJPG",
            "expected_semantic_label": None,
            "note": "A prefix can already satisfy an endpoint task; human label required.",
        },
        "model_generation_attempted": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path, required=True)
    parser.add_argument("--existing-predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "clips").mkdir()
    tasks, domains = [], {}
    for domain, revision in (("blender", "r1"), ("photoreal", "r15")):
        manifest = json.loads((args.manifests / f"{domain}-{revision}/manifest.json").read_text())
        selected = [r for r in manifest["records"] if r["family"] in FAMILIES]
        assert len(selected) == 25
        keys = {r["record_id"] for r in selected}
        domains[domain] = keys
        for kind in ("self", "frozen"):
            source = args.existing_predictions / f"{domain}-{kind}.jsonl"
            rows = [json.loads(line) for line in source.read_text().splitlines() if line]
            rows = [row for row in rows if row["record_id"] in keys]
            assert len(rows) == 25
            (args.out / f"{domain}-{kind}.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows)
            )
        tasks.extend((r, manifest["source"]["root"], str(args.out / "clips")) for r in selected)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(truncate, tasks))
    for domain, keys in domains.items():
        selected = [row for row in rows if row["record_id"] in keys]
        (args.out / f"{domain}-truncated.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in selected)
        )
    print(
        json.dumps(
            {
                "reference_controls": 50,
                "reused_frozen_controls": 50,
                "new_prefix_controls": len(rows),
                "model_generation_attempted": False,
            }
        )
    )


if __name__ == "__main__":
    main()
