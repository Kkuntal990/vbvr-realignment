#!/usr/bin/env python3
"""real-v2 gate machinery for ``gate_render.py`` (docs/real-v2/SPEC.md §4).

Everything a v2 plan needs beyond the v1 instrument lives here so that ``gate_render.py``
grows only at its integration seams and ``measure_model.py`` can share one implementation of
every declared-vs-measured quantity (SPEC §4.1: "one instrument for declared and measured"):

* the **footprint channel** — ``geometry.npz`` (schema ``bench500-geometry/v1``) read, written
  and rasterised the way the ID pass is (full resolution, then block-majority quarter cells);
* the **object descriptors** (``configs/bench500/objects/<key>.json``) and the view-class
  interpolation of their ``measured`` block;
* the **predicted occlusion** of every footprint by nearer OBB hulls (§3.6 of the gate design);
* the **embodiment** per-frame quantities ``cover`` / ``extent`` / ``inside``;
* the **asset provenance** check;
* the **round-trip prediction** (``gate_render.py --predict``) and the noise column that turns a
  pass sitting further from its prediction than the noise into ``unexpected_pass``.

The module depends on ``gate_render`` (colour science, ``IdPass``, block downsampling);
``gate_render`` imports this module lazily, inside the functions that gate a v2 plan, so the v1
path never touches it.

``geometry.npz`` layout (the contract the engine writes; ``save_geometry`` is the reference
writer): ``schema`` (``bench500-geometry/v1``), ``pass_index (P,)``, ``shape [H, W]`` (render
pixels), ``frames (T,)`` (clip frame indices, like ``idpass.npz``), ``obb_base (T, P, 4, 2)`` and
``obb_top (T, P, 4, 2)`` float32 pixel corners (NaN where the pass is absent), ``anchor_depth
(T, P)`` float32 camera distance of the base anchor (NaN absent), and the two ragged polygon
sets ``footprint_xy (N, 2)`` + ``footprint_ptr (T, P, 2)`` (``[start, end)`` rows into the xy
table; ``start == end`` means no footprint on that frame) and ``shadow_xy`` + ``shadow_ptr``.
A fixed-vertex alternative ``footprint_poly (T, P, V, 2)`` / ``shadow_poly (T, P, V, 2)`` padded
with NaN rows is accepted too. All coordinates are index-convention render pixels.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_render as gr  # noqa: E402

logger = logging.getLogger(__name__)

GEOMETRY_SCHEMA = "bench500-geometry/v1"
OBJECT_SCHEMA = "bench500-object/v1"
PLAN_SCHEMA_V2 = "bench500-plan/v2"
PROC_PREFIX = "proc:"
MODEL_PREFIX = "model:"
V2_PLAN_KEYS = ("environment", "surface_class", "surface_fallback", "scale")
DEFAULT_OBJECTS_DIR = gr.REPO_ROOT / "configs" / "bench500" / "objects"
DEFAULT_ASSETS_ROOT = Path("/outputs/bench500-blender/assets")

# D16: the body visibility test applies to every solid at least this tall relative to its
# footprint's short side, ``proc:`` or ``model:`` -- the wrong-sign shadow failure is physics,
# not asset type. Flat items and decals keep the v1 ring / thin-mark tests.
# v3 lowers it 0.25 -> 0.15 (GATE-ADAPTATION §3.2.4): a low tile, coaster, card or domino lying
# on its face is still a BODY with a cast shadow, and the ring test -- whose 12 px ring at a
# 3 px gap swallows contact AO and the shadow -- reads it as invisible for a reason that has
# nothing to do with whether a person can see it.
BODY_HEIGHT_FRACTION = 0.15
BODY_SUPPORT_GROW_CELLS = 1
# embodiment (§4.1): declared values come from measure_model.py's run of the same code
EMBODIMENT_COVER_MARGIN = 0.10
EMBODIMENT_COVER_FLOOR = 0.60
EMBODIMENT_EXTENT_RANGE = (0.80, 1.25)
EMBODIMENT_OUTSIDE_MAX = 0.05
EMBODIMENT_HULL_GROW_CELLS = 2
EMBODIMENT_MIN_OK_FRAC = 1.0 - gr.PARTIAL_BAD_MAX_FRAC  # > 2 % of frames missing is a FAIL
PREDICTED_VISIBLE_MIN = 0.5
# presence, object read: the object mask must hold this many full-resolution pixels inside
# footprint ∪ OBB hull on every frame the geometry predicts visible
MODEL_PRESENCE_MIN_PX = gr.PRESENCE_MIN_AREA_PX
# colour, material channel
COLOURABLE_SHARE_FRACTION = 0.5
MATERIAL_ERODE_CELLS = 1
# asset provenance
ALLOWED_LICENCES = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0"})
ATTRIBUTION_LICENCES = frozenset({"CC-BY-4.0", "CC-BY-3.0"})
VIEW_CLASSES = (0.0, 12.0, 30.0)
# The compile-time contrast bars (§4.2 blocked_contrast); recorded with every prediction.
CONTRAST_PREDICT_DELTA_L = 20.0
CONTRAST_PREDICT_DE00 = 40.0
# Noise a correct build must beat (SPEC §4.1, the "noise column"). A measured PASS further from
# its prediction than this passed for a reason the plan did not design: ``unexpected_pass``.
NOISE_PLACEMENT_PX = 2.8  # a quarter cell
NOISE_EMBODIMENT = 0.05
NOISE_HUE_DEG = 4.0  # HDRI tint after white balance
NOISE_VISIBILITY_L = 10.0  # shading across a body; the median rule absorbs it
NOISE_STABILITY = 0.003  # recorded, not flagged: production sensor grain is unseeded
UNEXPECTED_PASS = "unexpected_pass"

SOLID_V1_ARCHETYPES = frozenset(
    {
        "extruded_slab",
        "ball",
        "stone_puck",
        "coin_token",
        "peg",
        "block",
        "prism",
        "ring_hoop",
        "rope_line",
        "rod_rail",
        "wall_strip",
        "glass_block",
    }
)
V1_KIND_BY_ARCHETYPE = {
    "tile": "flat_item",
    "decal_paint": "mark",
    "decal_print": "mark",
    "emissive_light": "light",
    "beam": "light",
    "liquid_fill": "fluid",
    "groove": "structure",
    "foliage": "structure",
}
SILHOUETTE_SKIP_NOTE = "real model: embodiment carries shape"
GEOMETRY_MISSING = "geometry.npz missing"


# --------------------------------------------------------------------------------------------
# plan and binding classification
# --------------------------------------------------------------------------------------------


def archetype_build(archetype: Any) -> tuple[str, str]:
    """Split a plan archetype into its build kind and name.

    Args:
        archetype: ``proc:<key>``, ``model:<asset_id>`` or a v1 primitive name.

    Returns:
        ``("model", asset_id)``, ``("proc", key)`` or ``("v1", archetype)``.
    """
    a = str(archetype or "")
    if a.startswith(MODEL_PREFIX):
        return "model", a[len(MODEL_PREFIX) :]
    if a.startswith(PROC_PREFIX):
        return "proc", a[len(PROC_PREFIX) :]
    return "v1", a


def plan_is_v2(plan: Any) -> bool:
    """Whether a plan came through the v2 compile path (SPEC §7: new plan keys).

    A v1 plan is gated byte-for-byte by the v1 instrument, so this must be false for every
    plan the v1 compiler writes: v2 is declared by the schema, by any of the v2 top-level keys,
    or by a ``proc:``/``model:`` archetype or an explicit ``kind`` on a binding.
    """
    if not isinstance(plan, dict):
        return False
    if str(plan.get("schema", "")) == PLAN_SCHEMA_V2:
        return True
    if any(k in plan for k in V2_PLAN_KEYS):
        return True
    for b in plan.get("bindings") or []:
        if not isinstance(b, dict):
            continue
        if "kind" in b or archetype_build(b.get("archetype"))[0] != "v1":
            return True
    return False


def binding_kind(binding: dict[str, Any]) -> str:
    """Object kind of a binding: its explicit ``kind`` else the v1 archetype's class."""
    kind = binding.get("kind")
    if kind:
        return str(kind)
    build, name = archetype_build(binding.get("archetype"))
    if build != "v1":
        return "solid"
    return V1_KIND_BY_ARCHETYPE.get(name, "solid" if name in SOLID_V1_ARCHETYPES else "mark")


