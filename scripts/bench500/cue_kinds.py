"""Cue kinds for real-v2 environments: pure geometry for the frame kit beyond the play area.

SPEC ``docs/real-v2/SPEC.md`` section 3.2 / section 7 (engine) and ``PILOT.json``
``cue_kinds_new`` add eight kinds to the v1 world cue (``engine_geometry.cue_primitives``):
``ticks``, ``pocket``, ``channel``, ``arc_marks``, ``cone``, ``roller_bank``, ``lathe`` and
``model_instance``. D15 keeps them **separate from the archetype registry and pass-index-free**:
a cue is set dressing, never an answer element, so nothing here ever carries a state layer.

Everything in this module is numpy only (no ``bpy``): each function returns primitive dicts in
plane-local ``(a, b, n)`` coordinates that ``blender_engine`` / ``environments.build_primitive``
turn into meshes, so the placement of a whole frame kit is testable without Blender. The v1
primitive kinds (``box``, ``cylinder``, ``torus``, ``ellipsoid``) are reused verbatim; the new
kinds add ``lathe`` (a revolved profile), ``polygon`` (a flat extruded ring set), ``rod`` (a
horizontal tube between two points) and ``model`` (a procedural builder or baked mesh placed
at an anchor with a declared bounding box).

Placement vocabulary shared by every kind:

* ``sides`` / ``side``: ``top | bottom | left | right | all | long | short`` (``long`` and
  ``short`` resolve against the play area's aspect).
* ``inner_a``, ``inner_b``: the half extents the cue must stay outside of (the play area for
  ``on: board`` items, the board for ``on: surround`` items).
* ``reach_a``, ``reach_b``: how far a side band runs; for a closed board ring the reach equals
  the inner extent so the strips meet at the corners inside the rim.
* ``n0``: the height of the surface the cue stands on (0 on the board rim -- the SPEC section
  3.2 row 0 prerequisite -- and ``-board.height`` on the surround).
"""

from __future__ import annotations

import math
from typing import Any, Callable

import engine_geometry as eg
import numpy as np

