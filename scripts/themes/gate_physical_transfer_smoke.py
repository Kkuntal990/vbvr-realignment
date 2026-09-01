#!/usr/bin/env python3
"""Gate deterministic natural-transfer clips for contract, halo, and motion failures."""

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
    parser.add_argument("--root", type=Path, default=Path("outputs/physical-transfer-smoke"))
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


def check(name: str, value: Any, passed: bool, threshold: str) -> dict[str, Any]:
    return {"name": name, "value": value, "threshold": threshold, "pass": bool(passed)}


def o15_checks(frames: list[np.ndarray], plate: np.ndarray, manifest: dict) -> list[dict[str, Any]]:
    verification = manifest["verification"]
    endpoint = verification["expected_endpoint_xy"]
    radius = 13.2
    yy, xx = np.mgrid[: plate.shape[0], : plate.shape[1]]
    distance = np.hypot(xx - endpoint[0], yy - endpoint[1])
    final_delta_signed = frames[-1].astype(np.int16) - plate.astype(np.int16)
    final_delta = np.max(np.abs(final_delta_signed), axis=2)
    core = distance <= radius * 1.1
    annulus = (distance >= radius * 1.35) & (distance <= radius * 2.25)
    # A halo is a bright/coloured annulus. Real contact shadows are negative luminance,
    # so they are deliberately excluded from this measurement.
    positive_colour = (np.max(final_delta_signed, axis=2) > 22) & (
        np.max(frames[-1], axis=2) - np.min(frames[-1], axis=2) > 28
    )
    halo_fraction = float(np.mean(positive_colour[annulus]))

    # The still plate must be preserved everywhere that is not close to the stored path.
    path = verification["path"]
    path_distance = np.full(plate.shape[:2], np.inf, dtype=np.float32)
    for point in path:
        path_distance = np.minimum(path_distance, np.hypot(xx - point[0], yy - point[1]))
    static = path_distance > 42
    static_p99 = float(np.percentile(final_delta[static], 99))
    return [
        check(
            "frame_count",
            len(frames),
            len(frames) == int(manifest["frame_count"]),
            str(manifest["frame_count"]),
        ),
        check(
            "endpoint_contract_px",
            verification["endpoint_error_px"],
            verification["endpoint_error_px"] <= 0.05,
            "<= 0.05",
        ),
        check(
            "final_ball_visible_core_delta",
            round(float(np.mean(final_delta[core])), 3),
            float(np.mean(final_delta[core])) >= 18,
            ">= 18",
        ),
        check(
            "bright_coloured_halo_fraction",
            round(halo_fraction, 6),
            halo_fraction <= 0.08,
            "<= 0.08",
        ),
        # Plate-only CRF12/yuv420p calibration reads p99=8; allow two intensity levels
        # above that null for the moving-object encode rather than rejecting codec noise.
        check(
            "static_plate_p99_delta",
            round(static_p99, 3),
            static_p99 <= 10,
            "<= 10 (plate-only null p99=8)",
        ),
        check(
            "exact_bounce_count", verification["num_bounces"], verification["num_bounces"] == 6, "6"
        ),
    ]


def unwrapped_y(transform_rows: list[dict], index: int) -> np.ndarray:
    values = [row["objects"][index]["rotation_euler"][1] for row in transform_rows]
    return np.abs(np.unwrap(np.asarray(values, dtype=np.float64)))


def o24_checks(frames: list[np.ndarray], plate: np.ndarray, manifest: dict) -> list[dict[str, Any]]:
    verification = manifest["verification"]
    transforms = manifest["rigid_body_transforms"]
    angles = [unwrapped_y(transforms, index) for index in range(2)]
    starts = []
    for values in angles:
        indices = np.flatnonzero(values > math.radians(8))
        starts.append(int(indices[0]) if indices.size else -1)
    final_angles = [float(math.degrees(value[-1])) for value in angles]
    max_steps = [float(np.max(np.abs(np.diff(value)))) for value in angles]
    settle_steps = [float(np.max(np.abs(np.diff(value[-10:])))) for value in angles]
    translations = []
    for object_index in range(2):
        locations = np.asarray(
            [row["objects"][object_index]["location"] for row in transforms], dtype=np.float64
        )
        translations.append(float(np.max(np.linalg.norm(np.diff(locations, axis=0), axis=1))))

    # Dominoes 3-8 come directly from the plate. Their right-side pixels should therefore
    # remain invariant apart from H.264 roundoff; a video model cannot recolour or mutate them.
    static_deltas = []
    for frame in frames:
        static_deltas.append(
            np.abs(frame[:, 380:].astype(np.int16) - frames[0][:, 380:].astype(np.int16))
        )
    static_p99 = float(np.percentile(np.stack(static_deltas), 99))
    return [
        check(
            "frame_count",
            len(frames),
            len(frames) == int(manifest["frame_count"]),
            str(manifest["frame_count"]),
        ),
        check(
            "expected_fallen_set",
            verification["expected_fallen"],
            verification["expected_fallen"] == [1, 2],
            "[1, 2]",
        ),
        check(
            "dynamic_object_count",
            verification["rendered_dynamic_domino_count"],
            verification["rendered_dynamic_domino_count"] == 2,
            "2",
        ),
        check(
            "photographic_static_count",
            verification["photographic_static_domino_count"],
            verification["photographic_static_domino_count"] == 6,
            "6",
        ),
        check(
            "both_dominoes_fall_deg",
            [round(v, 2) for v in final_angles],
            all(v >= 50 for v in final_angles),
            "each >= 50",
        ),
        check(
            "causal_fall_order",
            starts,
            starts[0] >= 0 and starts[1] > starts[0],
            "domino 1 starts before 2",
        ),
        check(
            "max_angular_step_rad",
            [round(v, 4) for v in max_steps],
            max(max_steps) <= 0.55,
            "<= 0.55",
        ),
        check(
            "settled_last_10_step_rad",
            [round(v, 4) for v in settle_steps],
            max(settle_steps) <= 0.08,
            "<= 0.08",
        ),
        check(
            "max_translation_step_world",
            [round(v, 4) for v in translations],
            max(translations) <= 0.40,
            "<= 0.40",
        ),
        check("static_domino_region_p99_delta", round(static_p99, 3), static_p99 <= 8, "<= 8"),
    ]


def main() -> None:
    args = parse_args()
    reports = []
    for family in ("O-15", "O-24"):
        output = args.root / "output" / family
        manifest = json.loads((output / "render_manifest.json").read_text())
        frames, fps = read_video(output / "final.mp4")
        plate = cv2.imread(str(args.root / "input" / family / "clean_plate.png"), cv2.IMREAD_COLOR)
        checks = (
            o15_checks(frames, plate, manifest)
            if family == "O-15"
            else o24_checks(frames, plate, manifest)
        )
        automated = all(item["pass"] for item in checks)
        report = {
            "family": family,
            "automated_status": "PASS" if automated else "REJECT",
            "final_status": "PROVISIONAL_PASS_REQUIRES_HUMAN_REVIEW" if automated else "REJECT",
            "fps": fps,
            "checks": checks,
            "human_review": {
                "required": True,
                "reject_if": [
                    "any visible outline or halo not explainable by a directional cast shadow",
                    "domino interpenetration, hovering, sliding jump, or non-causal fall",
                    "ball identity, colour, size, or six-bounce path changes",
                ],
            },
        }
        (output / "quality_gate.json").write_text(json.dumps(report, indent=2) + "\n")
        reports.append(report)
        print(f"{family}: {report['final_status']}")
    (args.root / "quality_gate_summary.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
