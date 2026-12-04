#!/usr/bin/env python3
"""Verify fitted G174 poses against all source frames and export complete rigid bodies.

Measured endpoint/visible-contour pose evidence is supplied separately. It is never
accepted on trust: native video hashes, foreground union and visible colour replay
are checked before an additive state is published.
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

VERSION = "g174-complete-rigid-circles-v3"


def recover(video, expected, poses_path, output):
    old = json.loads(expected.read_text())
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if old["family"] != "G-174" or old["source_sha256"] != digest:
        raise ValueError("Source identity mismatch")
    evidence = json.loads(poses_path.read_text())
    frames, fps = read_frames(video)
    h, w = frames[0].shape[:2]
    n = len(frames)
    if (n, fps) != (old["frames"], old["fps"]):
        raise ValueError("Native timing changed")
    initial = evidence["initial"]
    order = evidence["order"]
    if sorted(order) != list(range(len(initial))) or len(initial) not in {6, 7}:
        raise ValueError("Circle identity/order evidence incomplete")
    poses = np.asarray(evidence["poses"], float)
    if poses.shape != (n, len(initial), 2):
        raise ValueError("Pose coverage incomplete")
    background = np.median(frames[0][:50, :50].reshape(-1, 3), axis=0)

    def foreground(frame):
        return np.linalg.norm(frame.astype(float) - background, axis=-1) > 25

    _, labels, stats, _ = cv2.connectedComponentsWithStats(foreground(frames[0]).astype("uint8"))
    masks, rgbs, boundary_audit = [], [], []
    starts = np.round([v["xy"] for v in initial])
    for v in initial:
        x, y = np.round(v["xy"]).astype(int)
        label = int(labels[y, x])
        if not label or stats[label, cv2.CC_STAT_AREA] < 300:
            raise ValueError("Initial circle missing or fragmented")
        mask = labels == label
        # Video chroma ringing can attach 1--4 pixels diagonally to a disc.
        # The traced mesh correctly sees these as separate exterior islands;
        # they are not separate balls. Keep only the centre-connected body,
        # with explicit per-pixel evidence and a narrowly bounded repair.
        _, body_labels, body_stats, _ = cv2.connectedComponentsWithStats(
            mask.astype("uint8"), connectivity=4
        )
        body = body_labels == int(body_labels[y, x])
        fringe = mask & ~body
        fy, fx = np.nonzero(fringe)
        distance = cv2.distanceTransform((~body).astype("uint8"), cv2.DIST_L2, 5)
        fringe_ids = np.unique(body_labels[fringe])
        if len(fx) and (
            len(fx) > 6
            or len(fx) / int(mask.sum()) > 0.002
            or distance[fringe].max() > 3
            or max(int(body_stats[k, cv2.CC_STAT_AREA]) for k in fringe_ids) > 4
        ):
            raise ValueError("Disconnected source pixels exceed audited codec-fringe bounds")
        boundary_audit.append(
            {
                "centre": [int(x), int(y)],
                "source_pixels": int(mask.sum()),
                "body_pixels": int(body.sum()),
                "codec_fringe_pixels_xy": np.column_stack([fx, fy]).tolist(),
                "maximum_distance_from_body_px": float(distance[fringe].max())
                if len(fx)
                else 0.0,
            }
        )
        mask = body
        flood = body.astype("uint8")
        cv2.floodFill(flood, None, (0, 0), 1)
        holes = ~flood.astype(bool)
        hy, hx = np.nonzero(holes)
        if len(hx):
            radial_error = np.abs(np.hypot(hx - v["xy"][0], hy - v["xy"][1]) - v["r"])
            # Only tiny holes in the fitted circle's outer codec band qualify.
            # An interior opening or a substantial missing area always refuses.
            if len(hx) / int(body.sum()) > 0.005 or radial_error.max() > 3:
                raise ValueError("Source circle has non-codec holes; cannot infer a solid body")
            mask = body | holes
            boundary_audit[-1]["filled_hole_maximum_radial_error_px"] = float(radial_error.max())
        boundary_audit[-1]["filled_codec_holes_xy"] = np.column_stack([hx, hy]).tolist()
        boundary_audit[-1]["final_body_pixels"] = int(mask.sum())
        core = cv2.erode(mask.astype("uint8"), np.ones((9, 9), np.uint8)).astype(bool)
        rgb = np.median(frames[0][core], axis=0).round().astype(int)
        if np.max(abs(rgb - np.array(v["bgr"])[::-1])) > 8:
            raise ValueError("Fitted identity colour differs from source")
        masks.append(mask)
        rgbs.append(rgb)
    all_masks, ious, agreements = [], [], []
    for f, frame in enumerate(frames):
        moved = []
        for i, mask in enumerate(masks):
            dx, dy = poses[f, i] - starts[i]
            moved.append(
                cv2.warpAffine(
                    mask.astype("uint8"),
                    np.float32([[1, 0, dx], [0, 1, dy]]),
                    (w, h),
                    flags=cv2.INTER_NEAREST,
                ).astype(bool)
            )
        union = np.logical_or.reduce(moved)
        observed = foreground(frame)
        ious.append(float((union & observed).sum() / (union | observed).sum()))
        replay = np.zeros((h, w, 3), float) + background
        for i in order:
            replay[moved[i]] = rgbs[i]
        core = cv2.erode(union.astype("uint8"), np.ones((9, 9), np.uint8)).astype(bool)
        agreements.append(float((np.max(abs(replay - frame), axis=2)[core] < 35).mean()))
        all_masks.append(moved)
    if min(ious) < 0.985 or min(agreements) < 0.97:
        raise ValueError(f"Whole-source replay failed: IoU={min(ious)}, colour={min(agreements)}")
    tracks, packed = [], {}
    for index, identity in enumerate(order):
        lid = f"t{index}"
        rows = []
        for f in range(n):
            row = mask_record(all_masks[f][identity])
            row.update(
                f=f,
                cx=float(poses[f, identity, 0]),
                cy=float(poses[f, identity, 1]),
                angle=0.0,
                rgb=rgbs[identity].tolist(),
                holes=[],
            )
            rows.append(row)
        tracks.append(
            {
                "id": lid,
                "rgb": rgbs[identity].tolist(),
                "palette_id": index + 1,
                "shape_class": "disc",
                "rigid": True,
                "birth": 0,
                "death": n - 1,
                "thickness_px": 2,
                "frames": rows,
                "mask_key": lid,
                "natural_element": "e_circle",
                "natural_role": "solid",
                "plugin": {"name": VERSION, "complete_source_identity": identity},
            }
        )
        packed[lid] = np.stack([np.packbits(m[identity], axis=-1) for m in all_masks])
    report = {
        "status": "verified",
        "family": "G-174",
        "sample": old["sample"],
        "source_video_sha256": digest,
        "source_state_sha256": hashlib.sha256(expected.read_bytes()).hexdigest(),
        "pose_evidence_sha256": hashlib.sha256(poses_path.read_bytes()).hexdigest(),
        "recovery_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "complete_circle_count": len(initial),
        "native_frames": n,
        "native_fps": fps,
        "foreground_iou_by_frame": ious,
        "visible_colour_agreement_by_frame": agreements,
        "minimum_iou": min(ious),
        "minimum_colour_agreement": min(agreements),
        "painter_order": order,
        "initial_boundary_audit": boundary_audit,
        "limitations": [
            (
                "Measured kinematics; source overlaps follow recovered painter order, "
                "not collision physics."
            ),
            (
                "Body templates remain complete through occlusion; source black rims "
                "become construction edges."
            ),
        ],
    }
    state = dict(old)
    state.update(
        static_layers=[],
        tracks=tracks,
        events=[],
        plugin={"name": VERSION},
        diagnostics=report,
        roundtrip={
            "pass": True,
            "min_iou": min(ious),
            "mean_iou": float(np.mean(ious)),
            "minimum_colour_agreement": min(agreements),
            "metric": "complete rigid masks and visible colour replay over every native frame",
        },
    )
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **packed)
    for name, value in [
        ("circle-recovery.json", report),
        ("state.json", state),
        ("pose-evidence.json", evidence),
    ]:
        (output / name).write_text(json.dumps(value, indent=2) + "\n")
    return {
        k: report[k]
        for k in ["sample", "complete_circle_count", "minimum_iou", "minimum_colour_agreement"]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["sources", "expected", "poses", "out"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if not any(s.startswith("blender-natural-2500-") for s in args.out.resolve().parts):
        raise ValueError("Recovery must use an additive campaign directory")
    cv2.setNumThreads(1)
    for video in sorted(args.sources.glob("*/ground_truth.mp4")):
        sample = video.parent.name
        print(
            json.dumps(
                recover(
                    video,
                    args.expected / sample / "state.json",
                    args.poses / f"{sample}-verified.json",
                    args.out / sample,
                )
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