NEW_CUE_KINDS = (
    "ticks",
    "pocket",
    "channel",
    "arc_marks",
    "cone",
    "roller_bank",
    "lathe",
    "model_instance",
)
V1_CUE_KINDS = ("edge_strip", "slab", "stripe_marks", "plate", "cup", "rock", "box", "rod")
POINT_KINDS = ("plate", "cup", "rock", "box", "hoop")
SIDES = ("top", "bottom", "left", "right")
CUE_GAP = eg.CUE_GAP
PAINT_HEIGHT = eg.CUE_PAINT_HEIGHT
# A "smudge"/"stain" wear decal is laid thinner than paint so it never reads as a mark.
WEAR_HEIGHT = PAINT_HEIGHT / 2.0
POCKET_RIM_FRACTION = 0.3
POCKET_RECESS = 0.06
CHANNEL_LIP = 0.04
CHANNEL_LIP_HEIGHT = 0.02
CHANNEL_FLOOR_SHADE = 0.55
CONE_BASE_HEIGHT = 0.02
CONE_TIP_FRACTION = 0.12
ROLLER_SPAN_FRACTION = 0.8
LATHE_SEGMENTS = 48
ARC_SEGMENTS_PER_RAD = 10.0
# make_car's height is fixed at ~0.33 world units for a 1.8-unit-long car (its z values are
# absolute); the instance is scaled in z with its length so a 6.4-unit car is not a pancake.
CAR_REFERENCE_LENGTH = 1.8
CAR_REFERENCE_HEIGHT = 0.33
MODEL_BUILDERS = ("make_car", "toy_car", "book_template", "blend")
# Normalised lathe half-sections [r / radius, n / height], bottom to top (SPEC catalogue:
# bowling pin, chess pieces, vase, mallet, bollard; the cone kind uses its own).
LATHE_PROFILES: dict[str, list[list[float]]] = {
    "pin": [
        [0.0, 0.0],
        [0.62, 0.0],
        [0.95, 0.06],
        [1.0, 0.16],
        [0.92, 0.30],
        [0.66, 0.44],
        [0.48, 0.56],
        [0.44, 0.66],
        [0.52, 0.76],
        [0.58, 0.86],
        [0.46, 0.96],
        [0.0, 1.0],
    ],  # fmt: skip
    "pawn": [
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 0.10],
        [0.72, 0.16],
        [0.44, 0.28],
        [0.36, 0.52],
        [0.62, 0.60],
        [0.36, 0.66],
        [0.50, 0.80],
        [0.42, 0.94],
        [0.0, 1.0],
    ],  # fmt: skip
    "rook": [
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 0.12],
        [0.70, 0.18],
        [0.62, 0.70],
        [0.82, 0.76],
        [0.82, 1.0],
        [0.0, 1.0],
    ],  # fmt: skip
    "bishop": [
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 0.10],
        [0.68, 0.16],
        [0.40, 0.30],
        [0.36, 0.56],
        [0.60, 0.64],
        [0.48, 0.70],
        [0.44, 0.88],
        [0.20, 0.96],
        [0.0, 1.0],
    ],  # fmt: skip
    "vase": [
        [0.0, 0.0],
        [0.62, 0.0],
        [0.92, 0.12],
        [1.0, 0.36],
        [0.82, 0.62],
        [0.56, 0.80],
        [0.60, 0.94],
        [0.72, 1.0],
        [0.0, 1.0],
    ],  # fmt: skip
    "mallet": [
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 0.36],
        [0.86, 0.44],
        [0.30, 0.50],
        [0.26, 0.92],
        [0.32, 1.0],
        [0.0, 1.0],
    ],  # fmt: skip
    "bollard": [
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 0.84],
        [0.90, 0.92],
        [0.60, 1.0],
        [0.0, 1.0],
    ],  # fmt: skip
    "peg": [[0.0, 0.0], [1.0, 0.0], [1.0, 0.80], [0.70, 1.0], [0.0, 1.0]],
}
_CORNER_SIGNS = {
    "top_left": (-1.0, 1.0),
    "top_right": (1.0, 1.0),
    "bottom_left": (-1.0, -1.0),
    "bottom_right": (1.0, -1.0),
}
_OUTWARD = {"top": (0.0, 1.0), "bottom": (0.0, -1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}


# --------------------------------------------------------------------------------------------
# Placement helpers
# --------------------------------------------------------------------------------------------


def long_sides(inner_a: float, inner_b: float) -> tuple[str, ...]:
    """The sides that run along the play area's long axis (``top``/``bottom`` when a >= b)."""
    return ("top", "bottom") if inner_a >= inner_b else ("left", "right")


def short_sides(inner_a: float, inner_b: float) -> tuple[str, ...]:
    """The sides at the play area's short ends."""
    return ("left", "right") if inner_a >= inner_b else ("top", "bottom")


def sides_of(value: Any, inner_a: float = 1.0, inner_b: float = 1.0) -> list[str]:
    """Normalise a ``sides`` value (``all``, ``long``, ``short``, a list or a ``|`` string)."""
    if value in (None, "all"):
        return list(SIDES)
    if isinstance(value, str):
        tokens = [t.strip() for t in value.replace("|", ",").replace("+", ",").split(",")]
    else:
        tokens = [str(t).strip() for t in value]
    out: list[str] = []
    for token in tokens:
        if token == "all":
            group: tuple[str, ...] = SIDES
        elif token == "long":
            group = long_sides(inner_a, inner_b)
        elif token == "short":
            group = short_sides(inner_a, inner_b)
        elif token in SIDES:
            group = (token,)
        else:
            continue
        out.extend(s for s in group if s not in out)
    return out


def side_band(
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


def side_point(
    side: str, inner_a: float, inner_b: float, offset: float, along: float = 0.0
) -> tuple[float, float]:
    """A point ``offset`` beyond one side, ``along`` in [-1, 1] of the side's inner extent."""
    if side == "top":
        return along * inner_a, inner_b + offset
    if side == "bottom":
        return along * inner_a, -inner_b - offset
    if side == "left":
        return -inner_a - offset, along * inner_b
    return inner_a + offset, along * inner_b


def corner_point(corner: str, inner_a: float, inner_b: float, offset: float) -> tuple[float, float]:
    """A point ``offset`` beyond both edges of a corner."""
    sa, sb = _CORNER_SIGNS.get(corner, (-1.0, 1.0))
    return sa * (inner_a + offset), sb * (inner_b + offset)


def outward(side: str) -> tuple[float, float]:
    """Unit outward normal of a side in ``(a, b)``."""
    return _OUTWARD[side]


def down_sun_sides(light_ab: tuple[float, float]) -> list[str]:
    """Sides whose shadows fall away from the play area under a light from ``light_ab``.

    SPEC section 3.1: tall props stand only down-sun. A prop's shadow falls along the
    negative light vector, so a side is down-sun when its outward normal points against the
    light (the shadow then leaves the play area instead of crossing it).
    """
    la, lb = float(light_ab[0]), float(light_ab[1])
    norm = math.hypot(la, lb)
    if norm < 1e-9:
        return list(SIDES)
    la, lb = la / norm, lb / norm
    return [s for s in SIDES if _OUTWARD[s][0] * la + _OUTWARD[s][1] * lb < -1e-6]


def opposite_side(side: str) -> str:
    """The side across the play area."""
    return {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}[side]


def _box(lo: list[float], hi: list[float], n0: float, n1: float, bevel: float = 0.0) -> dict:
    return {
        "kind": "box",
        "lo": [float(lo[0]), float(lo[1]), float(n0)],
        "hi": [float(hi[0]), float(hi[1]), float(n1)],
        "bevel": float(bevel),
    }


def _positions_along(start: float, stop: float, count: int | None, pitch: float | None) -> list:
    """``count`` positions at ``pitch`` centred on a span (count from the pitch when None)."""
    span = stop - start
    if span <= 0:
        return []
    if pitch is None or pitch <= 0:
        pitch = span / max(int(count or 1), 1)
    if count is None:
        count = int(math.floor(span / pitch + 1e-9))
    count = max(int(count), 0)
    centre = (start + stop) / 2.0
    return [centre + (i - (count - 1) / 2.0) * pitch for i in range(count)]


# --------------------------------------------------------------------------------------------
# New kinds
# --------------------------------------------------------------------------------------------


def ticks_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """Short paint bars perpendicular to a side at a pitch (bay ticks, lane arrows).

    ``width`` is the bar's thickness along the side, ``length`` its reach away from the play
    area, ``pitch`` the spacing, ``offset`` the gap past ``CUE_GAP``.
    """
    width = float(item.get("width") or 0.05)
    length = float(item.get("length") or 0.5)
    pitch = float(item.get("pitch") or 0.96)
    offset = CUE_GAP + float(item.get("offset") or 0.1)
    out: list[dict[str, Any]] = []
    for side in sides_of(item.get("sides", item.get("side")), inner_a, inner_b):
        lo, hi = side_band(side, inner_a, inner_b, reach_a, reach_b, offset, offset + length)
        along = 0 if side in ("top", "bottom") else 1
        for pos in _positions_along(lo[along], hi[along], item.get("count"), pitch):
            plo, phi = list(lo), list(hi)
            plo[along], phi[along] = pos - width / 2.0, pos + width / 2.0
            out.append(_box(plo, phi, n0, n0 + PAINT_HEIGHT))
    return out


def pocket_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """Leather torus rim + recessed dark disc at corners and/or side midpoints (billiards).

    ``at``: ``corners``, ``long_mid``, ``short_mid`` or ``+``-joined combinations. The centre
    sits ``CUE_GAP + radius`` beyond the play edge so the rim never enters the play area.
    """
    radius = float(item.get("radius") or 0.3)
    minor = POCKET_RIM_FRACTION * radius
    offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else radius)
    where = str(item.get("at") or "corners")
    centres: list[tuple[float, float]] = []
    tokens = [t.strip() for t in where.replace("|", "+").split("+")]
    if "corners" in tokens:
        centres.extend(corner_point(c, inner_a, inner_b, offset) for c in _CORNER_SIGNS)
    if "long_mid" in tokens:
        centres.extend(
            side_point(s, inner_a, inner_b, offset) for s in long_sides(inner_a, inner_b)
        )
    if "short_mid" in tokens:
        centres.extend(
            side_point(s, inner_a, inner_b, offset) for s in short_sides(inner_a, inner_b)
        )
    dark = item.get("hole_rgb") or [14, 12, 12]
    out: list[dict[str, Any]] = []
    for ca, cb in centres:
        out.append(
            {"kind": "cylinder", "centre": [ca, cb], "n0": n0 - POCKET_RECESS,
             "radius": (radius - minor) * 0.98, "depth": POCKET_RECESS + 0.002,
             "rgb": [int(c) for c in dark]}
        )  # fmt: skip
        out.append(
            {"kind": "torus", "centre": [ca, cb], "n0": n0, "major": radius - minor,
             "minor": minor}
        )  # fmt: skip
    return out


def channel_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """A recessed trough along a side: floor, two lips and end walls (drain, gutter, goal).

    ``length`` limits the trough to a centred run (air-hockey goals); ``depth`` is how far the
    floor sits below ``n0``. The floor is emitted darker than the lips so the recess reads from
    above even under a soft key.
    """
    width = float(item.get("width") or 0.45)
    depth = float(item.get("depth") or 0.12)
    offset = CUE_GAP + float(item.get("offset") or 0.0)
    length = item.get("length")
    lip = min(CHANNEL_LIP, 0.25 * width)
    out: list[dict[str, Any]] = []
    for side in sides_of(item.get("sides", item.get("side")), inner_a, inner_b):
        lo, hi = side_band(side, inner_a, inner_b, reach_a, reach_b, offset, offset + width)
        along = 0 if side in ("top", "bottom") else 1
        if length:
            centre = (lo[along] + hi[along]) / 2.0
            lo[along], hi[along] = centre - float(length) / 2.0, centre + float(length) / 2.0
        floor = _box(lo, hi, n0 - depth, n0 - depth + 0.01)
        floor["shade"] = CHANNEL_FLOOR_SHADE
        out.append(floor)
        across = 1 - along
        for edge in (0, 1):
            plo, phi = list(lo), list(hi)
            if edge == 0:
                phi[across] = lo[across] + lip
            else:
                plo[across] = hi[across] - lip
            out.append(_box(plo, phi, n0 - depth, n0 + CHANNEL_LIP_HEIGHT, bevel=0.3 * lip))
        for end in (0, 1):
            plo, phi = list(lo), list(hi)
            if end == 0:
                phi[along] = lo[along] + lip
            else:
                plo[along] = hi[along] - lip
            out.append(_box(plo, phi, n0 - depth, n0 + CHANNEL_LIP_HEIGHT))
    return out


def arc_ring(
    centre: tuple[float, float],
    r_in: float,
    r_out: float,
    start_deg: float,
    end_deg: float,
) -> np.ndarray:
    """Counter-clockwise ring of an annulus sector (a full annulus when the sweep is 360)."""
    sweep = math.radians(end_deg - start_deg)
    n = max(8, int(math.ceil(abs(sweep) * ARC_SEGMENTS_PER_RAD)) + 1)
    t = np.radians(np.linspace(start_deg, end_deg, n))
    outer = np.stack([centre[0] + r_out * np.cos(t), centre[1] + r_out * np.sin(t)], axis=1)
    inner = np.stack([centre[0] + r_in * np.cos(t), centre[1] + r_in * np.sin(t)], axis=1)
    ring = np.vstack([outer, inner[::-1]])
    if eg.ring_signed_area(ring) < 0:
        ring = ring[::-1]
    return ring


def arc_marks_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """Flush arc rings (curling house, water ring, tyre scuffs) or straight rake lines.

    ``style: arc``: ``count`` concentric rings of stroke ``stroke`` at ``pitch`` around a centre
    ``offset`` beyond a side (``along`` in [-1, 1]); ``sweep`` = ``[start_deg, end_deg]``
    (default the half facing away from the play area). ``style: straight``: ``count`` parallel
    strokes of ``length`` at ``pitch`` beyond a side.
    """
    style = str(item.get("style") or "arc")
    stroke = float(item.get("stroke") or 0.06)
    count = int(item.get("count") or 1)
    height = float(item.get("height") or PAINT_HEIGHT)
    out: list[dict[str, Any]] = []
    for side in sides_of(item.get("sides", item.get("side", "top")), inner_a, inner_b):
        if style == "straight":
            length = float(item.get("length") or 0.6)
            pitch = float(item.get("pitch") or 0.18)
            offset = CUE_GAP + float(item.get("offset") or 0.2)
            lo, hi = side_band(side, inner_a, inner_b, reach_a, reach_b, offset, offset + length)
            along = 0 if side in ("top", "bottom") else 1
            span = float(item.get("span") or 0.35) * (reach_a if along == 0 else reach_b)
            centre_along = float(item.get("along") or 0.0) * (inner_a if along == 0 else inner_b)
            for pos in _positions_along(centre_along - span, centre_along + span, count, pitch):
                plo, phi = list(lo), list(hi)
                plo[along], phi[along] = pos - stroke / 2.0, pos + stroke / 2.0
                out.append(_box(plo, phi, n0, n0 + height))
            continue
        radius = float(item.get("radius") or 0.9)
        pitch = float(item.get("pitch") or 0.3)
        offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else radius)
        ca, cb = side_point(side, inner_a, inner_b, offset, float(item.get("along") or 0.0))
        sweep = item.get("sweep")
        if sweep:
            start, end = float(sweep[0]), float(sweep[1])
        else:
            # The half of the ring facing away from the play area; the near half would cross it.
            base = {"top": 0.0, "bottom": 180.0, "left": 90.0, "right": -90.0}[side]
            start, end = base, base + 180.0
        for i in range(count):
            r_out = radius - i * pitch
            r_in = r_out - stroke
            if r_in <= 0:
                break
            ring = arc_ring((ca, cb), r_in, r_out, start, end)
            out.append({"kind": "polygon", "rings": [ring], "n0": n0, "height": height})
    return out


