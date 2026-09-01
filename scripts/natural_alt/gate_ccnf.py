#!/usr/bin/env python3
"""CCNF+ readout gates: G1 anchor, G2/G2b/G2c background, G3 family readout, G4 colour.

Every candidate clip produced by the Goal Force route is judged here against the item's
prepared inputs (``images/plate.png``, ``layout.json``, ``fit.json``).  The gates are
CPU-only and colour/geometry based (v1: no SAM2 / CoTracker).  Each gate returns numbers,
never just a verdict, and thresholds live in one frozen dict (``FROZEN_THRESHOLDS``) that is
never relaxed per item.

Gate summary (docs/natural-route-alt.md section 4):

* G1  -- frame 0 is the accepted plate (grayscale SSIM at 832x480).
* G2  -- shadow-aware background: chroma (CIELAB a/b) outside the declared motion tube must
         not change; a luminance-only sweep inside the key-light shadow lobe is allowed and
         reported.
* G2b -- camera lock via ``cv2.phaseCorrelate`` against frame 0 with the tube masked.
* G2c -- intruder: luminance-change blobs outside the tube (and lobe) that persist.
* G3  -- family readout: the final state read from pixels must equal the twin's answer
         (O-24 fallen set + order, O-32 endpoint + path + rest, G-21 door exit + object
         permanence, O-15 wall-contact order + endpoint).
* G4  -- the scored colour survives on the final frame (O-32 / O-15 ball).

Verdict: ACCEPT iff every gate that ran is PASS; REVIEW if any gate is AMBIGUOUS or
UNMEASURABLE and none failed; REJECT otherwise.

Example:
    python scripts/natural_alt/gate_ccnf.py \\
        --candidate outputs/natural-alt/runs/smoke/O-24/cause/seed_20260826/candidate.mp4 \\
        --input-dir outputs/natural-alt/input/O-24 --report gate_ccnf.json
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "themes"))

from gate_natural_transfer import global_ssim, read_video  # noqa: E402

logger = logging.getLogger(__name__)

PASS = "PASS"
FAIL = "FAIL"
AMBIGUOUS = "AMBIGUOUS"
UNMEASURABLE = "UNMEASURABLE"
SKIPPED = "SKIPPED"

ACCEPT = "ACCEPT"
REVIEW = "REVIEW"
REJECT = "REJECT"

TARGET_WIDTH = 832
TARGET_HEIGHT = 480
FRAME_DIAG = math.hypot(TARGET_WIDTH, TARGET_HEIGHT)

ALL_GATES = ("G1", "G2", "G2b", "G2c", "G3", "G4")
COLOUR_FAMILIES = ("O-32", "O-15")

# Frozen after the control battery (ccnf_controls.py).  Never relax a value per item.
# EVERY verdict-affecting constant lives here (the freeze SHA has to cover it); detection
# heuristics that cannot flip a verdict on their own are documented inline instead.
FROZEN_THRESHOLDS: dict[str, float | int] = {
    "sample_count": 16,
    "g1_ssim_min": 0.85,
    # LAB distance above which a pixel differs from the domino-free background.  Only
    # consulted when the colour key finds nothing (photographic plates); calibrated on the
    # O-24__nb natural_positive control, where it recovers fallen={1,2} exactly.
    "o24_bgdiff_lab_threshold": 30,
    "g2_tube_dilate_frac": 0.05,
    "g2_shadow_lobe_heights": 3.0,
    "g2_min_outside_frac": 0.03,
    "g2_chroma_mad_max": 3.0,
    "g2_chroma_blob_delta": 12.0,
    "g2_chroma_blob_max_px": 1000,
    "g2b_shift_max_px": 0.5,
    "g2b_patch_px": 160,
    "g2b_patch_stride_px": 80,
    "g2b_patch_outside_min": 0.98,
    "g2b_band_min_px": 24,
    "g2b_texture_min": 1.0,
    "g2b_response_min": 0.05,
    "g2c_lum_delta": 12.0,
    "g2c_blob_max_px": 1000,
    # REAL frames: G2c is evaluated on every frame of the clip, not on the 16-frame sample,
    # so a hand/cue that enters for 4 of 81 frames is caught (spec: 'persisting >= 4 frames').
    "g2c_persist_frames": 4,
    "o24_detect_area_frac": 0.3,
    "o24_fallen_angle_deg": 60.0,
    "o24_fallen_aspect": 1.5,
    "o24_standing_angle_deg": 15.0,
    "o24_standing_aspect": 0.8,
    "o24_fall_start_angle_deg": 20.0,
    "o24_persist_area_frac": 0.5,
    "o24_min_component_frac": 0.15,
    "o24_standing_crop_ssim_min": 0.80,
    "o32_endpoint_frac": 1.0 / 15.0,
    "o32_path_frac": 2.0 / 15.0,
    "o32_coverage_min": 0.90,
    "o32_rest_frames": 8,
    "o32_rest_motion_frac": 0.005,
    "g21_nonmonotone_max": 2,
    "g21_nonmonotone_slack_px": 2,
    "g21_exit_area_frac": 0.02,
    "g21_reentry_area_mult": 5.0,
    "g21_door_min_component_px": 200,
    "g21_door_track_min_px": 50,
    "g21_door_track_min_frac": 0.01,
    "g21_drift_area_frac": 0.2,
    # An occluder leaving the frame loses HEIGHT, not width, so its x-centroid stays exactly
    # as well determined while its area fraction collapses.  A frame whose door still spans
    # this fraction of its initial width is therefore admitted to the sideways-drift check
    # even when the area bar above excludes it.  This only ever ADDS frames to a FAIL test:
    # measured on the three G-21 positives it raises the drift by <= 0.9 px (0.5 -> 0.6,
    # 0.9 -> 1.4, 3.2 -> 3.2) while recovering the 55.7 px lateral jump that the
    # shifted_endpoint corruption puts into G-21/lab_scanner at area fraction 0.199.
    "g21_drift_width_frac": 0.8,
    "g21_object_tol_frac": 1.0 / 30.0,
    "g21_object_area_frac": 0.5,
    "g21_object_crop_ssim_min": 0.80,
    "g21_static_window_radii": 1.5,
    "g21_static_min_component_px": 20,
    "g21_x_drift_frac": 1.0 / 30.0,
    "o15_contact_radii": 1.5,
    "o15_flip_radii": 3.0,
    "o15_flip_min_speed_px": 1.0,
    "projectile_min_area_frac": 0.25,
    "o15_endpoint_frac": 1.0 / 15.0,
    "o15_second_blob_ratio": 0.5,
    "g4_min_blob_px": 40,
}

HsvRange = tuple[tuple[int, int, int], tuple[int, int, int]]

# Flat VBVR palettes for the abstract twins, keyed by the object names layout.json uses.
_ABS_BLUE: HsvRange = ((95, 60, 60), (130, 255, 255))
_ABS_RED: tuple[HsvRange, ...] = (
    ((0, 120, 120), (10, 255, 255)),
    ((170, 120, 120), (180, 255, 255)),
)
_ABS_GREY: HsvRange = ((0, 0, 150), (180, 40, 235))
_ABS_YELLOW: HsvRange = ((18, 60, 120), (38, 255, 255))
_ABS_GREEN: HsvRange = ((40, 40, 80), (95, 255, 255))
_ABS_BALL_GREEN: HsvRange = ((40, 100, 60), (85, 255, 255))
ABSTRACT_PRESETS: dict[str, dict[str, tuple[HsvRange, ...]]] = {
    # Fallen abstract dominoes are recoloured red by the VBVR generator.
    "O-24": {"domino": (_ABS_BLUE, *_ABS_RED)},
    "O-32": {"ball": _ABS_RED, "track": (_ABS_BLUE,)},
    "G-21": {
        "door": (_ABS_GREY,),
        "obj_circle": (_ABS_YELLOW,),
        "obj_square": (_ABS_YELLOW,),
        "obj_triangle": (_ABS_GREEN,),
    },
    "O-15": {"ball": (_ABS_BALL_GREEN,)},
}

MOVING_ROLES = ("projectile", "target", "occluder")
_OPEN_KERNEL = np.ones((3, 3), np.uint8)
# Display-only: below this outside-tube fraction a background verdict is annotated as
# near-vacuous (G-21's door sweep leaves 7.7 % of the frame; the UNMEASURABLE bar stays at
# FROZEN_THRESHOLDS['g2_min_outside_frac'] = 0.03 and is NOT lowered).
NEAR_VACUOUS_OUTSIDE_FRAC = 0.10


# ---------------------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------------------


@dataclass
class GateReport:
    """One gate's verdict plus every number it looked at."""

    name: str
    status: str
    reason: str = ""
    measurements: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "reason": self.reason,
            "measurements": _jsonable(self.measurements),
        }


@dataclass
class GateResult:
    """Full per-candidate report."""

    candidate: str
    input_dir: str
    family: str
    variant: str
    verdict: str
    gates: list[GateReport]
    gates_run: list[str]
    frame_count: int
    size: list[int]
    abstract: bool
    resized_from: list[int] | None = None
    notes: list[str] = field(default_factory=list)

    def gate(self, name: str) -> GateReport | None:
        for report in self.gates:
            if report.name == name:
                return report
        return None

    def statuses(self) -> dict[str, str]:
        return {report.name: report.status for report in self.gates}

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate": self.candidate,
            "input_dir": self.input_dir,
            "family": self.family,
            "variant": self.variant,
            "verdict": self.verdict,
            "gates": [g.to_dict() for g in self.gates],
            "gate_statuses": self.statuses(),
            "gates_run": list(self.gates_run),
            "frame_count": self.frame_count,
            "size": list(self.size),
            "abstract": self.abstract,
            "resized_from": self.resized_from,
            "frozen_thresholds": dict(FROZEN_THRESHOLDS),
            "notes": list(self.notes),
        }


@dataclass
class ItemInputs:
    """Everything the gates read from ``outputs/natural-alt/input/<fam>/``."""

    input_dir: Path
    family: str
    variant: str
    layout: dict[str, Any]
    fit: dict[str, Any]
    plate: np.ndarray

    @property
    def objects(self) -> list[dict[str, Any]]:
        return list(self.layout.get("objects", []))

    @property
    def expected(self) -> dict[str, Any]:
        return dict(self.layout.get("expected", {}))

    def object(self, name: str) -> dict[str, Any] | None:
        for obj in self.objects:
            if obj.get("name") == name:
                return obj
        return None


@dataclass
class TubeInfo:
    """Declared-motion tube, shadow lobe and how they were built."""

    tube: np.ndarray
    lobe: np.ndarray
    shadow_direction: tuple[float, float]
    info: dict[str, Any]

    @property
    def lobe_only(self) -> np.ndarray:
        return self.lobe & ~self.tube

    @property
    def outside_tube(self) -> np.ndarray:
        return ~self.tube

    @property
    def outside_all(self) -> np.ndarray:
        return ~(self.tube | self.lobe)


