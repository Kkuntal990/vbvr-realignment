#!/usr/bin/env python3
"""Plate-layout twin gate: find the objects on the fitted plate and pin them to the twin.

For each item this script

1. detects the declared objects on ``images/plate.png`` by HSV colour + connected
   components (dominoes: blue; O-32 ball: red, track: blue; G-21 door: dark band, objects:
   yellow/green; O-15 ball: bright green);
2. derives ``abstract_to_source`` -- the map from abstract-twin pixels (or O-15 metadata
   pixels) to source-plate pixels -- from object correspondences, and writes it into
   ``fit.json``;
3. writes the expected final state (fallen set / endpoint + path / permanence / bounce
   polyline) in fitted 832x480 pixels;
4. places the CAUSE and WRONG-CAUSE impulses on the detected projectile and derives the
   impulse angle from the twin's latent state where the registry asks for it;
5. writes ``layout.json`` and ``layout_overlay.png`` (boxes, names, cause arrows, expected
   path) for eyeballing.

All coordinates in ``layout.json`` are fitted pixels with y measured from the TOP; the CSV
builder converts to Goal Force's bottom-origin ``coordy``.  Angles are CCW with y UP.

Example:
    python scripts/natural_alt/ccnf_plate_layout.py --family O-24
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_build_force_csv import (  # noqa: E402
    angle_yup_from_vector,
    angle_yup_from_ydown_radians,
    blob_travel_px,
    vector_from_angle_yup,
)
from ccnf_fit_plate import (  # noqa: E402
    PlateFit,
    abstract_to_fitted,
    apply_affine,
    fitted_to_source,
    load_fit,
    read_frames,
)
from ccnf_items import (  # noqa: E402
    INPUT_ROOT,
    TARGET_HEIGHT,
    TARGET_WIDTH,
    CcnfItem,
    DetectorSpec,
    ForceSpec,
    HsvRange,
    selected_items,
)

logger = logging.getLogger(__name__)

PASS = "PASS"
FAIL = "FAIL"

FRAME_DIAG = math.hypot(TARGET_WIDTH, TARGET_HEIGHT)

# Twin-layout bars (docs/natural-route-alt.md step 2).  Frozen with the gate thresholds:
# every PASS/FAIL the layout writes derives from a value in this dict, and the dict is
# copied into layout.json so the freeze SHA covers it.
FROZEN_LAYOUT_BARS: dict[str, float | int] = {
    "domino_spacing_pearson_min": 0.95,
    "rigid_start_tolerance_frac": 1.0 / 30.0,
    # O-24's abstract twin is NOT evenly spaced (spacing [44,100,37,36,45,45,35]) while the
    # plate is (except the gap), so one global x-affine leaves per-domino residuals up to
    # ~26 px.  That map only warps the abstract control clip -- the fallen set is
    # index-based and the control is re-detected de novo after warping -- and is never used
    # for a coordinate, so its bar is the rigid-start tolerance (1/30 diag).
    "domino_x_affine_max_residual_frac": 1.0 / 30.0,
    "object_margin_min_px": 8,
}
DOMINO_SPACING_PEARSON_MIN = float(FROZEN_LAYOUT_BARS["domino_spacing_pearson_min"])
RIGID_START_TOLERANCE_FRAC = float(FROZEN_LAYOUT_BARS["rigid_start_tolerance_frac"])

# Abstract-twin palettes (flat VBVR colours; ranges are generous on purpose).
ABSTRACT_BLUE = HsvRange((95, 60, 60), (130, 255, 255))
ABSTRACT_RED = (HsvRange((0, 120, 120), (10, 255, 255)), HsvRange((170, 120, 120), (180, 255, 255)))
ABSTRACT_YELLOW = HsvRange((18, 60, 150), (40, 255, 255))
ABSTRACT_GREEN = HsvRange((40, 40, 120), (100, 255, 255))
ABSTRACT_GREY = HsvRange((0, 0, 150), (180, 30, 225))

# O-15 arena: the wall inset used by the generator (metadata space, 1024 square).
O15_IMAGE_SIZE = 1024
O15_WALL_INSET = 60


@dataclass
class Component:
    """One detected connected component in fitted (or abstract) pixels."""

    bbox: list[int]
    centroid: list[float]
    area: int

    @property
    def width(self) -> int:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> int:
        return self.bbox[3] - self.bbox[1]

    def to_dict(self) -> dict[str, Any]:
        return {"bbox": list(self.bbox), "centroid": list(self.centroid), "area": self.area}


@dataclass
class LayoutObject:
    """A named object on the fitted plate."""

    name: str
    role: str
    bbox: list[int]
    centroid: list[float]
    hsv_lo: list[int]
    hsv_hi: list[int]
    area: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = {
            "name": self.name,
            "role": self.role,
            "bbox": list(self.bbox),
            "centroid": list(self.centroid),
            "hsv_lo": list(self.hsv_lo),
            "hsv_hi": list(self.hsv_hi),
            "area": self.area,
        }
        data.update(self.extra)
        return data


def colour_mask(bgr: np.ndarray, ranges: Sequence[HsvRange]) -> np.ndarray:
    """Union of ``cv2.inRange`` masks in HSV."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = np.zeros(bgr.shape[:2], dtype=np.uint8)
    for rng in ranges:
        mask |= cv2.inRange(hsv, np.array(rng.lo, dtype=np.uint8), np.array(rng.hi, dtype=np.uint8))
    return mask


def fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill enclosed holes (e.g. the printed numerals on a domino face)."""
    inverted = cv2.bitwise_not(mask)
    padded = cv2.copyMakeBorder(inverted, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
    flood = np.zeros((padded.shape[0] + 2, padded.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(padded, flood, (0, 0), 0)
    holes = padded[1:-1, 1:-1]
    return mask | holes


def find_components(
    bgr: np.ndarray, spec: DetectorSpec, open_px: int = 3
) -> tuple[list[Component], np.ndarray]:
    """Detect the components matching ``spec`` (sorted left to right) and return the mask."""
    mask = colour_mask(bgr, spec.hsv)
    height, width = mask.shape
    if spec.region is not None:
        fx0, fy0, fx1, fy1 = spec.region
        keep = np.zeros_like(mask)
        keep[int(fy0 * height) : int(fy1 * height), int(fx0 * width) : int(fx1 * width)] = 255
        mask &= keep
    kernel = np.ones((open_px, open_px), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    if spec.fill_holes:
        mask = fill_holes(mask)
    comps = _label_components(mask, spec.min_area, spec.split_px)
    comps.sort(key=lambda c: c.area, reverse=True)
    if spec.count > 0:
        comps = comps[: spec.count]
    comps.sort(key=lambda c: c.centroid[0])
    return comps, mask


def _label_components(mask: np.ndarray, min_area: int, split_px: int) -> list[Component]:
    """Connected components of ``mask``; ``split_px`` erodes first to separate touching parts.

    With ``split_px`` > 0 the labels are found on the eroded mask and each one is grown back
    by the same amount inside the original mask, so bboxes and areas describe the un-eroded
    pieces while pieces that merely touch stay separate.
    """
    if split_px <= 0:
        count, _, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
        comps: list[Component] = []
        for index in range(1, count):
            x, y, w, h, area = (int(v) for v in stats[index])
            if area < min_area:
                continue
            cx, cy = (float(v) for v in centroids[index])
            comps.append(Component([x, y, x + w, y + h], [cx, cy], area))
        return comps
    kernel = np.ones((split_px, split_px), dtype=np.uint8)
    eroded = cv2.erode(mask, kernel)
    count, labels, _, _ = cv2.connectedComponentsWithStats(eroded, connectivity=8)
    comps = []
    for index in range(1, count):
        part = ((labels == index).astype(np.uint8)) * 255
        grown = cv2.dilate(part, kernel) & mask
        area = int(np.count_nonzero(grown))
        if area < min_area:
            continue
        ys, xs = np.nonzero(grown)
        comps.append(
            Component(
                [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                [float(xs.mean()), float(ys.mean())],
                area,
            )
        )
    return comps


def merge_components(comps: Sequence[Component]) -> Component:
    """Union bbox + area-weighted centroid of several components."""
    if not comps:
        raise ValueError("nothing to merge")
    x0 = min(c.bbox[0] for c in comps)
    y0 = min(c.bbox[1] for c in comps)
    x1 = max(c.bbox[2] for c in comps)
    y1 = max(c.bbox[3] for c in comps)
    area = sum(c.area for c in comps)
    cx = sum(c.centroid[0] * c.area for c in comps) / area
    cy = sum(c.centroid[1] * c.area for c in comps) / area
    return Component([x0, y0, x1, y1], [cx, cy], area)


def chain_from(start: Sequence[float], comps: Sequence[Component]) -> list[Component]:
    """Order components by greedy nearest-neighbour chaining from ``start``."""
    remaining = list(comps)
    ordered: list[Component] = []
    cursor = np.asarray(start, dtype=np.float64)
    while remaining:
        nearest = min(remaining, key=lambda c: float(np.hypot(*(np.asarray(c.centroid) - cursor))))
        ordered.append(nearest)
        remaining.remove(nearest)
        cursor = np.asarray(nearest.centroid)
    return ordered


def fit_axis_affine(src: Sequence[float], dst: Sequence[float]) -> tuple[float, float, float]:
    """Least-squares ``dst = a * src + c``; returns ``(a, c, rms residual)``."""
    s = np.asarray(src, dtype=np.float64)
    d = np.asarray(dst, dtype=np.float64)
    if s.size == 1:
        raise ValueError("an axis affine needs at least two correspondences")
    a, c = np.polyfit(s, d, 1)
    rms = float(np.sqrt(np.mean((a * s + c - d) ** 2)))
    return float(a), float(c), rms


def fit_similarity(src: np.ndarray, dst: np.ndarray) -> tuple[list[list[float]], dict[str, float]]:
    """Least-squares similarity (scale, rotation, translation) from (N, 2) correspondences."""
    s = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    d = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    n = len(s)
    if n < 2:
        raise ValueError("a similarity needs at least two correspondences")
    rows = np.zeros((2 * n, 4))
    rhs = np.zeros(2 * n)
    rows[0::2] = np.column_stack([s[:, 0], -s[:, 1], np.ones(n), np.zeros(n)])
    rows[1::2] = np.column_stack([s[:, 1], s[:, 0], np.zeros(n), np.ones(n)])
    rhs[0::2] = d[:, 0]
    rhs[1::2] = d[:, 1]
    a, b, tx, ty = np.linalg.lstsq(rows, rhs, rcond=None)[0]
    matrix = [[float(a), float(-b), float(tx)], [float(b), float(a), float(ty)]]
    mapped = apply_affine(matrix, s)
    rms = float(np.sqrt(np.mean(np.sum((mapped - d) ** 2, axis=1))))
    stats = {
        "scale": float(math.hypot(a, b)),
        "rotation_deg": float(math.degrees(math.atan2(b, a))),
        "rms_px": rms,
        "n": float(n),
    }
    return matrix, stats


def anchor_point(obj: LayoutObject, anchor: str) -> list[float]:
    """Where on an object an impulse is applied."""
    if anchor == "centroid":
        return [float(obj.centroid[0]), float(obj.centroid[1])]
    if anchor == "upper_half":
        x0, y0, x1, y1 = obj.bbox
        return [float((x0 + x1) / 2.0), float(y0 + 0.25 * (y1 - y0))]
    raise ValueError(f"unknown anchor {anchor!r}")


def resolve_force(
    spec: ForceSpec, objects: dict[str, LayoutObject], derived_angle: float | None
) -> dict[str, Any]:
    """Turn a registry ``ForceSpec`` into the ``layout.json`` cause block."""
    obj = objects[spec.target]
    if spec.angle_rule == "fixed":
        assert spec.angle_deg is not None
        base = float(spec.angle_deg)
    else:
        if derived_angle is None:
            raise ValueError(f"{spec.target}: angle rule {spec.angle_rule} needs a derived angle")
        base = float(derived_angle)
    return {
        "target": spec.target,
        "anchor": spec.anchor,
        "projectile_xy": anchor_point(obj, spec.anchor),
        "angle_deg": (base + spec.angle_offset_deg) % 360.0,
        "angle_rule": spec.angle_rule,
        "angle_offset_deg": spec.angle_offset_deg,
        "magnitude": spec.magnitude,
        "mass": spec.mass,
    }


def track_red_ball(frames: Sequence[np.ndarray], min_area: int = 40) -> list[list[float]]:
    """Centroid of the largest red blob per frame (abstract O-32 GT)."""
    spec = DetectorSpec(
        "ball", "projectile", ABSTRACT_RED, min_area=min_area, count=1, fill_holes=True
    )
    path: list[list[float]] = []
    for frame in frames:
        comps, _ = find_components(frame, spec)
        if not comps:
            raise RuntimeError("red ball lost in an abstract GT frame")
        path.append([float(comps[0].centroid[0]), float(comps[0].centroid[1])])
    return path


def o15_bounce_polyline(parameters: dict[str, Any]) -> tuple[list[list[float]], list[str]]:
    """Specular-reflection polyline (metadata px) and the wall hit at each bounce."""
    obj = parameters["objects"][0]
    x, y = (float(v) for v in obj["initial_center"])
    direction = float(obj["direction"])
    radius = float(obj["radius"])
    dx, dy = math.cos(direction), math.sin(direction)
    lo = O15_WALL_INSET + radius
    hi = O15_IMAGE_SIZE - O15_WALL_INSET - radius
    points = [[x, y]]
    walls: list[str] = []
    for _ in range(int(parameters["num_bounces"])):
        tx = ((hi - x) / dx) if dx > 0 else ((lo - x) / dx) if dx < 0 else math.inf
        ty = ((hi - y) / dy) if dy > 0 else ((lo - y) / dy) if dy < 0 else math.inf
        travel = min(t for t in (tx, ty) if t > 1e-7)
        x += dx * travel
        y += dy * travel
        hit: list[str] = []
        if abs(travel - tx) < 1e-5:
            x = hi if dx > 0 else lo
            hit.append("right" if dx > 0 else "left")
            dx = -dx
        if abs(travel - ty) < 1e-5:
            y = hi if dy > 0 else lo
            hit.append("bottom" if dy > 0 else "top")
            dy = -dy
        points.append([x, y])
        walls.append("+".join(hit))
    return points, walls


def tangent_angle(path: Sequence[Sequence[float]], fraction: float = 0.04) -> float:
    """Y-up angle of the first ``fraction`` of a path's arc length."""
    pts = np.asarray(path, dtype=np.float64)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    total = float(seg.sum())
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    k = int(np.searchsorted(cum, fraction * total))
    k = max(1, min(k, len(pts) - 1))
    dx, dy = pts[k] - pts[0]
    return angle_yup_from_vector(float(dx), float(dy))


