#!/usr/bin/env python3
"""Pure-numpy tables and geometry for the real-v2 procedural objects (no ``bpy``).

Everything ``real_objects.py`` needs that can be unit-tested without Blender lives here: the
procedural catalogue (real sizes, kinds, finishes -- SPEC real-v2 section 1), the kit member
tables (PILOT ``kit_members_required``), the sRGB conversion the lifted ``rr`` helpers were
missing, lathe profiles, feature layouts (studs, finger holes, car parts, crate trims), the
answer-mark carrier rules of SPEC section 4.3 and a connected-component count for the ID-pass
smoke check.

Every layout function returns geometry that stays inside the footprint it was given -- the v1
``_Cylinder`` rule ("the widest band *is* the footprint", SPEC D2) -- and the tests check that
bound directly rather than trusting the recipe.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

import engine_geometry as eg
import numpy as np
import rich_geometry as rg

PROC_PREFIX = "proc:"

# Finishes (SPEC section 1 "Materials"): answer surfaces are roughness 0.35-0.6, metallic 0,
# clear coat <= 0.1. D11 pins the billiard ball at 0.35 with no coat.
ROUGHNESS_FLOOR = 0.35
COAT_MAX = 0.1
BILLIARD_ROUGHNESS = 0.35

# LEGO part geometry (real millimetres; ratios against the 8 mm pitch, as in rr).
LEGO_STUD_PITCH_MM = 8.0
LEGO_STUD_DIAMETER_MM = 4.8
LEGO_STUD_HEIGHT_MM = 1.7  # SPEC section 1: "stud grid O4.8 x 1.7 mm at 8 mm pitch"
LEGO_BRICK_HEIGHT_MM = 9.6
LEGO_STUD_RADIUS_RATIO = LEGO_STUD_DIAMETER_MM / LEGO_STUD_PITCH_MM / 2.0
LEGO_STUD_HEIGHT_RATIO = LEGO_STUD_HEIGHT_MM / LEGO_STUD_PITCH_MM
LEGO_BRICK_HEIGHT_RATIO = LEGO_BRICK_HEIGHT_MM / LEGO_STUD_PITCH_MM
LEGO_MAX_STUDS = 64  # a brick, never a baseplate; the baseplate is an environment structure

# Bowling ball (SPEC section 1: "3 finger holes 30 deg off axis"; asset-sourcing section 3:
# O25 x 30 mm on a O218 mm ball).
BOWLING_DIAMETER_MM = 218.0
BOWLING_HOLE_DIAMETER_MM = 25.0
BOWLING_HOLE_DEPTH_MM = 30.0
BOWLING_CLUSTER_TILT_DEG = 30.0

# Billiard number spot: white disc O20 mm on a O57.15 mm ball (asset-sourcing section 3).
BILLIARD_DIAMETER_MM = 57.15
BILLIARD_SPOT_DIAMETER_MM = 20.0

# SPEC section 4.3 (3): a rim carrier is 1-2 stroke widths of the opposite lightness, waived
# only when the predictor clears dL* >= 20 or dE00 >= 40.
CARRIER_WAIVE_DELTA_L = 20.0
CARRIER_WAIVE_DE00 = 40.0
RIM_STROKE_FACTOR = 1.5
RIM_MIN_PX = 2  # a 1 px rim vanishes under the pixel filter (archetypes.LINE_BOLD_MAX_PX)
RIM_MAX_PX = 12
RIM_LIGHT_RGB = (236, 232, 220)  # the v1 halo colours (interface doc section 4, Answer marks)
RIM_DARK_RGB = (30, 29, 28)
PLATE_MARGIN_FRACTION = 0.2  # DecalPrint's card margin rule
PLATE_MARGIN_MIN_PX = 2
PLATE_MARGIN_MAX_PX = 12


# --------------------------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------------------------


def srgb_to_linear(rgb255: Sequence[float]) -> tuple[float, float, float]:
    """8-bit sRGB to scene-linear -- the fix PILOT ``fix_on_lift`` asks for.

    ``rr.rgb()`` divides by 255 and stops, so every colour authored through it lands in a
    Blender socket about a stop too light in the mid-tones; the whole 10k-line file is authored
    in that space and stays that way, but nothing lifted from it may keep the defect.
    """
    return eg.srgb_to_linear(rgb255)


def cie_lightness(rgb255: Sequence[float]) -> float:
    """CIE L* of an sRGB triple (D65, 2 deg)."""
    r, g, b = srgb_to_linear(rgb255)
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    f = y ** (1.0 / 3.0) if y > 216.0 / 24389.0 else (841.0 / 108.0) * y + 4.0 / 29.0
    return float(116.0 * f - 16.0)


# --------------------------------------------------------------------------------------------
# Catalogue
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ObjectSpec:
    """What the builders need to know about one procedural object.

    Attributes:
        key: Object key (``configs/bench500/objects/<key>.json``; archetype ``proc:<key>``).
        kind: ``solid | flat_item | mark | light | kit``.
        size_axis: Which footprint measure ``size_m`` describes: ``diameter`` (disc objects),
            ``short`` / ``long`` (rect objects), ``stroke`` (line objects), ``none``.
        size_m: Nominal real size along that axis, metres (SPEC section 2.1 ``size_m.nominal``).
        height_ratio: Height over the footprint short side (replaces ``height_rule``).
        roughness: Principled roughness of the colourable surface.
        coat_max: Clear-coat cap (D11 makes it 0 for the billiard ball).
        footprint: Shape classes the object takes, per camera.
        colourable: Whether the ``keep_hue`` tint has a surface to land on.
        carrier: Default contrast carrier of a mark/light (``none | rim | plate``).
        members: Kit members by shape class (kits only).
    """

    key: str
    kind: str
    size_axis: str
    size_m: float
    height_ratio: float
    roughness: float
    coat_max: float = COAT_MAX
    footprint: dict[str, tuple[str, ...]] = field(default_factory=dict)
    colourable: bool = True
    carrier: str = "none"
    members: dict[str, str] = field(default_factory=dict)

    @property
    def archetype(self) -> str:
        """Registry name."""
        return PROC_PREFIX + self.key

    def to_dict(self) -> dict[str, object]:
        """Serialisable record (``render.json.objects[]``)."""
        return {
            "key": self.key,
            "archetype": self.archetype,
            "kind": self.kind,
            "size_axis": self.size_axis,
            "size_m": self.size_m,
            "height_ratio": self.height_ratio,
            "roughness": self.roughness,
            "coat_max": self.coat_max,
            "footprint": {k: list(v) for k, v in self.footprint.items()},
            "colourable": self.colourable,
            "carrier": self.carrier,
            "members": dict(self.members),
        }


DISC = ("disc", "dot")
RING = ("ring",)
RECT = ("rect", "square")
LINE = ("line", "polyline", "curve", "arrow")
ANY_FILLED = ("disc", "dot", "square", "rect", "triangle", "polygon", "region", "arrow", "ring")
ANY_MASK = ANY_FILLED + ("line", "polyline", "curve", "text", "grid")

_TD_OL_S = ("top_down", "oblique_low", "side")


def _fp(*classes: str, cameras: Sequence[str] = _TD_OL_S) -> dict[str, tuple[str, ...]]:
    return {camera: tuple(classes) for camera in cameras}


CATALOGUE: dict[str, ObjectSpec] = {
    spec.key: spec
    for spec in (
        # -- solids (SPEC section 1 procedural catalogue) ---------------------------------
        ObjectSpec(
            "billiard_ball", "solid", "diameter", 0.05715, 1.0, BILLIARD_ROUGHNESS, 0.0, _fp(*DISC)
        ),
        ObjectSpec("bowling_ball", "solid", "diameter", 0.218, 1.0, 0.35, 0.0, _fp(*DISC)),
        ObjectSpec("plain_ball", "solid", "diameter", 0.070, 1.0, 0.5, 0.0, _fp(*DISC)),
        ObjectSpec(
            "hockey_puck",
            "solid",
            "diameter",
            0.076,
            0.33,
            0.6,
            COAT_MAX,
            {"top_down": DISC, "oblique_low": DISC, "side": RECT},
        ),
        ObjectSpec("wood_block", "solid", "short", 0.040, 1.0, 0.5, COAT_MAX, _fp(*RECT)),
        ObjectSpec("stage_crate", "solid", "short", 0.60, 1.0, 0.5, COAT_MAX, _fp(*RECT)),
        ObjectSpec("o_ring", "solid", "diameter", 0.050, 0.0, 0.6, 0.0, _fp(*RING)),
        ObjectSpec("hoop", "solid", "diameter", 0.130, 0.0, 0.6, 0.0, _fp(*RING)),
        ObjectSpec("donut", "solid", "diameter", 0.090, 0.35, 0.4, COAT_MAX, _fp(*RING)),
        ObjectSpec("push_pin", "solid", "diameter", 0.010, 0.8, 0.4, COAT_MAX, _fp(*DISC)),
        ObjectSpec("rod", "solid", "stroke", 0.012, 1.0, 0.4, COAT_MAX, _fp(*LINE)),
        ObjectSpec("toy_car", "solid", "long", 0.180, 0.31, 0.4, COAT_MAX, _fp("rect")),
        ObjectSpec("robot_vacuum", "solid", "diameter", 0.330, 0.27, 0.45, COAT_MAX, _fp(*DISC)),
        ObjectSpec(
            "lego_brick",
            "solid",
            "short",
            0.0158,
            LEGO_BRICK_HEIGHT_RATIO / 2.0,
            0.35,
            COAT_MAX,
            _fp(*RECT),
        ),
        # -- natural-2500 pilot objects: one per shape class (docs/natural-2500) ------------
        ObjectSpec("poker_chip", "solid", "diameter", 0.039, 0.0846, 0.5, COAT_MAX, _fp(*DISC)),
        ObjectSpec("scrabble_tile", "solid", "short", 0.0185, 0.2162, 0.5, COAT_MAX, _fp(*RECT)),
        ObjectSpec(
            "domino_tile_heritage", "solid", "long", 0.048, 0.3125, 0.45, COAT_MAX, _fp(*RECT)
        ),
        ObjectSpec(
            "give_way_sign",
            "solid",
            "diameter",  # the equivalent-disc diameter: a triangle fits no min-area rect
            0.9,
            0.15,
            0.5,
            COAT_MAX,
            _fp("triangle", "polygon"),
        ),
        ObjectSpec("hex_nut", "solid", "diameter", 0.030, 0.15, 0.45, 0.0, _fp("polygon", "disc")),
        ObjectSpec("jar_band", "solid", "diameter", 0.070, 0.2, 0.45, COAT_MAX, _fp(*RING)),
        # A hex pencil rests on a flat, so its height is the across-corners x sin 60.
        ObjectSpec("pencil", "solid", "long", 0.175, 0.866, 0.4, COAT_MAX, _fp(*LINE)),
        ObjectSpec("steel_washer", "solid", "diameter", 0.021, 0.2, 0.4, 0.0, _fp(*DISC)),
        ObjectSpec(
            "chessboard", "structure", "long", 0.50, 0.15, 0.5, COAT_MAX, _fp("grid", "square")
        ),
        ObjectSpec(
            "house_number",
            "flat_item",
            "long",
            0.10,
            0.15,
            0.5,
            COAT_MAX,
            _fp("digit", "numeral", "text"),
        ),
        ObjectSpec("ball_bearing", "solid", "diameter", 0.008, 1.0, 0.35, 0.0, _fp(*DISC)),
        ObjectSpec("beaker", "solid", "diameter", 0.070, 1.2857, 0.45, COAT_MAX, _fp(*DISC)),
        # -- flat items (SPEC section 4.3 (1): tape_strip promoted; cards) --------------------
        ObjectSpec("tape_strip", "flat_item", "stroke", 0.025, 0.0, 0.55, 0.0, _fp(*LINE, "rect")),
        ObjectSpec("label_card", "flat_item", "short", 0.074, 0.0, 0.7, 0.0, _fp(*RECT)),
        ObjectSpec(
            "printed_card", "mark", "none", 0.105, 0.0, 0.8, 0.0, _fp(*ANY_MASK), carrier="plate"
        ),
        # -- marks (decal_paint + carrier, SPEC section 4.3 (3)) -----------------------------
        ObjectSpec(
            "chalk_trail", "mark", "none", 0.0, 0.0, 0.9, 0.0, _fp(*ANY_MASK), carrier="rim"
        ),
        ObjectSpec("chalk_dot", "mark", "none", 0.0, 0.0, 0.9, 0.0, _fp(*ANY_MASK), carrier="rim"),
        ObjectSpec(
            "chalk_arrow", "mark", "none", 0.0, 0.0, 0.9, 0.0, _fp(*ANY_MASK), carrier="rim"
        ),
        ObjectSpec(
            "marker_trail", "mark", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK), carrier="rim"
        ),
        ObjectSpec("paint_ring", "mark", "none", 0.0, 0.0, 0.6, 0.0, _fp(*ANY_MASK), carrier="rim"),
        # -- lights (emissive-ink path, SPEC section 4.3 (2)) --------------------------------
        ObjectSpec("led_ring", "light", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK)),
        ObjectSpec("led_dot", "light", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK)),
        ObjectSpec("led_line", "light", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK)),
        ObjectSpec("light_pool", "light", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK)),
        ObjectSpec(
            "led_sign", "light", "none", 0.0, 0.0, 0.5, 0.0, _fp(*ANY_MASK), carrier="plate"
        ),
        # -- kit members -------------------------------------------------------------------
        ObjectSpec("cookie_round", "flat_item", "diameter", 0.070, 0.12, 0.4, COAT_MAX, _fp(*DISC)),
        ObjectSpec(
            "cookie_cutout",
            "flat_item",
            "short",
            0.070,
            0.10,
            0.4,
            COAT_MAX,
            _fp("square", "triangle", "polygon", "rect", "arrow"),
        ),
        ObjectSpec("cookie_ring", "flat_item", "diameter", 0.080, 0.10, 0.4, COAT_MAX, _fp(*RING)),
        ObjectSpec("foam_cutout", "flat_item", "short", 0.100, 0.05, 0.7, 0.0, _fp(*ANY_FILLED)),
        ObjectSpec(
            "sign_blank",
            "flat_item",
            "short",
            0.750,
            0.003,
            0.45,
            COAT_MAX,
            _fp("disc", "dot", "triangle", "square", "polygon", "rect"),
        ),
        ObjectSpec("wooden_disc", "solid", "diameter", 0.040, 0.5, 0.5, COAT_MAX, _fp(*DISC)),
        ObjectSpec("wooden_plank", "solid", "short", 0.040, 0.5, 0.5, COAT_MAX, _fp("rect")),
        ObjectSpec(
            "wooden_wedge", "solid", "short", 0.040, 0.5, 0.5, COAT_MAX, _fp("triangle", "polygon")
        ),
        # -- kits (SPEC section 2.1: members resolved per bound layer's shape_class) ---------
        ObjectSpec(
            "cookie_kit",
            "kit",
            "none",
            0.070,
            0.0,
            0.4,
            COAT_MAX,
            members={
                "disc": "cookie_round",
                "dot": "cookie_round",
                "square": "cookie_cutout",
                "triangle": "cookie_cutout",
                "polygon": "cookie_cutout",
                "rect": "cookie_cutout",
                "ring": "cookie_ring",
            },
        ),
        ObjectSpec(
            "foam_cutout_kit",
            "kit",
            "none",
            0.100,
            0.0,
            0.7,
            0.0,
            members={c: "foam_cutout" for c in ANY_FILLED},
        ),
        ObjectSpec(
            "sign_blank_kit",
            "kit",
            "none",
            0.750,
            0.0,
            0.45,
            COAT_MAX,
            members={
                c: "sign_blank" for c in ("disc", "dot", "triangle", "square", "polygon", "rect")
            },
        ),
        ObjectSpec(
            "wooden_block_kit",
            "kit",
            "none",
            0.040,
            0.0,
            0.5,
            COAT_MAX,
            members={
                "disc": "wooden_disc",
                "dot": "wooden_disc",
                "square": "wood_block",
                "rect": "wooden_plank",
                "triangle": "wooden_wedge",
                "polygon": "wooden_wedge",
            },
        ),
    )
}

KITS: dict[str, dict[str, str]] = {k: dict(v.members) for k, v in CATALOGUE.items() if v.members}


def kit_member(kit: str, shape_class: str) -> str | None:
    """Object key of the kit member that builds this shape class (None when uncovered)."""
    members = KITS.get(kit)
    if not members:
        return None
    classes = [c.strip() for c in str(shape_class).split("|")]
    keys = {members.get(c) for c in classes}
    if None in keys or not keys:
        # A union element must be covered by every class it names (SPEC section 2.1).
        return None
    if len(keys) > 1:
        # Different members per class: the compiler binds per layer, so a single layer's class
        # decides; a multi-class request without a common member is answered by its first class.
        return members[classes[0]]
    return keys.pop()


def catalogue_keys(kind: str | None = None) -> list[str]:
    """Object keys, optionally of one kind, in catalogue order."""
    return [k for k, v in CATALOGUE.items() if kind is None or v.kind == kind]


def mm_scale(extent_world: float, size_m: float) -> float:
    """World units per millimetre when ``extent_world`` represents ``size_m`` metres.

    The anchor object is master (SPEC D6): a feature authored in real millimetres (a stud, a
    finger hole, a bevel) is sized from the footprint the state gives and the metres the
    descriptor gives, never from the environment.
    """
    if extent_world <= 0 or size_m <= 0:
        raise ValueError(f"mm_scale needs positive extents, got {extent_world}, {size_m}")
    return extent_world / (size_m * 1000.0)


# --------------------------------------------------------------------------------------------
# Lathe profiles ([r, n] from the bottom axis point to the top axis point; max r == radius)
# --------------------------------------------------------------------------------------------


def _finish(pts: list[list[float]], radius: float) -> np.ndarray:
    prof = np.asarray(pts, dtype=np.float64)
    prof[:, 0] = np.clip(prof[:, 0], 0.0, radius)
    prof[0, 0] = 0.0
    prof[-1, 0] = 0.0
    keep = np.ones(len(prof), dtype=bool)
    keep[1:] = np.any(np.abs(np.diff(prof, axis=0)) > 1e-12, axis=1)
    return prof[keep]


def _arc(centre: tuple[float, float], radii: tuple[float, float], a0: float, a1: float) -> list:
    t = np.radians(np.linspace(a0, a1, 7))
    return np.stack(
        [centre[0] + radii[0] * np.cos(t), centre[1] + radii[1] * np.sin(t)], 1
    ).tolist()


def vacuum_profile(radius: float, depth: float) -> np.ndarray:
    """Robot vacuum: a bumper band at the full radius, a stepped-in lid with a filleted edge."""
    big_r, d = float(radius), float(depth)
    band = 0.45 * d
    step = 0.97 * big_r
    f = min(0.12 * d, 0.06 * big_r)
    pts = [
        [0.0, 0.0],
        [big_r - 0.02 * big_r, 0.0],
        [big_r, 0.02 * d],
        [big_r, band],
        [step, band + 0.02 * d],
        *_arc((step - f, d - f), (f, f), 0.0, 90.0),
        [0.0, d],
    ]
    return _finish(pts, big_r)


def pin_head_profile(radius: float, depth: float) -> np.ndarray:
    """Push-pin head: a flange at the full radius, a waist, a domed cap; the pin is in the board."""
    big_r, d = float(radius), float(depth)
    pts = [
        [0.0, 0.0],
        [big_r, 0.0],
        [big_r, 0.22 * d],
        [0.55 * big_r, 0.30 * d],
        [0.55 * big_r, 0.62 * d],
        [0.92 * big_r, 0.70 * d],
        *_arc((0.0, 0.70 * d), (0.92 * big_r, 0.30 * d), 0.0, 90.0),
    ]
    return _finish(pts, big_r)


def biscuit_profile(radius: float, depth: float) -> np.ndarray:
    """Round iced biscuit: a domed edge reaching the full radius at a third of its height."""
    big_r, d = float(radius), float(depth)
    pts = [
        [0.0, 0.0],
        [0.92 * big_r, 0.0],
        *_arc((0.92 * big_r, 0.35 * d), (0.08 * big_r, 0.35 * d), -90.0, 0.0),
        *_arc((0.92 * big_r, 0.35 * d), (0.08 * big_r, 0.65 * d), 0.0, 90.0),
        [0.0, d],
    ]
    return _finish(pts, big_r)


def wooden_disc_profile(radius: float, depth: float) -> np.ndarray:
    """Turned wooden disc: 2 mm-class chamfers top and bottom."""
    big_r, d = float(radius), float(depth)
    c = min(0.2 * d, 0.06 * big_r)
    pts = [[0.0, 0.0], [big_r - c, 0.0], [big_r, c], [big_r, d - c], [big_r - c, d], [0.0, d]]
    return _finish(pts, big_r)


PROFILES = {
    "vacuum": vacuum_profile,
    "pin_head": pin_head_profile,
    "biscuit": biscuit_profile,
    "wooden_disc": wooden_disc_profile,
}


def profile(kind: str, radius: float, depth: float) -> np.ndarray:
    """A named profile from this module or ``engine_geometry.turned_profile``."""
    if kind in PROFILES:
        return PROFILES[kind](radius, depth)
    return eg.turned_profile(kind, radius, depth)


# --------------------------------------------------------------------------------------------
# Feature layouts
# --------------------------------------------------------------------------------------------


@dataclass
class StudLayout:
    """Stud grid fitted to a rect top (asset-sourcing section 3: "fitted to the rect")."""

    positions: np.ndarray  # (N, 2) centres about the rect centre, long axis first
    pitch: float
    radius: float
    height: float
    count: tuple[int, int]

    def to_dict(self) -> dict[str, object]:
        """Record."""
        return {
            "count": list(self.count),
            "pitch": self.pitch,
            "radius": self.radius,
            "height": self.height,
        }


def stud_layout(
    long: float, short: float, pitch_nominal: float, *, max_studs: int = LEGO_MAX_STUDS
) -> StudLayout:
    """Studs on the real pitch, then fitted so the grid covers the rect exactly.

    The pitch is what makes the domain read as itself (rr's measured note on O-24), so the
    grid keeps the nominal count along each axis and stretches the spacing to the rect rather
    than leaving a bare margin; stud radius and height follow the smaller fitted pitch so no
    stud crosses the rect edge.
    """
    if long <= 0 or short <= 0 or pitch_nominal <= 0:
        raise ValueError("stud_layout needs positive sizes")
    n_long = max(1, int(round(long / pitch_nominal)))
    n_short = max(1, int(round(short / pitch_nominal)))
    while n_long * n_short > max_studs:
        if n_long >= n_short and n_long > 1:
            n_long -= 1
        elif n_short > 1:
            n_short -= 1
        else:
            break
    pitch_long, pitch_short = long / n_long, short / n_short
    pitch = min(pitch_long, pitch_short)
    xs = (np.arange(n_long) + 0.5) * pitch_long - long / 2.0
    ys = (np.arange(n_short) + 0.5) * pitch_short - short / 2.0
    grid = np.stack(np.meshgrid(xs, ys, indexing="ij"), axis=-1).reshape(-1, 2)
    return StudLayout(
        positions=grid,
        pitch=pitch,
        radius=LEGO_STUD_RADIUS_RATIO * pitch,
        height=LEGO_STUD_HEIGHT_RATIO * pitch,
        count=(n_long, n_short),
    )


@dataclass
class FingerHole:
    """One finger hole on a sphere, in the sphere's own frame."""

    direction: np.ndarray  # unit vector from the centre to the hole mouth
    radius: float
    depth: float

    def to_dict(self) -> dict[str, object]:
        """Record."""
        return {"direction": self.direction.tolist(), "radius": self.radius, "depth": self.depth}


def finger_holes(
    ball_radius: float,
    *,
    size_m: float = BOWLING_DIAMETER_MM / 1000.0,
    tilt_deg: float = BOWLING_CLUSTER_TILT_DEG,
) -> list[FingerHole]:
    """Three finger holes clustered ``tilt_deg`` off the view axis (``+n``), toward ``+b``.

    Real spacing on a O218 ball: finger holes 26 mm apart, the thumb 54 mm below their line.
    The hole mouths are all on the side away from the camera's tilt direction so a top-down
    camera sees them as three dark dots near the rim and an oblique camera sees them foreshort-
    ened, never as a hole staring straight up (vocabulary section 2.1 "keep them camera-away").
    """
    scale = mm_scale(2.0 * ball_radius, size_m)
    hole_r = 0.5 * BOWLING_HOLE_DIAMETER_MM * scale
    depth = BOWLING_HOLE_DEPTH_MM * scale
    t = math.radians(tilt_deg)
    centre = np.array([0.0, math.sin(t), math.cos(t)])
    e_a = np.array([1.0, 0.0, 0.0])
    e_up = np.cross(centre, e_a)  # tangent, toward +b at the cluster centre
    offsets_mm = ((-13.0, 14.0), (13.0, 14.0), (0.0, -40.0))
    holes = []
    for dx, dy in offsets_mm:
        d = centre + (dx * scale / ball_radius) * e_a + (dy * scale / ball_radius) * e_up
        holes.append(FingerHole(d / np.linalg.norm(d), hole_r, depth))
    return holes


@dataclass
class Box:
    """Axis-aligned box in the object's frame, ``centre`` and full ``size`` (a, b, n)."""

    name: str
    centre: tuple[float, float, float]
    size: tuple[float, float, float]
    slot: int  # material slot

    def extent(self) -> tuple[float, float]:
        """Max |a| and |b| the box reaches."""
        return abs(self.centre[0]) + self.size[0] / 2, abs(self.centre[1]) + self.size[1] / 2


@dataclass
class Wheel:
    """Cylinder whose axis lies along ``b`` (a wheel seen from above is its tread)."""

    name: str
    centre: tuple[float, float, float]
    radius: float
    width: float
    slot: int

    def extent(self) -> tuple[float, float]:
        """Max |a| and |b| the cylinder reaches."""
        return abs(self.centre[0]) + self.radius, abs(self.centre[1]) + self.width / 2


CAR_SLOT_PAINT, CAR_SLOT_GLASS, CAR_SLOT_TYRE, CAR_SLOT_TRIM = 0, 1, 2, 3


def car_layout(length: float, width: float) -> list[Box | Wheel]:
    """Toy car inside a ``length x width`` rect: chassis, cabin, glazing, lamps, four wheels.

    Lifted from ``rr.make_car`` -- a bonnet, a glazed cabin, a boot and four tyres poking past
    the body sides are what make an overhead silhouette read as a vehicle -- with one change:
    rr's wheels stood at 0.55 of the width, outside the rect, and here the body is narrowed to
    0.86 of the width so the tyres still show past its sides while the union stays inside the
    footprint (the ``_Cylinder`` rule; asset-sourcing section 3 "4 wheel cylinders inside the
    rect"). Heights are fractions of the length: 0.31 overall = a 1:24 die-cast's 55 mm on
    180 mm.
    """
    big_l, big_w = float(length), float(width)
    clearance, body_h, cabin_h = 0.06 * big_l, 0.15 * big_l, 0.10 * big_l
    body_w = 0.86 * big_w
    wheel_r = 0.16 * big_l
    wheel_w = 0.14 * big_w
    z_body = clearance + body_h / 2
    z_cabin = clearance + body_h + cabin_h / 2
    glass_t = 0.02 * big_l
    parts: list[Box | Wheel] = [
        Box("body", (0.0, 0.0, z_body), (big_l, body_w, body_h), CAR_SLOT_PAINT),
        Box(
            "cabin",
            (-0.04 * big_l, 0.0, z_cabin),
            (0.46 * big_l, 0.72 * big_w, cabin_h),
            CAR_SLOT_PAINT,
        ),
        Box(
            "glazing",
            (-0.04 * big_l, 0.0, clearance + body_h + cabin_h + glass_t / 2),
            (0.40 * big_l, 0.62 * big_w, glass_t),
            CAR_SLOT_GLASS,
        ),
        Box(
            "windscreen",
            (0.20 * big_l, 0.0, clearance + body_h + 0.5 * cabin_h),
            (glass_t, 0.60 * big_w, 0.8 * cabin_h),
            CAR_SLOT_GLASS,
        ),
        Box(
            "rear_glass",
            (-0.28 * big_l, 0.0, clearance + body_h + 0.5 * cabin_h),
            (glass_t, 0.56 * big_w, 0.8 * cabin_h),
            CAR_SLOT_GLASS,
        ),
    ]
    for sx in (-1.0, 1.0):
        parts.append(
            Box(
                f"lamp_{'front' if sx > 0 else 'rear'}",
                (sx * (0.5 * big_l - 0.015 * big_l), 0.0, clearance + 0.55 * body_h),
                (0.03 * big_l, 0.66 * body_w, 0.35 * body_h),
                CAR_SLOT_TRIM,
            )
        )
        for sy in (-1.0, 1.0):
            parts.append(
                Wheel(
                    f"wheel_{int(sx > 0)}{int(sy > 0)}",
                    (sx * 0.31 * big_l, sy * 0.43 * big_w, wheel_r),
                    wheel_r,
                    wheel_w,
                    CAR_SLOT_TYRE,
                )
            )
    return parts


CRATE_SLOT_BODY, CRATE_SLOT_TRIM = 0, 1


def crate_layout(long: float, short: float, height: float, trim: float) -> list[Box]:
    """Road case: a laminate body inset by the trim, twelve aluminium edge extrusions flush.

    The trims reach exactly the rect edges so the union silhouette is the footprint; the body
    is inset so the trims read as raised extrusions from any camera.
    """
    big_l, big_s, h, t = float(long), float(short), float(height), float(trim)
    t = min(t, 0.25 * min(big_l, big_s, h))
    boxes = [
        Box("body", (0.0, 0.0, h / 2), (big_l - 2 * t, big_s - 2 * t, h - 2 * t), CRATE_SLOT_BODY)
    ]
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            boxes.append(
                Box(
                    f"post_{int(sx > 0)}{int(sy > 0)}",
                    (sx * (big_l - t) / 2, sy * (big_s - t) / 2, h / 2),
                    (t, t, h),
                    CRATE_SLOT_TRIM,
                )
            )
    for z in (t / 2, h - t / 2):
        tag = "top" if z > h / 2 else "bottom"
        for sy in (-1.0, 1.0):
            boxes.append(
                Box(
                    f"rail_{tag}_b{int(sy > 0)}",
                    (0.0, sy * (big_s - t) / 2, z),
                    (big_l, t, t),
                    CRATE_SLOT_TRIM,
                )
            )
        for sx in (-1.0, 1.0):
            boxes.append(
                Box(
                    f"rail_{tag}_a{int(sx > 0)}",
                    (sx * (big_l - t) / 2, 0.0, z),
                    (t, big_s, t),
                    CRATE_SLOT_TRIM,
                )
            )
    return boxes


def cap_faces(normals: np.ndarray, axis: Sequence[float], half_angle_deg: float) -> np.ndarray:
    """Faces of a sphere whose outward normal lies within ``half_angle_deg`` of ``axis``.

    Used for the billiard number spot: the spot is a second material slot on the shell's own
    faces, so it adds no geometry and cannot leave the footprint disc.
    """
    n = np.asarray(normals, dtype=np.float64).reshape(-1, 3)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    a = np.asarray(axis, dtype=np.float64)
    a = a / max(np.linalg.norm(a), 1e-12)
    return (n @ a) >= math.cos(math.radians(half_angle_deg))


def number_spot_axis(camera: str, ball_radius: float, size_m: float) -> tuple[np.ndarray, float]:
    """Direction and half-angle of the number spot: on the equator, facing away from the camera.

    ``away`` is ``+b`` (image-up: the oblique camera tilts toward image-bottom) dipped 20 deg
    below the equator, so a top-down camera sees the spot edge-on at the rim and an oblique one
    sees it foreshortened -- a pattern the colour gate never reads on a ``free`` ball.
    """
    del camera  # the plane-local frame already has +n toward the camera in both views
    dip = math.radians(20.0)
    axis = np.array([0.0, math.cos(dip), -math.sin(dip)])
    scale = mm_scale(2.0 * ball_radius, size_m)
    half_angle = math.degrees(
        math.asin(min(0.999, 0.5 * BILLIARD_SPOT_DIAMETER_MM * scale / ball_radius))
    )
    return axis, half_angle


def bar_geometry(
    segments: np.ndarray, radius: float, n_centre: float, *, sides: int = 16
) -> tuple[np.ndarray, list[list[int]]]:
    """Round bar along each in-plane segment, extended by ``radius`` at both ends, flat caps.

    ``archetypes.tube_geometry`` adds ball joints that poke ``radius`` past the centre-line ends;
    a dowel has square ends, and extending the bar by the same amount keeps the same overall
    extent as v1's ``rod_rail`` (its rectangles are "extended by half a width").
    """
    all_verts: list[np.ndarray] = []
    all_faces: list[list[int]] = []
    offset = 0
    theta = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    for seg in np.asarray(segments, dtype=np.float64).reshape(-1, 4):
        p = np.array([seg[0], seg[1]])
        q = np.array([seg[2], seg[3]])
        length = float(np.hypot(*(q - p)))
        if length < 1e-9:
            continue
        d = (q - p) / length
        p, q = p - d * radius, q + d * radius
        side = np.array([-d[1], d[0], 0.0])
        up = np.array([0.0, 0.0, 1.0])
        circle = radius * (np.cos(theta)[:, None] * side + np.sin(theta)[:, None] * up)
        start = np.array([p[0], p[1], n_centre]) + circle
        end = np.array([q[0], q[1], n_centre]) + circle
        verts = np.vstack([start, end])
        faces = [list(range(sides - 1, -1, -1)), list(range(sides, 2 * sides))]
        for i in range(sides):
            j = (i + 1) % sides
            faces.append([i, j, sides + j, sides + i])
        all_verts.append(verts)
        all_faces.extend([[offset + v for v in f] for f in faces])
        offset += len(verts)
    if not all_verts:
        return np.zeros((0, 3)), []
    return np.vstack(all_verts), all_faces


def box_geometry(
    centre: Sequence[float], size: Sequence[float]
) -> tuple[np.ndarray, list[list[int]]]:
    """Closed axis-aligned box, outward faces."""
    cx, cy, cz = (float(v) for v in centre)
    hx, hy, hz = (float(v) / 2 for v in size)
    verts = np.array(
        [
            [cx - hx, cy - hy, cz - hz],
            [cx + hx, cy - hy, cz - hz],
            [cx + hx, cy + hy, cz - hz],
            [cx - hx, cy + hy, cz - hz],
            [cx - hx, cy - hy, cz + hz],
            [cx + hx, cy - hy, cz + hz],
            [cx + hx, cy + hy, cz + hz],
            [cx - hx, cy + hy, cz + hz],
        ]
    )
    faces = [
        [3, 2, 1, 0],
        [4, 5, 6, 7],
        [0, 1, 5, 4],
        [1, 2, 6, 5],
        [2, 3, 7, 6],
        [3, 0, 4, 7],
    ]
    return verts, faces


def wheel_geometry(
    centre: Sequence[float], radius: float, width: float, *, segments: int = 24
) -> tuple[np.ndarray, list[list[int]]]:
    """Closed cylinder whose axis lies along ``b`` (a wheel), centred at ``centre``."""
    cx, cy, cz = (float(v) for v in centre)
    theta = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    ring = np.stack([cx + radius * np.cos(theta), cz + radius * np.sin(theta)], axis=1)
    verts = np.zeros((2 * segments, 3))
    verts[:segments, 0], verts[:segments, 2] = ring[:, 0], ring[:, 1]
    verts[:segments, 1] = cy - width / 2
    verts[segments:, 0], verts[segments:, 2] = ring[:, 0], ring[:, 1]
    verts[segments:, 1] = cy + width / 2
    faces = [list(range(segments)), list(range(2 * segments - 1, segments - 1, -1))]
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([j, i, segments + i, segments + j])
    return verts, faces


# --------------------------------------------------------------------------------------------
# Answer-mark carriers (SPEC section 4.3)
# --------------------------------------------------------------------------------------------


def carrier_waived(delta_l: float | None, de00: float | None) -> bool:
    """Whether the compile-time predictor clears the mark without a carrier."""
    if delta_l is not None and float(delta_l) >= CARRIER_WAIVE_DELTA_L:
        return True
    return de00 is not None and float(de00) >= CARRIER_WAIVE_DE00


def rim_px(stroke_px: float) -> int:
    """Rim width in state pixels: 1-2 stroke widths, never sub-filter, never a plate."""
    return int(
        np.clip(round(RIM_STROKE_FACTOR * max(float(stroke_px), 1.0)), RIM_MIN_PX, RIM_MAX_PX)
    )


def rim_rgb(
    ink_rgb: Sequence[float], ground_rgb: Sequence[float] | None = None
) -> tuple[int, int, int]:
    """Rim colour of the opposite lightness -- to the ground when known, else to the ink.

    A carrier is only asked for when the ink sits near the ground's lightness, so the two
    readings agree whenever it matters; the ground read is the v1 halo rule (light on a ground
    below L* 50, else dark).
    """
    reference = ground_rgb if ground_rgb is not None else ink_rgb
    return RIM_LIGHT_RGB if cie_lightness(reference) < 50.0 else RIM_DARK_RGB


def plate_margin_px(box: tuple[int, int, int, int]) -> int:
    """Plate carrier margin around a glyph crop (DecalPrint's card rule)."""
    x0, y0, x1, y1 = box
    return int(
        np.clip(
            round(PLATE_MARGIN_FRACTION * min(x1 - x0 + 1, y1 - y0 + 1)),
            PLATE_MARGIN_MIN_PX,
            PLATE_MARGIN_MAX_PX,
        )
    )


def plate_rgb(ink_rgb: Sequence[float], *, lit: bool = False) -> tuple[int, int, int]:
    """Plate colour: paper under a printed mark, a dark housing under an emissive one."""
    if lit:
        return (34, 34, 36)
    return RIM_LIGHT_RGB if cie_lightness(ink_rgb) < 50.0 else RIM_DARK_RGB


# --------------------------------------------------------------------------------------------
# Footprint checks and the ID-pass smoke helper
# --------------------------------------------------------------------------------------------


def max_radial_extent(verts: np.ndarray) -> float:
    """Largest in-plane distance from the origin over a vertex array (a, b, n)."""
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    if len(v) == 0:
        return 0.0
    return float(np.hypot(v[:, 0], v[:, 1]).max())


def inside_rect(verts: np.ndarray, long: float, short: float, tol: float = 1e-9) -> bool:
    """Whether every vertex lies within the centred ``long x short`` rect (long axis = a)."""
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    if len(v) == 0:
        return True
    return bool(
        (np.abs(v[:, 0]) <= long / 2 + tol).all() and (np.abs(v[:, 1]) <= short / 2 + tol).all()
    )


def connected_components(mask: np.ndarray) -> int:
    """Number of 8-connected components of a boolean mask (0 for an empty mask).

    A thin diagonal stroke rasterises 8-connected, so 4-connectivity would over-count marks.
    """
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return 0
    h, w = m.shape
    seen = np.zeros_like(m)
    count = 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if seen[y0, x0]:
            continue
        count += 1
        stack = [(y0, x0)]
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            for dy in (-1, 0, 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    continue
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if xx < 0 or xx >= w or seen[yy, xx] or not m[yy, xx]:
                        continue
                    seen[yy, xx] = True
                    stack.append((yy, xx))
    return count


# --------------------------------------------------------------------------------------------
# natural-2500 pilot objects: real dimensions and pure-numpy construction
#
# Every generator below returns ``(verts, faces, material_indices)`` about the origin, resting
# on ``n = 0`` and inside the footprint measure it was given, and takes ``mm`` -- world units
# per real millimetre, from :func:`mm_scale` -- so a 1.7 mm feature is 1.7 mm (SPEC D6).
# --------------------------------------------------------------------------------------------

# Clay-composite casino chip (⌀39 x 3.3 mm; 6 edge spots, ⌀24 mm label recess).
CHIP_DIAMETER_MM = 39.0
CHIP_THICKNESS_MM = 3.3
CHIP_LABEL_DIAMETER_MM = 24.0
CHIP_LABEL_RECESS_MM = 0.25
CHIP_FACE_DISH_MM = 0.10
CHIP_RIM_CHAMFER_MM = 0.45
CHIP_MILL_COUNT = 24
CHIP_MILL_DEPTH_MM = 0.6
CHIP_EDGE_SPOTS = 6
CHIP_EDGE_SPOT_DEG = 13.0

# Wooden letter tile (18.5 mm square x 4 mm; routed face, 0.9 mm eased edge).
TILE_SIDE_MM = 18.5
TILE_THICKNESS_MM = 4.0
TILE_EDGE_RADIUS_MM = 0.9
TILE_ROUTE_INSET_MM = 1.6
TILE_ROUTE_DEPTH_MM = 0.35

# Heritage H5 competition domino (48 x 24 x 7.5 mm), face pinned to the back at one third depth.
DOMINO_LONG_MM = 48.0
DOMINO_SHORT_MM = 24.0
DOMINO_THICK_MM = 7.5
DOMINO_FACE_MM = 2.5  # bone face: the seam sits at one third of the depth
DOMINO_PIP_DIAMETER_MM = 4.2
DOMINO_PIP_DEPTH_MM = 0.9
DOMINO_GROOVE_MM = 1.6
DOMINO_GROOVE_DEPTH_MM = 0.45
DOMINO_PIN_DIAMETER_MM = 3.0
DOMINO_PIN_PROUD_MM = 0.35
DOMINO_CHAMFER_MM = 0.6

# Give-way sign (900 mm side, 3 mm plate, hemmed lip, channel bracket, M12 bolts).
SIGN_SIDE_MM = 900.0
SIGN_PLATE_MM = 3.0
SIGN_LIP_MM = 14.0
SIGN_BAND_MM = 75.0  # the red border, measured in from the edge
SIGN_BRACKET_WIDTH_MM = 60.0
SIGN_BOLT_DIAMETER_MM = 12.0

# M20 hex nut (30 mm across flats, ⌀20 bore, 2.5 mm pitch).
NUT_ACROSS_FLATS_MM = 30.0
NUT_BORE_MM = 20.0
NUT_CHAMFER_MM = 1.2
NUT_PITCH_MM = 2.5
NUT_SPANNER_DENT_MM = 0.22

# Preserving-jar screw band (⌀70 x 14 mm; 40-flute knurl, rolled top edge).
BAND_DIAMETER_MM = 70.0
BAND_HEIGHT_MM = 14.0
BAND_ROLL_MM = 1.4
BAND_KNURL_COUNT = 28
BAND_KNURL_DEPTH_MM = 1.2

# Hexagonal graphite pencil (175 mm x 7 mm across flats; 18 mm sharpened cone).
PENCIL_LENGTH_MM = 175.0
PENCIL_ACROSS_FLATS_MM = 7.0
PENCIL_CONE_MM = 18.0
PENCIL_LEAD_MM = 2.2
PENCIL_TIP_MM = 2.0
PENCIL_IMPRINT_MM = 42.0

# Large flat washer (⌀21, bore ⌀10.5, 4.2 mm; punched -- die roll one face, burr the other).
WASHER_DIAMETER_MM = 21.0
WASHER_BORE_MM = 10.5
WASHER_DIE_ROLL_MM = 0.5
WASHER_BURR_MM = 0.3

# Tournament chessboard in a case (500 mm, 57 mm squares, 22 mm border).
BOARD_SIDE_MM = 500.0
BOARD_SQUARE_MM = 57.0
BOARD_BORDER_MM = 22.0
BOARD_FIELD_MM = 3.0  # the inlaid field is routed this deep into the case top

# Cast house numeral (100 mm tall, 15 mm deep, 3 deg draft, two ⌀8 x 6 mm rear studs).
NUMERAL_HEIGHT_MM = 100.0
NUMERAL_DEPTH_MM = 15.0
NUMERAL_DRAFT_MM = 1.2
NUMERAL_STUD_MM = 8.0
NUMERAL_GAP_MM = 6.0  # the shadow gap the studs hold off the wall

# Loose steel ball (⌀8 mm; lapped mirror, one hammer flat, an oil film at the contact).
BEARING_DIAMETER_MM = 8.0
BEARING_FLAT_MM = 1.3
BEARING_FLAT_TILT_DEG = 26.0
BEARING_OIL_RING = 0.34  # meniscus radius as a fraction of the ball radius

# 250 ml borosilicate beaker (⌀70 x 90 mm; 1.6 mm wall, 2.4 mm bead, formed spout).
BEAKER_DIAMETER_MM = 70.0
BEAKER_HEIGHT_MM = 90.0
BEAKER_WALL_MM = 1.6
BEAKER_BEAD_MM = 2.4
BEAKER_FLOOR_MM = 3.2
BEAKER_SPOUT_OUT_MM = 5.0  # how far the formed lip stands outside the barrel (declared overhang)
BEAKER_SPOUT_UP_MM = 4.0
BEAKER_SPOUT_DEG = 26.0


def face_centres(verts: np.ndarray, faces: Sequence[Sequence[int]]) -> np.ndarray:
    """``(F, 3)`` face centroids (the bpy-free twin of ``real_objects_base.face_centroids``)."""
    v = np.asarray(verts, dtype=np.float64)
    if not faces:
        return np.zeros((0, 3))
    return np.array([v[list(f)].mean(axis=0) for f in faces])


def circle_ring(radius: float, segments: int) -> np.ndarray:
    """``(segments, 2)`` counter-clockwise circle about the origin."""
    t = np.linspace(0.0, 2.0 * math.pi, int(segments), endpoint=False)
    return np.stack([radius * np.cos(t), radius * np.sin(t)], axis=1)


def circle_like(ring: np.ndarray, radius: float) -> np.ndarray:
    """A circle of ``radius`` whose point ``j`` sits at the azimuth of ``ring`` point ``j``.

    :func:`tube_stack` caps its ends by pairing outer point ``j`` with inner point ``j``, so
    the two stacks must be in phase. A resampled polygon starts at a vertex and walks its
    perimeter; :func:`circle_ring` starts at azimuth 0. Pairing those two by index put a nut's
    top-face quads 180 deg out of phase and sealed the bore shut -- it rendered as a black
    lens and the smoke test's ID mask read a solid pentagon.
    """
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    theta = np.arctan2(pts[:, 1], pts[:, 0])
    return np.stack([radius * np.cos(theta), radius * np.sin(theta)], axis=1)


def resample_ring(ring: Sequence[Sequence[float]], count: int) -> np.ndarray:
    """Resample a closed polygon to ``count`` points equally spaced along its perimeter.

    Levels of a banded solid must share a vertex count, and a footprint ring rarely has the
    one we want -- a 3-point triangle cannot carry a rolled edge, and a 6-point hexagon and a
    48-segment bore cannot be capped with quads.
    """
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    if len(pts) < 3:
        raise ValueError("a ring needs at least three points")
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    run = np.concatenate([[0.0], np.cumsum(seg)])
    total = run[-1]
    if total <= 0:
        raise ValueError("a ring needs a positive perimeter")
    want = np.linspace(0.0, total, int(count), endpoint=False)
    out = np.empty((int(count), 2))
    for axis in (0, 1):
        out[:, axis] = np.interp(want, run, closed[:, axis])
    return out


def scale_ring(ring: np.ndarray, factor: float, centre: Sequence[float] = (0.0, 0.0)) -> np.ndarray:
    """Scale a ring about ``centre`` -- a chamfer step or a moulding draft."""
    c = np.asarray(centre, dtype=np.float64)
    return c + (np.asarray(ring, dtype=np.float64) - c) * float(factor)


def ring_reach(ring: np.ndarray, centre: Sequence[float] = (0.0, 0.0)) -> tuple[float, float]:
    """``(inradius, circumradius)`` of a ring about ``centre``."""
    d = np.linalg.norm(np.asarray(ring, dtype=np.float64) - np.asarray(centre), axis=1)
    return float(d.min()), float(d.max())


def edge_distance(points: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """Distance from each point to the nearest edge of a closed ring.

    A constant-width border (a sign's red band, a board's inlay margin) is measured in from
    the edge; measuring it from the centre makes the band swallow the corners of anything
    that is not a disc.
    """
    p = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    r = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    nxt = np.roll(r, -1, axis=0)
    seg = nxt - r
    length2 = np.maximum((seg**2).sum(axis=1), 1e-18)
    rel = p[:, None, :] - r[None, :, :]
    t = np.clip((rel * seg[None, :, :]).sum(axis=2) / length2[None, :], 0.0, 1.0)
    closest = r[None, :, :] + t[:, :, None] * seg[None, :, :]
    return np.linalg.norm(p[:, None, :] - closest, axis=2).min(axis=1)


def interior_anchors(
    rings: Sequence[np.ndarray], count: int, clearance: float, *, grid: int = 48
) -> list[tuple[float, float]]:
    """``count`` well-separated points inside a footprint, each ``clearance`` clear of its edge.

    Where a stud, a boss or a pin may sit under an arbitrary outline -- a cast numeral, a
    routed letter, a die-cut shape. A grid sample beats any centroid rule: the centroid of a
    "7" is in the notch, outside the glyph.
    """
    pts = np.vstack([np.asarray(r, dtype=np.float64).reshape(-1, 2) for r in rings])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    xs = np.linspace(lo[0], hi[0], int(grid))
    ys = np.linspace(lo[1], hi[1], int(grid))
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    sample = np.stack([gx.ravel(), gy.ravel()], axis=1)
    inside = np.zeros(len(sample), dtype=bool)
    for ring in rings:
        inside ^= _point_in_ring(sample, np.asarray(ring, dtype=np.float64).reshape(-1, 2))
    margin = np.min([edge_distance(sample, np.asarray(r).reshape(-1, 2)) for r in rings], axis=0)
    ok = sample[inside & (margin >= float(clearance))]
    if len(ok) == 0:
        return []
    chosen = [ok[int(np.argmax(np.linalg.norm(ok - ok.mean(axis=0), axis=1)))]]
    while len(chosen) < int(count):
        far = np.min([np.linalg.norm(ok - c, axis=1) for c in chosen], axis=0)
        chosen.append(ok[int(np.argmax(far))])
    return [(float(x), float(y)) for x, y in chosen]


def _point_in_ring(points: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """Even-odd point-in-polygon for a batch of points."""
    x, y = points[:, 0], points[:, 1]
    inside = np.zeros(len(points), dtype=bool)
    nxt = np.roll(ring, -1, axis=0)
    for (x0, y0), (x1, y1) in zip(ring, nxt):
        crosses = (y0 > y) != (y1 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            x_at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
        inside ^= crosses & (x < x_at)
    return inside


def ring_stack(
    levels: Sequence[np.ndarray],
    heights: Sequence[float],
    *,
    wall_slots: Sequence[int] | None = None,
    cap_bottom: bool = True,
    cap_top: bool = True,
    bottom_slot: int = 0,
    top_slot: int = 0,
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """A solid from a stack of same-count outlines: walls between levels, fan caps at the ends.

    This is how a chamfer, a rolled edge, a routed recess or a moulding step is built as real
    geometry rather than asked of a bevel modifier after the fact.
    """
    lv = np.asarray(levels, dtype=np.float64)
    if lv.ndim != 3 or lv.shape[2] != 2:
        raise ValueError(f"levels must be (L, S, 2), got {lv.shape}")
    count, segments = lv.shape[0], lv.shape[1]
    if len(heights) != count:
        raise ValueError("one height per level")
    verts = np.zeros((count * segments, 3))
    for i in range(count):
        verts[i * segments : (i + 1) * segments, :2] = lv[i]
        verts[i * segments : (i + 1) * segments, 2] = float(heights[i])
    faces: list[list[int]] = []
    slots: list[int] = []
    for i in range(count - 1):
        slot = int(wall_slots[i]) if wall_slots is not None else 0
        for j in range(segments):
            k = (j + 1) % segments
            faces.append(
                [i * segments + j, i * segments + k, (i + 1) * segments + k, (i + 1) * segments + j]
            )
            slots.append(slot)
    extra: list[list[float]] = []
    if cap_bottom:
        pole = len(verts) + len(extra)
        extra.append([float(lv[0][:, 0].mean()), float(lv[0][:, 1].mean()), float(heights[0])])
        for j in range(segments):
            faces.append([pole, (j + 1) % segments, j])
            slots.append(int(bottom_slot))
    if cap_top:
        base = (count - 1) * segments
        pole = len(verts) + len(extra)
        extra.append([float(lv[-1][:, 0].mean()), float(lv[-1][:, 1].mean()), float(heights[-1])])
        for j in range(segments):
            faces.append([pole, base + j, base + (j + 1) % segments])
            slots.append(int(top_slot))
    if extra:
        verts = np.vstack([verts, np.asarray(extra, dtype=np.float64)])
    return verts, faces, slots


def tube_stack(
    outer: Sequence[np.ndarray],
    inner: Sequence[np.ndarray],
    heights: Sequence[float],
    *,
    wall_slots: Sequence[int] | None = None,
    bore_slot: int = 1,
    bottom_slot: int = 0,
    top_slot: int = 0,
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """A hollow solid from matched outer and inner outline stacks, capped with annulus quads.

    Nuts, washers and screw bands: the bore is real geometry with its own material slot, so a
    plated thread or a blued burr is not a painted circle.
    """
    out = np.asarray(outer, dtype=np.float64)
    ins = np.asarray(inner, dtype=np.float64)
    if out.shape != ins.shape or out.ndim != 3 or out.shape[2] != 2:
        raise ValueError(f"outer/inner must match and be (L, S, 2), got {out.shape}, {ins.shape}")
    count, segments = out.shape[0], out.shape[1]
    if len(heights) != count:
        raise ValueError("one height per level")
    total = count * segments
    verts = np.zeros((2 * total, 3))
    for i in range(count):
        verts[i * segments : (i + 1) * segments, :2] = out[i]
        verts[i * segments : (i + 1) * segments, 2] = float(heights[i])
        verts[total + i * segments : total + (i + 1) * segments, :2] = ins[i]
        verts[total + i * segments : total + (i + 1) * segments, 2] = float(heights[i])
    faces: list[list[int]] = []
    slots: list[int] = []
    for i in range(count - 1):
        slot = int(wall_slots[i]) if wall_slots is not None else 0
        for j in range(segments):
            k = (j + 1) % segments
            lo, hi = i * segments, (i + 1) * segments
            faces.append([lo + j, lo + k, hi + k, hi + j])
            slots.append(slot)
            lo, hi = total + i * segments, total + (i + 1) * segments
            faces.append([lo + k, lo + j, hi + j, hi + k])
            slots.append(int(bore_slot))
    for j in range(segments):
        k = (j + 1) % segments
        faces.append([j, total + j, total + k, k])
        slots.append(int(bottom_slot))
        base = (count - 1) * segments
        faces.append([base + j, base + k, total + base + k, total + base + j])
        slots.append(int(top_slot))
    return verts, faces, slots


def poker_chip_geometry(
    radius: float, depth: float, mm: float, *, segments: int = 96
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Clay chip: milled rim, moulded edge-spot inlays, a dished face and a label recess.

    Slots: 0 body, 1 edge-spot inlay, 2 label recess.
    """
    big_r, h = float(radius), float(depth)
    chamfer = min(CHIP_RIM_CHAMFER_MM * mm, 0.28 * h, 0.2 * big_r)
    dish = min(CHIP_FACE_DISH_MM * mm, 0.12 * h)
    recess = min(CHIP_LABEL_RECESS_MM * mm, 0.18 * h)
    label = min(CHIP_LABEL_DIAMETER_MM / 2.0 * mm, 0.66 * big_r)
    profile = np.array(
        [
            [0.0, 0.0],
            [big_r - chamfer, 0.0],
            [big_r, chamfer],
            [big_r, h - chamfer],
            [big_r - chamfer, h],
            [label, h - dish],
            [label, h - dish - recess],
            [0.0, h - dish - recess],
        ]
    )
    verts, faces = rg.lathe(profile, segments)
    verts = rg.flute(
        verts,
        big_r,
        CHIP_MILL_COUNT,
        min(CHIP_MILL_DEPTH_MM * mm, 0.05 * big_r),
        n_range=(chamfer, h - chamfer),
    )
    centres = face_centres(verts, faces)
    r = np.hypot(centres[:, 0], centres[:, 1])
    theta = np.degrees(np.arctan2(centres[:, 1], centres[:, 0])) % 360.0
    spot_step = 360.0 / CHIP_EDGE_SPOTS
    on_spot = (theta % spot_step) < CHIP_EDGE_SPOT_DEG
    slots = []
    for i in range(len(faces)):
        if r[i] < label * 1.02 and centres[i, 2] > h * 0.5:
            slots.append(2)
        elif (
            on_spot[i] and r[i] > 0.86 * big_r and chamfer * 0.5 < centres[i, 2] < h - chamfer * 0.5
        ):
            slots.append(1)
        else:
            slots.append(0)
    return verts, faces, slots


def scrabble_tile_geometry(
    long: float, short: float, depth: float, mm: float, *, arc: int = 9
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Letter tile: rounded edge, a routed face the letter is engraved into, end grain sides.

    Slots: 0 face and route floor, 1 side end grain.
    """
    a, b, h = float(long), float(short), float(depth)
    s = min(a, b)
    edge = min(TILE_EDGE_RADIUS_MM * mm, 0.22 * s, 0.35 * h)
    inset = min(TILE_ROUTE_INSET_MM * mm, 0.2 * s)
    route = min(TILE_ROUTE_DEPTH_MM * mm, 0.3 * h)
    corner = min(2.2 * mm, 0.2 * s)
    full = rg.rounded_outline(a, b, corner, arc)
    eased = rg.rounded_outline(a - 2 * edge, b - 2 * edge, max(corner - edge, 1e-6), arc)
    floor = rg.rounded_outline(a - 2 * inset, b - 2 * inset, max(corner - inset, 1e-6), arc)
    levels = [scale_ring(full, 1.0 - edge / (s / 2)), full, full, eased, floor, floor]
    heights = [0.0, edge, h - edge, h, h, h - route]
    return ring_stack(levels, heights, wall_slots=[1, 1, 0, 0, 0], bottom_slot=1, top_slot=0)


def route_window(long: float, short: float, mm: float) -> tuple[float, float]:
    """``(width, height)`` the engraved letter must fit inside on a routed tile face."""
    inset = min(TILE_ROUTE_INSET_MM * mm, 0.2 * min(float(long), float(short)))
    margin = 2.0 * inset + 1.6 * mm
    return float(long) - margin, float(short) - margin


def pip_layout(value: int) -> list[tuple[float, float]]:
    """Conventional domino pip positions for 0-6 as +-1 grid coordinates (A's ``pip_layout``)."""
    return {
        0: [],
        1: [(0.0, 0.0)],
        2: [(-1.0, -1.0), (1.0, 1.0)],
        3: [(-1.0, -1.0), (0.0, 0.0), (1.0, 1.0)],
        4: [(-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0)],
        5: [(-1.0, -1.0), (-1.0, 1.0), (0.0, 0.0), (1.0, -1.0), (1.0, 1.0)],
        6: [(-1.0, -1.0), (-1.0, 0.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 0.0), (1.0, 1.0)],
    }[int(value)]


def domino_layers(long: float, short: float, depth: float, mm: float) -> dict[str, float]:
    """The heights of a two-layer domino: back, seam, face, groove floor (world units)."""
    h = float(depth)
    face = min(DOMINO_FACE_MM * mm, 0.45 * h)
    groove = min(DOMINO_GROOVE_DEPTH_MM * mm, 0.4 * face)
    return {
        "seam": h - face,
        "groove_floor": h - groove,
        "groove_width": min(DOMINO_GROOVE_MM * mm, 0.06 * float(long)),
        "corner": min(2.0 * mm, 0.16 * float(short)),
        "chamfer": min(DOMINO_CHAMFER_MM * mm, 0.12 * float(short)),
        "pip_radius": min(DOMINO_PIP_DIAMETER_MM / 2.0 * mm, 0.09 * float(short)),
        "pip_depth": min(DOMINO_PIP_DEPTH_MM * mm, 0.6 * groove + 0.2 * face),
        "pin_radius": min(DOMINO_PIN_DIAMETER_MM / 2.0 * mm, 0.4 * float(short) * 0.1),
        "pin_proud": DOMINO_PIN_PROUD_MM * mm,
    }


def domino_pip_centres(
    long: float, short: float, mm: float, values: Sequence[int]
) -> list[tuple[float, float]]:
    """Pip centres for the two halves of a domino face, in the tile's own frame."""
    half = float(long) / 4.0
    pitch = min(0.26 * float(short), 0.30 * half)
    out: list[tuple[float, float]] = []
    for sign, value in zip((-1.0, 1.0), values):
        for gx, gy in pip_layout(int(value)):
            out.append((sign * half + gx * pitch, gy * pitch))
    return out


def domino_body_stack(
    long: float, short: float, depth: float, mm: float
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """The two-layer domino body before the pips are drilled: back, face, groove, half slabs.

    Four rounded prisms rather than one bevelled box (flat-look cause 1 and 5): an ebony back,
    a bone face to the groove floor, and the face's two halves either side of a real centre
    groove, each with a slightly crowned top.

    Slots: 0 bone face, 1 ebony back.
    """
    layer = domino_layers(long, short, depth, mm)
    seam, floor = layer["seam"], layer["groove_floor"]
    corner, gap = layer["corner"], layer["groove_width"]
    half = (float(long) - gap) / 2.0
    pieces = [
        rg.rounded_prism((long, short, seam), corner, centre=(0.0, 0.0, seam / 2.0)),
        rg.rounded_prism(
            (long, short, floor - seam), corner, centre=(0.0, 0.0, (seam + floor) / 2.0)
        ),
    ]
    for side in (-1.0, 1.0):
        pieces.append(
            rg.rounded_prism(
                (half, short, float(depth) - floor),
                min(corner, 0.35 * half),
                centre=(side * (gap + half) / 2.0, 0.0, (floor + float(depth)) / 2.0),
                top_crown=0.12 * (float(depth) - floor),
            )
        )
    verts, faces, owner = concat_parts(pieces)
    return verts, faces, [1 if o == 0 else 0 for o in owner]


def concat_parts(
    parts: Sequence[tuple[np.ndarray, list]],
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Concatenate ``(verts, faces)`` pairs: the bpy-free twin of ``concat_geometry``."""
    verts: list[np.ndarray] = []
    faces: list[list[int]] = []
    owner: list[int] = []
    offset = 0
    for index, (v, f) in enumerate(parts):
        v = np.asarray(v, dtype=np.float64)
        if not len(v):
            continue
        verts.append(v)
        faces.extend([[offset + i for i in face] for face in f])
        owner.extend([index] * len(f))
        offset += len(v)
    if not verts:
        return np.zeros((0, 3)), [], []
    return np.vstack(verts), faces, owner


def give_way_geometry(
    ring: np.ndarray, depth: float, mm: float, *, segments: int = 72
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Yield sign lying on its bracket: rolled hemmed edge, prismatic face, red band, hardware.

    Slots: 0 face and plate, 1 the faded red band, 2 the channel bracket and bolt heads.
    """
    base = resample_ring(ring, segments)
    inradius, reach = ring_reach(base)
    plate = min(SIGN_PLATE_MM * mm, 0.5 * float(depth))
    lip = min(SIGN_LIP_MM * mm, 0.12 * inradius)
    bracket_h = max(float(depth) - plate, 0.25 * float(depth))
    border = min(SIGN_BAND_MM * mm, 0.12 * inradius)
    hem = 0.35 * lip
    levels = [
        scale_ring(base, 1.0 - lip / inradius),
        base,
        base,
        scale_ring(base, 1.0 - hem / inradius),
        scale_ring(base, 1.0 - (hem + border) / inradius),
    ]
    face_n = bracket_h + plate
    heights = [bracket_h, bracket_h + 0.35 * plate, bracket_h + 0.7 * plate, face_n, face_n]
    # The last wall is the face itself at constant height: a real annular band of faces, so
    # the red border is geometry the slot can name rather than a radius test on a fan.
    verts, faces, slots = ring_stack(
        levels, heights, wall_slots=[0, 0, 0, 1], bottom_slot=0, top_slot=0
    )
    width = min(SIGN_BRACKET_WIDTH_MM * mm, 0.5 * inradius)
    rail = 0.72 * inradius
    pieces = [verts]
    offset = len(verts)
    for side in (-1.0, 1.0):
        bv, bf = box_geometry(
            (0.0, side * width * 0.9, bracket_h / 2.0), (1.4 * rail, width * 0.5, bracket_h)
        )
        faces.extend([[offset + i for i in f] for f in bf])
        slots.extend([2] * len(bf))
        pieces.append(bv)
        offset += len(bv)
    bolt_r = min(SIGN_BOLT_DIAMETER_MM / 2.0 * mm, 0.06 * inradius)
    dome = np.array([[0.0, 0.0], [bolt_r, 0.0], [bolt_r, 0.35 * bolt_r], [0.0, 0.9 * bolt_r]])
    for side in (-1.0, 1.0):
        hv, hf = rg.lathe(dome, 20)
        hv = hv + np.array([side * 0.42 * inradius, 0.0, face_n])
        faces.extend([[offset + i for i in f] for f in hf])
        slots.extend([2] * len(hf))
        pieces.append(hv)
        offset += len(hv)
    return np.vstack(pieces), faces, slots


def hex_nut_geometry(
    ring: np.ndarray, depth: float, mm: float, *, segments: int = 60
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """M20-class nut: chamfered corners both ends, a real bore, spanner dents on two flats.

    Slots: 0 body, 1 bore.
    """
    base = resample_ring(ring, segments)
    inradius, _ = ring_reach(base)
    h = float(depth)
    chamfer = min(NUT_CHAMFER_MM * mm, 0.3 * h, 0.2 * inradius)
    bore = min(NUT_BORE_MM / 2.0 * mm, 0.62 * inradius)
    dent = min(NUT_SPANNER_DENT_MM * mm, 0.05 * inradius)
    marked = base.copy()
    angle = np.degrees(np.arctan2(marked[:, 1], marked[:, 0])) % 180.0
    hit = np.minimum(angle, 180.0 - angle) < 11.0
    reach = np.linalg.norm(marked, axis=1)
    marked[hit] *= ((reach[hit] - dent) / np.maximum(reach[hit], 1e-12))[:, None]
    small = scale_ring(base, 1.0 - chamfer / inradius)
    circle = circle_like(base, bore)  # in phase with the outer ring, or the caps seal the bore
    outer = [small, marked, marked, small]
    inner = [circle, circle, circle, circle]
    heights = [0.0, chamfer, h - chamfer, h]
    return tube_stack(outer, inner, heights, wall_slots=[0, 0, 0], bore_slot=1)


def nut_thread_path(bore: float, depth: float, mm: float) -> np.ndarray:
    """A helical crest inside a nut bore at the real pitch (a visible thread, not a texture)."""
    turns = max(1.0, float(depth) / max(NUT_PITCH_MM * mm, 1e-9))
    return rg.helix(float(bore) * 0.95, 0.08 * float(depth), 0.92 * float(depth), turns, 40)


def jar_band_geometry(
    outer: float, inner: float, depth: float, mm: float, *, segments: int = 96
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Screw band: rolled top edge, knurled grip, a rolled thread inside.

    Slots: 0 body, 1 bore and thread.
    """
    big_r, small_r, h = float(outer), float(inner), float(depth)
    roll = min(BAND_ROLL_MM * mm, 0.25 * h, 0.4 * (big_r - small_r))
    # The grip band needs rings inside it: a flute can only press vertices that exist, and a
    # four-level wall has none between its ends -- the knurl silently did nothing.
    grip = list(np.linspace(0.35 * roll, h - roll, 7))
    heights = [0.0, *grip, h]
    out = [circle_ring(big_r - 0.35 * roll, segments)]
    out += [circle_ring(big_r, segments) for _ in grip]
    out += [circle_ring(big_r - roll, segments)]
    ins = [circle_ring(small_r, segments) for _ in heights[:-1]]
    ins += [circle_ring(small_r + 0.4 * roll, segments)]
    verts, faces, slots = tube_stack(
        out, ins, heights, wall_slots=[0] * (len(heights) - 1), bore_slot=1
    )
    verts = rg.flute(
        verts,
        big_r,
        BAND_KNURL_COUNT,
        min(BAND_KNURL_DEPTH_MM * mm, 0.3 * (big_r - small_r)),
        n_range=(0.25 * h, 0.82 * h),
    )
    return verts, faces, slots


def band_thread_path(inner: float, depth: float, mm: float) -> np.ndarray:
    """The rolled thread inside a screw band: a little over one turn at the jar's pitch."""
    return rg.helix(float(inner) * 1.02, 0.18 * float(depth), 0.62 * float(depth), 1.35)


def hexagon_section(across_corners: float) -> np.ndarray:
    """A hexagon resting on a flat: ``(6, 2)`` ``(across, up)`` points, base at 0."""
    r = float(across_corners) / 2.0
    t = np.arange(6) * math.pi / 3.0
    return np.stack([r * np.cos(t), r * np.sin(t) + r * math.sin(math.pi / 3.0)], axis=1)


def pencil_geometry(
    long: float, short: float, mm: float
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Hex pencil: six flats, a sharpened cone, exposed graphite, a worn-flat edge.

    Built along the footprint's long axis and resting on a flat, so its height is the
    across-flats of the real 7 mm hexagon, never a fraction of the abstract stroke.

    Slots: 0 lacquer body, 1 bare wood cone, 2 graphite.
    """
    length = float(long)
    across = min(PENCIL_ACROSS_FLATS_MM * mm / math.sin(math.pi / 3.0), float(short))
    section = hexagon_section(across)
    lead = min(PENCIL_LEAD_MM / 2.0 * mm, 0.3 * across)
    cone = min(PENCIL_CONE_MM * mm, 0.22 * length)
    tip = min(PENCIL_TIP_MM * mm, 0.4 * cone)
    axis = across / 2.0
    stations = [
        (-length / 2.0, 1.0, 0),
        (length / 2.0 - cone, 1.0, 0),
        (length / 2.0 - tip, lead / axis, 1),
        (length / 2.0, 0.16 * lead / axis, 2),
    ]
    rings = []
    for x, scale, _ in stations:
        ring = np.zeros((6, 3))
        ring[:, 0] = x
        ring[:, 1] = section[:, 0] * scale
        ring[:, 2] = axis + (section[:, 1] - axis) * scale
        rings.append(ring)
    # A worn flat: one edge is pressed in over the middle third of the barrel.
    worn = min(0.09 * across, 0.4 * mm)
    rings[1][1, 1] -= worn
    verts = np.vstack(rings)
    faces: list[list[int]] = []
    slots: list[int] = []
    for i in range(len(rings) - 1):
        for j in range(6):
            k = (j + 1) % 6
            faces.append([i * 6 + j, i * 6 + k, (i + 1) * 6 + k, (i + 1) * 6 + j])
            slots.append(stations[i + 1][2])
    butt = len(verts)
    verts = np.vstack([verts, [[-length / 2.0, 0.0, axis], [length / 2.0, 0.0, axis]]])
    for j in range(6):
        k = (j + 1) % 6
        faces.append([butt, k, j])
        slots.append(1)  # the unsharpened end shows bare wood and the graphite core
        faces.append([butt + 1, 18 + j, 18 + k])
        slots.append(2)
    return verts, faces, slots


def pencil_seam_path(long: float, short: float, mm: float) -> np.ndarray:
    """The glue line between the two casing halves, along the top flat and down the cone."""
    length = float(long)
    across = min(PENCIL_ACROSS_FLATS_MM * mm / math.sin(math.pi / 3.0), float(short))
    axis = across / 2.0
    top = axis + across / 2.0 * math.sin(math.pi / 3.0)
    cone = min(PENCIL_CONE_MM * mm, 0.22 * length)
    tip = min(PENCIL_TIP_MM * mm, 0.4 * cone)
    lead = min(PENCIL_LEAD_MM / 2.0 * mm, 0.3 * across)
    return np.array(
        [
            [-length / 2.0, 0.0, top],
            [length / 2.0 - cone, 0.0, top],
            [length / 2.0 - tip, 0.0, axis + lead * 0.9],
        ]
    )


def steel_washer_geometry(
    radius: float, depth: float, mm: float, *, segments: int = 72
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Punched washer, burr face up: a rounded die roll below, a sharp burr lip at the bore.

    Slots: 0 body, 1 burr and bore.
    """
    big_r, h = float(radius), float(depth)
    bore = min(WASHER_BORE_MM / 2.0 * mm, 0.62 * big_r)
    roll = min(WASHER_DIE_ROLL_MM * mm, 0.3 * h, 0.25 * (big_r - bore))
    burr = min(WASHER_BURR_MM * mm, 0.12 * h)
    body = max(h - burr, 0.4 * h)
    profile = np.array(
        [
            [bore, 0.0],
            [big_r - roll, 0.0],
            [big_r, roll],
            [big_r, body],
            [big_r - 0.25 * roll, body],
            [bore + 1.6 * burr, body],
            [bore + 0.5 * burr, body + burr],
            [bore, body + burr],
        ]
    )
    verts, faces = rg.revolve(profile, segments)
    centres = face_centres(verts, faces)
    r = np.hypot(centres[:, 0], centres[:, 1])
    slots = [1 if r[i] < bore + 2.2 * burr else 0 for i in range(len(faces))]
    return verts, faces, slots


def chessboard_geometry(
    long: float, short: float, depth: float, mm: float, *, arc: int = 9
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Cased tournament board: a routed well, an inlaid 8x8 field, a border for the legend.

    Slots: 0 case, border and light squares (the colourable body), 1 the dark squares.
    """
    a, b, h = float(long), float(short), float(depth)
    field_t = min(BOARD_FIELD_MM * mm, 0.3 * h)
    border = min(BOARD_BORDER_MM * mm, 0.12 * min(a, b))
    corner = min(6.0 * mm, 0.08 * min(a, b))
    field_a, field_b = a - 2 * border, b - 2 * border
    outer = rg.rounded_outline(a, b, corner, arc)
    well = rg.rounded_outline(field_a, field_b, corner * 0.35, arc)
    levels = [scale_ring(outer, 0.995), outer, outer, well, well]
    heights = [0.0, 0.01 * h, h, h, h - field_t]
    verts, faces, slots = ring_stack(
        levels, heights, wall_slots=[0, 0, 0, 0], bottom_slot=0, top_slot=0
    )
    pieces = [verts]
    offset = len(verts)
    cell_a, cell_b = field_a / 8.0, field_b / 8.0
    joint = min(0.6 * mm, 0.04 * min(cell_a, cell_b))
    for row in range(8):
        for col in range(8):
            if (row + col) % 2 == 0:
                continue  # light squares are the case veneer showing through: slot 0
            cx = -field_a / 2.0 + (col + 0.5) * cell_a
            cy = -field_b / 2.0 + (row + 0.5) * cell_b
            sv, sf = box_geometry(
                (cx, cy, h - field_t + field_t * 0.35),
                (cell_a - joint, cell_b - joint, field_t * 0.7),
            )
            faces.extend([[offset + i for i in f] for f in sf])
            slots.extend([1] * len(sf))
            pieces.append(sv)
            offset += len(sv)
    light = []
    for row in range(8):
        for col in range(8):
            if (row + col) % 2:
                continue
            cx = -field_a / 2.0 + (col + 0.5) * cell_a
            cy = -field_b / 2.0 + (row + 0.5) * cell_b
            sv, sf = box_geometry(
                (cx, cy, h - field_t + field_t * 0.35),
                (cell_a - joint, cell_b - joint, field_t * 0.7),
            )
            faces.extend([[offset + i for i in f] for f in sf])
            slots.extend([0] * len(sf))
            light.append(sv)
            offset += len(sv)
    return np.vstack(pieces + light), faces, slots


def board_legend(long: float, short: float, mm: float) -> dict[str, float]:
    """Where the file letters and rank numbers are printed on a cased board's border."""
    a, b = float(long), float(short)
    border = min(BOARD_BORDER_MM * mm, 0.12 * min(a, b))
    return {
        "border": border,
        "field_a": a - 2 * border,
        "field_b": b - 2 * border,
        "size": 0.52 * border,
        "inset": 0.5 * border,
    }


def ball_bearing_geometry(
    radius: float, mm: float, *, segments: int = 48, rings: int = 28
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Loose steel ball: a lapped sphere with one hammer flat and an oil meniscus at contact.

    Slots: 0 lapped steel, 1 the hammer flat, 2 the oil film.
    """
    big_r = float(radius)
    verts, faces = rg.uv_sphere(big_r, segments, rings)
    verts = verts + np.array([0.0, 0.0, big_r])
    flat = min(BEARING_FLAT_MM / 2.0 * mm, 0.35 * big_r)
    tilt = math.radians(BEARING_FLAT_TILT_DEG)
    axis = np.array([math.sin(tilt), 0.0, math.cos(tilt)])
    centre = np.array([0.0, 0.0, big_r])
    cut = math.sqrt(max(big_r * big_r - flat * flat, 0.0))
    along = (verts - centre) @ axis
    press = along > cut
    verts[press] -= np.outer(along[press] - cut, axis)
    centres = face_centres(verts, faces)
    slots = [1 if ((centres[i] - centre) @ axis) > cut - 1e-9 else 0 for i in range(len(faces))]
    ring_r = BEARING_OIL_RING * big_r
    minor = 0.14 * ring_r
    oil = np.array(
        [
            [ring_r - minor, 0.0],
            [ring_r + minor, 0.0],
            [ring_r + minor * 0.35, minor * 0.9],
            [ring_r - minor * 1.3, minor * 0.35],
        ]
    )
    ov, of = rg.revolve(oil, segments)
    faces.extend([[len(verts) + i for i in f] for f in of])
    slots.extend([2] * len(of))
    return np.vstack([verts, ov]), faces, slots


def beaker_profile(radius: float, depth: float, mm: float) -> np.ndarray:
    """Open ``[r, n]`` half-section of a beaker wall: barrel, thickened rim bead, bore, floor."""
    big_r, h = float(radius), float(depth)
    wall = min(BEAKER_WALL_MM * mm, 0.12 * big_r)
    bead = min(BEAKER_BEAD_MM * mm, 0.06 * h)
    floor = min(BEAKER_FLOOR_MM * mm, 0.12 * h)
    fillet = min(2.0 * mm, 0.08 * big_r)
    band = np.linspace(fillet, h - bead, 7)[1:-1]
    pts = [[0.0, 0.0], [big_r - fillet, 0.0], [big_r, fillet]]
    pts += [[big_r, float(z)] for z in band]
    pts += [
        [big_r, h - bead],
        [big_r, h],
        [big_r - 0.3 * bead, h],
        [big_r - wall, h - 0.9 * bead],
        [big_r - wall, floor],
        [0.0, floor],
    ]
    return np.asarray(pts, dtype=np.float64)


def beaker_spout(
    verts: np.ndarray, depth: float, mm: float, *, direction: float = math.radians(250.0)
) -> tuple[np.ndarray, float]:
    """Form a pouring lip on the rim: the declared overhang of a beaker.

    Returns:
        ``(verts, overhang_world)`` -- how far the lip stands outside the barrel.
    """
    v = np.asarray(verts, dtype=np.float64).copy()
    h = float(depth)
    bead = min(BEAKER_BEAD_MM * mm, 0.06 * h)
    out = BEAKER_SPOUT_OUT_MM * mm
    up = BEAKER_SPOUT_UP_MM * mm
    theta = np.arctan2(v[:, 1], v[:, 0]) - float(direction)
    theta = (theta + math.pi) % (2.0 * math.pi) - math.pi
    width = math.radians(BEAKER_SPOUT_DEG)
    angular = np.exp(-((theta / width) ** 2))
    rim = np.clip((v[:, 2] - (h - 2.2 * bead)) / max(2.2 * bead, 1e-12), 0.0, 1.0)
    window = angular * rim
    r = np.hypot(v[:, 0], v[:, 1])
    grow = np.where(r > 1e-12, (r + out * window) / np.maximum(r, 1e-12), 1.0)
    v[:, 0] *= grow
    v[:, 1] *= grow
    v[:, 2] += up * window
    return v, out


def beaker_slots(
    verts: np.ndarray, faces: Sequence[Sequence[int]], radius: float, depth: float, mm: float
) -> list[int]:
    """Slot per face: 0 glass body, 1 the printed enamel graduation block, 2 the etching panel."""
    centres = face_centres(verts, faces)
    big_r, h = float(radius), float(depth)
    theta = np.degrees(np.arctan2(centres[:, 1], centres[:, 0])) % 360.0
    r = np.hypot(centres[:, 0], centres[:, 1])
    outer = r > 0.93 * big_r
    slots = []
    for i in range(len(faces)):
        block = outer[i] and 150.0 < theta[i] < 210.0 and 0.22 * h < centres[i, 2] < 0.74 * h
        etch = outer[i] and 55.0 < theta[i] < 95.0 and 0.30 * h < centres[i, 2] < 0.56 * h
        slots.append(1 if block else 2 if etch else 0)
    return slots
