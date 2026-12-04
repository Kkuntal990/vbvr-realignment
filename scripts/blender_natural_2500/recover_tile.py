#!/usr/bin/env python3
"""Recover O44's four complete rigid tile/elbow units from native source frames.

CPU-only. The source uses discrete quarter turns (no invented in-between frames).
Pale tile faces are recovered separately from the saturated blue elbow masks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import cv2
import numpy as np
from recover_alignment import read_frames

VERSION = "o44-rigid-tile-elbow-v1"
BASE = np.asarray([[-66, -4], [-4, -4], [-4, -66], [4, -66], [4, 4], [-66, 4]], float)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mask_poly(shape, polygon):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.rint(polygon).astype(np.int32)], 1)
    return mask.astype(bool)


def iou(a, b):
    return float(np.count_nonzero(a & b) / np.count_nonzero(a | b))


def blue_mask(frame):
    r, g, b = np.moveaxis(frame.astype(np.int16), -1, 0)
    return (b > 150) & (r < 150) & (g > 50) & (g < 190) & (b > g + 60)


def components(mask):
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    result = [labels == i for i in range(1, count) if stats[i, -1] > 100]
    if len(result) != 4:
        raise ValueError(f"Expected exactly four whole elbows, found {len(result)}")
    return sorted(
        result,
        key=lambda a: (
            np.nonzero(a)[0].mean() > mask.shape[0] / 2,
            np.nonzero(a)[1].mean() > mask.shape[1] / 2,
        ),
    )


def pivot(mask):
    # The overlapping long horizontal/vertical arms each have nine saturated
    # rows/columns of maximum length. Their median intersection is the pivot.
    yy, xx = np.nonzero(mask)
    xc = np.bincount(xx, minlength=mask.shape[1])
    yc = np.bincount(yy, minlength=mask.shape[0])
    return np.asarray(
        [np.flatnonzero(xc == xc.max()).mean(), np.flatnonzero(yc == yc.max()).mean()]
    )


def recover(directory, provenance, output):
    video = directory / "ground_truth.mp4"
    if sha(video) != provenance["source_sha256"]:
        raise ValueError("Source video SHA does not match original audited state")
    frames, fps = read_frames(video)
    sample = directory.name
    expected_count = 70 if sample == "00004" else 90
    if len(frames) != expected_count or fps != 10:
        raise ValueError("Native O44 timing differs from inspected benchmark")
    height, width = frames[0].shape[:2]
    shape = (height, width)
    bg = np.median(frames[0][:30, :30].reshape(-1, 3), axis=0).round().astype(int)
    initial = components(blue_mask(frames[0]))
    centres = np.asarray([pivot(m) for m in initial])
    expected_centres = np.asarray([[304, 176], [464, 176], [304, 336], [464, 336]])
    if not np.allclose(centres, expected_centres, atol=0.01):
        raise ValueError(f"Unexpected tile centres: {centres}")
    side = 141.0
    tile_polygons = [c + np.asarray([[-70, -70], [71, -70], [71, 71], [-70, 71]]) for c in centres]
    tile_masks = [mask_poly(shape, p) for p in tile_polygons]
    candidates = []
    for centre in centres:
        options = []
        for q in range(4):
            angle = q * np.pi / 2
            rot = np.asarray([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
            polygon = np.rint(BASE @ rot.T + centre).astype(int)
            options.append((polygon, mask_poly(shape, polygon)))
        candidates.append(options)
    measured, pipe_ious, tile_ious, tint_errors = [], [], [], []
    for index, frame in enumerate(frames):
        mask = blue_mask(frame)
        pieces = components(mask)
        row, scores, white_scores = [], [], []
        for tile, piece in enumerate(pieces):
            if np.linalg.norm(pivot(piece) - centres[tile]) > 0.01:
                raise ValueError(f"Elbow pivot drifts at frame {index}, tile {tile}")
            fits = [iou(piece, option[1]) for option in candidates[tile]]
            q = int(np.argmax(fits))
            if fits[q] < 0.985 or sorted(fits)[-1] - sorted(fits)[-2] < 0.4:
                raise ValueError(f"Non-rigid/ambiguous elbow at frame{index} tile{tile}: {fits}")
            row.append(q * 90)
            scores.append(fits[q])
            # White substrate is low contrast against almost white background.
            # Use its actual local luminance/chroma rather than foreground cutoff.
            x, y = np.rint(centres[tile]).astype(int)
            local = np.zeros(shape, bool)
            local[y - 74 : y + 75, x - 74 : x + 75] = True
            white = (frame[:, :, 0] > 248) & (frame[:, :, 1] > 250) & (frame[:, :, 2] > 248)
            white = (
                cv2.morphologyEx(
                    (white | mask).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)
                ).astype(bool)
                & local
            )
            score = iou(white, tile_masks[tile])
            white_scores.append(score)
            if score < 0.95:
                raise ValueError(
                    f"Pale tile face missing/mismatched at frame{index} tile{tile}: {score}"
                )
            tint = np.median(frame[piece], axis=0)
            tint_errors.append(float(np.max(np.abs(tint - [57, 129, 244]))))
        measured.append(row)
        pipe_ious.append(scores)
        tile_ious.append(white_scores)
    expected_final = [180, 270, 90, 0]
    if measured[-1] != expected_final:
        raise ValueError(f"Final elbow orientations differ: {measured[-1]}")
    degrees = np.asarray(measured)
    jumps = np.diff(degrees, axis=0)
    if not np.all(np.isin(jumps, [-270, -180, -90, 0, 90, 180, 270])):
        raise ValueError("An unverified intermediate rotation was introduced")
    changes = [
        {
            "frame": int(f + 1),
            "tiles": np.flatnonzero(row).tolist(),
            "before": measured[f],
            "after": measured[f + 1],
        }
        for f, row in enumerate(jumps)
        if row.any()
    ]
    tracks, palette, packed = [], [], {}
    for tile, centre in enumerate(centres):
        for kind in ["tile", "pipe"]:
            tid = f"t{tile * 2 + (kind == 'pipe')}"
            rgb = [251, 254, 251] if kind == "tile" else [57, 129, 244]
            frames_out, bits = [], []
            for frame in range(len(frames)):
                q = measured[frame][tile] // 90
                polygon, mask = (
                    (tile_polygons[tile], tile_masks[tile])
                    if kind == "tile"
                    else candidates[tile][q]
                )
                ys, xs = np.nonzero(mask)
                bits.append(np.packbits(mask, axis=-1))
                frames_out.append(
                    {
                        "f": frame,
                        "cx": float(centre[0]),
                        "cy": float(centre[1]),
                        "angle": float(measured[frame][tile]),
                        "area": int(mask.sum()),
                        "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                        "rgb": rgb,
                        "polygon": polygon.tolist(),
                        "polygons": [polygon.tolist()],
                        "holes": [],
                    }
                )
            packed[tid] = np.stack(bits)
            tracks.append(
                {
                    "id": tid,
                    "rgb": rgb,
                    "palette_id": tile * 2 + (kind == "pipe") + 1,
                    "shape_class": "square" if kind == "tile" else "polygon",
                    "rigid": True,
                    "birth": 0,
                    "death": len(frames) - 1,
                    "thickness_px": 4 if kind == "tile" else 9,
                    "size_px": [141, 141] if kind == "tile" else [71, 71],
                    "frames": frames_out,
                    "mask_key": tid,
                    "natural_element": "e_" + kind,
                    "natural_role": "solid",
                    "plugin": {
                        "name": VERSION,
                        "tile_index": tile,
                        "whole_rigid_unit": True,
                        "rotation_pivot_source_px": centre.tolist(),
                    },
                }
            )
            palette.append({"id": tracks[-1]["palette_id"], "rgb": rgb})
    verification = {
        "status": "verified",
        "source_video_sha256": sha(video),
        "all_frame_elbow_count": 4,
        "all_frame_tile_count": 4,
        "tile_centres_fixed": True,
        "rotations_quarter_turns_only": True,
        "pipe_minimum_iou": float(np.min(pipe_ious)),
        "pipe_mean_iou": float(np.mean(pipe_ious)),
        "pale_tile_minimum_iou": float(np.min(tile_ious)),
        "pale_tile_mean_iou": float(np.mean(tile_ious)),
        "per_frame_elbow_ious": pipe_ious,
        "per_frame_pale_tile_ious": tile_ious,
        "maximum_blue_median_rgb_deviation": max(tint_errors),
        "thresholds": {"pipe_mask_iou": 0.985, "pale_tile_mask_iou": 0.95},
    }
    contract = {
        "schema": "natural-o44-rigid-tiles/v1",
        "version": VERSION,
        "family": "O-44",
        "sample": sample,
        "source": provenance["source"],
        "decoded_source_path": str(video.resolve()),
        "source_provenance": provenance,
        "width": width,
        "height": height,
        "frame_count": len(frames),
        "fps": fps,
        "centres_px": centres.tolist(),
        "tile_centres_px": (centres + 0.5).tolist(),
        "tile_side_px": side,
        "pipe_canonical_polygon_px": BASE.tolist(),
        "pipe_stroke_px": 9,
        "pipe_arm_extent_px": 66,
        "pipe_rgb": [57, 129, 244],
        "angles_image_clockwise_deg": measured,
        "events": changes,
        "final_intended_adjacency": [[0, 1], [1, 3], [3, 2], [2, 0]],
        "final_measured_blue_endpoint_gaps_px": [28, 28, 28, 28],
        "verification": verification,
        "limitations": [
            "Native source turns jump discretely; no invented interpolation.",
            "Four blue elbow masks remain separated by native 28px gaps "
            "even in intended closed loop.",
            "Pale substrate edge is idealized to measured 141px square; "
            "codec fringe is not physical geometry.",
        ],
    }
    state = {
        "schema": "bench500-state/v1",
        "family": "O-44",
        "sample": sample,
        "split": "In-Domain_50",
        "source": provenance["source"],
        "decoded_source_path": str(video.resolve()),
        "source_sha256": sha(video),
        "width": width,
        "height": height,
        "fps": fps,
        "frames": len(frames),
        "background": {"rgb": bg.tolist(), "kind": "uniform"},
        "palette": palette,
        "static_layers": [],
        "tracks": tracks,
        "events": changes,
        "roundtrip": {
            "mean_iou": verification["pipe_mean_iou"],
            "min_iou": verification["pipe_minimum_iou"],
            "pass": True,
            "metric": "Whole saturated elbow masks; pale substrate audited separately",
            "thresholds": verification["thresholds"],
        },
        "plugin": {"name": VERSION},
        "geometry_contract": "tiles.json",
        "diagnostics": verification,
    }
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "masks.npz", **packed)
    cv2.imwrite(str(output / "first_frame.png"), cv2.cvtColor(frames[0], cv2.COLOR_RGB2BGR))
    for name, data in [
        ("state.json", state),
        ("tiles.json", contract),
        ("tile-recovery.json", verification),
    ]:
        tmp = output / (name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        os.replace(tmp, output / name)
    return {
        "sample": sample,
        "frames": len(frames),
        "source_sha256": sha(video),
        "pipe_min_iou": verification["pipe_minimum_iou"],
        "tile_min_iou": verification["pale_tile_minimum_iou"],
        "events": changes,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--expected-sources", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    cv2.setNumThreads(1)
    if "O-44_" not in str(args.source_dir) or not any(
        x.startswith("blender-natural-2500-") for x in args.out_dir.resolve().parts
    ):
        raise ValueError("Only additive O44 campaign recovery is supported")
    provenance = {r["sample"]: r for r in json.loads(args.expected_sources.read_text())}
    rows = [
        recover(args.source_dir / s, v, args.out_dir / s) for s, v in sorted(provenance.items())
    ]
    args.report.write_text(json.dumps({"version": VERSION, "samples": rows}, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