def cone_profile(radius: float, height: float) -> np.ndarray:
    """Absolute ``[r, n]`` profile of a traffic/sports cone on a square base slab."""
    return np.array(
        [
            [0.0, CONE_BASE_HEIGHT],
            [0.88 * radius, CONE_BASE_HEIGHT],
            [0.84 * radius, 0.1 * height],
            [CONE_TIP_FRACTION * radius, 0.96 * height],
            [0.6 * CONE_TIP_FRACTION * radius, height],
            [0.0, height],
        ]
    )


def cone_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """Cones at a corner, or ``count`` of them along a side at ``pitch``."""
    radius = float(item.get("radius") or 0.15)
    height = float(item.get("height") or 0.3)
    offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else radius)
    out: list[dict[str, Any]] = []
    for ca, cb in _point_anchors(item, inner_a, inner_b, offset):
        out.append(
            _box([ca - radius, cb - radius], [ca + radius, cb + radius], n0, n0 + CONE_BASE_HEIGHT,
                 bevel=0.2 * CONE_BASE_HEIGHT)
        )  # fmt: skip
        out.append(
            {"kind": "lathe", "centre": [ca, cb], "n0": n0, "radius": radius, "height": height,
             "profile": cone_profile(radius, height).tolist(), "smooth": True}
        )  # fmt: skip
    return out


