#!/usr/bin/env python3
"""Recover G221 nested full square panels and the measured fading outline, on CPU."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

VERSION = "g221-whole-nested-panels-v1"


def recover(video, expected_path, output):
    expected = json.loads(expected_path.read_text())
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if digest != expected["source_sha256"] or expected["family"] != "G-221":
        raise ValueError("Source provenance mismatch")
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    cap.release()
    if len(frames) != expected["frames"] or fps != expected["fps"]:
        raise ValueError("Native timing changed")
    first, last = frames[0], frames[-1]
    h, w = first.shape[:2]
    colours = np.array([p["rgb"] for p in expected["palette"]], np.float32)
    labels = np.linalg.norm(first[:, :, None].astype(float) - colours, axis=-1).argmin(axis=-1)
    panels = []
    for i, rgb in enumerate(colours):
        visible = (labels == i) & (np.max(abs(first.astype(float) - rgb), axis=2) < 20)
        if visible.sum() < 1000:
            continue
        yy, xx = np.where(visible)
        box = [int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())]
        if abs((box[2] - box[0]) - (box[3] - box[1])) > 2:
            raise ValueError("Non-square panel")
        mask = np.zeros((h, w), bool)
        x0, y0, x1, y1 = box
        mask[y0 : y1 + 1, x0 : x1 + 1] = True
        panels.append((mask, box, rgb.astype(int).tolist(), visible))
    panels.sort(key=lambda p: -p[0].sum())
    if panels[0][1] != [0, 0, w - 1, h - 1] or not 3 <= len(panels) <= 6:
        raise ValueError("Unexpected nested square count or outer canvas panel")
    for outer, inner in zip(panels, panels[1:]):
        if np.any(inner[0] & ~outer[0]):
            raise ValueError("Panels are not nested")
    # The late blue stroke is measured independently of all panel colour labels.
    delta = last.astype(float) - first.astype(float)
    stroke = (np.linalg.norm(delta, axis=2) > 35) & (last[:, :, 2] > 180)
    count, cc, stats, _ = cv2.connectedComponentsWithStats(stroke.astype(np.uint8))
    biggest = max(range(1, count), key=lambda j: stats[j, cv2.CC_STAT_AREA])
    stroke = cc == biggest
    contours, hierarchy = cv2.findContours(
        stroke.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE
    )
    if hierarchy is None:
        raise ValueError("Missing outline")
    rings = [c.reshape(-1, 2).tolist() for c, hi in zip(contours, hierarchy[0]) if hi[3] < 0]
    holes = [c.reshape(-1, 2).tolist() for c, hi in zip(contours, hierarchy[0]) if hi[3] >= 0]
    if len(rings) != 1 or len(holes) != 1:
        raise ValueError("Expected exactly one complete hollow outline")
    core = cv2.erode(stroke.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    ink = np.median(last[core], axis=0).round().astype(int)
    direction = ink.astype(float) - first[core].astype(float)
    alphas = []
    for frame in frames:
        observed = frame[core].astype(float) - first[core].astype(float)
        a = np.median(
            np.sum(observed * direction, axis=1) / np.maximum(np.sum(direction**2, axis=1), 1)
        )
        alphas.append(float(np.clip(a, 0, 1)))
    if alphas[0] > 0.01 or alphas[-1] < 0.98 or np.min(np.diff(alphas)) < -0.03:
        raise ValueError("Unexpected source outline fade")
    packed, layers = {}, []
    reconstructed = np.zeros_like(first)
    visible_ious = []
    for i, (mask, box, rgb, visible) in enumerate(panels):
        lid = f"s{i}"
        x0, y0, x1, y1 = box
        polygon = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        layers.append(
            {
                "id": lid,
                "rgb": rgb,
                "palette_id": i + 1,
                "shape_class": "square",
                "polygons": [polygon],
                "holes": [],
                "bbox": box,
                "area": int(mask.sum()),
                "thickness_px": 3,
                "mask_key": lid,
                "natural_element": "e_square",
                "natural_role": "solid",
                "plugin": {"whole_nested_panel": True, "order_outer_to_inner": i},
            }
        )
        packed[lid] = np.packbits(mask[None], axis=-1)
        reconstructed[mask] = rgb
        exposed = mask & ~panels[i + 1][0] if i + 1 < len(panels) else mask
        visible_ious.append(float((exposed & visible).sum() / (exposed | visible).sum()))
    yy, xx = np.nonzero(stroke)
    bbox = [int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())]
    observations, agreements, errors = [], [], []
    for f, (frame, alpha) in enumerate(zip(frames, alphas, strict=True)):
        observations.append(
            {
                "f": f,
                "cx": float(xx.mean()),
                "cy": float(yy.mean()),
                "angle": 0,
                "area": int(stroke.sum()),
                "bbox": bbox,
                "rgb": ink.tolist(),
                "polygon": rings[0],
                "polygons": rings,
                "holes": holes,
                "natural_opacity": alpha,
            }
        )
        replay = reconstructed.astype(float)
        replay[stroke] = replay[stroke] * (1 - alpha) + ink * alpha
        error = np.max(abs(replay - frame.astype(float)), axis=2)
        agreements.append(float((error < 25).mean()))
        errors.append(float(error.mean()))
    if min(visible_ious) < 0.97 or min(agreements) < 0.985:
        raise ValueError(
            f"Source replay failed: panel IoU {min(visible_ious)}, colour {min(agreements)}"
        )
    packed["t0"] = np.repeat(np.packbits(stroke[None], axis=-1), len(frames), axis=0)
    track = {
        "id": "t0",
        "rgb": ink.tolist(),
        "palette_id": len(panels) + 1,
        "shape_class": "ring",
        "rigid": True,
        "birth": 0,
        "death": len(frames) - 1,
        "thickness_px": 8,
        "frames": observations,
        "mask_key": "t0",
        "natural_element": "e_outline",
        "natural_role": "mark",
    }
    report = {
        "version": VERSION,
        "status": "verified",
        "source_video_sha256": digest,
        "source_state_sha256": hashlib.sha256(expected_path.read_bytes()).hexdigest(),
        "panel_count": len(panels),
        "outer_canvas_is_task_panel": True,
        "panel_visible_region_ious": visible_ious,
        "per_frame_colour_agreement": agreements,
        "minimum_colour_agreement": min(agreements),
        "outline_opacity": alphas,
        "frames": len(frames),
        "fps": fps,
        "limitations": [
            "Panels are physical nested inlays; blue outline is a measured fading annotation.",
            "The source canvas border becomes the outside border of the outermost panel.",
        ],
    }
    state = dict(expected)
    state.update(
        background={"rgb": [255, 255, 255], "kind": "uniform"},
        static_layers=layers,
        tracks=[track],
        events=[],
        plugin={"name": VERSION},
        diagnostics=report,
        roundtrip={
            "pass": True,
            "mean_iou": float(np.mean(visible_ious)),
            "min_iou": min(visible_ious),
            "metric": "visible nested region IoU and all-frame RGB replay; no palette-fragment identities",
            "mean_abs_err": float(np.mean(errors)),
            "minimum_colour_agreement": min(agreements),
        },
    )
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **packed)
    (output / "state.json").write_text(json.dumps(state, indent=2) + "\n")
    (output / "nested-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not any(p.startswith("blender-natural-2500-") for p in args.out.resolve().parts):
        raise ValueError("Only additive campaign output is supported")
    cv2.setNumThreads(1)
    for video in sorted(args.sources.glob("*/ground_truth.mp4")):
        report = recover(
            video, args.expected / video.parent.name / "state.json", args.out / video.parent.name
        )
        print(
            json.dumps(
                {
                    "sample": video.parent.name,
                    "panels": report["panel_count"],
                    "min_colour": report["minimum_colour_agreement"],
                    "min_region_iou": min(report["panel_visible_region_ious"]),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