def body_test_applies(binding: dict[str, Any], footprint_world: float) -> bool:
    """D16: a solid whose world height is at least ``BODY_HEIGHT_FRACTION`` of its footprint."""
    if binding_kind(binding) != "solid":
        return False
    height = float(binding.get("height_world", 0.0) or 0.0)
    return footprint_world > 0 and height >= BODY_HEIGHT_FRACTION * footprint_world


# --------------------------------------------------------------------------------------------
# geometry channel
# --------------------------------------------------------------------------------------------


@dataclass
class Geometry:
    """Per-frame, per-pass footprint / OBB / shadow geometry written by the engine."""

    pass_index: np.ndarray
    frames: int
    height: int
    width: int
    obb_base: np.ndarray
    obb_top: np.ndarray
    anchor_depth: np.ndarray
    footprint: list[list[np.ndarray | None]]
    shadow: list[list[np.ndarray | None]]
    _col: dict[int, int] = field(default_factory=dict)

    def column(self, pass_index: int) -> int | None:
        """Column of a pass index, or None when the engine wrote no geometry for it."""
        if not self._col:
            self._col = {int(p): i for i, p in enumerate(self.pass_index.tolist())}
        return self._col.get(int(pass_index))

    def footprint_poly(self, f: int, col: int) -> np.ndarray | None:
        """Footprint polygon ``(N, 2)`` at frame ``f`` or None."""
        if not 0 <= f < self.frames:
            return None
        return self.footprint[f][col]

    def shadow_poly(self, f: int, col: int) -> np.ndarray | None:
        """Shadow polygon ``(N, 2)`` at frame ``f`` or None."""
        if not 0 <= f < self.frames:
            return None
        return self.shadow[f][col]

    def hull(self, f: int, col: int) -> np.ndarray | None:
        """Convex hull of the base and top OBB corners at frame ``f``, or None."""
        if not 0 <= f < self.frames:
            return None
        pts = np.concatenate([self.obb_base[f, col], self.obb_top[f, col]], axis=0)
        pts = pts[np.isfinite(pts).all(axis=1)]
        if len(pts) < 3:
            return None
        return cv2.convexHull(pts.astype(np.float32)).reshape(-1, 2).astype(np.float64)

    def present(self, col: int) -> np.ndarray:
        """Frames on which the pass has a footprint."""
        return np.array([self.footprint[f][col] is not None for f in range(self.frames)])

    def to_arrays(self) -> dict[str, np.ndarray]:
        """The ragged ``xy``/``ptr`` layout ``save_geometry`` writes."""
        out: dict[str, np.ndarray] = {
            "schema": np.array(GEOMETRY_SCHEMA),
            "pass_index": self.pass_index.astype(np.int32),
            "shape": np.array([self.height, self.width], dtype=np.int32),
            "frames": np.arange(self.frames, dtype=np.int32),
            "obb_base": self.obb_base.astype(np.float32),
            "obb_top": self.obb_top.astype(np.float32),
            "anchor_depth": self.anchor_depth.astype(np.float32),
        }
        for name, polys in (("footprint", self.footprint), ("shadow", self.shadow)):
            xy: list[np.ndarray] = []
            ptr = np.zeros((self.frames, len(self.pass_index), 2), dtype=np.int64)
            n = 0
            for f in range(self.frames):
                for p in range(len(self.pass_index)):
                    poly = polys[f][p]
                    ptr[f, p] = [n, n]
                    if poly is not None and len(poly) >= 3:
                        xy.append(np.asarray(poly, dtype=np.float32).reshape(-1, 2))
                        n += len(xy[-1])
                        ptr[f, p, 1] = n
            out[f"{name}_xy"] = (
                np.concatenate(xy, axis=0) if xy else np.zeros((0, 2), dtype=np.float32)
            )
            out[f"{name}_ptr"] = ptr
        return out


def empty_geometry(pass_index: Sequence[int], frames: int, height: int, width: int) -> Geometry:
    """A geometry record with every pass absent on every frame."""
    p = len(pass_index)
    return Geometry(
        np.asarray(pass_index, dtype=np.int64),
        frames,
        height,
        width,
        np.full((frames, p, 4, 2), np.nan),
        np.full((frames, p, 4, 2), np.nan),
        np.full((frames, p), np.nan),
        [[None] * p for _ in range(frames)],
        [[None] * p for _ in range(frames)],
    )


def save_geometry(path: Path, geometry: Geometry) -> None:
    """Write ``geometry.npz`` in the ragged layout (the reference writer for the engine)."""
    np.savez_compressed(path, **geometry.to_arrays())


