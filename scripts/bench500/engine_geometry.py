#!/usr/bin/env python3
"""Pure geometry for the bench500 Blender engine: no ``bpy``, so it is unit-testable.

Everything here is a function of the recovered state and the plan, and everything the engine
does to keep the render answer-preserving goes through it:

* :class:`PlaneMapping` -- abstract pixel ``(u, v)`` to the plane-local frame ``(a, b, n)``
  (interface doc section 5). ``a`` is image-right, ``b`` image-up, ``n`` the plane normal
  pointing at the camera. ``top_down`` maps ``(a, b, n)`` to world ``(x, y, z)``; ``side``
  maps it to world ``(a, -n, b)`` so the plane is vertical at ``y = 0`` and gravity is ``-z``.
* :class:`CameraModel` -- the long-lens perspective camera, its OpenCV intrinsics and
  extrinsics, and the distance that fits the whole plane inside the native frame.
* :func:`ray_compensate` -- moves a point at height ``n`` onto the camera ray through its plane
  point, so tall geometry projects where the abstract layer was instead of drifting outward
  by ``n / distance`` of its radius.
* polygon helpers (half-pixel outward offset, min-area rectangle, PCA line), mask helpers
  (pack/unpack, crops, run-length boxes, dilation), paint-order stacking, rigid-rotation sign
  detection and the ID-pass statistics written to ``idpass.npz``.

Pixel convention (interface doc section 2): state coordinates are OpenCV pixel-index
coordinates -- integer ``(x, y)`` is the CENTRE of pixel column ``x``, row ``y`` -- which is what
``cv2.moments`` and ``cv2.findContours`` return. The continuous image edge coordinate is
``u + 0.5``. ID-pass centroids use the same index convention.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import numpy as np

WORLD_SIDE = 10.0
PIXEL_CENTRE = 0.5
SENSOR_MM = 36.0
ID_DOWNSAMPLE = 4
VIEWS = ("top_down", "side")


# --------------------------------------------------------------------------------------------
# Plane mapping
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PlaneMapping:
    """Abstract pixel frame to the engine's plane-local frame.

    Attributes:
        width: Native frame width in pixels.
        height: Native frame height in pixels.
        view: ``top_down`` or ``side``.
    """

    width: int
    height: int
    view: str = "top_down"

    def __post_init__(self) -> None:
        if self.view not in VIEWS:
            raise ValueError(f"view must be one of {VIEWS}, got {self.view!r}")
        if self.width <= 0 or self.height <= 0:
            raise ValueError(f"bad frame size {self.width}x{self.height}")

    @property
    def k(self) -> float:
        """World units per abstract pixel."""
        return WORLD_SIDE / max(self.width, self.height)

    @property
    def half_a(self) -> float:
        """Half the plane's extent along ``a`` (image right)."""
        return self.width * self.k / 2.0

    @property
    def half_b(self) -> float:
        """Half the plane's extent along ``b`` (image up)."""
        return self.height * self.k / 2.0

    def uv_to_plane(self, u: Any, v: Any) -> tuple[np.ndarray, np.ndarray]:
        """Map OpenCV index coordinates to plane coordinates.

        Args:
            u: Column coordinate(s), pixel centre at the integer.
            v: Row coordinate(s), pixel centre at the integer.

        Returns:
            ``(a, b)`` arrays in world units.
        """
        a = (np.asarray(u, dtype=np.float64) + PIXEL_CENTRE - self.width / 2.0) * self.k
        b = (self.height / 2.0 - (np.asarray(v, dtype=np.float64) + PIXEL_CENTRE)) * self.k
        return a, b

    def plane_to_uv(self, a: Any, b: Any) -> tuple[np.ndarray, np.ndarray]:
        """Inverse of :meth:`uv_to_plane`."""
        u = np.asarray(a, dtype=np.float64) / self.k + self.width / 2.0 - PIXEL_CENTRE
        v = self.height / 2.0 - np.asarray(b, dtype=np.float64) / self.k - PIXEL_CENTRE
        return u, v

    def edge_to_plane(self, u_edge: Any, v_edge: Any) -> tuple[np.ndarray, np.ndarray]:
        """Map continuous pixel-EDGE coordinates (no half-pixel shift) to the plane."""
        a = (np.asarray(u_edge, dtype=np.float64) - self.width / 2.0) * self.k
        b = (self.height / 2.0 - np.asarray(v_edge, dtype=np.float64)) * self.k
        return a, b

    def points_to_plane(self, points: Any) -> np.ndarray:
        """Map an ``(N, 2)`` array of index-coordinate points to ``(N, 2)`` plane points."""
        pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
        a, b = self.uv_to_plane(pts[:, 0], pts[:, 1])
        return np.stack([a, b], axis=1)

    def basis(self) -> np.ndarray:
        """3x3 matrix whose columns are the world directions of ``a``, ``b`` and ``n``."""
        if self.view == "top_down":
            return np.eye(3)
        # a -> +x, b -> +z (up, against gravity), n -> -y (toward a camera parked on -y).
        return np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])

    def plane_to_world(self, points_abn: Any) -> np.ndarray:
        """Map ``(N, 3)`` plane-local points to world coordinates."""
        pts = np.asarray(points_abn, dtype=np.float64).reshape(-1, 3)
        return pts @ self.basis().T

    def to_dict(self) -> dict[str, Any]:
        """Serialisable description for ``render.json``."""
        return {
            "world_side": WORLD_SIDE,
            "k_world_per_px": self.k,
            "view": self.view,
            "pixel_convention": "opencv_index (pixel centre at integer coordinates)",
            "formula": "a=(u+0.5-W/2)*k, b=(H/2-(v+0.5))*k",
            "plane_local_to_world_basis": self.basis().tolist(),
            "plane": "z=0, normal +z" if self.view == "top_down" else "y=0, normal -y",
        }


# --------------------------------------------------------------------------------------------
# Camera
# --------------------------------------------------------------------------------------------


@dataclass
class CameraModel:
    """Long-lens perspective camera aimed at the plane centre.

    Attributes:
        width: Frame width in pixels.
        height: Frame height in pixels.
        focal_mm: Focal length on a 36 mm sensor (larger frame dimension).
        tilt_deg: Tilt off the plane normal. ``top_down`` tilts toward image-bottom,
            ``side`` raises the camera so it looks slightly down.
        distance: Camera distance from the plane centre in world units.
        view: ``top_down`` or ``side``.
        azimuth_deg: Rotation of the tilt direction about the plane normal, counter-clockwise
            seen from the camera side (``a`` toward ``b``); ignored at zero tilt.
    """

    width: int
    height: int
    focal_mm: float
    tilt_deg: float
    distance: float
    view: str = "top_down"
    azimuth_deg: float = 0.0
    coverage: float = 1.0

    @property
    def sensor_fit(self) -> str:
        """Blender sensor fit that makes the 36 mm span the larger frame dimension."""
        return "HORIZONTAL" if self.width >= self.height else "VERTICAL"

    @property
    def focal_px(self) -> float:
        """Focal length in pixels (square pixels)."""
        return self.focal_mm / SENSOR_MM * max(self.width, self.height)

    def intrinsics(self) -> np.ndarray:
        """OpenCV ``K`` in index coordinates (pixel centre at the integer)."""
        f = self.focal_px
        return np.array(
            [
                [f, 0.0, self.width / 2.0 - PIXEL_CENTRE],
                [0.0, f, self.height / 2.0 - PIXEL_CENTRE],
                [0.0, 0.0, 1.0],
            ]
        )

    def centre_local(self) -> np.ndarray:
        """Camera centre in plane-local ``(a, b, n)`` coordinates."""
        t = math.radians(self.tilt_deg)
        z = math.radians(self.azimuth_deg)
        sign = -1.0 if self.view == "top_down" else 1.0
        # The default tilt direction (0, sign) in (a, b), rotated counter-clockwise by azimuth.
        offset = self.distance * math.sin(t)
        return np.array(
            [
                -sign * math.sin(z) * offset,
                sign * math.cos(z) * offset,
                self.distance * math.cos(t),
            ],
            dtype=np.float64,
        )

    def rotation_local_to_cv(self) -> np.ndarray:
        """Rows are the OpenCV camera axes (x right, y down, z forward) in plane-local."""
        centre = self.centre_local()
        forward = -centre / np.linalg.norm(centre)
        up_hint = np.array([0.0, 1.0, 0.0])
        right = np.cross(forward, up_hint)
        right /= np.linalg.norm(right)
        down = np.cross(forward, right)
        down /= np.linalg.norm(down)
        return np.stack([right, down, forward], axis=0)

    def project_local(self, points_abn: Any) -> np.ndarray:
        """Project plane-local points to index-convention pixels.

        Args:
            points_abn: ``(N, 3)`` points.

        Returns:
            ``(N, 2)`` pixel coordinates; rows behind the camera are NaN.
        """
        pts = np.asarray(points_abn, dtype=np.float64).reshape(-1, 3)
        rot = self.rotation_local_to_cv()
        cam = (pts - self.centre_local()) @ rot.T
        out = np.full((len(pts), 2), np.nan)
        ok = cam[:, 2] > 1e-9
        k = self.intrinsics()
        out[ok, 0] = k[0, 0] * cam[ok, 0] / cam[ok, 2] + k[0, 2]
        out[ok, 1] = k[1, 1] * cam[ok, 1] / cam[ok, 2] + k[1, 2]
        return out

    def extrinsics_world(self, mapping: PlaneMapping) -> tuple[np.ndarray, np.ndarray]:
        """OpenCV world-to-camera ``(R, t)``: ``x_cam = R @ X_world + t``."""
        basis = mapping.basis()
        rot = self.rotation_local_to_cv() @ basis.T
        centre_world = basis @ self.centre_local()
        return rot, -rot @ centre_world

    def blender_matrix_world(self, mapping: PlaneMapping) -> np.ndarray:
        """4x4 Blender camera ``matrix_world`` (camera looks down its local -Z, +Y up)."""
        basis = mapping.basis()
        rot = self.rotation_local_to_cv()
        right, down, forward = (basis @ rot[i] for i in range(3))
        matrix = np.eye(4)
        matrix[:3, 0] = right
        matrix[:3, 1] = -down
        matrix[:3, 2] = -forward
        matrix[:3, 3] = basis @ self.centre_local()
        return matrix

    def plane_homography(self, mapping: PlaneMapping) -> np.ndarray:
        """3x3 homography from state ``(u, v)`` (index) to render pixels (index), ``n = 0``."""
        rot = self.rotation_local_to_cv()
        trans = -rot @ self.centre_local()
        plane_to_cam = np.stack([rot[:, 0], rot[:, 1], trans], axis=1)
        k = mapping.k
        uv_to_ab = np.array(
            [
                [k, 0.0, (PIXEL_CENTRE - mapping.width / 2.0) * k],
                [0.0, -k, (mapping.height / 2.0 - PIXEL_CENTRE) * k],
                [0.0, 0.0, 1.0],
            ]
        )
        hom = self.intrinsics() @ plane_to_cam @ uv_to_ab
        return hom / hom[2, 2]

    def to_dict(self, mapping: PlaneMapping) -> dict[str, Any]:
        """Full intrinsics and extrinsics for ``render.json``."""
        rot, trans = self.extrinsics_world(mapping)
        k = self.intrinsics()
        projection = k @ np.concatenate([rot, trans[:, None]], axis=1)
        return {
            "type": "PERSP",
            "focal_mm": self.focal_mm,
            "sensor_mm": SENSOR_MM,
            "sensor_fit": self.sensor_fit,
            "tilt_deg": self.tilt_deg,
            "azimuth_deg": self.azimuth_deg,
            "distance": self.distance,
            "coverage": self.coverage,
            "focal_px": self.focal_px,
            "K": k.tolist(),
            "R_world_to_cam_opencv": rot.tolist(),
            "t_world_to_cam_opencv": trans.tolist(),
            "P_world_to_pixel": projection.tolist(),
            "centre_world": (mapping.basis() @ self.centre_local()).tolist(),
            "centre_plane_local": self.centre_local().tolist(),
            "blender_matrix_world": self.blender_matrix_world(mapping).tolist(),
            "state_uv_to_pixel_homography": self.plane_homography(mapping).tolist(),
            "pixel_convention": "opencv_index (pixel centre at integer coordinates)",
        }


