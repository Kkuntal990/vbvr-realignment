#!/usr/bin/env python3
"""Recover the single complete O-62 ball from every native source frame.

Red core registration keeps measured motion, including partially clipped final
frames. The dark outline is construction detail on the same body. Static source
annotations are preserved byte-for-byte in the mask archive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from recover_alignment import read_frames
from recover_rotation import mask_record

VERSION = "o62-whole-ball-v1"


def red_core(frame):
    rgb = frame.astype(np.int16)
    return (
        (rgb[:, :, 0] > 120)
        & (rgb[:, :, 0] - rgb[:, :, 1] > 60)
        & (rgb[:, :, 0] - rgb[:, :, 2] > 60)
    )


def recover(video: Path, expected: Path, output: Path):
    old = json.loads(expected.read_text())
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if old["family"] != "O-62" or old["source_sha256"] != digest:
        raise ValueError("Source identity mismatch")
    frames, fps = read_frames(video)
    h, w = frames[0].shape[:2]
    if (len(frames), fps) != (old["frames"], old["fps"]):
        raise ValueError("Native timing changed")
    core = red_core(frames[0])
    yy, xx = np.nonzero(core)
    cx, cy = (float(xx.min() + xx.max()) / 2, float(yy.min() + yy.max()) / 2)
    y, x = np.indices((h, w))
    rgb = frames[0].astype(np.int16)
    candidate = (
        (abs(x - cx) < 30)
        & (abs(y - cy) < 30)
        & ((np.max(rgb, axis=2) < 100) | (rgb[:, :, 0] - rgb[:, :, 1] > 55))
    )
    _, labels, _, _ = cv2.connectedComponentsWithStats(candidate.astype("uint8"))
    body = labels == labels[round(cy), round(cx)]
    # Fill codec holes without changing the external measured silhouette.
    contours, _ = cv2.findContours(body.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    body = np.zeros((h, w), np.uint8)
    cv2.drawContours(body, contours, -1, 1, cv2.FILLED)
    body = body.astype(bool)
    rows, packed, poses, agreements, clipped_edge_audit = [], [], [], [], []
    seen_absent = False
    identity_rgb = (
        np.median(
            frames[0][cv2.erode(core.astype("uint8"), np.ones((5, 5), np.uint8)).astype(bool)],
            axis=0,
        )
        .round()
        .astype(int)
        .tolist()
    )

    def move(mask, dy):
        return cv2.warpAffine(
            mask.astype("uint8"),
            np.float32([[1, 0, 0], [0, 1, dy]]),
            (w, h),
            flags=cv2.INTER_NEAREST,
        ).astype(bool)

    for f, frame in enumerate(frames):
        observed = red_core(frame)
        oy, ox = np.nonzero(observed)
        if not len(ox):
            seen_absent = True
            packed.append(np.packbits(np.zeros((h, w), bool), axis=-1))
            continue
        if seen_absent:
            raise ValueError("Unexpected reappearance")
        # The source top edge remains visible even when the lower half exits.
        guess = int(oy.min() - yy.min())
        choices = []
        for dy in range(guess - 3, guess + 4):
            shifted = move(core, dy)
            agreement = float((shifted & observed).sum() / max(1, (shifted | observed).sum()))
            choices.append((agreement, dy))
        agreement, dy = max(choices)
        if agreement < 0.94:
            shifted = move(core, dy)
            edge_error = max(
                float(
                    cv2.distanceTransform((~observed).astype("uint8"), cv2.DIST_L2, 5)[
                        shifted
                    ].max()
                ),
                float(
                    cv2.distanceTransform((~shifted).astype("uint8"), cv2.DIST_L2, 5)[
                        observed
                    ].max()
                ),
            )
            # The final visible cap contains only 200--450 pixels. A one-pixel
            # codec edge changes its IoU greatly; constrain the actual boundary
            # error and require clipping at the native canvas edge instead.
            if oy.max() != h - 1 or len(ox) >= 0.3 * core.sum() or edge_error > 2:
                raise ValueError(f"Core registration failed at {f}: {agreement}")
            clipped_edge_audit.append(
                {
                    "frame": f,
                    "visible_core_pixels": len(ox),
                    "iou": agreement,
                    "maximum_boundary_error_px": edge_error,
                }
            )
        mask = move(body, dy)
        row = mask_record(mask)
        row.update(f=f, cx=cx, cy=cy + dy, angle=0.0, rgb=identity_rgb, holes=[])
        rows.append(row)
        packed.append(np.packbits(mask, axis=-1))
        poses.append([f, cx, cy + dy])
        agreements.append(agreement)
    if abs(np.polyfit(np.array(poses)[:, 0], np.array(poses)[:, 2], 2)[0]) < 0.01:
        raise ValueError("Expected accelerated vertical motion")
    fit = np.polyval(
        np.polyfit(np.array(poses)[:, 0], np.array(poses)[:, 2], 2), np.array(poses)[:, 0]
    )
    residual = float(np.max(abs(fit - np.array(poses)[:, 2])))
    if residual > 1.6:
        raise ValueError(f"Trajectory is not consistent with source acceleration: {residual}")
    with np.load(expected.with_name("masks.npz")) as archive:
        masks = {
            s.get("mask_key", s["id"]): archive[s.get("mask_key", s["id"])]
            for s in old["static_layers"]
        }
    masks["gravity_ball"] = np.stack(packed)
    statics = []
    for s in old["static_layers"]:
        s = dict(s)
        s["natural_role"] = "mark"
        statics.append(s)
    report = {
        "status": "verified",
        "version": VERSION,
        "family": "O-62",
        "sample": old["sample"],
        "source_video_sha256": digest,
        "source_state_sha256": hashlib.sha256(expected.read_bytes()).hexdigest(),
        "recovery_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "native_frames": len(frames),
        "native_fps": fps,
        "ball_count": 1,
        "visible_frames": [r["f"] for r in rows],
        "core_iou_by_visible_frame": agreements,
        "minimum_core_iou": min(agreements),
        "clipped_cap_boundary_audit": clipped_edge_audit,
        "maximum_quadratic_residual_px": residual,
        "positions": poses,
        "source_canvas_clip_y": h,
        "static_masks_unchanged": True,
        "limitations": [
            "Measured source motion; no new physics simulation.",
            (
                "The source ball passes across the ground strip and exits the native canvas; "
                "do not invent a bounce or ground occlusion."
            ),
        ],
    }
    state = dict(old)
    state.update(
        static_layers=statics,
        tracks=[
            {
                "id": "gravity_ball",
                "mask_key": "gravity_ball",
                "rgb": identity_rgb,
                "shape_class": "disc",
                "rigid": True,
                "birth": 0,
                "death": rows[-1]["f"],
                "frames": rows,
                "natural_element": "e_ball",
                "natural_role": "solid",
                "plugin": {"name": VERSION},
            }
        ],
        events=[],
        plugin={"name": VERSION},
        diagnostics=report,
        roundtrip={
            "pass": True,
            "min_iou": min(agreements),
            "metric": (
                "all-visible-frame measured red core registration; original static masks retained"
            ),
        },
        natural_required_actor_counts={"e_ball": 1},
    )
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **masks)
    for name, value in [("state.json", state), ("gravity-recovery.json", report)]:
        (output / name).write_text(json.dumps(value, indent=2) + "\n")
    return {
        k: report[k]
        for k in [
            "sample",
            "ball_count",
            "minimum_core_iou",
            "maximum_quadratic_residual_px",
            "visible_frames",
        ]
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["sources", "expected", "out"]:
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    if not any(v.startswith("blender-natural-2500-") for v in args.out.resolve().parts):
        raise ValueError("Use an additive campaign directory")
    cv2.setNumThreads(1)
    for video in sorted(args.sources.glob("*/ground_truth.mp4")):
        print(
            json.dumps(
                recover(
                    video,
                    args.expected / video.parent.name / "state.json",
                    args.out / video.parent.name,
                )
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
