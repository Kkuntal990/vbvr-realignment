#!/usr/bin/env python3
"""Fail-closed motion-fidelity gate for the dense-control VACE smoke.

This gate is intentionally about transfer fidelity, not generic video aesthetics. It
checks that the natural video follows the source-derived layout, retains its verified
first frame, keeps the camera/background stable, and reaches the source stop state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_INDICES = np.linspace(0, 80, 21).round().astype(int).tolist()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "outputs/dense-motion-vace-smoke")
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_video(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    return frames


def global_ssim(left: np.ndarray, right: np.ndarray) -> float:
    a = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY).astype(np.float32)
    b = cv2.cvtColor(right, cv2.COLOR_BGR2GRAY).astype(np.float32)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma = cv2.GaussianBlur(a, (11, 11), 1.5)
    mb = cv2.GaussianBlur(b, (11, 11), 1.5)
    va = cv2.GaussianBlur(a * a, (11, 11), 1.5) - ma * ma
    vb = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mb * mb
    cov = cv2.GaussianBlur(a * b, (11, 11), 1.5) - ma * mb
    score = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))
    return float(score.mean())


def layout_mask(frame: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) < 128


def expected_centroid(frame: np.ndarray) -> np.ndarray:
    mask = layout_mask(frame)
    ys, xs = np.nonzero(mask)
    if not len(xs):
        raise RuntimeError("empty layout frame")
    return np.array([float(xs.mean()), float(ys.mean())])


def nearest_circle(frame: np.ndarray, expected: np.ndarray) -> np.ndarray | None:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 1.0)
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1,
        minDist=18,
        param1=40,
        param2=8,
        minRadius=7,
        maxRadius=23,
    )
    if circles is None:
        return None
    candidates = circles[0, :, :2]
    distances = np.linalg.norm(candidates - expected.reshape(1, 2), axis=1)
    chosen = int(np.argmin(distances))
    if float(distances[chosen]) > 42.0:
        return None
    return candidates[chosen].astype(float)


def gate_ball(candidate: list[np.ndarray], control: list[np.ndarray]) -> dict[str, Any]:
    errors: list[float] = []
    missing: list[int] = []
    for index in SAMPLE_INDICES:
        expected = expected_centroid(control[index])
        observed = nearest_circle(candidate[index], expected)
        if observed is None:
            missing.append(index)
        else:
            errors.append(float(np.linalg.norm(observed - expected)))
    coverage = len(errors) / len(SAMPLE_INDICES)
    p95 = float(np.percentile(errors, 95)) if errors else math.inf
    maximum = max(errors, default=math.inf)
    passed = coverage >= 0.90 and p95 <= 24.0 and maximum <= 38.0
    return {
        "pass": passed,
        "sampled_frames": len(SAMPLE_INDICES),
        "detected_frames": len(errors),
        "coverage": round(coverage, 4),
        "centroid_error_p95_px": round(p95, 3),
        "centroid_error_max_px": round(maximum, 3),
        "missing_indices": missing,
        "bars": {"coverage_min": 0.90, "p95_px_max": 24.0, "max_px_max": 38.0},
    }


def edge_recall(candidate_frame: np.ndarray, control_frame: np.ndarray) -> float:
    expected = layout_mask(control_frame)
    gray = cv2.cvtColor(candidate_frame, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 45, 135) > 0
    nearby = cv2.dilate(edges.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    return float((nearby & expected).sum() / max(1, expected.sum()))


def gate_dominoes(candidate: list[np.ndarray], control: list[np.ndarray]) -> dict[str, Any]:
    recalls = [edge_recall(candidate[index], control[index]) for index in SAMPLE_INDICES]
    median = float(np.median(recalls))
    p10 = float(np.percentile(recalls, 10))
    endpoint = float(recalls[-1])
    # At radius seven the reviewed natural first frame scores 0.607. These bars allow
    # modest generative edge drift while rejecting changed counts, poses, and gaps.
    passed = median >= 0.50 and p10 >= 0.38 and endpoint >= 0.50
    return {
        "pass": passed,
        "sampled_frames": SAMPLE_INDICES,
        "edge_recall": [round(value, 4) for value in recalls],
        "median_edge_recall": round(median, 4),
        "p10_edge_recall": round(p10, 4),
        "endpoint_edge_recall": round(endpoint, 4),
        "positive_control_first_frame_recall": round(recalls[0], 4),
        "bars": {"median_min": 0.50, "p10_min": 0.38, "endpoint_min": 0.50},
    }


def background_gate(candidate: list[np.ndarray], control: list[np.ndarray]) -> dict[str, Any]:
    union = np.any(np.stack([layout_mask(frame) for frame in control]), axis=0)
    union = cv2.dilate(union.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0
    outside = ~union
    stack = np.stack(candidate).astype(np.float32)
    median = np.median(stack, axis=0)
    per_frame = np.mean(np.abs(stack - median), axis=3)[:, outside]
    temporal_mean = float(per_frame.mean())
    temporal_p95 = float(np.percentile(per_frame, 95))
    passed = temporal_mean <= 5.0 and temporal_p95 <= 16.0
    return {
        "pass": passed,
        "outside_motion_tube_fraction": round(float(outside.mean()), 4),
        "temporal_mean_abs_error": round(temporal_mean, 4),
        "temporal_p95_abs_error": round(temporal_p95, 4),
        "bars": {"mean_max": 5.0, "p95_max": 16.0},
    }


def gate_item(root: Path, item: dict[str, Any]) -> dict[str, Any]:
    family = item["family"]
    input_root = root / "input" / family
    output_root = root / "output" / family
    candidate_path = output_root / "exact_start_81.mp4"
    control_path = input_root / "layout_control_81.mp4"
    start_path = input_root / "natural_start.png"
    missing = [
        str(path) for path in (candidate_path, control_path, start_path) if not path.is_file()
    ]
    if missing:
        return {"family": family, "pass": False, "reason": "missing files", "missing": missing}
    if sha256(control_path) != item["layout_control_sha256"]:
        return {"family": family, "pass": False, "reason": "control provenance mismatch"}

    candidate = read_video(candidate_path)
    control = read_video(control_path)
    start = cv2.imread(str(start_path), cv2.IMREAD_COLOR)
    if len(candidate) != 81 or len(control) != 81 or start is None:
        return {
            "family": family,
            "pass": False,
            "reason": "broken 81-frame contract",
            "candidate_frames": len(candidate),
            "control_frames": len(control),
        }
    first_ssim = global_ssim(candidate[0], start)
    motion = (
        gate_ball(candidate, control) if family == "O-15" else gate_dominoes(candidate, control)
    )
    background = background_gate(candidate, control)
    passed = first_ssim >= 0.97 and motion["pass"] and background["pass"]
    return {
        "family": family,
        "pass": passed,
        "first_frame_ssim": round(first_ssim, 5),
        "first_frame_bar": 0.97,
        "motion": motion,
        "background": background,
    }


def main() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    items = [gate_item(args.root, item) for item in manifest["items"]]
    report = {
        "schema_version": 1,
        "status": "PASS" if all(item["pass"] for item in items) else "FAIL",
        "principle": "natural-domain transfer only: appearance may change; task motion may not",
        "items": items,
    }
    path = args.root / "quality_gate.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["status"] == "PASS" else 2)


if __name__ == "__main__":
    main()
