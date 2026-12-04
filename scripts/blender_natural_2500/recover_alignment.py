#!/usr/bin/env python3
"""Recover G-8 complete rigid bodies, a hollow selection frame, and the red star.

The source has no overlapping foreground components. We match whole connected
components across every native frame and translate a complete initial contour;
palette fragments never become additional physical objects. CPU only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

VERSION = "g8-whole-rigid-alignment-v1"
MEAN_MIN = 0.93
FRAME_MIN = 0.85


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_frames(path):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot decode {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    frames = []
    while True:
        okay, bgr = cap.read()
        if not okay:
            break
        frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    cap.release()
    if len(frames) < 3 or fps <= 0:
        raise RuntimeError(f"G8 source timing changed: {len(frames)} frames / {fps}fps")
    return frames, fps


def foreground(frame, background):
    return np.max(np.abs(frame.astype(np.int16) - background.astype(np.int16)), axis=2) > 40


def components(frame, mask):
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    result = []
    for label in range(1, count):
        x, y, w, h, area = map(int, stats[label])
        if area < 100:
            continue
        local = labels[y : y + h, x : x + w] == label
        patch = frame[y : y + h, x : x + w]
        colour = np.median(patch[local], axis=0).round().astype(int)
        fill = area / (w * h)
        ring = fill < 0.3 and colour[1] > colour[[0, 2]].max() + 75
        shape = "ring" if ring else "disc" if fill < 0.9 else "square" if abs(w - h) < 3 else "rect"
        result.append(
            {
                "origin": np.array([x, y]),
                "size": np.array([w, h]),
                "area": area,
                "rgb": colour,
                "centre": centres[label],
                "mask": local,
                "patch": patch,
                "shape": shape,
                "ring": ring,
            }
        )
    return result


def contours(mask):
    cs, hierarchy = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        raise RuntimeError("Empty recovered shape")
    outer, holes = [], []
    for contour, h in zip(cs, hierarchy[0], strict=True):
        points = contour.reshape(-1, 2).astype(int)
        if len(points) < 3:
            continue
        (outer if h[3] < 0 else holes).append(points)
    if len(outer) != 1:
        raise RuntimeError(f"A full component has {len(outer)} external contours")
    return outer, holes


def match(reference, prior, current):
    if len(current) != len(reference):
        raise RuntimeError(f"Component count changed: {len(current)} != {len(reference)}")
    cost = np.zeros((len(reference), len(current)))
    for i, original in enumerate(reference):
        for j, now in enumerate(current):
            cost[i, j] = (
                10000 * (original["ring"] != now["ring"])
                + 20 * np.linalg.norm(original["rgb"] - now["rgb"])
                + 10 * np.linalg.norm(original["size"] - now["size"])
                + np.linalg.norm(prior[i]["centre"] - now["centre"])
            )
    rows, columns = linear_sum_assignment(cost)
    chosen = [current[columns[i]] for i in rows]
    margins = []
    for i, j in enumerate(columns):
        alternate = np.delete(cost[i], j).min()
        margins.append(float(alternate - cost[i, j]))
        if (
            np.linalg.norm(reference[i]["rgb"] - current[j]["rgb"]) > 12
            or (
                not reference[i]["ring"]
                and np.abs(reference[i]["size"] - current[j]["size"]).max() > 2
            )
            or margins[-1] < 100
        ):
            raise RuntimeError(
                f"Ambiguous or nonrigid whole-body match at component {i}: "
                f"rgb {reference[i]['rgb']} -> {current[j]['rgb']}, "
                f"size {reference[i]['size']} -> {current[j]['size']}, "
                f"margin {margins[-1]}"
            )
    return chosen, min(margins)


def star_mask(piece):
    p = piece["patch"].astype(np.int16)
    mask = (p[:, :, 0] > 150) & (p[:, :, 1] < 80) & (p[:, :, 2] < 90) & piece["mask"]
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    candidates = [
        i for i in range(1, count) if 100 < stats[i, cv2.CC_STAT_AREA] < piece["area"] * 0.4
    ]
    if len(candidates) != 1:
        return None
    return labels == candidates[0]


def full_mask(shape, piece, origin):
    x, y = map(int, origin)
    w, h = map(int, piece["size"])
    if min(x, y) < 0 or x + w > shape[1] or y + h > shape[0]:
        raise RuntimeError("Rigid template exits source frame")
    output = np.zeros(shape, bool)
    output[y : y + h, x : x + w] = piece["mask"]
    return output


def recover(source_dir, expected, output):
    video = source_dir / "ground_truth.mp4"
    sample = source_dir.name
    source_hash = sha(video)
    if source_hash != expected["source_sha256"]:
        raise RuntimeError("Actual benchmark video SHA differs from audited original state")
    frames, fps = read_frames(video)
    h, w = frames[0].shape[:2]
    bg = np.median(frames[0][:30, :30].reshape(-1, 3), axis=0).astype(np.uint8)
    masks = [foreground(frame, bg) for frame in frames]
    first = components(frames[0], masks[0])
    expected_count = {"00000": 5, "00001": 5, "00002": 6, "00003": 5, "00004": 6}[sample]
    if len(first) != expected_count or sum(p["ring"] for p in first) != 1:
        raise RuntimeError("Source no longer has expected body count and one green frame")
    border = next(i for i, p in enumerate(first) if p["ring"])
    box = first[border]
    inside = [
        i
        for i, p in enumerate(first)
        if i != border
        and np.all(p["origin"] > box["origin"])
        and np.all(p["origin"] + p["size"] < box["origin"] + box["size"])
    ]
    if len(inside) != 1:
        raise RuntimeError("Green frame does not enclose exactly one mover")
    mover = inside[0]
    stars = [(i, star_mask(p)) for i, p in enumerate(first) if not p["ring"]]
    stars = [(i, mask) for i, mask in stars if mask is not None]
    if len(stars) != 1 or stars[0][0] == mover:
        raise RuntimeError("Cannot uniquely identify star-bearing reference target")
    target, red = stars[0]
    measured, matching_margins = [first], [None]
    for frame, mask in zip(frames[1:], masks[1:], strict=True):
        current, margin = match(first, measured[-1], components(frame, mask))
        measured.append(current)
        matching_margins.append(margin)
    roles = [
        "e_border"
        if i == border
        else "e_mover"
        if i == mover
        else "e_target"
        if i == target
        else "e_distractor"
        for i in range(len(first))
    ]
    motion = np.asarray([[p["centre"] for p in row] for row in measured])
    drift = np.ptp(motion, axis=0)
    for i, role in enumerate(roles):
        if role in {"e_mover", "e_border"}:
            if drift[i, 0] < 20 or drift[i, 1] > 1:
                raise RuntimeError(f"Expected horizontal motion for {role}: {drift[i]}")
        elif drift[i].max() > 1:
            raise RuntimeError(f"A supposed stationary object moved: {role} {drift[i]}")
    relative = motion[:, mover] - motion[:, border]
    if np.ptp(relative, axis=0).max() > 1:
        raise RuntimeError("Green selection frame does not move rigidly with mover")
    if abs(motion[-1, mover, 0] - motion[-1, target, 0]) > 2:
        raise RuntimeError("Source final mover is not horizontally aligned with target")
    # Preserve complete first contours; source-measured integer translations vary by frame.
    tracks, packed, palette = [], {}, [{"id": 0, "rgb": bg.astype(int).tolist()}]
    ious, colour_agreement, rgb_mae = [], [], []
    body_ious = [[] for _ in first]
    for index, row in enumerate(measured):
        masks_now = [
            full_mask((h, w), row[i] if i == border else p, row[i]["origin"])
            for i, p in enumerate(first)
        ]
        for i, recovered in enumerate(masks_now):
            observed = full_mask((h, w), row[i], row[i]["origin"])
            body_ious[i].append(
                float((recovered & observed).sum() / max((recovered | observed).sum(), 1))
            )
        union = np.logical_or.reduce(masks_now)
        ious.append(float((union & masks[index]).sum() / max((union | masks[index]).sum(), 1)))
        composed = np.empty_like(frames[index])
        composed[:] = bg
        inspect = np.zeros((h, w), bool)
        for i, m in enumerate(masks_now):
            composed[m] = first[i]["rgb"]
            if i != border:
                inspect |= cv2.erode(m.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        x, y = row[target]["origin"]
        tw, th = first[target]["size"]
        star_full = np.zeros((h, w), bool)
        star_full[y : y + th, x : x + tw] = red
        composed[star_full] = np.median(first[target]["patch"][red], axis=0)
        error = np.abs(composed.astype(float) - frames[index].astype(float)).max(axis=2)[inspect]
        colour_agreement.append(float((error < 35).mean()))
        rgb_mae.append(float(error.mean()))
    if (
        np.mean(ious) < MEAN_MIN
        or min(ious) < FRAME_MIN
        or min(colour_agreement) < 0.98
        or min(map(min, body_ious)) < 0.95
    ):
        raise RuntimeError(f"Source validation failed: {min(ious)=}, {min(colour_agreement)=}")
    # Body full masks contain the star area; the separately timed red mark paints above it.
    star_piece = dict(first[target])
    star_piece["mask"] = red
    star_piece["rgb"] = np.median(first[target]["patch"][red], axis=0).round().astype(int)
    star_piece["shape"] = "polygon"
    all_pieces = first + [star_piece]
    for i, piece in enumerate(all_pieces):
        source_index = i if i < len(first) else target
        role = roles[i] if i < len(first) else "e_star"
        outline, holes = contours(piece["mask"])
        ys, xs = np.nonzero(piece["mask"])
        local_centre = np.array([xs.mean(), ys.mean()])
        records, bits = [], []
        for f, row in enumerate(measured):
            origin = row[source_index]["origin"]
            frame_piece = row[source_index] if role == "e_border" else piece
            mask = full_mask((h, w), frame_piece, origin)
            frame_outline, frame_holes = (
                contours(frame_piece["mask"]) if role == "e_border" else (outline, holes)
            )
            bits.append(np.packbits(mask, axis=-1))
            yy, xx = np.nonzero(mask)
            centre = row[source_index]["centre"] if role == "e_border" else origin + local_centre
            records.append(
                {
                    "f": f,
                    "cx": float(centre[0]),
                    "cy": float(centre[1]),
                    "angle": 0.0,
                    "area": int(mask.sum()),
                    "bbox": [int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())],
                    "rgb": piece["rgb"].tolist(),
                    "polygon": (frame_outline[0] + origin).tolist(),
                    "polygons": [(p + origin).tolist() for p in frame_outline],
                    "holes": [(p + origin).tolist() for p in frame_holes],
                    "source_observed_centroid": row[source_index]["centre"].tolist(),
                }
            )
        tid = f"t{i}"
        packed[tid] = np.stack(bits)
        tracks.append(
            {
                "id": tid,
                "rgb": piece["rgb"].tolist(),
                "palette_id": i + 1,
                "shape_class": piece["shape"],
                "rigid": role != "e_border",
                "birth": 0,
                "death": len(frames) - 1,
                "thickness_px": 1 if role in {"e_star", "e_border"} else 3,
                "size_px": piece["size"].astype(int).tolist(),
                "frames": records,
                "mask_key": tid,
                "natural_element": role,
                "natural_role": "mark" if role in {"e_star", "e_border"} else "solid",
                "plugin": {
                    "name": VERSION,
                    "whole_connected_body": role not in {"e_star", "e_border"},
                    "fixed_template": role != "e_border",
                    "exact_measured_ink_per_frame": role == "e_border",
                    "source_component_index": source_index,
                },
            }
        )
        palette.append({"id": i + 1, "rgb": piece["rgb"].tolist()})
    report = {
        "version": VERSION,
        "family": "G-8",
        "sample": sample,
        "status": "verified",
        "source_video_sha256": source_hash,
        "source_provenance": expected,
        "frames": len(frames),
        "fps": fps,
        "foreground_component_count": len(first),
        "rigid_body_count": len(first) - 1,
        "selection_frame_count": 1,
        "red_star_count": 1,
        "component_roles": roles,
        "component_count_all_frames_constant": True,
        "matching_cost_margin_min": min(v for v in matching_margins if v is not None),
        "per_frame_foreground_iou": ious,
        "per_component_template_iou": body_ious,
        "minimum_component_template_iou": min(map(min, body_ious)),
        "mean_iou": float(np.mean(ious)),
        "min_iou": min(ious),
        "worst_frame": int(np.argmin(ious)),
        "per_frame_interior_colour_agreement": colour_agreement,
        "minimum_colour_agreement": min(colour_agreement),
        "mean_rgb_error": float(np.mean(rgb_mae)),
        "component_xy_drift": drift.tolist(),
        "mover_border_relative_drift": np.ptp(relative, axis=0).tolist(),
        "final_horizontal_alignment_error_px": float(
            abs(motion[-1, mover, 0] - motion[-1, target, 0])
        ),
        "thresholds": {
            "mean_iou": MEAN_MIN,
            "min_iou": FRAME_MIN,
            "interior_colour_agreement": 0.98,
        },
        "limitations": [
            "Measured image translations, not a force simulation.",
            "Full source contours include dark rims; renderer must not create "
            "independent rim solids.",
            "Star and green selection frame are flat task marks and must retain timing and holes.",
        ],
    }
    state = {
        "schema": "bench500-state/v1",
        "family": "G-8",
        "sample": sample,
        "split": "In-Domain_50",
        "source": str(video.resolve()),
        "source_sha256": source_hash,
        "width": w,
        "height": h,
        "fps": fps,
        "frames": len(frames),
        "background": {"rgb": bg.astype(int).tolist(), "kind": "uniform"},
        "palette": palette,
        "static_layers": [],
        "tracks": tracks,
        "events": [],
        "roundtrip": {
            "mean_iou": report["mean_iou"],
            "min_iou": report["min_iou"],
            "worst_frame": report["worst_frame"],
            "pass": True,
            "mean_abs_err": report["mean_rgb_error"],
            "metric": "actual foreground union against translated complete body templates; "
            "separate interior colour check",
            "thresholds": report["thresholds"],
        },
        "plugin": {"name": VERSION},
        "diagnostics": report,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".g8-recovery-", dir=output.parent) as folder:
        staging = Path(folder)
        np.savez_compressed(staging / "masks.npz", **packed)
        (staging / "state.json").write_text(json.dumps(state, indent=2) + "\n")
        (staging / "alignment-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
        cv2.imwrite(str(staging / "first_frame.png"), cv2.cvtColor(frames[0], cv2.COLOR_RGB2BGR))
        output.mkdir(exist_ok=True)
        for name in ("masks.npz", "alignment-recovery.json", "first_frame.png", "state.json"):
            os.replace(staging / name, output / name)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--expected-sources", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    source_root, output_root = args.source_dir.resolve(), args.out_dir.resolve()
    if (
        output_root == source_root
        or output_root in source_root.parents
        or source_root in output_root.parents
        or "G-8_" not in str(args.source_dir)
        or not any(part.startswith("blender-natural-2500-") for part in output_root.parts)
    ):
        raise ValueError(
            "Recovery is limited to G8 and must write to an additive campaign directory"
        )
    cv2.setNumThreads(1)
    expected = json.loads(args.expected_sources.read_text())
    sources = (
        [args.source_dir]
        if (args.source_dir / "ground_truth.mp4").is_file()
        else sorted(q.parent for q in args.source_dir.glob("*/ground_truth.mp4"))
    )
    if not sources:
        raise FileNotFoundError(f"No G8 benchmark clips found below {args.source_dir}")
    results = []
    for source in sources:
        result = recover(source, expected[source.name], args.out_dir / source.name)
        results.append(result)
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "sample",
                        "status",
                        "rigid_body_count",
                        "mean_iou",
                        "min_iou",
                        "minimum_colour_agreement",
                    )
                }
            ),
            flush=True,
        )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"version": VERSION, "results": results}, indent=2) + "\n")


if __name__ == "__main__":
    main()
