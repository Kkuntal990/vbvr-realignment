#!/usr/bin/env python3
"""Recover O-27's two shaded spheres as complete, measured rigid bodies."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from recover_alignment import read_frames
from recover_rotation import mask_record

VERSION = "o27-complete-pair-v1"


def colour_mask(frame: np.ndarray, blue: bool) -> np.ndarray:
    """Include the sphere's highlight while separating the two identities."""
    rgb = frame.astype(np.int16)
    if blue:
        return rgb[:, :, 2] - rgb[:, :, 0] > 25
    return (rgb[:, :, 0] - rgb[:, :, 1] > 25) & (rgb[:, :, 0] - rgb[:, :, 2] > 5)


def recover(video: Path, expected: Path, output: Path) -> dict:
    old = json.loads(expected.read_text())
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if old["family"] != "O-27" or old["source_sha256"] != digest:
        raise ValueError("Source identity mismatch")
    frames, fps = read_frames(video)
    if (len(frames), fps) != (old["frames"], old["fps"]):
        raise ValueError("Native timing changed")
    h, w = frames[0].shape[:2]
    yy, xx = np.indices((h, w))
    tracks, packed, audits = [], {}, []
    for blue, identity in [(True, "blue"), (False, "pink")]:
        observations, centres, areas = [], [], []
        for frame in frames:
            observed = colour_mask(frame, blue)
            # The dashed targets are thin; opening is used ONLY to estimate
            # the ball centre, never as the exported silhouette.
            opened = cv2.morphologyEx(
                observed.astype("uint8"), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)
            )
            _, labels, stats, _ = cv2.connectedComponentsWithStats(opened)
            candidates = np.flatnonzero(stats[1:, cv2.CC_STAT_AREA] > 300) + 1
            if len(candidates) != 1:
                raise ValueError("Expected exactly one substantial body per identity")
            body = (labels == candidates[0]).astype("uint8")
            contours, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            x, y = contours[0][:, 0, :].T.astype(float)
            cx, cy, _ = np.linalg.lstsq(
                np.c_[2 * x, 2 * y, np.ones(len(x))], x * x + y * y, rcond=None
            )[0]
            # Native raster centres are half-pixel aligned. Do not smooth or
            # resimulate their measured easing trajectory.
            centres.append((np.round(cx - 0.5) + 0.5, np.round(cy - 0.5) + 0.5))
            observations.append(observed)
            areas.append(int(body.sum()))
        radius = round(float(np.sqrt(np.median(areas) / np.pi)) * 2) / 2
        if not 29 <= radius <= 32:
            raise ValueError(f"Unexpected native ball radius: {radius}")
        poses = np.array(centres)
        direction = poses[-1] - poses[0]
        distance = np.linalg.norm(direction)
        if distance < radius:
            raise ValueError("No clear source translation")
        offsets = poses - poses[0]
        cross = direction[0] * offsets[:, 1] - direction[1] * offsets[:, 0]
        line_error = float(np.max(np.abs(cross) / distance))
        if line_error > 1.5:
            raise ValueError(f"Source trajectory is not straight: {line_error}")
        progress = offsets @ direction / distance
        if np.min(np.diff(progress)) < -1:
            raise ValueError("Unexpected source motion reversal")
        lid = f"pair_{identity}"
        rows, masks, ious, edges = [], [], [], []
        core = np.hypot(xx - poses[0, 0], yy - poses[0, 1]) < radius - 6
        rgb = np.median(frames[0][core], axis=0).round().astype(int).tolist()
        for f, ((cx, cy), observed) in enumerate(zip(centres, observations, strict=True)):
            radial = np.hypot(xx - cx, yy - cy)
            mask = radial <= radius
            local = observed & (radial < radius + 2.5)
            iou = float((mask & local).sum() / (mask | local).sum())
            edge = max(
                float(cv2.distanceTransform((~local).astype("uint8"), cv2.DIST_L2, 5)[mask].max()),
                float(cv2.distanceTransform((~mask).astype("uint8"), cv2.DIST_L2, 5)[local].max()),
            )
            if iou < 0.94 or edge > 3:
                raise ValueError(f"Source silhouette disagreement: {identity}/{f}: {iou}, {edge}")
            row = mask_record(mask)
            row.update(f=f, cx=float(cx), cy=float(cy), angle=0.0, rgb=rgb, holes=[])
            rows.append(row)
            masks.append(mask)
            ious.append(iou)
            edges.append(edge)
        tracks.append(
            {
                "id": lid,
                "mask_key": lid,
                "rgb": rgb,
                "shape_class": "disc",
                "rigid": True,
                "birth": 0,
                "death": len(frames) - 1,
                "frames": rows,
                "natural_element": f"e_ball_{identity}",
                "natural_role": "solid",
                "plugin": {"name": VERSION},
            }
        )
        packed[lid] = np.stack([np.packbits(m, axis=-1) for m in masks])
        audits.append(
            {
                "identity": identity,
                "radius_px": radius,
                "positions": poses.tolist(),
                "iou_by_frame": ious,
                "boundary_error_by_frame": edges,
                "maximum_straight_line_error_px": line_error,
            }
        )
    statics, target_fringes = [], []
    with np.load(expected.with_name("masks.npz")) as archive:
        blue_target = np.unpackbits(archive["s1"][0], axis=-1)[:, :w].astype(bool)
        target_distance = cv2.distanceTransform((~blue_target).astype("uint8"), cv2.DIST_L2, 5)
        for original in old["static_layers"]:
            s = dict(original)
            key = s.get("mask_key", s["id"])
            rgb = np.array(s["rgb"])
            target_colours = np.array([[101, 138, 172], [175, 101, 124]])
            distances = np.max(abs(target_colours - rgb), axis=1)
            if distances.min() > 20:
                mask = np.unpackbits(archive[key][0], axis=-1)[:, :w].astype(bool)
                # Palette quantization assigns a few pale target-edge pixels
                # to the sphere-highlight colour. Their spatial attachment to
                # the stationary dashed target identifies them as target ink.
                gap = float(target_distance[mask].max())
                if np.max(abs(rgb - np.array([199, 248, 252]))) > 8 or gap > 3:
                    raise ValueError(f"Unclassified static source layer: {s['id']}")
                target_fringes.append(
                    {"id": s["id"], "pixels": int(mask.sum()), "distance_to_blue_target_px": gap}
                )
                distances = np.array([0, 100])
            s.update(
                natural_role="mark",
                natural_element="e_target_" + ("blue" if distances.argmin() == 0 else "pink"),
            )
            statics.append(s)
            packed[key] = archive[key]
    minimum = min(min(a["iou_by_frame"]) for a in audits)
    report = {
        "status": "verified",
        "version": VERSION,
        "sample": old["sample"],
        "source_video_sha256": digest,
        "source_state_sha256": hashlib.sha256(expected.read_bytes()).hexdigest(),
        "recovery_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "native_frames": len(frames),
        "native_fps": fps,
        "actors": audits,
        "minimum_body_iou": minimum,
        "preserved_pale_target_fragments": target_fringes,
        "target_masks_unchanged": True,
        "limitations": [
            "Native measured motion, not a new physics simulation.",
            "Whole shaded spheres use fixed measured radii; boundary error is at most 3 pixels.",
        ],
    }
    state = dict(old)
    state.update(
        static_layers=statics,
        tracks=tracks,
        events=[],
        plugin={"name": VERSION},
        diagnostics=report,
        natural_required_actor_counts={"e_ball_blue": 1, "e_ball_pink": 1},
        roundtrip={
            "pass": True,
            "min_iou": minimum,
            "metric": (
                "all-native-frame coloured body overlap and bounded boundary error; "
                "target masks retained"
            ),
        },
    )
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **packed)
    for name, value in [("state.json", state), ("pair-recovery.json", report)]:
        (output / name).write_text(json.dumps(value, indent=2) + "\n")
    return {"sample": old["sample"], "minimum_iou": minimum, "actors": 2}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["sources", "expected", "out"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if not any(p.startswith("blender-natural-2500-") for p in args.out.resolve().parts):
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