def _ragged(
    z: Any, name: str, frames: int, p: int, rows: np.ndarray | None
) -> list[list[np.ndarray | None]]:
    out: list[list[np.ndarray | None]] = [[None] * p for _ in range(frames)]
    keys = set(z.files)
    if f"{name}_xy" in keys and f"{name}_ptr" in keys:
        xy = z[f"{name}_xy"].astype(np.float64).reshape(-1, 2)
        ptr = z[f"{name}_ptr"].astype(np.int64)
        for i in range(ptr.shape[0]):
            f = int(rows[i]) if rows is not None else i
            if not 0 <= f < frames:
                continue
            for c in range(p):
                a, b = int(ptr[i, c, 0]), int(ptr[i, c, 1])
                if b - a >= 3:
                    out[f][c] = xy[a:b]
    elif f"{name}_poly" in keys:
        arr = z[f"{name}_poly"].astype(np.float64)
        for i in range(arr.shape[0]):
            f = int(rows[i]) if rows is not None else i
            if not 0 <= f < frames:
                continue
            for c in range(p):
                poly = arr[i, c]
                poly = poly[np.isfinite(poly).all(axis=1)]
                if len(poly) >= 3:
                    out[f][c] = poly
    return out


def load_geometry(path: Path) -> Geometry:
    """Load ``geometry.npz`` (either polygon layout; see the module docstring).

    Args:
        path: Path to ``geometry.npz``.

    Returns:
        The geometry.

    Raises:
        GateInputError: On a schema mismatch or a missing required array.
    """
    with np.load(path) as z:
        keys = set(z.files)
        schema = str(z["schema"]) if "schema" in keys else GEOMETRY_SCHEMA
        if schema != GEOMETRY_SCHEMA:
            raise gr.GateInputError(f"{path}: schema {schema!r} is not {GEOMETRY_SCHEMA}")
        for need in ("pass_index", "obb_base", "obb_top", "anchor_depth"):
            if need not in keys:
                raise gr.GateInputError(f"{path} lacks {need}")
        pass_index = z["pass_index"].astype(np.int64).reshape(-1)
        p = len(pass_index)
        if "shape" in keys:
            height, width = (int(x) for x in z["shape"].reshape(-1)[:2])
        else:
            height, width = int(z["height"]), int(z["width"])
        rows = z["frames"].astype(np.int64).reshape(-1) if "frames" in keys else None
        base = z["obb_base"].astype(np.float64).reshape(-1, p, 4, 2)
        top = z["obb_top"].astype(np.float64).reshape(-1, p, 4, 2)
        depth = z["anchor_depth"].astype(np.float64).reshape(-1, p)
        if rows is not None and not np.array_equal(rows, np.arange(len(rows))):
            frames = int(rows.max()) + 1

            def spread(arr: np.ndarray) -> np.ndarray:
                out = np.full((frames,) + arr.shape[1:], np.nan)
                out[rows] = arr
                return out

            base, top, depth = spread(base), spread(top), spread(depth)
        else:
            frames = base.shape[0]
            rows = None
        footprint = _ragged(z, "footprint", frames, p, rows)
        shadow = _ragged(z, "shadow", frames, p, rows)
    return Geometry(pass_index, frames, height, width, base, top, depth, footprint, shadow)


def raster_full(poly: np.ndarray | None, width: int, height: int) -> np.ndarray:
    """Fill a pixel polygon at full resolution (boolean ``(H, W)``)."""
    canvas = np.zeros((height, width), dtype=np.uint8)
    if poly is not None and len(poly) >= 3:
        pts = np.round(np.asarray(poly, dtype=np.float64)).astype(np.int32).reshape(-1, 1, 2)
        cv2.fillPoly(canvas, [pts], 1)
    return canvas.astype(bool)


def raster_quarter(
    poly: np.ndarray | None, width: int, height: int, hq: int, wq: int
) -> np.ndarray:
    """Fill a pixel polygon the way the ID pass is made: full resolution, then block majority.

    ``warp_state_quarter`` documents why the order matters (an edge falling mid-cell loses a
    whole cell when the shape is quantised before it is placed); the footprint channel follows
    the same order so a footprint and the object mask over it agree cell for cell.
    """
    full = raster_full(poly, width, height)
    return (gr.block_downsample(full) >= 0.5)[:hq, :wq]


def footprint_idpass(geometry: Geometry, col: int, pass_index: int) -> gr.IdPass:
    """An ``IdPass`` of one pass's rasterised footprint polygons (the footprint channel).

    Built from the full-resolution raster (count, centroid, bbox) and its block-majority
    quarter mask, exactly as the engine summarises the object-index pass, so every v1
    placement rule (speck, stroke, partial, unmeasurable) runs unchanged on it.

    Args:
        geometry: Loaded geometry.
        col: Geometry column of the pass.
        pass_index: Its pass index (the single column of the returned pass).

    Returns:
        The footprint pass (one column).
    """
    h, w = geometry.height, geometry.width
    hq, wq = math.ceil(h / gr.QUARTER), math.ceil(w / gr.QUARTER)
    t = geometry.frames
    count = np.zeros((t, 1), dtype=np.int64)
    cent = np.full((t, 1, 2), np.nan)
    bbox = np.full((t, 1, 4), -1, dtype=np.int64)
    packed = np.zeros((t, 1, hq, math.ceil(wq / 8)), dtype=np.uint8)
    for f in range(t):
        poly = geometry.footprint_poly(f, col)
        if poly is None:
            continue
        full = raster_full(poly, w, h)
        ys, xs = np.nonzero(full)
        if len(xs) == 0:
            continue
        count[f, 0] = len(xs)
        cent[f, 0] = [xs.mean(), ys.mean()]
        bbox[f, 0] = [xs.min(), ys.min(), xs.max(), ys.max()]
        packed[f, 0] = np.packbits((gr.block_downsample(full) >= 0.5)[:hq, :wq], axis=-1)
    return gr.IdPass(
        np.array([int(pass_index)], dtype=np.int64), count, cent, bbox, h, w, hq, wq, packed
    )


# --------------------------------------------------------------------------------------------
# object descriptors
# --------------------------------------------------------------------------------------------


