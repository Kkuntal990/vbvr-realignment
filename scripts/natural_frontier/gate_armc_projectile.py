#!/usr/bin/env python3
"""Gate an Arm C-conditioned projectile clip against its deterministic timeline.

This gate is deliberately task-region based.  It verifies the moving projectile,
fixed guide geometry, and task colours.  Background temporal variation is reported
only as a diagnostic because later natural scenes may legitimately contain people,
vehicles, foliage, or other coherent ambient motion.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

THRESHOLDS = {
    "track_coverage_min": 1.0,
    "trajectory_median_error_px_max": 3.0,
    "trajectory_p95_error_px_max": 6.0,
    "endpoint_error_px_max": 4.0,
    "projectile_radius_cv_max": 0.12,
    "colour_rgb_error_max": 35.0,
    "fixed_guide_iou_min": 0.75,
    "fixed_guide_area_cv_max": 0.10,
}


def read_video(path: Path) -> list[np.ndarray]:
    """Decode a complete BGR video."""
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {path}")
    return frames


def task_masks(frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return saturated red-projectile and blue-guide masks."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    red = (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 70) & ((hsv[:, :, 0] < 12) | (hsv[:, :, 0] > 165))
    blue = (hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 130) & (hsv[:, :, 1] > 80) & (hsv[:, :, 2] > 50)
    return red, blue


def largest_component(
    mask: np.ndarray, min_area: int = 100
) -> tuple[np.ndarray, np.ndarray] | None:
    """Return the centroid and pixels of the largest sufficiently large component."""
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    candidates = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= min_area]
    if not candidates:
        return None
    selected = max(candidates, key=lambda index: stats[index, cv2.CC_STAT_AREA])
    return centroids[selected], labels == selected


def coefficient_of_variation(values: np.ndarray) -> float:
    """Return standard deviation divided by mean, or infinity for zero mean."""
    mean = float(values.mean())
    return float(values.std() / mean) if mean > 1e-9 else math.inf


def evaluate(candidate: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Measure one candidate and return an auditable verdict."""
    frames = read_video(candidate)
    expected = np.asarray(manifest["geometry"]["output_positions_xy"], dtype=np.float64)
    if len(frames) != len(expected):
        raise ValueError(f"candidate has {len(frames)} frames; expected {len(expected)}")

    centers: list[np.ndarray] = []
    radii: list[float] = []
    red_colours: list[np.ndarray] = []
    blue_colours: list[np.ndarray] = []
    blue_masks: list[np.ndarray] = []
    rgb_frames: list[np.ndarray] = []
    for frame in frames:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        red, blue = task_masks(frame)
        component = largest_component(red)
        if component is not None:
            centroid, pixels = component
            centers.append(centroid)
            radii.append(math.sqrt(float(pixels.sum()) / math.pi))
            red_colours.append(np.median(rgb[pixels], axis=0))
        blue_masks.append(blue)
        blue_colours.append(np.median(rgb[blue], axis=0))
        rgb_frames.append(rgb)

    coverage = len(centers) / len(frames)
    if coverage == 1.0:
        errors = np.linalg.norm(np.asarray(centers) - expected, axis=1)
        median_error = float(np.median(errors))
        p95_error = float(np.percentile(errors, 95))
        endpoint_error = float(errors[-1])
    else:
        median_error = p95_error = endpoint_error = math.inf

    guide_reference = blue_masks[0]
    guide_ious = [
        float(np.logical_and(mask, guide_reference).sum())
        / max(1.0, float(np.logical_or(mask, guide_reference).sum()))
        for mask in blue_masks
    ]
    guide_areas = np.asarray([mask.sum() for mask in blue_masks], dtype=np.float64)
    ball_target = np.asarray(manifest["colour_targets"]["ball"]["median_rgb"])
    guide_target = np.asarray(manifest["colour_targets"]["guides"]["median_rgb"])
    ball_colour_error = float(
        np.median(np.linalg.norm(np.asarray(red_colours) - ball_target, axis=1))
    )
    guide_colour_error = float(
        np.median(np.linalg.norm(np.asarray(blue_colours) - guide_target, axis=1))
    )

    # Report non-task temporal activity, but never make it a global rejection rule.
    task_union = np.logical_or.reduce(
        [np.logical_or(*task_masks(frame)) for frame in frames]
    ).astype(np.uint8)
    task_union = cv2.dilate(task_union, np.ones((41, 41), np.uint8)).astype(bool)
    background = ~task_union
    background_mad = [
        float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean(axis=2)[background].mean())
        for a, b in zip(rgb_frames, rgb_frames[1:])
    ]

    measurements = {
        "frames": len(frames),
        "projectile_track_coverage": coverage,
        "trajectory_median_error_px": median_error,
        "trajectory_p95_error_px": p95_error,
        "endpoint_error_px": endpoint_error,
        "projectile_radius_cv": coefficient_of_variation(np.asarray(radii)),
        "ball_colour_median_rgb_error": ball_colour_error,
        "guide_colour_median_rgb_error": guide_colour_error,
        "fixed_guide_iou_to_first_median": float(np.median(guide_ious)),
        "fixed_guide_iou_to_first_min": float(np.min(guide_ious)),
        "fixed_guide_area_cv": coefficient_of_variation(guide_areas),
        "background_consecutive_mad_median_diagnostic": float(np.median(background_mad)),
        "background_consecutive_mad_p95_diagnostic": float(np.percentile(background_mad, 95)),
    }
    checks = {
        "projectile_persists": coverage >= THRESHOLDS["track_coverage_min"],
        "trajectory_median": median_error <= THRESHOLDS["trajectory_median_error_px_max"],
        "trajectory_p95": p95_error <= THRESHOLDS["trajectory_p95_error_px_max"],
        "endpoint": endpoint_error <= THRESHOLDS["endpoint_error_px_max"],
        "projectile_scale": measurements["projectile_radius_cv"]
        <= THRESHOLDS["projectile_radius_cv_max"],
        "ball_colour": ball_colour_error <= THRESHOLDS["colour_rgb_error_max"],
        "guide_colour": guide_colour_error <= THRESHOLDS["colour_rgb_error_max"],
        "fixed_guide_overlap": measurements["fixed_guide_iou_to_first_min"]
        >= THRESHOLDS["fixed_guide_iou_min"],
        "fixed_guide_area": measurements["fixed_guide_area_cv"]
        <= THRESHOLDS["fixed_guide_area_cv_max"],
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "schema": "armc-projectile-gate/v1",
        "candidate": str(candidate),
        "status": "ACCEPT" if not failed else "REJECT",
        "failed_checks": failed,
        "thresholds": THRESHOLDS,
        "checks": checks,
        "measurements": {
            key: round(value, 5) if isinstance(value, float) else value
            for key, value in measurements.items()
        },
        "background_policy": "diagnostic_only; coherent ambient motion is permitted",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.candidate, json.loads(args.manifest.read_text()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
