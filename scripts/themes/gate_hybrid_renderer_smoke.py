#!/usr/bin/env python3
"""Fail-closed semantic gate for exact-G-buffer neural rendering candidates."""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path
from typing import Any

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=("O-15", "O-24"), required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    return parser.parse_args()


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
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
        raise RuntimeError(f"no decodable frames in {path}")
    return frames, fps


def result(
    name: str, value: Any, passed: bool, threshold: str, hard: bool = True
) -> dict[str, Any]:
    return {
        "name": name,
        "value": value,
        "threshold": threshold,
        "hard": hard,
        "pass": bool(passed),
    }


def resize_like(frames: list[np.ndarray], target: np.ndarray) -> list[np.ndarray]:
    height, width = target.shape[:2]
    return [cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA) for frame in frames]


def edge_f1(reference: np.ndarray, candidate: np.ndarray, mask: np.ndarray | None = None) -> float:
    ref = cv2.Canny(cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY), 60, 150) > 0
    cand = cv2.Canny(cv2.cvtColor(candidate, cv2.COLOR_BGR2GRAY), 60, 150) > 0
    if mask is not None:
        ref &= mask
        cand &= mask
    kernel = np.ones((5, 5), dtype=np.uint8)
    ref_near = cv2.dilate(ref.astype(np.uint8), kernel) > 0
    cand_near = cv2.dilate(cand.astype(np.uint8), kernel) > 0
    precision = float(np.sum(cand & ref_near) / max(np.sum(cand), 1))
    recall = float(np.sum(ref & cand_near) / max(np.sum(ref), 1))
    return 2 * precision * recall / max(precision + recall, 1e-8)


def interpolate_polyline(points: list[list[float]], progress: float) -> tuple[float, float]:
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    target = min(max(progress, 0.0), 1.0) * sum(lengths)
    consumed = 0.0
    for start, end, length in zip(points, points[1:], lengths):
        if consumed + length >= target:
            alpha = 0.0 if length == 0 else (target - consumed) / length
            return start[0] + alpha * (end[0] - start[0]), start[1] + alpha * (end[1] - start[1])
        consumed += length
    return tuple(points[-1])


def o15_checks(
    candidate: list[np.ndarray], reference: list[np.ndarray], stage: dict, render: dict
) -> list[dict[str, Any]]:
    height, width = candidate[0].shape[:2]
    source_width, source_height = render["resolution"]
    path = render["verification"]["path"]
    hold = int(render["verification"]["hold_frames"])
    source_count = int(render["frame_count"])
    animation = source_count - hold
    radius_source = 13.2
    radius = max(5.0, radius_source * height / source_height)
    selected = stage["source_frame_indices_zero_based"]
    expected = []
    for source_index in selected:
        progress = min(source_index, animation - 1) / max(animation - 1, 1)
        x, y = interpolate_polyline(path, progress)
        expected.append((x * width / source_width, y * height / source_height))

    cand_stack = np.stack(candidate).astype(np.float32)
    ref_stack = np.stack(reference).astype(np.float32)
    cand_median = np.median(cand_stack, axis=0)
    ref_median = np.median(ref_stack, axis=0)
    yy, xx = np.mgrid[:height, :width]
    errors: list[float] = []
    strength_ratios: list[float] = []
    for index, (cx, cy) in enumerate(expected):
        search = (xx - cx) ** 2 + (yy - cy) ** 2 <= (radius * 2.6) ** 2
        cand_delta = np.mean(np.abs(cand_stack[index] - cand_median), axis=2)
        ref_delta = np.mean(np.abs(ref_stack[index] - ref_median), axis=2)
        cand_response = cv2.GaussianBlur(cand_delta, (0, 0), radius * 0.55)
        masked = np.where(search, cand_response, -1.0)
        py, px = np.unravel_index(int(np.argmax(masked)), masked.shape)
        errors.append(math.hypot(px - cx, py - cy))
        core = (xx - cx) ** 2 + (yy - cy) ** 2 <= (radius * 1.25) ** 2
        cand_strength = float(np.mean(cand_delta[core]))
        ref_strength = float(np.mean(ref_delta[core]))
        strength_ratios.append(cand_strength / max(ref_strength, 1.0))

    path_mask = np.ones((height, width), dtype=np.uint8)
    scaled_path = np.asarray(
        [(x * width / source_width, y * height / source_height) for x, y in path], np.int32
    )
    cv2.polylines(path_mask, [scaled_path], False, 0, thickness=max(12, int(radius * 5)))
    edge_scores = [edge_f1(ref, cand, path_mask > 0) for ref, cand in zip(reference, candidate)]
    endpoint_error = errors[-1]
    return [
        result(
            "trajectory_median_error_px",
            round(float(np.median(errors)), 3),
            np.median(errors) <= radius * 1.15,
            f"<= {radius * 1.15:.2f}",
        ),
        result(
            "trajectory_p90_error_px",
            round(float(np.percentile(errors, 90)), 3),
            np.percentile(errors, 90) <= radius * 1.8,
            f"<= {radius * 1.8:.2f}",
        ),
        result(
            "endpoint_error_px",
            round(endpoint_error, 3),
            endpoint_error <= radius * 1.35,
            f"<= {radius * 1.35:.2f}",
        ),
        result(
            "moving_ball_signal_ratio_median",
            round(float(np.median(strength_ratios)), 3),
            np.median(strength_ratios) >= 0.40,
            ">= 0.40 of deterministic control",
        ),
        result(
            "static_structure_edge_f1_median",
            round(float(np.median(edge_scores)), 4),
            np.median(edge_scores) >= 0.62,
            ">= 0.62",
        ),
    ]