def fit_camera(
    mapping: PlaneMapping,
    focal_mm: float,
    tilt_deg: float,
    *,
    margin_px: float = 0.0,
    azimuth_deg: float = 0.0,
    coverage: float = 1.0,
) -> CameraModel:
    """Build the camera whose view contains the whole plane, covering ``coverage`` of the frame.

    At zero tilt the distance is exact (``d = focal_px * k / coverage``): at coverage 1 the
    plane's edges land on the frame's edges; below 1 the plane is centred and spans that
    fraction of each frame side, leaving a margin where the scene's surroundings show. With tilt
    the near edge grows, so the distance is bisected until every plane corner is inside the
    frame inset by the same margin -- fitting, never cropping, because a crop would delete part
    of the task.

    Args:
        mapping: Plane mapping.
        focal_mm: Focal length on a 36 mm sensor.
        tilt_deg: Tilt off the plane normal.
        margin_px: Extra inset for the fit when tilted.
        azimuth_deg: Rotation of the tilt direction about the plane normal.
        coverage: Fraction of each frame side the plane spans at zero tilt, in (0.2, 1].

    Returns:
        The fitted camera.
    """
    coverage = float(min(max(coverage, 0.2), 1.0))
    base = CameraModel(mapping.width, mapping.height, focal_mm, 0.0, 1.0, mapping.view)
    exact = base.focal_px * mapping.k / coverage
    if abs(tilt_deg) < 1e-9:
        return CameraModel(
            mapping.width, mapping.height, focal_mm, 0.0, exact, mapping.view, 0.0, coverage
        )
    corners = np.array(
        [
            [-mapping.half_a, -mapping.half_b, 0.0],
            [mapping.half_a, -mapping.half_b, 0.0],
            [mapping.half_a, mapping.half_b, 0.0],
            [-mapping.half_a, mapping.half_b, 0.0],
        ]
    )
    inset_x = margin_px + 0.5 * (1.0 - coverage) * mapping.width
    inset_y = margin_px + 0.5 * (1.0 - coverage) * mapping.height
    lo_x, hi_x = -PIXEL_CENTRE + inset_x, mapping.width - PIXEL_CENTRE - inset_x
    lo_y, hi_y = -PIXEL_CENTRE + inset_y, mapping.height - PIXEL_CENTRE - inset_y

    def fits(distance: float) -> bool:
        cam = CameraModel(
            mapping.width, mapping.height, focal_mm, tilt_deg, distance, mapping.view, azimuth_deg
        )
        px = cam.project_local(corners)
        if np.isnan(px).any():
            return False
        return bool(
            (px[:, 0] >= lo_x - 1e-6).all()
            and (px[:, 0] <= hi_x + 1e-6).all()
            and (px[:, 1] >= lo_y - 1e-6).all()
            and (px[:, 1] <= hi_y + 1e-6).all()
        )

    lo, hi = exact * 0.5, exact * 4.0
    while not fits(hi):
        hi *= 2.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if fits(mid):
            hi = mid
        else:
            lo = mid
    return CameraModel(
        mapping.width, mapping.height, focal_mm, tilt_deg, hi, mapping.view, azimuth_deg, coverage
    )


def ray_compensate(points_abn: Any, camera_centre: Any) -> np.ndarray:
    """Slide each point along the camera ray through its ``n = 0`` footprint.

    A point ``(a, b, n)`` is moved to ``P + (C - P) * n / C_n`` with ``P = (a, b, 0)``, so it
    projects onto exactly the pixel its plane point does.

    Args:
        points_abn: ``(N, 3)`` plane-local points.
        camera_centre: Camera centre in the same frame.

    Returns:
        ``(N, 3)`` compensated points (``n`` unchanged).
    """
    pts = np.array(points_abn, dtype=np.float64).reshape(-1, 3)
    centre = np.asarray(camera_centre, dtype=np.float64)
    factor = pts[:, 2] / centre[2]
    pts[:, 0] += (centre[0] - pts[:, 0]) * factor
    pts[:, 1] += (centre[1] - pts[:, 1]) * factor
    return pts


# --------------------------------------------------------------------------------------------
# Turned (lathe) solids
# --------------------------------------------------------------------------------------------

TURNED_KINDS = ("puck", "coin", "peg")


def _arc(
    centre: tuple[float, float], radii: tuple[float, float], start_deg: float, end_deg: float
) -> np.ndarray:
    """Points on an axis-aligned elliptical arc in ``(r, n)``, both ends included."""
    t = np.radians(np.linspace(start_deg, end_deg, 7))
    return np.stack([centre[0] + radii[0] * np.cos(t), centre[1] + radii[1] * np.sin(t)], axis=1)


def turned_profile(kind: str, radius: float, depth: float) -> np.ndarray:
    """Half-section ``[r, n]`` of a turned object, bottom axis point to top axis point.

    Every profile reaches exactly ``radius`` on a band around mid-height and never exceeds it,
    so the top-down silhouette is the footprint disc; the details are what make the solid read
    as a manufactured object instead of an extruded diagram disc:

    * ``puck`` -- filleted rim, flat top with a shallow machined recess (curling stone,
      hockey puck, coaster);
    * ``coin`` -- chamfered edge and a raised rim around a recessed face (coin, bottle cap,
      button, counter);
    * ``peg`` -- chamfered foot and a domed head (peg, pin, bollard, candle).

    Args:
        kind: One of :data:`TURNED_KINDS`.
        radius: Footprint radius (world units).
        depth: Extent along ``n``.

    Returns:
        ``(M, 2)`` profile with ``r[0] == r[-1] == 0``.
    """
    big_r, d = float(radius), float(depth)
    if big_r <= 0 or d <= 0:
        raise ValueError(f"turned_profile needs positive radius and depth, got {radius}, {depth}")
    if kind == "puck":
        f = min(0.22 * d, 0.12 * big_r)
        recess = min(0.04 * d, 0.02 * big_r)
        pts = [
            [0.0, 0.0],
            *_arc((big_r - f, f), (f, f), -90.0, 0.0),
            *_arc((big_r - f, d - f), (f, f), 0.0, 90.0),
            [0.8 * big_r, d],
            [0.76 * big_r, d - recess],
            [0.0, d - recess],
        ]
    elif kind == "coin":
        c = min(0.25 * d, 0.05 * big_r)
        recess = min(0.35 * d, 0.04 * big_r)
        pts = [
            [0.0, 0.0],
            [big_r - c, 0.0],
            [big_r, c],
            [big_r, d - c],
            [big_r - c, d],
            [0.86 * big_r, d],
            [0.83 * big_r, d - recess],
            [0.0, d - recess],
        ]
    elif kind == "peg":
        c = min(0.15 * d, 0.08 * big_r)
        head = min(0.6 * big_r, 0.5 * d)
        pts = [
            [0.0, 0.0],
            [big_r - c, 0.0],
            [big_r, c],
            *_arc((0.0, d - head), (big_r, head), 0.0, 90.0),
        ]
    else:
        raise ValueError(f"unknown turned profile {kind!r}; expected one of {TURNED_KINDS}")
    prof = np.asarray(pts, dtype=np.float64)
    prof[:, 0] = np.clip(prof[:, 0], 0.0, big_r)
    prof[-1, 0] = 0.0
    keep = np.ones(len(prof), dtype=bool)
    keep[1:] = np.any(np.abs(np.diff(prof, axis=0)) > 1e-12, axis=1)
    return prof[keep]