def roller_bank_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """``count`` parallel rollers across a band beyond a side (conveyor roller deck).

    Each roller's axis is perpendicular to the side (it spans the band's ``length``); rollers
    sit at ``pitch`` along the side and rest on ``n0``.
    """
    radius = float(item.get("radius") or 0.06)
    length = float(item.get("length") or 0.6)
    count = int(item.get("count") or 6)
    pitch = float(item.get("pitch") or 2.6 * radius)
    offset = CUE_GAP + float(item.get("offset") or 0.05)
    out: list[dict[str, Any]] = []
    for side in sides_of(item.get("sides", item.get("side")), inner_a, inner_b):
        lo, hi = side_band(side, inner_a, inner_b, reach_a, reach_b, offset, offset + length)
        along = 0 if side in ("top", "bottom") else 1
        span = ROLLER_SPAN_FRACTION * (reach_a if along == 0 else reach_b)
        for pos in _positions_along(-span, span, count, pitch):
            p0, p1 = list(lo), list(hi)
            p0[along] = p1[along] = pos
            out.append(
                {"kind": "rod", "p0": [p0[0], p0[1], n0 + radius],
                 "p1": [p1[0], p1[1], n0 + radius], "radius": radius}
            )  # fmt: skip
    return out


def lathe_profile(item: dict[str, Any], radius: float, height: float) -> np.ndarray:
    """Absolute ``[r, n]`` profile from a named or explicit normalised profile."""
    profile = item.get("profile") or "pin"
    if isinstance(profile, str):
        if profile not in LATHE_PROFILES:
            raise ValueError(f"unknown lathe profile {profile!r}; one of {sorted(LATHE_PROFILES)}")
        base = np.asarray(LATHE_PROFILES[profile], dtype=np.float64)
    else:
        base = np.asarray(profile, dtype=np.float64).reshape(-1, 2)
    prof = base * np.array([radius, height])
    prof[0, 0] = 0.0
    prof[-1, 0] = 0.0
    return prof


def lathe_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """Revolved solids (pins, chess pieces, vases, mallets, bollards) at corners or along a side."""
    radius = float(item.get("radius") or 0.1)
    height = float(item.get("height") or 0.4)
    offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else radius)
    profile = lathe_profile(item, radius, height)
    out: list[dict[str, Any]] = []
    for ca, cb in _point_anchors(item, inner_a, inner_b, offset):
        out.append(
            {"kind": "lathe", "centre": [ca, cb], "n0": n0, "radius": radius, "height": height,
             "profile": profile.tolist(), "smooth": True}
        )  # fmt: skip
    return out


