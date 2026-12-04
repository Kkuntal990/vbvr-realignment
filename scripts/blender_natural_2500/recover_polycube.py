#!/usr/bin/env python3
"""Fit one fixed integer-lattice polycube jointly to the O-55 camera sequence.

CPU-only inverse geometry: this does not invoke Blender. A fit is accepted only if the
stated block count, face connectivity and every source-frame silhouette are verified.
The output retains diagnostic residuals even when reconstruction remains ambiguous.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

CORNERS = np.array(list(itertools.product((0.0, 1.0), repeat=3)))
GRID = np.array(list(itertools.product(range(-3, 4), repeat=3)), dtype=float)
LATTICE = np.array(list(itertools.product(range(-3, 4), repeat=3)), dtype=float)
PHASES = list(itertools.product((0.0, 0.5), repeat=3))


def project(points: np.ndarray, azimuth: float, elevation: float, params: np.ndarray) -> np.ndarray:
    """Perspective projection with a fixed target and Matplotlib-style axis scaling."""
    scale, ratio, distance, cx, cy = params[:5]
    offset = np.asarray(params[5:8])
    p = np.asarray(points, float) - offset
    p = p * np.array([1.0, 1.0, ratio])
    az, el = np.radians([azimuth, elevation])
    right = np.array([-np.sin(az), np.cos(az), 0.0])
    up = np.array([-np.cos(az) * np.sin(el), -np.sin(az) * np.sin(el), np.cos(el)])
    depth = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])
    divisor = 1.0 - p @ depth / distance
    return np.stack([cx + scale * (p @ right) / divisor, cy - scale * (p @ up) / divisor], axis=-1)


def source_frames(path: Path) -> list[np.ndarray]:
    """Decode all source frames with the pinned cluster OpenCV runtime."""
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if len(frames) != 35:
        raise ValueError(f"Expected O-55 native 35 frames, decoded {len(frames)}")
    return frames


def silhouette(frame: np.ndarray) -> np.ndarray:
    """Recover the coloured sculpture including dark boundary strokes."""
    b, g, r = cv2.split(frame)
    mask = ((b.astype(float) - r > 12) & (r < 244)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = np.zeros_like(mask)
    cv2.drawContours(out, contours, -1, 1, cv2.FILLED)
    return out


def corners(frame: np.ndarray) -> np.ndarray:
    """Find silhouette vertices without false translucent-edge crossings."""
    contours, _ = cv2.findContours(silhouette(frame), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    vertices = [
        cv2.approxPolyDP(c, 1.8, True)[:, 0, :] for c in contours if cv2.contourArea(c) > 100
    ]
    if not vertices:
        raise ValueError("No sculpture contour vertices found")
    return np.concatenate(vertices).astype(float)


def angle(frame: int, start: float) -> float:
    """Source has 5-frame holds around 25 equally spaced views, verified by frame differencing."""
    sweep = 180.0 if start < 180.0 else -180.0
    return start + sweep * np.clip((frame - 5) / 24.0, 0.0, 1.0)


def calibration(frames: list[np.ndarray], start: float, elevation: float) -> list[dict[str, Any]]:
    """Fit continuous camera parameters using independent wireframe corner detections."""
    selected = [0, 9, 13, 17, 21, 25, 29]
    points = {f: corners(frames[f]) for f in selected}
    results = []
    low = [25, 0.65, 10, 190, 185, -0.8, -0.8, -0.8]
    high = [85, 1.05, 100, 220, 220, 0.8, 0.8, 0.8]

    def residual(params: np.ndarray) -> np.ndarray:
        distances = []
        for f in selected:
            lattice = project(GRID, angle(f, start), elevation, params)
            dist, idx = cKDTree(lattice).query(points[f], k=1)
            distances.extend((points[f] - lattice[idx]).ravel())
        return np.asarray(distances)

    for scale in [45.0, 50.0, 55.0]:
        for phase in PHASES:
            initial = np.array([scale, 0.75, 26, 205, 202, *phase])
            fit = least_squares(
                residual,
                initial,
                bounds=(low, high),
                loss="soft_l1",
                f_scale=2,
                max_nfev=140,
                diff_step=1e-4,
            )
            d = residual(fit.x).reshape(-1, 2)
            error = np.linalg.norm(d, axis=1)
            results.append(
                {
                    "params": fit.x.tolist(),
                    "corner_median_px": float(np.median(error)),
                    "corner_p90_px": float(np.quantile(error, 0.9)),
                    "corner_rms_px": float(np.sqrt(np.mean(error**2))),
                }
            )
    return sorted(results, key=lambda r: r["corner_rms_px"])


def candidate_voxels(
    masks: list[np.ndarray],
    start: float,
    elevation: float,
    params: np.ndarray,
    tolerance: float = 4.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Carve candidate grid cubes whose projected corners fit every sampled silhouette."""
    voxels = LATTICE + 0.0
    error = np.zeros(len(voxels))
    points = (voxels[:, None, :] + CORNERS[None, :, :]).reshape(-1, 3)
    for f in range(5, 30, 2):
        dt = cv2.distanceTransform(1 - masks[f], cv2.DIST_L2, 5)
        projected = project(points, angle(f, start), elevation, params)
        xy = np.rint(projected).astype(int)
        valid = (
            (xy[:, 0] >= 0) & (xy[:, 0] < dt.shape[1]) & (xy[:, 1] >= 0) & (xy[:, 1] < dt.shape[0])
        )
        distances = np.full(len(xy), 100.0)
        distances[valid] = dt[xy[valid, 1], xy[valid, 0]]
        error = np.maximum(error, distances.reshape(-1, 8).max(axis=1))
    good = error <= tolerance
    return voxels[good], error[good]