def lathe_geometry(profile: Any, segments: int = 64) -> tuple[np.ndarray, list[list[int]]]:
    """Revolve an ``[r, n]`` profile about the ``n`` axis into a closed, outward-facing mesh.

    Args:
        profile: ``(M, 2)`` points from bottom to top; an end with ``r == 0`` becomes a pole
            (triangle fan), any other end is capped with an n-gon.
        segments: Vertices per ring.

    Returns:
        ``(verts (N, 3), faces)`` in ``(a, b, n)`` about the origin.
    """
    prof = np.asarray(profile, dtype=np.float64).reshape(-1, 2)
    if len(prof) < 2:
        raise ValueError("a lathe profile needs at least two points")
    bottom_pole = prof[0, 0] <= 1e-12
    top_pole = prof[-1, 0] <= 1e-12
    body = prof[(1 if bottom_pole else 0) : (len(prof) - 1 if top_pole else len(prof))]
    if len(body) == 0:
        raise ValueError("a lathe profile needs at least one off-axis point")
    theta = np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False)
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    rings = [np.stack([r * cos_t, r * sin_t, np.full(segments, n)], axis=1) for r, n in body]
    verts = np.concatenate(rings, axis=0)
    faces: list[list[int]] = []
    for j in range(len(body) - 1):
        lo, hi = j * segments, (j + 1) * segments
        for i in range(segments):
            k = (i + 1) % segments
            faces.append([lo + i, lo + k, hi + k, hi + i])
    last = (len(body) - 1) * segments
    extra = []
    if bottom_pole:
        pole = len(verts) + len(extra)
        extra.append([0.0, 0.0, prof[0, 1]])
        faces.extend([pole, (i + 1) % segments, i] for i in range(segments))
    else:
        faces.append(list(range(segments - 1, -1, -1)))
    if top_pole:
        pole = len(verts) + len(extra)
        extra.append([0.0, 0.0, prof[-1, 1]])
        faces.extend([pole, last + i, last + (i + 1) % segments] for i in range(segments))
    else:
        faces.append([last + i for i in range(segments)])
    if extra:
        verts = np.concatenate([verts, np.asarray(extra)], axis=0)
    return verts, faces


# --------------------------------------------------------------------------------------------
# Polygons
# --------------------------------------------------------------------------------------------


def clean_ring(ring: Any, tol: float = 1e-9) -> np.ndarray:
    """Drop repeated consecutive points and the closing duplicate."""
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    if len(pts) == 0:
        return pts
    keep = [0]
    for i in range(1, len(pts)):
        if np.hypot(*(pts[i] - pts[keep[-1]])) > tol:
            keep.append(i)
    pts = pts[keep]
    if len(pts) > 1 and np.hypot(*(pts[0] - pts[-1])) <= tol:
        pts = pts[:-1]
    return pts


def ring_signed_area(ring: Any) -> float:
    """Shoelace signed area (positive when counter-clockwise in a y-up frame)."""
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    if len(pts) < 3:
        return 0.0
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def ring_centroid(ring: Any) -> tuple[float, float]:
    """Area centroid of a simple ring (vertex mean when degenerate)."""
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    area = ring_signed_area(pts)
    if abs(area) < 1e-12:
        return float(pts[:, 0].mean()), float(pts[:, 1].mean())
    x, y = pts[:, 0], pts[:, 1]
    xn, yn = np.roll(x, -1), np.roll(y, -1)
    cross = x * yn - xn * y
    return float(((x + xn) * cross).sum() / (6 * area)), float(
        ((y + yn) * cross).sum() / (6 * area)
    )


def ring_perimeter(ring: Any) -> float:
    """Closed perimeter length."""
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    if len(pts) < 2:
        return 0.0
    return float(np.hypot(*(np.roll(pts, -1, axis=0) - pts).T).sum())


def offset_ring(ring: Any, distance: float, miter_limit: float = 2.0) -> np.ndarray:
    """Grow (``distance > 0``) or shrink the area enclosed by a ring, orientation-agnostic.

    Used to move OpenCV contours, which run through boundary-pixel CENTRES, out to the pixel
    EDGES (``+0.5`` px on outer rings, ``-0.5`` px on holes).

    Args:
        ring: ``(N, 2)`` points.
        distance: Offset in the ring's units.
        miter_limit: Cap on the miter length as a multiple of ``|distance|``.

    Returns:
        The offset ring.
    """
    pts = clean_ring(ring)
    if len(pts) < 3 or distance == 0.0:
        return pts.copy()
    sign = 1.0 if ring_signed_area(pts) > 0 else -1.0
    prev_pts = np.roll(pts, 1, axis=0)
    next_pts = np.roll(pts, -1, axis=0)

    def outward(edge: np.ndarray) -> np.ndarray:
        length = np.hypot(edge[:, 0], edge[:, 1])[:, None]
        length[length < 1e-12] = 1.0
        return sign * np.stack([edge[:, 1], -edge[:, 0]], axis=1) / length

    n_in = outward(pts - prev_pts)
    n_out = outward(next_pts - pts)
    bisector = n_in + n_out
    norm = np.hypot(bisector[:, 0], bisector[:, 1])
    bisector = np.where(norm[:, None] < 1e-9, n_in, bisector / np.maximum(norm, 1e-9)[:, None])
    cos_half = np.clip((bisector * n_in).sum(axis=1), 1.0 / miter_limit, 1.0)
    return pts + distance * bisector / cos_half[:, None]


def convex_hull(points: Any) -> np.ndarray:
    """Monotone-chain convex hull, counter-clockwise."""
    pts = np.unique(np.asarray(points, dtype=np.float64).reshape(-1, 2), axis=0)
    if len(pts) < 3:
        return pts
    pts = pts[np.lexsort((pts[:, 1], pts[:, 0]))]

    def cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
        return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))

    lower: list[np.ndarray] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[np.ndarray] = []
    for p in pts[::-1]:
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return np.array(lower[:-1] + upper[:-1])


def min_area_rect(points: Any) -> tuple[tuple[float, float], tuple[float, float], float]:
    """Minimum-area enclosing rectangle by rotating the hull's edges onto the axes.

    Returns:
        ``((cx, cy), (w, h), angle_rad)``: ``w`` runs along the direction ``angle_rad``.
    """
    hull = convex_hull(points)
    if len(hull) < 3:
        pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        centre = (lo + hi) / 2
        return (
            (float(centre[0]), float(centre[1])),
            (float(hi[0] - lo[0]), float(hi[1] - lo[1])),
            0.0,
        )
    best: tuple[float, tuple[float, float], tuple[float, float], float] | None = None
    edges = np.roll(hull, -1, axis=0) - hull
    for edge in edges:
        angle = math.atan2(edge[1], edge[0])
        c, s = math.cos(angle), math.sin(angle)
        rot = hull @ np.array([[c, -s], [s, c]])  # project onto (edge, normal)
        lo, hi = rot.min(axis=0), rot.max(axis=0)
        area = float((hi[0] - lo[0]) * (hi[1] - lo[1]))
        if best is None or area < best[0] - 1e-12:
            mid = (lo + hi) / 2
            centre = (mid[0] * c - mid[1] * s, mid[0] * s + mid[1] * c)
            best = (area, centre, (float(hi[0] - lo[0]), float(hi[1] - lo[1])), angle)
    assert best is not None
    return (float(best[1][0]), float(best[1][1])), best[2], best[3]


def pca_line(points: Any) -> tuple[np.ndarray, np.ndarray, float]:
    """Principal axis of a point set.

    Returns:
        ``(start, end, spread)``: the extreme projections on the major axis, and the
        extent along the minor axis.
    """
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    centre = pts.mean(axis=0)
    if len(pts) < 2:
        return centre.copy(), centre.copy(), 0.0
    cov = np.cov((pts - centre).T)
    evals, evecs = np.linalg.eigh(cov)
    major = evecs[:, int(np.argmax(evals))]
    minor = np.array([-major[1], major[0]])
    along = (pts - centre) @ major
    across = (pts - centre) @ minor
    return (
        centre + major * along.min(),
        centre + major * along.max(),
        float(across.max() - across.min()),
    )


def rotate_points(
    points: Any, angle_rad: float, centre: Sequence[float] = (0.0, 0.0)
) -> np.ndarray:
    """Rotate ``(N, 2)`` points counter-clockwise (y-up) about ``centre``."""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2) - np.asarray(centre)
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return pts @ np.array([[c, s], [-s, c]]) + np.asarray(centre)


