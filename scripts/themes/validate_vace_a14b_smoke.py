#!/usr/bin/env python3
"""Run lightweight, family-aware checks on the four-clip VACE A14B smoke.

This is deliberately not a replacement for EvalKit.  It verifies the render contract and
checks the answer-bearing visual primitive for the three families that can be measured
reliably with pixels alone.  G-12 remains a named manual-review item until the paired
CoTracker gate is run; a weak heuristic must never be reported as evidence.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RENDER_ROOT = ROOT / "outputs" / "natural-vace-a14b-smoke"
CONTRACT = {
    "G-12": ("solar_farm", 96),
    "O-15": ("billiards_table", 80),
    "O-17": ("watercolour_paper", 80),
    "O-18": ("aquarium_tank", 70),
}


def read_video(path: Path) -> tuple[np.ndarray, float]:
    """Decode an MP4 as BGR frames and return its reported frame rate."""
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"decoded no frames from {path}")
    return np.stack(frames), fps


def ball_track(frames: np.ndarray) -> np.ndarray:
    """Track the saturated green billiard ball independently in every frame."""
    track: list[np.ndarray] = []
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (35, 135, 90), (90, 255, 255))
        count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)
        candidates: list[tuple[float, int]] = []
        for index in range(1, count):
            _, _, width, height, area = stats[index]
            if 15 <= area <= 3000 and max(width, height) < 90:
                region = labels == index
                score = (
                    float(hsv[..., 1][region].mean())
                    + float(hsv[..., 2][region].mean())
                    + float(area) * 0.02
                )
                candidates.append((score, index))
        if not candidates:
            track.append(np.array([np.nan, np.nan]))
            continue
        track.append(centroids[max(candidates)[1]])
    return np.stack(track)


def validate_o15(directory: Path) -> dict[str, Any]:
    """Compare the detected ball trajectory with the exact Arm C control."""
    reference, _ = read_video(directory / "arm_c.mp4")
    candidate, _ = read_video(directory / "vace_a14b.mp4")
    length = min(len(reference), len(candidate))
    reference_track = ball_track(reference[:length])
    candidate_track = ball_track(candidate[:length])
    ref_height, ref_width = reference.shape[1:3]
    cand_height, cand_width = candidate.shape[1:3]
    reference_track *= np.array([cand_width / ref_width, cand_height / ref_height])
    errors = np.linalg.norm(reference_track - candidate_track, axis=1)
    diagonal = math.hypot(cand_width, cand_height)
    detected = np.isfinite(errors)
    if not detected.all():
        return {
            "status": "fail",
            "reason": f"ball detected in {int(detected.sum())}/{length} paired frames",
        }
    endpoint = float(errors[-1] / diagonal)
    maximum = float(errors.max() / diagonal)
    mean = float(errors.mean() / diagonal)
    passed = endpoint <= 1.0 / 15.0 and maximum <= 2.0 / 15.0
    return {
        "status": "pass" if passed else "fail",
        "instrument": "HSV connected-component ball tracker",
        "paired_frames": length,
        "endpoint_error_fraction_of_diagonal": round(endpoint, 5),
        "mean_path_error_fraction_of_diagonal": round(mean, 5),
        "max_path_error_fraction_of_diagonal": round(maximum, 5),
        "thresholds": {"endpoint": round(1.0 / 15.0, 5), "max_path": round(2.0 / 15.0, 5)},
    }


def hue_degrees(rgb: np.ndarray) -> float:
    """Return HSV hue in degrees for an RGB triplet."""
    return colorsys.rgb_to_hsv(*(rgb.astype(float) / 255.0))[0] * 360.0


def validate_o17(directory: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Measure the final mixed-pigment hue at the manifest projection."""
    frames, _ = read_video(directory / "vace_a14b.mp4")
    final_rgb = cv2.cvtColor(frames[-1], cv2.COLOR_BGR2RGB)
    height, width = final_rgb.shape[:2]
    render_width, render_height = manifest["renderer"]["resolution"]
    x, y = manifest["key_points_pixels"]["mixed_region_center"]
    x = int(round(x * width / render_width))
    y = int(round(y * height / render_height))
    radius = 8
    measured = final_rgb[y - radius : y + radius + 1, x - radius : x + radius + 1]
    measured_rgb = measured.reshape(-1, 3).mean(axis=0)
    expected_rgb = np.asarray(manifest["verification"]["expected_mixture_rgb"], dtype=float)
    hue_error = abs(hue_degrees(measured_rgb) - hue_degrees(expected_rgb))
    hue_error = min(hue_error, 360.0 - hue_error)
    passed = hue_error <= 30.0
    return {
        "status": "pass" if passed else "fail",
        "instrument": "manifest-projected final-frame hue patch",
        "expected_rgb": expected_rgb.astype(int).tolist(),
        "measured_rgb": [round(float(value), 1) for value in measured_rgb],
        "hue_error_degrees": round(float(hue_error), 2),
        "threshold_degrees": 30.0,
    }


