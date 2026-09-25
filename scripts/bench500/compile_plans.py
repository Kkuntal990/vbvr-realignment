#!/usr/bin/env python3
"""Compile a family card + one sample's recovered state into five render plans.

``card (bench500-card/v1) + state (bench500-state/v1) + asset index -> plans/<F>/<S>/<d>.json``
for d in 0..4, schema ``bench500-plan/v1`` (interface doc section 4). CPU only, stdlib only.

What the compiler decides, and on what evidence:

* **Binding.** Every state layer (static layer or track) binds to exactly ONE card element: RGB
  distance <= 40 (antialiasing and minor hue drift), a compatible ``shape_class`` family
  (disc ~ dot ~ ring, rect ~ square, line ~ polyline ~ curve ...; region / polygon are
  wildcards at a cost) and a compatible role (movers on tracks, structure on static layers;
  a stationary track may carry a static element, e.g. a target a mover passes over). Lowest
  score wins, card order breaks ties. A layer that binds to nothing becomes ``decal_paint`` in
  its own colour and is listed in ``unbound``; an element with no layer in this sample is fine.
* **Materials.** Each ``material_hint`` resolves to a measured PBR set from the asset index:
  tag match first ("granite" -> stone), then albedo closeness. ``keep_hue`` / ``keep_exact``
  tint the set to the bound layer's MEASURED colour with a hue-exact multiplicative tint; a set
  that can only reach the colour by losing too much value (or, for keep_exact, carries too much
  texture) is refused, and with no usable set the binding falls back to a flat colour.
* **Ground.** Resolved the same way, then checked against every answer-bearing layer: it must
  not share a hue (>= 25 deg apart) unless the value contrast is >= 0.25. On a clash the
  compiler walks value-shifted tints, the untinted set, then the next candidate set.
* **World.** HDRI by lighting tags from ``hdri_hint`` / time / mood; strength from the index's
  irradiance-fitted suggestion; a sun aligned with the HDRI's own key light for sunny outdoor
  maps. Heights from ``height_rule`` relative to the bound footprint.
* **Determinism.** ``seed = int(sha256("F|S|domain_key")) % 2**31``; every random pick draws from
  a named sub-stream of it, and the plan carries no timestamps: identical inputs give
  byte-identical plans.

A sample whose state failed the round trip is not rendered: without a card plugin the compiler
writes ``blocked.json`` instead of plans and exits 3.

Examples:
    # one sample (the run_shard.py form)
    python scripts/bench500/compile_plans.py --state STATE.json --card CARD.json --out PLANS_DIR
    # many samples
    python scripts/bench500/compile_plans.py --cards-dir configs/bench500/families \
        --state-root outputs/bench500-blender/state-local \
        --plans-root outputs/bench500-blender/plans
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import logging
import math
import random
import re
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import presentation as pr  # noqa: E402
from asset_tags import (  # noqa: E402
    LIGHTING_SYNONYMS,
    MATERIAL_SYNONYMS,
    lighting_tags_for_words,
    text_words,
    weighted_material_tags,
)
from validate_cards import (  # noqa: E402
    CUSTOM_PREFIX,
    DOMAINS_PER_CARD,
    split_shape_classes,
    validate_card,
)

logger = logging.getLogger(__name__)

PLAN_SCHEMA = "bench500-plan/v1"
CARD_SCHEMA_V2 = "bench500-card/v2"  # dispatched to real_compile (SPEC 7)
STATE_SCHEMA = "bench500-state/v1"
COMPILER_VERSION = "compile_plans/2"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INDEX = REPO_ROOT / "configs" / "bench500" / "asset_index.json"
DEFAULT_STATE_REF_ROOT = "/outputs/bench500-blender/state"

WORLD_SIDE = 10.0
EXIT_INVALID = 2
EXIT_BLOCKED = 3

# --- binding -------------------------------------------------------------------------------
COLOUR_BIND_MAX = 40.0
# An element with no rgb_hint binds on shape + role alone, scored just past the colour limit so
# any element whose hint actually matches wins the layer.
NO_HINT_COLOUR_SCORE = COLOUR_BIND_MAX + 0.5
SHAPE_PENALTY = {"exact": 0.0, "family": 8.0, "fragment": 12.0, "wildcard": 16.0}
ROLE_PENALTY = {"exact": 0.0, "soft": 12.0}
# A track whose centroid never leaves this radius is stationary (occluded, recoloured, blinking).
STATIONARY_PX_FRACTION = 0.01
STATIONARY_PX_MIN = 3.0
PASS_INDEX_MAX = 250
TRACK_SAMPLE_FRAMES = 16
# A layer this small is a FRAGMENT: the state builder splits a dashed ring into 3-30 px dashes
# and labels them line / text / triangle / dot more or less at random (MEASURED on the O-27/00000
# state: 41 static fragments of two dashed rings carry six different shape classes). Below this
# area the shape class carries no information, so a fragment binds on colour + role alone, and a
# fragment track whose centroid wanders within FRAGMENT_WANDER of the frame diagonal (a dash
# half-occluded by a passing mover) still counts as stationary.
FRAGMENT_MIN_AREA_PX = 48.0
FRAGMENT_AREA_FRACTION = 0.0002
FRAGMENT_WANDER = 0.03
# An unbound track that stays inside a bound moving track's box is part of that mover (a
# specular highlight or rim the abstract renderer drew on the ball). It is ABSORBED: not built,
# not gated -- the natural object renders its own highlight and rim.
ABSORB_MIN_FRACTION = 0.9
UNION_STROKE_AREA_PER_PERIMETER = 1.5  # a union-absorbed stroke's area over its box perimeter
UNION_MOVER_MIN_FRACTION = 0.5  # a thin stroke carried by several parents rides a mover this often
# A 1 px static sliver along the border of a filled object is that object's edge (antialiasing
# or H.264 chroma bleed labelled as another palette colour): G-13 grows a yellow ring round its
# red cell and orange rims round the yellow cells. Built, it is a 1 px slab no gate can measure.
EDGE_SLIVER_MAX_THICKNESS_PX = 1.5
# Structure (grids, walls, grout, seams) must read against the ground: CIE L* apart by at least
# STRUCTURE_MIN_DELTA_L, else re-valued to STRUCTURE_TARGET_DELTA_L. A groove shows its floor at
# GROOVE_FLOOR_FACTOR of its colour (archetypes.Groove).
STRUCTURE_ROLES = frozenset({"structure", "static", "background"})
STRUCTURE_ARCHETYPES = frozenset({"groove", "wall_strip", "rod_rail", "rope_line", "foliage"})
STRUCTURE_MIN_DELTA_L = 18.0
STRUCTURE_TARGET_DELTA_L = 28.0
GROOVE_FLOOR_FACTOR = 0.7
DARK_SOLID_MIN_L = 25.0
CANYON_ARCHETYPES = frozenset({"wall_strip", "foliage", "rod_rail"})
CANYON_AREA_FRACTION = 0.2
CANYON_MAX_HEIGHT_FACTOR = 0.35
EDGE_PARENT_SHAPES = frozenset({"disc", "dot", "rect", "square", "triangle", "polygon"})
EDGE_PARENT_MAX_AREA_FRACTION = 0.05
EDGE_SAME_COLOUR_RGB = 12.0  # a sliver this close to its parent's colour is the parent ...
EDGE_SAME_COLOUR_MAX_AREA_FRACTION = 0.01  # ... when it is this small beside it
# An unbound track that MOVES is an object the card failed to name (or whose colour the state
# quantised away), so it is built as a solid in its own colour, not painted flat on the ground.
FALLBACK_SOLID_ARCHETYPE = {
    "disc": "stone_puck",
    "dot": "stone_puck",
    "ring": "ring_hoop",
    "rect": "block",
    "square": "block",
    "triangle": "extruded_slab",
    "polygon": "extruded_slab",
    "region": "extruded_slab",
    "arrow": "extruded_slab",
}
FALLBACK_SOLID_ROUGHNESS = 0.45
ABSORB_MARGIN_PX = 2.0
ABSORB_MARGIN_FRACTION = 0.1

SHAPE_SYNONYMS = {
    "circle": "disc",
    "ellipse": "disc",
    "oval": "disc",
    "sphere": "disc",
    "ball": "disc",
    "point": "dot",
    "annulus": "ring",
    "rectangle": "rect",
    "bar": "rect",
    "box": "rect",
    "star": "polygon",
    "cross": "polygon",
    "hexagon": "polygon",
    "pentagon": "polygon",
    "diamond": "polygon",
    "segment": "line",
    "path": "polyline",
    "arc": "curve",
    "spline": "curve",
    "digit": "text",
    "number": "text",
    "letter": "text",
    "label": "text",
    "maze": "grid",
    "lattice": "grid",
    "blob": "region",
    "area": "region",
}
SHAPE_FAMILIES: tuple[frozenset[str], ...] = (
    frozenset({"disc", "dot", "ring"}),
    frozenset({"rect", "square"}),
    frozenset({"square", "dot"}),  # a few-pixel dot rasterises square
    frozenset({"triangle", "polygon", "arrow"}),
    frozenset({"line", "polyline", "curve", "arrow"}),
    frozenset({"grid", "line", "polyline"}),
    frozenset({"ring", "curve", "polyline"}),  # a ring outline is a closed curve stroke
)
SHAPE_WILDCARDS = frozenset({"region", "polygon"})
LINE_SHAPES = frozenset({"line", "polyline", "curve", "grid"})

TRACK_ROLES = frozenset({"mover", "appearing", "vanishing", "recolouring", "morphing"})
STATIC_ROLES = frozenset({"static", "structure", "background"})
FLEX_ROLES = frozenset({"annotation_info", "annotation_answer", "text_label"})
# A static layer can still be an element that is idle in this sample; it cannot be one whose
# role is defined by appearing or vanishing.
IDLE_TRACK_ROLES = frozenset({"mover", "recolouring", "morphing"})

# --- archetypes ------------------------------------------------------------------------------
ANY_SHAPE = None
ARCHETYPE_SHAPES: dict[str, frozenset[str] | None] = {
    "extruded_slab": ANY_SHAPE,
    "decal_paint": ANY_SHAPE,
    "decal_print": ANY_SHAPE,
    "ball": frozenset({"disc", "dot", "region", "polygon"}),
    "stone_puck": frozenset({"disc", "dot", "region", "polygon"}),
    "coin_token": frozenset({"disc", "dot", "region", "polygon"}),
    "peg": frozenset({"disc", "dot", "region", "polygon", "square"}),
    "block": frozenset({"rect", "square", "polygon", "region"}),
    "tile": frozenset(
        {"disc", "dot", "ring", "rect", "square", "triangle", "polygon", "region", "text", "arrow"}
    ),
    "prism": frozenset({"triangle", "polygon", "region", "arrow"}),
    "ring_hoop": frozenset({"ring", "disc", "region"}),
    "rope_line": frozenset({"line", "polyline", "curve", "arrow"}),
    "rod_rail": frozenset({"line", "polyline", "arrow", "rect"}),
    "wall_strip": frozenset({"line", "polyline", "grid", "curve", "region", "rect", "polygon"}),
    "groove": frozenset({"line", "polyline", "grid", "curve", "region", "rect", "polygon"}),
    "emissive_light": frozenset({"disc", "dot", "ring", "rect", "square", "region", "polygon"}),
    "liquid_fill": frozenset({"region", "rect", "square", "polygon", "disc"}),
    "glass_block": frozenset({"polygon", "rect", "square", "triangle", "region", "disc"}),
    "beam": frozenset({"line", "polyline", "arrow", "curve"}),
    "foliage": frozenset({"grid", "line", "polyline", "region", "polygon", "rect"}),
}
NON_PBR_ARCHETYPES = frozenset(
    {
        "decal_paint",
        "decal_print",
        "emissive_light",
        "beam",
        "glass_block",
        "liquid_fill",
        "foliage",
    }
)
TRANSMISSIVE_ARCHETYPES = frozenset({"glass_block", "liquid_fill"})
DEFAULT_HEIGHT_RULE = {
    "extruded_slab": "low",
    "stone_puck": "low",
    "coin_token": "flat",
    "peg": "tall",
    "block": "medium",
    "tile": "flat",
    "prism": "medium",
    "ring_hoop": "low",
    "rope_line": "low",
    "rod_rail": "low",
    "wall_strip": "tall",
    "groove": "flat",
    "emissive_light": "low",
    "liquid_fill": "medium",
    "glass_block": "medium",
    "beam": "flat",
    "foliage": "tall",
}
# World height = factor x footprint (the bound layer's short side, in world units).
HEIGHT_FACTOR = {"flat": 0.02, "low": 0.3, "medium": 0.8, "tall": 1.6}
HEIGHT_RANGE = (0.004, 3.0)

# --- materials -------------------------------------------------------------------------------
# keep_hue may lose this much value to a dark albedo before the set is refused (a red puck on a
# brown granite scan still reads red at half brightness; at a fifth it reads black).
KEEP_HUE_MIN_SCALE = 0.5
# A tint may BRIGHTEN a map (Blender's multiply takes factors > 1, checked on 4.3.2) until its
# 99th-percentile texel reaches this reflectance -- nothing real reflects more -- and no channel
# is amplified past TINT_MAX, which would turn JPEG noise in a near-empty channel into grain.
TINT_PEAK_REFLECTANCE = 0.95
TINT_MAX = 4.0
# keep_exact is gated at dE00 <= 8, so the tint must reach the colour and the map must be flat.
KEEP_EXACT_MIN_SCALE = 0.97
KEEP_EXACT_MAX_VALUE_SPREAD = 20.0
KEEP_EXACT_MAX_CHROMA_SPREAD = 3.0
TIE_MARGIN = 0.05
DEFAULT_ROUGHNESS = 0.5

GROUND_MIN_HUE_DEG = 25.0
GROUND_TINT_MAX = 2.0
# Luminance steps tried around a ground's card lightness (same set, same class) when the first
# variant clashes with an answer colour or repeats an earlier domain's look.
GROUND_VALUE_STEPS = (0.5, 2.0, 0.25, 4.0)
# With no scan of the card's class, the card's lightness is tried on this many closest scans
# before any untinted fallback.
GROUND_UNMATCHED_SETS = 6
GROUND_MIN_VALUE_CONTRAST = 0.25
ACHROMATIC_SATURATION = 0.15
RED_HUE_DEG = 20.0
RED_MIN_SATURATION = 0.35

COLOUR_WORDS: dict[str, tuple[int, int, int]] = {
    "red": (196, 40, 40),
    "crimson": (170, 20, 40),
    "scarlet": (220, 40, 30),
    "orange": (230, 120, 30),
    "amber": (230, 160, 40),
    "yellow": (235, 205, 50),
    "gold": (212, 170, 60),
    "golden": (212, 170, 60),
    "honey": (200, 150, 80),
    "straw": (206, 176, 104),
    "khaki": (180, 165, 110),
    "olive": (120, 120, 50),
    "green": (60, 140, 70),
    "lime": (150, 200, 60),
    "teal": (40, 130, 130),
    "cyan": (60, 190, 210),
    "turquoise": (60, 190, 180),
    "blue": (50, 90, 190),
    "navy": (30, 40, 90),
    "purple": (120, 60, 150),
    "violet": (140, 90, 200),
    "magenta": (200, 50, 150),
    "pink": (230, 140, 170),
    "brown": (120, 80, 50),
    "tan": (190, 160, 120),
    "beige": (220, 205, 175),
    "cream": (235, 225, 200),
    "ivory": (240, 235, 215),
    "white": (236, 236, 232),
    "grey": (128, 128, 128),
    "gray": (128, 128, 128),
    "silver": (192, 192, 196),
    "charcoal": (54, 56, 60),
    "black": (26, 26, 28),
}

# Tone words that set a value target when a hint names no colour ("pale birch plywood").
VALUE_WORDS: dict[str, float] = {
    "pale": 0.85,
    "bleached": 0.85,
    "whitewashed": 0.88,
    "dark": 0.25,
    "deep": 0.3,
    "sooty": 0.2,
}
# Finish words set a roughness target, matched against each set's measured roughness mean.
FINISH_WORDS: dict[str, float] = {
    "polished": 0.12,
    "glossy": 0.15,
    "gloss": 0.15,
    "lacquered": 0.2,
    "glazed": 0.15,
    "wet": 0.1,
    "satin": 0.35,
    "semi": 0.4,
    "brushed": 0.45,
    "matte": 0.75,
    "matt": 0.75,
    "rough": 0.85,
    "fuzzy": 0.9,
    "dusty": 0.85,
}
FINISH_WEIGHT = 0.3
# Materials no scan in the index represents. When a hint names one and no scanned material, the
# surface is a flat colour at this roughness (a finish word overrides it) -- an arbitrary scan
# that merely tints well would put a gold-metal texture on "orange dye in a glass".
FLAT_MATERIAL_WORDS: dict[str, float] = {
    "glass": 0.05,
    "crystal": 0.05,
    "liquid": 0.05,
    "water": 0.05,
    "gel": 0.15,
    "jelly": 0.15,
    "candy": 0.2,
    "sugar": 0.5,
    "icing": 0.6,
    "fondant": 0.55,
    "marzipan": 0.6,
    "soap": 0.45,
    "chocolate": 0.35,
    "led": 0.3,
    "laser": 0.3,
    "neon": 0.3,
    "ink": 0.5,
}
TEXTURE_CONTRAST_WEIGHT = 0.1
# A multiply cannot tint a set carrying any of these into a clean floor: a chequer or delft
# print stays a chequer (Tiles074 rendered a pool as a black-and-cream chequerboard, Tiles101 as
# porcelain), and a near-black map stays near-black. Grounds skip them unless the hint asks for
# a dark surface.
GROUND_EXCLUDED_HAZARDS = frozenset({"patterned"})
# Of the motif maps, only a PRINT is excluded from grounds: MEASURED chroma spread Tiles101 21.4
# (delft) and Fabric054 13.8 (tartan) against the natural multi-hue scans Ground037 10.1 (grass
# in dirt) and Bricks031 8.7 (brick), which are legitimate floors.
GROUND_PRINT_CHROMA_SPREAD = 12.0
# An answer-bearing surface that must carry its colour (keep_hue / keep_exact) is a plain tinted
# material: the index's render-scale ``ground_hazards`` that paint a pattern over the hue --
# ``stripes`` (CorrugatedSteel005's corrugated normal map, relief anisotropy 1.00; Planks012) and
# ``fine_noise`` (Snow011, the tile prints) -- are skipped in the seeded order, so a plan whose
# pick was already plain is unchanged. O-27/00001 d0/d4 painted the pink ball in vertical
# corrugation stripes. ``tint_hazards`` (dark, patterned, motif) were already excluded for any
# tinted surface. Mirrored by ``engine_geometry.PLAIN_SURFACE_EXCLUDED_HAZARDS`` (engine guard).
PLAIN_SURFACE_EXCLUDED_HAZARDS = frozenset({"stripes", "fine_noise"})
# An antialiased rim between a parent colour and the background lies on the segment joining
# them; within this RGB distance a child track counts as the parent's edge.
BLEND_TOLERANCE = 30.0
# A stationary ring/line mark absorbs thin strokes that live only while it does (its arcs over
# other shapes, recovered in the colours the abstract blend gave them).
MARK_CHILD_MAX_THICKNESS_PX = 2.5

# --- world -----------------------------------------------------------------------------------
HDRI_WEIGHTS = {"hint": 3.0, "time": 2.0, "mood": 1.0, "setting": 0.5}
HDRI_TIE_MARGIN = 0.5
HDRI_STEM_BONUS = 20.0
OPPOSITE_TAGS: tuple[tuple[str, str], ...] = (
    ("indoor", "outdoor"),
    ("night", "day"),
    ("night", "sunny"),
    ("overcast", "sunny"),
    ("warm", "cool"),
    ("dim", "bright"),
    ("hard_light", "soft_light"),
)
SUN_MIN_KEY_FRACTION = 0.3
SUN_ENERGY = 3.2
SUN_MIN_ELEVATION = 15.0
FOCAL_MM = 105.0
# The play area spans this fraction of each frame side (engine camera.coverage): the margin shows
# the domain's surroundings -- the edge of the chip/deck/tray on its surround, and dressing --
# instead of a frame filled edge to edge with the task (G-13's pilot read as a bare diagram).
FRAME_COVERAGE = 0.82
# Worlds whose play area is a patch of open ground continue that ground into the margin; every
# other world stands the play area on a board over a surround chosen from these words.
OPEN_GROUND_CATEGORIES = frozenset(
    {"garden_farm", "nature_outdoor", "construction_site", "urban_street"}
)
SURROUND_WORDS = {
    "medical_care": "plastic terrazzo laboratory bench",
    "lab_science": "plastic terrazzo laboratory bench",
    "electronics_tech": "metal plastic workbench",
    "warehouse_logistics": "concrete floor",
    "workshop_industrial": "concrete metal floor",
    "transport_vehicle": "concrete asphalt hangar floor",
    "domestic_indoor": "wood planks floor",
    "hospitality_venue": "wood marble table",
    "office_school": "wood table",
    "toys_games": "wood table",
    "kitchen_food": "marble terrazzo counter",
    "retail_market": "wood marble counter",
    "arts_crafts": "wood planks table",
    "museum_heritage": "wood concrete table",
    "sports_recreation": "wood concrete floor",
    "water_marine_ice": "wood planks deck",
}
SURROUND_MIN_DELTA_L = 12.0
SURROUND_FLAT_DELTA_L = 25.0
OBLIQUE_TILT_RANGE = (6.0, 12.0)
OBLIQUE_AZIMUTH_JITTER = 15.0
DRESSING_CLEARANCE = 0.22
DRESSING_COUNT_RANGE = (80, 160)
# Render budget, profiled on G-13/00000 d0 at 384 px / 4 CPU threads (3.56 -> ~1.2 s/frame):
# 32 -> 16 spp with OIDN and a 0.02 adaptive threshold halves sampling; the 12/4/4/12 bounce
# budget, caustics and the light tree buy nothing on an opaque tabletop, so they are kept only
# when a transmissive/refractive/volumetric archetype is bound (or, for the light tree, when
# several lamps are).
RENDER_SAMPLES = 16
ADAPTIVE_THRESHOLD = 0.02
BOUNCES_OPAQUE = {
    "max": 4,
    "diffuse": 2,
    "glossy": 2,
    "transmission": 2,
    "transparent": 8,
    "volume": 0,
}
BOUNCES_TRANSMISSIVE = {
    "max": 12, "diffuse": 3, "glossy": 4, "transmission": 12, "transparent": 12, "volume": 2,
}  # fmt: skip
LIGHT_TREE_MIN_LAMPS = 4
BUDGET_TRANSMISSIVE_ARCHETYPES = frozenset({"glass_block", "liquid_fill", "beam"})
# AgX bleaches saturated primaries toward white well below clipping (G-13's (253,254,0) tiles
# displayed at S 0.46-0.62); Khronos PBR Neutral keeps base colours faithful up to its highlight
# shoulder (S 0.82-1.00 on the same frames), so a scene whose answer is a saturated keep_hue
# colour renders through it.
SATURATED_ANSWER_MIN_S = 0.75
SATURATED_ANSWER_MIN_V = 0.45
NEUTRAL_VIEW = "Khronos PBR Neutral"


class CompileError(ValueError):
    """Raised when inputs cannot be compiled (invalid card, mismatched state)."""


# ============================================================================ helpers


def domain_seed(family: str, sample: str, domain_key: str) -> int:
    """The render seed: ``int(sha256("F|S|domain_key")) % 2**31`` (interface doc section 1)."""
    digest = hashlib.sha256(f"{family}|{sample}|{domain_key}".encode()).hexdigest()
    return int(digest, 16) % 2**31


def sub_rng(seed: int, purpose: str) -> random.Random:
    """An independent random stream for one decision, derived from the plan seed.

    Separate streams keep one pick from shifting another when a card or the index changes.
    """
    digest = hashlib.sha256(f"{seed}|{purpose}".encode()).hexdigest()
    return random.Random(int(digest, 16) % 2**31)


def srgb_to_linear(value: float) -> float:
    """Decode one sRGB channel (0-1) to linear."""
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def linear_to_srgb(value: float) -> float:
    """Encode one linear channel (0-1) to sRGB."""
    value = min(max(value, 0.0), 1.0)
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def rgb_to_linear(rgb: list[float] | tuple[float, ...]) -> list[float]:
    """0-255 sRGB triple -> linear 0-1 triple."""
    return [srgb_to_linear(float(c) / 255.0) for c in rgb[:3]]


def linear_to_rgb(linear: list[float]) -> list[int]:
    """Linear 0-1 triple -> 0-255 sRGB triple."""
    return [int(round(linear_to_srgb(c) * 255.0)) for c in linear[:3]]


def hsv(rgb: list[float] | tuple[float, ...]) -> tuple[float, float, float]:
    """0-255 RGB -> (hue degrees, saturation 0-1, value 0-1)."""
    h, s, v = colorsys.rgb_to_hsv(*(float(c) / 255.0 for c in rgb[:3]))
    return h * 360.0, s, v


def hue_distance(a: float, b: float) -> float:
    """Circular distance between two hues in degrees."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def rgb_distance(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    """Euclidean RGB distance."""
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a[:3], b[:3])))


def soft_clash(ground: list[float], ink: list[float]) -> bool:
    """True when a thin answer mark would not read on a ground.

    A chromatic ink keeps the solid rule (``colours_clash``): on a dark ground the mark's
    presentation lights it. An achromatic ink (black marker, grey text) cannot be lit, and a
    2 px halo is sub-cell at viewing scale and averages the stroke toward the ground, so it
    also clashes when its lightness is within ``presentation.MARK_MIN_DELTA_L`` of the
    ground's. G-240/00001 d4: black borders on a felt planned at (68, 68, 70) (V contrast 0.27,
    no clash) rendered on (33, 33, 35) and read 0.00 at viewing scale with or without the halo.
    """
    if colours_clash(ground, ink):
        return True
    if hsv(ink)[1] >= ACHROMATIC_SATURATION:
        return False
    return abs(pr.lightness(ground) - pr.lightness(ink)) < pr.MARK_MIN_DELTA_L


def colours_clash(a: list[float], b: list[float]) -> bool:
    """True when two colours would read as the same surface (ground-vs-answer rule).

    Different enough when the value contrast is >= 0.25, or when both are chromatic and their
    hues are >= 25 deg apart, or when exactly one is chromatic and their saturations differ by
    >= 0.25. Two achromatic colours can only separate by value.

    Args:
        a: 0-255 RGB.
        b: 0-255 RGB.

    Returns:
        Whether the pair clashes.
    """
    ha, sa, va = hsv(a)
    hb, sb, vb = hsv(b)
    if abs(va - vb) >= GROUND_MIN_VALUE_CONTRAST:
        return False
    chroma_a, chroma_b = sa >= ACHROMATIC_SATURATION, sb >= ACHROMATIC_SATURATION
    if chroma_a and chroma_b:
        return hue_distance(ha, hb) < GROUND_MIN_HUE_DEG
    if chroma_a != chroma_b:
        return abs(sa - sb) < GROUND_MIN_VALUE_CONTRAST
    return True


def separation(a: list[float], b: list[float]) -> float:
    """A monotone 0..1+ score of how well two colours separate (for least-bad choices)."""
    ha, sa, va = hsv(a)
    hb, sb, vb = hsv(b)
    value = abs(va - vb) / GROUND_MIN_VALUE_CONTRAST
    if sa >= ACHROMATIC_SATURATION and sb >= ACHROMATIC_SATURATION:
        chroma = hue_distance(ha, hb) / GROUND_MIN_HUE_DEG
    else:
        chroma = abs(sa - sb) / GROUND_MIN_VALUE_CONTRAST
    return max(value, chroma)


def is_red(rgb: list[float]) -> bool:
    """True for a clearly red colour (the evaluators' red gate, approximately)."""
    h, s, _ = hsv(rgb)
    return s >= RED_MIN_SATURATION and (h <= RED_HUE_DEG or h >= 360.0 - RED_HUE_DEG)


def file_sha256(path: Path) -> str:
    """Hash a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def r3(value: float) -> float:
    """Round to 3 decimals (plans carry no float noise)."""
    return round(float(value), 3)


def r4(value: float) -> float:
    """Round to 4 decimals."""
    return round(float(value), 4)


def colour_target_from_words(words: list[str]) -> tuple[int, int, int] | None:
    """The first colour word in a hint, as 0-255 RGB (light/dark/pale modifiers applied)."""
    for position, word in enumerate(words):
        if word in COLOUR_WORDS:
            h, s, v = hsv(COLOUR_WORDS[word])
            previous = words[position - 1] if position else ""
            if previous in {"light", "pale", "bleached"}:
                s, v = s * 0.55, min(1.0, v + 0.25)
            elif previous in {"dark", "deep"}:
                v *= 0.55
            r, g, b = colorsys.hsv_to_rgb(h / 360.0, s, v)
            return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))
    return None


# ============================================================================ state layers


@dataclass
class Layer:
    """One recovered state layer, reduced to what binding needs.

    Attributes:
        id: Layer id (``s0``, ``t3``).
        kind: ``static`` or ``track``.
        order: Position in the state (statics first), for stable ordering.
        rgb: The layer's colour.
        rgbs: Distinct colours seen over its lifetime (recolour events).
        shape_class: Recovered shape class.
        footprint_px: Characteristic short-side size in abstract pixels.
        stationary: True for a track whose centroid never moves.
        frames_present: Number of frames the layer is present.
        area_px: Area (median over frames for a track).
        fragment: True when the layer is too small for its shape class to mean anything.
        boxes: Frame index -> bbox for tracks (empty for static layers).
        bbox: The static layer's bbox (None for tracks).
        thickness_px: Recovered stroke thickness, when the state has one.
        body: True when the layer fills its box like a solid (``presentation.filled_body``), so
            it is never laid or gated as a thin mark whatever its shape class says.
    """

    id: str
    kind: str
    order: int
    rgb: list[int]
    rgbs: list[list[int]]
    shape_class: str
    footprint_px: float
    stationary: bool
    frames_present: int
    area_px: float = 0.0
    fragment: bool = False
    boxes: dict[int, list[float]] = field(default_factory=dict)
    bbox: list[float] | None = None
    thickness_px: float | None = None
    body: bool = False


def bbox_short_side(bbox: Any) -> float | None:
    """Short side of an [x0, y0, x1, y1] box, or None."""
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    return float(min(abs(bbox[2] - bbox[0]), abs(bbox[3] - bbox[1])))


def line_footprint(thickness_px: float | None, width: int, height: int) -> float:
    """Characteristic size of a line-like layer: eight line widths, bounded to the frame."""
    thickness = float(thickness_px) if thickness_px else 2.0
    return min(max(8.0 * thickness, 12.0), 0.08 * max(width, height))


def normalise_shape(name: Any) -> str:
    """Map a shape name to the state vocabulary (unknown names pass through lowercased)."""
    value = str(name or "region").strip().lower()
    return SHAPE_SYNONYMS.get(value, value)


def state_layers(state: dict[str, Any]) -> list[Layer]:
    """Reduce a state's static layers and tracks to binding records.

    Args:
        state: Parsed ``bench500-state/v1`` document.

    Returns:
        Layers, statics first, in state order.
    """
    width, height = int(state.get("width", 1024)), int(state.get("height", 1024))
    diagonal = math.hypot(width, height)
    frames_total = int(state.get("frames", 1))
    fragment_area = max(FRAGMENT_MIN_AREA_PX, FRAGMENT_AREA_FRACTION * width * height)
    layers: list[Layer] = []
    for layer in state.get("static_layers", []) or []:
        shape = normalise_shape(layer.get("shape_class"))
        rgb = [int(round(c)) for c in layer.get("rgb", [0, 0, 0])[:3]]
        if shape in LINE_SHAPES:
            footprint = line_footprint(layer.get("thickness_px"), width, height)
        else:
            footprint = bbox_short_side(layer.get("bbox")) or math.sqrt(
                float(layer.get("area", 1.0))
            )
        area = float(layer.get("area", footprint * footprint))
        layers.append(
            Layer(
                id=str(layer["id"]),
                kind="static",
                order=len(layers),
                rgb=rgb,
                rgbs=[rgb],
                shape_class=shape,
                footprint_px=max(footprint, 1.0),
                stationary=True,
                frames_present=frames_total,
                area_px=area,
                fragment=area <= fragment_area,
                bbox=[float(v) for v in layer["bbox"]]
                if isinstance(layer.get("bbox"), (list, tuple)) and len(layer["bbox"]) == 4
                else None,
                thickness_px=float(layer["thickness_px"]) if layer.get("thickness_px") else None,
                body=pr.filled_body([(layer.get("bbox"), area)], max(width, height)),
            )
        )
    for track in state.get("tracks", []) or []:
        shape = normalise_shape(track.get("shape_class"))
        rgb = [int(round(c)) for c in track.get("rgb", [0, 0, 0])[:3]]
        frames = [f for f in track.get("frames", []) or [] if isinstance(f, dict)]
        step = max(1, len(frames) // TRACK_SAMPLE_FRAMES)
        rgbs = [rgb]
        for frame in frames[::step]:
            colour = frame.get("rgb")
            if isinstance(colour, (list, tuple)) and len(colour) >= 3:
                colour = [int(round(c)) for c in colour[:3]]
                if all(rgb_distance(colour, seen) > 4.0 for seen in rgbs):
                    rgbs.append(colour)
        sides = [s for s in (bbox_short_side(f.get("bbox")) for f in frames) if s is not None]
        size = track.get("size_px")  # a plugin object's own [w, h]; its box turns as it tips
        if shape in LINE_SHAPES:
            footprint = line_footprint(track.get("thickness_px"), width, height)
        elif isinstance(size, (list, tuple)) and len(size) == 2 and min(size) > 0:
            footprint = float(min(size))
        elif sides:
            footprint = statistics.median(sides)
        else:
            areas = [float(f.get("area", 1.0)) for f in frames] or [1.0]
            footprint = math.sqrt(statistics.median(areas))
        centres = [(float(f["cx"]), float(f["cy"])) for f in frames if "cx" in f and "cy" in f]
        moved = 0.0
        if centres:
            x0, y0 = centres[0]
            moved = max(math.hypot(x - x0, y - y0) for x, y in centres)
        areas = [float(f["area"]) for f in frames if "area" in f]
        area = statistics.median(areas) if areas else float(footprint) ** 2
        fragment = area <= fragment_area
        limit = max(STATIONARY_PX_MIN, STATIONARY_PX_FRACTION * diagonal)
        if fragment:
            limit = max(limit, FRAGMENT_WANDER * diagonal)
        boxes = {
            int(f["f"]): [float(v) for v in f["bbox"]]
            for f in frames
            if "f" in f and isinstance(f.get("bbox"), (list, tuple)) and len(f["bbox"]) == 4
        }
        layers.append(
            Layer(
                id=str(track["id"]),
                kind="track",
                order=len(layers),
                rgb=rgb,
                rgbs=rgbs,
                shape_class=shape,
                footprint_px=max(float(footprint), 1.0),
                stationary=moved <= limit,
                frames_present=len(frames),
                area_px=area,
                fragment=fragment,
                boxes=boxes,
                thickness_px=float(track["thickness_px"]) if track.get("thickness_px") else None,
                body=pr.filled_body(
                    [(f.get("bbox"), f.get("area")) for f in frames], max(width, height)
                ),
            )
        )
    return layers


# ============================================================================ binding


def shape_match(layer_shape: str, element_shapes: list[str]) -> str | None:
    """How a layer's shape matches an element's shape classes: exact / family / wildcard / None."""
    shapes = [normalise_shape(s) for s in element_shapes] or ["region"]
    if layer_shape in shapes:
        return "exact"
    for shape in shapes:
        if any(layer_shape in fam and shape in fam for fam in SHAPE_FAMILIES):
            return "family"
    if layer_shape in SHAPE_WILDCARDS or any(s in SHAPE_WILDCARDS for s in shapes):
        return "wildcard"
    return None


def role_match(layer: Layer, role: str) -> str | None:
    """How a layer's kind (static / track) fits an element role: exact / soft / None."""
    if role in FLEX_ROLES:
        return "exact"
    if layer.kind == "track":
        if role in TRACK_ROLES:
            return "exact"
        if role in STATIC_ROLES and layer.stationary:
            return "soft"
        return None
    if role in STATIC_ROLES:
        return "exact"
    if role in IDLE_TRACK_ROLES:
        return "soft"
    return None


def hint_colours(element: dict[str, Any]) -> list[list[float]]:
    """An element's rgb_hint as a list of triples (empty when absent)."""
    hint = element.get("rgb_hint")
    if (
        isinstance(hint, (list, tuple))
        and len(hint) == 3
        and all(isinstance(c, (int, float)) for c in hint)
    ):
        return [list(hint)]
    if isinstance(hint, list):
        return [list(h) for h in hint if isinstance(h, (list, tuple)) and len(h) == 3]
    return []


@dataclass
class Match:
    """A candidate layer -> element binding and its score.

    Attributes:
        element_id: Card element id.
        score: Colour distance plus shape and role penalties (lower is better).
        colour_distance: RGB distance, or None when the element has no hint.
        shape: Shape match grade.
        role: Role match grade.
    """

    element_id: str
    score: float
    colour_distance: float | None
    shape: str
    role: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {
            "colour_distance": None if self.colour_distance is None else r3(self.colour_distance),
            "shape": self.shape,
            "role": self.role,
            "score": r3(self.score),
        }


def match_layer(layer: Layer, elements: list[dict[str, Any]]) -> tuple[Match | None, str]:
    """Pick the best element for a layer.

    Args:
        layer: The state layer.
        elements: Card elements in card order.

    Returns:
        ``(match_or_None, reason)`` -- the reason explains an unbound layer.
    """
    best: Match | None = None
    nearest_colour: tuple[float, str] | None = None
    rejections: list[str] = []
    for element in elements:
        hints = hint_colours(element)
        if hints:
            distance = min(pr.colour_bind_distance(c, h) for c in layer.rgbs for h in hints)
            if nearest_colour is None or distance < nearest_colour[0]:
                nearest_colour = (distance, element["id"])
            if distance > COLOUR_BIND_MAX:
                continue
            colour_score = distance
        else:
            distance = None
            colour_score = NO_HINT_COLOUR_SCORE
        shape = shape_match(layer.shape_class, split_shape_classes(element.get("shape_class")))
        if shape is None and layer.fragment:
            shape = "fragment"
        role = role_match(layer, str(element.get("role", "")))
        if shape is None or role is None:
            rejections.append(
                f"{element['id']}: " + ("shape" if shape is None else f"role {element.get('role')}")
            )
            continue
        score = colour_score + SHAPE_PENALTY[shape] + ROLE_PENALTY[role]
        if best is None or score < best.score - 1e-9:
            best = Match(element["id"], score, distance, shape, role)
    if best is not None:
        return best, ""
    if rejections:
        return None, "colour matched but " + "; ".join(rejections)
    if nearest_colour is not None:
        return None, (
            f"no element within RGB {COLOUR_BIND_MAX:.0f} "
            f"(nearest {nearest_colour[1]} at {nearest_colour[0]:.1f})"
        )
    return None, "card has no elements"


def box_inside(inner: list[float], outer: list[float], margin: float) -> bool:
    """True when ``inner`` lies inside ``outer`` grown by ``margin`` on every side."""
    return (
        inner[0] >= outer[0] - margin
        and inner[1] >= outer[1] - margin
        and inner[2] <= outer[2] + margin
        and inner[3] <= outer[3] + margin
    )


def on_blend(colour: list[int], a: list[int], b: list[int], tolerance: float) -> bool:
    """True when ``colour`` lies within ``tolerance`` of the RGB segment from ``a`` to ``b``."""
    ab = [float(y) - float(x) for x, y in zip(a, b)]
    length = sum(v * v for v in ab)
    if length <= 1e-9:
        return rgb_distance(colour, a) <= tolerance
    t = sum((float(c) - float(x)) * v for c, x, v in zip(colour, a, ab)) / length
    t = min(max(t, 0.0), 1.0)
    point = [float(x) + t * v for x, v in zip(a, ab)]
    return rgb_distance(colour, point) <= tolerance


def absorbing_parent(
    child: Layer,
    parents: list[Layer],
    background: list[int] | None = None,
    marks: frozenset[str] | set[str] = frozenset(),
) -> tuple[Layer, float] | None:
    """The bound track an unbound track rides inside, if any.

    A moving parent absorbs anything inside its box (highlights and rims drawn on a ball). A
    stationary parent absorbs only its own antialiased edge -- a child whose colour lies on the
    blend between the parent and the background (the pink fringe of a red ring being drawn) --
    so a separate object that happens to sit inside a ring's box is never swallowed. A
    stationary MARK parent (a ring/line element) also absorbs thin strokes (at most
    MARK_CHILD_MAX_THICKNESS_PX) that live only while it does: the arcs of G-219's red ring
    that cross a shape were recovered as ~20 dark (74, 76, 70) and pale (252, 252, 113) curve
    tracks, painted as separate grey decals.

    Args:
        child: An unbound track.
        parents: Bound tracks.
        background: Abstract background colour, for the blend test.
        marks: Ids of parents bound to a ring/line mark element.

    Returns:
        ``(parent, fraction of the child's frames inside the parent's box)`` for the best parent
        at or above ABSORB_MIN_FRACTION, else None.
    """
    if child.kind != "track" or not child.boxes:
        return None
    best: tuple[Layer, float] | None = None
    thin_child = (
        child.thickness_px is not None and child.thickness_px <= MARK_CHILD_MAX_THICKNESS_PX
    )
    for parent in parents:
        mark_stroke = (
            parent.id in marks
            and thin_child
            and all(frame in parent.boxes for frame in child.boxes)
        )
        if (
            parent.stationary
            and not mark_stroke
            and (
                background is None
                or not on_blend(child.rgb, parent.rgb, background, BLEND_TOLERANCE)
            )
        ):
            continue
        # A fade stage of a stationary object or a mark lives before (or after) the object
        # itself: G-217's red ring fades in through a pink (247, 108, 112) ring on frames 21-42
        # while the red track exists from frame 34, so per-frame boxes held it on 9 of 22
        # frames and it was built as a second hoop under the red one (and the growing ring's
        # own arc boxes are smaller than the stage). On the parent's blend it is measured
        # against the parent's all-frame box.
        resting = None
        if (
            (parent.stationary or parent.id in marks)
            and parent.boxes
            and background is not None
            and on_blend(child.rgb, parent.rgb, background, BLEND_TOLERANCE)
        ):
            boxes = list(parent.boxes.values())
            resting = [
                min(b[0] for b in boxes),
                min(b[1] for b in boxes),
                max(b[2] for b in boxes),
                max(b[3] for b in boxes),
            ]
        inside = 0
        for frame, box in child.boxes.items():
            outer = resting or parent.boxes.get(frame)
            if outer is None:
                continue
            short = min(outer[2] - outer[0], outer[3] - outer[1])
            margin = max(ABSORB_MARGIN_PX, ABSORB_MARGIN_FRACTION * short)
            inside += box_inside(box, outer, margin)
        fraction = inside / len(child.boxes)
        if fraction >= ABSORB_MIN_FRACTION and (best is None or fraction > best[1] + 1e-9):
            best = (parent, fraction)
    if best is not None or child.stationary:
        return best
    # A moving stroke with no body of its own (at most EDGE_SLIVER_MAX_THICKNESS_PX thick) rides
    # the outline of whichever moving object carries it: G-3's dark rims of sliding discs were
    # recovered as 1 px curve tracks that pass from one disc track to the next as the discs'
    # identities fragment (G-3/00000's t30 lies inside t8 on 31 and t10 on 36 of its 74
    # frames, 91 % together), so no single parent reaches the bar and the rims were built as
    # separate answer-bearing decals 32-44 px from where the disc pass put them.
    # A disc that comes to rest continues as a stationary track, so stationary carriers count
    # too, but only for a stroke that rides a moving one on at least half of its frames.
    if child.thickness_px is None or child.thickness_px > EDGE_SLIVER_MAX_THICKNESS_PX:
        return None
    # ... and only a stroke in fact: its area fits a line along its box's perimeter. A recorded
    # thickness can be wrong for a body (G-25/00000's 20053 px blue piece reads 1.0 px thick
    # and would have vanished into the grey rim beside it).
    widths = sorted(b[2] - b[0] + 1.0 for b in child.boxes.values())
    heights = sorted(b[3] - b[1] + 1.0 for b in child.boxes.values())
    perimeter = 2.0 * (widths[len(widths) // 2] + heights[len(heights) // 2])
    if child.area_px > UNION_STROKE_AREA_PER_PERIMETER * perimeter:
        return None
    covered = on_mover = 0
    counts: dict[str, int] = {}
    for frame, box in child.boxes.items():
        hit = moving_hit = False
        for parent in parents:
            outer = parent.boxes.get(frame)
            if outer is None:
                continue
            short = min(outer[2] - outer[0], outer[3] - outer[1])
            margin = max(ABSORB_MARGIN_PX, ABSORB_MARGIN_FRACTION * short)
            if box_inside(box, outer, margin):
                hit = True
                moving_hit |= not parent.stationary
                counts[parent.id] = counts.get(parent.id, 0) + 1
        if not hit:
            # A rim fragment linked across two overlapping discs spans arcs of both (G-174's
            # outline tracks jump between passing circles): inside the joint box of the
            # parents it touches.
            touching = [
                parent
                for parent in parents
                if frame in parent.boxes
                and not (
                    parent.boxes[frame][0] > box[2]
                    or parent.boxes[frame][2] < box[0]
                    or parent.boxes[frame][1] > box[3]
                    or parent.boxes[frame][3] < box[1]
                )
            ]
            if len(touching) >= 2:
                joint = [
                    min(parent.boxes[frame][0] for parent in touching),
                    min(parent.boxes[frame][1] for parent in touching),
                    max(parent.boxes[frame][2] for parent in touching),
                    max(parent.boxes[frame][3] for parent in touching),
                ]
                short = min(
                    min(
                        p.boxes[frame][2] - p.boxes[frame][0], p.boxes[frame][3] - p.boxes[frame][1]
                    )
                    for p in touching
                )
                margin = max(ABSORB_MARGIN_PX, ABSORB_MARGIN_FRACTION * short)
                if box_inside(box, joint, margin):
                    hit = True
                    moving_hit = any(not parent.stationary for parent in touching)
        covered += hit
        on_mover += moving_hit
    fraction = covered / len(child.boxes)
    if fraction < ABSORB_MIN_FRACTION or on_mover < UNION_MOVER_MIN_FRACTION * len(child.boxes):
        return None
    carrier = max(parents, key=lambda p: (counts.get(p.id, 0), -parents.index(p)))
    return carrier, fraction


def layer_box(layer: Layer) -> list[float] | None:
    """A static layer's bbox, or the union box of a stationary track (None for movers)."""
    if layer.kind == "static":
        return layer.bbox
    if not layer.stationary or not layer.boxes:
        return None
    boxes = list(layer.boxes.values())
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


def weak_shape_match(layer: Layer, match: Match) -> bool:
    """True when only colour ties a layer to its element: the fragment rule, or a thin
    fragment bound through the region/polygon wildcard (G-45's 1 px rims)."""
    if match.shape == "fragment":
        return True
    return (
        match.shape == "wildcard"
        and layer.fragment
        and layer.thickness_px is not None
        and layer.thickness_px <= EDGE_SLIVER_MAX_THICKNESS_PX
    )


def edge_parent(child: Layer, parents: list[Layer], frame_area: float) -> Layer | None:
    """The filled static object whose border a thin static sliver traces, if any.

    Args:
        child: A static layer or stationary track, bound only through the fragment rule or
            unbound.
        parents: Static layers bound on their own shape.
        frame_area: ``W x H`` of the abstract frame.

    Returns:
        The smallest parent whose box, grown by ``max(2 px, 10 %)`` of its short side, holds
        the sliver, or None when the sliver is thicker than EDGE_SLIVER_MAX_THICKNESS_PX.
    """
    box = layer_box(child)
    if box is None:
        return None
    if child.thickness_px is None or child.thickness_px > EDGE_SLIVER_MAX_THICKNESS_PX:
        return None
    best: Layer | None = None
    for parent in parents:
        parent_box = layer_box(parent)
        if parent.id == child.id or parent_box is None:
            continue
        if parent.shape_class not in EDGE_PARENT_SHAPES:
            continue
        # A speck in the parent's own colour is the parent itself, however large the parent:
        # G-222/00002's orange disc (17.5 % of the frame) shows its colour at the tangent
        # point until the black mark covers it, and those 41 px became a 4 px slab hidden
        # inside the disc's coin, absent from the ID pass on 26 frames.
        own_colour = (
            rgb_distance(child.rgb, parent.rgb) <= EDGE_SAME_COLOUR_RGB
            and child.area_px <= EDGE_SAME_COLOUR_MAX_AREA_FRACTION * parent.area_px
        )
        if parent.area_px > EDGE_PARENT_MAX_AREA_FRACTION * frame_area and not own_colour:
            continue
        short = min(parent_box[2] - parent_box[0], parent_box[3] - parent_box[1])
        margin = max(ABSORB_MARGIN_PX, ABSORB_MARGIN_FRACTION * short)
        if box_inside(box, parent_box, margin) and (best is None or parent.area_px < best.area_px):
            best = parent
    return best


def lightness(rgb: list[float] | tuple[float, ...]) -> float:
    """CIE L* (0-100) of an sRGB 0-255 colour."""
    r, g, b = rgb_to_linear(list(rgb))
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return 116.0 * y ** (1.0 / 3.0) - 16.0 if y > 216.0 / 24389.0 else y * 24389.0 / 27.0


def with_lightness(rgb: list[float], target_l: float) -> list[int]:
    """The colour scaled in linear light (hue and chroma ratio kept) to CIE L* ``target_l``."""
    linear = rgb_to_linear(rgb)
    y = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    target_l = min(max(target_l, 0.0), 100.0)
    y_target = ((target_l + 16.0) / 116.0) ** 3 if target_l > 8.0 else target_l * 27.0 / 24389.0
    if y <= 1e-6:
        return linear_to_rgb([min(1.0, y_target)] * 3)
    factor = y_target / y
    scaled = [c * factor for c in linear]
    peak = max(scaled)
    if peak > 1.0:  # out of gamut: keep the lightness, pull toward grey
        grey = y_target
        t = (1.0 - grey) / max(peak - grey, 1e-6)
        scaled = [grey + (c - grey) * t for c in scaled]
    return linear_to_rgb([min(1.0, max(0.0, c)) for c in scaled])


def separate_structure_from_ground(
    bindings: list[dict[str, Any]],
    element_by_id: dict[str, dict[str, Any]],
    ground_rgb: list[int],
    pbr_by_name: dict[str, dict[str, Any]],
) -> list[str]:
    """Re-value low-contrast structure layers so they render as visible structure.

    A structure layer (a static binding on a structure/static/background element, a structure
    archetype, or a line shape) whose rendered colour sits within STRUCTURE_MIN_DELTA_L CIE L*
    of the ground vanishes: G-13's light-grey 1 px lattice on a light ground. Where the colour
    is free or achromatic (so value is not the answer), it is moved to STRUCTURE_TARGET_DELTA_L
    darker than the ground (lighter on a dark ground), in linear light so its hue survives; a
    tinted scan scales its tint (within the peak-reflectance and TINT_MAX bounds) or, when it
    cannot, becomes a flat colour. Answer-bearing chromatic layers are never touched.

    Args:
        bindings: Plan bindings, edited in place.
        element_by_id: Card elements.
        ground_rgb: The ground's expected sRGB colour.
        pbr_by_name: Index PBR entries by name.

    Returns:
        The adjusted layer ids.
    """
    ground_l = lightness(ground_rgb)
    adjusted: list[str] = []
    for b in bindings:
        if b["kind"] != "static" or not b["build"] or b["colour_rule"] == "keep_exact":
            continue
        role = (element_by_id.get(b["element"] or "") or {}).get("role")
        structure = (
            role in STRUCTURE_ROLES
            or b["archetype"] in STRUCTURE_ARCHETYPES
            or b["shape_class"] in LINE_SHAPES
        )
        if not structure:
            continue
        chromatic = hsv(b["expected_rgb"])[1] >= ACHROMATIC_SATURATION
        if b["colour_rule"] != "free" and (chromatic or b["answer_bearing"]):
            continue
        shown = (
            [c * GROOVE_FLOOR_FACTOR for c in b["expected_rgb"]]
            if (b["archetype"] == "groove")
            else b["expected_rgb"]
        )
        if abs(lightness(shown) - ground_l) >= STRUCTURE_MIN_DELTA_L:
            continue
        direction = -1.0 if ground_l >= 50.0 else 1.0
        target_l = ground_l + direction * STRUCTURE_TARGET_DELTA_L
        if b["archetype"] == "groove":
            target_l = min(100.0, target_l / GROOVE_FLOOR_FACTOR)
        target = with_lightness(b["expected_rgb"], target_l)
        before = list(b["expected_rgb"])
        entry = pbr_by_name.get(b["pbr"] or "")
        if entry is not None:
            old = rgb_to_linear(b["expected_rgb"])
            new = rgb_to_linear(target)
            y_old = 0.2126 * old[0] + 0.7152 * old[1] + 0.0722 * old[2]
            y_new = 0.2126 * new[0] + 0.7152 * new[1] + 0.0722 * new[2]
            factor = y_new / max(y_old, 1e-6)
            tint = [t * factor for t in (b["tint_linear"] or [1.0, 1.0, 1.0])]
            peaks = entry.get("albedo_linear_p99") or entry["albedo_linear"]
            if max(tint) <= TINT_MAX and max(t * q for t, q in zip(tint, peaks)) <= (
                TINT_PEAK_REFLECTANCE
            ):
                b["tint_linear"] = [r4(t) for t in tint]
                b["expected_rgb"] = linear_to_rgb(
                    [a * t for a, t in zip(entry["albedo_linear"], tint)]
                )
            else:
                b["pbr"], b["tint_linear"], b["tile_world"], b["uv_scale"] = None, None, None, None
                b["expected_rgb"] = target
        else:
            b["expected_rgb"] = target
        b["base_rgb"] = list(b["expected_rgb"]) if b["pbr"] is None else target
        b["contrast_adjusted"] = {
            "from_rgb": before,
            "to_rgb": list(b["expected_rgb"]),
            "ground_rgb": list(ground_rgb),
            "delta_l": r3(abs(lightness(b["expected_rgb"]) - ground_l)),
        }
        b["note"] = "; ".join(
            x for x in (b["note"], f"re-valued off the ground (L* {ground_l:.0f})") if x
        )
        adjusted.append(b["layer"])
    return adjusted


def parse_count(value: Any) -> tuple[int, int] | None:
    """Parse an element count ("1", "2-4", 3) into an inclusive range; None if unconstrained."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value, value
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"\d+", text):
            return int(text), int(text)
        found = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", text)
        if found:
            return int(found.group(1)), int(found.group(2))
    return None


# ============================================================================ materials


@dataclass
class MaterialChoice:
    """A resolved surface.

    Attributes:
        pbr: PBR set name, or None for a flat colour.
        base_rgb: The colour the surface should read as (0-255 sRGB).
        tint_linear: Per-channel linear multiplier over the set's colour map, or None.
        expected_rgb: Predicted mean appearance (albedo x tint), 0-255 sRGB.
        roughness: Mean roughness.
        tile_world: Life-size tile width in world units.
        note: Why this was chosen.
    """

    pbr: str | None
    base_rgb: list[int]
    tint_linear: list[float] | None
    expected_rgb: list[int]
    roughness: float
    tile_world: float | None
    note: str = ""


def tint_towards(
    albedo_linear: list[float],
    target_rgb: list[float],
    albedo_p99: list[float] | None = None,
) -> tuple[list[float], float]:
    """Hue-exact multiplicative tint of a map with mean ``albedo_linear`` toward a target.

    ``tint = scale * target / albedo`` per channel. With ``scale = 1`` the map's mean lands
    exactly on the target; ``scale`` drops below 1 only when that would push the map's
    99th-percentile texel past TINT_PEAK_REFLECTANCE or a channel past TINT_MAX. All three
    channels scale together, so hue and saturation are always the target's.

    Args:
        albedo_linear: The set's mean linear albedo.
        target_rgb: 0-255 sRGB target.
        albedo_p99: Per-channel 99th-percentile linear albedo (defaults to the mean).

    Returns:
        ``(tint_linear, scale)`` with scale in (0, 1].
    """
    target = rgb_to_linear(target_rgb)
    ratios = [t / max(a, 1e-4) for t, a in zip(target, albedo_linear)]
    peaks = albedo_p99 or albedo_linear
    brightest = max(r * p for r, p in zip(ratios, peaks))
    scale = 1.0
    if brightest > TINT_PEAK_REFLECTANCE:
        scale = TINT_PEAK_REFLECTANCE / brightest
    if max(ratios) * scale > TINT_MAX:
        scale = TINT_MAX / max(ratios)
    return [r4(r * scale) for r in ratios], scale


def set_tag_score(entry: dict[str, Any], weights: dict[str, float]) -> float:
    """How well a PBR set's tags answer a hint's weighted material tags (0 = no match)."""
    return max((weights.get(tag, 0.0) for tag in entry.get("tags", [])), default=0.0)


def material_candidates(
    hint_text: str,
    target_rgb: list[float] | None,
    rule: str,
    pbrs: list[dict[str, Any]],
    *,
    tinted: bool,
    avoid_red: bool,
    ground: bool = False,
    render_scale: bool = True,
    wants_dark: bool | None = None,
) -> list[tuple[float, float, str, MaterialChoice]]:
    """Score every PBR set for a hint.

    Args:
        hint_text: Material hint (and description) text.
        target_rgb: Colour the surface must carry (keep rules) or should lean to (colour word).
        rule: ``keep_exact``, ``keep_hue`` or ``free``.
        pbrs: Index PBR entries.
        tinted: Whether a tint toward target_rgb is applied.
        avoid_red: Demote red-hazard sets (an answer layer is red).
        ground: Apply the ground exclusions (patterned, printed-motif, unrequested dark maps,
            and -- while any other set survives -- the index's render-scale ``ground_hazards``).
        render_scale: Internal; False once the ground_hazards filter has been applied.

    Returns:
        ``(tag_score, penalty, name, choice)`` for every feasible set, best first.
    """
    words = text_words(hint_text)
    weights = weighted_material_tags(words)
    value_target = next((VALUE_WORDS[w] for w in words if w in VALUE_WORDS), None)
    finish_target = next((FINISH_WORDS[w] for w in words if w in FINISH_WORDS), None)
    if wants_dark is None:
        wants_dark = (value_target is not None and value_target <= 0.4) or (
            target_rgb is not None and hsv(target_rgb)[2] <= 0.4
        )
    out: list[tuple[float, float, str, MaterialChoice]] = []
    if ground and render_scale:
        # Stripes that alias at render scale, fine noise and dead-flat maps make bad grounds
        # (asset index ``ground_hazards``); used only while some other set survives.
        usable = [e for e in pbrs if not e.get("ground_hazards")]
        if usable and len(usable) < len(pbrs):
            fallback = material_candidates(
                hint_text, target_rgb, rule, usable, tinted=tinted, avoid_red=avoid_red,
                ground=True, render_scale=False, wants_dark=wants_dark,
            )  # fmt: skip
            if fallback:
                return fallback
    for entry in pbrs:
        hazards_here = set(entry.get("tint_hazards", []))
        if ground and (
            hazards_here & GROUND_EXCLUDED_HAZARDS
            or ("dark" in hazards_here and not wants_dark)
            or float(entry.get("chroma_spread", 0.0)) >= GROUND_PRINT_CHROMA_SPREAD
        ):
            continue
        tag_score = set_tag_score(entry, weights)
        albedo_rgb = entry["albedo_rgb"]
        penalty = 0.0
        if tinted and target_rgb is not None:
            # A near-black scan cannot be lifted, but it can carry a near-black colour.
            blocking = hazards_here - ({"dark"} if hsv(target_rgb)[2] <= 0.4 else set())
            if blocking:
                continue
            tint, scale = tint_towards(
                entry["albedo_linear"], target_rgb, entry.get("albedo_linear_p99")
            )
            if rule == "keep_exact":
                if (
                    scale < KEEP_EXACT_MIN_SCALE
                    or entry.get("value_spread", 99.0) > KEEP_EXACT_MAX_VALUE_SPREAD
                    or entry.get("chroma_spread", 99.0) > KEEP_EXACT_MAX_CHROMA_SPREAD
                ):
                    continue
            elif scale < KEEP_HUE_MIN_SCALE:
                continue
            expected = linear_to_rgb([c * scale for c in rgb_to_linear(target_rgb)])
            # Prefer the scan already closest to the target: less value lost, less colour
            # distance to bridge, and less amplification of the map's own noise.
            penalty += (
                (1.0 - scale)
                + 0.5 * rgb_distance(albedo_rgb, target_rgb) / 441.7
                + 0.1 * max(0.0, math.log2(max(max(tint), 1e-6)))
                + TEXTURE_CONTRAST_WEIGHT * min(1.0, float(entry.get("value_spread", 0.0)) / 45.0)
            )
            base = [int(round(c)) for c in target_rgb]
        else:
            tint = None
            expected = list(albedo_rgb)
            base = list(albedo_rgb)
            if target_rgb is not None:
                penalty += rgb_distance(albedo_rgb, target_rgb) / 441.7
            else:
                # Nothing names a colour: lean neutral, and toward any tone word.
                penalty += 0.5 * float(entry.get("saturation", 0.0))
                if value_target is not None:
                    penalty += abs(float(entry.get("value", 0.5)) - value_target)
            if "decorative" in entry.get("hazards", []) and "motif" in hazards_here:
                penalty += 0.2
        if avoid_red and "red" in entry.get("hazards", []):
            penalty += 1.0
        roughness = entry.get("roughness_mean")
        if finish_target is not None and roughness is not None:
            penalty += FINISH_WEIGHT * abs(float(roughness) - finish_target)
        choice = MaterialChoice(
            pbr=entry["name"],
            base_rgb=base,
            tint_linear=tint,
            expected_rgb=expected,
            roughness=r3(roughness if roughness is not None else DEFAULT_ROUGHNESS),
            tile_world=entry.get("tile_world"),
        )
        out.append((tag_score, penalty, entry["name"], choice))
    out.sort(key=lambda item: (-item[0], round(item[1], 6), item[2]))
    return out


def seeded_order(
    candidates: list[tuple[float, float, str, MaterialChoice]], rng: random.Random
) -> list[tuple[float, float, str, MaterialChoice]]:
    """Shuffle the leading tie group (same tag score, penalty within TIE_MARGIN) with the seed."""
    if not candidates:
        return candidates
    top_tag, top_penalty = candidates[0][0], candidates[0][1]
    group = [c for c in candidates if c[0] == top_tag and c[1] <= top_penalty + TIE_MARGIN + 1e-9]
    rest = candidates[len(group) :]
    group = sorted(group, key=lambda c: c[2])
    rng.shuffle(group)
    return group + rest


def unplain_hazards(entry: dict[str, Any]) -> list[str]:
    """The ``PLAIN_SURFACE_EXCLUDED_HAZARDS`` an index PBR entry carries (sorted, may be empty)."""
    return sorted(set(entry.get("ground_hazards") or []) & PLAIN_SURFACE_EXCLUDED_HAZARDS)


def resolve_material(
    hint_text: str,
    rule: str,
    layer_rgb: list[int] | None,
    pbrs: list[dict[str, Any]],
    rng: random.Random,
    *,
    avoid_red: bool,
    plain: bool = False,
) -> MaterialChoice:
    """Resolve an element's material hint to a PBR set (or a flat colour).

    Args:
        hint_text: ``material_hint`` plus ``description``.
        rule: Colour rule.
        layer_rgb: Measured colour of the bound layer.
        pbrs: Index PBR entries.
        rng: Seeded stream for this element.
        avoid_red: Demote red-hazard sets.
        plain: An answer-bearing surface under a keep rule: skip sets carrying a
            ``PLAIN_SURFACE_EXCLUDED_HAZARDS`` pattern (after the seeded shuffle, so a plain
            pick is unchanged); when every named set is patterned the result is a flat colour.

    Returns:
        The choice.
    """
    words = text_words(hint_text)
    if rule in ("keep_hue", "keep_exact") and layer_rgb is not None:
        target: list[float] | None = list(layer_rgb)
        tinted = True
    else:
        word_colour = colour_target_from_words(words)
        target = list(word_colour) if word_colour else None
        tinted = target is not None
    candidates = material_candidates(
        hint_text, target, rule, pbrs, tinted=tinted, avoid_red=avoid_red
    )
    patterned = (
        {e["name"]: unplain_hazards(e) for e in pbrs if unplain_hazards(e)}
        if plain and tinted and rule in ("keep_hue", "keep_exact")
        else {}
    )
    matched = [c for c in candidates if c[0] > 0.0]
    skipped: list[str] = []
    if matched:
        ordered = seeded_order(matched, rng)
        pick = next((c for c in ordered if c[2] not in patterned), None)
        skipped = [c[2] for c in ordered if c[2] in patterned]
        if pick is not None:
            tag_score, penalty, _, choice = pick
            choice.note = f"tag score {tag_score:.2f}, penalty {penalty:.3f}"
            if pick is not ordered[0]:
                first = ordered[0][2]
                choice.note += f"; skipped patterned {first} ({','.join(patterned[first])})"
            return choice
    base = [int(round(c)) for c in (target or layer_rgb or [128, 128, 128])]
    weights = weighted_material_tags(words)
    named = sorted(
        (e for e in pbrs if set_tag_score(e, weights) > 0.0),
        key=lambda e: (-set_tag_score(e, weights), e["name"]),
    )
    if named and skipped:
        # Every scan the hint names that could carry the colour paints a pattern over it.
        roughness = named[0].get("roughness_mean")
        return MaterialChoice(
            pbr=None,
            base_rgb=base,
            tint_linear=None,
            expected_rgb=base,
            roughness=r3(roughness if roughness is not None else DEFAULT_ROUGHNESS),
            tile_world=None,
            note=f"{', '.join(skipped)} patterned at render scale on an answer surface; flat",
        )
    if named:
        # The hint names a material the index has, but no scan of it can carry this colour
        # (a pink "wooden ball" on a brown wood scan multiplies to near-black). A flat colour
        # with that material's measured roughness keeps the surface response and the answer;
        # an unrelated scan that happens to tint well would keep neither the look nor the name.
        roughness = named[0].get("roughness_mean")
        return MaterialChoice(
            pbr=None,
            base_rgb=base,
            tint_linear=None,
            expected_rgb=base,
            roughness=r3(roughness if roughness is not None else DEFAULT_ROUGHNESS),
            tile_world=None,
            note=f"{named[0]['name']} matches the hint but cannot carry {rule} {base}; flat colour",
        )
    flat_word = next((w for w in words if w in FLAT_MATERIAL_WORDS), None)
    if flat_word is not None:
        finish = next((FINISH_WORDS[w] for w in words if w in FINISH_WORDS), None)
        return MaterialChoice(
            pbr=None,
            base_rgb=base,
            tint_linear=None,
            expected_rgb=base,
            roughness=r3(finish if finish is not None else FLAT_MATERIAL_WORDS[flat_word]),
            tile_world=None,
            note=f"{flat_word!r} has no scanned set; flat colour",
        )
    # Nothing named: any dielectric scan by albedo closeness. Metals are a different BRDF and
    # are only used when the hint asks for metal.
    tags_of = {e["name"]: set(e.get("tags", [])) for e in pbrs}
    unnamed = [c for c in candidates if "metal" not in tags_of.get(c[2], set())] or candidates
    if unnamed:
        pick = next((c for c in seeded_order(unnamed, rng) if c[2] not in patterned), None)
        if pick is not None:
            tag_score, penalty, _, choice = pick
            choice.note = f"no material word matched; closest albedo, penalty {penalty:.3f}"
            return choice
    return MaterialChoice(
        pbr=None,
        base_rgb=base,
        tint_linear=None,
        expected_rgb=base,
        roughness=DEFAULT_ROUGHNESS,
        tile_world=None,
        note=f"no PBR set can carry {rule} {base}; flat colour",
    )


def ground_variant(
    entry: dict[str, Any],
    factor_tint: list[float] | None,
    roughness: float,
    tile_world: float | None,
) -> MaterialChoice | None:
    """A scan tinted by ``factor_tint`` (None = untinted), or None when the tint is unusable."""
    if factor_tint is None:
        rgb = list(entry["albedo_rgb"])
        return MaterialChoice(entry["name"], rgb, None, rgb, roughness, tile_world)
    peaks = entry.get("albedo_linear_p99") or entry["albedo_linear"]
    if (
        max(factor_tint) > GROUND_TINT_MAX
        or max(t * p for t, p in zip(factor_tint, peaks)) > TINT_PEAK_REFLECTANCE * 1.0001
    ):
        return None
    expected = linear_to_rgb([a * t for a, t in zip(entry["albedo_linear"], factor_tint)])
    return MaterialChoice(
        entry["name"], expected, [r4(t) for t in factor_tint], expected, roughness, tile_world
    )


def luminance_linear(linear: list[float]) -> float:
    """Relative luminance of a linear RGB triple."""
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ground_scan_variants(
    entry: dict[str, Any],
    roughness: float,
    value_l: float | None,
    hue_rgb: list[int] | None,
) -> list[MaterialChoice]:
    """Value variants of one class-matched scan, the card's lightness/hue first.

    With a hue word the map is tinted hue-exact toward that colour (at the card's lightness when
    one is named); with only a lightness word ("black tatami", "rain-darkened tarmac") it is
    scaled uniformly, keeping the scan's own hue; with neither it is left untinted. Then the same
    look at x0.5 and x2 luminance, for clashes and for domain diversity, keeping the class.
    """
    tile = entry.get("tile_world")
    albedo = entry["albedo_linear"]
    base_tint: list[float] | None = None
    if hue_rgb is not None:
        target = with_lightness(hue_rgb, value_l) if value_l is not None else list(hue_rgb)
        base_tint, _ = tint_towards(albedo, target, entry.get("albedo_linear_p99"))
    elif value_l is not None:
        target_y = luminance_linear(rgb_to_linear(pr.neutral_at_lightness(value_l)))
        factor = target_y / max(luminance_linear(albedo), 1e-6)
        base_tint = [factor, factor, factor]
    out: list[MaterialChoice] = []
    first = ground_variant(entry, base_tint, roughness, tile)
    if first is None and base_tint is not None:
        # The card's lightness cannot be reached within the tint bounds: get as close as allowed.
        peaks = entry.get("albedo_linear_p99") or albedo
        cap = min(
            GROUND_TINT_MAX / max(base_tint),
            TINT_PEAK_REFLECTANCE / max(t * p for t, p in zip(base_tint, peaks)),
        )
        first = ground_variant(entry, [t * cap * 0.999 for t in base_tint], roughness, tile)
    if first is not None:
        out.append(first)
    anchor = first.tint_linear if first is not None and first.tint_linear else [1.0, 1.0, 1.0]
    for factor in GROUND_VALUE_STEPS:
        variant = ground_variant(entry, [t * factor for t in anchor], roughness, tile)
        if variant is not None:
            out.append(variant)
    return out


def resolve_ground(
    domain: dict[str, Any],
    background_rgb: list[int],
    answer_colours: list[list[int]],
    pbrs: list[dict[str, Any]],
    rng: random.Random,
    *,
    avoid_looks: list[dict[str, Any]] | None = None,
    soft_colours: list[list[int]] | None = None,
) -> tuple[MaterialChoice, dict[str, Any]]:
    """Resolve the ground from the card's words and keep it off every answer colour.

    Order of authority (G-219/00003 production: four of five domains -- "black glass counter",
    "matte charcoal laminate", "black tatami", "rain-darkened tarmac" -- walked 59-71 candidates
    past every class match to the same white Paper001, because 20 grey ring fragments counted as
    answer colours):

    1. **Class.** A finish word before any scanned-material word (glass, water) gives a flat
       finish ground; otherwise only scans whose tags match the hint are considered while any
       exists.
    2. **Lightness.** The card's value word ("black" L* 12, "charcoal" 24, "dark" 26, "pale" 85)
       tints the scan uniformly to that lightness (hue words tint hue-exact).
    3. **Answer clash.** Value-shifted variants of the SAME class are tried; if every one clashes
       the best-separated class match is kept with ``clash: true`` and the answer objects are
       outlined by presentation -- the ground is never swapped to an unrelated material.
    4. **Diversity.** A variant that looks like a previous domain's ground (``avoid_looks``,
       presentation.same_look) is skipped while any other class-matched variant remains.

    ``keep_colour`` grounds are resolved as before (tinted to the abstract background, never
    swapped, only flagged).

    Args:
        domain: Card domain.
        background_rgb: The abstract background colour (used when keep_colour is true).
        answer_colours: Colours of built answer-bearing layers the ground must stay off (thin
            marks and fragments excluded: marks get their own presentation).
        pbrs: Index PBR entries.
        rng: Seeded stream for the ground.
        avoid_looks: Ground look signatures of this sample's earlier domains.
        soft_colours: Colours of thin answer marks: avoided when a variant allows, otherwise
            left to the mark's presentation (emissive ink, halo).

    Returns:
        ``(choice, report)``; the report records tries, clash, finish, class match, the value
        target, the look and any duplicate.
    """
    ground = domain.get("ground") or {}
    text = f"{ground.get('material_hint', '')} {ground.get('description', '')}"
    words = text_words(text)
    keep_colour = ground.get("keep_colour") is True
    avoid_red = any(is_red(c) for c in answer_colours)
    avoid_looks = list(avoid_looks or [])

    def clashes(colour: list[int]) -> list[list[int]]:
        return [c for c in answer_colours if colours_clash(colour, c)]

    def report(choice: MaterialChoice, **extra: Any) -> dict[str, Any]:
        clash = clashes(choice.expected_rgb)
        look = pr.look_signature(
            {"pbr": choice.pbr, "finish": extra.get("finish"), "expected_rgb": choice.expected_rgb}
        )
        duplicate = next(
            (int(prev["domain"]) for prev in avoid_looks if pr.same_look(look, prev)), None
        )
        return {
            "clash": bool(clash),
            "clash_colours": clash,
            "keep_colour": keep_colour,
            "look": look,
            "duplicate_of": duplicate,
            **extra,
        }

    if keep_colour:
        target = list(background_rgb)
        candidates = seeded_order(
            material_candidates(
                text, target, "keep_hue", pbrs, tinted=True, avoid_red=avoid_red, ground=True
            ),
            rng,
        )
        for tries, (tag_score, penalty, _name, choice) in enumerate(candidates, start=1):
            if choice.tint_linear is not None and max(choice.tint_linear) > GROUND_TINT_MAX:
                continue
            choice.note = f"tag score {tag_score:.2f}, penalty {penalty:.3f}, try {tries}"
            return choice, report(choice, tries=tries, finish=None, class_matched=tag_score > 0)
        base = [int(round(c)) for c in background_rgb]
        choice = MaterialChoice(None, base, None, base, DEFAULT_ROUGHNESS, None, "no PBR sets")
        return choice, report(choice, tries=0, finish=None, class_matched=False)

    material_words = {w for w in words if w in MATERIAL_SYNONYMS}
    finish = pr.ground_finish(words, material_words)
    value_l = pr.ground_value_target(words)
    word_colour = colour_target_from_words(words)
    hue_rgb = (
        list(word_colour)
        if word_colour is not None and hsv(word_colour)[1] >= ACHROMATIC_SATURATION
        else None
    )
    finish_word = next((FINISH_WORDS[w] for w in words if w in FINISH_WORDS), None)

    # (label, tag_score, penalty, choice, class_matched)
    options: list[tuple[str, float, float, MaterialChoice, bool]] = []
    if finish is not None:
        base_l = value_l if value_l is not None else pr.FINISH_DEFAULT_L[finish]
        steps = (0.0, 14.0, 28.0) if base_l < 50.0 else (0.0, -14.0, -28.0)
        for step in steps:
            colour = pr.finish_colour(finish, base_l + step, hue_rgb)
            choice = MaterialChoice(None, colour, None, colour, pr.FINISH_ROUGHNESS[finish], None)
            options.append((f"flat {finish}", 1.0, abs(step) / 100.0, choice, True))
    else:
        wants_dark = value_l is not None and value_l <= 40.0
        # Render-scale ground hazards (stripes, fine noise, dead-flat, mirror) stay excluded:
        # a class whose only scans are hazards ("laminate" -> the flat plastics) keeps the card's
        # lightness on the closest usable scans instead.
        matched = [
            c
            for c in material_candidates(
                text, None, "free", pbrs, tinted=False, avoid_red=avoid_red, ground=True,
                wants_dark=wants_dark,
            )
            if c[0] > 0.0
        ]  # fmt: skip
        by_name = {e["name"]: e for e in pbrs}
        for tag_score, penalty, name, choice in seeded_order(matched, rng):
            for variant in ground_scan_variants(by_name[name], choice.roughness, value_l, hue_rgb):
                options.append((name, tag_score, penalty, variant, True))
        if not matched and (value_l is not None or hue_rgb is not None):
            # No scan of the class: the card's lightness still holds, on the closest scans.
            for tag_score, penalty, name, choice in seeded_order(
                material_candidates(
                    text, None, "free", pbrs, tinted=False, avoid_red=avoid_red, ground=True,
                    wants_dark=wants_dark,
                ),
                rng,
            )[:GROUND_UNMATCHED_SETS]:  # fmt: skip
                for variant in ground_scan_variants(
                    by_name[name], choice.roughness, value_l, hue_rgb
                ):
                    options.append((name, tag_score, penalty, variant, False))
        if not matched:
            target = (
                with_lightness(hue_rgb, value_l)
                if hue_rgb is not None and value_l is not None
                else (
                    hue_rgb or (pr.neutral_at_lightness(value_l) if value_l is not None else None)
                )
            )
            unmatched = seeded_order(
                material_candidates(
                    text, target, "free", pbrs, tinted=target is not None, avoid_red=avoid_red,
                    ground=True, wants_dark=wants_dark,
                ),
                rng,
            )  # fmt: skip
            if target is not None:
                unmatched += material_candidates(
                    text, None, "free", pbrs, tinted=False, avoid_red=avoid_red, ground=True
                )
            for tag_score, penalty, name, choice in unmatched:
                if choice.tint_linear is not None and max(choice.tint_linear) > GROUND_TINT_MAX:
                    continue
                options.append((name, tag_score, penalty, choice, False))
    if finish_word is not None and finish is None:
        for _, _, _, choice, _ in options:
            choice.roughness = r3(0.5 * choice.roughness + 0.5 * finish_word)

    seen: set[tuple[Any, ...]] = set()
    tries = 0
    soft = list(soft_colours or [])
    best: tuple[tuple[Any, ...], MaterialChoice, str, float, float, bool] | None = None
    for label, tag_score, penalty, choice, class_matched in options:
        signature = (choice.pbr, tuple(choice.tint_linear or ()), tuple(choice.expected_rgb))
        if signature in seen:
            continue
        seen.add(signature)
        tries += 1
        look = pr.look_signature(
            {"pbr": choice.pbr, "finish": finish, "expected_rgb": choice.expected_rgb}
        )
        duplicate = any(pr.same_look(look, prev) for prev in avoid_looks)
        hard = clashes(choice.expected_rgb)
        soft_hit = [c for c in soft if soft_clash(choice.expected_rgb, c)]
        if not hard and not duplicate and not soft_hit:
            choice.note = (
                f"{label}: tag score {tag_score:.2f}, penalty {penalty:.3f}, try {tries}"
                + ("" if class_matched else "; no set matches the card's material")
            )
            return choice, report(
                choice, tries=tries, finish=finish, class_matched=class_matched,
                value_target_l=value_l, mark_clash=False,
            )  # fmt: skip
        margin = min(separation(choice.expected_rgb, c) for c in answer_colours) if hard else 0.0
        # The least-bad option: the card's material class, then no solid answer clash (a thin
        # mark has its own presentation), then distinct from earlier domains, then no mark
        # clash, then the widest separation. The first option at the best rank wins.
        rank = (class_matched, not hard, not duplicate, not soft_hit, round(margin, 6))
        if best is None or rank > best[0]:
            best = (rank, choice, label, tag_score, penalty, class_matched)
    if best is not None:
        rank, choice, label, tag_score, penalty, class_matched = best
        choice.note = (
            f"{label}: tag score {tag_score:.2f}, penalty {penalty:.3f}; "
            "no variant free of every clash and repeat; kept the card's material"
        )
        return choice, report(
            choice, tries=tries, finish=finish, class_matched=class_matched,
            value_target_l=value_l, mark_clash=not rank[3],
        )  # fmt: skip
    base = [int(round(c)) for c in (hue_rgb or background_rgb)]
    choice = MaterialChoice(None, base, None, base, DEFAULT_ROUGHNESS, None, "no PBR sets")
    return choice, report(
        choice, tries=0, finish=finish, class_matched=False, value_target_l=value_l
    )


# ============================================================================ world


def resolve_surround(
    domain: dict[str, Any],
    ground: MaterialChoice,
    view: str,
    pbrs: list[dict[str, Any]],
    rng: random.Random,
    *,
    avoid_red: bool,
    avoid_sets: list[str] | None = None,
) -> dict[str, Any]:
    """The surface around the play area's board, seen in the framing margin.

    Open-ground worlds and side views get no board. Otherwise the category's words pick an
    untinted scan (render-scale ground hazards excluded) that differs from the ground set and
    sits at least SURROUND_MIN_DELTA_L CIE L* from it, so the board edge reads; failing that, a
    neutral flat colour SURROUND_FLAT_DELTA_L darker (lighter on a dark ground).

    Args:
        domain: Card domain.
        ground: The resolved ground.
        view: Card view.
        pbrs: Index PBR entries.
        rng: Seeded stream for the surround.
        avoid_red: Demote red-hazard sets.
        avoid_sets: Surround sets of this sample's earlier domains, used only when nothing else
            qualifies (G-219/00003 d0 and d2 both stood on Marble012).

    Returns:
        The plan's ``surround`` block.
    """
    category = str(domain.get("world_category") or "")
    if view == "side" or str(domain.get("camera")) == "side":
        return {"board": False, "note": "side view: the floor and backdrop fill the margin"}
    if category in OPEN_GROUND_CATEGORIES or category not in SURROUND_WORDS:
        return {"board": False, "note": f"{category or 'unknown'}: open ground continues"}
    ground_l = lightness(ground.expected_rgb)
    candidates = [
        c
        for c in material_candidates(
            SURROUND_WORDS[category],
            None,
            "free",
            pbrs,
            tinted=False,
            avoid_red=avoid_red,
            ground=True,
        )  # fmt: skip
        if c[2] != ground.pbr
        and abs(lightness(c[3].expected_rgb) - ground_l) >= SURROUND_MIN_DELTA_L
    ]
    fresh = [c for c in candidates if c[2] not in set(avoid_sets or [])]
    ordered = seeded_order(fresh or candidates, rng)
    if ordered:
        tag_score, penalty, name, choice = ordered[0]
        return {
            "board": True,
            "pbr": name,
            "base_rgb": choice.base_rgb,
            "tint_linear": None,
            "expected_rgb": choice.expected_rgb,
            "roughness": choice.roughness,
            "tile_world": choice.tile_world,
            "uv_scale": r3(WORLD_SIDE / choice.tile_world) if choice.tile_world else None,
            "note": f"{category}: tag score {tag_score:.2f}, penalty {penalty:.3f}",
        }
    target_l = (
        ground_l - SURROUND_FLAT_DELTA_L if ground_l >= 50.0 else ground_l + SURROUND_FLAT_DELTA_L
    )
    flat = with_lightness([128, 126, 122], target_l)
    return {
        "board": True,
        "pbr": None,
        "base_rgb": flat,
        "tint_linear": None,
        "expected_rgb": flat,
        "roughness": DEFAULT_ROUGHNESS,
        "tile_world": None,
        "uv_scale": None,
        "note": f"{category}: no scan separates from the ground; flat colour",
    }


def resolve_world_cue(
    domain: dict[str, Any],
    camera: dict[str, Any],
    surround: dict[str, Any],
    ground: MaterialChoice,
    answer_colours: list[list[int]],
    pbrs: list[dict[str, Any]],
    rng: random.Random,
) -> dict[str, Any]:
    """World-specific set elements the engine builds outside the play area.

    The kind comes from the card's own nouns (``presentation.CUE_KEYWORDS``: pool, tatami, road,
    counter, ...) and otherwise from the world category; each item's material words resolve to
    an untinted scan that is neither the ground's nor the surround's set, else the item's flat
    colour. A chromatic cue colour within 20 deg of a chromatic answer hue is desaturated so the
    set dressing never echoes an answer object. Side views and frames without a margin get none.

    Args:
        domain: Card domain.
        camera: The plan's camera block.
        surround: The plan's surround block.
        ground: The resolved ground.
        answer_colours: Colours of built answer-bearing layers.
        pbrs: Index PBR entries.
        rng: Seeded stream for the cue.

    Returns:
        The plan's ``world_cue`` block.
    """
    kind, why = pr.cue_kind(domain)
    if str(camera.get("mode")) == "side":
        return {"enabled": False, "kind": kind, "reason": "side view: no margin around the plane"}
    if float(camera.get("coverage") or 1.0) >= 1.0:
        return {"enabled": False, "kind": kind, "reason": "no framing margin"}
    if kind is None:
        return {"enabled": False, "kind": None, "reason": why}
    taken = {ground.pbr, surround.get("pbr")}
    items: list[dict[str, Any]] = []
    for template in pr.CUE_ITEMS[kind]:
        item = json.loads(json.dumps(template))
        words = str(item.pop("material", ""))
        flat_rgb, desaturated = pr.cue_colour(item.pop("rgb"), answer_colours)
        item.update({"pbr": None, "base_rgb": flat_rgb, "roughness": 0.55, "tile_world": None})
        note = "flat colour"
        if item["type"] != "stripe_marks" and words:
            choice = resolve_material(words, "free", None, pbrs, rng, avoid_red=False)
            if choice.pbr is not None and choice.pbr not in taken:
                shown, echo = pr.cue_colour(choice.expected_rgb, answer_colours)
                if not echo:
                    item.update(
                        {
                            "pbr": choice.pbr,
                            "base_rgb": list(choice.expected_rgb),
                            "roughness": choice.roughness,
                            "tile_world": choice.tile_world,
                        }
                    )
                    note = f"{choice.pbr} ({choice.note})"
            elif choice.pbr is None:
                item["roughness"] = choice.roughness
        if desaturated:
            note += "; desaturated off an answer hue"
        item["note"] = f"{words}: {note}" if words else note
        items.append(item)
    return {
        "enabled": True,
        "kind": kind,
        "reason": why,
        "board": bool(surround.get("board")),
        "items": items,
        "rule": "outside the play area only; the engine drops any item whose projection "
        "reaches the play area",
    }


def hdri_tag_weights(domain: dict[str, Any]) -> dict[str, float]:
    """Lighting tag weights from a domain's lighting block and setting text."""
    lighting = domain.get("lighting") or {}
    sources = {
        "hint": str(lighting.get("hdri_hint", "")),
        "time": str(lighting.get("time", "")),
        "mood": str(lighting.get("mood", "")),
        "setting": f"{domain.get('world', '')} {domain.get('setting', '')}",
    }
    weights: dict[str, float] = {}
    for source, text in sources.items():
        words = text_words(text)
        # Raw words too: HDRI tags keep their name tokens, so "billiard hall" meets
        # billiard_hall_2k.hdr on "billiard" and "hall", not only on indoor + sports.
        for tag in lighting_tags_for_words(words) + words:
            weights[tag] = max(weights.get(tag, 0.0), HDRI_WEIGHTS[source])
    return weights


def choose_hdri(
    domain: dict[str, Any], hdris: list[dict[str, Any]], rng: random.Random
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Pick an environment map by lighting tags, seeded among near-ties.

    Args:
        domain: Card domain.
        hdris: Index HDRI entries.
        rng: Seeded stream for the HDRI pick.

    Returns:
        ``(entry_or_None, report)``.
    """
    weights = hdri_tag_weights(domain)
    hint = re.sub(
        r"[^a-z0-9]+", "_", str((domain.get("lighting") or {}).get("hdri_hint", "")).lower()
    )
    vocabulary = {tag for tags in LIGHTING_SYNONYMS.values() for tag in tags}
    wanted = sorted(tag for tag in weights if tag in vocabulary)
    scored: list[tuple[float, str, dict[str, Any]]] = []
    for entry in hdris:
        tags = set(entry.get("tags", []))
        score = sum(w for tag, w in weights.items() if tag in tags)
        if hint.strip("_") and hint.strip("_") in (entry.get("stem"), Path(entry["name"]).stem):
            score += HDRI_STEM_BONUS  # the card named this map outright
        for a, b in OPPOSITE_TAGS:
            for want, other in ((a, b), (b, a)):
                if want in weights and other in tags and want not in tags:
                    score -= weights[want]
        scored.append((score, entry["name"], entry))
    if not scored:
        return None, {"score": None, "candidates": [], "wanted": wanted}
    best = max(score for score, _, _ in scored)
    group = sorted((s for s in scored if s[0] >= best - HDRI_TIE_MARGIN), key=lambda s: s[1])
    pick = rng.choice(group)
    return pick[2], {
        "score": r3(pick[0]),
        "candidates": [name for _, name, _ in group],
        "wanted": wanted,
    }


def sun_for(hdri: dict[str, Any] | None, domain: dict[str, Any]) -> dict[str, Any]:
    """A sun aligned with the HDRI's own key light, for sunny outdoor maps only."""
    lighting = domain.get("lighting") or {}
    time_words = set(text_words(f"{lighting.get('time', '')} {lighting.get('mood', '')}"))
    if hdri is None:
        return {"enabled": False, "reason": "no HDRI"}
    tags = set(hdri.get("tags", []))
    if "outdoor" not in tags or tags & {"overcast", "night"} or time_words & {"night", "dusk"}:
        return {"enabled": False, "reason": "not a sunlit outdoor map"}
    if float(hdri.get("key_fraction", 0.0)) < SUN_MIN_KEY_FRACTION:
        return {"enabled": False, "reason": "HDRI key light too diffuse for a sun"}
    elevation = max(float(hdri["key_elevation_deg"]), SUN_MIN_ELEVATION)
    return {
        "enabled": True,
        "elevation_deg": r3(elevation),
        # render_real_variants_blender.add_sun's azimuth argument; it places the sun at
        # world azimuth (argument - 90 deg), so this puts it where the HDRI's key light is.
        "azimuth_deg": r3((float(hdri["key_azimuth_deg"]) + 90.0) % 360.0),
        "energy": SUN_ENERGY,
        "direction": hdri.get("key_direction"),
    }


# ============================================================================ plan


def domain_by_index(card: dict[str, Any], index: int) -> dict[str, Any]:
    """The card domain with ``index``."""
    for domain in card["domains"]:
        if domain.get("index") == index:
            return domain
    raise CompileError(f"{card.get('family')} has no domain index {index}")


def footprint_world(layer: Layer, state: dict[str, Any]) -> float:
    """A layer's short-side footprint in world units."""
    k = WORLD_SIDE / max(int(state.get("width", 1024)), int(state.get("height", 1024)))
    return layer.footprint_px * k


def height_for(archetype: str, rule: str | None, footprint: float) -> tuple[str, float]:
    """World height for an archetype over a footprint.

    Args:
        archetype: Engine archetype.
        rule: Card height_rule (or None for the archetype default).
        footprint: Short-side footprint in world units.

    Returns:
        ``(rule_used, height_world)``.
    """
    rule = rule if rule in HEIGHT_FACTOR else DEFAULT_HEIGHT_RULE.get(archetype, "low")
    if archetype in ("decal_paint", "decal_print"):
        return "flat", 0.0
    if archetype == "ball":
        return rule, r4(footprint)
    height = HEIGHT_FACTOR[rule] * footprint
    if archetype == "coin_token":
        height = min(height, 0.15 * footprint)
    elif archetype == "tile":
        height = min(height, 0.1 * footprint)
    elif archetype == "groove":
        height = min(height, 0.05 * footprint)
    return rule, r4(min(max(height, HEIGHT_RANGE[0]), HEIGHT_RANGE[1]))


@dataclass
class CompileResult:
    """Plans for one sample.

    Attributes:
        family: Family id.
        sample: Sample id.
        status: ``ready``, ``needs_plugin``, ``blocked_roundtrip`` or ``blocked_state_colour``.
        reasons: Why the status is not ready.
        plans: Domain index -> plan document.
    """

    family: str
    sample: str
    status: str
    reasons: list[str]
    plans: dict[int, dict[str, Any]] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        """Per-domain coverage summary."""
        return {
            "family": self.family,
            "sample": self.sample,
            "status": self.status,
            "reasons": self.reasons,
            "domains": {
                str(d): {
                    "domain_key": plan["domain_key"],
                    **{
                        k: plan["binding_report"][k]
                        for k in ("layers", "bound", "unbound", "coverage", "warnings")
                    },
                    "ground_clash": plan["ground"]["clash"],
                    "hdri": plan["world"]["hdri"],
                    # v2 plans carry per-domain refusals (SPEC 4.2); v1 summaries are unchanged
                    **(
                        {"status": plan["status"], "refusals": plan["refusals"]}
                        if "refusals" in plan
                        else {}
                    ),
                }
                for d, plan in sorted(self.plans.items())
            },
        }


# A state whose round trip narrowly misses the strict bar (min 0.85 / mean 0.93) still reproduces
# the clip closely enough to drive a render; the gates then judge the result. Measured on the
# 500-sample state job: 480 pass, and 17 of the 20 misses have min IoU >= 0.75.
MARGINAL_MIN_IOU = 0.75
MARGINAL_MEAN_IOU = 0.90
# Sample statuses written as ``blocked.json`` instead of plans.
BLOCKED_STATUSES = frozenset({"blocked_roundtrip", "blocked_state_colour"})


def sample_status(card: dict[str, Any], state: dict[str, Any]) -> tuple[str, list[str]]:
    """Decide whether a sample's plans are renderable.

    A card's ``plugin.needed`` is recorded as a reason but does not block rendering: generic
    recovery round-trips 90 of 100 families, and a render that the gates reject costs GPU time,
    not correctness. Only a state that fails its round trip below the marginal bar is blocked.
    """
    reasons: list[str] = []
    plugin = card.get("plugin") or {}
    roundtrip = state.get("roundtrip")
    roundtrip_pass = roundtrip.get("pass") if isinstance(roundtrip, dict) else None
    if plugin.get("needed") is True:
        reasons.append(f"card plugin wanted: {plugin.get('reason', '')}".strip())
    if roundtrip_pass is False:
        min_iou = float(roundtrip.get("min_iou") or 0.0)
        mean_iou = float(roundtrip.get("mean_iou") or 0.0)
        reasons.append(f"state round trip failed (mean_iou {mean_iou}, min_iou {min_iou})")
        if min_iou < MARGINAL_MIN_IOU or mean_iou < MARGINAL_MEAN_IOU:
            return "blocked_roundtrip", reasons
        reasons.append("marginal round trip accepted; gates decide")
    if roundtrip_pass is None:
        reasons.append("state has no round-trip verdict")
    return "ready", reasons


# An answer-bearing mover's recovered colour must lie in the card hint's hue family. Hue is
# compared circularly on chromatic colours only (HSV S >= 0.25, V >= 0.2). Measured 2026-09-15
# over the 500 production states: every mover whose single hint the prompt names lies within 6
# degrees of a track, except G-13's orange agent recovered as its yellow waypoints (24.2 degrees:
# orange 37.5 vs yellow 60) -- 15 degrees keeps orange apart from yellow and red.
ANSWER_HUE_FAMILY_MAX_DEG = 15.0
ANSWER_CHROMA_MIN_S = 0.25
ANSWER_CHROMA_MIN_V = 0.2
# Prompt colour words by hue range [start, end) in degrees; a hint is "named" when the prompt
# carries its family's word, which is what makes a sample-invariant hint trustworthy.
HUE_FAMILY_WORDS = (
    ("red", 345.0, 15.0, ("red",)),
    ("orange", 15.0, 45.0, ("orange",)),
    ("yellow", 45.0, 70.0, ("yellow",)),
    ("green", 70.0, 165.0, ("green",)),
    ("cyan", 165.0, 195.0, ("cyan", "teal", "turquoise")),
    ("blue", 195.0, 255.0, ("blue",)),
    ("purple", 255.0, 290.0, ("purple", "violet")),
    ("pink", 290.0, 345.0, ("pink", "magenta")),
)


def hue_family(hue: float) -> tuple[str, tuple[str, ...]]:
    """Named hue family (and its prompt words) of a hue in degrees."""
    for name, start, end, words in HUE_FAMILY_WORDS:
        inside = start <= hue < end if start < end else (hue >= start or hue < end)
        if inside:
            return name, words
    return "red", ("red",)


def is_chromatic(rgb: list[float] | tuple[float, ...]) -> bool:
    """True when a colour carries a hue worth comparing."""
    _h, s, v = hsv(rgb)
    return s >= ANSWER_CHROMA_MIN_S and v >= ANSWER_CHROMA_MIN_V


def answer_colour_check(
    card: dict[str, Any], layers: list[Layer], prompt: str | None
) -> dict[str, Any]:
    """Check that every answer-bearing mover's hint hue exists among the recovered tracks.

    A state that recovers the mover in the wrong colour renders it wrong while every gate
    compares against that same state, so no gate can see it: G-13's production states (extracted
    before the fade-provenance rule) held the orange agent as yellow, which rendered it yellow in
    all 25 videos, invisible on the yellow waypoints. For each card element with
    ``answer_bearing: true``, ``role: mover`` and chromatic hints, the check passes when some
    non-fragment track has a chromatic colour within ``ANSWER_HUE_FAMILY_MAX_DEG`` of a hint.
    A miss is ``blocking`` only when the element has exactly one chromatic hint AND the sample's
    prompt names that hint's hue family (``orange``): the colour is then sample-invariant and
    confirmed, so the state is wrong. Otherwise (per-sample colour lists, unnamed colours) the
    miss is a warning -- card hints are often written from one sample.

    Args:
        card: Validated card.
        layers: The state's layers.
        prompt: The sample's prompt text, or None when unavailable.

    Returns:
        ``{"checked": [...], "mismatches": [{element, hints, nearest_deg, family, named,
        blocking}], "blocking": bool, "prompt": bool}``.
    """
    text = (prompt or "").lower()
    track_hues = [
        hsv(colour)[0]
        for layer in layers
        if layer.kind == "track" and not layer.fragment
        for colour in layer.rgbs
        if is_chromatic(colour)
    ]
    checked: list[str] = []
    mismatches: list[dict[str, Any]] = []
    for element in card.get("elements", []):
        if not isinstance(element, dict) or element.get("answer_bearing") is not True:
            continue
        if element.get("role") != "mover":
            continue
        hints = [h for h in hint_colours(element) if is_chromatic(h)]
        if not hints:
            continue
        checked.append(element["id"])
        nearest = min((hue_distance(t, hsv(h)[0]) for t in track_hues for h in hints), default=None)
        if nearest is not None and nearest <= ANSWER_HUE_FAMILY_MAX_DEG:
            continue
        families = sorted({hue_family(hsv(h)[0])[0] for h in hints})
        words = {w for h in hints for w in hue_family(hsv(h)[0])[1]}
        named = any(re.search(rf"\b{w}\b", text) for w in words)
        mismatches.append(
            {
                "element": element["id"],
                "hints": [[int(c) for c in h] for h in hints],
                "nearest_deg": None if nearest is None else round(nearest, 1),
                "family": families,
                "named": named,
                "blocking": len(hints) == 1 and named,
            }
        )
    return {
        "checked": checked,
        "mismatches": mismatches,
        "blocking": any(m["blocking"] for m in mismatches),
        "prompt": prompt is not None,
        "max_hue_deg": ANSWER_HUE_FAMILY_MAX_DEG,
    }


@dataclass
class BindingStage:
    """The layer -> element binding of one sample, shared by the v1 and v2 compile paths.

    Everything ``compile_domain`` decided about WHICH element each layer is (matches,
    absorption, edge slivers, solid fallbacks, answer-bearing flags, pass indices) before it
    chose HOW to build it. The v2 path (``real_compile``) reuses this stage byte-for-byte and
    replaces only the build decisions with object descriptors.

    Attributes:
        elements: Card elements (dicts) in card order.
        element_by_id: Elements by id.
        matches: Layer id -> winning match (absorbed layers removed).
        unbound_detail: Records for layers that bind nothing (state order).
        absorbed: Child layer id -> parent layer id.
        fallback_solids: Unbound moving track id -> solid archetype built in its own colour.
        answer_bearing: Layer id -> whether the gates vouch for it.
        answer_colours: Colours of the answer-bearing layers.
        avoid_red: An answer layer is red (demote red-hazard sets).
        pass_index: Layer id -> ID-pass index (None for absorbed / overflow).
        overflow: Layer ids beyond PASS_INDEX_MAX.
        warnings: Warnings raised while binding.
        background: The abstract background colour.
        layer_by_id: Layers by id.
        frame_area: ``W x H`` of the abstract frame.
    """

    elements: list[dict[str, Any]]
    element_by_id: dict[str, dict[str, Any]]
    matches: dict[str, Match]
    unbound_detail: list[dict[str, Any]]
    absorbed: dict[str, str]
    fallback_solids: dict[str, str]
    answer_bearing: dict[str, bool]
    answer_colours: list[list[int]]
    avoid_red: bool
    pass_index: dict[str, int | None]
    overflow: list[str]
    warnings: list[str]
    background: list[int]
    layer_by_id: dict[str, Layer]
    frame_area: float


def bind_layers(card: dict[str, Any], state: dict[str, Any], layers: list[Layer]) -> BindingStage:
    """Bind every state layer to at most one card element (interface doc section 4, Binding).

    Args:
        card: Validated card (v1 or v2 -- only ``elements`` is read).
        state: Parsed state.
        layers: The state's layers.

    Returns:
        The binding stage.
    """
    elements = [e for e in card["elements"] if isinstance(e, dict)]
    element_by_id = {e["id"]: e for e in elements}
    warnings: list[str] = []

    matches: dict[str, Match] = {}
    unbound_detail: list[dict[str, Any]] = []
    for layer in layers:
        match, reason = match_layer(layer, elements)
        if match is None:
            unbound_detail.append(
                {
                    "layer": layer.id,
                    "kind": layer.kind,
                    "rgb": layer.rgb,
                    "shape_class": layer.shape_class,
                    "reason": reason,
                }
            )
        else:
            matches[layer.id] = match

    background = [int(round(c)) for c in (state.get("background") or {}).get("rgb", [255] * 3)]
    layer_by_id = {layer.id: layer for layer in layers}

    def fragment_bound(layer: Layer) -> bool:
        match = matches.get(layer.id)
        return layer.kind == "track" and match is not None and weak_shape_match(layer, match)

    # A track bound only through the fragment rule (a 15 px sliver that the colour alone tied to
    # a card element) is detail of whatever it rides on: G-13's agent drags two dozen yellow
    # chroma-bleed slivers across the grid, and each one bound to the yellow cells as a tile.
    parents = [
        layer
        for layer in layers
        if layer.kind == "track" and layer.id in matches and not fragment_bound(layer)
    ]
    absorbed: dict[str, str] = {}

    def mark_element(layer: Layer) -> bool:
        element = element_by_id[matches[layer.id].element_id]
        shapes = set(split_shape_classes(element.get("shape_class")))
        return element.get("answer_bearing") is True and (
            layer.shape_class in pr.MARK_SHAPES or bool(shapes) and shapes <= pr.MARK_SHAPES
        )

    mark_parents = {layer.id for layer in parents if mark_element(layer)}

    def absorb_into(candidates: list[Layer]) -> None:
        for child in layers:
            if child.id in absorbed or child.kind != "track":
                continue
            if child.id in matches and not fragment_bound(child):
                continue
            if child.id in fallback_solids:
                continue
            found = absorbing_parent(child, candidates, background, mark_parents)
            if found is None:
                continue
            absorbed[child.id] = found[0].id
            why = f"absorbed by {found[0].id} (inside its box on {100 * found[1]:.0f}% of frames)"
            match = matches.pop(child.id, None)
            if match is not None:
                unbound_detail.append(
                    {
                        "layer": child.id,
                        "kind": child.kind,
                        "rgb": child.rgb,
                        "shape_class": child.shape_class,
                        "reason": f"fragment bound to {match.element_id}; {why}",
                    }
                )
            item = next(x for x in unbound_detail if x["layer"] == child.id)
            item["absorbed_by"] = found[0].id
            if match is None:
                item["reason"] = f"{item['reason']}; {why}"

    fallback_solids: dict[str, str] = {}
    absorb_into(parents)
    frame_area = float(int(state.get("width", 1024)) * int(state.get("height", 1024)))
    static_parents = [
        layer
        for layer in layers
        if (layer.kind == "static" or layer.stationary)
        and layer.id in matches
        and not weak_shape_match(layer, matches[layer.id])
        and not layer.fragment
    ]
    for child in layers:
        if child in static_parents or child.id in absorbed or child.id in fallback_solids:
            continue
        if child.id in matches and not weak_shape_match(child, matches[child.id]):
            continue
        parent = edge_parent(child, static_parents, frame_area)
        if parent is None:
            continue
        absorbed[child.id] = parent.id
        why = f"absorbed by {parent.id} (a {child.thickness_px:g} px sliver on its border)"
        match = matches.pop(child.id, None)
        if match is not None:
            unbound_detail.append(
                {
                    "layer": child.id,
                    "kind": child.kind,
                    "rgb": child.rgb,
                    "shape_class": child.shape_class,
                    "reason": f"fragment bound to {match.element_id}; {why}",
                }
            )
        item = next(x for x in unbound_detail if x["layer"] == child.id)
        item["absorbed_by"] = parent.id
        if match is None:
            item["reason"] = f"{item['reason']}; {why}"
    for item in unbound_detail:
        layer = layer_by_id[item["layer"]]
        archetype = FALLBACK_SOLID_ARCHETYPE.get(layer.shape_class)
        if (
            archetype is not None
            and layer.id not in absorbed
            and layer.kind == "track"
            and not layer.stationary
            and not layer.fragment
        ):
            fallback_solids[layer.id] = archetype
    if fallback_solids:
        absorb_into([layer_by_id[x] for x in fallback_solids])
    unbound_detail.sort(key=lambda x: layer_by_id[x["layer"]].order)

    def answer_bearing(layer: Layer) -> bool:
        match = matches.get(layer.id)
        if match is None:
            # An unknown moving thing is gated conservatively; unknown static decoration and
            # detail absorbed into a mover are not.
            return layer.kind == "track" and layer.id not in absorbed
        return element_by_id[match.element_id].get("answer_bearing") is True

    answer_bearing_map = {layer.id: answer_bearing(layer) for layer in layers}
    answer_colours = [layer.rgb for layer in layers if answer_bearing_map[layer.id]]
    avoid_red = any(is_red(c) for c in answer_colours)

    order = sorted(
        layers,
        key=lambda layer: (not answer_bearing_map[layer.id], layer.kind != "track", layer.order),
    )
    pass_index: dict[str, int | None] = {layer.id: None for layer in layers}
    overflow: list[str] = []
    order = [layer for layer in order if layer.id not in absorbed]
    for position, layer in enumerate(order, start=1):
        if position <= PASS_INDEX_MAX:
            pass_index[layer.id] = position
        else:
            pass_index[layer.id] = None
            overflow.append(layer.id)
    if overflow:
        warnings.append(f"{len(overflow)} layers beyond pass_index {PASS_INDEX_MAX} get null")
    return BindingStage(
        elements=elements,
        element_by_id=element_by_id,
        matches=matches,
        unbound_detail=unbound_detail,
        absorbed=absorbed,
        fallback_solids=fallback_solids,
        answer_bearing=answer_bearing_map,
        answer_colours=answer_colours,
        avoid_red=avoid_red,
        pass_index=pass_index,
        overflow=overflow,
        warnings=warnings,
        background=background,
        layer_by_id=layer_by_id,
        frame_area=frame_area,
    )


def compile_domain(
    card: dict[str, Any],
    state: dict[str, Any],
    domain: dict[str, Any],
    layers: list[Layer],
    index: dict[str, Any],
    *,
    state_ref: str,
    status: str,
    provenance: dict[str, str],
    avoid_looks: list[dict[str, Any]] | None = None,
    avoid_surrounds: list[str] | None = None,
) -> dict[str, Any]:
    """Compile one domain's plan.

    ``avoid_looks`` / ``avoid_surrounds`` carry the ground look signatures and surround sets of
    this sample's earlier domains, so the five domains of one sample differ visibly.

    Args:
        card: Validated card.
        state: Parsed state.
        domain: The card domain.
        layers: The state's layers.
        index: Parsed asset index.
        state_ref: State path written into the plan.
        status: Sample status.
        provenance: Input hashes.

    Returns:
        The plan document.
    """
    family, sample = card["family"], str(state["sample"])
    key = domain["key"]
    seed = domain_seed(family, sample, key)
    stage = bind_layers(card, state, layers)
    elements, element_by_id = stage.elements, stage.element_by_id
    mapping = {m["element"]: m for m in domain.get("element_map", []) if isinstance(m, dict)}
    pbrs = list(index.get("pbr", []))
    warnings: list[str] = list(stage.warnings)
    matches, unbound_detail, absorbed = stage.matches, stage.unbound_detail, stage.absorbed
    fallback_solids, answer_colours, avoid_red = (
        stage.fallback_solids,
        stage.answer_colours,
        stage.avoid_red,
    )
    pass_index, overflow = stage.pass_index, stage.overflow
    background, layer_by_id, frame_area = stage.background, stage.layer_by_id, stage.frame_area

    def answer_bearing(layer: Layer) -> bool:
        return stage.answer_bearing[layer.id]

    downgrades: dict[str, list[str]] = {}
    material_rngs: dict[str, random.Random] = {}
    material_sets: dict[str, str | None] = {}
    bindings: list[dict[str, Any]] = []
    for layer in layers:
        match = matches.get(layer.id)
        fp = footprint_world(layer, state)
        if match is None:
            solid = fallback_solids.get(layer.id)
            if solid is not None:
                fallback_rule, fallback_height = height_for(solid, None, fp)
                description = (
                    f"unbound moving {layer.shape_class} built as a {solid} in its own colour"
                )
            else:
                fallback_rule, fallback_height = "flat", 0.0
                description = (
                    f"detail of {absorbed[layer.id]}; not built"
                    if layer.id in absorbed
                    else "unbound layer painted in its own colour"
                )
            bindings.append(
                {
                    "layer": layer.id,
                    "kind": layer.kind,
                    "element": None,
                    "role": None,
                    "answer_bearing": answer_bearing(layer),
                    "shape_class": layer.shape_class,
                    "archetype": solid or "decal_paint",
                    "description": description,
                    "pbr": None,
                    "base_rgb": layer.rgb,
                    "tint_linear": None,
                    "expected_rgb": layer.rgb,
                    "colour_rule": "keep_hue",
                    "roughness": FALLBACK_SOLID_ROUGHNESS if solid else DEFAULT_ROUGHNESS,
                    "tile_world": None,
                    "uv_scale": None,
                    "height_rule": fallback_rule,
                    "height_world": fallback_height,
                    "footprint_world": r4(fp),
                    "pass_index": pass_index[layer.id],
                    "build": layer.id not in absorbed,
                    "absorbed_by": absorbed.get(layer.id),
                    "fallback": True,
                    "match": None,
                    "note": "",
                }
            )
            continue
        element = element_by_id[match.element_id]
        entry = mapping.get(match.element_id)
        if entry is None:
            archetype, rule, description, hint, height_rule = (
                "decal_paint",
                "keep_hue",
                f"{match.element_id} is not mapped in this domain",
                "",
                "flat",
            )
            warnings.append(f"element {match.element_id} bound but unmapped; decal fallback")
        else:
            archetype = str(entry.get("archetype", "extruded_slab"))
            rule = str(entry.get("colour_rule", "keep_hue"))
            description = str(entry.get("description", ""))
            hint = f"{entry.get('material_hint', '')} {description}"
            height_rule = entry.get("height_rule")
        note = ""
        if archetype.startswith(CUSTOM_PREFIX):
            note = f"{archetype} has no builder; extruded_slab"
            downgrades.setdefault(f"{archetype} <- {layer.shape_class}", []).append(layer.id)
            archetype = "extruded_slab"
        allowed = ARCHETYPE_SHAPES.get(archetype, ANY_SHAPE)
        if allowed is not None and layer.shape_class not in allowed:
            note = f"archetype {archetype} cannot take a {layer.shape_class}; extruded_slab"
            downgrades.setdefault(f"{archetype} <- {layer.shape_class}", []).append(layer.id)
            archetype = "extruded_slab"
        colour_target = list(layer.rgb)
        if (
            rule == "keep_hue"
            and archetype not in NON_PBR_ARCHETYPES
            and hsv(layer.rgb)[1] < ACHROMATIC_SATURATION
            and lightness(layer.rgb) < DARK_SOLID_MIN_L
        ):
            # An achromatic answer is gated on chroma only; a zero-albedo solid (G-45's (0,0,0)
            # maze walls, 57 % of the frame) renders as a hole and sank the frame to luma 0.02.
            colour_target = with_lightness(layer.rgb, DARK_SOLID_MIN_L)
            note = "; ".join(x for x in (note, f"black lifted to L* {DARK_SOLID_MIN_L:g}") if x)
        if archetype in NON_PBR_ARCHETYPES:
            choice = MaterialChoice(
                None, list(layer.rgb), None, list(layer.rgb), DEFAULT_ROUGHNESS, None
            )
            choice.note = f"{archetype} builds its own shader"
        else:
            # Layers described the same way (two curling stones, eight maze walls) share one
            # scanned set; only the tint follows each layer's measured colour.
            material_key = f"{archetype}|{rule}|{' '.join(text_words(hint))}"
            rng = material_rngs.setdefault(material_key, sub_rng(seed, f"mat|{material_key}"))
            pinned_name = material_sets.get(material_key)
            plain = element.get("answer_bearing") is True
            choice = None
            if pinned_name is not None:
                pinned = [e for e in pbrs if e["name"] == pinned_name]
                choice = resolve_material(
                    hint, rule, colour_target, pinned, rng, avoid_red=False, plain=plain
                )
                if choice.pbr is None:
                    choice = None
            if choice is None:
                choice = resolve_material(
                    hint, rule, colour_target, pbrs, rng, avoid_red=avoid_red, plain=plain
                )
                material_sets.setdefault(material_key, choice.pbr)
        used_rule, height = height_for(archetype, height_rule, fp)
        if (
            archetype in CANYON_ARCHETYPES
            and layer.area_px > CANYON_AREA_FRACTION * frame_area
            and height > CANYON_MAX_HEIGHT_FACTOR * fp
        ):
            # Walls over a fifth of the frame make canyons that shade every corridor floor
            # (G-45 d1: 1.28-tall walls over 0.7-wide corridors, frame luma 0.023).
            height = r4(CANYON_MAX_HEIGHT_FACTOR * fp)
            note = "; ".join(x for x in (note, "structure height capped (canyon)") if x)
        bindings.append(
            {
                "layer": layer.id,
                "kind": layer.kind,
                "element": match.element_id,
                "role": element.get("role"),
                "answer_bearing": element.get("answer_bearing") is True,
                "shape_class": layer.shape_class,
                "archetype": archetype,
                "description": description,
                "pbr": choice.pbr,
                "base_rgb": choice.base_rgb,
                "tint_linear": choice.tint_linear,
                "expected_rgb": choice.expected_rgb,
                "colour_rule": rule,
                "roughness": choice.roughness,
                "tile_world": choice.tile_world,
                "uv_scale": r3(WORLD_SIDE / choice.tile_world) if choice.tile_world else None,
                "height_rule": used_rule,
                "height_world": height,
                "footprint_world": r4(fp),
                "pass_index": pass_index[layer.id],
                "build": True,
                "absorbed_by": None,
                "fallback": False,
                "match": match.to_dict(),
                "note": "; ".join(x for x in (note, choice.note) if x),
            }
        )

    for pair, ids in sorted(downgrades.items()):
        preview = ", ".join(ids[:4]) + (" ..." if len(ids) > 4 else "")
        warnings.append(f"{len(ids)} layers downgraded to extruded_slab ({pair}): {preview}")

    # Element count sanity (cards give "1", "2-4", "N").
    bound_per_element: dict[str, int] = {}
    for binding in bindings:
        if binding["element"]:
            bound_per_element[binding["element"]] = bound_per_element.get(binding["element"], 0) + 1
    for element in elements:
        allowed_count = parse_count(element.get("count"))
        got = bound_per_element.get(element["id"], 0)
        if allowed_count and got and not allowed_count[0] <= got <= allowed_count[1]:
            warnings.append(
                f"element {element['id']} count {element.get('count')!r} but {got} layers bound"
            )

    width_px, height_px = int(state.get("width", 1024)), int(state.get("height", 1024))
    mark_layers = {
        b["layer"]
        for b in bindings
        if pr.is_answer_mark(
            b,
            element_by_id.get(b["element"] or ""),
            layer_by_id[b["layer"]].thickness_px,
            body=layer_by_id[b["layer"]].body,
        )
    }
    # The ground stays off the colours of built answer objects; fragments are detail and thin
    # marks get their own presentation (G-219: 20 grey ring arcs vetoed every dark ground).
    ground_answer_colours = [
        layer_by_id[b["layer"]].rgb
        for b in bindings
        if b["build"]
        and b["answer_bearing"]
        and b["layer"] not in mark_layers
        and not layer_by_id[b["layer"]].fragment
    ]
    ground_choice, ground_report = resolve_ground(
        domain,
        background,
        ground_answer_colours,
        pbrs,
        sub_rng(seed, "ground"),
        avoid_looks=avoid_looks,
        soft_colours=[layer_by_id[x].rgb for x in sorted(mark_layers)],
    )
    if ground_report["clash"]:
        warnings.append(f"ground {ground_choice.pbr} clashes with {ground_report['clash_colours']}")
    if ground_report.get("duplicate_of") is not None:
        warnings.append(f"ground looks like domain {ground_report['duplicate_of']}'s")
    ground_rgb = ground_choice.expected_rgb
    for b in bindings:
        b["presentation"] = None
        layer = layer_by_id[b["layer"]]
        if b["layer"] in mark_layers:
            entry = mapping.get(b["element"] or "") or {}
            b["presentation"] = pr.mark_presentation(
                rgb=b["base_rgb"],
                thickness_px=layer.thickness_px,
                ground_rgb=ground_rgb,
                width=width_px,
                height=height_px,
                hint_text=f"{entry.get('material_hint', '')} {entry.get('description', '')}",
                merge_absorbed=[c for c, parent in absorbed.items() if parent == b["layer"]],
            )
        elif (
            ground_report["clash"]
            and b["build"]
            and b["answer_bearing"]
            and not layer.fragment
            and colours_clash(ground_rgb, layer.rgb)
        ):
            b["presentation"] = pr.outline_presentation(layer.rgb, ground_rgb, width_px, height_px)
        elif (
            b["build"]
            and b["answer_bearing"]
            and b["archetype"] in pr.LINE_SOLID_ARCHETYPES
            and b["shape_class"] in pr.LINE_SOLID_SHAPES
        ):
            b["presentation"] = pr.stroke_presentation(layer.thickness_px, width_px, height_px)
    adjusted = separate_structure_from_ground(
        bindings, element_by_id, ground_choice.expected_rgb, {e["name"]: e for e in pbrs}
    )
    if adjusted:
        warnings.append(
            f"{len(adjusted)} structure layers re-valued off the ground: {adjusted[:6]}"
        )

    hdri, hdri_report = choose_hdri(domain, list(index.get("hdri", [])), sub_rng(seed, "hdri"))
    camera_mode = str(domain.get("camera", card.get("view", "top_down")))
    camera_rng = sub_rng(seed, "camera")
    camera: dict[str, Any] = {"mode": camera_mode, "tilt_deg": 0.0, "azimuth_deg": 0.0}
    if camera_mode == "oblique_low":
        camera["tilt_deg"] = round(camera_rng.uniform(*OBLIQUE_TILT_RANGE), 2)
        camera["azimuth_deg"] = round(
            camera_rng.uniform(-OBLIQUE_AZIMUTH_JITTER, OBLIQUE_AZIMUTH_JITTER), 2
        )
    camera["focal_mm"] = FOCAL_MM
    camera["coverage"] = FRAME_COVERAGE
    surround = resolve_surround(
        domain,
        ground_choice,
        str(card.get("view", "top_down")),
        pbrs,
        sub_rng(seed, "surround"),
        avoid_red=avoid_red,
        avoid_sets=avoid_surrounds,
    )
    world_cue = resolve_world_cue(
        domain,
        camera,
        surround,
        ground_choice,
        [layer_by_id[b["layer"]].rgb for b in bindings if b["build"] and b["answer_bearing"]],
        pbrs,
        sub_rng(seed, "world_cue"),
    )

    prompts = [str(p) for p in domain.get("dressing", []) or [] if str(p).strip()]
    dressing_rng = sub_rng(seed, "dressing")
    dressing = {
        "enabled": bool(prompts),
        "clearance": DRESSING_CLEARANCE,
        "count": dressing_rng.randint(*DRESSING_COUNT_RANGE) if prompts else 0,
        "prompts": prompts,
        "seed": dressing_rng.randrange(2**31),
    }

    keep_exact = any(
        b["colour_rule"] == "keep_exact" and b["answer_bearing"] and not b["fallback"]
        for b in bindings
    )
    saturated_answer = any(
        b["colour_rule"] == "keep_hue"
        and b["answer_bearing"]
        and b["build"]
        and hsv(b["base_rgb"])[1] >= SATURATED_ANSWER_MIN_S
        and hsv(b["base_rgb"])[2] >= SATURATED_ANSWER_MIN_V
        for b in bindings
    )
    view_transform = "Standard" if keep_exact else ("AgX" if not saturated_answer else NEUTRAL_VIEW)
    built = [b for b in bindings if b["build"]]
    transmissive = any(b["archetype"] in BUDGET_TRANSMISSIVE_ARCHETYPES for b in built)
    lamps = sum(1 for b in built if b["archetype"] == "emissive_light")
    n_layers = len(layers)
    n_bound = len(matches)
    # an answer-bearing element that binds no layer renders as unbound fallbacks the gates do not
    # vouch for (O-27's dashed target rings: hints 56-83 RGB from the recovered ring colours)
    answer_unbound = [
        e["id"]
        for e in elements
        if e.get("answer_bearing") is True and e["id"] not in bound_per_element
    ]
    if answer_unbound:
        warnings.append("answer-bearing elements bound to no layer: " + ", ".join(answer_unbound))
    report = {
        "layers": n_layers,
        "bound": n_bound,
        "unbound": n_layers - n_bound,
        "coverage": r4(n_bound / n_layers) if n_layers else 1.0,
        "absorbed": len(absorbed),
        "painted_fallback": n_layers - n_bound - len(absorbed) - len(fallback_solids),
        "solid_fallback": sorted(fallback_solids, key=lambda x: layer_by_id[x].order),
        "coverage_with_absorbed": r4((n_bound + len(absorbed)) / n_layers) if n_layers else 1.0,
        "fragments_bound": sum(1 for layer in layers if layer.fragment and layer.id in matches),
        "tracks": sum(1 for layer in layers if layer.kind == "track"),
        "tracks_bound": sum(1 for layer in layers if layer.kind == "track" and layer.id in matches),
        "answer_bearing_layers": len(answer_colours),
        "elements_bound": sorted(bound_per_element),
        "elements_without_layers": [e["id"] for e in elements if e["id"] not in bound_per_element],
        "answer_elements_without_layers": answer_unbound,
        "pass_index_overflow": overflow,
        "warnings": warnings,
    }
    return {
        "schema": PLAN_SCHEMA,
        "family": family,
        "sample": sample,
        "domain_index": int(domain["index"]),
        "domain_key": key,
        "seed": seed,
        "status": status,
        "state": state_ref,
        "output": {
            "width": int(state["width"]),
            "height": int(state["height"]),
            "fps": float(state["fps"]),
            "frames": int(state["frames"]),
        },
        "view": card.get("view", "top_down"),
        "camera": camera,
        "world": {
            "hdri": hdri["name"] if hdri else None,
            "hdri_strength": r3(hdri["strength_suggested"]) if hdri else 1.0,
            "hdri_match": hdri_report,
            "sun": sun_for(hdri, domain),
            "back_light": any(b["archetype"] in TRANSMISSIVE_ARCHETYPES for b in bindings),
        },
        "ground": {
            "pbr": ground_choice.pbr,
            "base_rgb": ground_choice.base_rgb,
            "tint_linear": ground_choice.tint_linear,
            "expected_rgb": ground_choice.expected_rgb,
            "roughness": ground_choice.roughness,
            "tile_world": ground_choice.tile_world,
            "uv_scale": r3(WORLD_SIDE / ground_choice.tile_world)
            if ground_choice.tile_world
            else None,
            "keep_colour": ground_report["keep_colour"],
            "clash": ground_report["clash"],
            "tries": ground_report["tries"],
            "finish": ground_report.get("finish"),
            "class_matched": ground_report.get("class_matched"),
            "value_target_l": ground_report.get("value_target_l"),
            "look": ground_report.get("look"),
            "duplicate_of": ground_report.get("duplicate_of"),
            "note": ground_choice.note,
        },
        "surround": surround,
        "world_cue": world_cue,
        "bindings": bindings,
        "dressing": dressing,
        "unbound": [item["layer"] for item in unbound_detail],
        "unbound_detail": unbound_detail,
        "render": {
            "engine": "cycles",
            "samples": RENDER_SAMPLES,
            "adaptive_threshold": ADAPTIVE_THRESHOLD,
            "denoise": True,
            "denoise_prefilter": "FAST",
            "bounces": dict(BOUNCES_TRANSMISSIVE if transmissive else BOUNCES_OPAQUE),
            "caustics": transmissive,
            "light_tree": lamps >= LIGHT_TREE_MIN_LAMPS,
            "view_transform": view_transform,
        },
        "domain": {
            "world": domain.get("world"),
            "world_category": domain.get("world_category"),
            "setting": domain.get("setting"),
            "structure_map": domain.get("structure_map"),
        },
        "binding_report": report,
        "provenance": {"compiler": COMPILER_VERSION, **provenance},
    }


def compile_sample(
    card: dict[str, Any],
    state: dict[str, Any],
    index: dict[str, Any],
    *,
    state_ref: str,
    provenance: dict[str, str] | None = None,
    prompt: str | None = None,
    registries: Any | None = None,
) -> CompileResult:
    """Compile all five domain plans for one sample.

    A card with schema ``bench500-card/v2`` is compiled by the real-v2 path
    (``real_compile.compile_sample_v2``: object descriptors, environment registry, scale anchor,
    contrast predictor, compile-time refusals); every other card takes the v1 path below,
    unchanged.

    Args:
        card: Parsed card (validated here; an invalid card raises).
        state: Parsed state.
        index: Parsed asset index.
        state_ref: State path to record in each plan.
        provenance: Input hashes to record.
        prompt: The sample's prompt (``answer_colour_check``); None when unavailable.
        registries: ``real_registry.Registries`` for v2 cards (default directories when None).

    Returns:
        The result (plans are built for every status; the caller decides what to write).

    Raises:
        CompileError: On an invalid card or a state that does not belong to the card.
    """
    if isinstance(card, dict) and card.get("schema") == CARD_SCHEMA_V2:
        import real_compile  # noqa: PLC0415 -- real_compile imports this module
        import real_registry

        return real_compile.compile_sample_v2(
            card,
            state,
            index,
            registries if registries is not None else real_registry.Registries(),
            state_ref=state_ref,
            provenance=provenance,
            prompt=prompt,
        )
    report = validate_card(card)
    if report.failures:
        raise CompileError(f"invalid card {card.get('family')}: " + "; ".join(report.failures))
    if state.get("schema") != STATE_SCHEMA:
        raise CompileError(f"state schema {state.get('schema')!r}, want {STATE_SCHEMA!r}")
    if state.get("family") != card["family"]:
        raise CompileError(f"state family {state.get('family')!r} != card {card['family']!r}")
    for name in ("sample", "width", "height", "fps", "frames"):
        if name not in state:
            raise CompileError(f"state is missing {name!r}")
    status, reasons = sample_status(card, state)
    layers = state_layers(state)
    colour_check = answer_colour_check(card, layers, prompt)
    for miss in colour_check["mismatches"]:
        reasons.append(
            f"answer mover {miss['element']} ({'/'.join(miss['family'])}"
            f"{', named in the prompt' if miss['named'] else ''}) has no track within "
            f"{ANSWER_HUE_FAMILY_MAX_DEG:.0f} deg of its hint hue (nearest {miss['nearest_deg']})"
        )
    if colour_check["blocking"] and status == "ready":
        status = "blocked_state_colour"
    result = CompileResult(card["family"], str(state["sample"]), status, reasons)
    looks: list[dict[str, Any]] = []
    surrounds: list[str] = []
    # A card carries at least DOMAINS_PER_CARD domains; the 2026-09-15 re-seed appends
    # corrective domains 5..7 to families whose first five all failed, and every one of them
    # needs a plan.  Compile whatever the card declares, not a fixed five.
    for index_value in range(max(DOMAINS_PER_CARD, len(card.get("domains") or []))):
        domain = domain_by_index(card, index_value)
        if any(
            str(m.get("archetype", "")).startswith(CUSTOM_PREFIX)
            for m in domain.get("element_map", [])
            if isinstance(m, dict)
        ):
            logger.info("%s domain %d uses a custom archetype", card["family"], index_value)
        result.plans[index_value] = compile_domain(
            card,
            state,
            domain,
            layers,
            index,
            state_ref=state_ref,
            status=status,
            provenance=provenance or {},
            avoid_looks=looks,
            avoid_surrounds=surrounds,
        )
        plan = result.plans[index_value]
        plan["binding_report"]["answer_colour_check"] = colour_check
        if plan["ground"].get("look"):
            looks.append({**plan["ground"]["look"], "domain": index_value})
        if plan["surround"].get("board") and plan["surround"].get("pbr"):
            surrounds.append(str(plan["surround"]["pbr"]))
    return result


def plan_bytes(plan: dict[str, Any]) -> bytes:
    """Serialise a plan deterministically."""
    return (json.dumps(plan, indent=2, ensure_ascii=False) + "\n").encode()


def write_result(result: CompileResult, out_dir: Path, *, allow_blocked: bool) -> int:
    """Write a sample's plans (or its blocked record).

    Args:
        result: Compile result.
        out_dir: ``plans/<F>/<S>``.
        allow_blocked: Write plan files even for a blocked sample.

    Returns:
        Exit code for this sample: 0 written, EXIT_BLOCKED when blocked.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    blocked = out_dir / "blocked.json"
    if result.status in BLOCKED_STATUSES and not allow_blocked:
        # Clear every plan the sample could have, including re-seed domains 5..7.
        for stale in out_dir.glob("*.json"):
            if stale.name != "blocked.json":
                stale.unlink(missing_ok=True)
        blocked.write_text(json.dumps(result.summary(), indent=2) + "\n")
        logger.warning("%s/%s blocked: %s", result.family, result.sample, result.reasons)
        return EXIT_BLOCKED
    blocked.unlink(missing_ok=True)
    for d, plan in sorted(result.plans.items()):
        path = out_dir / f"{d}.json"
        data = plan_bytes(plan)
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)
    return 0


def load_json(path: Path) -> Any:
    """Read a JSON file."""
    return json.loads(path.read_text())


def provenance_for(card_path: Path, state_path: Path, index_path: Path) -> dict[str, str]:
    """Hashes of the three inputs."""
    return {
        "card_sha256": file_sha256(card_path),
        "state_sha256": file_sha256(state_path),
        "asset_index_sha256": file_sha256(index_path),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    single = parser.add_argument_group("one sample")
    single.add_argument("--state", type=Path, help="state.json of one sample")
    single.add_argument("--card", type=Path, help="family card")
    single.add_argument("--out", type=Path, help="plans/<F>/<S> directory")
    single.add_argument(
        "--prompt", type=Path, default=None, help="prompt.txt (default: beside the state's source)"
    )
    single.add_argument(
        "--state-ref",
        default=None,
        help="state path recorded in the plans (default: --state as given)",
    )
    batch = parser.add_argument_group("many samples")
    batch.add_argument("--cards-dir", type=Path, help="configs/bench500/families")
    batch.add_argument("--state-root", type=Path, help="root of <F>/<S>/state.json")
    batch.add_argument("--plans-root", type=Path, help="root of plans/<F>/<S>/<d>.json")
    batch.add_argument("--families", default="", help="comma-separated family filter")
    batch.add_argument("--samples", default="", help="comma-separated sample filter")
    batch.add_argument(
        "--state-ref-root",
        default=DEFAULT_STATE_REF_ROOT,
        help="state root recorded in plans (the PVC path the engine reads)",
    )
    batch.add_argument("--report", type=Path, default=None, help="batch coverage report path")
    parser.add_argument("--asset-index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument(
        "--objects-dir",
        type=Path,
        default=None,
        help="real-v2 object registry (default configs/bench500/objects); v2 cards only",
    )
    parser.add_argument(
        "--environments-dir",
        type=Path,
        default=None,
        help="real-v2 environment registry (default configs/bench500/environments); v2 only",
    )
    parser.add_argument(
        "--allow-blocked",
        action="store_true",
        help="write plans even when the state failed its round trip",
    )
    return parser.parse_args(argv)


def load_prompt(state: dict[str, Any], explicit: Path | None = None) -> str | None:
    """The sample's prompt: ``explicit``, else ``prompt.txt`` beside the state's source clip.

    Args:
        state: Parsed state (``source`` is the bench clip path).
        explicit: A prompt file given on the command line.

    Returns:
        The prompt text, or None when no readable prompt exists.
    """
    candidates = [explicit] if explicit else []
    source = state.get("source")
    if isinstance(source, str) and source:
        candidates.append(Path(source).parent / "prompt.txt")
    for path in candidates:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            continue
    return None


def registries_for(args: argparse.Namespace) -> Any:
    """The real-v2 registries named on the command line (loaded lazily, v2 cards only)."""
    import real_registry

    return real_registry.Registries(args.objects_dir, args.environments_dir)


def run_single(args: argparse.Namespace, index: dict[str, Any]) -> int:
    """Compile one sample from --state/--card into --out."""
    try:
        card = load_json(args.card)
        state = load_json(args.state)
        result = compile_sample(
            card,
            state,
            index,
            state_ref=args.state_ref or str(args.state),
            provenance=provenance_for(args.card, args.state, args.asset_index),
            prompt=load_prompt(state, args.prompt),
            registries=registries_for(args),
        )
    except (OSError, json.JSONDecodeError, CompileError) as error:
        logger.error("compile failed: %s", error)
        return EXIT_INVALID
    code = write_result(result, args.out, allow_blocked=args.allow_blocked)
    for d, plan in sorted(result.plans.items()):
        rep = plan["binding_report"]
        logger.info(
            "%s/%s d%d %-28s %s bound %d/%d (%.0f%%) hdri=%s ground=%s%s",
            result.family,
            result.sample,
            d,
            plan["domain_key"],
            result.status,
            rep["bound"],
            rep["layers"],
            100 * rep["coverage"],
            plan["world"]["hdri"],
            plan["ground"]["pbr"],
            " CLASH" if plan["ground"]["clash"] else "",
        )
    return code


def run_batch(args: argparse.Namespace, index: dict[str, Any]) -> int:
    """Compile every (card, state) pair under --cards-dir / --state-root."""
    families = {f for f in args.families.split(",") if f}
    samples = {s for s in args.samples.split(",") if s}
    registries = registries_for(args)
    summaries: list[dict[str, Any]] = []
    worst = 0
    for card_path in sorted(args.cards_dir.glob("*.json")):
        family = card_path.stem
        if families and family not in families:
            continue
        state_dir = args.state_root / family
        if not state_dir.is_dir():
            summaries.append({"family": family, "status": "no_states"})
            continue
        for sample_dir in sorted(p for p in state_dir.iterdir() if p.is_dir()):
            if samples and sample_dir.name not in samples:
                continue
            state_path = sample_dir / "state.json"
            if not state_path.exists():
                continue
            try:
                state = load_json(state_path)
                result = compile_sample(
                    load_json(card_path),
                    state,
                    index,
                    state_ref=f"{args.state_ref_root}/{family}/{sample_dir.name}/state.json",
                    provenance=provenance_for(card_path, state_path, args.asset_index),
                    prompt=load_prompt(state),
                    registries=registries,
                )
            except (OSError, json.JSONDecodeError, CompileError) as error:
                logger.error("%s/%s: %s", family, sample_dir.name, error)
                summaries.append(
                    {"family": family, "sample": sample_dir.name, "status": f"error: {error}"}
                )
                worst = max(worst, EXIT_INVALID)
                continue
            code = write_result(
                result, args.plans_root / family / sample_dir.name, allow_blocked=args.allow_blocked
            )
            worst = max(worst, code)
            summaries.append(result.summary())
    coverage = [dom["coverage"] for s in summaries for dom in (s.get("domains") or {}).values()]
    document = {
        "samples": len([s for s in summaries if "domains" in s]),
        "plans": len(coverage),
        "mean_coverage": r4(sum(coverage) / len(coverage)) if coverage else None,
        "full_coverage_plans": sum(1 for c in coverage if c >= 1.0),
        "summaries": summaries,
    }
    report = args.report or (args.plans_root / "compile_report.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(document, indent=2) + "\n")
    logger.info(
        "%d samples, %d plans, mean coverage %s -> %s",
        document["samples"],
        document["plans"],
        document["mean_coverage"],
        report,
    )
    return worst


def main(argv: list[str] | None = None) -> int:
    """Entry point.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Returns:
        0 on success, 2 on invalid inputs, 3 when a sample is blocked by its round trip.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    try:
        index = load_json(args.asset_index)
    except (OSError, json.JSONDecodeError) as error:
        logger.error("cannot read asset index %s: %s", args.asset_index, error)
        return EXIT_INVALID
    if args.state and args.card and args.out:
        return run_single(args, index)
    if args.cards_dir and args.state_root and args.plans_root:
        return run_batch(args, index)
    logger.error("give --state/--card/--out, or --cards-dir/--state-root/--plans-root")
    return EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())
