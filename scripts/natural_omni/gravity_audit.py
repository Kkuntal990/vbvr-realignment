"""Measure the single red body's trajectory; diagnostic, not a semantic pass/fail."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from .client import write_json
from .new_families import DEFAULT_ROOT, load


def track(path: Path, crop: dict | None = None):
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    samples = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if crop:
            frame = frame[
                crop["y"] : crop["y"] + crop["height"],
                crop["x"] : crop["x"] + crop["width"],
            ]
        height, width = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (0, 100, 40), (12, 255, 255)) | cv2.inRange(
            hsv, (170, 100, 40), (180, 255, 255)
        )
        count, _, stats, centers = cv2.connectedComponentsWithStats(mask)
        bodies = []
        for j in range(1, count):
            x, y, w, h, area = [int(v) for v in stats[j]]
            if area < width * height * 0.0001:
                continue
            if not 0.25 < centers[j, 0] / width < 0.75:
                continue
            bodies.append(
                {
                    "center": [float(centers[j, 0] / width), float(centers[j, 1] / height)],
                    "width": w / width,
                    "height": h / height,
                    "area": area,
                    "bottom_clipped": y + h >= height,
                }
            )
        samples.append({"time": len(samples) / fps, "bodies": bodies})
    cap.release()
    return samples


def audit(root: Path, variant: str, attempt: int):
    item = next(i for i in load(root)["families"] if i["family"] == "O-62")
    directory = root / "videos/O-62" / variant / f"attempt-{attempt:02d}"
    source = track(root / "inputs/O-62/source.mp4")
    output = track(directory / "raw.mp4", item["source"]["box"])
    comparisons = []
    for sample in source:
        nearest = min(output, key=lambda s: abs(s["time"] - sample["time"]))
        comparison = {"time": sample["time"], "source": sample, "output": nearest}
        if len(sample["bodies"]) == len(nearest["bodies"]) == 1:
            a, b = sample["bodies"][0], nearest["bodies"][0]
            comparison["center_distance_frame_units"] = (
                sum((x - y) ** 2 for x, y in zip(a["center"], b["center"], strict=True)) ** 0.5
            )
            comparison["width_ratio"] = b["width"] / a["width"]
        comparisons.append(comparison)
    write_json(
        directory / "qa/gravity-tracking.json",
        {
            "method": "HSV red components in expected source content rectangle, at every frame",
            "limitations": "Color heuristic can miss dim bodies or include red scenery; "
            "manual review required.",
            "source": source,
            "output": output,
            "same_clock_comparisons": comparisons,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--variant", required=True)
    parser.add_argument("--attempt", type=int, required=True)
    args = parser.parse_args()
    audit(args.root, args.variant, args.attempt)