def validate_o18(directory: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Fit the final bright ray and compare its angle with the analytic endpoint."""
    frames, _ = read_video(directory / "vace_a14b.mp4")
    gray = cv2.cvtColor(frames[-1], cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    render_width, render_height = manifest["renderer"]["resolution"]
    scale = np.array([width / render_width, height / render_height])
    entry = np.asarray(manifest["key_points_pixels"]["entry_point"], dtype=float) * scale
    endpoint = np.asarray(manifest["key_points_pixels"]["refracted_end"], dtype=float) * scale
    rows = np.arange(int(entry[1] + 8), int(endpoint[1] - 8))
    ray_x: list[int] = []
    ray_y: list[int] = []
    left = max(0, int(entry[0] - 40))
    right = min(width, int(entry[0] + 50))
    for row_index in rows:
        row = gray[row_index, left:right]
        peak = int(np.argmax(row))
        if int(row[peak]) > 130:
            ray_x.append(left + peak)
            ray_y.append(int(row_index))
    coverage = len(ray_y) / len(rows) if len(rows) else 0.0
    if len(ray_y) < 2:
        return {"status": "fail", "reason": "could not fit the refracted ray"}
    slope, _ = np.polyfit(ray_y, ray_x, 1)
    measured_angle = math.degrees(math.atan(float(slope)))
    expected_angle = math.degrees(
        math.atan2(float(endpoint[0] - entry[0]), float(endpoint[1] - entry[1]))
    )
    error = abs(measured_angle - expected_angle)
    passed = error <= 1.0 and coverage >= 0.75
    return {
        "status": "pass" if passed else "fail",
        "instrument": "bright-ray row maxima with linear angle fit",
        "expected_angle_degrees": round(expected_angle, 3),
        "measured_angle_degrees": round(measured_angle, 3),
        "angle_error_degrees": round(error, 3),
        "row_coverage": round(coverage, 3),
        "thresholds": {"angle_error_degrees": 1.0, "row_coverage": 0.75},
    }


def validate_contract(directory: Path, expected_frames: int) -> dict[str, Any]:
    """Verify the output dimensions, rate, and native temporal length."""
    frames, fps = read_video(directory / "vace_a14b.mp4")
    height, width = frames.shape[1:3]
    passed = len(frames) == expected_frames and (width, height) == (512, 512) and fps == 16.0
    return {
        "status": "pass" if passed else "fail",
        "frames": len(frames),
        "expected_frames": expected_frames,
        "resolution": [width, height],
        "fps": fps,
    }


def validate(root: Path) -> dict[str, Any]:
    """Validate every configured smoke item and return the aggregate report."""
    results: list[dict[str, Any]] = []
    for family, (variant, expected_frames) in CONTRACT.items():
        directory = root / family / "00" / "variants" / variant
        manifest = json.loads((directory / "render_manifest.json").read_text())
        if family == "O-15":
            semantic = validate_o15(directory)
        elif family == "O-17":
            semantic = validate_o17(directory, manifest)
        elif family == "O-18":
            semantic = validate_o18(directory, manifest)
        else:
            semantic = {
                "status": "manual_review",
                "reason": (
                    "The cart changes texture and apparent size; run paired CoTracker "
                    "before certification."
                ),
                "observation": (
                    "Route and endpoint are visible, but the moving cart develops a "
                    "black/white identity smear."
                ),
            }
        results.append(
            {
                "family": family,
                "variant": variant,
                "contract": validate_contract(directory, expected_frames),
                "semantic_gate": semantic,
            }
        )
    contracts_passed = sum(item["contract"]["status"] == "pass" for item in results)
    measured = [item for item in results if item["semantic_gate"]["status"] in {"pass", "fail"}]
    semantic_passed = sum(item["semantic_gate"]["status"] == "pass" for item in measured)
    return {
        "scope": "render-contract and answer-bearing primitive smoke; not EvalKit reasoning",
        "summary": {
            "contracts_passed": contracts_passed,
            "contracts_total": len(results),
            "semantic_gates_passed": semantic_passed,
            "semantic_gates_measured": len(measured),
            "manual_review": len(results) - len(measured),
        },
        "items": results,
    }


def main() -> None:
    """Parse arguments, run validation, and write JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_RENDER_ROOT)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    output = args.output or args.root / "smoke_validation.json"
    report = validate(args.root)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2))
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