@dataclass
class Descriptors:
    """Object descriptors loaded from ``configs/bench500/objects``."""

    by_key: dict[str, dict[str, Any]]
    by_asset: dict[str, dict[str, Any]]
    directory: Path | None
    errors: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Provenance summary for a gate record."""
        return {
            "directory": str(self.directory) if self.directory else None,
            "objects": sorted(self.by_key),
            "errors": self.errors,
        }


def load_descriptors(objects_dir: Path | None) -> Descriptors:
    """Load every ``bench500-object/v1`` descriptor in a directory (missing dir = none).

    Args:
        objects_dir: Directory of ``<key>.json`` files.

    Returns:
        The descriptors, indexed by key and by model ``asset_id``.
    """
    out = Descriptors({}, {}, objects_dir, [])
    if objects_dir is None or not objects_dir.is_dir():
        return out
    for path in sorted(objects_dir.glob("*.json")):
        try:
            desc = json.loads(path.read_text())
        except (OSError, ValueError) as exc:
            out.errors.append(f"{path.name}: {exc}")
            continue
        if not isinstance(desc, dict) or desc.get("schema") != OBJECT_SCHEMA:
            out.errors.append(f"{path.name}: schema {desc.get('schema')!r}")
            continue
        key = str(desc.get("key") or path.stem)
        out.by_key[key] = desc
        build = desc.get("build") or {}
        if build.get("kind") == "model" and build.get("asset_id"):
            out.by_asset[str(build["asset_id"])] = desc
    return out


def descriptor_for(binding: dict[str, Any], descriptors: Descriptors) -> dict[str, Any] | None:
    """The descriptor a binding is built from: by ``object`` key, then by archetype name."""
    obj = binding.get("object")
    if obj and obj in descriptors.by_key:
        return descriptors.by_key[str(obj)]
    build, name = archetype_build(binding.get("archetype"))
    if build == "proc":
        return descriptors.by_key.get(name)
    if build == "model":
        return descriptors.by_asset.get(name) or descriptors.by_key.get(name)
    return None


def declared_view(desc: dict[str, Any] | None, tilt_deg: float) -> dict[str, Any] | None:
    """Declared ``cover`` / ``ratio`` / ``colourable`` at a camera tilt.

    The descriptor measures three view classes (0, 12 and 30 degrees, keys of
    ``measured.view_class``); values are interpolated linearly in tilt between the two
    neighbouring classes and clamped outside the measured range.

    Args:
        desc: Object descriptor or None.
        tilt_deg: Plan camera tilt off the plane normal.

    Returns:
        ``{"cover", "ratio", "colourable", "view_class", "tilt_deg", "gate_version"}`` or
        None when the descriptor carries no measured view classes.
    """
    measured = ((desc or {}).get("measured") or {}).get("view_class") or {}
    classes: list[tuple[float, dict[str, Any]]] = []
    for key, vals in measured.items():
        try:
            classes.append((float(key), dict(vals)))
        except (TypeError, ValueError):
            continue
    if not classes:
        return None
    classes.sort(key=lambda kv: kv[0])
    t = float(tilt_deg)
    lo = classes[0]
    hi = classes[-1]
    for i in range(len(classes) - 1):
        if classes[i][0] <= t <= classes[i + 1][0]:
            lo, hi = classes[i], classes[i + 1]
            break
    span = hi[0] - lo[0]
    w = 0.0 if span <= 0 else min(1.0, max(0.0, (t - lo[0]) / span))
    out: dict[str, Any] = {}
    for name in ("cover", "ratio", "colourable"):
        a, b = lo[1].get(name), hi[1].get(name)
        if a is None or b is None:
            out[name] = a if b is None else b
        else:
            out[name] = round((1.0 - w) * float(a) + w * float(b), 4)
    nearest = min(classes, key=lambda kv: abs(kv[0] - t))[0]
    out.update(
        view_class=int(nearest) if float(nearest).is_integer() else nearest,
        tilt_deg=round(t, 3),
        gate_version=((desc or {}).get("measured") or {}).get("gate_version"),
    )
    return out


def embodiment_bars(declared: dict[str, Any] | None) -> dict[str, float] | None:
    """The embodiment bars a declared view implies (SPEC §4.1, v3 overhang per §2.5.3).

    ``declared["overhang_frac"]`` (from ``descriptor.footprint[<view>].overhang_frac``) is the
    share of the body's own mask that legitimately leaves its footprint -- a handle, a spout, a
    moulding. ``BUILDER-BRIEF.md`` used to forbid exactly that ("model it within the footprint
    or choose another object"), which is a constraint making the scene less recognisable, so the
    constraint changes (GATE-ADAPTATION §2.5.3).

    It does NOT widen ``extent``: that band is already around the descriptor's own MEASURED
    ratio, so an honest 1.18 reads 1.18 and passes. It widens ``outside_max``, which is the bar
    on precisely the quantity ``overhang_frac`` names. The bar is conservative -- ``outside`` is
    measured against the OBB hull, which contains the footprint -- so a declared overhang can
    never excuse more than it claims, and an UNDECLARED one still fails at 0.05.
    """
    if not declared or declared.get("cover") is None or declared.get("ratio") is None:
        return None
    cover = float(declared["cover"])
    ratio = float(declared["ratio"])
    overhang = max(0.0, float(declared.get("overhang_frac") or 0.0))
    return {
        "cover_min": round(max(EMBODIMENT_COVER_FLOOR, cover - EMBODIMENT_COVER_MARGIN), 4),
        "extent_lo": round(EMBODIMENT_EXTENT_RANGE[0] * ratio, 4),
        "extent_hi": round(EMBODIMENT_EXTENT_RANGE[1] * ratio, 4),
        "outside_max": round(EMBODIMENT_OUTSIDE_MAX + overhang, 4),
        "overhang_frac": round(overhang, 4),
    }


# --------------------------------------------------------------------------------------------
# predicted occlusion
# --------------------------------------------------------------------------------------------


@dataclass
class Visibility:
    """Predicted visibility of every pass (keyed by pass index), from OBB hulls and state cover."""

    visible: dict[int, np.ndarray]
    hidden_cells: dict[tuple[int, int], np.ndarray]
    source: str

    def frames_visible(self, pass_index: int, present: np.ndarray | None = None) -> int | None:
        """Number of (present) frames predicted at least half visible; None without a prediction."""
        v = self.visible.get(int(pass_index))
        if v is None:
            return None if present is None else int(np.asarray(present, dtype=bool).sum())
        ok = v >= PREDICTED_VISIBLE_MIN
        if present is not None:
            n = min(len(ok), len(present))
            ok = ok[:n] & np.asarray(present[:n], dtype=bool)
        return int(ok.sum())

    def is_visible(self, pass_index: int, f: int) -> bool:
        """Whether frame ``f`` is predicted at least half visible (True without a prediction)."""
        v = self.visible.get(int(pass_index))
        if v is None or f >= len(v):
            return True
        return bool(v[f] >= PREDICTED_VISIBLE_MIN)

    def hidden(self, pass_index: int, f: int) -> np.ndarray | None:
        """Quarter cells of the footprint predicted occluded at frame ``f`` (None = none)."""
        return self.hidden_cells.get((f, int(pass_index)))


def predict_visibility(
    geometry: Geometry,
    cols: Sequence[int],
    hq: int,
    wq: int,
    extra_cover: Callable[[int, int], np.ndarray | None] | None = None,
) -> Visibility:
    """Predict per-frame visibility of each pass's footprint (gate design §3.6).

    ``hidden(f)`` is the share of the footprint's quarter cells covered by the projected OBB
    hulls of passes whose base anchor is nearer the camera (smaller ``anchor_depth``), united
    with whatever ``extra_cover`` reports (the v1 state occlusion, warped into render cells).
    ``visible = 1 - hidden``. Computed from transforms only, never from pixels.

    Args:
        geometry: Loaded geometry.
        cols: Geometry columns to predict for.
        hq: Quarter-resolution height.
        wq: Quarter-resolution width.
        extra_cover: ``(frame, col) -> quarter mask`` of additional cover, or None.

    Returns:
        Per-column visibility and the hidden-cell masks used to build ``F_vis``.
    """
    w, h = geometry.width, geometry.height
    hull_cache: dict[tuple[int, int], np.ndarray | None] = {}

    def hull_q(f: int, c: int) -> np.ndarray | None:
        key = (f, c)
        if key not in hull_cache:
            hull = geometry.hull(f, c)
            hull_cache[key] = None if hull is None else raster_quarter(hull, w, h, hq, wq)
        return hull_cache[key]

    visible: dict[int, np.ndarray] = {}
    hidden_cells: dict[tuple[int, int], np.ndarray] = {}
    all_cols = list(range(len(geometry.pass_index)))
    for c in cols:
        pid = int(geometry.pass_index[c])
        vis = np.ones(geometry.frames)
        for f in range(geometry.frames):
            fp = geometry.footprint_poly(f, c)
            if fp is None:
                continue
            fp_q = raster_quarter(fp, w, h, hq, wq)
            if not fp_q.any():
                continue
            cover = np.zeros_like(fp_q)
            depth_c = geometry.anchor_depth[f, c]
            for o in all_cols:
                if o == c:
                    continue
                depth_o = geometry.anchor_depth[f, o]
                if not (np.isfinite(depth_o) and np.isfinite(depth_c) and depth_o < depth_c):
                    continue
                hq_mask = hull_q(f, o)
                if hq_mask is not None:
                    cover |= hq_mask
            if extra_cover is not None:
                extra = extra_cover(f, c)
                if extra is not None:
                    cover |= extra
            hidden = cover & fp_q
            if hidden.any():
                hidden_cells[(f, pid)] = hidden
            vis[f] = 1.0 - float(hidden.sum()) / float(fp_q.sum())
        visible[pid] = vis
    return Visibility(visible, hidden_cells, "geometry")


def plan_visibility(plan: dict[str, Any], layer_pids: dict[str, int], frames: int) -> Visibility:
    """Visibility from the plan's compile-time ``occlusion.predicted_visible`` (no geometry)."""
    pred = (plan.get("occlusion") or {}).get("predicted_visible") or {}
    visible: dict[int, np.ndarray] = {}
    for lid, pid in layer_pids.items():
        vals = pred.get(lid)
        if not isinstance(vals, (list, tuple)) or not vals:
            continue
        arr = np.ones(frames)
        n = min(frames, len(vals))
        arr[:n] = np.asarray(vals[:n], dtype=np.float64)
        visible[int(pid)] = arr
    return Visibility(visible, {}, "plan" if visible else "none")


# --------------------------------------------------------------------------------------------
# embodiment
# --------------------------------------------------------------------------------------------


def grow_cells(mask: np.ndarray, cells: int) -> np.ndarray:
    """Dilate a quarter-resolution mask by ``cells`` (elliptical kernel)."""
    if cells <= 0 or not mask.any():
        return mask.astype(bool)
    return cv2.dilate(mask.astype(np.uint8), gr._kernel(cells)).astype(bool)


def embodiment_frame(
    object_q: np.ndarray,
    footprint_q: np.ndarray,
    hull_q: np.ndarray | None,
    hidden_q: np.ndarray | None = None,
) -> dict[str, float] | None:
    """Per-frame embodiment quantities of an object mask against its footprint.

    ``cover = |M ∩ F_vis| / |F_vis|`` (footprint cells not predicted occluded), ``extent =
    |M| / |F|``, ``outside = |M \\ hull(obb grown 2 cells)| / |M|``. This is the one function
    ``measure_model.py`` calls to declare ``cover``/``ratio`` per view class, so a correct
    build reproduces its descriptor to within rasterisation noise.

    Args:
        object_q: Quarter-resolution object mask ``M``.
        footprint_q: Quarter-resolution rasterised footprint ``F``.
        hull_q: Quarter-resolution rasterised OBB hull (None = no inside read).
        hidden_q: Footprint cells predicted occluded (None = all visible).

    Returns:
        ``{"cover", "extent", "outside", "footprint_cells", "visible_cells", "object_cells"}``,
        or None when the footprint has no visible cell.
    """
    m = np.asarray(object_q, dtype=bool)
    fp = np.asarray(footprint_q, dtype=bool)
    fvis = fp if hidden_q is None else (fp & ~np.asarray(hidden_q, dtype=bool))
    n_fp, n_vis, n_m = int(fp.sum()), int(fvis.sum()), int(m.sum())
    if n_fp == 0 or n_vis == 0:
        return None
    cover = float((m & fvis).sum()) / n_vis
    extent = float(n_m) / n_fp
    if hull_q is None or n_m == 0:
        outside = 0.0 if n_m == 0 else float("nan")
    else:
        grown = grow_cells(np.asarray(hull_q, dtype=bool), EMBODIMENT_HULL_GROW_CELLS)
        outside = float((m & ~grown).sum()) / n_m
    return {
        "cover": cover,
        "extent": extent,
        "outside": outside,
        "footprint_cells": n_fp,
        "visible_cells": n_vis,
        "object_cells": n_m,
    }


def embodiment_verdict(stats: Sequence[dict[str, float]], bars: dict[str, float]) -> dict[str, Any]:
    """Collapse per-frame embodiment quantities into a layer verdict.

    A frame misses when any of the three quantities is outside its bar; the layer fails when
    more than ``PARTIAL_BAD_MAX_FRAC`` of its measured frames miss (SPEC §4.1). ``value`` is
    the share of frames that hold all three, so ``aggregate(">=")`` and the selection margin
    read it like ``presence``.

    Args:
        stats: Output of ``embodiment_frame`` per measured frame.
        bars: Output of ``embodiment_bars``.

    Returns:
        ``{"status", "value", "threshold", ...detail}``.
    """
    if not stats:
        return {"status": "SKIP", "value": None, "threshold": EMBODIMENT_MIN_OK_FRAC}
    cover = np.array([s["cover"] for s in stats])
    extent = np.array([s["extent"] for s in stats])
    outside = np.array([s["outside"] for s in stats])
    ok_cover = cover >= bars["cover_min"]
    ok_extent = (extent >= bars["extent_lo"]) & (extent <= bars["extent_hi"])
    ok_inside = ~(outside > bars["outside_max"])  # NaN (no hull) never fails the inside read
    ok = ok_cover & ok_extent & ok_inside
    frac = float(ok.mean())
    fails = []
    if not ok_cover.all():
        fails.append("cover")
    if not ok_extent.all():
        fails.append("extent")
    if not ok_inside.all():
        fails.append("inside")
    return {
        "status": "PASS" if frac >= EMBODIMENT_MIN_OK_FRAC else "FAIL",
        "value": gr._round(frac),
        "threshold": EMBODIMENT_MIN_OK_FRAC,
        "frames": int(len(stats)),
        "bad_frames": int((~ok).sum()),
        "reads_failed": fails,
        "cover": {
            "median": gr._round(float(np.median(cover))),
            "min": gr._round(float(cover.min())),
            "min_allowed": bars["cover_min"],
        },
        "extent": {
            "median": gr._round(float(np.median(extent))),
            "min": gr._round(float(extent.min())),
            "max": gr._round(float(extent.max())),
            "allowed": [bars["extent_lo"], bars["extent_hi"]],
        },
        "inside": {
            "median_outside": gr._round(float(np.nanmedian(outside)))
            if np.isfinite(outside).any()
            else None,
            "max_outside": gr._round(float(np.nanmax(outside)))
            if np.isfinite(outside).any()
            else None,
            "max_allowed": bars["outside_max"],
        },
    }


# --------------------------------------------------------------------------------------------
# asset provenance
# --------------------------------------------------------------------------------------------


def model_entry_for(
    render: dict[str, Any] | None, binding: dict[str, Any], asset_id: str
) -> dict[str, Any] | None:
    """The ``render.json.models[]`` entry of a model binding (by layer, pass index, asset)."""
    for entry in (render or {}).get("models") or []:
        if not isinstance(entry, dict):
            continue
        if entry.get("layer") and entry.get("layer") == binding.get("layer"):
            return entry
        if entry.get("pass_index") and entry.get("pass_index") == binding.get("pass_index"):
            return entry
    for entry in (render or {}).get("models") or []:
        if isinstance(entry, dict) and str(entry.get("asset_id")) == asset_id:
            return entry
    return None


def provenance_check(
    desc: dict[str, Any] | None,
    model: dict[str, Any] | None,
    assets_root: Path | None,
    gate_version: str,
) -> dict[str, Any]:
    """The asset_provenance checks of one model binding (SPEC §4.1), all mechanical.

    Args:
        desc: Object descriptor (None = FAIL).
        model: ``render.json.models[]`` entry (None = FAIL).
        assets_root: Root the descriptor's ``build.blend`` resolves under.
        gate_version: The current instrument version the descriptor must have been measured
            under.

    Returns:
        ``{"ok", "checks": {name: bool}, "notes": [...], "licence", "sha256"}``.
    """
    checks: dict[str, bool] = {}
    notes: list[str] = []
    prov = (desc or {}).get("provenance") or {}
    licence = (model or {}).get("licence", prov.get("licence"))
    checks["descriptor"] = desc is not None
    checks["render_entry"] = model is not None
    if desc is None:
        notes.append("descriptor missing")
    if model is None:
        notes.append("render.json.models[] entry missing")
    checks["licence"] = licence in ALLOWED_LICENCES
    if not checks["licence"]:
        notes.append(f"licence {licence!r} not in {sorted(ALLOWED_LICENCES)}")
    desc_sha = prov.get("sha256")
    render_sha = (model or {}).get("sha256", (model or {}).get("asset_sha256"))
    checks["sha256_render"] = bool(desc_sha) and desc_sha == render_sha
    if not checks["sha256_render"]:
        notes.append("sha256 of descriptor and render.json differ or are missing")
    blend = ((desc or {}).get("build") or {}).get("blend")
    file_sha = None
    if blend:
        path = Path(str(blend))
        if not path.is_absolute() and assets_root is not None:
            path = assets_root / path
        if path.exists():
            file_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            notes.append(f"asset file unreadable: {path}")
    else:
        notes.append("descriptor build.blend missing")
    checks["sha256_file"] = bool(desc_sha) and file_sha == desc_sha
    attribution = (model or {}).get("attribution", prov.get("attribution"))
    checks["attribution"] = licence not in ATTRIBUTION_LICENCES or bool(
        attribution and str(attribution).strip()
    )
    if not checks["attribution"]:
        notes.append("CC-BY asset without attribution")
    checks["not_generated"] = desc is not None and prov.get("generated") is False
    if desc is not None and not checks["not_generated"]:
        notes.append("descriptor provenance.generated is not false")
    measured_version = ((desc or {}).get("measured") or {}).get("gate_version")
    checks["gate_version"] = measured_version == gate_version
    if not checks["gate_version"]:
        notes.append(f"descriptor measured under {measured_version!r}, gate is {gate_version!r}")
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "notes": notes,
        "licence": licence,
        "sha256": desc_sha,
        "file_sha256": file_sha,
    }