def blue_mask(frame: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (88, 70, 35), (132, 255, 255))
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0


def o24_checks(candidate: list[np.ndarray], reference: list[np.ndarray]) -> list[dict[str, Any]]:
    candidate_masks = [blue_mask(frame) for frame in candidate]
    reference_masks = [blue_mask(frame) for frame in reference]
    ious = []
    coverages = []
    for cand, ref in zip(candidate_masks, reference_masks):
        # A five-pixel tolerance admits edge resampling, not new poses or objects.
        near = cv2.dilate(ref.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        ious.append(float(np.sum(cand & near) / max(np.sum(cand | ref), 1)))
        coverages.append(float(np.sum(cand & near) / max(np.sum(ref), 1)))

    def components(mask: np.ndarray) -> list[tuple[int, int, int, int, int]]:
        count, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
        minimum = max(45, int(mask.size * 0.00012))
        return [
            tuple(int(value) for value in stats[index])
            for index in range(1, count)
            if stats[index, cv2.CC_STAT_AREA] >= minimum
        ]

    first = components(candidate_masks[0])
    final = components(candidate_masks[-1])
    height, width = candidate_masks[0].shape
    first_dominoes = [item for item in first if item[3] > item[2] * 1.45]
    final_standing = [item for item in final if item[3] > item[2] * 1.45 and item[0] > width * 0.32]
    final_fallen = [item for item in final if item[2] > item[3] * 1.35 and item[0] < width * 0.43]
    static_edge_scores = [edge_f1(ref, cand) for ref, cand in zip(reference, candidate)]
    return [
        result(
            "first_frame_standing_domino_count",
            len(first_dominoes),
            7 <= len(first_dominoes) <= 9,
            "7..9 (expected 8)",
        ),
        result(
            "final_static_standing_domino_count",
            len(final_standing),
            5 <= len(final_standing) <= 7,
            "5..7 (expected 6)",
        ),
        result(
            "final_fallen_component_count",
            len(final_fallen),
            1 <= len(final_fallen) <= 2,
            "1..2 (two contacting dominoes may merge)",
        ),
        result(
            "blue_pose_overlap_median",
            round(float(np.median(ious)), 4),
            np.median(ious) >= 0.55,
            ">= 0.55",
        ),
        result(
            "blue_pose_coverage_p10",
            round(float(np.percentile(coverages, 10)), 4),
            np.percentile(coverages, 10) >= 0.62,
            ">= 0.62",
        ),
        result(
            "whole_scene_edge_f1_median",
            round(float(np.median(static_edge_scores)), 4),
            np.median(static_edge_scores) >= 0.62,
            ">= 0.62",
        ),
    ]


def main() -> None:
    args = parse_args()
    family_root = args.root / args.family
    stage_path = family_root / "stage" / "stage_manifest.json"
    render_path = family_root / "render" / "render_manifest.json"
    reference_path = family_root / "stage" / "deterministic_57.mp4"
    stage = json.loads(stage_path.read_text())
    render = json.loads(render_path.read_text())
    candidate_frames, candidate_fps = read_video(args.candidate)
    reference_frames, reference_fps = read_video(reference_path)
    reference_frames = resize_like(reference_frames, candidate_frames[0])
    checks = [
        result("candidate_frame_count", len(candidate_frames), len(candidate_frames) == 57, "57"),
        result("reference_frame_count", len(reference_frames), len(reference_frames) == 57, "57"),
        result(
            "first_and_final_state_included",
            [stage["includes_first_frame"], stage["includes_final_frame"]],
            stage["includes_first_frame"] and stage["includes_final_frame"],
            "[true, true]",
        ),
    ]
    common = min(len(candidate_frames), len(reference_frames))
    candidate_frames = candidate_frames[:common]
    reference_frames = reference_frames[:common]
    if args.family == "O-15":
        checks.extend(o15_checks(candidate_frames, reference_frames, stage, render))
    else:
        checks.extend(o24_checks(candidate_frames, reference_frames))
    passed = all(item["pass"] for item in checks if item["hard"])
    selected = family_root / "selected.mp4"
    selected.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.candidate if passed else reference_path, selected)
    report = {
        "family": args.family,
        "candidate": str(args.candidate),
        "deterministic_reference": str(reference_path),
        "candidate_fps": candidate_fps,
        "reference_fps": reference_fps,
        "hard_gate_pass": passed,
        "selection": "neural_forward" if passed else "deterministic_fallback",
        "checks": checks,
        "policy": "neural rendering may change appearance only; deterministic state wins on any hard failure",
    }
    (family_root / "quality_gate.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