class LayoutBuilder:
    """Per-family layout derivation over a fitted plate and its abstract twin."""

    def __init__(self, item: CcnfItem, input_dir: Path) -> None:
        self.item = item
        self.input_dir = input_dir
        self.fit: PlateFit = load_fit(input_dir)
        self.plate = cv2.imread(str(input_dir / "images" / "plate.png"), cv2.IMREAD_COLOR)
        if self.plate is None:
            raise FileNotFoundError(input_dir / "images" / "plate.png")
        self.abstract_first = cv2.imread(str(input_dir / "abstract" / "first_frame.png"))
        self.objects: dict[str, LayoutObject] = {}
        self.checks: dict[str, Any] = {}
        self.correspondence: dict[str, Any] = {}
        self.expected: dict[str, Any] = {}
        self.derived_angle: float | None = None
        self.overlay_paths: list[list[list[float]]] = []

    # -- helpers ---------------------------------------------------------------------------

    def _add(
        self, name: str, role: str, comp: Component, spec: DetectorSpec, **extra: Any
    ) -> LayoutObject:
        obj = LayoutObject(
            name=name,
            role=role,
            bbox=list(comp.bbox),
            centroid=[float(comp.centroid[0]), float(comp.centroid[1])],
            hsv_lo=list(spec.hsv[0].lo),
            hsv_hi=list(spec.hsv[-1].hi),
            area=comp.area,
            extra=extra,
        )
        self.objects[name] = obj
        return obj

    def _set_abstract_to_source(self, matrix: list[list[float]], kind: str, notes: str) -> None:
        self.fit.abstract_to_source = {"kind": kind, "matrix": matrix, "notes": notes}
        self.fit.abstract_size = list(self.item.abstract_size)

    def _detector(self, name: str) -> DetectorSpec:
        for spec in self.item.detectors:
            if spec.name == name:
                return spec
        raise KeyError(name)

    def _rigid_start_check(self, name: str, abstract_xy: Sequence[float]) -> None:
        """Mapped abstract start must sit within 1/30 diag of the detected plate object."""
        mapped = abstract_to_fitted(self.fit, np.asarray([abstract_xy]))[0]
        detected = np.asarray(self.objects[name].centroid)
        dist = float(np.hypot(*(mapped - detected)))
        self.checks[f"{name}_start_residual_px"] = dist
        self.checks[f"{name}_start_within_tolerance"] = (
            dist <= RIGID_START_TOLERANCE_FRAC * FRAME_DIAG
        )

    # -- families ----------------------------------------------------------------------------

    def build_o24(self) -> None:
        spec = self._detector("domino")
        comps, _ = find_components(self.plate, spec)
        self.checks["domino_count"] = len(comps)
        if len(comps) != 8:
            raise RuntimeError(f"O-24: found {len(comps)} dominoes on the plate, expected 8")
        heights = np.array([c.height for c in comps], dtype=np.float64)
        self.checks["domino_height_cv"] = float(heights.std() / heights.mean())
        for index, comp in enumerate(comps, start=1):
            self._add(
                f"domino_{index}", "projectile" if index == 1 else "target", comp, spec, index=index
            )
        abs_spec = DetectorSpec("domino", "projectile", (ABSTRACT_BLUE,), min_area=100, count=8)
        abs_comps, _ = find_components(self.abstract_first, abs_spec)
        if len(abs_comps) != 8:
            raise RuntimeError(f"O-24: found {len(abs_comps)} dominoes in the abstract twin")
        plate_src = fitted_to_source(self.fit, np.asarray([c.centroid for c in comps]))
        abs_x = [c.centroid[0] for c in abs_comps]
        a, c_off, rms_x = fit_axis_affine(abs_x, plate_src[:, 0])
        abs_y = [np.mean([c.bbox[1] for c in abs_comps]), np.mean([c.bbox[3] for c in abs_comps])]
        plate_tops = fitted_to_source(
            self.fit, np.asarray([[0.0, np.mean([c.bbox[1] for c in comps])]])
        )[0, 1]
        plate_bottoms = fitted_to_source(
            self.fit, np.asarray([[0.0, np.mean([c.bbox[3] for c in comps])]])
        )[0, 1]
        e, f_off, rms_y = fit_axis_affine(abs_y, [plate_tops, plate_bottoms])
        self._set_abstract_to_source(
            [[a, 0.0, c_off], [0.0, e, f_off]],
            "affine",
            "x from 8 domino centroids (least squares); y from mean domino top/bottom. "
            "USED ONLY to warp the abstract control clip into the fitted frame (the control "
            "is re-detected de novo after warping and the fallen set is index-based); never "
            "used for a coordinate, so per-domino residuals are bounded by "
            "domino_x_affine_max_residual_frac rather than the rigid-start tolerance.",
        )
        # Residuals are in SOURCE-plate px; the bar is a fitted-frame fraction, so scale.
        x_residuals = np.abs(a * np.asarray(abs_x) + c_off - plate_src[:, 0]) * float(
            self.fit.scale
        )
        residual_bar = FROZEN_LAYOUT_BARS["domino_x_affine_max_residual_frac"] * FRAME_DIAG
        self.checks["x_affine_max_residual_px"] = float(x_residuals.max())
        self.checks["x_affine_residuals_within_bar"] = bool(x_residuals.max() <= residual_bar)
        self.checks["x_affine_residual_bar_px"] = float(residual_bar)
        abs_spacing = np.diff(abs_x)
        plate_spacing = np.diff([c.centroid[0] for c in comps])
        pearson = float(np.corrcoef(abs_spacing, plate_spacing)[0, 1])
        abs_gap = int(np.argmax(abs_spacing)) + 1
        plate_gap = int(np.argmax(plate_spacing)) + 1
        self.checks.update(
            {
                "spacing_pearson": pearson,
                "spacing_pearson_ok": pearson >= DOMINO_SPACING_PEARSON_MIN,
                "gap_after_abstract": abs_gap,
                "gap_after_plate": plate_gap,
                "gap_ordinal_preserved": abs_gap == plate_gap,
                "x_affine_rms_px": rms_x,
                "y_affine_rms_px": rms_y,
            }
        )
        self.correspondence = {
            "abstract_centroids": [c.centroid for c in abs_comps],
            "plate_centroids_fitted": [c.centroid for c in comps],
            "abstract_spacing": abs_spacing.tolist(),
            "plate_spacing": plate_spacing.tolist(),
        }
        table_y = float(np.mean([c.bbox[3] for c in comps]))
        self.expected = {
            "fallen": [1, 2],
            "standing": [3, 4, 5, 6, 7, 8],
            "order": [f"domino_{i}" for i in range(1, 9)],
            "gap_after": plate_gap,
            "table_y": table_y,
            "fall_direction": "right",
        }

    def build_o32(self) -> None:
        ball_spec = self._detector("ball")
        track_spec = self._detector("track")
        balls, _ = find_components(self.plate, ball_spec)
        if len(balls) != 1:
            raise RuntimeError(f"O-32: found {len(balls)} red balls on the plate")
        ball = self._add("ball", "projectile", balls[0], ball_spec)
        pieces, _ = find_components(self.plate, track_spec)
        if not pieces:
            raise RuntimeError("O-32: no blue track pieces on the plate")
        pieces = chain_from(ball.centroid, pieces)
        self._add(
            "track",
            "static",
            merge_components(pieces),
            track_spec,
            pieces=[p.to_dict() for p in pieces],
        )
        abs_ball_spec = DetectorSpec("ball", "projectile", ABSTRACT_RED, min_area=40)
        abs_track_spec = DetectorSpec("track", "static", (ABSTRACT_BLUE,), min_area=20, count=0)
        abs_balls, _ = find_components(self.abstract_first, abs_ball_spec)
        abs_pieces, _ = find_components(self.abstract_first, abs_track_spec)
        if len(abs_balls) != 1 or not abs_pieces:
            raise RuntimeError("O-32: abstract twin ball/track detection failed")
        abs_pieces = chain_from(abs_balls[0].centroid, abs_pieces)
        plate_pts = fitted_to_source(
            self.fit, np.asarray([ball.centroid] + [p.centroid for p in pieces])
        )
        abs_pts = np.asarray([abs_balls[0].centroid] + [p.centroid for p in abs_pieces])
        if len(abs_pieces) == len(pieces):
            matrix, stats = fit_similarity(abs_pts, plate_pts)
            source = f"similarity over ball + {len(pieces)} track pieces"
        else:
            matrix, stats = fit_similarity(abs_pts[[0, -1]], plate_pts[[0, -1]])
            source = "similarity from ball start + last track piece (piece counts differ)"
        self._set_abstract_to_source(matrix, "affine", source)
        self.checks.update({f"similarity_{k}": v for k, v in stats.items()})
        self.checks["track_pieces_plate"] = len(pieces)
        self.checks["track_pieces_abstract"] = len(abs_pieces)
        self.correspondence = {
            "abstract_points": abs_pts.tolist(),
            "plate_points_source": plate_pts.tolist(),
        }
        frames, _ = read_frames(self.input_dir / "abstract" / "ground_truth.mp4")
        abs_path = track_red_ball(frames)
        path = abstract_to_fitted(self.fit, np.asarray(abs_path)).tolist()
        self._rigid_start_check("ball", abs_path[0])
        end_piece = np.asarray(pieces[-1].centroid)
        self.checks["endpoint_vs_last_piece_px"] = float(
            np.hypot(*(np.asarray(path[-1]) - end_piece))
        )
        self.derived_angle = tangent_angle(path)
        self.expected = {
            "endpoint_xy": path[-1],
            "path": path,
            "path_frames": len(path),
            "at_rest_last_frames": 8,
        }
        self.overlay_paths.append(path)

    def build_g21(self) -> None:
        door_spec = self._detector("door")
        doors, _ = find_components(self.plate, door_spec)
        if not doors:
            raise RuntimeError("G-21: door band not found")
        door = self._add("door", "occluder", doors[0], door_spec)
        yellow, _ = find_components(self.plate, self._detector("obj_yellow"))
        green, _ = find_components(self.plate, self._detector("obj_green"))
        if len(yellow) != 2 or len(green) != 1:
            raise RuntimeError(f"G-21: found {len(yellow)} yellow / {len(green)} green objects")
        tagged = sorted(
            [(c, "yellow") for c in yellow] + [(c, "green") for c in green],
            key=lambda t: t[0].centroid[0],
        )
        colours = [t[1] for t in tagged]
        if colours != ["yellow", "green", "yellow"]:
            raise RuntimeError(f"G-21: colour order {colours} != yellow, green, yellow")
        names = ["obj_circle", "obj_triangle", "obj_square"]
        for name, (comp, colour) in zip(names, tagged):
            self._add(name, "static", comp, self._detector(f"obj_{colour}"), colour=colour)
        abs_yellow, _ = find_components(
            self.abstract_first, DetectorSpec("y", "static", (ABSTRACT_YELLOW,), 200, count=2)
        )
        abs_green, _ = find_components(
            self.abstract_first, DetectorSpec("g", "static", (ABSTRACT_GREEN,), 200, count=1)
        )
        abs_doors, _ = find_components(
            self.abstract_first,
            DetectorSpec("d", "occluder", (ABSTRACT_GREY,), 2000, region=(0, 0, 1, 0.5)),
        )
        if len(abs_yellow) != 2 or len(abs_green) != 1 or not abs_doors:
            raise RuntimeError("G-21: abstract twin detection failed")
        abs_objs = sorted(abs_yellow + abs_green, key=lambda c: c.centroid[0])
        plate_src = fitted_to_source(
            self.fit, np.asarray([self.objects[n].centroid for n in names])
        )
        a, c_off, rms_x = fit_axis_affine([c.centroid[0] for c in abs_objs], plate_src[:, 0])
        abs_y = [float(np.mean([c.centroid[1] for c in abs_objs])), float(abs_doors[0].bbox[3])]
        plate_y = [
            float(plate_src[:, 1].mean()),
            float(fitted_to_source(self.fit, np.asarray([[0.0, door.bbox[3]]]))[0, 1]),
        ]
        e, f_off, rms_y = fit_axis_affine(abs_y, plate_y)
        self._set_abstract_to_source(
            [[a, 0.0, c_off], [0.0, e, f_off]],
            "affine",
            "x from 3 object centroids; y from mean object centroid + door bottom edge",
        )
        self.checks.update({"x_affine_rms_px": rms_x, "y_affine_rms_px": rms_y})
        for name, comp in zip(names, abs_objs):
            self._rigid_start_check(name, comp.centroid)
        self.correspondence = {
            "abstract_object_centroids": [c.centroid for c in abs_objs],
            "abstract_door_bbox": abs_doors[0].bbox,
            "plate_object_centroids_fitted": [self.objects[n].centroid for n in names],
            "plate_door_bbox_fitted": door.bbox,
        }
        final = cv2.imread(str(self.input_dir / "abstract" / "final_frame.png"))
        final_doors, _ = find_components(
            final, DetectorSpec("d", "occluder", (ABSTRACT_GREY,), 2000, region=(0, 0, 1, 1))
        )
        self.checks["abstract_final_door_absent"] = not final_doors
        self.expected = {
            "door_exits": True,
            "door_direction": "down",
            "objects_final": [{"name": n, "centroid": self.objects[n].centroid} for n in names],
            "object_count": 3,
        }

    def build_o15(self) -> None:
        ball_spec = self._detector("ball")
        balls, _ = find_components(self.plate, ball_spec)
        if len(balls) != 1:
            raise RuntimeError(f"O-15: found {len(balls)} green balls on the plate")
        ball = self._add("ball", "projectile", balls[0], ball_spec)
        assert self.item.render_manifest is not None and self.item.metadata is not None
        manifest = json.loads(self.item.render_manifest.read_text())
        metadata = json.loads(self.item.metadata.read_text())
        params = metadata["parameters"]
        obj = params["objects"][0]
        key_px = manifest["key_points_pixels"]
        meta_pts = np.asarray([obj["initial_center"], obj["final_center"]], dtype=np.float64)
        plate_pts = np.asarray([key_px["initial_center"], key_px["final_center"]], dtype=np.float64)
        sx = (plate_pts[1, 0] - plate_pts[0, 0]) / (meta_pts[1, 0] - meta_pts[0, 0])
        sy = (plate_pts[1, 1] - plate_pts[0, 1]) / (meta_pts[1, 1] - meta_pts[0, 1])
        if abs(sx - sy) > 0.01:
            raise RuntimeError(f"O-15: anisotropic key-point scale {sx:.4f} vs {sy:.4f}")
        s = float((sx + sy) / 2.0)
        ox = float(np.mean(plate_pts[:, 0] - s * meta_pts[:, 0]))
        oy = float(np.mean(plate_pts[:, 1] - s * meta_pts[:, 1]))
        self._set_abstract_to_source(
            [[s, 0.0, ox], [0.0, s, oy]],
            "affine",
            "metadata px -> plate px from render_manifest key_points_pixels (initial/final)",
        )
        self.checks.update({"keypoint_scale_x": float(sx), "keypoint_scale_y": float(sy)})
        points, walls = o15_bounce_polyline(params)
        ref = np.asarray(manifest["verification"]["bounce_points"], dtype=np.float64)
        err = float(np.max(np.linalg.norm(np.asarray(points[1:]) - ref, axis=1)))
        self.checks["bounce_polyline_vs_manifest_px"] = err
        if err > 0.01:
            raise RuntimeError(
                f"O-15: reconstructed bounces differ from the manifest by {err:.3f}px"
            )
        fitted = abstract_to_fitted(self.fit, np.asarray(points)).tolist()
        self._rigid_start_check("ball", obj["initial_center"])
        inset = O15_WALL_INSET
        walls_fitted = abstract_to_fitted(
            self.fit, np.asarray([[inset, inset], [O15_IMAGE_SIZE - inset, O15_IMAGE_SIZE - inset]])
        )
        self.objects["table"] = LayoutObject(
            "table",
            "static",
            [int(round(v)) for v in walls_fitted.reshape(-1)],
            walls_fitted.mean(axis=0).tolist(),
            [0, 0, 0],
            [0, 0, 0],
            extra={"source": "metadata wall inset mapped through abstract_to_source"},
        )
        self.derived_angle = angle_yup_from_ydown_radians(float(obj["direction"]))
        self.checks["direction_rad_ydown"] = float(obj["direction"])
        self.expected = {
            "endpoint_xy": fitted[-1],
            "bounce_points": fitted[1:],
            "wall_order": walls,
            "path": fitted,
            "num_bounces": int(params["num_bounces"]),
            "ball_radius_fitted_px": float(obj["radius"]) * s * self.fit.scale,
        }
        self.correspondence = {
            "metadata_key_points": meta_pts.tolist(),
            "plate_key_points_source": plate_pts.tolist(),
            "plate_ball_detected_fitted": ball.centroid,
        }
        self.overlay_paths.append(fitted)

    # -- driver ------------------------------------------------------------------------------

    def build(self) -> dict[str, Any]:
        builders = {
            "O-24": self.build_o24,
            "O-32": self.build_o32,
            "G-21": self.build_g21,
            "O-15": self.build_o15,
        }
        builders[self.item.family]()
        cause = resolve_force(self.item.cause, self.objects, self.derived_angle)
        wrong = resolve_force(self.item.wrong_cause, self.objects, self.derived_angle)
        margins = self._margins()
        self.checks["min_object_margin_px"] = margins
        self.checks["all_objects_inside_with_margin"] = (
            margins >= FROZEN_LAYOUT_BARS["object_margin_min_px"]
        )
        failed = [k for k, v in self.checks.items() if isinstance(v, bool) and not v]
        status = PASS if not failed else FAIL
        layout = {
            "family": self.item.family,
            "variant": self.item.variant,
            "fitted_size": [TARGET_WIDTH, TARGET_HEIGHT],
            "status": status,
            "failed_checks": failed,
            "frozen_layout_bars": dict(FROZEN_LAYOUT_BARS),
            "objects": [o.to_dict() for o in self.objects.values()],
            "cause": cause,
            "wrong_cause": wrong,
            "expected": self.expected,
            "caption": self.item.caption,
            "wrong_caption": self.item.wrong_caption,
            "negative_prompt": self.item.negative_prompt,
            "answer": self.item.answer,
            "checks": self.checks,
            "correspondence": self.correspondence,
            "abstract_to_source": self.fit.abstract_to_source,
            "detectors": [d.to_dict() for d in self.item.detectors],
        }
        self.fit.notes.append("abstract_to_source derived by ccnf_plate_layout.py")
        (self.input_dir / "fit.json").write_text(json.dumps(self.fit.to_dict(), indent=2))
        (self.input_dir / "layout.json").write_text(
            json.dumps(layout, indent=2, ensure_ascii=False)
        )
        cv2.imwrite(str(self.input_dir / "layout_overlay.png"), self.draw_overlay(cause, wrong))
        return layout

    def _margins(self) -> float:
        """Smallest distance from any answer-bearing bbox edge to the frame edge."""
        best = math.inf
        for obj in self.objects.values():
            if obj.name in ("table",):
                continue
            x0, y0, x1, y1 = obj.bbox
            edges = [x0, TARGET_WIDTH - x1, TARGET_HEIGHT - y1]
            if obj.role != "occluder":
                edges.append(y0)  # the door top is allowed to be cut by the crop band
            best = min(best, float(min(edges)))
        return best

    def draw_overlay(self, cause: dict[str, Any], wrong: dict[str, Any]) -> np.ndarray:
        canvas = self.plate.copy()

        def label(
            text: str, origin: tuple[int, int], colour: tuple[int, int, int], size: float = 0.45
        ) -> None:
            cv2.putText(
                canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, size, (0, 0, 0), 3, cv2.LINE_AA
            )
            cv2.putText(
                canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, size, colour, 1, cv2.LINE_AA
            )

        colours = {
            "projectile": (0, 255, 255),
            "target": (255, 200, 0),
            "static": (200, 200, 200),
            "occluder": (255, 0, 255),
        }
        for obj in self.objects.values():
            x0, y0, x1, y1 = obj.bbox
            cv2.rectangle(canvas, (x0, y0), (x1, y1), colours.get(obj.role, (255, 255, 255)), 2)
            label(obj.name, (x0, max(12, y0 - 4)), colours.get(obj.role, (255, 255, 255)))
            cx, cy = (int(round(v)) for v in obj.centroid)
            cv2.drawMarker(canvas, (cx, cy), (255, 255, 255), cv2.MARKER_CROSS, 8, 1)
        for path in self.overlay_paths:
            pts = np.asarray(path, dtype=np.int32).reshape(-1, 1, 2)
            cv2.polylines(canvas, [pts], False, (255, 255, 0), 2, cv2.LINE_AA)
            ex, ey = (int(round(v)) for v in path[-1])
            cv2.circle(canvas, (ex, ey), 9, (255, 255, 0), 2, cv2.LINE_AA)
        if "endpoint_xy" in self.expected and not self.overlay_paths:
            ex, ey = (int(round(v)) for v in self.expected["endpoint_xy"])
            cv2.circle(canvas, (ex, ey), 9, (255, 255, 0), 2, cv2.LINE_AA)
        for block, colour, name in ((cause, (0, 220, 0), "CAUSE"), (wrong, (0, 0, 255), "WRONG")):
            x, y = block["projectile_xy"]
            dx, dy = vector_from_angle_yup(block["angle_deg"])
            length = blob_travel_px(block["magnitude"])
            tip = (int(round(x + dx * length)), int(round(y + dy * length)))
            cv2.arrowedLine(
                canvas, (int(round(x)), int(round(y))), tip, colour, 3, cv2.LINE_AA, tipLength=0.15
            )
            label(
                f"{name} {block['angle_deg']:.1f}deg f={block['magnitude']:.0f}",
                (tip[0] + 4, tip[1]),
                colour,
            )
        if self.item.family == "O-24":
            for index in self.expected["fallen"]:
                obj = self.objects[f"domino_{index}"]
                label("falls", (obj.bbox[0], obj.bbox[3] + 16), (0, 0, 255))
        label(
            f"{self.item.family} {self.item.variant}", (8, TARGET_HEIGHT - 8), (255, 255, 255), 0.5
        )
        return canvas


def build_layout(item: CcnfItem, input_root: Path) -> dict[str, Any]:
    """Build and write the layout for one item; returns the layout dict."""
    layout = LayoutBuilder(item, input_root / item.key).build()
    logger.info(
        "%s: %s objects=%s cause=%s wrong=%s checks=%s",
        item.key,
        layout["status"],
        [o["name"] for o in layout["objects"]],
        {k: layout["cause"][k] for k in ("target", "projectile_xy", "angle_deg", "magnitude")},
        {
            k: layout["wrong_cause"][k]
            for k in ("target", "projectile_xy", "angle_deg", "magnitude")
        },
        json.dumps(layout["checks"]),
    )
    return layout


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--family", nargs="*", help="registry keys to lay out (default: every staging)"
    )
    parser.add_argument("--input-root", type=Path, default=INPUT_ROOT)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    failures = 0
    for item in selected_items(args.family):
        layout = build_layout(item, args.input_root)
        failures += layout["status"] != PASS
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