def resample_ring(ring: Any, count: int = 64) -> np.ndarray:
    """Resample a closed ring to ``count`` points evenly spaced along its perimeter."""
    pts = clean_ring(ring)
    if len(pts) < 2:
        return np.repeat(pts.reshape(-1, 2), count, axis=0) if len(pts) else np.zeros((0, 2))
    closed = np.vstack([pts, pts[:1]])
    seg = np.hypot(*np.diff(closed, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    if cum[-1] <= 0:
        return np.repeat(pts[:1], count, axis=0)
    targets = np.linspace(0.0, cum[-1], count, endpoint=False)
    x = np.interp(targets, cum, closed[:, 0])
    y = np.interp(targets, cum, closed[:, 1])
    return np.stack([x, y], axis=1)


def chamfer(a: np.ndarray, b: np.ndarray) -> float:
    """Symmetric mean nearest-neighbour distance between two point sets."""
    if len(a) == 0 or len(b) == 0:
        return float("inf")
    d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    return float(d.min(axis=1).mean() + d.min(axis=0).mean()) / 2.0


def rotation_sign(
    reference_ring: Any,
    reference_centre: Sequence[float],
    reference_angle_deg: float,
    frames: Iterable[tuple[Any, Sequence[float], float]],
    *,
    min_delta_deg: float = 2.0,
    max_frames: int = 8,
) -> int:
    """Decide which sign of the state's ``angle`` rotates the reference onto later frames.

    The state schema does not fix the angle's handedness, so the engine measures it: rotate
    the reference polygon by ``+d`` and ``-d`` in the plane (y-up) frame and keep the sign
    whose result lies closer to the frame's own polygon.

    Args:
        reference_ring: Reference polygon in plane coordinates.
        reference_centre: Its centre ``(a, b)``.
        reference_angle_deg: Its state angle.
        frames: ``(ring, centre, angle_deg)`` per other frame, plane coordinates.
        min_delta_deg: Frames rotated less than this are uninformative.
        max_frames: How many of the most-rotated frames to test.

    Returns:
        ``+1`` or ``-1`` (``+1`` when nothing rotates or the shape is symmetric).
    """
    ref = resample_ring(np.asarray(reference_ring) - np.asarray(reference_centre), 64)
    candidates = []
    for ring, centre, angle in frames:
        delta = float(angle) - float(reference_angle_deg)
        if abs(delta) >= min_delta_deg:
            candidates.append((abs(delta), ring, centre, delta))
    if not candidates or len(ref) == 0:
        return 1
    candidates.sort(key=lambda item: -item[0])
    score = {1: 0.0, -1: 0.0}
    for _, ring, centre, delta in candidates[:max_frames]:
        target = resample_ring(np.asarray(ring) - np.asarray(centre), 64)
        for sign in (1, -1):
            score[sign] += chamfer(rotate_points(ref, math.radians(sign * delta)), target)
    return 1 if score[1] <= score[-1] + 1e-9 else -1


# --------------------------------------------------------------------------------------------
# Masks
# --------------------------------------------------------------------------------------------


def unpack_mask(packed: np.ndarray, width: int) -> np.ndarray:
    """Unpack a ``np.packbits(axis=-1)`` mask to booleans of the given width."""
    return np.unpackbits(np.asarray(packed, dtype=np.uint8), axis=-1, count=width).astype(bool)


def pack_mask(mask: np.ndarray) -> np.ndarray:
    """Pack a boolean mask along its last axis."""
    return np.packbits(np.asarray(mask, dtype=bool), axis=-1)


def mask_bbox(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    """Inclusive ``(x0, y0, x1, y1)`` of a 2-D mask, or None when empty."""
    rows = np.flatnonzero(mask.any(axis=1))
    if len(rows) == 0:
        return None
    cols = np.flatnonzero(mask.any(axis=0))
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])


def mask_moments(mask: np.ndarray) -> tuple[float, float, int]:
    """``(cx, cy, count)`` of a mask in index coordinates (NaN centroid when empty)."""
    src = np.asarray(mask)
    box = mask_bbox(src) if src.ndim == 2 and src.size else None
    if box is None:
        ys, xs = np.nonzero(src)
    else:
        x0, y0, x1, y1 = box
        ys, xs = np.nonzero(src[y0 : y1 + 1, x0 : x1 + 1])
        ys, xs = ys + y0, xs + x0
    if len(xs) == 0:
        return float("nan"), float("nan"), 0
    return float(xs.mean()), float(ys.mean()), int(len(xs))


WHITE_BALANCE_MAX_RATIO = 4.0


def upper_hemisphere_gains(
    pixels: np.ndarray, max_ratio: float = WHITE_BALANCE_MAX_RATIO
) -> tuple[float, float, float]:
    """White-balance gains neutralising the light an upward-facing surface receives.

    ``rr.hdri_white_balance_gains`` neutralises the whole sphere's mean, but a top-down play
    area is lit by the upper hemisphere, cosine-weighted: circus_arena's sky is amber (1.29,
    1.11, 0.60) after the sphere gains, which rotated G-18 d2's tiles 21-26 deg.

    A map needing more than ``max_ratio`` is corrected part-way along the same direction (the
    gains are raised to the power that brings their ratio to the cap), never by clipping the
    low gains: lythwood_lounge needs (0.50, 0.71, 1.79), ratio 3.57, and the former clip to 2.5
    gave (0.67, 0.67, 1.67) — a red residual (1.33, 0.94, 0.93) that turned pastel greens 31-59
    deg toward yellow in 11 of its 32 production renders (theater_01 needs 3.55). The cap is 4.

    Args:
        pixels: ``(H, W, 3)`` linear equirectangular map in Blender's bottom-up row order
            (row 0 at the nadir).
        max_ratio: Largest allowed max/min gain ratio (a near-monochrome map is not "fixed").

    Returns:
        ``(r, g, b)`` gains with mean 1.
    """
    px = np.asarray(pixels, dtype=np.float64)[..., :3]
    h = px.shape[0]
    elevation = ((np.arange(h) + 0.5) / h - 0.5) * math.pi
    weight = (np.cos(elevation) * np.clip(np.sin(elevation), 0.0, None))[:, None, None]
    mean = (px * weight).sum(axis=(0, 1)) / max(float(weight.sum()) * px.shape[1], 1e-12)
    mean = np.maximum(mean, 1e-6)
    gains = mean.mean() / mean
    ratio = float(gains.max() / gains.min())
    if ratio > max_ratio:
        gains = gains ** (math.log(max_ratio) / math.log(ratio))
    gains = gains / gains.mean()
    return float(gains[0]), float(gains[1]), float(gains[2])


def bold_mask(mask: np.ndarray) -> np.ndarray:
    """Grow a boolean mask by one pixel toward its four neighbours (a plus-shaped dilation)."""
    src = np.asarray(mask, dtype=bool)
    out = src.copy()
    out[1:] |= src[:-1]
    out[:-1] |= src[1:]
    out[:, 1:] |= src[:, :-1]
    out[:, :-1] |= src[:, 1:]
    return out


def grow_box(
    box: tuple[int, int, int, int] | None, pixels: int, shape: tuple[int, ...]
) -> tuple[int, int, int, int] | None:
    """An inclusive ``(x0, y0, x1, y1)`` box grown by ``pixels``, clipped to ``shape`` (H, W)."""
    if box is None:
        return None
    h, w = int(shape[0]), int(shape[1])
    x0, y0, x1, y1 = box
    return (
        max(0, x0 - pixels),
        max(0, y0 - pixels),
        min(w - 1, x1 + pixels),
        min(h - 1, y1 + pixels),
    )


def dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Square (Chebyshev) binary dilation by ``radius`` pixels, separable."""
    out = np.asarray(mask, dtype=bool)
    if radius <= 0:
        return out.copy()
    for axis in (0, 1):
        grown = out.copy()
        for step in range(1, radius + 1):
            fwd = np.zeros_like(out)
            bwd = np.zeros_like(out)
            if axis == 0:
                fwd[step:] = out[:-step]
                bwd[:-step] = out[step:]
            else:
                fwd[:, step:] = out[:, :-step]
                bwd[:, :-step] = out[:, step:]
            grown |= fwd | bwd
        out = grown
    return out


def erode(mask: np.ndarray, radius: int) -> np.ndarray:
    """Square binary erosion (outside the frame counts as background)."""
    padded = np.pad(np.asarray(mask, dtype=bool), radius, constant_values=False)
    return ~dilate(~padded, radius)[
        radius : radius + mask.shape[0], radius : radius + mask.shape[1]
    ]


def mask_to_boxes(mask: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Cover a mask exactly with inclusive pixel boxes (row runs merged down columns).

    Args:
        mask: 2-D boolean mask.

    Returns:
        ``(x0, y0, x1, y1)`` boxes whose union is exactly the mask.
    """
    mask = np.asarray(mask, dtype=bool)
    boxes: list[tuple[int, int, int, int]] = []
    open_runs: dict[tuple[int, int], int] = {}
    height = mask.shape[0]
    for y in range(height + 1):
        runs: set[tuple[int, int]] = set()
        if y < height:
            row = np.concatenate([[False], mask[y], [False]]).astype(np.int8)
            diff = np.diff(row)
            starts = np.flatnonzero(diff == 1)
            ends = np.flatnonzero(diff == -1) - 1
            runs = {(int(s), int(e)) for s, e in zip(starts, ends)}
        for run in list(open_runs):
            if run not in runs:
                boxes.append((run[0], open_runs.pop(run), run[1], y - 1))
        for run in runs:
            open_runs.setdefault(run, y)
    return boxes


def downsample_majority(mask: np.ndarray, factor: int = ID_DOWNSAMPLE) -> np.ndarray:
    """Block-majority downsample (a block is set when at least half its pixels are)."""
    mask = np.asarray(mask, dtype=bool)
    h, w = mask.shape
    hq, wq = -(-h // factor), -(-w // factor)
    padded = np.zeros((hq * factor, wq * factor), dtype=np.uint16)
    padded[:h, :w] = mask
    blocks = padded.reshape(hq, factor, wq, factor).sum(axis=(1, 3))
    return blocks * 2 >= factor * factor


# --------------------------------------------------------------------------------------------
# Paint-order stacking
# --------------------------------------------------------------------------------------------


POCKET_MARGIN_PX = 3
# Only a filled body holds a pocket: a grid, line or ring encloses cells, not marks (G-15's start
# tile sits in a grid cell ringed by the lines and must stay on the floor, not float on them).
POCKET_PARENT_SHAPES = frozenset({"disc", "dot", "rect", "square", "triangle", "polygon", "region"})
POCKET_MIN_ENCLOSURE = 0.9


def in_pocket(
    child_box: tuple[int, int, int, int] | None,
    parent_box: tuple[int, int, int, int] | None,
    parent_packed: np.ndarray,
) -> bool:
    """True when a layer sits in a pocket its parent's mask leaves around it.

    The abstract paints a mark over an object by overwriting its pixels, so the recovered masks
    are disjoint: G-8/00003's red star (793 px) is a star-shaped hole in the purple target
    square, and overlap alone rested the star on the ground under the 0.36-high block, absent
    from the ID pass on all 60 frames. A child whose bbox, grown by ``POCKET_MARGIN_PX``, is
    ringed by the parent on at least ``POCKET_MIN_ENCLOSURE`` of its frame pixels was painted on
    top of it. A mover in a maze corridor is not in a pocket (its grown box frame crosses the
    floor), nor is a ring crossing a tile's corners (its frame lies on the ground).

    Args:
        child_box: Inclusive ``(x0, y0, x1, y1)`` of the child's union mask.
        parent_box: The same for the parent.
        parent_packed: The parent's packed union mask.

    Returns:
        Whether the child is enclosed by the parent.
    """
    if child_box is None or parent_box is None:
        return False
    x0, y0, x1, y1 = (
        child_box[0] - POCKET_MARGIN_PX,
        child_box[1] - POCKET_MARGIN_PX,
        child_box[2] + POCKET_MARGIN_PX,
        child_box[3] + POCKET_MARGIN_PX,
    )
    if x0 < parent_box[0] or y0 < parent_box[1] or x1 > parent_box[2] or y1 > parent_box[3]:
        return False
    if (x1 - x0 + 1) * (y1 - y0 + 1) > 0.5 * (parent_box[2] - parent_box[0] + 1) * (
        parent_box[3] - parent_box[1] + 1
    ):
        return False
    crop = np.unpackbits(parent_packed[y0 : y1 + 1], axis=-1)[:, x0 : x1 + 1].astype(bool)
    frame = np.concatenate([crop[0], crop[-1], crop[1:-1, 0], crop[1:-1, -1]])
    return bool(frame.mean() >= POCKET_MIN_ENCLOSURE)


def stack_bases(
    order: Sequence[str],
    union_packed: dict[str, np.ndarray],
    default_base: dict[str, float],
    depth: dict[str, float],
    *,
    epsilon: float = 0.001,
    pocket_parents: Iterable[str] | None = None,
) -> dict[str, float]:
    """Rest each layer on top of every earlier-painted layer its footprint overlaps.

    Paint order is the abstract clip's occlusion order, so honouring it in ``n`` makes a later
    layer occlude an earlier one in the render exactly where it did in the abstract frame.

    Args:
        order: Layer ids in paint order.
        union_packed: Per layer, the packed union of its masks over all frames.
        default_base: Base ``n`` when nothing lies underneath.
        depth: Extent along ``n``.
        epsilon: Per-order-index lift that separates coplanar decals.
        pocket_parents: Layers whose mask can hold a pocket (filled shapes, see
            ``POCKET_PARENT_SHAPES``); None allows every layer.

    Returns:
        Base ``n`` per layer.
    """
    bases: dict[str, float] = {}
    tops: dict[str, float] = {}
    boxes: dict[str, tuple[int, int, int, int] | None] = {}
    holders = None if pocket_parents is None else set(pocket_parents)

    def box_of(layer: str) -> tuple[int, int, int, int] | None:
        if layer not in boxes:
            packed = union_packed.get(layer)
            boxes[layer] = None if packed is None else mask_bbox(np.unpackbits(packed, axis=-1))
        return boxes[layer]

    for index, layer in enumerate(order):
        base = default_base[layer]
        mine = union_packed.get(layer)
        if mine is not None:
            for prior in order[:index]:
                theirs = union_packed.get(prior)
                if theirs is None or theirs.shape != mine.shape:
                    continue
                pocket = (holders is None or prior in holders) and in_pocket(
                    box_of(layer), box_of(prior), theirs
                )
                if np.any(mine & theirs) or pocket:
                    base = max(base, tops[prior])
        base += epsilon * (index + 1)
        bases[layer] = base
        tops[layer] = base + depth[layer]
    return bases


# --------------------------------------------------------------------------------------------
# ID pass
# --------------------------------------------------------------------------------------------


def idpass_frame_stats(
    index_image: np.ndarray, pass_indices: Sequence[int], factor: int = ID_DOWNSAMPLE
) -> dict[str, np.ndarray]:
    """Per-pass statistics of one object-index frame.

    Args:
        index_image: ``(H, W)`` integer object indices (0 = background), row 0 at the top.
        pass_indices: Indices to report, in output order.
        factor: Downsample factor for the stored masks.

    Returns:
        ``count`` (P,), ``centroid`` (P, 2) ``[x, y]`` index convention (NaN when absent),
        ``bbox`` (P, 4) inclusive ``[x0, y0, x1, y1]`` (-1 when absent) and ``mask_q``
        (P, Hq, ceil(Wq/8)) packed block-majority masks.
    """
    img = np.asarray(index_image).astype(np.int64)
    h, w = img.shape
    passes = np.asarray(list(pass_indices), dtype=np.int64)
    top = int(max(img.max(initial=0), passes.max(initial=0))) + 1
    flat = img.ravel()
    counts_all = np.bincount(flat, minlength=top)
    cols = np.tile(np.arange(w, dtype=np.float64), h)
    rows = np.repeat(np.arange(h, dtype=np.float64), w)
    sum_x = np.bincount(flat, weights=cols, minlength=top)
    sum_y = np.bincount(flat, weights=rows, minlength=top)
    # Every label's bounding box from two (label, row) / (label, column) occupancy tables, so
    # each pass's mask is only ever compared inside its own box: the per-pass full-frame
    # ``img == p`` was O(passes x pixels), 0.13 s of every 1024 px frame with 60 layers.
    row_hits = np.bincount((flat * h + (np.arange(h * w) // w)), minlength=top * h) > 0
    col_hits = np.bincount((flat * w + (np.arange(h * w) % w)), minlength=top * w) > 0
    row_hits, col_hits = row_hits.reshape(top, h), col_hits.reshape(top, w)
    hq, wq = -(-h // factor), -(-w // factor)
    count = np.zeros(len(passes), dtype=np.int64)
    centroid = np.full((len(passes), 2), np.nan, dtype=np.float64)
    bbox = np.full((len(passes), 4), -1, dtype=np.int32)
    mask_q = np.zeros((len(passes), hq, -(-wq // 8)), dtype=np.uint8)
    for i, p in enumerate(passes):
        c = int(counts_all[p]) if 0 <= p < top else 0
        count[i] = c
        if c == 0:
            continue
        centroid[i] = (sum_x[p] / c, sum_y[p] / c)
        present_rows = np.flatnonzero(row_hits[p])
        present_cols = np.flatnonzero(col_hits[p])
        x0, x1 = int(present_cols[0]), int(present_cols[-1])
        y0, y1 = int(present_rows[0]), int(present_rows[-1])
        bbox[i] = (x0, y0, x1, y1)
        # Block-aligned crop: blocks outside it are empty, and a crop cut by the frame edge is
        # zero-padded exactly as the full frame is.
        by0, bx0 = (y0 // factor) * factor, (x0 // factor) * factor
        by1 = min(h, -(-(y1 + 1) // factor) * factor)
        bx1 = min(w, -(-(x1 + 1) // factor) * factor)
        blocks = downsample_majority(img[by0:by1, bx0:bx1] == p, factor)
        full = np.zeros((hq, wq), dtype=bool)
        full[
            by0 // factor : by0 // factor + blocks.shape[0],
            bx0 // factor : bx0 // factor + blocks.shape[1],
        ] = blocks
        mask_q[i] = pack_mask(full)
    return {"count": count, "centroid": centroid, "bbox": bbox, "mask_q": mask_q}


def frame_signature(item: dict[str, Any] | None, rows: Sequence[Any], extra: Any = None) -> str:
    """Content hash of a non-rigid layer's per-frame rebuild inputs.

    Args:
        item: The frame's state entry; its ``f`` (frame number) key is ignored, every other
            key counts, in any order.
        rows: Mask rows and merged-children tuples (bytes hashed by content).
        extra: Any further inputs (presentation growth, stroke override).

    Returns:
        A hex digest; equal digests mean the same footprint inputs.
    """
    digest = hashlib.sha1()
    payload = {k: v for k, v in (item or {}).items() if k != "f"}
    digest.update(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode())

    def feed(value: Any) -> None:
        if isinstance(value, (bytes, bytearray, memoryview)):
            digest.update(b"B%d:" % len(value))
            digest.update(bytes(value))
        elif isinstance(value, (tuple, list)):
            digest.update(b"(%d:" % len(value))
            for element in value:
                feed(element)
            digest.update(b")")
        else:
            digest.update(repr(value).encode() + b";")

    feed(list(rows))
    feed(extra)
    return digest.hexdigest()


def render_stdout_phases(text: str) -> dict[str, Any]:
    """Split one render call's Blender status output into phase durations.

    Blender prints one status line per phase (``Fra:4 ... | Time:00:01.93 | ... | Finished``),
    stamped with the time since that render started, and ends with ``Time: 00:02.00 (Saving:
    00:00.01)``. The engine captures that output to a local file (see
    ``blender_engine.BlenderStdoutCapture``) and records these phases per frame.

    Args:
        text: The captured stdout of exactly one ``bpy.ops.render.render`` call.

    Returns:
        ``lines`` (status lines), ``sync_s`` (start to the first ``Sample`` line: depsgraph
        export, BVH, images, kernel), ``path_trace_s`` (first ``Sample`` to ``Finished``,
        denoise included), ``composite_s`` (``Finished`` to the end, less saving),
        ``save_s`` and ``total_s``; a phase whose marker is missing is None.
    """
    lines = 0
    t_sample = t_finished = t_last = total = saving = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("Time:") and "(Saving:" in line:
            head, _, tail = line[len("Time:") :].partition("(Saving:")
            total, saving = _timecode(head), _timecode(tail.rstrip(") "))
            continue
        if not line.startswith("Fra:") or "| Time:" not in line:
            continue
        stamp = _timecode(line.split("| Time:", 1)[1].split("|", 1)[0])
        if stamp is None:
            continue
        lines += 1
        t_last = stamp
        last_field = line.rsplit("|", 1)[-1].strip()
        if t_sample is None and last_field.startswith("Sample "):
            t_sample = stamp
        if t_finished is None and last_field == "Finished":
            t_finished = stamp
    end = total if total is not None else t_last

    def span(a: float | None, b: float | None) -> float | None:
        return None if a is None or b is None else round(max(0.0, b - a), 3)

    composite_end = None if end is None else end - (saving or 0.0)
    return {
        "lines": lines,
        "sync_s": span(0.0, t_sample),
        "path_trace_s": span(t_sample, t_finished),
        "composite_s": span(t_finished, composite_end),
        "save_s": None if saving is None else round(saving, 3),
        "total_s": None if end is None else round(end, 3),
    }


def _timecode(text: str) -> float | None:
    """Seconds from Blender's ``[HH:]MM:SS.ss`` timecode, or None."""
    parts = text.strip().split(":")
    try:
        values = [float(p) for p in parts]
    except ValueError:
        return None
    if not 1 <= len(values) <= 3:
        return None
    seconds = 0.0
    for value in values:
        seconds = seconds * 60.0 + value
    return seconds


# --------------------------------------------------------------------------------------------
# Misc
# --------------------------------------------------------------------------------------------


def texture_anchor_px(ref_bbox: Sequence[float], bbox: Sequence[float]) -> tuple[float, float]:
    """How far a non-rigid layer's texture should travel, in pixels, from its reference frame.

    A non-rigid track is rebuilt every frame, so its texture is whatever the UVs of the new
    mesh say. World-anchored UVs are right for a shape that deforms in place (a liquid level
    rising, a bar growing: the material must not slide) and wrong for one that also travels
    (the shape would move over a fixed texture). Per axis, the bbox edge that moved LEAST is
    taken as the carried motion: both edges moving the same way is a translation (the smaller
    move is carried), edges moving apart or one edge pinned is growth (nothing is carried).

    Args:
        ref_bbox: ``[x0, y0, x1, y1]`` at the reference frame.
        bbox: ``[x0, y0, x1, y1]`` at the frame being built.

    Returns:
        ``(du, dv)`` in pixels (image right, image down).
    """
    shift = []
    for lo, hi in ((0, 2), (1, 3)):
        d_lo = float(bbox[lo]) - float(ref_bbox[lo])
        d_hi = float(bbox[hi]) - float(ref_bbox[hi])
        if d_lo * d_hi <= 0.0:
            shift.append(0.0)
        else:
            shift.append(d_lo if abs(d_lo) < abs(d_hi) else d_hi)
    return shift[0], shift[1]


def low_contrast_layers(
    ground_rgb: Sequence[float] | None,
    layers: Iterable[tuple[str, str, Sequence[float] | None]],
    threshold: float = 30.0,
) -> list[dict[str, Any]]:
    """Built layers whose surface colour nearly equals the ground's.

    A diagnostic, not a gate: the plan's colours are the compiler's call, but a grid painted
    (195, 199, 195) on a ground predicted at (192, 192, 192) renders invisible, and that is
    worth a line in ``render.json`` before a reviewer finds it by eye.

    Args:
        ground_rgb: The ground's expected sRGB colour (None skips the check).
        layers: ``(layer id, archetype, expected sRGB)`` per built layer.
        threshold: Maximum Euclidean sRGB distance that is flagged.

    Returns:
        One ``{"layer", "archetype", "rgb", "ground_rgb", "distance"}`` per flagged layer.
    """
    if ground_rgb is None:
        return []
    ground = np.asarray(list(ground_rgb)[:3], dtype=np.float64)
    flagged = []
    for layer, archetype, rgb in layers:
        if rgb is None:
            continue
        colour = np.asarray(list(rgb)[:3], dtype=np.float64)
        distance = float(np.linalg.norm(colour - ground))
        if distance <= threshold:
            flagged.append(
                {
                    "layer": layer,
                    "archetype": archetype,
                    "rgb": [round(float(c)) for c in colour],
                    "ground_rgb": [round(float(c)) for c in ground],
                    "distance": round(distance, 2),
                }
            )
    return flagged


PLAN_SCHEMA = "bench500-plan/v1"
RENDERABLE_PLAN_STATUSES = ("ready",)


def plan_refusal(plan: Any) -> dict[str, Any] | None:
    """Why the generic engine must not render a plan, or None when it may.

    Only ``bench500-plan/v1`` plans with ``status: ready`` are renderable. ``needs_plugin``
    plans (the card needs a family plugin) are written by the compiler precisely so that a
    generic engine refuses them; any other or missing status (``blocked``, a typo, a
    ``blocked.json`` passed by mistake) is refused too, because rendering it would ship a video
    whose answer nothing vouches for.

    Args:
        plan: Parsed plan JSON.

    Returns:
        ``{"plan_schema", "plan_status", "reason"}`` when refused, else None.
    """
    if not isinstance(plan, dict):
        return {"plan_schema": None, "plan_status": None, "reason": "plan is not a JSON object"}
    schema = plan.get("schema")
    status = plan.get("status")
    reason = None
    if schema != PLAN_SCHEMA:
        reason = f"plan schema {schema!r} is not {PLAN_SCHEMA!r}"
    elif status == "needs_plugin":
        reason = "plan needs a family plugin (card plugin.needed); the generic engine refuses it"
    elif status is None:
        reason = "plan has no status; only 'ready' plans are renderable"
    elif status not in RENDERABLE_PLAN_STATUSES:
        reason = f"plan status {status!r} is not renderable; only 'ready' plans are"
    if reason is None:
        return None
    return {"plan_schema": schema, "plan_status": status, "reason": reason}


def srgb_to_linear(rgb255: Sequence[float]) -> tuple[float, float, float]:
    """8-bit sRGB to scene-linear (Blender colour sockets are linear)."""
    out = []
    for value in list(rgb255)[:3]:
        c = max(0.0, min(1.0, float(value) / 255.0))
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out[0], out[1], out[2]


# Mirror of ``compile_plans.PLAIN_SURFACE_EXCLUDED_HAZARDS``: render-scale patterns a keep-rule
# answer surface must not carry (O-27/00001 d0/d4's pink ball in CorrugatedSteel005 stripes).
PLAIN_SURFACE_EXCLUDED_HAZARDS = frozenset({"stripes", "fine_noise"})


def unplain_surface(binding: dict[str, Any], asset_index: dict[str, Any]) -> list[str]:
    """Patterns an answer-bearing keep-rule binding's scanned set would paint over its colour.

    The engine-side guard for plans compiled before the plain-surface rule: a non-empty result
    means the binding is built as a flat colour (``base_rgb``) instead of the named scan.

    Args:
        binding: Plan binding.
        asset_index: ``bench500-asset-index/v1`` document (may be empty).

    Returns:
        Sorted hazard names, empty when the binding may keep its set.
    """
    pbr = binding.get("pbr")
    if (
        not pbr
        or binding.get("answer_bearing") is not True
        or binding.get("colour_rule") not in ("keep_hue", "keep_exact")
    ):
        return []
    entry = next((e for e in asset_index.get("pbr") or [] if e.get("name") == pbr), None)
    if entry is None:
        return []
    return sorted(set(entry.get("ground_hazards") or []) & PLAIN_SURFACE_EXCLUDED_HAZARDS)


def seed_from(*parts: Any) -> int:
    """Deterministic 32-bit seed from ``sha256('|'.join(parts))``."""
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(digest[:4], "big")


def sha256_file(path: Any) -> str:
    """sha256 of a file's bytes."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_rings(value: Any) -> list[np.ndarray]:
    """Accept a single ring ``[[x, y], ...]`` or a list of rings and return a list of rings."""
    if value is None:
        return []
    arr = value
    if isinstance(arr, np.ndarray):
        arr = arr.tolist()
    if not arr:
        return []
    first = arr[0]
    if isinstance(first, (int, float)):
        flat = np.asarray(arr, dtype=np.float64).reshape(-1, 2)
        return [flat]
    if first and isinstance(first[0], (int, float)):
        return [np.asarray(arr, dtype=np.float64).reshape(-1, 2)]
    return [np.asarray(ring, dtype=np.float64).reshape(-1, 2) for ring in arr if len(ring) >= 3]


def point_in_ring(points: Any, ring: Any) -> np.ndarray:
    """Even-odd point-in-polygon test, vectorised over points."""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    poly = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    inside = np.zeros(len(pts), dtype=bool)
    if len(poly) < 3:
        return inside
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    x0, y0 = poly[:, 0][None, :], poly[:, 1][None, :]
    x1, y1 = np.roll(poly[:, 0], -1)[None, :], np.roll(poly[:, 1], -1)[None, :]
    crosses = (y0 > y) != (y1 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        x_at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    hits = crosses & (x < x_at)
    return (hits.sum(axis=1) % 2).astype(bool)


def ring_nesting(rings: Sequence[Any]) -> list[bool]:
    """Per ring, whether it is a hole (contained by an odd number of the other rings)."""
    cleaned = [np.asarray(r, dtype=np.float64).reshape(-1, 2) for r in rings]
    holes: list[bool] = []
    for i, ring in enumerate(cleaned):
        if len(ring) == 0:
            holes.append(False)
            continue
        probe = ring[:1]
        depth = sum(
            1 for j, other in enumerate(cleaned) if j != i and bool(point_in_ring(probe, other)[0])
        )
        holes.append(depth % 2 == 1)
    return holes


# Disc-likeness of a traced outline (``disc_circularity``): specks are outer rings below this
# fraction of the body's area; holes up to this fraction of the filled body count as filled; the
# reference radius is this percentile of the body's arc-length-sampled boundary radius.
CIRCULARITY_SPECK_FRACTION = 0.02
CIRCULARITY_HOLE_FILL_MAX = 0.15
CIRCULARITY_RADIUS_PERCENTILE = 95.0


def disc_circularity(
    rings: Sequence[Any], hole_flags: Sequence[bool], centre: Sequence[float], area: float
) -> float:
    """Area over the area of the centred disc that reaches the outline: 1.0 disc, 0.67 square.

    Built for pixel-traced masks of shaded abstract spheres, which the plain max-radius ratio
    rejected: O-27/00001's balls (57 px) read 0.77 / 0.78 < 0.8 because the specular highlight
    is a 97 px hole in the body mask (a separate track drawn on top), a few 1 px antialias specks
    lie outside the outline, and one 3 px spur set the maximum radius. The balls fell back to
    1.1-unit-tall extruded cylinders whose sun shadow read as a black capsule on each ball (d2).
    Here specks (< ``CIRCULARITY_SPECK_FRACTION`` of the body) are ignored, small interior holes
    (<= ``CIRCULARITY_HOLE_FILL_MAX`` of the filled body) count as filled -- an annulus keeps its
    hole (0.55) -- and the radius is the ``CIRCULARITY_RADIUS_PERCENTILE`` of the boundary
    radius sampled uniformly along the body outline. A shape with two or more substantial outer
    rings keeps the plain ratio over all of them.

    Args:
        rings: Outline rings (any consistent 2-D coordinates).
        hole_flags: Per ring, whether it is a hole.
        centre: Shape centre in the rings' coordinates.
        area: Shape area (holes excluded), same units squared.

    Returns:
        The ratio (0.0 for an empty shape).
    """
    arrays = [np.asarray(r, dtype=np.float64).reshape(-1, 2) for r in rings]
    flags = list(hole_flags) if len(hole_flags) == len(arrays) else ring_nesting(arrays)
    outer = [r for r, hole in zip(arrays, flags) if not hole and len(r) >= 3]
    if not outer or area <= 0:
        return 0.0
    cx, cy = float(centre[0]), float(centre[1])
    areas = [abs(ring_signed_area(r)) for r in outer]
    body_i = int(np.argmax(areas))
    filled = areas[body_i]
    if any(a >= CIRCULARITY_SPECK_FRACTION * filled for i, a in enumerate(areas) if i != body_i):
        pts = np.vstack(outer)
        r_max = float(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy).max())
        return float(area / max(math.pi * r_max**2, 1e-12))
    holes = sum(abs(ring_signed_area(r)) for r, hole in zip(arrays, flags) if hole)
    numerator = filled if holes <= CIRCULARITY_HOLE_FILL_MAX * filled else float(area)
    closed = np.vstack([outer[body_i], outer[body_i][:1]])
    cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(closed, axis=0).T))])
    if cum[-1] <= 0:
        return 0.0
    t = np.linspace(0.0, cum[-1], 361)[:-1]
    radius = np.hypot(np.interp(t, cum, closed[:, 0]) - cx, np.interp(t, cum, closed[:, 1]) - cy)
    r_ref = float(np.percentile(radius, CIRCULARITY_RADIUS_PERCENTILE))
    return float(numerator / max(math.pi * r_ref**2, 1e-12))


def trace_mask_rings(mask: np.ndarray) -> list[np.ndarray]:
    """Exact outlines of a mask along pixel EDGES (continuous image coordinates).

    Every boundary between a set and an unset pixel becomes a unit lattice edge, oriented so the
    set pixel is on its right as seen in the image; edges are chained into closed rings, taking
    the right turn at saddle vertices (4-connectivity, so diagonal neighbours stay separate
    rings), and collinear vertices are dropped. The rings reproduce the mask exactly -- no
    half-pixel guesswork and no self-intersections, unlike contours through pixel centres,
    which collapse on 1-2 px strokes.

    Args:
        mask: 2-D boolean mask.

    Returns:
        Rings of ``(x, y)`` lattice points (pixel-edge coordinates). Outer boundaries run
        clockwise as seen in the image (POSITIVE shoelace area in these y-down coordinates) and
        holes the other way.
    """
    src = np.asarray(mask, dtype=bool)
    box = mask_bbox(src) if src.ndim == 2 and src.size else None
    if box is None:
        return []
    # Trace only the mask's bounding box (a small layer in a 1024 px frame spent 16 ms per call
    # on full-frame nonzero scans, rebuilt every frame): row-major order inside the crop is the
    # full frame's order, so the edges, their chaining and the rings are identical.
    bx0, by0, bx1, by1 = box
    m = np.pad(src[by0 : by1 + 1, bx0 : bx1 + 1], 1)
    inner = m[1:-1, 1:-1]
    edges: list[np.ndarray] = []
    # (start_dx, start_dy, end_dx, end_dy) relative to pixel (c, r)'s top-left corner.
    for neighbour, offsets in (
        (m[:-2, 1:-1], (0, 0, 1, 0)),  # top: left-to-right
        (m[2:, 1:-1], (1, 1, 0, 1)),  # bottom: right-to-left
        (m[1:-1, :-2], (0, 1, 0, 0)),  # left: bottom-to-top
        (m[1:-1, 2:], (1, 0, 1, 1)),  # right: top-to-bottom
    ):
        rows, cols = np.nonzero(inner & ~neighbour)
        if len(rows):
            rows, cols = rows + by0, cols + bx0
            sx0, sy0, ex0, ey0 = offsets
            edges.append(np.stack([cols + sx0, rows + sy0, cols + ex0, rows + ey0], axis=1))
    if not edges:
        return []
    all_edges = np.concatenate(edges).astype(np.int64)
    outgoing: dict[tuple[int, int], list[int]] = {}
    for index, (sx, sy, _, _) in enumerate(all_edges.tolist()):
        outgoing.setdefault((sx, sy), []).append(index)
    used = np.zeros(len(all_edges), dtype=bool)
    rings: list[np.ndarray] = []
    for first in range(len(all_edges)):
        if used[first]:
            continue
        points: list[tuple[int, int]] = []
        current = first
        while True:
            used[current] = True
            sx, sy, ex, ey = (int(v) for v in all_edges[current])
            points.append((sx, sy))
            dx, dy = ex - sx, ey - sy
            options = [i for i in outgoing.get((ex, ey), []) if not used[i]]
            if not options:
                break
            if len(options) > 1:
                right = (-dy, dx)
                options.sort(
                    key=lambda i: (
                        0
                        if (
                            int(all_edges[i, 2] - all_edges[i, 0]),
                            int(all_edges[i, 3] - all_edges[i, 1]),
                        )
                        == right
                        else 1
                    )
                )
            current = options[0]
        pts = np.asarray(points, dtype=np.float64)
        if len(pts) >= 4:
            prev = np.roll(pts, 1, axis=0)
            nxt = np.roll(pts, -1, axis=0)
            d1, d2 = pts - prev, nxt - pts
            turn = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
            pts = pts[np.abs(turn) > 1e-9]
        if len(pts) >= 3:
            rings.append(pts)
    return rings


def simplify_ring(ring: Any, tolerance: float) -> np.ndarray:
    """Douglas-Peucker on a closed ring (tolerance below half a pixel keeps strokes apart)."""
    pts = clean_ring(ring)
    if len(pts) < 5 or tolerance <= 0:
        return pts
    start = 0
    far = int(np.argmax(np.hypot(*(pts - pts[start]).T)))

    def dp(chain: np.ndarray) -> list[int]:
        keep = np.zeros(len(chain), dtype=bool)
        keep[0] = keep[-1] = True
        stack = [(0, len(chain) - 1)]
        while stack:
            i, j = stack.pop()
            if j <= i + 1:
                continue
            a, b = chain[i], chain[j]
            seg = b - a
            length = float(np.hypot(*seg))
            mid = chain[i + 1 : j]
            if length < 1e-12:
                dist = np.hypot(*(mid - a).T)
            else:
                dist = np.abs(seg[0] * (mid[:, 1] - a[1]) - seg[1] * (mid[:, 0] - a[0])) / length
            k = int(np.argmax(dist))
            if dist[k] > tolerance:
                split = i + 1 + k
                keep[split] = True
                stack.extend([(i, split), (split, j)])
        return list(np.flatnonzero(keep))

    first = pts[start : far + 1]
    second = np.vstack([pts[far:], pts[:1]])
    keep_first = dp(first)
    keep_second = [far + i for i in dp(second)[1:-1]]
    order = sorted(set(keep_first) | set(keep_second))
    out = pts[order]
    return out if len(out) >= 3 else pts


# --------------------------------------------------------------------------------------------
# Answer-mark presentation (plan binding ``presentation``)
# --------------------------------------------------------------------------------------------


def grow_mask(mask: np.ndarray, pixels: int) -> np.ndarray:
    """Grow a boolean mask by ``pixels`` with an octagonal (near-round) kernel.

    Alternates a plus-shaped and a square one-pixel step, so a thin ring widens evenly on both
    sides and its centroid is unchanged.
    """
    out = np.asarray(mask, dtype=bool)
    for step in range(max(0, int(pixels))):
        out = bold_mask(out) if step % 2 == 0 else dilate(out, 1)
    return out


def halo_levels(mask: np.ndarray, pixels: int, level: float) -> np.ndarray:
    """A float mask image: 1.0 on the ink, ``level`` on a ``pixels``-wide ring around it."""
    ink = np.asarray(mask, dtype=bool)
    ring = grow_mask(ink, pixels) & ~ink
    out = ink.astype(np.float32)
    out[ring] = float(level)
    return out


# --------------------------------------------------------------------------------------------
# World cue (plan ``world_cue``): set elements outside the play area
# --------------------------------------------------------------------------------------------

CUE_GAP = 0.02
CUE_PAINT_HEIGHT = 0.004
CUE_DASH = (0.6, 0.4)
CUE_HAZARD_BLOCK = 0.3
CUE_HAZARD_DARK = (28, 28, 30)
CUE_TILE = (0.16, 0.03)
CUE_ROD_OFFSET = 0.3
CUE_ALONG_SIDE = 0.62
_CORNER_SIGNS = {
    "top_left": (-1.0, 1.0),
    "top_right": (1.0, 1.0),
    "bottom_left": (-1.0, -1.0),
    "bottom_right": (1.0, -1.0),
}
_SIDES = ("top", "bottom", "left", "right")


def _sides(value: Any) -> list[str]:
    if value in (None, "all"):
        return list(_SIDES)
    if isinstance(value, str):
        return [s for s in value.replace("|", ",").split(",") if s.strip() in _SIDES]
    return [str(s) for s in value if str(s) in _SIDES]


def _side_band(
    side: str, inner_a: float, inner_b: float, reach_a: float, reach_b: float, o0: float, o1: float
) -> tuple[list[float], list[float]]:
    """``(lo_ab, hi_ab)`` of a band from ``o0`` to ``o1`` beyond one side of the inner box."""
    if side == "top":
        return [-reach_a, inner_b + o0], [reach_a, inner_b + o1]
    if side == "bottom":
        return [-reach_a, -inner_b - o1], [reach_a, -inner_b - o0]
    if side == "left":
        return [-inner_a - o1, -reach_b], [-inner_a - o0, reach_b]
    return [inner_a + o0, -reach_b], [inner_a + o1, reach_b]


def cue_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """Primitive solids for one world-cue item, all outside ``|a| <= inner_a, |b| <= inner_b``.

    Args:
        item: A plan ``world_cue.items`` entry.
        inner_a: Half extent (plane ``a``) the cue must stay outside (board or play area plus
            clearance).
        inner_b: Same along ``b``.
        reach_a: How far along ``a`` a side band runs (the visible half extent).
        reach_b: Same along ``b``.
        n0: Height of the surface the cue stands on.

    Returns:
        Dicts ``{"kind": "box", "lo", "hi", "rgb", "bevel"}``, ``{"kind": "cylinder" | "torus" |
        "ellipsoid", ...}``; ``rgb`` is set only where a primitive differs from the item colour.
    """
    kind = str(item.get("type"))
    out: list[dict[str, Any]] = []
    if kind in ("edge_strip", "slab"):
        width = float(item.get("width") or 0.3)
        height = float(item.get("height") or 0.05)
        sides = _sides(item.get("sides", item.get("side")))
        o0 = CUE_GAP if kind == "edge_strip" else CUE_GAP + float(item.get("offset") or 0.16)
        grow = width + o0 if (kind == "edge_strip" and len(sides) > 1) else 0.0
        for side in sides:
            lo, hi = _side_band(
                side, inner_a, inner_b, reach_a + grow, reach_b + grow, o0, o0 + width
            )
            if side in ("left", "right") and len(sides) > 1:
                lo[1], hi[1] = -(inner_b + o0), inner_b + o0
            out.append(
                {
                    "kind": "box",
                    "lo": [lo[0], lo[1], n0],
                    "hi": [hi[0], hi[1], n0 + height],
                    "bevel": min(0.3 * height, 0.3 * width, 0.02),
                }
            )
    elif kind == "stripe_marks":
        width = float(item.get("width") or 0.08)
        offset = float(item.get("offset") or 0.3)
        style = str(item.get("style") or "line")
        for side in _sides(item.get("side", item.get("sides"))):
            lo, hi = _side_band(side, inner_a, inner_b, reach_a, reach_b, offset, offset + width)
            along = 0 if side in ("top", "bottom") else 1
            start, stop = lo[along], hi[along]
            if style == "line":
                pieces = [(start, stop, None)]
            elif style == "dashes":
                step = CUE_DASH[0] + CUE_DASH[1]
                pieces = [
                    (x, min(x + CUE_DASH[0], stop), None) for x in np.arange(start, stop, step)
                ]
            elif style == "hazard":
                pieces = [
                    (x, min(x + CUE_HAZARD_BLOCK, stop), None if i % 2 == 0 else CUE_HAZARD_DARK)
                    for i, x in enumerate(np.arange(start, stop, CUE_HAZARD_BLOCK))
                ]
            else:  # tiles
                step = CUE_TILE[0] + CUE_TILE[1]
                pieces = [
                    (x, min(x + CUE_TILE[0], stop), None) for x in np.arange(start, stop, step)
                ]
            for p0, p1, colour in pieces:
                if p1 - p0 <= 1e-6:
                    continue
                plo, phi = list(lo), list(hi)
                plo[along], phi[along] = float(p0), float(p1)
                prim = {
                    "kind": "box",
                    "lo": [plo[0], plo[1], n0],
                    "hi": [phi[0], phi[1], n0 + CUE_PAINT_HEIGHT],
                    "bevel": 0.0,
                }
                if colour is not None:
                    prim["rgb"] = list(colour)
                out.append(prim)
    elif kind in ("plate", "cup", "rock", "box"):
        sa, sb = _CORNER_SIGNS.get(str(item.get("corner") or "top_left"), (-1.0, 1.0))
        height = float(item.get("height") or 0.1)
        if kind == "box":
            size = item.get("size") or [0.6, 0.6]
            half_a, half_b = float(size[0]) / 2.0, float(size[1]) / 2.0
            ca = sa * CUE_ALONG_SIDE * inner_a
            cb = sb * (inner_b + CUE_GAP + half_b)
            out.append(
                {
                    "kind": "box",
                    "lo": [ca - half_a, cb - half_b, n0],
                    "hi": [ca + half_a, cb + half_b, n0 + height],
                    "bevel": min(0.15 * height, 0.03),
                }
            )
        else:
            radius = float(item.get("radius") or 0.4)
            # In the side margin (fully in frame), a third of the way in from the corner.
            ca = sa * CUE_ALONG_SIDE * inner_a
            cb = sb * (inner_b + CUE_GAP + radius)
            if kind == "plate":
                rim = max(0.5 * height, 0.02)
                out.append(
                    {"kind": "cylinder", "centre": [ca, cb], "n0": n0, "radius": 0.62 * radius,
                     "depth": 0.5 * height}
                )  # fmt: skip
                out.append(
                    {"kind": "torus", "centre": [ca, cb], "n0": n0, "major": radius - rim,
                     "minor": rim}
                )  # fmt: skip
            elif kind == "cup":
                out.append(
                    {"kind": "cylinder", "centre": [ca, cb], "n0": n0, "radius": radius,
                     "depth": height}
                )  # fmt: skip
            else:
                out.append(
                    {"kind": "ellipsoid", "centre": [ca, cb], "n0": n0, "radius": radius,
                     "height": height}
                )  # fmt: skip
    elif kind == "rod":
        radius = float(item.get("radius") or 0.04)
        length = float(item.get("length") or 1.5)
        side = (_sides(item.get("side")) or ["right"])[0]
        offset = CUE_ROD_OFFSET
        if side in ("left", "right"):
            a = (inner_a + CUE_GAP + offset) * (1.0 if side == "right" else -1.0)
            lo, hi = [a - radius, -length / 2.0], [a + radius, length / 2.0]
        else:
            b = (inner_b + CUE_GAP + offset) * (1.0 if side == "top" else -1.0)
            lo, hi = [-length / 2.0, b - radius], [length / 2.0, b + radius]
        out.append(
            {"kind": "box", "lo": [lo[0], lo[1], n0], "hi": [hi[0], hi[1], n0 + 2.0 * radius],
             "bevel": 0.8 * radius}
        )  # fmt: skip
    return out


def primitive_corners(prim: dict[str, Any]) -> np.ndarray:
    """The 8 plane-local corners of a primitive's bounding box."""
    if prim["kind"] == "box":
        lo, hi = prim["lo"], prim["hi"]
    else:
        ca, cb = prim["centre"]
        r = float(prim.get("radius") or 0.0)
        if prim["kind"] == "torus":
            r = float(prim["major"]) + float(prim["minor"])
            top = 2.0 * float(prim["minor"])
        elif prim["kind"] == "ellipsoid":
            top = float(prim["height"])
        else:
            top = float(prim["depth"])
        lo = [ca - r, cb - r, float(prim["n0"])]
        hi = [ca + r, cb + r, float(prim["n0"]) + top]
    return np.array(
        [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])],
        dtype=np.float64,
    )


def raster_convex(polygon: np.ndarray, width: int, height: int, factor: int = 8) -> np.ndarray:
    """Cells (``factor`` px) whose centre lies inside a convex pixel-space polygon."""
    hq, wq = -(-height // factor), -(-width // factor)
    poly = np.asarray(polygon, dtype=np.float64)
    if len(poly) < 3 or not np.all(np.isfinite(poly)):
        return np.zeros((hq, wq), dtype=bool)
    ys, xs = np.mgrid[0:hq, 0:wq]
    px, py = (xs + 0.5) * factor, (ys + 0.5) * factor
    inside = np.ones((hq, wq), dtype=bool)
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        inside &= (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0) >= 0
    if not inside.any():
        # clockwise polygon (pixel y points down): test the other orientation
        inside = np.ones((hq, wq), dtype=bool)
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            inside &= (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0) <= 0
    return inside


def cue_intrudes(
    camera: Any,
    prim: dict[str, Any],
    play_half: tuple[float, float],
    play_top: float,
    width: int,
    height: int,
    factor: int = 8,
) -> bool:
    """True when a cue primitive's projection reaches the projected play area.

    The play area is taken at its floor (``n = 0``) and at the top of its tallest layer, so a
    cue that would occlude a standing object under an oblique camera is caught too.
    """
    corners = camera.project_local(primitive_corners(prim))
    if not np.all(np.isfinite(corners)):
        return True
    cue_mask = raster_convex(convex_hull(corners), width, height, factor)
    if not cue_mask.any():
        return False
    ha, hb = play_half
    play = np.array(
        [[x, y, z] for x in (-ha, ha) for y in (-hb, hb) for z in (0.0, max(play_top, 0.0))]
    )
    play_mask = raster_convex(convex_hull(camera.project_local(play)), width, height, factor)
    return bool((cue_mask & play_mask).any())
