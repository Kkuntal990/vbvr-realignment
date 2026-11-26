"""Measure the two sample-00001 source clips used by the design previews."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np


def decode(path: Path) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise ValueError(f"No decoded frames: {path}")
    return frames, fps


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench-root", type=Path, required=True)
    parser.add_argument("--recovery-plugin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.bench_root.resolve() / "In-Domain_50"
    route = root / "O-32_rolling_ball_data-generator/00001/ground_truth.mp4"
    chain = root / "O-24_domino_chain_gap_analysis_data-generator/00001/ground_truth.mp4"
    frames, fps = decode(route)
    centers = []
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = (
            ((hsv[:, :, 0] < 12) | (hsv[:, :, 0] > 172))
            & (hsv[:, :, 1] > 140)
            & (hsv[:, :, 2] > 90)
        ).astype(np.uint8)
        count, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
        if count < 2:
            raise ValueError("No red subject found")
        centers.append(centroids[1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])].tolist())
    b, g, r = cv2.split(frames[0].astype(np.int16))
    mask = ((b > 150) & (b > r + 60) & (b > g + 40)).astype(np.uint8)
    count, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
    markers = sorted(
        [centroids[i].tolist() for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] > 10]
    )
    data = {
        "O-32": {
            "sample": "00001",
            "fps": fps,
            "frames": len(frames),
            "xy_px": centers,
            "markers_px": markers,
            "source": str(route),
        }
    }
    frames, fps = decode(chain)
    spec = importlib.util.spec_from_file_location("design_recovery", args.recovery_plugin)
    if spec is None or spec.loader is None:
        raise ValueError("Cannot load the existing domino recovery plugin")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    result = module.domino_chain([cv2.cvtColor(f, cv2.COLOR_BGR2RGB) for f in frames])
    objects = {}
    for track in result.tracks:
        index = track.extra["domino"]
        obj = objects.setdefault(
            index,
            {
                "index": index,
                "size_px": list(track.size_px),
                "pivot_px": track.extra["pivot_edge"],
                "angles": [0.0] * len(frames),
            },
        )
        for entry in track.frames:
            obj["angles"][entry["f"]] = -entry["angle"]
    data["O-24"] = {
        "sample": "00001",
        "fps": fps,
        "frames": len(frames),
        "source": str(chain),
        "objects": list(objects.values()),
        "diagnostics": result.diagnostics,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2))
    provenance = {
        str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [route, chain, args.recovery_plugin]
    }
    args.out.with_suffix(".provenance.json").write_text(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    main()
