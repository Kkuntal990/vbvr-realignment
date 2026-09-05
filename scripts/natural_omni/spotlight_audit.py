"""Exploratory all-frame color/footprint checks for the specific O-17 smoke fixture.

Requires numpy and opencv-python. Thresholds are diagnostic, not calibrated gates.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from .client import sha256, write_json


def masks(frame):
    blue, green, red = np.moveaxis(frame.astype(np.float32), -1, 0)
    teal = (green > 1.35 * red + 10) & (blue > 1.35 * red + 10) & (green > 40) & (blue > 40)
    warm = (red > 1.35 * green + 10) & (red > 1.35 * blue + 10) & (red > 55)
    return warm, teal


def iou(left, right):
    union = np.count_nonzero(left | right)
    return float(np.count_nonzero(left & right) / union) if union else 1.0


def measurements(warm, teal, time):
    y, x = np.where(teal)
    return {
        "time": time,
        "warm_pixels": int(warm.sum()),
        "teal_pixels": int(teal.sum()),
        "teal_center": [float(x.mean()), float(y.mean())] if len(x) else None,
    }


def read_frames(path):
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError(f"Cannot decode {path}")
        fps = capture.get(cv2.CAP_PROP_FPS)
        expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0:
            raise ValueError(f"Invalid frame rate for {path}")
        index = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame.shape != (720, 1280, 3):
                raise ValueError("Expected the original padded 1280x720 canvas")
            yield index, fps, frame
            index += 1
        if index != expected or not index:
            raise ValueError(f"Incomplete decode for {path}: {index}/{expected}")
    finally:
        capture.release()


def summary(rows, fps):
    return {
        "frames": len(rows),
        "fps": fps,
        "duration_s": len(rows) / fps,
        "first_teal_time": next((r["time"] for r in rows if r["teal_pixels"] > 35), None),
        "first_teal_only_time": next(
            (r["time"] for r in rows if r["teal_pixels"] > 100 and r["warm_pixels"] < 20),
            None,
        ),
        "final": rows[-1],
    }


def audit(source: Path, reference: Path, videos: dict[str, Path]) -> dict:
    source_masks, source_rows = [], []
    for index, source_fps, frame in read_frames(source):
        warm, teal = masks(frame)
        source_masks.append((warm | teal, teal))
        source_rows.append(measurements(warm, teal, index / source_fps))
    source_summary = summary(source_rows, source_fps)
    reference_frame = cv2.imread(str(reference))
    if reference_frame is None or reference_frame.shape != (720, 1280, 3):
        raise ValueError("Reference must match the padded video canvas")
    ref_warm, ref_teal = masks(reference_frame)
    result = {
        "method": {
            "purpose": "Exploratory O-17 color/footprint diagnostics, not semantic certification",
            "source_matching": "Source frame visible at each output timestamp "
            "(floor(t*source_fps)); final source frame after source end",
            "teal_mask": "G and B > 1.35*R+10, G and B > 40",
            "warm_mask": "R > 1.35*G+10, R > 1.35*B+10, R > 55",
            "event_thresholds": "Onset: >35 teal pixels; teal-only: "
            ">100 teal pixels and <20 warm pixels",
            "limitations": "Frame-grid quantization, glow and compression affect masks. "
            "IoU does not establish physical correctness, object identity or realism.",
        },
        "source": {"sha256": sha256(source), **source_summary},
        "reference": {
            "sha256": sha256(reference),
            "initial_foreground_iou_with_source": iou(ref_warm | ref_teal, source_masks[0][0]),
        },
        "videos": {},
    }
    for name, path in videos.items():
        rows, opening = [], {}
        for index, fps, frame in read_frames(path):
            warm, teal = masks(frame)
            time = index / fps
            target = source_masks[min(int(time * source_fps + 1e-6), len(source_masks) - 1)]
            rows.append(
                {
                    **measurements(warm, teal, time),
                    "foreground_iou": iou(warm | teal, target[0]),
                    "teal_iou": iou(teal, target[1]),
                }
            )
            if index == 0:
                opening = {
                    "foreground_iou_with_reference": iou(warm | teal, ref_warm | ref_teal),
                    "central_square_mae_to_reference_0_255": float(
                        np.abs(
                            frame[:, 280:1000].astype(float)
                            - reference_frame[:, 280:1000].astype(float)
                        ).mean()
                    ),
                }
        values = summary(rows, fps)
        values.update(
            sha256=sha256(path),
            opening=opening,
            duration_delta_s=values["duration_s"] - source_summary["duration_s"],
            mean_foreground_iou=float(np.mean([r["foreground_iou"] for r in rows])),
            min_foreground_iou=min(r["foreground_iou"] for r in rows),
            final_area_ratio=rows[-1]["teal_pixels"] / source_rows[-1]["teal_pixels"],
        )
        if rows[-1]["teal_center"] is not None:
            values["final_center_error_px"] = float(
                np.linalg.norm(np.array(rows[-1]["teal_center"]) - source_rows[-1]["teal_center"])
            )
        result["videos"][name] = {"summary": values, "per_frame": rows}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument(
        "--video", nargs=2, action="append", metavar=("NAME", "PATH"), required=True
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_json(
        args.output,
        audit(args.source, args.reference, {name: Path(path) for name, path in args.video}),
    )
    print(f"Audit: {args.output}")
