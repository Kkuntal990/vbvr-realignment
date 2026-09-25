"""``geometry.npz`` (schema ``bench500-geometry/v1``): what a rigid solid occupies, from transforms.

SPEC section 4 / D3: for every rigid solid pass the engine writes, per frame, the object's
``footprint_poly`` (its base outline in render pixels), ``obb_base`` / ``obb_top`` (the
minimum-area rectangle of that outline at the base and at the top of the solid), the
``shadow_poly`` (the OBB cast along the dominant light onto its support plane) and the
``anchor_depth`` (camera-space depth of the anchor point) -- **from transforms only**, never
from pixels, so the v2 gates (placement footprint channel, presence via predicted occlusion,
the D16 body-visibility test, stability's shadow exclusion) have a prediction that is
independent of what was rendered.

Pure numpy: the engine hands over :class:`SolidRecord` values it already holds (the reference
footprint ring, the keyframed locations and rotations) and this module does the projection with
the same ``engine_geometry.CameraModel`` the render used. Pixel coordinates follow the ID pass
convention (OpenCV index, pixel centre at the integer).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import engine_geometry as eg
import numpy as np

GEOMETRY_SCHEMA = "bench500-geometry/v1"
MAX_FOOTPRINT_VERTICES = 128
SHADOW_MAX_VERTICES = 8


@dataclass
class SolidRecord:
    """A rigid solid's build facts (plane-local), enough to reconstruct its geometry per frame.

    Attributes:
        layer: State layer id.
        pass_index: Object-index pass of the solid.
        mode: ``static`` or ``rigid``.
        anchor_mode: ``centroid`` (v1 ray compensation, ``proc:``) or ``base`` (``model:``).
        base: Base ``n`` of the solid (paint-order stacking).
        depth: Extent along ``n``.
        ring_rel: ``(K, 2)`` outer footprint ring about the object origin (plane units).
        centroid_height: Height of the visual centroid above the base.
        locations: ``(frames, 3)`` object origin per frame (already ray-compensated).
        rotations: ``(frames,)`` rotation about ``n`` per frame (radians).
        present: ``(frames,)`` whether the solid exists on that frame.
    """

    layer: str
    pass_index: int
    mode: str
    anchor_mode: str
    base: float
    depth: float
    ring_rel: np.ndarray
    centroid_height: float
    locations: np.ndarray
    rotations: np.ndarray
    present: np.ndarray


def light_direction_local(
    lights: dict[str, Any] | None,
    hdri_entry: dict[str, Any] | None,
    mapping: eg.PlaneMapping,
) -> tuple[np.ndarray, str]:
    """Unit vector toward the dominant light in plane-local coordinates, and its provenance.

    The sun wins when enabled (``rr.add_sun`` convention: argument - 90 = world azimuth), then
    the HDRI's measured key (``asset_index`` ``key_direction``, Blender world axes), else the
    engine's key area light.
    """
    sun = (lights or {}).get("sun")
    if isinstance(sun, dict) and sun.get("enabled"):
        elevation = np.radians(float(sun.get("elevation_deg", 54.0)))
        rz = np.radians(float(sun.get("azimuth_deg", 135.0)))
        world = np.array(
            [np.sin(rz) * np.cos(elevation), -np.cos(rz) * np.cos(elevation), np.sin(elevation)]
        )
        return mapping.basis().T @ world, "sun"
    if hdri_entry is not None and hdri_entry.get("key_direction"):
        world = np.asarray(hdri_entry["key_direction"], dtype=np.float64)
        norm = float(np.linalg.norm(world))
        if norm > 1e-9:
            return mapping.basis().T @ (world / norm), "hdri_key"
    key = (lights or {}).get("key_local") or [-4.5, -3.0, 9.0]
    local = np.asarray(key, dtype=np.float64)
    return local / max(float(np.linalg.norm(local)), 1e-9), "area_key"


def _pad(points: np.ndarray, count: int) -> np.ndarray:
    out = np.full((count, 2), np.nan, dtype=np.float32)
    n = min(len(points), count)
    out[:n] = points[:n]
    return out


def _ring_cap(ring: np.ndarray, k: float) -> np.ndarray:
    """Simplify a traced ring to <= MAX_FOOTPRINT_VERTICES (0.3 px tolerance, then resampled)."""
    ring = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    if len(ring) > MAX_FOOTPRINT_VERTICES:
        ring = eg.simplify_ring(ring, 0.3 * k)
    if len(ring) > MAX_FOOTPRINT_VERTICES:
        ring = eg.resample_ring(ring, MAX_FOOTPRINT_VERTICES)
    return ring


def solid_geometry(
    records: list[SolidRecord],
    frames: list[int],
    camera: eg.CameraModel,
    mapping: eg.PlaneMapping,
    light_dir: np.ndarray,
    *,
    shadow_plane_n: float | None = None,
) -> dict[str, np.ndarray]:
    """Per frame per solid: footprint, OBB base/top, shadow polygon and anchor depth (pixels).

    Args:
        records: The solids.
        frames: Frame indices to report (the rendered frames).
        camera: The render's camera model.
        mapping: The plane mapping (for the ring cap tolerance).
        light_dir: Unit vector toward the light, plane-local.
        shadow_plane_n: The ``n`` of the plane shadows fall on; None = each solid's own base
            (top-down), a side view passes its backdrop ``n``.

    Returns:
        Arrays keyed as they are stored in ``geometry.npz``.
    """
    n_frames, n_solids = len(frames), len(records)
    footprint = np.full((n_frames, n_solids, MAX_FOOTPRINT_VERTICES, 2), np.nan, dtype=np.float32)
    footprint_count = np.zeros((n_frames, n_solids), dtype=np.int32)
    obb_base = np.full((n_frames, n_solids, 4, 2), np.nan, dtype=np.float32)
    obb_top = np.full((n_frames, n_solids, 4, 2), np.nan, dtype=np.float32)
    shadow = np.full((n_frames, n_solids, SHADOW_MAX_VERTICES, 2), np.nan, dtype=np.float32)
    shadow_count = np.zeros((n_frames, n_solids), dtype=np.int32)
    anchor_depth = np.full((n_frames, n_solids), np.nan, dtype=np.float32)
    present = np.zeros((n_frames, n_solids), dtype=bool)
    rot_cv = camera.rotation_local_to_cv()
    centre = camera.centre_local()
    light = np.asarray(light_dir, dtype=np.float64)
    for j, rec in enumerate(records):
        ring = _ring_cap(rec.ring_rel, mapping.k)
        if len(ring) < 3:
            continue
        (rc_a, rc_b), (rw, rh), angle = eg.min_area_rect(ring)
        c, s = np.cos(angle), np.sin(angle)
        half = np.array(
            [[-rw / 2, -rh / 2], [rw / 2, -rh / 2], [rw / 2, rh / 2], [-rw / 2, rh / 2]]
        )
        rect = half @ np.array([[c, s], [-s, c]]) + np.array([rc_a, rc_b])
        for i, frame in enumerate(frames):
            if frame >= len(rec.present) or not rec.present[frame]:
                continue
            present[i, j] = True
            loc = np.asarray(rec.locations[frame], dtype=np.float64)
            theta = float(rec.rotations[frame])
            ring_f = eg.rotate_points(ring, theta) + loc[:2]
            rect_f = eg.rotate_points(rect, theta) + loc[:2]
            base_n = float(loc[2])
            top_n = base_n + float(rec.depth)
            pts = np.column_stack([ring_f, np.full(len(ring_f), base_n)])
            px = camera.project_local(pts)
            footprint[i, j] = _pad(px, MAX_FOOTPRINT_VERTICES)
            footprint_count[i, j] = len(px)
            obb_base[i, j] = camera.project_local(np.column_stack([rect_f, np.full(4, base_n)]))
            obb_top[i, j] = camera.project_local(np.column_stack([rect_f, np.full(4, top_n)]))
            corners = np.vstack(
                [
                    np.column_stack([rect_f, np.full(4, base_n)]),
                    np.column_stack([rect_f, np.full(4, top_n)]),
                ]
            )
            target = base_n if shadow_plane_n is None else float(shadow_plane_n)
            if abs(light[2]) > 1e-6:
                t = (corners[:, 2] - target) / light[2]
                cast = corners - t[:, None] * light
                hull = eg.convex_hull(cast[:, :2])
                if len(hull) >= 3:
                    hull_px = camera.project_local(
                        np.column_stack([hull, np.full(len(hull), target)])
                    )
                    shadow[i, j] = _pad(hull_px, SHADOW_MAX_VERTICES)
                    shadow_count[i, j] = min(len(hull_px), SHADOW_MAX_VERTICES)
            anchor = loc.copy()
            if rec.anchor_mode == "centroid":
                anchor[2] += float(rec.centroid_height)
            anchor_depth[i, j] = float(((anchor - centre) @ rot_cv.T)[2])
    return {
        "footprint_poly": footprint,
        "footprint_count": footprint_count,
        "obb_base": obb_base,
        "obb_top": obb_top,
        "shadow_poly": shadow,
        "shadow_count": shadow_count,
        "anchor_depth": anchor_depth,
        "present": present,
    }


def write_geometry_npz(
    path: Path,
    records: list[SolidRecord],
    frames: list[int],
    camera: eg.CameraModel,
    mapping: eg.PlaneMapping,
    light_dir: np.ndarray,
    light_source: str,
    *,
    width: int,
    height: int,
    shadow_plane_n: float | None = None,
    skipped: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Write ``geometry.npz`` and return its ``render.json`` summary."""
    arrays = solid_geometry(
        records, frames, camera, mapping, light_dir, shadow_plane_n=shadow_plane_n
    )
    np.savez_compressed(
        path,
        schema=np.array(GEOMETRY_SCHEMA),
        frames=np.asarray(frames, dtype=np.int32),
        pass_index=np.asarray([r.pass_index for r in records], dtype=np.int32),
        layer=np.asarray([r.layer for r in records]),
        mode=np.asarray([r.mode for r in records]),
        anchor_mode=np.asarray([r.anchor_mode for r in records]),
        height_world=np.asarray([r.depth for r in records], dtype=np.float32),
        base_n=np.asarray([r.base for r in records], dtype=np.float32),
        light_direction_local=np.asarray(light_dir, dtype=np.float32),
        light_source=np.array(light_source),
        shadow_plane_n=np.asarray(
            -1.0 if shadow_plane_n is None else shadow_plane_n, dtype=np.float32
        ),
        width=np.asarray(width, dtype=np.int32),
        height=np.asarray(height, dtype=np.int32),
        **arrays,
    )
    return {
        "path": path.name,
        "schema": GEOMETRY_SCHEMA,
        "solids": [r.layer for r in records],
        "pass_index": [r.pass_index for r in records],
        "light_source": light_source,
        "light_direction_local": [round(float(v), 5) for v in light_dir],
        "shadow_plane": "own base" if shadow_plane_n is None else round(float(shadow_plane_n), 5),
        "pixel_convention": "opencv_index [x, y]",
        "padding": "NaN beyond *_count vertices",
        "skipped": skipped or [],
    }