def connected(voxels: np.ndarray) -> bool:
    """Every cube must connect by a whole face to the fixed assembly."""
    occupied = {tuple(map(int, p)) for p in voxels}
    if not occupied:
        return False
    visited = {next(iter(occupied))}
    remaining = list(visited)
    while remaining:
        p = np.asarray(remaining.pop())
        for axis in range(3):
            for sign in (-1, 1):
                q = p.copy()
                q[axis] += sign
                key = tuple(q)
                if key in occupied and key not in visited:
                    visited.add(key)
                    remaining.append(key)
    return len(visited) == len(occupied)


def render_mask(
    voxels: np.ndarray,
    start: float,
    elevation: float,
    params: np.ndarray,
    frame: int,
    shape: tuple[int, int],
) -> np.ndarray:
    """Project solid cube hulls into a binary diagnostic mask, no visual rendering."""
    mask = np.zeros(shape, np.uint8)
    for voxel in voxels:
        xy = project(CORNERS + voxel, angle(frame, start), elevation, params)
        hull = cv2.convexHull(np.rint(xy).astype(np.int32))
        cv2.fillConvexPoly(mask, hull, 1)
    return mask


def projection_contract(record: dict[str, Any]) -> dict[str, Any]:
    """Export a fixed solid mesh and calibrated, rigid cameras without refitting.

    Source coordinates use conceptual unit cubes. ``source_to_world`` explicitly
    applies the recovered Matplotlib display-axis anisotropy; cameras are rigid in
    that displayed world. CV camera coordinates are right/down/forward. Blender
    cameras use right/up/back and look down their negative local Z axis.
    """
    best = record["fit"]
    scale, ratio, distance, cx, cy, ox, oy, oz = best["params"]
    source_to_world = np.eye(4)
    source_to_world[:3, :3] = np.diag([1.0, 1.0, ratio])
    source_to_world[:3, 3] = -np.array([ox, oy, oz]) * [1.0, 1.0, ratio]
    intrinsic = np.array([[scale * distance, 0, cx], [0, scale * distance, cy], [0, 0, 1]])
    frames = []
    for frame, azimuth in enumerate(record["azimuths_deg"]):
        az, el = np.radians([azimuth, record["elevation_deg"]])
        right = np.array([-np.sin(az), np.cos(az), 0.0])
        up = np.array([-np.cos(az) * np.sin(el), -np.sin(az) * np.sin(el), np.cos(el)])
        direction = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])
        world_to_cv = np.eye(4)
        world_to_cv[:3, :3] = np.stack([right, -up, -direction])
        world_to_cv[:3, 3] = [0, 0, distance]
        blender_camera_to_world = np.eye(4)
        blender_camera_to_world[:3, :3] = np.stack([right, up, direction], axis=1)
        blender_camera_to_world[:3, 3] = direction * distance
        frames.append(
            {
                "frame_index": frame,
                "time_seconds": frame / 10.0,
                "azimuth_deg": azimuth,
                "world_to_camera_cv": world_to_cv.tolist(),
                "source_to_camera_cv": (world_to_cv @ source_to_world).tolist(),
                "camera_to_world_blender": blender_camera_to_world.tolist(),
                "camera_position_world": (direction * distance).tolist(),
            }
        )

    # One exposed quad per block face retains real face-grid outlines. Shared
    # internal faces are removed, and shared vertices/edges are deduplicated.
    occupied = {tuple(map(int, p)) for p in best["voxels"]}
    templates = [
        ((-1, 0, 0), [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)]),
        ((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
        ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
        ((0, 1, 0), [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)]),
        ((0, 0, -1), [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)]),
        ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]),
    ]
    vertices: list[tuple[int, int, int]] = []
    vertex_ids = {}
    quads = []
    for voxel in sorted(occupied):
        for direction, face in templates:
            neighbor = tuple(a + b for a, b in zip(voxel, direction))
            if neighbor in occupied:
                continue
            quad = []
            for corner in face:
                point = tuple(a + b for a, b in zip(voxel, corner))
                if point not in vertex_ids:
                    vertex_ids[point] = len(vertices)
                    vertices.append(point)
                quad.append(vertex_ids[point])
            quads.append(quad)
    edges = sorted({tuple(sorted((q[j], q[(j + 1) % 4]))) for q in quads for j in range(4)})
    source_vertices = np.asarray(vertices, float)
    world_vertices = (source_to_world @ np.c_[source_vertices, np.ones(len(vertices))].T).T[:, :3]
    maximum_error = 0.0
    for frame in frames:
        camera_points = (
            np.asarray(frame["source_to_camera_cv"])
            @ np.c_[source_vertices, np.ones(len(vertices))].T
        ).T[:, :3]
        pixels = (intrinsic @ camera_points.T).T
        pixels = pixels[:, :2] / pixels[:, 2:3]
        reference = project(
            source_vertices,
            frame["azimuth_deg"],
            record["elevation_deg"],
            np.asarray(best["params"]),
        )
        maximum_error = max(maximum_error, float(np.max(np.abs(pixels - reference))))
    if maximum_error > 1e-9:
        raise ValueError(f"Exported camera projection differs from fitted model: {maximum_error}px")
    return {
        "schema": "blender-natural-2500-polycube-camera/v1",
        "resolution": {"width": 400, "height": 400},
        "fps": 10,
        "frame_count": 35,
        "frame_index_base": 0,
        "pixel_coordinates": "x right, y down; principal point in source pixel coordinates",
        "source_coordinates": "right-handed XYZ; each voxel origin defines a unit cube [v,v+1]",
        "display_axis_scaling": {
            "xyz": [1.0, 1.0, ratio],
            "scope": "Recovered Matplotlib display-axis anisotropy, not physical cube proportions",
        },
        "source_to_world": source_to_world.tolist(),
        "intrinsics_cv": {
            "fx": scale * distance,
            "fy": scale * distance,
            "cx": cx,
            "cy": cy,
            "K": intrinsic.tolist(),
        },
        "projection_equation": "q = source_to_camera_cv @ [x,y,z,1]; pixel = (K @ q.xyz).xy / q.z",
        "camera_target_world": [0.0, 0.0, 0.0],
        "camera_distance_world": distance,
        "frames": frames,
        "mesh": {
            "vertices_source": source_vertices.tolist(),
            "vertices_world": world_vertices.tolist(),
            "surface_quads": quads,
            "surface_grid_edges": edges,
            "face_winding": "outward counterclockwise",
            "internal_shared_faces_removed": True,
            "rigid_geometry": True,
        },
        "validation": {"matrix_projection_max_abs_error_px": maximum_error},
    }


