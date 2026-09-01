#!/usr/bin/env python3
"""Reject a V-RGBX billiards clip unless its answer-bearing ball actually moves."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise FileNotFoundError(path)
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise ValueError(f"no decoded frames in {path}")
    return frames, fps


def check(name: str, value: Any, passed: bool, threshold: str) -> dict[str, Any]:
    return {"name": name, "value": value, "threshold": threshold, "pass": bool(passed)}


def green_components(frame: np.ndarray, radius: float) -> list[tuple[float, float, int]]:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (32, 82, 48), (96, 255, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    expected_area = math.pi * radius * radius
    minimum = max(12, expected_area * 0.20)
    maximum = expected_area * 6.0
    return [
        (float(centroids[index][0]), float(centroids[index][1]), int(stats[index, 4]))
        for index in range(1, count)
        if minimum <= stats[index, cv2.CC_STAT_AREA] <= maximum
    ]


def main() -> None:
    args = parse_args()
    manifest = json.loads((args.input_dir / "manifest.json").read_text())
    expected = np.asarray(manifest["expected_centres"], dtype=np.float32)
    radius = float(manifest["expected_radius_px"])
    candidate, fps = read_video(args.candidate)
    target, target_fps = read_video(args.input_dir / "target.mp4")
    checks: list[dict[str, Any]] = [
        check(
            "candidate_frame_count",
            len(candidate),
            len(candidate) == len(expected),
            str(len(expected)),
        ),
        check("target_frame_count", len(target), len(target) == len(expected), str(len(expected))),
        check(
            "candidate_resolution",
            list(candidate[0].shape[1::-1]),
            list(candidate[0].shape[1::-1]) == manifest["resolution"],
            str(manifest["resolution"]),
        ),
    ]
    common = min(len(candidate), len(expected))
    observed: list[list[float] | None] = []
    errors: list[float] = []
    detected_indices: list[int] = []
    for index in range(common):
        components = green_components(candidate[index], radius)
        if not components:
            observed.append(None)
            continue
        ex, ey = expected[index]
        x, y, _ = min(components, key=lambda item: math.hypot(item[0] - ex, item[1] - ey))
        observed.append([x, y])
        errors.append(math.hypot(x - ex, y - ey))
        detected_indices.append(index)

    coverage = len(errors) / max(len(expected), 1)
    median_error = float(np.median(errors)) if errors else float("inf")
    p90_error = float(np.percentile(errors, 90)) if errors else float("inf")
    endpoint_error = float("inf")
    if observed and observed[-1] is not None:
        endpoint_error = math.dist(observed[-1], expected[-1])

    observed_points = np.asarray([observed[index] for index in detected_indices], dtype=np.float32)
    observed_extent = (
        float(np.linalg.norm(np.ptp(observed_points, axis=0))) if len(observed_points) >= 2 else 0.0
    )
    expected_extent = float(manifest["expected_path_extent_px"])
    extent_ratio = observed_extent / max(expected_extent, 1e-6)
    checks.extend(
        [
            check("green_ball_detection_coverage", round(coverage, 4), coverage >= 0.80, ">= 0.80"),
            check(
                "trajectory_median_error_px",
                None if not np.isfinite(median_error) else round(median_error, 3),
                median_error <= radius * 2.0,
                f"<= {radius * 2.0:.2f}",
            ),
            check(
                "trajectory_p90_error_px",
                None if not np.isfinite(p90_error) else round(p90_error, 3),
                p90_error <= radius * 3.0,
                f"<= {radius * 3.0:.2f}",
            ),
            check(
                "endpoint_error_px",
                None if not np.isfinite(endpoint_error) else round(endpoint_error, 3),
                endpoint_error <= radius * 2.0,
                f"<= {radius * 2.0:.2f}",
            ),
            check("motion_extent_ratio", round(extent_ratio, 4), extent_ratio >= 0.70, ">= 0.70"),
        ]
    )
    passed = all(item["pass"] for item in checks)
    report = {
        "schema": "vbvr-vrgbx-motion-gate/v1",
        "candidate": str(args.candidate),
        "target": str(args.input_dir / "target.mp4"),
        "candidate_fps": fps,
        "target_fps": target_fps,
        "passed": passed,
        "verdict": "MOTION_PASS" if passed else "MOTION_REJECT",
        "checks": checks,
        "observed_centres": observed,
        "policy": "No expansion until the answer-bearing ball follows the exact timeline.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