# --------------------------------------------------------------------------------------------
# material channel and DiffCol
# --------------------------------------------------------------------------------------------


def material_mask_q(matpass: gr.IdPass | None, f: int, pass_index: int) -> np.ndarray | None:
    """Quarter mask of the colourable materials of a pass at frame ``f`` (None without a pass)."""
    if matpass is None:
        return None
    col = matpass.column(pass_index)
    if col is None or f >= matpass.frames:
        return None
    return matpass.mask(f, col)


DIFFCOL_SCHEMA = "bench500-diffcol/v1"


@dataclass
class DiffCol:
    """The albedo AOV of one render: sRGB uint8, one image per sampled clip frame."""

    frames: np.ndarray
    rgb: np.ndarray  # (N, hq, wq, 3) uint8, sRGB
    downsample: int
    width: int
    height: int
    _at: dict[int, int] = field(default_factory=dict)

    def frame(self, f: int) -> np.ndarray | None:
        """Full-resolution BGR float image of clip frame ``f``, or None when not sampled."""
        if not self._at:
            self._at = {int(v): i for i, v in enumerate(self.frames.tolist())}
        i = self._at.get(int(f))
        if i is None:
            return None
        rgb = self.rgb[i]
        if self.downsample > 1:
            rgb = np.repeat(np.repeat(rgb, self.downsample, axis=0), self.downsample, axis=1)
        return rgb[: self.height, : self.width, ::-1].astype(np.float64)