def finalize_record(record: dict[str, Any], path: Path) -> dict[str, Any]:
    """Attach explicit evidence, verification scope, and implementation contract."""
    record["source"] = {
        "video_sha256": hashlib.sha256((path / "ground_truth.mp4").read_bytes()).hexdigest(),
        "prompt": (path / "prompt.txt").read_text(),
        "sample": record["sample"],
        "family": "O-55",
        "method": "CPU inverse geometry; joint fixed lattice and perspective camera fit",
    }
    record["verification"] = {
        "scope": (
            "fixed connected block-count-constrained 3D assembly reproduces every source silhouette"
        ),
        "mean_iou_threshold": 0.95,
        "min_iou_threshold": 0.90,
        "frames_measured": 35,
        "physical_actor_count": 1,
        "block_count": record["block_count"],
        "unique_hidden_topology_proven": False,
        "limitation": (
            "Silhouettes constrain visible geometry; hidden topology uniqueness and material "
            "fidelity are not certified"
        ),
    }
    if record.get("fit") is not None:
        record["camera_contract"] = projection_contract(record)
        record["verification"]["face_connected"] = connected(np.asarray(record["fit"]["voxels"]))
        record["verification"]["recovered_block_count"] = len(record["fit"]["voxels"])
    return record


def fit(path: Path, out: Path) -> dict[str, Any]:
    """Fit camera, carve lattice and score connected block-count-constrained assemblies."""
    start_time = time.monotonic()
    frames = source_frames(path / "ground_truth.mp4")
    prompt = (path / "prompt.txt").read_text()
    count = int(re.search(r"A (\d+)-block", prompt)[1])
    elevation = float(re.search(r"at (\d+)° elevation", prompt)[1])
    azimuth = float(re.search(r"from (\d+)° azimuth", prompt)[1])
    masks = [silhouette(frame) for frame in frames]
    candidates = calibration(frames, azimuth, elevation)
    print("CALIBRATION", path.name, candidates[:3], flush=True)
    attempts = []
    best = None
    for camera in candidates[:8]:
        params = np.asarray(camera["params"])
        voxels, errors = candidate_voxels(masks, azimuth, elevation, params)
        attempt = {**camera, "visual_hull_candidate_voxels": len(voxels), "voxels": voxels.tolist()}
        attempts.append(attempt)
        if len(voxels) < count or len(voxels) > count + 5:
            continue
        for subset in itertools.combinations(range(len(voxels)), count):
            selected = voxels[list(subset)]
            if not connected(selected):
                continue
            ious = []
            for f in [0, 9, 13, 17, 21, 25, 29]:
                drawn = render_mask(selected, azimuth, elevation, params, f, masks[f].shape)
                ious.append(
                    float(
                        np.logical_and(drawn, masks[f]).sum() / np.logical_or(drawn, masks[f]).sum()
                    )
                )
            score = float(np.mean(ious))
            if best is None or score > best["mean_iou"]:
                best = {
                    "voxels": selected.tolist(),
                    "params": params.tolist(),
                    "mean_iou": score,
                    "sampled_iou": ious,
                    "camera": camera,
                }
    if best is not None:
        ious = []
        for f in range(len(frames)):
            drawn = render_mask(
                np.asarray(best["voxels"]),
                azimuth,
                elevation,
                np.asarray(best["params"]),
                f,
                masks[f].shape,
            )
            ious.append(
                float(np.logical_and(drawn, masks[f]).sum() / np.logical_or(drawn, masks[f]).sum())
            )
        best.update(per_frame_iou=ious, mean_iou=float(np.mean(ious)), min_iou=float(min(ious)))
    record = {
        "schema": "blender-natural-2500-polycube/v1",
        "sample": path.name,
        "status": "verified"
        if best and best["mean_iou"] >= 0.95 and best["min_iou"] >= 0.90
        else "unresolved",
        "block_count": count,
        "elevation_deg": elevation,
        "start_azimuth_deg": azimuth,
        "azimuths_deg": [float(angle(f, azimuth)) for f in range(35)],
        "projection": "perspective_with_z_axis_scale",
        "fit": best,
        "calibration_attempts": attempts,
        "seconds": time.monotonic() - start_time,
    }
    record = finalize_record(record, path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n")
    print("POLYCUBE_RESULT", path.name, record["status"], best, flush=True)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--export-existing",
        action="store_true",
        help="Add camera/mesh contract to an existing fit without refitting",
    )
    args = parser.parse_args()
    cv2.setNumThreads(1)
    if args.export_existing:
        record = finalize_record(json.loads(args.out.read_text()), args.sample_dir)
        args.out.write_text(json.dumps(record, indent=2) + "\n")
    else:
        fit(args.sample_dir, args.out)