def _jsonable(value: Any) -> Any:
    """Convert numpy scalars/arrays inside nested containers to plain Python."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return _jsonable(value.tolist())
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else round(float(value), 5)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float):
        return None if not math.isfinite(value) else round(value, 5)
    return value


# ---------------------------------------------------------------------------------------
# Inputs, colour masks, geometry helpers
# ---------------------------------------------------------------------------------------


def load_inputs(input_dir: Path) -> ItemInputs:
    """Read ``layout.json``, ``fit.json`` and the fitted plate."""
    input_dir = Path(input_dir)
    layout = json.loads((input_dir / "layout.json").read_text())
    fit_path = input_dir / "fit.json"
    fit = json.loads(fit_path.read_text()) if fit_path.exists() else {}
    plate = cv2.imread(str(input_dir / "images" / "plate.png"), cv2.IMREAD_COLOR)
    if plate is None:
        raise FileNotFoundError(input_dir / "images" / "plate.png")
    if plate.shape[:2] != (TARGET_HEIGHT, TARGET_WIDTH):
        raise ValueError(f"plate is {plate.shape[1]}x{plate.shape[0]}, expected 832x480")
    return ItemInputs(
        input_dir=input_dir,
        family=str(layout.get("family", "")),
        variant=str(layout.get("variant", "")),
        layout=layout,
        fit=fit,
        plate=plate,
    )


def _object_class(name: str) -> str:
    """``domino_3`` -> ``domino``; other names are their own class."""
    if name.startswith("domino"):
        return "domino"
    return name


def hsv_ranges_for(obj: dict[str, Any], family: str, abstract: bool) -> list[HsvRange]:
    """HSV ranges that detect ``obj``: layout ranges (natural) or the flat twin palette.

    A layout range serialised as ``hsv_lo=(0, s, v) / hsv_hi=(180, ...)`` with a real
    saturation floor is the two-piece red wrap flattened into a full-hue span; it is
    re-split here so a red ball does not also match a blue track.
    """
    if abstract:
        presets = ABSTRACT_PRESETS.get(family, {})
        key = _object_class(str(obj.get("name", "")))
        if key in presets:
            return list(presets[key])
    if obj.get("hsv_ranges"):
        return [(tuple(lo), tuple(hi)) for lo, hi in obj["hsv_ranges"]]
    lo = tuple(int(v) for v in obj.get("hsv_lo", (0, 0, 0)))
    hi = tuple(int(v) for v in obj.get("hsv_hi", (180, 255, 255)))
    if lo[0] == 0 and hi[0] >= 179 and lo[1] >= 60:
        return [((0, lo[1], lo[2]), (10, hi[1], hi[2])), ((170, lo[1], lo[2]), (180, hi[1], hi[2]))]
    return [(lo, hi)]


def hsv_mask(frame: np.ndarray, ranges: Sequence[HsvRange]) -> np.ndarray:
    """Boolean mask of pixels inside any of ``ranges`` (OpenCV HSV, hue wrap supported)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    for lo, hi in ranges:
        if lo[0] <= hi[0]:
            mask |= cv2.inRange(hsv, np.array(lo, np.uint8), np.array(hi, np.uint8))
        else:
            mask |= cv2.inRange(
                hsv,
                np.array((lo[0], lo[1], lo[2]), np.uint8),
                np.array((180, hi[1], hi[2]), np.uint8),
            )
            mask |= cv2.inRange(
                hsv,
                np.array((0, lo[1], lo[2]), np.uint8),
                np.array((hi[0], hi[1], hi[2]), np.uint8),
            )
    return mask > 0


def object_mask(frame: np.ndarray, obj: dict[str, Any], family: str, abstract: bool) -> np.ndarray:
    """Colour mask for one layout object, opened 3x3 to drop thin lines and text."""
    mask = hsv_mask(frame, hsv_ranges_for(obj, family, abstract)).astype(np.uint8)
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, _OPEN_KERNEL).astype(bool)