def model_instance_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """A procedural builder (``make_car``, ``book_template``) or a baked mesh at an anchor.

    ``size`` = ``[length, width]`` in world units (length along the side by default, ``yaw_deg``
    overrides); ``offset`` is the distance past the play edge (SPEC: tall props >= 1.0 out).
    A ``blend`` item names ``asset_id`` and the engine resolves ``<assets>/models/**/<id>.blend``.
    """
    builder = str(item.get("builder") or ("blend" if item.get("asset_id") else "make_car"))
    if builder not in MODEL_BUILDERS:
        raise ValueError(f"unknown model_instance builder {builder!r}; one of {MODEL_BUILDERS}")
    size = item.get("size") or [1.8, 0.72]
    length, width = float(size[0]), float(size[1])
    if builder in ("make_car", "toy_car"):
        height = float(item.get("height") or CAR_REFERENCE_HEIGHT * length / CAR_REFERENCE_LENGTH)
    else:
        height = float(item.get("height") or 0.5)
    offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else 1.0)
    out: list[dict[str, Any]] = []
    for side_or_corner, (ca, cb) in _point_anchors(item, inner_a, inner_b, offset, named=True):
        yaw = item.get("yaw_deg")
        if yaw is None:
            yaw = 90.0 if side_or_corner in ("left", "right") else 0.0
        out.append(
            {"kind": "model", "builder": builder, "centre": [ca, cb], "n0": n0,
             "size": [length, width], "height": height, "yaw_deg": float(yaw),
             "rgb": item.get("rgb"), "asset_id": item.get("asset_id"), "count": item.get("count")}
        )  # fmt: skip
    return out


