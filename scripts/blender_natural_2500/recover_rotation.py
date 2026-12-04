#!/usr/bin/env python3
"""Source-pixel recovery of G25 full rotating pieces and stationary target ink."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import tempfile
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

from recover_rigid import foreground, iou, read_frames

VERSION = "g25-whole-rigid-rotation-v1"
MEAN_MIN, FRAME_MIN = 0.93, 0.85


def largest_contour(mask):
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise ValueError("Missing piece contour")
    return max(contours, key=cv2.contourArea).reshape(-1, 2).astype(float)


def polygon(mask, expected_vertices=None):
    c = largest_contour(mask).astype(np.float32).reshape(-1, 1, 2)
    perimeter = cv2.arcLength(c, True)
    for tolerance in (0.022, 0.025, 0.03, 0.035, 0.04):
        result = cv2.approxPolyDP(c, perimeter * tolerance, True).reshape(-1, 2).astype(float)
        if expected_vertices is None or len(result) == expected_vertices:
            return result
    raise ValueError(f"Cannot identify {expected_vertices} registration corners")


def centre(mask):
    y, x = np.nonzero(mask)
    if not len(x):
        raise ValueError("Empty piece mask")
    return np.array([x.mean(), y.mean()])


def rotation(angle):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    return np.array([[c, -s], [s, c]])


def affine(piece, pose):
    r = rotation(pose[2])
    return np.column_stack((r, pose[:2] - r @ piece["core_centre"]))


def initial_pieces(frame, mask):
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    pieces = []
    for index in range(1, n):
        if stats[index, cv2.CC_STAT_AREA] < 1500:
            continue
        body = labels == index
        inside = cv2.erode(body.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        if inside.sum() < 200:
            continue  # Large hollow target circles are ink, never extra bodies.
        rgb = np.median(frame[inside], axis=0).round().astype(int)
        core = body & (np.max(np.abs(frame.astype(int) - rgb), axis=2) < 30)
        vertices = polygon(core)
        count = len(vertices)
        shape = {3: "triangle", 4: "square", 6: "polygon"}.get(count, "disc")
        if shape == "disc" and count < 7:
            raise RuntimeError(f"Unknown source profile with {count} vertices")
        pieces.append(
            {
                "mask": body,
                "core": core,
                "core_centre": centre(core),
                "body_centre": centre(body),
                "vertices": vertices,
                "rgb": rgb,
                "shape": shape,
                "symmetry_period": {3: 120, 4: 90, 6: 60}.get(count),
                "source_index": index,
            }
        )
    return sorted(pieces, key=lambda p: (p["core_centre"][1], p["core_centre"][0]))


def colour_masks(frames, piece):
    return [np.max(np.abs(frame.astype(np.int16) - piece["rgb"]), axis=2) < 30 for frame in frames]


def fit_pose(piece, observed):
    """Register the fixed initial silhouette; geometry is never resized or rebuilt."""
    observed_centre = centre(observed)
    if piece["shape"] == "disc":
        return np.r_[observed_centre, 0.0], {"angle_observable": False, "fit": "circular centroid"}
    first = piece["vertices"]
    target = polygon(observed, len(first))
    if len(first) != len(target):
        raise ValueError(f"Visible polygon vertex count differs: {len(first)} vs {len(target)}")
    choices = []
    a = first - first.mean(axis=0)
    for shift in range(len(target)):
        b = np.roll(target, shift, axis=0) - target.mean(axis=0)
        u, _, vt = np.linalg.svd(a.T @ b)
        r = vt.T @ u.T
        if np.linalg.det(r) < 0:
            continue
        angle = float(np.degrees(np.arctan2(r[1, 0], r[0, 0])))
        period = piece["symmetry_period"]
        angle = (angle + period / 2) % period - period / 2
        choices.append((float(np.mean(np.sum((a @ r.T - b) ** 2, axis=1))), angle))
    _, angle = min(choices)
    guess = np.r_[observed_centre, angle]
    reference_points = largest_contour(piece["core"])[::2]
    target_points = largest_contour(observed)[::2]
    reference_points = reference_points[
        np.linspace(0, len(reference_points) - 1, min(300, len(reference_points))).astype(int)
    ]
    target_points = target_points[
        np.linspace(0, len(target_points) - 1, min(300, len(target_points))).astype(int)
    ]

    def boundary_distance(mask):
        border = np.zeros(mask.shape, np.uint8)
        points = largest_contour(mask).astype(int)
        border[points[:, 1], points[:, 0]] = 1
        return cv2.distanceTransform(1 - border, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)

    source_distance = boundary_distance(piece["core"])
    target_distance = boundary_distance(observed)

    def residual(pose):
        r = rotation(pose[2])
        forward = (reference_points - piece["core_centre"]) @ r.T + pose[:2]
        reverse = (target_points - pose[:2]) @ r + piece["core_centre"]
        return np.r_[
            map_coordinates(
                target_distance, forward[:, ::-1].T, order=1, mode="constant", cval=100
            ),
            map_coordinates(
                source_distance, reverse[:, ::-1].T, order=1, mode="constant", cval=100
            ),
        ]

    result = least_squares(
        residual,
        guess,
        bounds=(guess - [2, 2, 3], guess + [2, 2, 3]),
        loss="soft_l1",
        max_nfev=60,
        diff_step=0.002,
    )
    return result.x, {
        "angle_observable": True,
        "mean_boundary_residual_px": float(np.mean(residual(result.x))),
        "symmetry_period_deg": piece["symmetry_period"],
    }


def motion_intervals(masks):
    changes = [0] + [
        int(np.count_nonzero(a ^ b)) for a, b in zip(masks[:-1], masks[1:], strict=True)
    ]
    threshold = max(64, int(masks[0].sum() * 0.004))
    moving = [i for i, change in enumerate(changes) if change > threshold]
    groups = []
    for frame in moving:
        if groups and groups[-1][-1] == frame - 1:
            groups[-1].append(frame)
        else:
            groups.append([frame])
    if len(groups) != 2:
        raise RuntimeError(
            f"Expected separately observed rotation and translation intervals: {groups}"
        )
    return groups, {
        "adjacent_foreground_changes": changes,
        "threshold_pixels": threshold,
        "intervals": groups,
    }


def recover_poses(frames, pieces, groups):
    rotating, translating = groups
    anchor = translating[0] - 1
    for piece in pieces:
        masks = colour_masks(frames, piece)
        fits = []
        # Fit every unobstructed rotation frame and the unobstructed endpoint.
        poses = np.tile(np.r_[piece["core_centre"], 0.0], (len(frames), 1))
        for frame in rotating:
            poses[frame], evidence = fit_pose(piece, masks[frame])
            fits.append({"frame": frame, **evidence})
        final_rotation, evidence = fit_pose(piece, masks[anchor])
        fits.append({"frame": anchor, **evidence})
        endpoint, endpoint_evidence = fit_pose(piece, masks[-1])
        # Rotation has finished before the measured horizontal move begins.
        angle = final_rotation[2]
        if piece["symmetry_period"] is not None:
            delta = (endpoint[2] - angle + piece["symmetry_period"] / 2) % piece[
                "symmetry_period"
            ] - piece["symmetry_period"] / 2
            if abs(delta) > 2:
                raise RuntimeError(f"Orientation changed during source translation: {delta}")
        horizontal_error = float(abs(endpoint[1] - final_rotation[1]))
        if horizontal_error > 2:
            raise RuntimeError(
                f"Source endpoint does not retain horizontal height: {horizontal_error}"
            )
        for frame in range(rotating[-1], len(frames)):
            progress = float(np.clip((frame - anchor) / (translating[-1] - anchor), 0, 1))
            poses[frame] = [
                final_rotation[0] + (endpoint[0] - final_rotation[0]) * progress,
                final_rotation[1],
                angle,
            ]
        piece.update(
            poses=poses,
            pose_fits=fits,
            endpoint_fit=endpoint_evidence,
            horizontal_endpoint_residual_px=horizontal_error,
        )


def warp_piece(piece, frame, shape, source_frame):
    matrix = affine(piece, piece["poses"][frame])
    size = (shape[1], shape[0])
    mask = cv2.warpAffine(piece["mask"].astype(np.uint8), matrix, size, flags=cv2.INTER_NEAREST) > 0
    rgb = cv2.warpAffine(
        source_frame, matrix, size, flags=cv2.INTER_LINEAR, borderValue=(252, 252, 252)
    )
    return mask, rgb


def mask_record(mask):
    ys, xs = np.nonzero(mask)
    contours, _ = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    polygons = [c.reshape(-1, 2).astype(int).tolist() for c in contours if len(c) >= 3]
    polygons.sort(key=len, reverse=True)
    return {
        "cx": float(xs.mean()),
        "cy": float(ys.mean()),
        "area": int(mask.sum()),
        "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "polygon": polygons[0] if polygons else [],
        "polygons": polygons,
    }


def publish_state(
    source_dir,
    state_dir,
    out_dir,
    frames,
    background,
    pieces,
    silhouettes,
    textures,
    dashes,
    order,
    report,
):
    """Publish masks and provenance before state.json, after all measured checks pass."""
    original = None
    if state_dir is not None and (Path(state_dir) / "state.json").is_file():
        original = json.loads((Path(state_dir) / "state.json").read_text())
        if original["source_sha256"] != report["source_sha256"]:
            raise ValueError("Local benchmark video differs from prior source-state hash")
    count = len(frames)
    h, w = frames[0].shape[:2]
    ink = np.logical_or.reduce(dashes)
    ink_rgb = np.median(frames[0][ink], axis=0).round().astype(int).tolist()
    packed, static_layers, tracks = {}, [], []
    palette = [{"id": 0, "rgb": background.astype(int).tolist()}, {"id": 1, "rgb": ink_rgb}]
    for index, mask in enumerate(dashes):
        sid = f"s{index}"
        packed[sid] = np.packbits(mask, axis=-1)[None]
        static_layers.append(
            {
                "id": sid,
                "rgb": ink_rgb,
                "palette_id": 1,
                "shape_class": "polyline",
                "thickness_px": 2.0,
                "mask_key": sid,
                **mask_record(mask),
                "natural_element": "e_target_outline",
                "natural_role": "mark",
                "plugin": {
                    "name": VERSION,
                    "stationary_target_ink": True,
                    "corresponding_track": f"t{order.index(index)}",
                    "retained_through_final_occlusion": True,
                },
            }
        )
    roles = {
        "square": "e_piece_square",
        "triangle": "e_piece_triangle",
        "disc": "e_piece_disc",
        "polygon": "e_piece_hexagon",
    }
    for track_index, piece_index in enumerate(order):
        piece = pieces[piece_index]
        tid = f"t{track_index}"
        packed[tid] = np.stack([np.packbits(mask, axis=-1) for mask in silhouettes[piece_index]])
        records = []
        for frame, mask in enumerate(silhouettes[piece_index]):
            item = mask_record(mask)
            matrix = affine(piece, piece["poses"][frame])
            rigid_centre = matrix[:, :2] @ piece["body_centre"] + matrix[:, 2]
            item.update(
                f=frame,
                cx=float(rigid_centre[0]),
                cy=float(rigid_centre[1]),
                angle=float(piece["poses"][frame, 2]),
                rgb=piece["rgb"].tolist(),
            )
            records.append(item)
        first_bbox = records[0]["bbox"]
        tracks.append(
            {
                "id": tid,
                "rgb": piece["rgb"].tolist(),
                "palette_id": track_index + 2,
                "shape_class": piece["shape"],
                "rigid": True,
                "birth": 0,
                "death": count - 1,
                "thickness_px": 3.0,
                "size_px": [first_bbox[2] - first_bbox[0] + 1, first_bbox[3] - first_bbox[1] + 1],
                "frames": records,
                "mask_key": tid,
                "natural_element": roles[piece["shape"]],
                "natural_role": "solid",
                "plugin": {
                    "name": VERSION,
                    "fixed_initial_template": True,
                    "full_silhouette_through_occlusion": True,
                    "source_component_index": piece_index,
                    "constant_painter_order": track_index,
                    "rim_merged_into_body": True,
                },
            }
        )
        palette.append({"id": track_index + 2, "rgb": piece["rgb"].tolist()})
    rotating, translating = report["timing"]["intervals"]
    report.update(
        status="verified",
        published=True,
        output=str(out_dir.resolve()),
        source_video=str((source_dir / "ground_truth.mp4").resolve()),
        strict_roundtrip_pass=True,
        source_tracks_before=len(original.get("tracks", [])) if original else None,
        source_static_layers_before=len(original.get("static_layers", [])) if original else None,
        thresholds={"mean_iou": MEAN_MIN, "min_iou": FRAME_MIN, "colour_agreement": 0.93},
        target_ink_pixels=int(ink.sum()),
        target_ink_assigned_exactly_once=bool(
            np.array_equal(sum(d.astype(int) for d in dashes), ink)
        ),
        all_piece_identities_present_all_native_frames=True,
        limitations=[
            "Rigid image trajectories are recovered from the decoded clip, not a force simulation.",
            "Disc orientation is unobservable and kept at zero; regular polygons are registered modulo their rotational symmetry using the smallest equivalent angle.",
            "The grey source rim is part of each complete body; it is not a separate physical object.",
            "Stationary target ink persists beneath arriving bodies. The renderer must retain original painter order and masks through crossings.",
            "Nonoverlapping piece pairs have no observable painter-order constraint.",
        ],
    )
    state = {
        "schema": "bench500-state/v1",
        "family": "G-25",
        "sample": source_dir.name,
        "split": "In-Domain_50",
        "source": str((source_dir / "ground_truth.mp4").resolve()),
        "source_sha256": report["source_sha256"],
        "width": w,
        "height": h,
        "fps": report["source_fps"],
        "frames": count,
        "background": {"rgb": background.astype(int).tolist(), "kind": "uniform"},
        "palette": palette,
        "static_layers": static_layers,
        "tracks": tracks,
        "events": [
            {"f": rotating[0], "kind": "rotate", "tracks": [t["id"] for t in tracks]},
            {"f": rotating[-1], "kind": "rotation_stop", "tracks": [t["id"] for t in tracks]},
            {"f": translating[0], "kind": "move", "tracks": [t["id"] for t in tracks]},
            {"f": translating[-1], "kind": "stop", "tracks": [t["id"] for t in tracks]},
        ],
        "roundtrip": {
            "mean_iou": report["mean_iou"],
            "min_iou": report["min_iou"],
            "worst_frame": int(np.argmin(report["per_frame_iou"])),
            "pass": True,
            "dynamic_mean_iou": report["mean_iou"],
            "dynamic_min_iou": report["min_iou"],
            "mean_abs_err": report["mean_rgb_mae"],
            "metric": "Decoded source foreground vs complete rigid templates plus stationary target ink; painter-composited colour agreement independently checked",
            "thresholds": report["thresholds"],
        },
        "diagnostics": {
            "recovery_version": VERSION,
            "rigid_piece_count": len(pieces),
            "target_outline_count": len(dashes),
            "timing": report["timing"],
            "paint_order": list(order),
            "per_frame_foreground_iou": report["per_frame_iou"],
            "min_colour_agreement": report["min_colour_agreement"],
        },
    }
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=f".{source_dir.name}-rotation-", dir=out_dir.parent
    ) as tmp:
        staged = Path(tmp)
        np.savez_compressed(staged / "masks.npz", **packed)
        (staged / "rotation-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
        (staged / "state.json").write_text(json.dumps(state, indent=2) + "\n")
        cv2.imwrite(str(staged / "first_frame.png"), cv2.cvtColor(frames[0], cv2.COLOR_RGB2BGR))
        for label, frame in (("first", 0), ("mid", count // 2), ("last", count - 1)):
            proxy = np.empty_like(frames[frame])
            proxy[:] = background
            proxy[ink] = frames[0][ink]
            for index in order:
                mask = silhouettes[index][frame]
                proxy[mask] = textures[index][frame][mask]
            cv2.imwrite(str(staged / f"proxy_{label}.png"), cv2.cvtColor(proxy, cv2.COLOR_RGB2BGR))
        out_dir.mkdir(parents=True, exist_ok=True)
        for path in sorted(staged.iterdir(), key=lambda p: p.name == "state.json"):
            os.replace(path, out_dir / path.name)


def prepare(source_dir, state_dir, out_dir):
    source_dir, out_dir = Path(source_dir), Path(out_dir)
    if "G-25_" not in str(source_dir):
        raise ValueError("This plugin is specific to G25 rotating then aligning pieces")
    video = source_dir / "ground_truth.mp4"
    frames, fps = read_frames(video)
    h, w = frames[0].shape[:2]
    background = np.median(frames[0][:30, :30].reshape(-1, 3), axis=0).astype(np.uint8)
    observed = [foreground(f, background) for f in frames]
    pieces = initial_pieces(frames[0], observed[0])
    expected_count = int(
        re.search(r"shows (\d+) objects", (source_dir / "prompt.txt").read_text()).group(1)
    )
    if len(pieces) != expected_count:
        raise RuntimeError(
            f"Prompt has {expected_count} pieces; first frame recovered {len(pieces)}"
        )
    groups, timing = motion_intervals(observed)
    recover_poses(frames, pieces, groups)
    silhouettes, textures = [], []
    for piece in pieces:
        rendered = [warp_piece(piece, f, (h, w), frames[0]) for f in range(len(frames))]
        silhouettes.append([r[0] for r in rendered])
        textures.append([r[1] for r in rendered])
    ink = observed[0].copy()
    for piece in pieces:
        ink &= ~piece["mask"]
    distances = []
    for masks in silhouettes:
        edge = np.zeros((h, w), np.uint8)
        points = largest_contour(masks[-1]).astype(int)
        edge[points[:, 1], points[:, 0]] = 1
        distances.append(cv2.distanceTransform(1 - edge, cv2.DIST_L2, cv2.DIST_MASK_PRECISE))
    nearest = np.argmin(distances, axis=0)
    dashes = [ink & (nearest == i) for i in range(len(pieces))]
    max_distance = float(np.min(distances, axis=0)[ink].max())
    if max_distance > 10 or any(not d.any() for d in dashes):
        raise RuntimeError(
            f"Target ink cannot be associated with matching full contours: {max_distance}"
        )
    penalties = np.zeros((len(pieces), len(pieces)))
    overlap_pixels = np.zeros_like(penalties, dtype=int)
    for f, source in enumerate(frames):
        for i, j in itertools.combinations(range(len(pieces)), 2):
            overlap = silhouettes[i][f] & silhouettes[j][f]
            if not overlap.any():
                continue
            err_i = np.mean(
                np.abs(source.astype(np.int16) - textures[i][f].astype(np.int16)), axis=2
            )
            err_j = np.mean(
                np.abs(source.astype(np.int16) - textures[j][f].astype(np.int16)), axis=2
            )
            informative = overlap & (np.minimum(err_i, err_j) < 24)
            penalties[i, j] += err_j[informative].sum()
            penalties[j, i] += err_i[informative].sum()
            overlap_pixels[i, j] += int(informative.sum())
    orders = sorted(
        (sum(penalties[i, j] for k, i in enumerate(order) for j in order[k + 1 :]), order)
        for order in itertools.permutations(range(len(pieces)))
    )
    _, order = orders[0]
    scores, agreement, mae = [], [], []
    for f, source in enumerate(frames):
        predicted = np.empty_like(source)
        predicted[:] = background
        predicted[ink] = frames[0][ink]
        union = ink.copy()
        for i in order:
            mask = silhouettes[i][f]
            predicted[mask] = textures[i][f][mask]
            union |= mask
        scores.append(iou(observed[f], union))
        error = np.mean(np.abs(predicted.astype(np.int16) - source.astype(np.int16)), axis=2)
        agreement.append(float((error[observed[f]] < 30).mean()))
        mae.append(float(error[observed[f]].mean()))
    report = {
        "version": VERSION,
        "family": "G-25",
        "sample": source_dir.name,
        "source_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
        "source_frames": len(frames),
        "source_fps": fps,
        "rigid_piece_count": len(pieces),
        "target_outline_count": len(dashes),
        "timing": timing,
        "mean_iou": float(np.mean(scores)),
        "min_iou": min(scores),
        "per_frame_iou": scores,
        "min_colour_agreement": min(agreement),
        "per_frame_colour_agreement": agreement,
        "mean_rgb_mae": float(np.mean(mae)),
        "back_to_front_piece_indices": list(order),
        "target_ink_max_boundary_distance_px": max_distance,
        "status": "diagnostic",
        "pieces": [
            {
                "shape": p["shape"],
                "rgb": p["rgb"].tolist(),
                "poses": p["poses"].tolist(),
                "pose_fits": p["pose_fits"],
                "horizontal_endpoint_residual_px": p["horizontal_endpoint_residual_px"],
            }
            for p in pieces
        ],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rotation-recovery.json").write_text(json.dumps(report, indent=2) + "\n")
    if np.mean(scores) < MEAN_MIN or min(scores) < FRAME_MIN or min(agreement) < 0.93:
        raise RuntimeError(
            f"Rigid source replay failed: meanIoU={np.mean(scores):.5f}, minIoU={min(scores):.5f}, colour={min(agreement):.5f}"
        )
    publish_state(
        source_dir,
        state_dir,
        out_dir,
        frames,
        background,
        pieces,
        silhouettes,
        textures,
        dashes,
        order,
        report,
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    result = prepare(args.source_dir, args.state_dir, args.out_dir)
    print(json.dumps({k: v for k, v in result.items() if k not in {"pieces", "timing"}}, indent=2))


if __name__ == "__main__":
    main()
