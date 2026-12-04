#!/usr/bin/env python3
"""Recover G-3's six rigid pieces from source pixels, including hidden contours.

The initial and final nonoverlapping holds identify the six pieces. Source-frame
foreground changes determine the motion interval; a shared linear translation is
then checked on every frame. Overlap boundary pixels determine a constant painter
order. The published state has six full rigid tracks and no codec-fragment actors.
This CPU-only recovery does not render Blender or change the benchmark sources.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

VERSION = "g3-six-rigid-pieces-v1"
MEAN_IOU_MIN = 0.93
MIN_IOU_MIN = 0.85


def read_frames(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode the actual source clip at native size and timing."""
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open {path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames = []
    while True:
        okay, frame = capture.read()
        if not okay:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    capture.release()
    if len(frames) < 3:
        raise RuntimeError("Insufficient source frames")
    return frames, fps


def foreground(frame: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Segment complete coloured pieces and their dark rims from a uniform field."""
    return np.max(np.abs(frame.astype(np.int16) - background.astype(np.int16)), axis=2) > 40


def component_records(frame: np.ndarray, mask: np.ndarray) -> list[dict[str, Any]]:
    """Identify complete pieces in a hold frame without splitting outline from fill."""
    count, labels, statistics, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    pieces = []
    for label in range(1, count):
        x, y, w, h, area = map(int, statistics[label])
        if area < mask.size * 0.001:
            continue
        patch_mask = labels[y : y + h, x : x + w] == label
        patch = frame[y : y + h, x : x + w].copy()
        inner = cv2.erode(patch_mask.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        colour = np.median(patch[inner], axis=0).round().astype(int)
        fill_ratio = area / (w * h)
        shape = "square" if fill_ratio > 0.92 else "disc" if fill_ratio > 0.68 else "triangle"
        ys, xs = np.nonzero(patch_mask)
        pieces.append(
            {
                "origin": np.array([x, y], dtype=int),
                "size": np.array([w, h], dtype=int),
                "area": area,
                "mask": patch_mask,
                "rgb_patch": patch,
                "colour": colour,
                "shape": shape,
                "offset_centre": np.array([xs.mean(), ys.mean()]),
            }
        )
    if len(pieces) != 6:
        raise RuntimeError(f"Expected six separate hold-frame pieces, recovered {len(pieces)}")
    counts = {
        shape: sum(p["shape"] == shape for p in pieces) for shape in {p["shape"] for p in pieces}
    }
    if sorted(counts.values()) != [3, 3]:
        raise RuntimeError(f"Expected two shape classes with three sizes each: {counts}")
    return pieces


def match_endpoints(first: list[dict], last: list[dict]) -> tuple[tuple[int, ...], dict]:
    """Match endpoints by invariant profile, size and colour, not final answer order."""
    costs = np.zeros((6, 6), float)
    for i, a in enumerate(first):
        for j, b in enumerate(last):
            costs[i, j] = (
                1e4 * (a["shape"] != b["shape"])
                + 100 * np.abs(a["size"] - b["size"]).sum()
                + abs(a["area"] - b["area"]) / max(a["area"], b["area"])
                + np.linalg.norm(a["colour"] - b["colour"]) / 255
            )
    ranked = sorted(
        (sum(costs[i, order[i]] for i in range(6)), order)
        for order in itertools.permutations(range(6))
    )
    best, assignment = ranked[0]
    margin = ranked[1][0] - best
    if best > 1 or margin < 1:
        raise RuntimeError(
            f"Endpoint matching is not unique and exact: cost={best}, margin={margin}"
        )
    for i, j in enumerate(assignment):
        first[i]["end_origin"] = last[j]["origin"]
    return assignment, {"cost": float(best), "next_assignment_margin": float(margin)}


def predict_origins(
    pieces: list[dict], frame: int, start: int, end: int, mode: str
) -> list[np.ndarray]:
    """Translate intact templates along the source's candidate straight-line timing."""
    progress = float(np.clip((frame - start) / (end - start), 0, 1))
    rounding = np.rint if mode == "round" else np.floor
    return [
        rounding(p["origin"] + (p["end_origin"] - p["origin"]) * progress).astype(int)
        for p in pieces
    ]


def union_mask(shape: tuple[int, int], pieces: list[dict], origins: list[np.ndarray]) -> np.ndarray:
    """Compose the visible foreground union; overlap does not duplicate or erase pieces."""
    result = np.zeros(shape, bool)
    for p, (x, y) in zip(pieces, origins, strict=True):
        w, h = p["size"]
        if x < 0 or y < 0 or x + w > shape[1] or y + h > shape[0]:
            raise RuntimeError("Recovered rigid object leaves source frame")
        result[y : y + h, x : x + w] |= p["mask"]
    return result


def iou(a: np.ndarray, b: np.ndarray) -> float:
    """Foreground intersection-over-union, including correctly occluded regions."""
    return float(np.count_nonzero(a & b) / max(1, np.count_nonzero(a | b)))


def infer_motion(pieces: list[dict], masks: list[np.ndarray]) -> tuple[int, int, str, dict]:
    """Measure hold boundaries and select quantisation by all-frame source agreement."""
    change = [0] + [
        int(np.count_nonzero(a ^ b)) for a, b in zip(masks[:-1], masks[1:], strict=True)
    ]
    bar = max(64, int(masks[0].sum() * 0.002))
    moving = [f for f, count in enumerate(change) if count > bar]
    if not moving:
        raise RuntimeError("No motion measured")
    start, end = min(moving) - 1, max(moving)
    if moving != list(range(start + 1, end + 1)):
        raise RuntimeError("Source does not have one continuous motion interval")
    candidates = []
    for mode in ("floor", "round"):
        scores = [
            iou(mask, union_mask(mask.shape, pieces, predict_origins(pieces, f, start, end, mode)))
            for f, mask in enumerate(masks)
        ]
        candidates.append((float(np.mean(scores)), mode, scores))
    mean, mode, scores = max(candidates)
    if mean < MEAN_IOU_MIN or min(scores) < MIN_IOU_MIN:
        raise RuntimeError(
            f"Straight rigid model failed actual source pixels: mean={mean}, min={min(scores)}"
        )
    return (
        start,
        end,
        mode,
        {
            "measured_motion_start_frame": start + 1,
            "measured_motion_end_frame": end,
            "start_hold_last_frame": start,
            "final_hold_first_frame": end + 1,
            "rounding": mode,
            "change_threshold_pixels": bar,
            "adjacent_foreground_changes": change,
            "per_frame_foreground_iou": scores,
            "mean_iou": mean,
            "min_iou": min(scores),
            "worst_frame": int(np.argmin(scores)),
            "alternative_quantisation_mean_iou": {m: score for score, m, _ in candidates},
        },
    )


def overlap_slices(a: dict, ao: np.ndarray, b: dict, bo: np.ndarray) -> tuple | None:
    """Return shared-frame and local-template slices for two candidate footprints."""
    lo = np.maximum(ao, bo)
    hi = np.minimum(ao + a["size"], bo + b["size"])
    if np.any(hi <= lo):
        return None
    x0, y0 = lo
    x1, y1 = hi
    aa = (slice(y0 - ao[1], y1 - ao[1]), slice(x0 - ao[0], x1 - ao[0]))
    bb = (slice(y0 - bo[1], y1 - bo[1]), slice(x0 - bo[0], x1 - bo[0]))
    return (slice(y0, y1), slice(x0, x1)), aa, bb


def infer_paint_order(
    frames: list[np.ndarray], pieces: list[dict], positions: list[list[np.ndarray]]
) -> tuple[tuple[int, ...], dict]:
    """Use source colour and outline pixels where two full templates overlap."""
    # penalty[i,j] is the observed colour error if i is BELOW j; compare both
    # possibilities only on the same overlap pixels, rejecting hidden third-party pixels.
    penalty = np.zeros((6, 6), float)
    evidence_pixels = np.zeros((6, 6), int)
    for frame, origins in zip(frames, positions, strict=True):
        for i, j in itertools.combinations(range(6), 2):
            region = overlap_slices(pieces[i], origins[i], pieces[j], origins[j])
            if region is None:
                continue
            world, aa, bb = region
            active = pieces[i]["mask"][aa] & pieces[j]["mask"][bb]
            if not active.any():
                continue
            first = pieces[i]["rgb_patch"][aa].astype(np.int16)
            second = pieces[j]["rgb_patch"][bb].astype(np.int16)
            observed = frame[world].astype(np.int16)
            informative = active & (np.max(np.abs(first - second), axis=2) >= 30)
            err_i = np.mean(np.abs(observed - first), axis=2)
            err_j = np.mean(np.abs(observed - second), axis=2)
            informative &= np.minimum(err_i, err_j) < 24
            if not informative.any():
                continue
            penalty[i, j] += float(err_j[informative].sum())
            penalty[j, i] += float(err_i[informative].sum())
            evidence_pixels[i, j] += int(informative.sum())
            evidence_pixels[j, i] = evidence_pixels[i, j]
    candidates = sorted(
        (sum(penalty[i, j] for pos, i in enumerate(order) for j in order[pos + 1 :]), order)
        for order in itertools.permutations(range(6))
    )
    best_error, order = candidates[0]
    ambiguous = []
    for i, j in itertools.combinations(range(6), 2):
        count = int(evidence_pixels[i, j])
        if count == 0:
            ambiguous.append(
                {
                    "pieces": [i, j],
                    "reason": (
                        "No informative mutual occlusion in this clip; "
                        "their relative order is unobservable and immaterial."
                    ),
                }
            )
        elif abs(penalty[i, j] - penalty[j, i]) / count < 3:
            ambiguous.append(
                {
                    "pieces": [i, j],
                    "reason": "Weak colour/outline evidence for relative order.",
                    "pixels": count,
                }
            )
    return order, {
        "back_to_front_source_piece_indices": list(order),
        "pairwise_colour_error": penalty.tolist(),
        "pairwise_informative_pixels": evidence_pixels.tolist(),
        "best_order_error": float(best_error),
        "unobservable_or_weak_pairs": ambiguous,
    }


def check_composite(
    frames: list[np.ndarray],
    pieces: list[dict],
    positions: list[list[np.ndarray]],
    order: tuple[int, ...],
    background: np.ndarray,
) -> dict:
    """Validate painter-composited template colours, independently of foreground IoU."""
    mae, agreement = [], []
    for frame, origins in zip(frames, positions, strict=True):
        predicted = np.empty_like(frame)
        predicted[:] = background
        foreground_union = np.zeros(frame.shape[:2], bool)
        for i in order:
            piece, (x, y) = pieces[i], origins[i]
            w, h = piece["size"]
            target = predicted[y : y + h, x : x + w]
            target[piece["mask"]] = piece["rgb_patch"][piece["mask"]]
            foreground_union[y : y + h, x : x + w] |= piece["mask"]
        # Codec fringes around the silhouette are excluded here because their motion
        # accuracy is checked by the independent all-foreground IoU metric.
        interior = cv2.erode(foreground_union.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        error = np.mean(np.abs(predicted.astype(np.int16) - frame.astype(np.int16)), axis=2)[
            interior
        ]
        mae.append(float(error.mean()))
        agreement.append(float((error < 30).mean()))
    return {
        "per_frame_foreground_rgb_mae": mae,
        "mean_foreground_rgb_mae": float(np.mean(mae)),
        "max_foreground_rgb_mae": max(mae),
        "per_frame_colour_agreement_fraction": agreement,
        "min_colour_agreement_fraction": min(agreement),
        "colour_error_threshold_255": 30,
        "pass": min(agreement) >= 0.93,
    }


def contour(mask: np.ndarray) -> list[list[int]]:
    """Keep the measured external contour, with no topology-changing simplification."""
    contours, _ = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if len(contours) != 1:
        raise RuntimeError("A rigid template has more than one component")
    return contours[0].reshape(-1, 2).astype(int).tolist()


def recover_clip(source_dir: Path, state_dir: Path | None, out_dir: Path) -> dict[str, Any]:
    """Recover, validate, and atomically publish one G-3 state; report ambiguity honestly."""
    source_dir, out_dir = Path(source_dir), Path(out_dir)
    video = source_dir / "ground_truth.mp4"
    sample = source_dir.name
    if "G-3_" not in str(source_dir):
        raise ValueError("This recovery is specific to G-3 stable sorting")
    frames, fps = read_frames(video)
    height, width = frames[0].shape[:2]
    background = np.median(frames[0][:50, :50].reshape(-1, 3), axis=0).astype(np.uint8)
    masks = [foreground(frame, background) for frame in frames]
    pieces, final_pieces = (
        component_records(frames[0], masks[0]),
        component_records(frames[-1], masks[-1]),
    )
    assignment, match_report = match_endpoints(pieces, final_pieces)
    start, end, rounding, motion = infer_motion(pieces, masks)
    positions = [predict_origins(pieces, f, start, end, rounding) for f in range(len(frames))]
    order, paint_report = infer_paint_order(frames, pieces, positions)
    composite = check_composite(frames, pieces, positions, order, background)
    if not composite["pass"]:
        raise RuntimeError(
            "Painter-composited colour agreement failed: "
            f"{composite['min_colour_agreement_fraction']}"
        )
    tracks, packed = [], {}
    palette = [
        {
            "id": 0,
            "rgb": background.astype(int).tolist(),
            "frac": float(1 - np.mean([m.mean() for m in masks])),
        }
    ]
    for track_index, piece_index in enumerate(order):
        piece = pieces[piece_index]
        w, h = map(int, piece["size"])
        template = np.asarray(contour(piece["mask"]), dtype=int)
        records = []
        bitmasks = np.zeros((len(frames), height, (width + 7) // 8), np.uint8)
        for f, locations in enumerate(positions):
            x, y = locations[piece_index]
            full = np.zeros((height, width), np.uint8)
            full[y : y + h, x : x + w] = piece["mask"]
            bitmasks[f] = np.packbits(full, axis=-1)
            centre = locations[piece_index] + piece["offset_centre"]
            records.append(
                {
                    "f": f,
                    "cx": round(float(centre[0]), 6),
                    "cy": round(float(centre[1]), 6),
                    "angle": 0.0,
                    "area": int(piece["mask"].sum()),
                    "bbox": [int(x), int(y), int(x + w - 1), int(y + h - 1)],
                    "rgb": piece["colour"].tolist(),
                    "polygon": (template + [x, y]).tolist(),
                }
            )
        tid = f"t{track_index}"
        packed[tid] = bitmasks
        packed[tid + "_template_rgb"] = piece["rgb_patch"]
        tracks.append(
            {
                "id": tid,
                "rgb": piece["colour"].tolist(),
                "palette_id": track_index + 1,
                "shape_class": piece["shape"],
                "rigid": True,
                "size_px": [w, h],
                "birth": 0,
                "death": len(frames) - 1,
                "thickness_px": 3.0,
                "frames": records,
                "mask_key": tid,
                "plugin": {
                    "name": VERSION,
                    "source_component_index": piece_index,
                    "full_silhouette_through_occlusion": True,
                    "constant_painter_order": track_index,
                },
            }
        )
        palette.append(
            {
                "id": track_index + 1,
                "rgb": piece["colour"].tolist(),
                "frac": float(piece["area"] / (width * height)),
            }
        )
    source_sha = hashlib.sha256(video.read_bytes()).hexdigest()
    old = None
    if state_dir is not None and (Path(state_dir) / "state.json").is_file():
        old = json.loads((Path(state_dir) / "state.json").read_text())
    state = {
        "schema": "bench500-state/v1",
        "family": "G-3",
        "sample": sample,
        "split": "In-Domain_50",
        "source": str(video.resolve()),
        "source_sha256": source_sha,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": len(frames),
        "background": {"rgb": background.astype(int).tolist(), "kind": "uniform"},
        "palette": palette,
        "static_layers": [],
        "tracks": tracks,
        "events": [
            {"f": start + 1, "kind": "move", "tracks": [t["id"] for t in tracks]},
            {"f": end, "kind": "stop", "tracks": [t["id"] for t in tracks]},
        ],
        "roundtrip": {
            "mean_iou": motion["mean_iou"],
            "min_iou": motion["min_iou"],
            "worst_frame": motion["worst_frame"],
            "pass": True,
            "dynamic_mean_iou": motion["mean_iou"],
            "dynamic_min_iou": motion["min_iou"],
            "mean_abs_err": composite["mean_foreground_rgb_mae"],
            "metric": (
                "source foreground versus painter-composited full rigid templates; "
                "colour agreement checked separately"
            ),
            "thresholds": {"mean_iou": MEAN_IOU_MIN, "min_iou": MIN_IOU_MIN},
        },
        "diagnostics": {
            "recovery_version": VERSION,
            "rigid_identity_count": 6,
            "motion": motion,
            "paint_order": paint_report,
            "colour_composite": composite,
            "matching": match_report,
        },
    }
    final_order = sorted(range(6), key=lambda i: pieces[i]["end_origin"][0])
    final_groups = [pieces[i]["shape"] for i in final_order]
    ranks_ok = all(
        pieces[a]["area"] < pieces[b]["area"]
        for group in [final_order[:3], final_order[3:]]
        for a, b in zip(group[:-1], group[1:], strict=True)
    )
    if len(set(final_groups[:3])) != 1 or len(set(final_groups[3:])) != 1 or not ranks_ok:
        raise RuntimeError(
            "Recovered final row does not preserve two shape groups with increasing sizes"
        )
    report = {
        "version": VERSION,
        "family": "G-3",
        "sample": sample,
        "source": str(video.resolve()),
        "source_sha256": source_sha,
        "output": str(out_dir.resolve()),
        "status": "verified",
        "published": True,
        "source_frames": len(frames),
        "source_fps": fps,
        "rigid_tracks": 6,
        "source_static_layers_before": len(old["static_layers"]) if old else None,
        "source_tracks_before": len(old["tracks"]) if old else None,
        "endpoint_assignment": list(assignment),
        "endpoint_matching": match_report,
        "final_order_source_component_indices": final_order,
        "final_shape_order": final_groups,
        "within_group_ascending_size": ranks_ok,
        "motion": motion,
        "paint_order": paint_report,
        "colour_composite": composite,
        "limitations": [
            "Relative paint order is not observable for pairs that never overlap; "
            "a compatible fixed order is used.",
            "The exact hold templates are translated as rigid bodies; this models source "
            "image trajectories, not physical forces.",
            "Blender must preserve the recorded paint order and full silhouettes. "
            "No new visual realism claim is made.",
        ],
    }
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{sample}-rigid-", dir=out_dir.parent) as tmp:
        staged = Path(tmp)
        np.savez_compressed(staged / "masks.npz", **packed)
        (staged / "rigid-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
        cv2.imwrite(str(staged / "first_frame.png"), cv2.cvtColor(frames[0], cv2.COLOR_RGB2BGR))
        (staged / "state.json").write_text(json.dumps(state, indent=2) + "\n")
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in ("masks.npz", "rigid-recovery.json", "first_frame.png", "state.json"):
            os.replace(staged / name, out_dir / name)
    return report


def prepare(source_dir: Path, state_dir: Path | None, out_dir: Path) -> dict[str, Any]:
    """Caller-compatible entry point for one actual benchmark sample."""
    return recover_clip(source_dir, state_dir, out_dir)


def main() -> int:
    """Run one sample or the five-sample G-3 family and write a measured report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    samples = (
        [args.source_dir]
        if (args.source_dir / "ground_truth.mp4").is_file()
        else sorted(p.parent for p in args.source_dir.glob("*/ground_truth.mp4"))
    )
    if not samples:
        parser.error("No source clips found")
    results = []
    for source in samples:
        old = (
            args.state_dir / source.name if args.state_dir and len(samples) > 1 else args.state_dir
        )
        output = args.out_dir / source.name if len(samples) > 1 else args.out_dir
        try:
            result = prepare(source, old, output)
            print(
                json.dumps(
                    {
                        "sample": source.name,
                        "status": result["status"],
                        "mean_iou": result["motion"]["mean_iou"],
                        "min_iou": result["motion"]["min_iou"],
                        "colour_agreement": result["colour_composite"][
                            "min_colour_agreement_fraction"
                        ],
                    }
                ),
                flush=True,
            )
        except Exception as error:
            result = {
                "sample": source.name,
                "status": "failed",
                "published": False,
                "error": repr(error),
            }
            print(json.dumps(result), flush=True)
        results.append(result)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps({"version": VERSION, "results": results}, indent=2) + "\n"
        )
    return 0 if all(r["status"] == "verified" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