def _point_anchors(
    item: dict[str, Any], inner_a: float, inner_b: float, offset: float, named: bool = False
) -> list:
    """Anchor points of a point-like item: a corner, or ``count`` points along side(s)."""
    points: list[tuple[str, tuple[float, float]]] = []
    corner = item.get("corner")
    if corner and not item.get("sides"):
        count = int(item.get("count") or 1)
        step = float(item.get("pitch") or 0.9 * max(offset, 0.1))
        cols = max(1, int(math.ceil(math.sqrt(count))))
        for c in sides_of_corners(corner):
            base = corner_point(c, inner_a, inner_b, offset)
            sa, sb = _CORNER_SIGNS[c]
            for i in range(count):
                # A cluster of ``count`` at a corner steps outward from it (loose bricks by
                # the bin), never inward toward the play area.
                points.append(
                    (c, (base[0] + sa * (i % cols) * step, base[1] + sb * (i // cols) * step))
                )
    else:
        count = int(item.get("count") or 1)
        pitch = item.get("pitch")
        spread = float(item.get("span") if item.get("span") is not None else 0.62)
        for side in sides_of(item.get("sides", item.get("side", "top")), inner_a, inner_b):
            extent = inner_a if side in ("top", "bottom") else inner_b
            along = float(item.get("along") or 0.0)
            if count == 1 and pitch is None:
                fractions = [along if item.get("along") is not None else eg.CUE_ALONG_SIDE]
            else:
                positions = _positions_along(
                    (along - spread) * extent, (along + spread) * extent, count,
                    float(pitch) if pitch else None,
                )  # fmt: skip
                fractions = [p / extent if extent else 0.0 for p in positions]
            for fraction in fractions:
                points.append((side, side_point(side, inner_a, inner_b, offset, fraction)))
    return points if named else [p for _, p in points]


def sides_of_corners(value: Any) -> list[str]:
    """Normalise a ``corner`` value (``all`` = the four corners)."""
    if value in (None, "all"):
        return list(_CORNER_SIGNS)
    tokens = value if isinstance(value, (list, tuple)) else str(value).replace("|", ",").split(",")
    return [t.strip() for t in tokens if t.strip() in _CORNER_SIGNS]


def rod_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """``count`` rods beyond a side at ``offset`` (centre line from the play edge) and ``spacing``.

    ``eg.cue_primitives`` places one rod at a fixed offset; a rim item (cue on the rail, LED
    strip on the rail top) and a pair of flush wagon tracks need the offset and the count.
    """
    radius = float(item.get("radius") or 0.04)
    length = float(item.get("length") or 1.5)
    count = int(item.get("count") or 1)
    spacing = float(item.get("spacing") or 2.5 * radius)
    default = CUE_GAP + eg.CUE_ROD_OFFSET
    offset0 = float(item.get("offset") if item.get("offset") is not None else default)
    along = float(item.get("along") or 0.0)
    out: list[dict[str, Any]] = []
    for side in sides_of(item.get("sides", item.get("side", "right")), inner_a, inner_b):
        for i in range(count):
            ca, cb = side_point(side, inner_a, inner_b, offset0 + i * spacing, along)
            if side in ("left", "right"):
                lo, hi = [ca - radius, cb - length / 2.0], [ca + radius, cb + length / 2.0]
            else:
                lo, hi = [ca - length / 2.0, cb - radius], [ca + length / 2.0, cb + radius]
            out.append(_box(lo, hi, n0, n0 + 2.0 * radius, bevel=0.8 * radius))
    return out


def point_item_primitives(
    item: dict[str, Any], inner_a: float, inner_b: float, n0: float
) -> list[dict[str, Any]]:
    """The v1 point kinds (``plate``/``cup``/``rock``/``box``) replicated along a side.

    ``eg.cue_primitives`` places one point item at a corner; registry kits also ask for
    ``count`` items ``along`` a side (sight diamonds on a rail, wheel stops on a kerb), so this
    builds the same primitive at each anchor.
    """
    kind = str(item.get("type"))
    height = float(item.get("height") or 0.1)
    if kind == "box":
        size = item.get("size") or [0.6, 0.6]
        half_a, half_b = float(size[0]) / 2.0, float(size[1]) / 2.0
        offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else half_b)
    else:
        radius = float(item.get("radius") or 0.4)
        offset = CUE_GAP + float(item.get("offset") if item.get("offset") is not None else radius)
    out: list[dict[str, Any]] = []
    for side, (ca, cb) in _point_anchors(item, inner_a, inner_b, offset, named=True):
        if kind == "box":
            ha, hb = (
                (half_a, half_b) if side in ("top", "bottom", *_CORNER_SIGNS) else (half_b, half_a)
            )
            out.append(
                _box([ca - ha, cb - hb], [ca + ha, cb + hb], n0, n0 + height,
                     bevel=min(0.15 * height, 0.03))
            )  # fmt: skip
        elif kind == "plate":
            rim = max(0.5 * height, 0.02)
            out.append(
                {"kind": "cylinder", "centre": [ca, cb], "n0": n0, "radius": 0.62 * radius,
                 "depth": 0.5 * height}
            )  # fmt: skip
            out.append(
                {"kind": "torus", "centre": [ca, cb], "n0": n0, "major": radius - rim, "minor": rim}
            )  # fmt: skip
        elif kind == "cup":
            out.append(
                {"kind": "cylinder", "centre": [ca, cb], "n0": n0, "radius": radius,
                 "depth": height}
            )  # fmt: skip
        elif kind == "hoop":
            tube = float(item.get("tube") or 0.25 * radius)
            out.append(
                {"kind": "torus", "centre": [ca, cb], "n0": n0, "major": radius - tube,
                 "minor": tube}
            )  # fmt: skip
        else:
            out.append(
                {"kind": "ellipsoid", "centre": [ca, cb], "n0": n0, "radius": radius,
                 "height": height}
            )  # fmt: skip
    return out


# --------------------------------------------------------------------------------------------
# Dispatch, gaps and wear
# --------------------------------------------------------------------------------------------


def apply_gaps(
    prims: list[dict[str, Any]], gaps: list[dict[str, Any]], inner_a: float, inner_b: float
) -> list[dict[str, Any]]:
    """Cut centred gaps into side-running boxes (a goal mouth in an air-hockey rail).

    Each gap is ``{"sides": ..., "length": L}``: every box primitive lying beyond that side
    (its extent along the side longer than across) is split into the two pieces outside the
    centred ``L``-long gap; a box shorter than the gap is dropped.
    """
    if not gaps:
        return prims
    out: list[dict[str, Any]] = []
    for prim in prims:
        if prim.get("kind") != "box":
            out.append(prim)
            continue
        lo, hi = prim["lo"], prim["hi"]
        cut = False
        for gap in gaps:
            length = float(gap.get("length") or 0.0)
            for side in sides_of(gap.get("sides", gap.get("side")), inner_a, inner_b):
                along = 0 if side in ("top", "bottom") else 1
                across = 1 - along
                mid_across = (lo[across] + hi[across]) / 2.0
                beyond = (
                    mid_across > inner_b
                    if side == "top"
                    else (
                        mid_across < -inner_b
                        if side == "bottom"
                        else (mid_across < -inner_a if side == "left" else mid_across > inner_a)
                    )
                )
                if not beyond or (hi[along] - lo[along]) <= (hi[across] - lo[across]):
                    continue
                centre = (lo[along] + hi[along]) / 2.0
                g0, g1 = centre - length / 2.0, centre + length / 2.0
                for p0, p1 in ((lo[along], g0), (g1, hi[along])):
                    if p1 - p0 > 1e-6:
                        piece = {**prim, "lo": list(lo), "hi": list(hi)}
                        piece["lo"][along], piece["hi"][along] = float(p0), float(p1)
                        out.append(piece)
                cut = True
                break
            if cut:
                break
        if not cut:
            out.append(prim)
    return out


def primitives_for(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """Primitives for one cue item of any kind (v1 kinds through ``eg.cue_primitives``)."""
    kind = str(item.get("type"))
    if kind == "ticks":
        return ticks_primitives(item, inner_a, inner_b, reach_a, reach_b, n0)
    if kind == "pocket":
        return pocket_primitives(item, inner_a, inner_b, n0)
    if kind == "channel":
        return channel_primitives(item, inner_a, inner_b, reach_a, reach_b, n0)
    if kind == "arc_marks":
        return arc_marks_primitives(item, inner_a, inner_b, reach_a, reach_b, n0)
    if kind == "cone":
        return cone_primitives(item, inner_a, inner_b, n0)
    if kind == "roller_bank":
        return roller_bank_primitives(item, inner_a, inner_b, reach_a, reach_b, n0)
    if kind == "lathe":
        return lathe_primitives(item, inner_a, inner_b, n0)
    if kind == "model_instance":
        return model_instance_primitives(item, inner_a, inner_b, n0)
    if kind == "rod" and any(k in item for k in ("offset", "count", "spacing", "along")):
        return rod_primitives(item, inner_a, inner_b, n0)
    if kind in POINT_KINDS and (
        kind not in V1_CUE_KINDS
        or item.get("count")
        or item.get("along") is not None
        or item.get("sides")
        or (item.get("side") and not item.get("corner"))
    ):
        return point_item_primitives(item, inner_a, inner_b, n0)
    if kind in V1_CUE_KINDS:
        resolved = dict(item)
        if "sides" in resolved:
            resolved["sides"] = ",".join(sides_of(resolved["sides"], inner_a, inner_b))
        if "side" in resolved and kind != "rod":
            resolved["side"] = ",".join(sides_of(resolved["side"], inner_a, inner_b))
        return eg.cue_primitives(resolved, inner_a, inner_b, reach_a, reach_b, n0)
    raise ValueError(f"unknown cue kind {kind!r}")


def wear_primitives(
    item: dict[str, Any],
    inner_a: float,
    inner_b: float,
    reach_a: float,
    reach_b: float,
    n0: float,
) -> list[dict[str, Any]]:
    """Simple wear decals outside the play area (SPEC section 3.1: identity from wear).

    Wear kinds: ``smudge`` (a flat ellipse), ``stain`` (a flat disc), ``edge_wear`` (a thin
    band along the play edge of the surface it is on), ``scuff_arcs`` / ``arcs`` (arc marks),
    ``crack`` (a thin zig-zag polygon), ``drips`` (a few short bars). All are paint-thin,
    carry no pass index and take their colour from the surface under them.
    """
    kind = str(item.get("type"))
    offset = CUE_GAP + float(item.get("offset") or 0.15)
    out: list[dict[str, Any]] = []
    if kind in ("smudge", "stain"):
        radius = float(item.get("radius") or (0.3 if kind == "smudge" else 0.22))
        for side, (ca, cb) in _point_anchors(item, inner_a, inner_b, offset + radius, named=True):
            if kind == "smudge":
                stretch = 1.6 if side in ("top", "bottom") else 1.0 / 1.6
                t = np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False)
                ring = np.stack(
                    [ca + radius * stretch * np.cos(t), cb + radius / stretch * np.sin(t)], axis=1
                )
                out.append({"kind": "polygon", "rings": [ring], "n0": n0, "height": WEAR_HEIGHT})
            else:
                out.append(
                    {"kind": "cylinder", "centre": [ca, cb], "n0": n0, "radius": radius,
                     "depth": WEAR_HEIGHT}
                )  # fmt: skip
    elif kind == "edge_wear":
        width = float(item.get("width") or 0.05)
        for side in sides_of(item.get("sides", item.get("side")), inner_a, inner_b):
            lo, hi = side_band(side, inner_a, inner_b, reach_a, reach_b, CUE_GAP, CUE_GAP + width)
            out.append(_box(lo, hi, n0, n0 + WEAR_HEIGHT))
    elif kind in ("scuff_arcs", "arcs"):
        arc = {**item, "type": "arc_marks", "style": "arc", "height": WEAR_HEIGHT}
        arc.setdefault("stroke", 0.04)
        arc.setdefault("count", 2)
        arc.setdefault("radius", 0.7)
        out.extend(arc_marks_primitives(arc, inner_a, inner_b, reach_a, reach_b, n0))
    elif kind == "crack":
        length = float(item.get("length") or 1.2)
        stroke = float(item.get("stroke") or 0.03)
        for side, (ca, cb) in _point_anchors(item, inner_a, inner_b, offset, named=True):
            along = np.array([1.0, 0.0]) if side in ("top", "bottom") else np.array([0.0, 1.0])
            across = np.array([-along[1], along[0]])
            steps = np.linspace(-length / 2.0, length / 2.0, 7)
            zig = np.array([0.0, 0.08, -0.05, 0.06, -0.07, 0.04, 0.0]) * length * 0.25
            centre_line = np.array([ca, cb]) + steps[:, None] * along + zig[:, None] * across
            ring = np.vstack(
                [centre_line + across * stroke / 2.0, (centre_line - across * stroke / 2.0)[::-1]]
            )
            if eg.ring_signed_area(ring) < 0:
                ring = ring[::-1]
            out.append({"kind": "polygon", "rings": [ring], "n0": n0, "height": WEAR_HEIGHT})
    elif kind == "drips":
        drip = {**item, "type": "arc_marks", "style": "straight", "height": WEAR_HEIGHT}
        drip.setdefault("count", 3)
        drip.setdefault("length", 0.18)
        drip.setdefault("pitch", 0.09)
        drip.setdefault("stroke", 0.03)
        out.extend(arc_marks_primitives(drip, inner_a, inner_b, reach_a, reach_b, n0))
    return out


# --------------------------------------------------------------------------------------------
# Bounding boxes and the side-view (floor) frame
# --------------------------------------------------------------------------------------------


def primitive_bbox(prim: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """``(lo, hi)`` plane-local bounds of any primitive kind (v1 and new)."""
    kind = prim["kind"]
    if kind == "box":
        return np.asarray(prim["lo"], dtype=np.float64), np.asarray(prim["hi"], dtype=np.float64)
    if kind == "polygon":
        pts = np.vstack([np.asarray(r, dtype=np.float64) for r in prim["rings"]])
        n0 = float(prim["n0"])
        return (
            np.array([pts[:, 0].min(), pts[:, 1].min(), n0]),
            np.array([pts[:, 0].max(), pts[:, 1].max(), n0 + float(prim["height"])]),
        )
    if kind == "rod":
        p0, p1 = np.asarray(prim["p0"], dtype=np.float64), np.asarray(prim["p1"], dtype=np.float64)
        r = float(prim["radius"])
        return np.minimum(p0, p1) - r, np.maximum(p0, p1) + r
    if kind == "model":
        ca, cb = prim["centre"]
        length, width = (float(v) for v in prim["size"])
        yaw = math.radians(float(prim.get("yaw_deg") or 0.0))
        ha = abs(length / 2.0 * math.cos(yaw)) + abs(width / 2.0 * math.sin(yaw))
        hb = abs(length / 2.0 * math.sin(yaw)) + abs(width / 2.0 * math.cos(yaw))
        n0 = float(prim["n0"])
        return np.array([ca - ha, cb - hb, n0]), np.array([ca + ha, cb + hb, n0 + prim["height"]])
    ca, cb = prim["centre"]
    n0 = float(prim["n0"])
    if kind == "lathe":
        r, top = float(prim["radius"]), float(prim["height"])
    elif kind == "torus":
        r = float(prim["major"]) + float(prim["minor"])
        top = 2.0 * float(prim["minor"])
    elif kind == "ellipsoid":
        r, top = float(prim["radius"]), float(prim["height"])
    else:  # cylinder
        r, top = float(prim["radius"]), float(prim["depth"])
    return np.array([ca - r, cb - r, n0]), np.array([ca + r, cb + r, n0 + top])


def box_proxy(prim: dict[str, Any], transform: Callable | None = None) -> dict[str, Any]:
    """A ``box`` primitive spanning the bounds of ``prim`` (for ``eg.cue_intrudes``)."""
    lo, hi = primitive_bbox(prim)
    if transform is not None:
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                            for z in (lo[2], hi[2])])  # fmt: skip
        corners = transform(corners)
        lo, hi = corners.min(axis=0), corners.max(axis=0)
    return {"kind": "box", "lo": lo.tolist(), "hi": hi.tolist(), "bevel": 0.0}


def floor_frame(floor_b: float, n_front: float) -> Callable[[np.ndarray], np.ndarray]:
    """Map standing-frame points (``n`` up) onto a side view's floor slab.

    In a side view the play plane is vertical: image-up is ``+b`` and ``+n`` points at the
    camera. A cue built with ``n`` as "up" is rotated so its up becomes ``+b`` (standing on the
    floor at ``b = floor_b``) and its depth axis runs away from the camera (``-n``), placed
    ``n_front`` in front of the plane. A proper rotation (det +1), never an axis swap, so face
    normals keep pointing outward.
    """
    rot = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])
    shift = np.array([0.0, floor_b, n_front])

    def transform(points: np.ndarray) -> np.ndarray:
        return np.asarray(points, dtype=np.float64).reshape(-1, 3) @ rot.T + shift

    return transform