def load_diffcol(path: Path) -> DiffCol | None:
    """Load ``diffcol.npz`` (the engine's albedo AOV), or None when it is absent or foreign."""
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as z:
        if str(z["schema"]) != DIFFCOL_SCHEMA:
            logger.warning("%s: unknown diffcol schema %s", path, z["schema"])
            return None
        return DiffCol(
            frames=np.asarray(z["frames"], dtype=np.int64),
            rgb=np.asarray(z["rgb"], dtype=np.uint8),
            downsample=int(z["downsample"]),
            width=int(z["width"]),
            height=int(z["height"]),
        )


_DIFFCOL_CACHE: dict[tuple[str, int, int], DiffCol | None] = {}


def _cached_diffcol(path: Path) -> DiffCol | None:
    """``load_diffcol`` memoised on (path, mtime, size): the colour gate asks once per frame."""
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), int(st.st_mtime_ns), int(st.st_size))
    if key not in _DIFFCOL_CACHE:
        _DIFFCOL_CACHE.clear()  # one render at a time; never grow across a whole sweep
        _DIFFCOL_CACHE[key] = load_diffcol(path)
    return _DIFFCOL_CACHE[key]


def diffcol_frame(render_dir: Path, f: int) -> np.ndarray | None:
    """The ``DiffCol`` (lighting-free albedo) image of a sampled frame, BGR float 0..255.

    Prefers ``diffcol.npz`` -- the compact per-sampled-frame store the engine writes beside
    ``idpass.npz`` -- and falls back to a loose ``diffcol/<f:04d>.(exr|png)`` directory (also
    ``frame_<f:04d>``); EXR needs OpenCV's OpenEXR codec (``OPENCV_IO_ENABLE_OPENEXR=1``).
    Returns None on a render made before the AOV landed, which is unrecoverable without a
    re-render: the colour gate then reads beauty pixels and says so.
    """
    packed = _cached_diffcol(render_dir / "diffcol.npz")
    if packed is not None:
        img = packed.frame(f)
        if img is not None:
            return img
    ddir = render_dir / "diffcol"
    if not ddir.is_dir():
        return None
    for stem in (f"{f:04d}", f"frame_{f:04d}", str(f)):
        for ext in (".exr", ".png"):
            path = ddir / f"{stem}{ext}"
            if not path.exists():
                continue
            img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
            if img is None:
                continue
            if img.ndim == 2:
                img = np.repeat(img[..., None], 3, axis=2)
            img = img[..., :3].astype(np.float64)
            if ext == ".exr":
                # Linear light in 0..1 -> sRGB-encoded 0..255 (the video's encoding).
                lin = np.clip(img, 0.0, 1.0)
                srgb = np.where(
                    lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055
                )
                return srgb * 255.0
            if img.max() > 255.0:
                img = img / 257.0  # 16-bit PNG
            return img
    return None


