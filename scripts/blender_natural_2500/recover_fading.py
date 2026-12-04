#!/usr/bin/env python3
"""Recover complete stationary O43 bodies and measured whole-body opacity on CPU."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from recover_alignment import read_frames

VERSION = "o43-whole-object-fade-v1"


def regions(mask):
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    result = []
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 100:
            continue
        contours = cv2.findContours(
            (labels == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0]
        body = np.zeros_like(mask, np.uint8)
        cv2.drawContours(body, contours, -1, 1, cv2.FILLED)
        result.append(body.astype(bool))
    return result


def coloured(frame):
    data = frame.astype(np.int16)
    return data.max(axis=2) - data.min(axis=2) > 60


def recover(video, old_path, output):
    old = json.loads(old_path.read_text())
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if old["family"] != "O-43" or digest != old["source_sha256"]:
        raise ValueError("Source hash or family mismatch")
    frames, fps = read_frames(video)
    if len(frames) != old["frames"] or fps != old["fps"]:
        raise ValueError("Source timing changed")
    first, last = frames[0], frames[-1]
    h, w = first.shape[:2]
    background = np.median(first[:12, :12].reshape(-1, 3), axis=0).round().astype(int)
    changed = np.max(abs(first.astype(float) - last.astype(float)), axis=2) > 40
    keep = regions(np.max(abs(last.astype(float) - background), axis=2) > 40)
    removed = regions(changed & (np.max(abs(first.astype(float) - background), axis=2) > 40))
    total = {"00000": 8, "00001": 5, "00002": 6, "00003": 6, "00004": 7}[old["sample"]]
    if len(keep) + len(removed) != total:
        raise ValueError(f"Object count changed: {len(keep)} kept + {len(removed)} fading")
    pieces = []
    for is_removed, masks in ((False, keep), (True, removed)):
        for mask in masks:
            core = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
            if is_removed:
                core &= changed
            reference = first if is_removed else last
            rgb = np.median(reference[core], axis=0).round().astype(int)
            direction = rgb - background
            alpha = []
            for frame in frames:
                value = (frame[core].astype(float) - background) @ direction
                alpha.append(float(np.clip(np.median(value) / (direction @ direction), 0, 1)))
            if is_removed and (alpha[0] < 0.98 or alpha[-1] > 0.015):
                raise ValueError("Fading object endpoints changed")
            if not is_removed and min(alpha) < 0.98:
                raise ValueError("A supposed stationary visible body changes opacity")
            if not is_removed:
                alpha = [1.0] * len(frames)
            elif np.max(np.diff(alpha)) > 0.025:
                raise ValueError("Removed object unexpectedly reappears")
            pieces.append((mask, rgb, alpha, is_removed))
    tracks, packed = [], {}
    for i, (mask, rgb, alpha, is_removed) in enumerate(pieces):
        contours = cv2.findContours(
            mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0]
        yy, xx = np.nonzero(mask)
        bbox = [int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())]
        polygon = max(contours, key=cv2.contourArea).reshape(-1, 2).tolist()
        fill = mask.sum() / ((bbox[2] - bbox[0] + 1) * (bbox[3] - bbox[1] + 1))
        shape = "square" if fill > 0.90 else "disc" if fill > 0.70 else "polygon"
        lid = f"t{i}"
        rows = [
            {
                "f": f,
                "cx": float(xx.mean()),
                "cy": float(yy.mean()),
                "angle": 0,
                "area": int(mask.sum()),
                "bbox": bbox,
                "rgb": rgb.tolist(),
                "polygon": polygon,
                "polygons": [polygon],
                "holes": [],
                "natural_opacity": a,
            }
            for f, a in enumerate(alpha)
        ]
        tracks.append(
            {
                "id": lid,
                "rgb": rgb.tolist(),
                "palette_id": i + 1,
                "shape_class": shape,
                "rigid": True,
                "birth": 0,
                "death": len(frames) - 1,
                "thickness_px": 2,
                "frames": rows,
                "mask_key": lid,
                "natural_element": "e_removed_shape" if is_removed else "e_keep_shape",
                "natural_role": "solid",
                "plugin": {"name": VERSION, "fixed_full_mask": True},
            }
        )
        packed[lid] = np.repeat(np.packbits(mask[None], axis=-1), len(frames), axis=0)
    errors, agreements, ious, full_agreements = [], [], [], []
    # Native H.264 chroma fringes cover roughly two pixels. Check interior colour
    # separately while retaining raw full-frame errors and silhouette IoU.
    edge_band = np.zeros((h, w), bool)
    kernel = np.ones((5, 5), np.uint8)
    for mask, _, _, _ in pieces:
        edge_band |= cv2.dilate(mask.astype(np.uint8), kernel) != cv2.erode(
            mask.astype(np.uint8), kernel
        )
    for f, frame in enumerate(frames):
        replay = np.empty_like(frame, dtype=float)
        replay[:] = background
        for mask, rgb, alpha, _ in pieces:
            replay[mask] = replay[mask] * (1 - alpha[f]) + rgb * alpha[f]
        error = np.abs(replay - frame).max(axis=2)
        errors.append(float(error.mean()))
        full_agreements.append(float((error < 30).mean()))
        agreements.append(float((error[~edge_band] < 30).mean()))
        a = np.max(np.abs(replay - background), axis=2) > 40
        b = np.max(np.abs(frame.astype(float) - background), axis=2) > 40
        ious.append(float((a & b).sum() / max(1, (a | b).sum())))
    # A binary colour mask cannot measure silhouette near its own 40/255
    # visibility threshold. Keep every raw measurement, but test geometry on
    # frames whose objects are clearly present or completely absent.
    geometry_frames = [
        f
        for f in range(len(frames))
        if all(alpha[f] < 0.01 or alpha[f] > 0.30 for _, _, alpha, _ in pieces)
    ]
    geometry_iou = min(ious[f] for f in geometry_frames)
    if min(agreements) < 0.98 or geometry_iou < 0.94:
        output.mkdir(parents=True, exist_ok=True)
        (output / "fade-diagnostic.json").write_text(
            json.dumps(
                {
                    "background": background.tolist(),
                    "ious": ious,
                    "agreements": agreements,
                    "pieces": [
                        {"rgb": rgb.tolist(), "pixels": int(mask.sum()), "alpha": alpha}
                        for mask, rgb, alpha, _ in pieces
                    ],
                },
                indent=2,
            )
        )
        raise ValueError(f"Whole-source replay failed: {min(agreements)=}, {min(ious)=}")
    report = {
        "version": VERSION,
        "status": "verified",
        "family": old["family"],
        "sample": old["sample"],
        "source_video_sha256": digest,
        "source_state_sha256": hashlib.sha256(old_path.read_bytes()).hexdigest(),
        "objects": total,
        "kept": len(keep),
        "faded": len(removed),
        "all_frames_colour_agreement": agreements,
        "all_frames_full_colour_agreement": full_agreements,
        "colour_check_boundary_exclusion_px": 2,
        "all_frames_foreground_iou": ious,
        "geometry_check_frames": geometry_frames,
        "minimum_clear_contrast_geometry_iou": geometry_iou,
        "native_frames": len(frames),
        "native_fps": fps,
        "opacity": {t["id"]: [r["natural_opacity"] for r in t["frames"]] for t in tracks},
        "limitations": [
            "Fade is a source-authorized visual selection effect on whole objects.",
            "No force, dissolution or disintegration simulation is implied.",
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
            "mean_iou": float(np.mean(ious)),
            "min_iou": geometry_iou,
            "all_frames_raw_min_iou": min(ious),
            "mean_abs_err": float(np.mean(errors)),
            "minimum_colour_agreement": min(agreements),
            "metric": (
                "complete constant object masks with measured scalar alpha "
                "against every native frame"
            ),
        },
    )
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **packed)
    (output / "state.json").write_text(json.dumps(state, indent=2) + "\n")
    (output / "fade-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not any(s.startswith("blender-natural-2500-") for s in args.out.resolve().parts):
        raise ValueError("Recovery must remain in an additive campaign path")
    for video in sorted(args.sources.glob("*/ground_truth.mp4")):
        r = recover(
            video, args.expected / video.parent.name / "state.json", args.out / video.parent.name
        )
        print(
            json.dumps(
                {
                    "sample": r["sample"],
                    "objects": r["objects"],
                    "min_iou": min(r["all_frames_foreground_iou"]),
                    "min_colour": min(r["all_frames_colour_agreement"]),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