def floor_margin_item(
    item: dict[str, Any], half_a: float, gap: float
) -> tuple[list[dict[str, Any]], str]:
    """Primitives of a side-view margin item in the standing frame, plus which margin.

    The item stands beside the play area (``|a| > half_a + gap``) on the floor slab; its
    footprint runs along ``b'`` (depth, later mapped to ``-n``). Only point-like kinds and rods
    are placed -- strips, ticks and channels belong to a top-down margin (SPEC section 3.1:
    side-view identity comes from the floor slab and the side margins only).
    """
    kind = str(item.get("type"))
    side = "left" if str(item.get("side", item.get("sides", "right"))).startswith("l") else "right"
    sign = -1.0 if side == "left" else 1.0
    inner = 0.0
    if kind in ("lathe", "cone"):
        prims = (lathe_primitives if kind == "lathe" else cone_primitives)(
            {**item, "corner": None, "side": "top", "along": 0.0}, inner, inner, 0.0
        )
    elif kind == "model_instance":
        prims = model_instance_primitives(
            {**item, "corner": None, "side": "top", "along": 0.0, "offset": 0.0}, inner, inner, 0.0
        )
    elif kind in POINT_KINDS:
        prims = point_item_primitives(
            {**item, "corner": None, "side": "top", "along": 0.0}, inner, inner, 0.0
        )
    elif kind == "rod":
        length = float(item.get("length") or 1.0)
        radius = float(item.get("radius") or 0.04)
        prims = [_box([-radius, -length / 2.0], [radius, length / 2.0], 0.0, 2.0 * radius,
                      bevel=0.8 * radius)]  # fmt: skip
    else:
        return [], side
    # Shift so the item's near edge sits ``gap`` beyond the play area's side edge.
    boxes = [primitive_bbox(p) for p in prims]
    lo = min(b[0][0] for b in boxes)
    hi = max(b[1][0] for b in boxes)
    extent = hi - lo
    da = sign * (half_a + gap + extent / 2.0) - (lo + hi) / 2.0
    # Centre the item's depth on b' = 0 so the caller can set how far in front of the plane it
    # stands from its own depth extent.
    db = -(min(b[0][1] for b in boxes) + max(b[1][1] for b in boxes)) / 2.0
    return [_translate(p, da, db) for p in prims], side