# --------------------------------------------------------------------------------------------
# prediction (round trip) and the noise column
# --------------------------------------------------------------------------------------------


def predicted_contrast(rgb_a: Sequence[float], rgb_b: Sequence[float]) -> tuple[float, float]:
    """Predicted (ΔL*, ΔE00) between two sRGB colours (the compile-time contrast predictor)."""
    la = gr.rgb_to_lab(np.asarray(rgb_a, dtype=np.float64))
    lb = gr.rgb_to_lab(np.asarray(rgb_b, dtype=np.float64))
    return float(abs(la[0] - lb[0])), float(gr.delta_e00(la, lb))


def layer_expectation(
    binding: dict[str, Any],
    plan: dict[str, Any],
    layer_rgb: Sequence[int],
    camera_mode: str,
    desc: dict[str, Any] | None,
    declared: dict[str, Any] | None,
) -> dict[str, dict[str, Any] | None]:
    """The ``expected`` block of every gate for one layer, from plan + state + descriptor.

    No video, no ID pass: placement expects 0 (same camera, same transform), presence 1.0,
    silhouette the descriptor's footprint IoU for the camera, embodiment the declared view,
    colour 0 deg / 0 ΔE00 (achromatic: the target's own chroma), visibility the plan's
    ``presentation.predicted_delta_l`` / ``predicted_de00`` (else the predictor run on the
    binding's and the ground's ``expected_rgb``), stability 0.

    Args:
        binding: Plan binding.
        plan: The plan (for the ground's expected colour).
        layer_rgb: The layer's abstract colour.
        camera_mode: ``top_down`` / ``oblique_low`` / ``side``.
        desc: Object descriptor or None.
        declared: Output of ``declared_view`` or None.

    Returns:
        ``{gate: expected dict or None}``.
    """
    build, _ = archetype_build(binding.get("archetype"))
    rule = str(binding.get("colour_rule", "free"))
    target_lab = gr.rgb_to_lab(np.asarray(layer_rgb, dtype=np.float64))
    chroma = float(math.hypot(target_lab[1], target_lab[2]))
    if rule == "keep_hue" and chroma < gr.ACHROMATIC_TARGET_CHROMA:
        colour: dict[str, Any] | None = {"value": round(chroma, 3), "mode": "achromatic_chroma"}
    elif rule == "keep_exact":
        colour = {"value": 0.0, "mode": "delta_e00"}
    elif rule == "keep_hue":
        colour = {"value": 0.0, "mode": "hue_deg"}
    else:
        colour = None
    pres = binding.get("presentation") or {}
    if pres.get("predicted_delta_l") is not None or pres.get("predicted_de00") is not None:
        vis: dict[str, Any] = {
            "delta_l": pres.get("predicted_delta_l"),
            "de00": pres.get("predicted_de00"),
            "source": "plan",
        }
    else:
        ground = (plan.get("ground") or {}).get("expected_rgb") or (plan.get("ground") or {}).get(
            "base_rgb"
        )
        own = binding.get("expected_rgb") or binding.get("base_rgb") or list(layer_rgb)
        if ground is not None and own is not None:
            dl, de = predicted_contrast(own, ground)
            vis = {"delta_l": round(dl, 3), "de00": round(de, 3), "source": "gate_predictor"}
        else:
            vis = {"delta_l": None, "de00": None, "source": "none"}
    vis["bars"] = {"delta_l": CONTRAST_PREDICT_DELTA_L, "de00": CONTRAST_PREDICT_DE00}
    fp = ((desc or {}).get("footprint") or {}).get(camera_mode) or {}
    silhouette = None
    if build != "model" and fp.get("iou") is not None:
        silhouette = {
            "value": float(fp["iou"]),
            "source": "descriptor.footprint",
            "overhang_frac": fp.get("overhang_frac"),
        }
    embodiment = None
    if build in ("model", "proc"):
        # v3 (GATE-ADAPTATION §2.5.1): embodiment is the mark that lets a rich object be rich,
        # and the natural-2500 catalogue is ``proc:``, not ``model:``. A proc: binding without a
        # measured view class falls back to silhouette-with-declared-iou, never to a FAIL.
        embodiment = dict(declared) if declared else {"cover": None, "ratio": None}
        if fp.get("overhang_frac") is not None:
            embodiment["overhang_frac"] = float(fp["overhang_frac"])
    prov = (desc or {}).get("provenance") or {}
    return {
        "placement": {"value": 0.0},
        "presence": {"value": 1.0},
        "silhouette": silhouette,
        "embodiment": embodiment,
        "colour": colour,
        "visibility": vis,
        "stability": {"value": 0.0},
        "asset_provenance": {
            "licence": prov.get("licence"),
            "sha256": prov.get("sha256"),
            "generated": prov.get("generated"),
        }
        if build == "model"
        else None,
    }