def components(mask: np.ndarray, min_area: int) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """8-connected components with area >= ``min_area`` (labels array + stats)."""
    count, labels, stats, cents = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8), connectivity=8
    )
    comps: list[dict[str, Any]] = []
    for k in range(1, count):
        area = int(stats[k, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        x, y, w, h = (int(v) for v in stats[k, :4])
        comps.append(
            {
                "label": k,
                "area": area,
                "bbox": [x, y, x + w, y + h],
                "centroid": [float(cents[k][0]), float(cents[k][1])],
            }
        )
    return labels, comps


def largest_component(
    mask: np.ndarray, min_area: int
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """The largest component (or None) plus every component above ``min_area``."""
    _, comps = components(mask, min_area)
    if not comps:
        return None, comps
    comps.sort(key=lambda c: -c["area"])
    return comps[0], comps


def sampled_indices(length: int, count: int | None = None) -> np.ndarray:
    """``count`` evenly spaced frame indices, always including the first and the last."""
    count = int(FROZEN_THRESHOLDS["sample_count"] if count is None else count)
    if length <= 0:
        return np.zeros(0, dtype=int)
    base = np.linspace(0, length - 1, min(length, count)).round().astype(int)
    return np.unique(np.concatenate([base, [0, length - 1]]))


def to_lab(frame: np.ndarray) -> np.ndarray:
    """BGR uint8 -> float32 CIELAB with L in 0..100 and a/b in true Lab units."""
    return cv2.cvtColor(frame.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def abstract_to_fitted_matrix(fit: dict[str, Any]) -> np.ndarray:
    """``source_to_fitted ∘ abstract_to_source`` as a 2x3 matrix from ``fit.json``."""
    a2s = fit.get("abstract_to_source") or {}
    if not a2s.get("matrix"):
        raise ValueError("fit.json carries no abstract_to_source; run the layout step first")
    inner = np.vstack([np.asarray(a2s["matrix"], dtype=np.float64).reshape(2, 3), [0.0, 0.0, 1.0]])
    s2f = fit.get("source_to_fitted")
    if s2f:
        scale = float(s2f["scale"])
        ox, oy = (float(v) for v in s2f["offset"])
    else:
        scale = float(fit["scale"])
        if fit.get("mode") == "crop":
            ox, oy = -float(fit["crop"][0]), -float(fit["crop"][1])
        else:
            ox, oy = float(fit["pad"][0]), float(fit["pad"][1])
    outer = np.array([[scale, 0.0, ox], [0.0, scale, oy], [0.0, 0.0, 1.0]])
    return (outer @ inner)[:2]


def warp_abstract_frames(frames: np.ndarray, fit: dict[str, Any]) -> np.ndarray:
    """Warp raw abstract-twin frames into the fitted 832x480 geometry (edge replicate)."""
    matrix = abstract_to_fitted_matrix(fit)
    out = np.empty((len(frames), TARGET_HEIGHT, TARGET_WIDTH, 3), dtype=np.uint8)
    for index, frame in enumerate(frames):
        out[index] = cv2.warpAffine(
            frame,
            matrix,
            (TARGET_WIDTH, TARGET_HEIGHT),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
    return out


def _rect_mask(shape: tuple[int, int], bbox: Sequence[float], grow: float = 0.0) -> np.ndarray:
    mask = np.zeros(shape, dtype=np.uint8)
    x0, y0, x1, y1 = bbox
    x0, y0 = int(math.floor(x0 - grow)), int(math.floor(y0 - grow))
    x1, y1 = int(math.ceil(x1 + grow)), int(math.ceil(y1 + grow))
    cv2.rectangle(
        mask, (max(0, x0), max(0, y0)), (min(shape[1] - 1, x1), min(shape[0] - 1, y1)), 1, -1
    )
    return mask.astype(bool)


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask.astype(bool)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    return cv2.dilate(mask.astype(np.uint8), kernel).astype(bool)


def object_radius(obj: dict[str, Any]) -> float:
    x0, y0, x1, y1 = obj["bbox"]
    return max(x1 - x0, y1 - y0) / 2.0


def expected_path(inputs: ItemInputs) -> list[list[float]]:
    """The expected projectile polyline in fitted px (path, else start+bounces+end)."""
    expected = inputs.expected
    if expected.get("path"):
        return [[float(p[0]), float(p[1])] for p in expected["path"]]
    points: list[list[float]] = []
    projectile = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
    if projectile is not None:
        points.append([float(projectile["centroid"][0]), float(projectile["centroid"][1])])
    points.extend([[float(p[0]), float(p[1])] for p in expected.get("bounce_points", [])])
    if expected.get("endpoint_xy"):
        points.append([float(expected["endpoint_xy"][0]), float(expected["endpoint_xy"][1])])
    return points


def point_to_polyline_distance(
    point: Sequence[float], polyline: Sequence[Sequence[float]]
) -> float:
    """Euclidean distance from ``point`` to the closest segment of ``polyline``."""
    p = np.asarray(point, dtype=np.float64)
    pts = np.asarray(polyline, dtype=np.float64)
    if len(pts) == 0:
        return math.inf
    if len(pts) == 1:
        return float(np.linalg.norm(p - pts[0]))
    a, b = pts[:-1], pts[1:]
    ab = b - a
    denom = np.maximum((ab * ab).sum(axis=1), 1e-9)
    t = np.clip(((p - a) * ab).sum(axis=1) / denom, 0.0, 1.0)
    closest = a + ab * t[:, None]
    return float(np.min(np.linalg.norm(closest - p, axis=1)))


# ---------------------------------------------------------------------------------------
# Motion tube and shadow lobe
# ---------------------------------------------------------------------------------------


def estimate_shadow_direction(
    plate: np.ndarray, obj: dict[str, Any]
) -> tuple[tuple[float, float], dict[str, Any]]:
    """Direction (image coords, y down) of the darkest ring sector next to object #1.

    Shadows fall away from the key light, so the darkest sector adjacent to the object is
    where its shadow lies.  Falls back to down-right when the ring is unusable.
    """
    default = (1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0))
    x0, y0, x1, y1 = obj["bbox"]
    height = max(1, y1 - y0)
    width = max(1, x1 - x0)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    shape = plate.shape[:2]
    if x0 <= 1 or y0 <= 1 or x1 >= shape[1] - 2 or y1 >= shape[0] - 2:
        return default, {"method": "default_down_right", "reason": "object touches the frame edge"}
    ring = _rect_mask(shape, obj["bbox"], grow=0.6 * max(height, width)) & ~_rect_mask(
        shape, obj["bbox"], grow=2
    )
    if not ring.any():
        return default, {"method": "default_down_right", "reason": "empty ring"}
    lum = to_lab(plate)[..., 0]
    ys, xs = np.nonzero(ring)
    angles = np.degrees(np.arctan2(ys - cy, xs - cx)) % 360.0
    sector_medians: dict[str, float] = {}
    best_angle, best_value = None, math.inf
    for k in range(8):
        centre = 45.0 * k
        delta = np.abs(((angles - centre) + 180.0) % 360.0 - 180.0)
        sel = delta <= 22.5
        if sel.sum() < 20:
            continue
        median = float(np.median(lum[ys[sel], xs[sel]]))
        sector_medians[f"{int(centre)}"] = round(median, 3)
        if median < best_value:
            best_value, best_angle = median, centre
    if best_angle is None:
        return default, {"method": "default_down_right", "reason": "no populated sector"}
    rad = math.radians(best_angle)
    return (math.cos(rad), math.sin(rad)), {
        "method": "darkest_ring_sector",
        "angle_deg_image": best_angle,
        "sector_median_L": sector_medians,
    }


def declared_tube(inputs: ItemInputs) -> TubeInfo:
    """Union of the declared moving objects' sweep regions plus the key-light shadow lobe."""
    thr = FROZEN_THRESHOLDS
    shape = (TARGET_HEIGHT, TARGET_WIDTH)
    family = inputs.family
    expected = inputs.expected
    base = np.zeros(shape, dtype=bool)
    heights: list[float] = []
    declared: list[str] = []
    for obj in inputs.objects:
        name = str(obj.get("name", ""))
        role = str(obj.get("role", ""))
        is_domino = family == "O-24" and name.startswith("domino")
        if role not in MOVING_ROLES and not is_domino:
            continue
        x0, y0, x1, y1 = obj["bbox"]
        h = max(1.0, float(y1 - y0))
        heights.append(h)
        declared.append(name)
        if is_domino:
            base |= _rect_mask(shape, [x0 - 1.2 * h, y0, x1 + 1.2 * h, y1])
        elif role == "occluder":
            direction = str(expected.get("door_direction", "down"))
            sweep = {
                "down": [x0, y0, x1, shape[0]],
                "up": [x0, 0, x1, y1],
                "left": [0, y0, x1, y1],
                "right": [x0, y0, shape[1], y1],
            }[direction]
            base |= _rect_mask(shape, sweep)
        else:
            base |= _rect_mask(shape, obj["bbox"])
    if family in ("O-32", "O-15"):
        projectile = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
        radius = object_radius(projectile) if projectile else 0.02 * FRAME_DIAG
        path = expected_path(inputs)
        if len(path) >= 2:
            canvas = np.zeros(shape, dtype=np.uint8)
            pts = np.asarray(path, dtype=np.int32).reshape(-1, 1, 2)
            cv2.polylines(canvas, [pts], False, 1, thickness=max(3, int(round(4 * radius))))
            base |= canvas.astype(bool)
    dilate_px = int(round(thr["g2_tube_dilate_frac"] * FRAME_DIAG))
    tube = _dilate(base, dilate_px)

    direction, shadow_info = (
        estimate_shadow_direction(inputs.plate, inputs.objects[0])
        if inputs.objects
        else ((0.7071, 0.7071), {"method": "default_down_right"})
    )
    reach = thr["g2_shadow_lobe_heights"] * (max(heights) if heights else 0.05 * FRAME_DIAG)
    lobe_base = base.copy()
    steps = 12
    for k in range(1, steps + 1):
        dx = direction[0] * reach * k / steps
        dy = direction[1] * reach * k / steps
        matrix = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float64)
        shifted = cv2.warpAffine(
            base.astype(np.uint8), matrix, (shape[1], shape[0]), flags=cv2.INTER_NEAREST
        )
        lobe_base |= shifted.astype(bool)
    lobe = _dilate(lobe_base, dilate_px)
    info = {
        "declared_objects": declared,
        "tube_fraction": float(tube.mean()),
        "lobe_fraction": float(lobe.mean()),
        "lobe_only_fraction": float((lobe & ~tube).mean()),
        "outside_tube_fraction": float((~tube).mean()),
        "outside_all_fraction": float((~(tube | lobe)).mean()),
        "dilate_px": dilate_px,
        "shadow_reach_px": float(reach),
        "shadow_direction_image": [float(direction[0]), float(direction[1])],
        "shadow": shadow_info,
    }
    return TubeInfo(tube=tube, lobe=lobe, shadow_direction=direction, info=info)


# ---------------------------------------------------------------------------------------
# G1 / G2 / G2b / G2c
# ---------------------------------------------------------------------------------------


def unpadded_region(fit: dict[str, Any]) -> tuple[int, int, int, int]:
    """``(x0, y0, x1, y1)`` of the plate content inside the fitted frame.

    In ``pad`` mode fit.json records ``[left, top, right, bottom]`` edge-replicated
    columns/rows; they are trivially reproducible stripes and the spec excludes them from
    the anchor SSIM.  Crop mode has no pad, so the whole frame is content.
    """
    if str(fit.get("mode")) != "pad":
        return 0, 0, TARGET_WIDTH, TARGET_HEIGHT
    left, top, right, bottom = (int(round(v)) for v in fit.get("pad", [0, 0, 0, 0]))
    return left, top, TARGET_WIDTH - right, TARGET_HEIGHT - bottom


def gate_g1(frames: np.ndarray, inputs: ItemInputs) -> GateReport:
    """Frame 0 must be the accepted fitted plate (pad region excluded from the SSIM)."""
    x0, y0, x1, y1 = unpadded_region(inputs.fit)
    ssim = global_ssim(frames[0][y0:y1, x0:x1], inputs.plate[y0:y1, x0:x1])
    masked = 1.0 - ((x1 - x0) * (y1 - y0)) / float(TARGET_WIDTH * TARGET_HEIGHT)
    ok = ssim >= FROZEN_THRESHOLDS["g1_ssim_min"]
    return GateReport(
        "G1",
        PASS if ok else FAIL,
        "" if ok else f"frame-0 SSIM {ssim:.3f} < {FROZEN_THRESHOLDS['g1_ssim_min']}",
        {
            "ssim": ssim,
            "threshold": FROZEN_THRESHOLDS["g1_ssim_min"],
            "content_region": [x0, y0, x1, y1],
            "pad_masked_fraction": masked,
        },
    )


def _vacuous_note(outside_fraction: float) -> str:
    """Reason suffix when a background gate judges almost nothing."""
    if outside_fraction >= NEAR_VACUOUS_OUTSIDE_FRAC:
        return ""
    return (
        f"near-vacuous: only {outside_fraction:.3f} of the frame lies outside the declared "
        f"tube (display bar {NEAR_VACUOUS_OUTSIDE_FRAC})"
    )


def _with_note(reasons: list[str], outside_fraction: float) -> str:
    note = _vacuous_note(outside_fraction)
    return "; ".join(reasons + ([note] if note else []))


def _largest_blob_px(mask: np.ndarray) -> int:
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if count <= 1:
        return 0
    return int(stats[1:, cv2.CC_STAT_AREA].max())


def gate_g2(frames: np.ndarray, tube: TubeInfo) -> GateReport:
    """Chroma outside the declared tube must not change; shadow-lobe luminance is reported."""
    thr = FROZEN_THRESHOLDS
    outside = tube.outside_tube
    lobe_only = tube.lobe_only
    outside_fraction = float(outside.mean())
    if outside_fraction < thr["g2_min_outside_frac"]:
        return GateReport(
            "G2",
            UNMEASURABLE,
            f"declared tube leaves {outside_fraction:.3f} of the frame as background",
            {"outside_fraction": outside_fraction, "tube": tube.info},
        )
    lab0 = to_lab(frames[0])
    a0 = cv2.GaussianBlur(lab0[..., 1], (5, 5), 0)
    b0 = cv2.GaussianBlur(lab0[..., 2], (5, 5), 0)
    l0 = cv2.GaussianBlur(lab0[..., 0], (5, 5), 0)
    mads: list[float] = []
    blobs: list[int] = []
    lobe_areas: list[int] = []
    for index in sampled_indices(len(frames))[1:]:
        lab = to_lab(frames[index])
        a = cv2.GaussianBlur(lab[..., 1], (5, 5), 0)
        b = cv2.GaussianBlur(lab[..., 2], (5, 5), 0)
        da, db = np.abs(a - a0), np.abs(b - b0)
        chroma = np.hypot(da, db)
        mads.append(float(np.median(chroma[outside])))
        changed = ((da + db) > thr["g2_chroma_blob_delta"]) & outside
        changed = cv2.morphologyEx(changed.astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL).astype(
            bool
        )
        blobs.append(_largest_blob_px(changed))
        lum = cv2.GaussianBlur(lab[..., 0], (5, 5), 0)
        lobe_areas.append(int(((np.abs(lum - l0) > thr["g2c_lum_delta"]) & lobe_only).sum()))
    max_mad = max(mads, default=0.0)
    max_blob = max(blobs, default=0)
    reasons = []
    if max_mad > thr["g2_chroma_mad_max"]:
        reasons.append(f"chroma MAD {max_mad:.2f} > {thr['g2_chroma_mad_max']}")
    if max_blob > thr["g2_chroma_blob_max_px"]:
        reasons.append(f"chroma-change blob {max_blob}px > {thr['g2_chroma_blob_max_px']}px")
    measurements = {
        "outside_fraction": outside_fraction,
        "chroma_mad_max": max_mad,
        "chroma_mad_per_frame": mads,
        "chroma_blob_max_px": max_blob,
        "chroma_blob_per_frame": blobs,
        "shadow_lobe_luminance_area_max_px": max(lobe_areas, default=0),
        "shadow_lobe_luminance_area_per_frame": lobe_areas,
        "tube": tube.info,
    }
    return GateReport(
        "G2", FAIL if reasons else PASS, _with_note(reasons, outside_fraction), measurements
    )


def _runs(flags: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Contiguous True runs of at least ``min_len`` as (start, end) index pairs."""
    runs = []
    start = None
    for i, flag in enumerate(list(flags) + [False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if i - start >= min_len:
                runs.append((start, i))
            start = None
    return runs


def _correlation_patches(outside: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Background patches ``(y, x, h, w)`` lying entirely outside the tube.

    Square grid patches where they fit, plus tiles cut from full-height column bands and
    full-width row bands so a narrow strip beside a wide occluder sweep still yields a
    measurement.
    """
    thr = FROZEN_THRESHOLDS
    size, stride = int(thr["g2b_patch_px"]), int(thr["g2b_patch_stride_px"])
    min_side = int(thr["g2b_band_min_px"])
    height, width = outside.shape
    integral = cv2.integral(outside.astype(np.uint8))
    patches: set[tuple[int, int, int, int]] = set()
    for side in (size, size // 2):
        step = side // 2
        for y in range(0, height - side + 1, step):
            for x in range(0, width - side + 1, step):
                total = (
                    integral[y + side, x + side]
                    - integral[y, x + side]
                    - integral[y + side, x]
                    + integral[y, x]
                )
                if total >= thr["g2b_patch_outside_min"] * side * side:
                    patches.add((y, x, side, side))
        if patches:
            break
    for c0, c1 in _runs(outside.all(axis=0), min_side):
        w = min(size, c1 - c0)
        ys = list(range(0, height - size + 1, stride)) or [0]
        for y in ys + [max(0, height - size)]:
            patches.add((y, c0, min(size, height - y), w))
    for r0, r1 in _runs(outside.all(axis=1), min_side):
        h = min(size, r1 - r0)
        xs = list(range(0, width - size + 1, stride)) or [0]
        for x in xs + [max(0, width - size)]:
            patches.add((r0, x, h, min(size, width - x)))
    return sorted(patches)


def _weighted_median(values: Sequence[float], weights: Sequence[float]) -> float:
    order = np.argsort(values)
    v = np.asarray(values, dtype=np.float64)[order]
    w = np.asarray(weights, dtype=np.float64)[order]
    cum = np.cumsum(w)
    return float(v[int(np.searchsorted(cum, 0.5 * cum[-1]))])


def gate_g2b(frames: np.ndarray, tube: TubeInfo) -> GateReport:
    """Camera lock: phase correlation of background patches against frame 0.

    Patches lie entirely outside the declared tube, so no mask edge is ever correlated
    (filling the tube with a constant makes the fill itself a static feature that pins the
    estimate at zero shift).  Patches without texture never vote and per-frame estimates
    below the response floor are dropped; the per-frame shift is the response-weighted
    median over the remaining patches.  No usable patch anywhere -> UNMEASURABLE.
    """
    thr = FROZEN_THRESHOLDS
    outside = tube.outside_tube
    ref = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY).astype(np.float32)
    candidates = _correlation_patches(outside)
    patches = []
    for y, x, h, w in candidates:
        roi = ref[y : y + h, x : x + w]
        if roi.shape[0] < 8 or roi.shape[1] < 8:
            continue
        texture = float(
            np.mean(np.hypot(cv2.Sobel(roi, cv2.CV_32F, 1, 0), cv2.Sobel(roi, cv2.CV_32F, 0, 1)))
        )
        if texture >= thr["g2b_texture_min"]:
            patches.append((y, x, h, w, texture))
    if not patches:
        return GateReport(
            "G2b",
            UNMEASURABLE,
            f"no textured background patch outside the tube ({len(candidates)} candidates)",
            {"n_candidates": len(candidates), "outside_fraction": float(outside.mean())},
        )
    windows = {(h, w): cv2.createHanningWindow((w, h), cv2.CV_32F) for _, _, h, w, _ in patches}
    # cv2.phaseCorrelate windows its inputs IN PLACE when their size is already an optimal
    # DFT size (80, 160, ...), so every call must get a fresh copy or the reference decays.
    ref_patches = [ref[y : y + h, x : x + w].copy() for y, x, h, w, _ in patches]
    per_frame: list[float | None] = []
    responses: list[float] = []
    for index in sampled_indices(len(frames))[1:]:
        grey = cv2.cvtColor(frames[index], cv2.COLOR_BGR2GRAY).astype(np.float32)
        dxs, dys, weights = [], [], []
        for (y, x, h, w, _), ref_patch in zip(patches, ref_patches):
            (dx, dy), response = cv2.phaseCorrelate(
                ref_patch.copy(), grey[y : y + h, x : x + w].copy(), windows[(h, w)]
            )
            if response >= thr["g2b_response_min"]:
                dxs.append(float(dx))
                dys.append(float(dy))
                weights.append(float(response))
        if weights:
            # A camera shift is one consistent vector across patches while per-patch noise
            # is zero-mean, so the median is taken per axis BEFORE the magnitude: the median
            # of |shift| is biased upward on low-texture patches (a zero-mean 2-D noise
            # vector never has zero length) and read 0.76 px on a locked-camera clip.
            per_frame.append(
                math.hypot(_weighted_median(dxs, weights), _weighted_median(dys, weights))
            )
            responses.append(float(np.mean(weights)))
        else:
            per_frame.append(None)
            responses.append(0.0)
    measured = [v for v in per_frame if v is not None]
    if not measured:
        return GateReport(
            "G2b",
            UNMEASURABLE,
            "no patch reached the phase-correlation response floor on any frame",
            {"n_patches": len(patches), "outside_fraction": float(outside.mean())},
        )
    max_shift = max(measured)
    ok = max_shift <= thr["g2b_shift_max_px"]
    reasons = [] if ok else [f"camera shift {max_shift:.2f}px > {thr['g2b_shift_max_px']}px"]
    return GateReport(
        "G2b",
        PASS if ok else FAIL,
        _with_note(reasons, float(outside.mean())),
        {
            "max_shift_px": max_shift,
            "median_shift_per_frame": per_frame,
            "mean_response_per_frame": responses,
            "frames_unmeasured": sum(v is None for v in per_frame),
            "n_patches": len(patches),
            "n_candidates": len(candidates),
            "patch_shapes": sorted({(h, w) for _, _, h, w, _ in patches}),
            "outside_fraction": float(outside.mean()),
        },
    )


def gate_g2c(frames: np.ndarray, tube: TubeInfo) -> GateReport:
    """Intruder: luminance-change blobs outside tube+lobe persisting over REAL frames.

    Every frame is evaluated (81 luminance diffs are cheap), so ``g2c_persist_frames``
    counts consecutive real frames: on the 16-frame sample a 4-sample run meant ~20 real
    frames and a hand entering for 4-16 frames passed.
    """
    thr = FROZEN_THRESHOLDS
    outside = tube.outside_all
    l0 = cv2.GaussianBlur(to_lab(frames[0])[..., 0], (5, 5), 0)
    blob_sizes: list[int] = []
    indices = np.arange(len(frames))
    for index in indices:
        lum = cv2.GaussianBlur(to_lab(frames[index])[..., 0], (5, 5), 0)
        changed = (np.abs(lum - l0) > thr["g2c_lum_delta"]) & outside
        changed = cv2.morphologyEx(changed.astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL).astype(
            bool
        )
        blob_sizes.append(_largest_blob_px(changed))
    flagged = [size > thr["g2c_blob_max_px"] for size in blob_sizes]
    longest, run = 0, 0
    for flag in flagged:
        run = run + 1 if flag else 0
        longest = max(longest, run)
    ok = longest < thr["g2c_persist_frames"]
    reasons = (
        []
        if ok
        else [
            f"luminance intruder persisted {longest} frames (>= {thr['g2c_persist_frames']}; "
            f"max blob {max(blob_sizes)}px)"
        ]
    )
    return GateReport(
        "G2c",
        PASS if ok else FAIL,
        _with_note(reasons, float(outside.mean())),
        {
            "outside_fraction": float(outside.mean()),
            "frames_evaluated": int(len(indices)),
            "persistence_unit": "real_frames",
            "largest_blob_per_frame": blob_sizes,
            "longest_persistence": longest,
            "frames_flagged": int(sum(flagged)),
        },
    )


# ---------------------------------------------------------------------------------------
# G3 family readouts
# ---------------------------------------------------------------------------------------


def _pixel_axis_angle(xs: np.ndarray, ys: np.ndarray) -> float | None:
    """Principal-axis angle from vertical in degrees (0 = upright, 90 = lying flat)."""
    if len(xs) < 8:
        return None
    cov = np.cov(np.stack([xs.astype(np.float64), ys.astype(np.float64)]))
    if not np.all(np.isfinite(cov)):
        return None
    values, vectors = np.linalg.eigh(cov)
    major = vectors[:, int(np.argmax(values))]
    return float(math.degrees(math.atan2(abs(major[0]), abs(major[1]))))


def _domino_index(name: str) -> int:
    try:
        return int(str(name).rsplit("_", 1)[-1])
    except ValueError:
        return -1


def detect_dominoes(
    frame0: np.ndarray, inputs: ItemInputs, abstract: bool
) -> tuple[list[dict[str, Any]], np.ndarray, list[HsvRange], str]:
    """Initial dominoes: de novo from frame 0 (x-ordered), else the layout's boxes."""
    layout_dominoes = sorted(
        (o for o in inputs.objects if str(o.get("name", "")).startswith("domino")),
        key=lambda o: _domino_index(o["name"]),
    )
    expected_count = len(inputs.expected.get("order", [])) or len(layout_dominoes) or 8
    template = layout_dominoes[0] if layout_dominoes else {"name": "domino"}
    ranges = hsv_ranges_for(template, inputs.family, abstract)
    mask = cv2.morphologyEx(
        hsv_mask(frame0, ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL
    ).astype(bool)
    _, comps = components(mask, 20)
    if comps:
        median_area = float(np.median([c["area"] for c in comps]))
        comps = [
            c for c in comps if c["area"] >= FROZEN_THRESHOLDS["o24_detect_area_frac"] * median_area
        ]
    comps.sort(key=lambda c: c["centroid"][0])
    source = "frame0"
    if len(comps) != expected_count:
        if abstract or not layout_dominoes:
            return [], mask, ranges, f"frame0:{len(comps)}"
        comps = []
        for obj in layout_dominoes:
            rect = _rect_mask(mask.shape, obj["bbox"])
            comps.append(
                {
                    "bbox": list(obj["bbox"]),
                    "centroid": list(obj["centroid"]),
                    "area": int((mask & rect).sum()),
                }
            )
        source = "layout"
    dominoes = []
    for index, comp in enumerate(comps, start=1):
        x0, y0, x1, y1 = comp["bbox"]
        dominoes.append(
            {
                "index": index,
                "bbox": [int(x0), int(y0), int(x1), int(y1)],
                "centroid": [float(comp["centroid"][0]), float(comp["centroid"][1])],
                "area0": int(comp["area"]),
                "width": int(x1 - x0),
                "height": int(y1 - y0),
            }
        )
    return dominoes, mask, ranges, source


def _body_polygon(box: Sequence[int], angle_deg: float, direction: int) -> np.ndarray:
    """Corners of a domino body rotated ``angle_deg`` about its base corner in ``direction``."""
    x0, y0, x1, y1 = box
    px, py = (x1, y1) if direction >= 0 else (x0, y1)
    theta = math.radians(angle_deg) * direction
    c, s = math.cos(theta), math.sin(theta)
    pts = []
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        dx, dy = x - px, y - py
        pts.append([px + dx * c - dy * s, py + dx * s + dy * c])
    return np.asarray(pts, dtype=np.float64)


def fit_domino_pose(
    mask: np.ndarray, domino: dict[str, Any], direction: int = 0, step: int = 3
) -> tuple[float, float, int]:
    """Angle (deg from vertical) whose rigid-body model is best covered by ``mask``.

    Used when a domino's component has merged with a neighbour (the fallen earlier domino
    lies on top of the later one, so colour cannot separate them).  Coverage of the rotated
    body polygon is unambiguous: the pose that is actually there is covered, the others are
    covered only where a neighbour happens to overlap.  ``direction`` +1 / -1 fits a
    rightward / leftward fall; 0 (default) fits BOTH and keeps the better one, so a
    WRONG-CAUSE clip whose dominoes fall the other way still gets an interpretable angle.
    Returns ``(angle, coverage, direction_fitted)``.
    """
    x0, y0, x1, y1 = domino["bbox"]
    h, w = max(1, y1 - y0), max(1, x1 - x0)
    height, width = mask.shape
    rx0, rx1 = int(max(0, x0 - 1.2 * h)), int(min(width, x1 + 1.2 * h))
    ry0, ry1 = int(max(0, y0 - w)), int(min(height, y1 + w))
    roi = mask[ry0:ry1, rx0:rx1]
    canvas = np.zeros(roi.shape, dtype=np.uint8)
    best_angle, best_cov, best_dir = 0.0, -1.0, 1
    directions = (1, -1) if direction == 0 else (direction,)
    for fall_dir in directions:
        for angle in range(0, 91, step):
            poly = _body_polygon(domino["bbox"], float(angle), fall_dir) - np.array([rx0, ry0])
            canvas[:] = 0
            cv2.fillPoly(canvas, [np.round(poly).astype(np.int32).reshape(-1, 1, 2)], 1)
            area = int(canvas.sum())
            if area == 0:
                continue
            coverage = float((roi & (canvas > 0)).sum() / area)
            if coverage > best_cov + 1e-9:
                best_angle, best_cov, best_dir = float(angle), coverage, fall_dir
    return best_angle, best_cov, best_dir


def measure_dominoes(
    mask: np.ndarray, dominoes: Sequence[dict[str, Any]], min_area: int, direction: int = 0
) -> list[dict[str, Any]]:
    """Per-domino pose from one frame's mask.

    A domino's component is the one touching its initial box (its base never moves).  An
    isolated component is measured directly (principal-axis angle, bbox aspect, pixel
    area, centroid x).  A component shared with a neighbour is resolved per domino with
    :func:`fit_domino_pose` in both fall directions (``direction`` 0) unless one is
    forced; its area is then ``coverage x body area``.
    """
    labels, comps = components(mask, min_area)
    boxes = [d["bbox"] for d in dominoes]
    results = [
        {
            "index": d["index"],
            "area": 0,
            "angle_deg": None,
            "aspect": None,
            "merged": False,
            "bbox": None,
            "cx": None,
            "coverage": None,
            "direction": None,
            "method": "none",
        }
        for d in dominoes
    ]
    touching: dict[int, list[tuple[dict[str, Any], bool]]] = {i: [] for i in range(len(dominoes))}
    for comp in comps:
        cx0, cy0, cx1, cy1 = comp["bbox"]
        sub = labels[cy0:cy1, cx0:cx1] == comp["label"]
        touched = []
        for i, (bx0, by0, bx1, by1) in enumerate(boxes):
            ix0, iy0 = max(cx0, bx0 - 3), max(cy0, by0 - 3)
            ix1, iy1 = min(cx1, bx1 + 3), min(cy1, by1 + 3)
            if ix1 > ix0 and iy1 > iy0 and sub[iy0 - cy0 : iy1 - cy0, ix0 - cx0 : ix1 - cx0].any():
                touched.append(i)
        for i in touched:
            touching[i].append((comp, len(touched) > 1))
    for i, domino in enumerate(dominoes):
        entries = touching[i]
        if not entries:
            _, coverage, _ = fit_domino_pose(mask, domino, direction)
            results[i]["coverage"] = coverage
            continue
        if any(merged for _, merged in entries):
            angle, coverage, fitted_dir = fit_domino_pose(mask, domino, direction)
            body_area = max(1, domino["width"] * domino["height"])
            results[i].update(
                {
                    "area": int(round(coverage * body_area)),
                    "angle_deg": angle,
                    "aspect": None,
                    "merged": True,
                    "coverage": coverage,
                    "direction": int(fitted_dir),
                    "method": "pose_fit",
                }
            )
            continue
        comp = max((c for c, _ in entries), key=lambda c: c["area"])
        cx0, cy0, cx1, cy1 = comp["bbox"]
        ys, xs = np.nonzero(labels[cy0:cy1, cx0:cx1] == comp["label"])
        xs, ys = xs + cx0, ys + cy0
        results[i].update(
            {
                "area": int(len(xs)),
                "angle_deg": _pixel_axis_angle(xs, ys),
                "aspect": float((cx1 - cx0) / max(1, cy1 - cy0)),
                "bbox": [int(cx0), int(cy0), int(cx1), int(cy1)],
                "cx": float(xs.mean()),
                "direction": int(np.sign(xs.mean() - domino["centroid"][0]) or 1),
                "method": "pca",
            }
        )
    return results


def crop_ssim(
    frame_a: np.ndarray, frame_b: np.ndarray, bbox: Sequence[float], grow: int = 4
) -> float:
    """SSIM of the ``bbox`` crop (grown by ``grow`` px) between two frames."""
    h, w = frame_a.shape[:2]
    x0, y0, x1, y1 = bbox
    x0, y0 = max(0, int(x0) - grow), max(0, int(y0) - grow)
    x1, y1 = min(w, int(x1) + grow), min(h, int(y1) + grow)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return 0.0
    return global_ssim(frame_a[y0:y1, x0:x1], frame_b[y0:y1, x0:x1])


def domino_state(measure: dict[str, Any]) -> str:
    thr = FROZEN_THRESHOLDS
    if measure["area"] <= 0:
        return "MISSING"
    angle, aspect = measure["angle_deg"], measure["aspect"]
    if angle is None:
        return AMBIGUOUS
    if angle >= thr["o24_fallen_angle_deg"] or (
        aspect is not None and aspect >= thr["o24_fallen_aspect"]
    ):
        return "FALLEN"
    if angle <= thr["o24_standing_angle_deg"] and (
        aspect is None or aspect <= thr["o24_standing_aspect"]
    ):
        return "STANDING"
    return AMBIGUOUS


def has_colour_key(obj: dict[str, Any]) -> bool:
    """Whether ``obj`` declares an HSV key that can actually select it.

    This exists because the fallback in :func:`hsv_ranges_for` is ``(0,0,0)-(180,255,255)``,
    which matches EVERY pixel.  On the abstract twins and the saturated Blender composites
    every object carries a real key, so the fallback never fires.  On a photographic plate
    the objects carry ``"hsv": None`` (a wood domino has no hue to key on) and the fallback
    silently yields an all-ones mask -- 399360 of 399360 px on O-24__nb.  That is worse than
    an empty mask: one component covers the whole frame, every pose is unresolvable, and the
    readout reports STANDING for everything, rejecting even a known-correct clip.

    Args:
        obj: A layout object.

    Returns:
        True when a usable colour key is present.
    """
    if obj.get("hsv_ranges"):
        return True
    return obj.get("hsv_lo") is not None and obj.get("hsv_hi") is not None


def domino_background(frame0: np.ndarray, boxes: Sequence[Sequence[int]]) -> np.ndarray:
    """Estimate the domino-free background by inpainting the dominoes out of frame 0.

    Args:
        frame0: The clip's first frame (G1 has already tied it to the accepted plate).
        boxes: Per-domino ``[x0, y0, x1, y1]`` from the layout.

    Returns:
        A BGR image of the scene with the domino bodies filled in from their surroundings.
    """
    hole = np.zeros(frame0.shape[:2], np.uint8)
    for x0, y0, x1, y1 in boxes:
        hole[int(y0) : int(y1) + 1, int(x0) : int(x1) + 1] = 255
    return cv2.inpaint(frame0, hole, 5, cv2.INPAINT_TELEA)


def background_body_mask(
    frame: np.ndarray, background: np.ndarray, band: tuple[int, int], threshold: int
) -> np.ndarray:
    """Colour-free domino body mask: LAB distance from the domino-free background.

    The shipped detector keys HSV colour, which is fine on the abstract twins and on the
    saturated Blender composites but matches **zero pixels** on a photographic plate (wood
    dominoes on a walnut table).  Differencing works instead because the camera is locked --
    a guarantee G2b already enforces -- so anything that differs from the empty scene inside
    the domino band is a body, whatever colour it is.

    Args:
        frame: Current frame, BGR.
        background: Output of :func:`domino_background`.
        band: ``(y0, y1)`` rows the dominoes can occupy, standing or fallen.
        threshold: Minimum summed LAB channel distance to count as body.

    Returns:
        A boolean mask, non-zero only inside the band.
    """
    distance = cv2.absdiff(
        cv2.cvtColor(frame, cv2.COLOR_BGR2LAB), cv2.cvtColor(background, cv2.COLOR_BGR2LAB)
    ).sum(axis=2)
    mask = np.zeros(frame.shape[:2], np.uint8)
    y0, y1 = band
    mask[y0:y1, :] = (distance[y0:y1, :] > threshold).astype(np.uint8) * 255
    return mask.astype(bool)


def readout_o24(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    """Dominoes: fallen set, standing set, persistence and fall order vs the twin answer."""
    thr = FROZEN_THRESHOLDS
    expected = inputs.expected
    dominoes, _, ranges, source = detect_dominoes(frames[0], inputs, abstract)
    if not dominoes:
        return GateReport(
            "G3",
            UNMEASURABLE,
            f"could not find the dominoes on frame 0 ({source})",
            {"detection": source},
        )
    # The pose fit tries both fall directions (0) so WRONG-arm angles stay interpretable;
    # the expected direction is recorded for the report only.
    direction = 0
    expected_direction = -1 if str(expected.get("fall_direction", "right")) == "left" else 1
    # A photographic plate declares no HSV key (wood has no hue to key on), and
    # hsv_ranges_for's fallback matches EVERY pixel -- so the body mask is all-ones, every
    # pose is unresolvable and G3 rejects even a known-correct clip (measured on O-24__nb:
    # the natural_positive control REJECTed).  With no key, switch to a background
    # difference, which recovered the correct fallen set exactly on that same control.
    boxes = [d["bbox"] for d in dominoes]
    layout_objects = [o for o in inputs.objects if str(o.get("name", "")).startswith("domino")]
    colour_key = bool(layout_objects) and has_colour_key(layout_objects[0])
    if not abstract and not colour_key:
        background = domino_background(frames[0], boxes)
        band = (
            min(int(b[1]) for b in boxes),
            int(inputs.expected.get("table_y", max(int(b[3]) for b in boxes))),
        )
        threshold = int(thr["o24_bgdiff_lab_threshold"])

        def body_mask(frame: np.ndarray) -> np.ndarray:
            return background_body_mask(frame, background, band, threshold)

        source = f"{source}+bgdiff"
        mask0 = body_mask(frames[0])
        for domino in dominoes:
            domino["area0"] = int((mask0 & _rect_mask(mask0.shape, domino["bbox"])).sum())
    else:

        def body_mask(frame: np.ndarray) -> np.ndarray:
            return cv2.morphologyEx(
                hsv_mask(frame, ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL
            ).astype(bool)

    median_area = float(np.median([d["area0"] for d in dominoes]))
    min_area = max(10, int(thr["o24_min_component_frac"] * median_area))
    per_frame: list[list[dict[str, Any]]] = []
    for frame in frames:
        per_frame.append(measure_dominoes(body_mask(frame), dominoes, min_area, direction))
    count = len(dominoes)
    fall_time: list[int | None] = [None] * count
    persist_ok = [True] * count
    persist_fail_frame: list[int | None] = [None] * count
    for t, measures in enumerate(per_frame):
        for i, m in enumerate(measures):
            if (
                fall_time[i] is None
                and m["angle_deg"] is not None
                and m["angle_deg"] >= thr["o24_fall_start_angle_deg"]
            ):
                fall_time[i] = t
            if persist_ok[i] and m["area"] < thr["o24_persist_area_frac"] * dominoes[i]["area0"]:
                persist_ok[i] = False
                persist_fail_frame[i] = t
    final = per_frame[-1]
    states = {dominoes[i]["index"]: domino_state(final[i]) for i in range(count)}
    fallen = sorted(i for i, s in states.items() if s == "FALLEN")
    standing = sorted(i for i, s in states.items() if s == "STANDING")
    ambiguous = sorted(i for i, s in states.items() if s == AMBIGUOUS)
    missing = sorted(i for i, s in states.items() if s == "MISSING")
    exp_fallen = sorted(int(i) for i in expected.get("fallen", []))
    exp_standing = sorted(int(i) for i in expected.get("standing", []))
    fall_times = {dominoes[i]["index"]: fall_time[i] for i in range(count)}
    expected_times = [fall_times.get(i) for i in exp_fallen]
    order_ok = all(t is not None for t in expected_times) and all(
        a < b for a, b in zip(expected_times, expected_times[1:])
    )
    lost = [dominoes[i]["index"] for i in range(count) if not persist_ok[i]]
    reasons = []
    if missing:
        reasons.append(f"dominoes {missing} missing on the final frame")
    if lost:
        reasons.append(f"dominoes {lost} lost persistence (area < 50% of initial)")
    contradiction = [i for i in exp_fallen if states.get(i) == "STANDING"] + [
        i for i in exp_standing if states.get(i) == "FALLEN"
    ]
    if contradiction:
        reasons.append(f"dominoes {contradiction} are in the wrong final state")
    # Spec invariants: standing dominoes' final crop must still look like their first crop
    # (SSIM >= 0.80) and the fallen/standing centroids must keep their x order (identity
    # swaps on overlapping fallen dominoes).
    standing_ssim: dict[int, float] = {}
    for i in range(count):
        if states[dominoes[i]["index"]] == "STANDING":
            standing_ssim[dominoes[i]["index"]] = crop_ssim(
                frames[0], frames[-1], dominoes[i]["bbox"]
            )
    low_ssim = sorted(i for i, s in standing_ssim.items() if s < thr["o24_standing_crop_ssim_min"])
    if low_ssim:
        reasons.append(
            f"standing dominoes {low_ssim} changed appearance (crop SSIM < "
            f"{thr['o24_standing_crop_ssim_min']})"
        )
    final_cx = [(dominoes[i]["index"], final[i]["cx"]) for i in range(count)]
    ordered = [cx for _, cx in final_cx if cx is not None]
    x_order_ok = all(a <= b for a, b in zip(ordered, ordered[1:]))
    if not x_order_ok:
        reasons.append("final centroid x-order does not follow the domino indices")
    status = FAIL if reasons else PASS
    if status == PASS:
        if fallen != exp_fallen or standing != exp_standing:
            if ambiguous:
                status = AMBIGUOUS
                reasons.append(f"dominoes {ambiguous} ambiguous on the final frame")
            else:
                status = FAIL
                reasons.append(
                    f"fallen {fallen} / standing {standing} != expected "
                    f"{exp_fallen} / {exp_standing}"
                )
        elif not order_ok:
            status = FAIL
            reasons.append(f"fall order broken: times {expected_times} for {exp_fallen}")
    measurements = {
        "detection": source,
        "initial": dominoes,
        "final_states": states,
        "final_measures": final,
        "fallen": fallen,
        "standing": standing,
        "ambiguous": ambiguous,
        "expected_fallen": exp_fallen,
        "expected_standing": exp_standing,
        "fall_time_frame": fall_times,
        "fall_order_ok": order_ok,
        "standing_crop_ssim": standing_ssim,
        "x_order_ok": x_order_ok,
        "final_centroid_x": {i: cx for i, cx in final_cx},
        "fall_direction_expected": expected_direction,
        "fall_direction_final": {dominoes[i]["index"]: final[i]["direction"] for i in range(count)},
        "persistence_fail_frame": {
            dominoes[i]["index"]: persist_fail_frame[i] for i in range(count)
        },
        "angle_deg_final": {dominoes[i]["index"]: final[i]["angle_deg"] for i in range(count)},
        "min_component_px": min_area,
    }
    return GateReport("G3", status, "; ".join(reasons), measurements)


def projectile_min_area(
    frame0: np.ndarray, obj: dict[str, Any], family: str, abstract: bool, floor: int = 30
) -> int:
    """Smallest blob still counted as the projectile: a fraction of its frame-0 blob.

    Shading (a ball against a dark rail) shrinks the colour mask well below the geometric
    area, so the floor is tied to what frame 0 actually shows, not to pi r^2.
    """
    ranges = hsv_ranges_for(obj, family, abstract)
    mask = cv2.morphologyEx(hsv_mask(frame0, ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL)
    best, _ = largest_component(mask.astype(bool), floor)
    if best is None:
        return floor
    return max(floor, int(FROZEN_THRESHOLDS["projectile_min_area_frac"] * best["area"]))


def merge_fragments(
    best: dict[str, Any], comps: list[dict[str, Any]], merge_px: float
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Fold components whose centroid lies within ``merge_px`` of ``best`` into it.

    A ball pressed against a dark rail is split by shading into two adjacent colour
    fragments; two REAL balls can never have centroids closer than one diameter, so a
    merge radius of 2 r joins fragments of one body without ever hiding a second one.
    """
    if merge_px <= 0 or len(comps) < 2:
        return best, comps
    cx, cy = best["centroid"]
    merged = dict(best)
    rest: list[dict[str, Any]] = []
    for comp in comps:
        if comp is best:
            continue
        if math.hypot(comp["centroid"][0] - cx, comp["centroid"][1] - cy) <= merge_px:
            total = merged["area"] + comp["area"]
            merged["centroid"] = [
                (merged["centroid"][0] * merged["area"] + comp["centroid"][0] * comp["area"])
                / total,
                (merged["centroid"][1] * merged["area"] + comp["centroid"][1] * comp["area"])
                / total,
            ]
            merged["area"] = total
            if "bbox" in merged and "bbox" in comp:
                merged["bbox"] = [
                    min(merged["bbox"][0], comp["bbox"][0]),
                    min(merged["bbox"][1], comp["bbox"][1]),
                    max(merged["bbox"][2], comp["bbox"][2]),
                    max(merged["bbox"][3], comp["bbox"][3]),
                ]
        else:
            rest.append(comp)
    return merged, [merged] + rest


def track_object(
    frames: np.ndarray,
    obj: dict[str, Any],
    family: str,
    abstract: bool,
    min_area: int,
    merge_px: float = 0.0,
) -> list[dict[str, Any] | None]:
    """Largest colour blob of ``obj`` in every frame (centroid, area, blob count, 2nd ratio).

    ``merge_px`` > 0 joins fragments of the largest blob (see ``merge_fragments``).
    """
    ranges = hsv_ranges_for(obj, family, abstract)
    track: list[dict[str, Any] | None] = []
    for frame in frames:
        mask = cv2.morphologyEx(
            hsv_mask(frame, ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL
        ).astype(bool)
        best, comps = largest_component(mask, min_area)
        if best is None:
            track.append(None)
            continue
        best, comps = merge_fragments(best, comps, merge_px)
        second = comps[1]["area"] / best["area"] if len(comps) > 1 else 0.0
        track.append(
            {
                "centroid": best["centroid"],
                "area": best["area"],
                "count": len(comps),
                "second_ratio": second,
            }
        )
    return track


def _rest_spread(track: Sequence[dict[str, Any] | None], frames: int) -> float | None:
    tail = list(track[-frames:])
    if any(t is None for t in tail) or len(tail) < frames:
        return None
    pts = np.asarray([t["centroid"] for t in tail if t is not None])
    diffs = pts[:, None, :] - pts[None, :, :]
    return float(np.max(np.linalg.norm(diffs, axis=2)))


def readout_o32(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    """Red ball: coverage, endpoint, path adherence and rest at the end."""
    thr = FROZEN_THRESHOLDS
    expected = inputs.expected
    ball = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
    if ball is None or not expected.get("endpoint_xy"):
        return GateReport("G3", UNMEASURABLE, "layout has no projectile / expected endpoint", {})
    min_area = projectile_min_area(frames[0], ball, inputs.family, abstract)
    track = track_object(
        frames, ball, inputs.family, abstract, min_area, merge_px=2.0 * object_radius(ball)
    )
    present = [t for t in track if t is not None]
    coverage = len(present) / max(1, len(track))
    path = expected_path(inputs)
    endpoint = np.asarray(expected["endpoint_xy"], dtype=np.float64)
    final = track[-1]
    endpoint_err = (
        float(np.linalg.norm(np.asarray(final["centroid"]) - endpoint)) if final else None
    )
    path_err = max((point_to_polyline_distance(t["centroid"], path) for t in present), default=None)
    rest = _rest_spread(track, int(thr["o32_rest_frames"]))
    reasons = []
    if coverage < thr["o32_coverage_min"]:
        reasons.append(f"ball visible in {coverage:.2f} of frames < {thr['o32_coverage_min']}")
    if endpoint_err is None:
        reasons.append("ball absent on the final frame")
    elif endpoint_err > thr["o32_endpoint_frac"] * FRAME_DIAG:
        reasons.append(
            f"endpoint error {endpoint_err:.1f}px > {thr['o32_endpoint_frac'] * FRAME_DIAG:.1f}px"
        )
    if path_err is not None and path_err > thr["o32_path_frac"] * FRAME_DIAG:
        reasons.append(
            f"max path deviation {path_err:.1f}px > {thr['o32_path_frac'] * FRAME_DIAG:.1f}px"
        )
    if rest is None:
        reasons.append("ball absent in the final frames (rest unmeasurable)")
    elif rest > thr["o32_rest_motion_frac"] * FRAME_DIAG:
        reasons.append(
            f"ball still moving at the end: spread {rest:.2f}px over the last "
            f"{thr['o32_rest_frames']} frames"
        )
    status = FAIL if reasons else PASS
    if track[0] is None:
        status = UNMEASURABLE if abstract else FAIL
        reasons.insert(0, "declared ball absent on frame 0")
    measurements = {
        "coverage": coverage,
        "endpoint_error_px": endpoint_err,
        "endpoint_tolerance_px": thr["o32_endpoint_frac"] * FRAME_DIAG,
        "max_path_error_px": path_err,
        "path_tolerance_px": thr["o32_path_frac"] * FRAME_DIAG,
        "rest_spread_px": rest,
        "rest_tolerance_px": thr["o32_rest_motion_frac"] * FRAME_DIAG,
        "final_centroid": final["centroid"] if final else None,
        "expected_endpoint": endpoint.tolist(),
        "track": [t["centroid"] if t else None for t in track],
        "min_component_px": min_area,
    }
    return GateReport("G3", status, "; ".join(reasons), measurements)


def readout_g21(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    """Door: monotone descent, exit, no sideways drift; objects: present and unmoved."""
    thr = FROZEN_THRESHOLDS
    expected = inputs.expected
    door = next((o for o in inputs.objects if o.get("role") == "occluder"), None)
    statics = [o for o in inputs.objects if o.get("role") == "static" and o.get("name") != "table"]
    if door is None:
        return GateReport("G3", UNMEASURABLE, "layout has no occluder", {})
    ranges = hsv_ranges_for(door, inputs.family, abstract)
    box = door["bbox"]
    door_rect = _rect_mask(frames[0].shape[:2], box, grow=4)
    static_dark = hsv_mask(frames[0], ranges) & ~door_rect

    def door_mask(frame: np.ndarray) -> np.ndarray:
        raw = hsv_mask(frame, ranges) & ~static_dark
        return cv2.morphologyEx(raw.astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL).astype(bool)

    first = door_mask(frames[0])
    _, comps0 = components(first, int(thr["g21_door_min_component_px"]))
    comps0 = [c for c in comps0 if _bbox_overlap(c["bbox"], box) > 0]
    if not comps0:
        # The plate carries the door; a candidate without it on frame 0 broke the anchor.
        return GateReport(
            "G3", UNMEASURABLE if abstract else FAIL, "declared door absent on frame 0", {}
        )
    initial = _merge_components(comps0)
    area0 = initial["area"]
    prev_bbox = list(initial["bbox"])
    cx0 = initial["cx"]
    width0 = max(1.0, float(initial["bbox"][2] - initial["bbox"][0]))
    min_area = max(int(thr["g21_door_track_min_px"]), int(thr["g21_door_track_min_frac"] * area0))
    track: list[dict[str, Any] | None] = []
    for frame in frames:
        _, comps = components(door_mask(frame), min_area)
        comps = [c for c in comps if _bbox_overlap(c["bbox"], prev_bbox) > 0]
        if not comps:
            track.append(None)
            continue
        merged = _merge_components(comps)
        prev_bbox = list(merged["bbox"])
        track.append(
            {
                "bottom": merged["bbox"][3],
                "area": merged["area"],
                "cx": merged["cx"],
                "width": float(merged["bbox"][2] - merged["bbox"][0]),
                "pieces": merged["pieces"],
            }
        )
    indices = sampled_indices(len(frames))
    exit_frac = thr["g21_exit_area_frac"]
    nonmonotone = 0
    prev_bottom = track[0]["bottom"] if track[0] else 0
    exited = False
    bottoms: list[int | None] = []
    for index in indices:
        entry = track[index]
        if entry is None or entry["area"] < exit_frac * area0:
            exited = True
            bottoms.append(None)
            continue
        if exited and entry["area"] >= thr["g21_reentry_area_mult"] * exit_frac * area0:
            nonmonotone += 1
            exited = False
        if entry["bottom"] < prev_bottom - thr["g21_nonmonotone_slack_px"]:
            nonmonotone += 1
        prev_bottom = max(prev_bottom, entry["bottom"])
        bottoms.append(entry["bottom"])
    final = track[-1]
    final_area = final["area"] if final else 0
    door_exited = final_area < exit_frac * area0
    drift_frames = [
        index
        for index, t in enumerate(track)
        if t is not None
        and (
            t["area"] >= thr["g21_drift_area_frac"] * area0
            or t["width"] >= thr["g21_drift_width_frac"] * width0
        )
    ]
    drift = max((abs(track[i]["cx"] - cx0) for i in drift_frames), default=0.0)
    reasons = []
    if nonmonotone > thr["g21_nonmonotone_max"]:
        reasons.append(f"door bottom edge non-monotone on {nonmonotone} sampled frames")
    if expected.get("door_exits", True) and not door_exited:
        reasons.append(
            f"door still visible at the end ({final_area}px = "
            f"{final_area / max(1, area0):.2f} of initial)"
        )
    if drift > thr["g21_x_drift_frac"] * FRAME_DIAG:
        reasons.append(f"door drifted sideways {drift:.1f}px")
    object_reports = []
    tol = thr["g21_object_tol_frac"] * FRAME_DIAG
    unmeasurable = False
    for obj in statics:
        report = _static_object_check(frames, obj, inputs.family, abstract, tol)
        object_reports.append(report)
        if report["status"] == UNMEASURABLE:
            unmeasurable = True
        elif report["status"] == FAIL:
            reasons.append(f"{obj['name']}: {report['reason']}")
    status = FAIL if reasons else (UNMEASURABLE if unmeasurable else PASS)
    measurements = {
        "door_initial_area_px": area0,
        "door_final_area_px": final_area,
        "door_exited": door_exited,
        "door_bottom_sampled": bottoms,
        "door_nonmonotone_frames": nonmonotone,
        "door_x_drift_px": drift,
        "door_initial_width_px": width0,
        "door_drift_frames_measured": len(drift_frames),
        "door_max_pieces": max((t["pieces"] for t in track if t is not None), default=0),
        "door_track": [t if t else None for t in track],
        "objects": object_reports,
    }
    return GateReport("G3", status, "; ".join(reasons), measurements)


def _bbox_overlap(a: Sequence[float], b: Sequence[float]) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return float(max(0.0, w) * max(0.0, h))


def _merge_components(comps: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """One silhouette from several components: summed area, area-weighted cx, union bbox.

    An occluder is one object even when its colour mask arrives in pieces -- the frame-0
    static-dark subtraction punches holes wherever the occluder passes over background that
    was already inside its colour window, which on the G-21/theatre_curtain plate splits the
    descending curtain into a left and a right island.  Taking the single largest-overlap
    piece then reads a purely vertical descent as 71 px of sideways drift.  Merging is also
    the conservative direction: it can only grow the tracked area, so ``door_exits`` becomes
    harder to satisfy, never easier.
    """
    area = float(sum(c["area"] for c in comps))
    cx = sum(c["area"] * c["centroid"][0] for c in comps) / max(1.0, area)
    bbox = [
        min(c["bbox"][0] for c in comps),
        min(c["bbox"][1] for c in comps),
        max(c["bbox"][2] for c in comps),
        max(c["bbox"][3] for c in comps),
    ]
    return {"area": int(area), "cx": float(cx), "bbox": bbox, "pieces": len(comps)}


def _static_object_check(
    frames: np.ndarray, obj: dict[str, Any], family: str, abstract: bool, tol: float
) -> dict[str, Any]:
    """Object present at t=0 and t=T, centroid where the layout put it, crop SSIM >= bar."""
    thr = FROZEN_THRESHOLDS
    shape = frames[0].shape[:2]
    radius = max(tol * 2.0, thr["g21_static_window_radii"] * object_radius(obj) * 2.0)
    window = _rect_mask(shape, obj["bbox"], grow=radius)
    ranges = hsv_ranges_for(obj, family, abstract)
    centre = np.asarray(obj["centroid"], dtype=np.float64)

    def find(frame: np.ndarray) -> dict[str, Any] | None:
        mask = hsv_mask(frame, ranges) & window
        mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL).astype(bool)
        best, _ = largest_component(mask, int(thr["g21_static_min_component_px"]))
        return best

    first, last = find(frames[0]), find(frames[-1])
    if first is None:
        return {
            "name": obj["name"],
            "status": UNMEASURABLE if abstract else FAIL,
            "reason": "declared object absent on frame 0",
        }
    if last is None:
        return {
            "name": obj["name"],
            "status": FAIL,
            "reason": "absent on the final frame",
            "initial_area": first["area"],
        }
    offset = float(np.linalg.norm(np.asarray(last["centroid"]) - centre))
    area_ratio = last["area"] / max(1, first["area"])
    ssim = crop_ssim(frames[0], frames[-1], obj["bbox"])
    reasons = []
    if offset > tol:
        reasons.append(f"moved {offset:.1f}px > {tol:.1f}px")
    if area_ratio < thr["g21_object_area_frac"]:
        reasons.append(f"final area {area_ratio:.2f} of initial")
    if ssim < thr["g21_object_crop_ssim_min"]:
        reasons.append(f"final crop SSIM {ssim:.3f} < {thr['g21_object_crop_ssim_min']}")
    return {
        "name": obj["name"],
        "status": FAIL if reasons else PASS,
        "reason": "; ".join(reasons),
        "initial_area": first["area"],
        "final_area": last["area"],
        "final_offset_px": offset,
        "tolerance_px": tol,
        "crop_ssim": ssim,
    }


def o15_walls(inputs: ItemInputs) -> dict[str, float]:
    """Wall lines in fitted px from the ``table`` object, else bounce points, else the path."""
    table = inputs.object("table")
    if table is not None and table.get("bbox"):
        x0, y0, x1, y1 = (float(v) for v in table["bbox"])
        return {"left": x0, "top": y0, "right": x1, "bottom": y1}
    expected = inputs.expected
    walls: dict[str, float] = {}
    for label, point in zip(expected.get("wall_order", []), expected.get("bounce_points", [])):
        for part in str(label).split("+"):
            if part in ("left", "right"):
                walls.setdefault(part, float(point[0]))
            elif part in ("top", "bottom"):
                walls.setdefault(part, float(point[1]))
    path = np.asarray(expected_path(inputs), dtype=np.float64)
    if len(path):
        walls.setdefault("left", float(path[:, 0].min()))
        walls.setdefault("right", float(path[:, 0].max()))
        walls.setdefault("top", float(path[:, 1].min()))
        walls.setdefault("bottom", float(path[:, 1].max()))
    return walls


def wall_contacts(
    track: Sequence[dict[str, Any] | None], walls: dict[str, float], radius: float
) -> list[dict[str, Any]]:
    """Wall-contact events as REFLECTIONS: the normal velocity flips sign at a frame whose
    centre lies within 3 r of that wall, moving toward it before and away after.

    Proximity alone (centre within 1.5 r) is reported for diagnostics but not used for the
    order: a ball skimming along a wall stays inside the band for many frames without
    bouncing, which is exactly what the O-15 twin does after its near-corner hit.  Walls hit
    on the same or adjacent frames are one event with several walls (a corner).
    """
    thr = FROZEN_THRESHOLDS
    flip_band = thr["o15_flip_radii"] * radius
    min_speed = thr["o15_flip_min_speed_px"]

    def step(t: int, axis: int, forward: bool, look: int = 2) -> float | None:
        """Nearest non-negligible displacement from frame ``t`` (a slow axis may plateau)."""
        c = track[t]["centroid"][axis]  # type: ignore[index]
        for k in range(1, look + 1):
            u = t + k if forward else t - k
            if u < 0 or u >= len(track) or track[u] is None:
                return None
            other = track[u]["centroid"][axis]  # type: ignore[index]
            d = other - c if forward else c - other
            if abs(d) >= min_speed:
                return d
        return None

    raw: list[dict[str, Any]] = []
    for t in range(1, len(track) - 1):
        if track[t] is None:
            continue
        hits = []
        for label, coord in walls.items():
            axis = 0 if label in ("left", "right") else 1
            c = track[t]["centroid"][axis]  # type: ignore[index]
            v_in, v_out = step(t, axis, forward=False), step(t, axis, forward=True)
            if v_in is None or v_out is None:
                continue
            toward = v_in > 0 if label in ("right", "bottom") else v_in < 0
            if toward and v_in * v_out < 0 and abs(c - coord) <= flip_band:
                hits.append(label)
        if hits:
            raw.append({"walls": sorted(hits), "frame": t, "last_frame": t})
    events: list[dict[str, Any]] = []
    for event in raw:
        if events and event["frame"] - events[-1]["last_frame"] <= 1:
            events[-1]["walls"] = sorted(set(events[-1]["walls"]) | set(event["walls"]))
            events[-1]["last_frame"] = event["frame"]
        else:
            events.append(dict(event))
    for event in events:
        event["wall"] = "+".join(event["walls"])
    return events


def proximity_contacts(
    track: Sequence[dict[str, Any] | None], walls: dict[str, float], radius: float
) -> list[str]:
    """Diagnostic: walls whose 1.5 r band the centre enters, in order, duplicates collapsed."""
    band = FROZEN_THRESHOLDS["o15_contact_radii"] * radius
    out: list[str] = []
    for entry in track:
        if entry is None:
            continue
        near = [
            label
            for label, coord in walls.items()
            if abs(entry["centroid"][0 if label in ("left", "right") else 1] - coord) <= band
        ]
        label = "+".join(sorted(near))
        if label and (not out or out[-1] != label):
            out.append(label)
    return out


def match_wall_order(observed: Sequence[Sequence[str]], expected: Sequence[str]) -> bool:
    """Observed events (each a set of walls) must consume the expected labels in order.

    An observed corner event ``{top, left}`` matches the consecutive expected labels
    ``top`` then ``left`` (or ``left+top`` written as one), whichever order the twin lists
    them in -- the two flips fall inside a single frame.
    """
    exp = [set(str(label).split("+")) for label in expected]
    i = 0
    for walls in observed:
        target = set(walls)
        acc: set[str] = set()
        j = i
        while j < len(exp) and acc != target and acc <= target:
            acc |= exp[j]
            j += 1
        if acc != target:
            return False
        i = j
    return i == len(exp)


def readout_o15(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    """Green ball: wall-contact order, endpoint, single blob."""
    thr = FROZEN_THRESHOLDS
    expected = inputs.expected
    ball = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
    if ball is None or not expected.get("endpoint_xy"):
        return GateReport("G3", UNMEASURABLE, "layout has no projectile / expected endpoint", {})
    radius = float(expected.get("ball_radius_fitted_px") or object_radius(ball))
    min_area = projectile_min_area(frames[0], ball, inputs.family, abstract)
    track = track_object(frames, ball, inputs.family, abstract, min_area, merge_px=2.0 * radius)
    if track[0] is None:
        return GateReport(
            "G3", UNMEASURABLE if abstract else FAIL, "declared ball absent on frame 0", {}
        )
    walls = o15_walls(inputs)
    events = wall_contacts(track, walls, radius)
    observed = [e["wall"] for e in events]
    expected_order = [str(w) for w in expected.get("wall_order", [])]
    event_sets = [e["walls"] for e in events]
    order_ok = match_wall_order(event_sets, expected_order)
    final = track[-1]
    arrival: dict[str, Any] | None = None
    if not order_ok and final is not None and expected_order:
        # The twin's last contact may be the endpoint itself (the path ends on a wall):
        # there is no reflection to see, only an arrival inside the contact band.
        band = thr["o15_contact_radii"] * radius
        near = sorted(
            label
            for label, coord in walls.items()
            if abs(final["centroid"][0 if label in ("left", "right") else 1] - coord) <= band
        )
        if near and match_wall_order(event_sets + [near], expected_order):
            order_ok = True
            arrival = {"walls": near, "frame": len(track) - 1, "kind": "arrival"}
    endpoint = np.asarray(expected["endpoint_xy"], dtype=np.float64)
    endpoint_err = (
        float(np.linalg.norm(np.asarray(final["centroid"]) - endpoint)) if final else None
    )
    sampled = [track[i] for i in sampled_indices(len(track))]
    second = max((t["second_ratio"] for t in sampled if t is not None), default=0.0)
    coverage = sum(t is not None for t in track) / len(track)
    reasons = []
    if not order_ok:
        reasons.append(f"wall order {observed} != expected {expected_order}")
    if endpoint_err is None:
        reasons.append("ball absent on the final frame")
    elif endpoint_err > thr["o15_endpoint_frac"] * FRAME_DIAG:
        reasons.append(
            f"endpoint error {endpoint_err:.1f}px > {thr['o15_endpoint_frac'] * FRAME_DIAG:.1f}px"
        )
    if (
        final is not None
        and final["count"] != 1
        and final["second_ratio"] >= thr["o15_second_blob_ratio"]
    ):
        reasons.append(f"{final['count']} green blobs on the final frame")
    if second >= thr["o15_second_blob_ratio"]:
        reasons.append(f"a second green blob ({second:.2f} of the ball) appears in sampled frames")
    status = FAIL if reasons else PASS
    measurements = {
        "wall_order_observed": observed,
        "wall_order_expected": expected_order,
        "proximity_order_diagnostic": proximity_contacts(track, walls, radius),
        "contacts": events,
        "arrival_event": arrival,
        "walls": walls,
        "ball_radius_px": radius,
        "endpoint_error_px": endpoint_err,
        "endpoint_tolerance_px": thr["o15_endpoint_frac"] * FRAME_DIAG,
        "final_centroid": final["centroid"] if final else None,
        "coverage": coverage,
        "max_second_blob_ratio": second,
        "track": [t["centroid"] if t else None for t in track],
    }
    return GateReport("G3", status, "; ".join(reasons), measurements)


READOUTS = {"O-24": readout_o24, "O-32": readout_o32, "G-21": readout_g21, "O-15": readout_o15}


def gate_g3(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    readout = READOUTS.get(inputs.family)
    if readout is None:
        return GateReport("G3", UNMEASURABLE, f"no readout for family {inputs.family}", {})
    return readout(frames, inputs, abstract)


def gate_g4(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> GateReport:
    """The scored colour must survive on the final frame (O-32 / O-15 ball)."""
    if inputs.family not in COLOUR_FAMILIES:
        return GateReport("G4", SKIPPED, "no colour answer in this family", {})
    ball = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
    if ball is None:
        return GateReport("G4", UNMEASURABLE, "layout has no projectile", {})
    ranges = hsv_ranges_for(ball, inputs.family, abstract)
    mask = cv2.morphologyEx(
        hsv_mask(frames[-1], ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN_KERNEL
    ).astype(bool)
    best, _ = largest_component(mask, int(FROZEN_THRESHOLDS["g4_min_blob_px"]))
    hsv = cv2.cvtColor(frames[-1], cv2.COLOR_BGR2HSV)
    hue = float(np.median(hsv[..., 0][mask])) if mask.any() else None
    ok = best is not None
    return GateReport(
        "G4",
        PASS if ok else FAIL,
        "" if ok else "no blob of the answer colour on the final frame",
        {
            "blob_px": best["area"] if best else 0,
            "centroid": best["centroid"] if best else None,
            "median_hue": hue,
            "ranges": ranges,
        },
    )


# ---------------------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------------------


def combine(gates: Sequence[GateReport]) -> str:
    statuses = [g.status for g in gates]
    if FAIL in statuses:
        return REJECT
    if AMBIGUOUS in statuses or UNMEASURABLE in statuses:
        return REVIEW
    return ACCEPT


def gate_candidate(
    candidate: Path,
    input_dir: Path,
    gates: Sequence[str] | None = None,
    abstract: bool = False,
    frames: np.ndarray | None = None,
) -> GateResult:
    """Run the gate stack on one clip.

    Args:
        candidate: Clip to judge (any frame count; resized to 832x480 if needed).
        input_dir: ``outputs/natural-alt/input/<fam>``.
        gates: Subset of ``ALL_GATES`` to run (default all).
        abstract: The clip is the abstract twin in its own geometry: it is warped into the
            fitted frame through ``fit.json`` and read with the flat VBVR palette.
        frames: Pre-decoded BGR frames, to skip the decode.

    Returns:
        The full report.
    """
    inputs = load_inputs(Path(input_dir))
    gates_run = list(gates) if gates else list(ALL_GATES)
    notes: list[str] = []
    if frames is None:
        frames = read_video(Path(candidate))
    frames = np.asarray(frames)
    resized_from = None
    if abstract:
        frames = warp_abstract_frames(frames, inputs.fit)
        notes.append("abstract twin warped into fitted geometry via fit.json")
    elif frames.shape[1:3] != (TARGET_HEIGHT, TARGET_WIDTH):
        resized_from = [int(frames.shape[2]), int(frames.shape[1])]
        frames = np.stack(
            [
                cv2.resize(f, (TARGET_WIDTH, TARGET_HEIGHT), interpolation=cv2.INTER_AREA)
                for f in frames
            ]
        )
        notes.append(f"candidate resized from {resized_from[0]}x{resized_from[1]}")
    reports: list[GateReport] = []
    tube: TubeInfo | None = None
    if any(g in gates_run for g in ("G2", "G2b", "G2c")):
        tube = declared_tube(inputs)
    for name in gates_run:
        if name == "G1":
            reports.append(gate_g1(frames, inputs))
        elif name == "G2" and tube is not None:
            reports.append(gate_g2(frames, tube))
        elif name == "G2b" and tube is not None:
            reports.append(gate_g2b(frames, tube))
        elif name == "G2c" and tube is not None:
            reports.append(gate_g2c(frames, tube))
        elif name == "G3":
            reports.append(gate_g3(frames, inputs, abstract))
        elif name == "G4":
            reports.append(gate_g4(frames, inputs, abstract))
    return GateResult(
        candidate=str(candidate),
        input_dir=str(input_dir),
        family=inputs.family,
        variant=inputs.variant,
        verdict=combine(reports),
        gates=reports,
        gates_run=gates_run,
        frame_count=int(len(frames)),
        size=[int(frames.shape[2]), int(frames.shape[1])],
        abstract=abstract,
        resized_from=resized_from,
        notes=notes,
    )


def gate_run_tree(
    run_root: Path,
    input_root: Path,
    gates: list[str] | None = None,
    families: list[str] | None = None,
    skip_existing: bool = False,
) -> dict[str, int]:
    """Judge every ``<run>/<fam>/<arm>/seed_<n>/candidate_15fps.mp4`` under ``run_root``.

    Writes ``gate_ccnf.json`` next to each candidate.  Seed dirs without a candidate are
    skipped, a gate exception is recorded as a REVIEW report rather than aborting the walk.

    Returns:
        Counts of ``judged``, ``skipped`` (no candidate / already gated) and ``errors``.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ccnf_postprocess import iter_seed_dirs  # noqa: PLC0415

    counts = {"judged": 0, "skipped": 0, "errors": 0}
    for seed_dir in iter_seed_dirs(run_root, families):
        candidate = seed_dir.path / "candidate_15fps.mp4"
        report = seed_dir.path / "gate_ccnf.json"
        if not candidate.is_file() or (skip_existing and report.is_file()):
            counts["skipped"] += 1
            continue
        input_dir = input_root / seed_dir.family
        try:
            result = gate_candidate(candidate, input_dir, gates=gates)
            payload = result.to_dict()
        except Exception as exc:  # noqa: BLE001 -- one bad clip must not stop the batch
            logger.exception("%s: gate failed", candidate)
            counts["errors"] += 1
            payload = {
                "candidate": str(candidate),
                "input_dir": str(input_dir),
                "family": seed_dir.family,
                "verdict": REVIEW,
                "gates": [],
                "gate_statuses": {},
                "error": f"{type(exc).__name__}: {exc}",
                "frozen_thresholds": dict(FROZEN_THRESHOLDS),
            }
        report.write_text(json.dumps(payload, indent=2))
        counts["judged"] += 1
        logger.info(
            "%s/%s/seed_%d -> %s %s",
            seed_dir.family,
            seed_dir.arm,
            seed_dir.seed,
            payload.get("verdict"),
            payload.get("gate_statuses"),
        )
    logger.info("run tree %s: %s", run_root, counts)
    return counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--candidate", type=Path, help="one clip to judge")
    parser.add_argument("--input-dir", type=Path, help="outputs/natural-alt/input/<fam>")
    parser.add_argument(
        "--run-root", type=Path, help="judge every candidate_15fps.mp4 under runs/<run>"
    )
    parser.add_argument("--input-root", type=Path, help="outputs/natural-alt/input (run mode)")
    parser.add_argument("--families", nargs="*", help="run mode: restrict to these families")
    parser.add_argument(
        "--skip-existing", action="store_true", help="run mode: keep existing gate_ccnf.json"
    )
    parser.add_argument(
        "--report", type=Path, help="write the JSON report here (default: next to the clip)"
    )
    parser.add_argument("--gates", help="comma-separated subset of G1,G2,G2b,G2c,G3,G4")
    parser.add_argument(
        "--abstract", action="store_true", help="the clip is the abstract twin (G3 palette + warp)"
    )
    args = parser.parse_args()
    single = args.candidate is not None or args.input_dir is not None
    batch = args.run_root is not None or args.input_root is not None
    if single == batch:
        parser.error("pass either --candidate + --input-dir or --run-root + --input-root")
    if single and (args.candidate is None or args.input_dir is None):
        parser.error("--candidate and --input-dir go together")
    if batch and (args.run_root is None or args.input_root is None):
        parser.error("--run-root and --input-root go together")
    return args


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    gates = [g.strip() for g in args.gates.split(",")] if args.gates else None
    if args.run_root is not None:
        counts = gate_run_tree(
            args.run_root,
            args.input_root,
            gates=gates,
            families=args.families,
            skip_existing=args.skip_existing,
        )
        return 0 if counts["errors"] == 0 else 1
    result = gate_candidate(args.candidate, args.input_dir, gates=gates, abstract=args.abstract)
    report = args.report or args.candidate.with_name("gate_ccnf.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result.to_dict(), indent=2))
    for gate in result.gates:
        logger.info("%s %s %s", gate.name, gate.status, gate.reason)
    logger.info("%s -> %s (%s)", args.candidate, result.verdict, report)
    return 0 if result.verdict == ACCEPT else 1


if __name__ == "__main__":
    raise SystemExit(main())