def _translate(prim: dict[str, Any], da: float, db: float) -> dict[str, Any]:
    out = dict(prim)
    if prim["kind"] == "box":
        out["lo"] = [prim["lo"][0] + da, prim["lo"][1] + db, prim["lo"][2]]
        out["hi"] = [prim["hi"][0] + da, prim["hi"][1] + db, prim["hi"][2]]
    elif prim["kind"] == "polygon":
        out["rings"] = [np.asarray(r, dtype=np.float64) + np.array([da, db]) for r in prim["rings"]]
    elif prim["kind"] == "rod":
        out["p0"] = [prim["p0"][0] + da, prim["p0"][1] + db, prim["p0"][2]]
        out["p1"] = [prim["p1"][0] + da, prim["p1"][1] + db, prim["p1"][2]]
    else:
        out["centre"] = [prim["centre"][0] + da, prim["centre"][1] + db]
    return out


def shade_rgb(rgb: Any, factor: float) -> list[int]:
    """Scale an sRGB colour in linear light (the channel floor keeps a near-black visible)."""
    lin = np.asarray(eg.srgb_to_linear(rgb), dtype=np.float64) * float(factor)
    lin = np.clip(lin, 0.0, 1.0)
    srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return [int(round(float(c) * 255.0)) for c in srgb]