def unexpected_reason(
    gate: str, rec: dict[str, Any], expected: dict[str, Any] | None
) -> str | None:
    """Why a PASS sits further from its prediction than the noise column, or None.

    Only the gates whose noise the SPEC bounds are flagged: placement (2.8 px), embodiment
    (0.05 on cover and extent), colour in hue mode (4 deg) and the body visibility test (10 L*
    between measured and predicted ΔL*). Stability's bound (~0.003) is recorded in
    ``NOISE_STABILITY`` but not applied: production sensor grain is unseeded and the bound was
    never measured on it, so a flag there would silently rank every real render last.
    """
    if rec.get("status") != "PASS" or not expected:
        return None
    value = rec.get("value")
    if gate == "placement" and isinstance(value, (int, float)):
        exp = float(expected.get("value") or 0.0)
        if abs(float(value) - exp) > NOISE_PLACEMENT_PX:
            return f"placement {value} px vs expected {exp} (noise {NOISE_PLACEMENT_PX} px)"
    elif gate == "embodiment":
        for name, key in (("cover", "cover"), ("extent", "ratio")):
            decl = expected.get(key)
            meas = (rec.get(name) or {}).get("median")
            if isinstance(decl, (int, float)) and isinstance(meas, (int, float)):
                if abs(float(meas) - float(decl)) > NOISE_EMBODIMENT:
                    return f"{name} median {meas} vs declared {decl} (noise {NOISE_EMBODIMENT})"
    elif gate == "colour" and rec.get("mode") == "hue_deg" and isinstance(value, (int, float)):
        if float(value) > NOISE_HUE_DEG:
            return f"hue {value} deg vs expected 0 (noise {NOISE_HUE_DEG} deg)"
    elif gate == "visibility":
        body = rec.get("body_view") or {}
        meas, pred = body.get("median_delta_l"), expected.get("delta_l")
        if isinstance(meas, (int, float)) and isinstance(pred, (int, float)):
            if abs(float(meas) - float(pred)) > NOISE_VISIBILITY_L:
                return f"body dL {meas} vs predicted {pred} (noise {NOISE_VISIBILITY_L} L*)"
    return None


def attribution_for(
    gate: str, rec: dict[str, Any], build: str, colour_albedo_ok: bool | None
) -> str | None:
    """One owner per failing layer (gate design §7): plan | engine | asset | lighting."""
    if rec.get("status") != "FAIL":
        return None
    if gate == "placement":
        return "plan"
    if gate in ("presence", "stability", "silhouette"):
        return "engine"
    if gate == "embodiment":
        return "asset" if rec.get("note") == "descriptor missing" else "engine"
    if gate == "colour":
        if build == "model":
            if colour_albedo_ok is True:
                return "lighting"
            return "asset"
        return "engine"
    if gate == "visibility":
        exp = rec.get("expected") or {}
        dl, de = exp.get("delta_l"), exp.get("de00")
        cleared = (isinstance(dl, (int, float)) and dl >= CONTRAST_PREDICT_DELTA_L) or (
            isinstance(de, (int, float)) and de >= CONTRAST_PREDICT_DE00
        )
        return "lighting" if cleared else "plan"
    if gate == "asset_provenance":
        return "asset"
    return None


def channel_for(gate: str, build: str, body_test: bool, footprint: bool | None = None) -> str:
    """The evidence channel a gate reads for a binding of this build kind.

    v3 (GATE-ADAPTATION §5.2): ``footprint`` says whether the binding actually has a
    ``geometry.npz`` row, which is what decides the channel -- ``build == "model"`` was a proxy
    for it that excluded every ``proc:`` solid the engine writes geometry for.
    """
    has_fp = (build == "model") if footprint is None else bool(footprint)
    if gate == "placement":
        return "footprint+predicted" if has_fp else "object"
    if gate == "presence":
        return "footprint+object" if has_fp else "object"
    if gate == "embodiment":
        return "object/footprint"
    if gate == "colour":
        return "material" if build == "model" else "object"
    if gate == "visibility":
        return "body" if body_test else "ring"
    if gate == "stability":
        return "video"
    if gate == "asset_provenance":
        return "descriptor"
    return "object"
