#!/usr/bin/env python3
"""Scaffold ``bench500-environment/v1`` descriptors from the natural-2500 environment vocabulary.

The vocabulary (``outputs/blender-natural-2500-<date>/vocab/environments.json``) holds 98 places
as research notes: a surface sentence with the lightness classes the place can honestly be built
in, a backdrop sentence, three to five props, a lighting line, the supported views and a proposed
metres-per-world-unit. This turns each entry into a registry file that
``scripts/bench500/validate_environments.py`` accepts, so the campaign's designs have real places
to compile against.

What the generator decides, and on what evidence:

* **surface** -- one entry per class in ``classes_offered``. Each class is bound to a *measured*
  PBR set from ``configs/bench500/asset_index.json`` chosen by material family, then the class
  target L* is nudged (inside the class rule, D <= 20 / P >= 85) until the tint gain
  ``y(target) / y(scan)`` lands inside [1/2, 2]. A scan outside the band, or carrying a
  ``stripes`` / ``fine_noise`` ground hazard, or over chroma 6, is rejected and the class falls
  back to a flat neutral at the target with ``normal_from`` keeping that material's relief -- the
  same construction the billiards and workbench pilots use.
* **frame_kit / props** -- built from the engine's cue vocabulary only
  (``scripts/bench500/cue_kinds.py``) and from the procedural prop keys that
  ``environments.prop_to_item`` actually maps to a shape. A vocab prop whose nearest honest cue
  kind does not exist is dropped, never emitted as the ``-> box`` fallback.
* **lighting** -- HDRI stems picked from the index by measured tags and irradiance; ``sun`` only
  where the catalogue's light line says the place is genuinely sunlit, and a ``warm`` map only
  with ``warm_ok``.
* **mechanisms** -- at least one hands-free story per place for how anything moves there, so a
  design cannot propose motion nothing in the scene could cause.

Existing descriptors are never overwritten: the eight pilot assets are hand-tuned and stay as
they are.

Example:
    .venv/bin/python scripts/natural2500/scaffold_environments.py \
        --vocab outputs/blender-natural-2500-20260917/vocab/environments.json \
        --out configs/bench500/environments --summary outputs/analysis/env_scaffold.json
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VOCAB = (
    REPO_ROOT / "outputs" / "blender-natural-2500-20260917" / "vocab" / "environments.json"
)
DEFAULT_OUT = REPO_ROOT / "configs" / "bench500" / "environments"
DEFAULT_INDEX = REPO_ROOT / "configs" / "bench500" / "asset_index.json"
DEFAULT_OBJECTS = REPO_ROOT / "configs" / "bench500" / "objects"

ENV_SCHEMA = "bench500-environment/v1"
PLAY_UNITS = 8.2
D_MAX_L = 20.0
P_MIN_L = 85.0
CLASS_CHROMA_MAX = 6.0
# One stop either way is the hard rule; the generator keeps a margin so a later index re-measure
# does not silently push a surface over the edge into the flat-colour fallback.
GAIN_LO, GAIN_HI = 0.53, 1.92
BANNED_GROUND_HAZARDS = frozenset({"stripes", "fine_noise"})
COVERAGE = {"top_down": 0.82, "oblique_low": 0.78, "side": 0.82}
# Frame-kit PBR targets sit near each scan's measured lightness so the rail keeps its material.
EDGE_TARGET_L = {"Wood062": 34, "Metal046B": 28, "Concrete034": 70, "Metal027": 20}


# ------------------------------------------------------------------------------------------
# Colour maths (mirrors validate_environments so a descriptor is checked before it is written)
# ------------------------------------------------------------------------------------------
def srgb_to_linear(channel: float) -> float:
    """One sRGB channel (0-255) to linear reflectance."""
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab_of(rgb: list[float]) -> tuple[float, float, float]:
    """CIE L*, a*, b* of an sRGB triple (D65)."""
    r, g, b = (srgb_to_linear(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    return 116.0 * f(y) - 16.0, 500.0 * (f(x) - f(y)), 200.0 * (f(y) - f(z))


def y_of_l(lightness: float) -> float:
    """Relative luminance of a CIE L* value."""
    fy = (lightness + 16.0) / 116.0
    return fy**3 if fy**3 > 0.008856 else (fy - 16.0 / 116.0) / 7.787


def chroma_of(rgb: list[float]) -> float:
    """CIE chroma sqrt(a*^2 + b*^2)."""
    _, a, b = lab_of(rgb)
    return math.hypot(a, b)


def hsv_saturation(rgb: list[float]) -> float:
    """HSV saturation of an sRGB triple."""
    high, low = max(rgb), min(rgb)
    return 0.0 if high <= 0 else (high - low) / high


def rgb_at_l(target_l: float, ratios: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> list[int]:
    """The sRGB triple on a fixed channel ratio whose L* is ``target_l``.

    Args:
        target_l: Wanted CIE lightness.
        ratios: Per-channel multipliers giving the tint (1,1,1 is neutral).

    Returns:
        An integer sRGB triple within 0.5 L* of the target.
    """
    lo, hi = 0.0, 255.0
    best = [128, 128, 128]
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        candidate = [int(round(min(255.0, max(0.0, mid * r)))) for r in ratios]
        lightness = lab_of(candidate)[0]
        best = candidate
        if lightness < target_l:
            lo = mid
        else:
            hi = mid
    return best


def grey(lightness: float) -> list[int]:
    """A neutral sRGB triple at a CIE lightness (saturation 0, so never a frame-kit failure)."""
    return rgb_at_l(lightness)


def warm_grey(lightness: float) -> list[int]:
    """A barely-warm neutral: the tint of painted timber or concrete, HSV saturation ~0.06."""
    return rgb_at_l(lightness, (1.0, 0.975, 0.94))


def cool_grey(lightness: float) -> list[int]:
    """A barely-cool neutral: galvanised steel, vinyl, ice."""
    return rgb_at_l(lightness, (0.95, 0.975, 1.0))


# ------------------------------------------------------------------------------------------
# Surface material tables -- keyword -> a measured scan of that material family
# ------------------------------------------------------------------------------------------
# (keywords, pbr set, wanted target L*, roughness, tile_m, normal fallback, tint ratios)
DARK_MATERIALS: list[
    tuple[tuple[str, ...], str | None, float, float, float, tuple[float, float, float]]
] = [
    (
        ("baize", "felt", "wool", "nap", "velour", "cloth", "carpet"),
        "Fabric049",
        17,
        0.90,
        1.2,
        (1.0, 1.0, 1.0),
    ),
    (
        ("esd", "dissipative", "anti-static", "antistatic", "rubber", "neoprene"),
        "Rubber004",
        18,
        0.60,
        1.6,
        (1.0, 1.0, 1.0),
    ),
    (("belt", "conveyor", "marley", "matting"), "Rubber001", 13, 0.55, 1.6, (1.0, 1.0, 1.0)),
    (
        ("asphalt", "tarmac", "resin-bound", "thermoplastic"),
        "Asphalt025C",
        14,
        0.55,
        1.1,
        (1.0, 1.0, 1.0),
    ),
    (
        ("slate", "basalt", "granite", "marble", "limestone", "stone", "soapstone"),
        "Marble006",
        13,
        0.50,
        2.6,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "stainless",
            "galvanis",
            "zinc",
            "steel",
            "iron",
            "anodis",
            "bolster",
            "metal",
            "aluminium",
            "chrome",
        ),
        "Metal027",
        18,
        0.50,
        1.4,
        (1.0, 1.0, 1.0),
    ),
    (
        ("quarry", "tile", "ceramic", "porcelain", "terracotta"),
        "Tiles138",
        15,
        0.50,
        0.6,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "lino",
            "linoleum",
            "vinyl",
            "hardboard",
            "lacquer",
            "waxed",
            "leather",
            "acrylic",
            "melamine",
            "laminate",
            "epoxy",
            "corian",
            "plastic",
            "slatwall",
            "abs",
            "foam",
            "pu deck",
            "pu belt",
            "polyurethane",
        ),
        "Leather026",
        11,
        0.55,
        1.1,
        (1.0, 1.0, 1.0),
    ),
    (
        ("painted", "paint", "printed", "matt", "enamel", "gloss", "lacquered", "coated"),
        "Plastic012A",
        17,
        0.55,
        2.4,
        (1.0, 1.0, 1.0),
    ),
    (
        ("concrete", "screed", "sealed", "terrazzo", "paver", "flags"),
        "Asphalt010",
        20,
        0.70,
        2.2,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "sand",
            "loam",
            "soil",
            "tilth",
            "sawdust",
            "bark",
            "gravel",
            "hoggin",
            "ballast",
            "peat",
            "leaf",
            "litter",
            "mulch",
        ),
        "Asphalt010",
        20,
        0.80,
        1.1,
        (1.0, 1.0, 1.0),
    ),
    (("water",), "Marble016", 18, 0.42, 2.6, (1.0, 1.0, 1.0)),
    # Every wood scan in the index is over the class chroma cap, so a dark timber surface is a
    # flat neutral at the class target with the plank scan supplying relief only (pbr None).
    (
        (
            "oak",
            "beech",
            "maple",
            "birch",
            "ash",
            "ply",
            "deal",
            "pine",
            "walnut",
            "mahogany",
            "timber",
            "wood",
            "veneer",
            "parquet",
            "boards",
        ),
        None,
        16,
        0.55,
        1.8,
        (1.0, 0.985, 0.965),
    ),
    (("grass", "bentgrass", "turf", "lawn", "moss"), None, 18, 0.80, 1.1, (0.985, 1.0, 0.985)),
]
LIGHT_MATERIALS: list[
    tuple[tuple[str, ...], str | None, float, float, float, tuple[float, float, float]]
] = [
    # Snow, ice and pale timber have no in-class scan: flat at the target, relief from the scan.
    (("snow", "ice", "pebbled"), None, 92, 0.45, 1.6, (0.985, 0.995, 1.0)),
    (
        ("parchment", "paper", "tissue", "kraft", "calico", "linen", "oilcloth", "cotton", "card"),
        "Paper001",
        92,
        0.60,
        1.4,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "marble",
            "quartz",
            "limestone",
            "porcelain",
            "fireclay",
            "glazed",
            "ceramic",
            "corian",
            "granite",
            "terrazzo",
        ),
        "Marble012",
        89,
        0.48,
        2.6,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "vinyl",
            "lino",
            "linoleum",
            "laminate",
            "melamine",
            "resin",
            "epoxy",
            "acrylic",
            "tiles",
            "tile",
        ),
        "Terrazzo004",
        87,
        0.50,
        2.0,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "concrete",
            "screed",
            "apron",
            "power-floated",
            "laydown",
            "sandstone",
            "setts",
            "sett",
            "paving",
            "flags",
            "hoggin",
            "clay",
            "playa",
        ),
        "Concrete034",
        88,
        0.60,
        2.2,
        (1.0, 1.0, 1.0),
    ),
    (
        ("polycarbonate", "plastic", "pvc", "polymer", "belt"),
        "Plastic010",
        88,
        0.50,
        2.4,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "canvas",
            "fabric",
            "cloth",
            "carpet",
            "rug",
            "runner",
            "flatweave",
            "baize",
            "felt",
            "foam",
            "weave",
            "esd",
            "dissipative",
            "anti-static",
            "antistatic",
        ),
        "Fabric034",
        86,
        0.80,
        1.2,
        (1.0, 1.0, 1.0),
    ),
    (
        ("plaster", "painted", "paint", "matt", "gloss", "booth", "cove", "enamel", "whitewash"),
        "Plaster001",
        86,
        0.70,
        2.2,
        (1.0, 1.0, 1.0),
    ),
    (
        (
            "oak",
            "beech",
            "maple",
            "birch",
            "ash",
            "ply",
            "deal",
            "pine",
            "timber",
            "wood",
            "veneer",
            "parquet",
            "boards",
            "stump",
        ),
        None,
        87,
        0.55,
        1.8,
        (1.0, 0.99, 0.975),
    ),
    (
        ("stainless", "steel", "aluminium", "metal", "zinc", "galvanis"),
        "Concrete034",
        86,
        0.50,
        2.2,
        (0.98, 0.99, 1.0),
    ),
    (("sand", "sawdust", "bark", "gravel", "tilth"), None, 88, 0.75, 1.1, (1.0, 0.995, 0.985)),
]
# Where a class resolves flat, the scan named here supplies relief (a normal map is not a colour).
NORMAL_FOR = [
    (("snow", "ice", "pebbled"), "Snow011"),
    (("grass", "bentgrass", "turf", "lawn", "moss"), "Carpet004"),
    (("sand", "gravel", "hoggin", "ballast", "sawdust", "loam", "tilth", "bark"), "Gravel022"),
    (
        (
            "oak",
            "beech",
            "maple",
            "birch",
            "ash",
            "ply",
            "deal",
            "pine",
            "walnut",
            "mahogany",
            "timber",
            "wood",
            "veneer",
            "parquet",
            "boards",
            "stump",
        ),
        "Wood051",
    ),
    (("concrete", "flags", "apron", "paving", "setts"), "Concrete048"),
    (("cloth", "baize", "felt", "wool", "canvas", "calico", "carpet"), "Fabric049"),
    (("water",), "Marble016"),
]
DEFAULT_DARK = ("Rubber004", 18, 0.60, 1.6)
DEFAULT_LIGHT = ("Plaster001", 86, 0.70, 2.2)
# Surfaces the catalogue describes as wet, iced or polished: the roughness warning is the honest
# reading, not a defect to tune away.
GLOSSY = frozenset(
    {
        "harbour_water",
        "lock_chamber",
        "pool_floor",
        "fountain_basin",
        "sink_basin",
        "aquarium_tank",
        "water_trough",
        "curling_sheet",
        "chocolate_bench",
        "shuffleboard_table",
    }
)


# ------------------------------------------------------------------------------------------
# Lighting
# ------------------------------------------------------------------------------------------
CATEGORY_HDRI: dict[str, list[str]] = {
    "domestic": ["art_studio", "glasshouse_interior"],
    "food_drink": ["glasshouse_interior", "leadenhall_market"],
    "workshop": ["storeroom", "gear_store"],
    "retail": ["leadenhall_market", "gear_store"],
    "sport_games": ["squash_court", "abandoned_games_room_02"],
    "transport": ["parking_garage", "construction_yard"],
    "industrial": ["empty_warehouse_01", "storeroom"],
    "institutional": ["school_hall", "hospital_room_2"],
    "outdoor_nature": ["farmland_overcast", "citrus_orchard"],
    "water": ["overcast_industrial_courtyard", "glasshouse_interior"],
    "performance": ["circus_arena", "art_studio"],
    "lab_technical": ["vintage_measuring_lab", "hospital_room_2"],
}
HDRI_OVERRIDE: dict[str, list[str]] = {
    "billiards_table": ["billiard_hall", "abandoned_games_room_02"],
    "air_hockey": ["abandoned_games_room_02", "squash_court"],
    "bowling_lane": ["abandoned_games_room_02", "squash_court"],
    "darts_oche": ["abandoned_games_room_02", "lythwood_lounge"],
    "pub_bar_top": ["lythwood_lounge", "abandoned_games_room_02"],
    "cafe_table": ["lythwood_lounge", "glasshouse_interior"],
    "cafe_table_window": ["glasshouse_interior", "art_studio"],
    "pastry_bench": ["glasshouse_interior", "art_studio"],
    "curling_sheet": ["squash_court", "empty_warehouse_01"],
    "theatre_deck": ["theater_01", "circus_arena"],
    "puppet_stage": ["theater_01", "art_studio"],
    "circus_ring": ["circus_arena", "theater_01"],
    "cyclorama": ["art_studio", "empty_warehouse_01"],
    "news_desk": ["art_studio", "squash_court"],
    "dolly_track": ["art_studio", "empty_warehouse_01"],
    "dance_floor": ["squash_court", "art_studio"],
    "optics_bench": ["dikhololo_night", "vintage_measuring_lab"],
    "microscope_stage": ["vintage_measuring_lab", "art_studio"],
    "cleanroom_bench": ["hospital_room_2", "vintage_measuring_lab"],
    "chem_bench": ["vintage_measuring_lab", "hospital_room_2"],
    "server_aisle": ["parking_garage", "empty_warehouse_01"],
    "hospital_ward": ["hospital_room_2", "school_hall"],
    "church_flags": ["leadenhall_market", "school_hall"],
    "museum_plinth": ["leadenhall_market", "art_studio"],
    "library_table": ["leadenhall_market", "school_hall"],
    "library_trolley": ["leadenhall_market", "school_hall"],
    "sorting_frame": ["school_hall", "storeroom"],
    "lecture_bench": ["school_hall", "leadenhall_market"],
    "classroom_desk": ["school_hall", "hospital_room_2"],
    "road_junction": ["overcast_industrial_courtyard", "construction_yard"],
    "rail_yard": ["docklands_01", "overcast_industrial_courtyard"],
    "airport_apron": ["docklands_01", "construction_yard"],
    "loading_dock": ["docklands_01", "empty_warehouse_01"],
    "ferry_car_deck": ["parking_garage", "docklands_01"],
    "bike_rack_plaza": ["construction_yard", "overcast_industrial_courtyard"],
    "garage_bay": ["parking_garage", "storeroom"],
    "pipe_yard": ["construction_yard", "docklands_01"],
    "foundry_floor": ["empty_warehouse_01", "storeroom"],
    "recycling_sort": ["empty_warehouse_01", "storeroom"],
    "warehouse_floor": ["empty_warehouse_01", "parking_garage"],
    "paint_booth": ["empty_warehouse_01", "hospital_room_2"],
    "bottling_line": ["hospital_room_2", "empty_warehouse_01"],
    "press_shop": ["storeroom", "empty_warehouse_01"],
    "conveyor_deck": ["empty_warehouse_01", "storeroom"],
    "garden_patio": ["citrus_orchard", "farmland_overcast"],
    "hedge_maze": ["eilenriede_labyrinth", "farmland_overcast"],
    "forest_floor": ["eilenriede_labyrinth", "citrus_orchard"],
    "snow_field": ["passendorf_snow", "farmland_overcast"],
    "dry_lakebed": ["alps_field", "farmland_overcast"],
    "beach_flat": ["farmland_overcast", "docklands_01"],
    "vegetable_bed": ["farmland_overcast", "citrus_orchard"],
    "allotment_bench": ["farmland_overcast", "citrus_orchard"],
    "survey_plot": ["farmland_overcast", "alps_field"],
    "harbour_water": ["docklands_01", "overcast_industrial_courtyard"],
    "lock_chamber": ["overcast_industrial_courtyard", "docklands_01"],
    "fountain_basin": ["alps_field", "overcast_industrial_courtyard"],
    "water_trough": ["farmland_overcast", "citrus_orchard"],
    "pool_floor": ["squash_court", "glasshouse_interior"],
    "market_stall": ["leadenhall_market", "farmland_overcast"],
    "greengrocer_crate": ["leadenhall_market", "glasshouse_interior"],
    "shoe_shop_floor": ["leadenhall_market", "school_hall"],
    "supermarket_gondola": ["gear_store", "leadenhall_market"],
    "hardware_bin_wall": ["gear_store", "storeroom"],
    "tile_showroom": ["gear_store", "leadenhall_market"],
    "repair_counter": ["storeroom", "gear_store"],
    "pharmacy_counter": ["hospital_room_2", "leadenhall_market"],
    "checkout_belt": ["gear_store", "leadenhall_market"],
    "florist_bench": ["glasshouse_interior", "leadenhall_market"],
    "bike_workshop": ["storeroom", "parking_garage"],
    "pottery_bench": ["art_studio", "glasshouse_interior"],
    "windowsill": ["glasshouse_interior", "art_studio"],
    "putting_green": ["farmland_overcast", "alps_field"],
    "shuffleboard_table": ["abandoned_games_room_02", "billiard_hall"],
    "foosball_table": ["abandoned_games_room_02", "squash_court"],
    "card_table_baize": ["lythwood_lounge", "abandoned_games_room_02"],
}
# Only where the catalogue's own light line says the place is genuinely, usably sunlit.
SUNLIT = frozenset({"garden_patio", "dry_lakebed", "bike_rack_plaza", "fountain_basin"})
# The two ``warm``-tagged maps (lythwood_lounge, theater_01) may only be named with warm_ok.
WARM_OK = frozenset(
    {
        "pub_bar_top",
        "cafe_table",
        "card_table_baize",
        "darts_oche",
        "theatre_deck",
        "puppet_stage",
        "circus_ring",
    }
)
EVENING = frozenset({"pub_bar_top", "card_table_baize", "darts_oche", "cafe_table"})
NIGHT = frozenset({"theatre_deck", "optics_bench", "puppet_stage", "circus_ring"})


# ------------------------------------------------------------------------------------------
# Props -- only keys ``environments.prop_to_item`` maps to a real shape
# ------------------------------------------------------------------------------------------
# key -> (cue family, nominal physical size in metres)
HONEST_PROPS: dict[str, tuple[str, float]] = {
    "rod": ("rod", 0.30),
    "dowel": ("rod", 0.25),
    "kerb": ("rod", 1.20),
    "rope": ("rod", 0.60),
    "hose": ("rod", 0.80),
    "cable": ("rod", 0.60),
    "cube": ("box", 0.10),
    "wood_block": ("box", 0.12),
    "cardboard_box": ("box", 0.35),
    "crate_top": ("box", 0.40),
    "book": ("box", 0.22),
    "die": ("box", 0.02),
    "lego_brick": ("box", 0.03),
    "peg": ("lathe", 0.09),
    "candle": ("lathe", 0.12),
    "bollard": ("lathe", 0.90),
    "chess_piece": ("lathe", 0.06),
    "traffic_cone": ("cone", 0.50),
    "saucer_cone": ("cone", 0.08),
    "plate": ("plate", 0.24),
    "coaster": ("plate", 0.10),
    "lid": ("plate", 0.12),
    "mug": ("cup", 0.09),
    "bottle_hdpe": ("cup", 0.22),
    "can_labelled": ("cup", 0.12),
    "robot_vacuum": ("cup", 0.34),
    "plain_ball": ("ball", 0.07),
    "billiard_ball": ("ball", 0.057),
    "tennis_ball": ("ball", 0.067),
    "bowling_ball": ("ball", 0.217),
    "hoop": ("hoop", 0.26),
    "o_ring": ("hoop", 0.05),
    "ring_toss": ("hoop", 0.14),
    "tyre": ("hoop", 0.62),
    "gasket": ("hoop", 0.09),
    "toy_car": ("car", 1.80),
}
# Ordered: the first phrase that matches wins. Everything a place's catalogue prop list can say
# that has an honest silhouette in the cue vocabulary.
PROP_RULES: list[tuple[tuple[str, ...], str]] = [
    # Small lathed columns (a mill, a cellar, a chalk stub) before tall standing ones.
    (
        (
            "mill",
            "grinder",
            "cellar",
            "dredger",
            "shaker",
            "candle",
            "peg",
            "dibber",
            "scribe",
            "stub",
            "spudger",
            "chopstick",
            "spike",
            "pin",
        ),
        "candle",
    ),
    (
        (
            "stand",
            "post",
            "column",
            "bollard",
            "pole",
            "pump",
            "stanchion",
            "lamp",
            "anglepoise",
            "mandrel",
            "windlass",
            "extinguisher",
            "mister",
            "spray gun",
            "hydrant",
        ),
        "bollard",
    ),
    (
        (
            "cup",
            "mug",
            "beaker",
            "tub",
            "pot",
            "crock",
            "jar",
            "tin",
            "bucket",
            "flask",
            "bottle",
            "can",
            "canister",
            "tumbler",
            "glass",
            "punnet",
            "colander",
            "bowl",
            "hopper",
            "scoop",
            "cone cup",
        ),
        "mug",
    ),
    (
        (
            "dish",
            "saucer",
            "plate",
            "lid",
            "coaster",
            "cap",
            "pan",
            "disc",
            "gauge",
            "grey card",
            "tile",
            "mat",
        ),
        "plate",
    ),
    (
        (
            "reel",
            "spool",
            "roll",
            "coil",
            "ring",
            "hoop",
            "gasket",
            "washer",
            "o-ring",
            "tape",
            "twine",
            "band",
            "loom",
        ),
        "hoop",
    ),
    (("tyre", "wheel", "fender", "buoy", "float"), "tyre"),
    (("ball", "stone", "puck", "weight", "cairn"), "plain_ball"),
    (("rope", "chain", "strap", "lashing", "leash", "lead", "line", "cord"), "rope"),
    (("hose", "pipe", "tube"), "hose"),
    (("cable", "charger", "flex", "wiring"), "cable"),
    (
        (
            "knife",
            "scraper",
            "spatula",
            "brush",
            "broom",
            "rake",
            "peel",
            "stick",
            "rod",
            "bar",
            "rail",
            "ruler",
            "pencil",
            "chisel",
            "tool",
            "spanner",
            "wrench",
            "pliers",
            "shears",
            "secateurs",
            "tweezers",
            "dividers",
            "trowel",
            "shoehorn",
            "clicker",
            "mic",
            "putter",
            "cue",
            "staff",
            "lever",
            "riddle",
            "rammer",
            "wire",
            "caliper",
            "thermometer",
            "loupe",
            "lens",
            "axe",
            "cleaver",
            "stamp",
            "pen",
            "cutter",
            "hook",
            "key",
            "marker",
            "rest",
            "bridge",
            "grabber",
            "sieve",
            "level",
            "square",
            "dog",
            "arm",
            "flagstick",
            "flag",
        ),
        "rod",
    ),
    # A folded cloth, a sheet of paper, a small block: a hand-sized solid, not a crate.
    (
        (
            "towel",
            "napkin",
            "cloth",
            "rag",
            "flannel",
            "wipe",
            "slip",
            "sheet",
            "pad",
            "notepad",
            "book",
            "envelope",
            "wrapper",
            "packet",
            "cube",
            "brick",
            "block",
            "post-it",
            "label",
            "mat pack",
            "cartridge",
            "battery",
        ),
        "wood_block",
    ),
    (
        (
            "crate",
            "pallet",
            "carton",
            "box",
            "case",
            "chest",
            "trunk",
            "bin",
            "tray",
            "tote",
            "basket",
            "stack",
            "pile",
            "bundle",
            "shelf",
            "sandbag",
            "kneeler",
            "table",
            "board",
            "terminal",
            "printer",
            "pannier",
            "carrier",
            "holder",
            "buffer",
            "chock",
            "sill",
            "bearer",
            "paper",
            "newspaper",
            "pack",
        ),
        "cardboard_box",
    ),
    (("cone",), "traffic_cone"),
    (("car", "trolley", "dolly", "cart", "bogie", "truck", "creeper", "vehicle"), "toy_car"),
    (("vacuum", "robot"), "robot_vacuum"),
]
PROP_FALLBACK: dict[str, list[str]] = {
    "domestic": ["mug", "cardboard_box", "rod"],
    "food_drink": ["mug", "plate", "rod"],
    "workshop": ["rod", "cardboard_box", "hoop"],
    "retail": ["cardboard_box", "rod", "hoop"],
    "sport_games": ["plain_ball", "rod", "cardboard_box"],
    "transport": ["traffic_cone", "toy_car", "bollard"],
    "industrial": ["cardboard_box", "rod", "hoop"],
    "institutional": ["cardboard_box", "rod", "mug"],
    "outdoor_nature": ["mug", "rod", "cardboard_box"],
    "water": ["hoop", "rod", "mug"],
    "performance": ["cardboard_box", "rod", "hoop"],
    "lab_technical": ["mug", "rod", "cardboard_box"],
}
PROP_ANCHORS = [
    "left_margin",
    "right_margin",
    "top_margin",
    "bottom_margin",
    "top_left",
    "bottom_right",
]


# ------------------------------------------------------------------------------------------
# Board, kit, wear, mechanisms
# ------------------------------------------------------------------------------------------
# Small-scale places that are nevertheless a floor: no raised board.
FLOOR_LIKE = frozenset(
    {
        "laundry_room",
        "child_bedroom_floor",
        "darts_oche",
        "bowling_lane",
        "hall_runner",
    }
)
BOARD_MAX_M_PER_UNIT = 0.35
SURROUND_PBR: dict[str, str] = {
    "domestic": "Tiles140",
    "food_drink": "Tiles140",
    "workshop": "Concrete033",
    "retail": "Terrazzo003",
    "sport_games": "Carpet012",
    "transport": "Asphalt010",
    "industrial": "Concrete033",
    "institutional": "Carpet004",
    "outdoor_nature": "Gravel022",
    "water": "Tiles140",
    "performance": "Fabric049",
    "lab_technical": "RubberTiles",
}
WEAR_RULES: list[tuple[tuple[str, ...], str]] = [
    (("oil", "grease", "machine", "press", "foundry", "garage", "engine"), "oil_stain"),
    (("flour", "dust", "sawdust", "sand", "semolina", "chalk"), "dust_smudge"),
    (("water", "wet", "sink", "pool", "basin", "trough", "harbour", "lock"), "water_marks"),
    (("ring", "cup", "coffee", "tea", "bar", "cafe"), "ring_stains"),
    (("paint", "ink", "glaze", "solder", "resin"), "paint_drips"),
    (("tyre", "car", "parking", "road", "dock", "apron", "rail"), "tyre_scuff_arcs"),
    (("crack", "concrete", "flag", "stone", "clay", "playa"), "crack_decals"),
]
CATEGORY_MECHANISMS: dict[str, list[dict[str, Any]]] = {
    "domestic": [
        {"name": "hand_in_frame", "motions": ["lift", "place", "slide", "rest"]},
        {"name": "under_top_magnet", "motions": ["any_planar"]},
        {"name": "tilt_of_the_top", "motions": ["roll", "settle"]},
    ],
    "food_drink": [
        {"name": "hand_in_frame", "motions": ["lift", "place", "slide", "rest"]},
        {"name": "turntable_board", "motions": ["rotate_about_point"]},
        {"name": "under_top_magnet", "motions": ["any_planar"]},
    ],
    "workshop": [
        {"name": "xy_gantry", "motions": ["straight", "lift", "place", "stack"]},
        {"name": "magnetic_chuck", "motions": ["slide", "rest"]},
        {"name": "indexing_table", "motions": ["rotate_about_point"]},
        {"name": "pneumatic_pusher", "motions": ["straight"]},
    ],
    "retail": [
        {"name": "hand_in_frame", "motions": ["lift", "place", "slide", "rest"]},
        {"name": "shelf_pusher", "motions": ["straight"]},
        {"name": "belt_run", "motions": ["straight", "carry", "appear_at_edge", "vanish_at_edge"]},
    ],
    "sport_games": [
        {"name": "cue_or_mallet_strike", "motions": ["straight", "reflect", "rest"]},
        {"name": "under_bed_magnet", "motions": ["any_planar"]},
        {"name": "gravity_roll", "motions": ["roll", "settle"]},
    ],
    "transport": [
        {
            "name": "self_driving_dolly",
            "motions": ["straight", "turn_in_place", "appear_at_edge", "vanish_at_edge"],
        },
        {"name": "turntable", "motions": ["rotate_about_point"]},
        {"name": "line_marking_robot", "motions": ["mark_drawn"]},
    ],
    "industrial": [
        {"name": "belt_run", "motions": ["straight", "carry", "appear_at_edge", "vanish_at_edge"]},
        {"name": "pneumatic_pusher", "motions": ["straight"]},
        {"name": "overhead_gantry", "motions": ["lift", "place", "stack"]},
    ],
    "institutional": [
        {"name": "hand_in_frame", "motions": ["lift", "place", "slide", "rest"]},
        {"name": "under_top_magnet", "motions": ["any_planar"]},
        {"name": "trolley_push", "motions": ["straight", "turn_in_place"]},
    ],
    "outdoor_nature": [
        {"name": "gravity_slope", "motions": ["roll", "settle"]},
        {"name": "hand_in_frame", "motions": ["lift", "place", "rest"]},
        {"name": "wind_drift", "motions": ["drift", "settle"]},
    ],
    "water": [
        {"name": "current_drift", "motions": ["drift", "rotate_about_point", "settle"]},
        {"name": "hand_in_frame", "motions": ["lift", "place", "rest"]},
        {"name": "buoyancy_rise", "motions": ["lift", "settle"]},
    ],
    "performance": [
        {"name": "stage_truck", "motions": ["straight", "rest"]},
        {"name": "revolve", "motions": ["rotate_about_point"]},
        {"name": "fly_line", "motions": ["lift", "place", "vanish_at_edge"]},
    ],
    "lab_technical": [
        {"name": "micrometer_stage", "motions": ["straight", "rest"]},
        {"name": "pipette_robot", "motions": ["lift", "place"]},
        {"name": "magnetic_stirrer_bed", "motions": ["any_planar"]},
    ],
}
MECHANISM_EXTRA: dict[str, list[dict[str, Any]]] = {
    "sushi_belt": [
        {"name": "belt_run", "motions": ["straight", "carry", "appear_at_edge", "vanish_at_edge"]}
    ],
    "checkout_belt": [
        {"name": "belt_run", "motions": ["straight", "carry", "appear_at_edge", "vanish_at_edge"]}
    ],
    "conveyor_deck": [{"name": "roller_bank_drive", "motions": ["straight", "carry"]}],
    "bottling_line": [{"name": "slat_chain", "motions": ["straight", "carry"]}],
    "recycling_sort": [{"name": "belt_run", "motions": ["straight", "carry"]}],
    "billiards_table": [{"name": "pocket_drop", "motions": ["vanish_at_edge"]}],
    "air_hockey": [{"name": "air_cushion_glide", "motions": ["straight", "reflect", "rest"]}],
    "bowling_lane": [
        {"name": "ball_return", "motions": ["straight", "vanish_at_edge", "appear_at_edge"]}
    ],
    "curling_sheet": [{"name": "sliding_delivery", "motions": ["straight", "settle"]}],
    "dolly_track": [{"name": "dolly_bogie", "motions": ["straight", "rest"]}],
    "optics_bench": [{"name": "translation_stage", "motions": ["straight", "rest"]}],
    "microscope_stage": [{"name": "mechanical_vernier", "motions": ["straight", "rest"]}],
    "server_aisle": [{"name": "floor_tile_lifter", "motions": ["lift", "place"]}],
    "aquarium_tank": [{"name": "pump_flow", "motions": ["drift", "settle"]}],
    "hedge_maze": [{"name": "path_walker", "motions": ["straight", "turn_in_place"]}],
    "vegetable_bed": [{"name": "seed_drill", "motions": ["straight", "mark_drawn"]}],
    "cyclorama": [{"name": "motion_control_rig", "motions": ["straight", "lift", "place"]}],
}


def load_json(path: Path) -> Any:
    """Read a JSON file."""
    return json.loads(Path(path).read_text())


def load_asset_index(path: Path) -> tuple[dict[str, dict], dict[str, dict]]:
    """Return ``(pbr_by_name, hdri_by_stem)`` from the measured asset index."""
    doc = load_json(path)
    pbr = {p["name"]: p for p in doc.get("pbr", []) if isinstance(p, dict)}
    hdri = {h["stem"]: h for h in doc.get("hdri", []) if isinstance(h, dict)}
    return pbr, hdri


def load_objects(directory: Path) -> dict[str, dict]:
    """Every object registry entry keyed by file stem."""
    out: dict[str, dict] = {}
    if not directory.is_dir():
        return out
    for path in sorted(directory.glob("*.json")):
        try:
            out[path.stem] = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
    return out


def match_keywords(text: str, table: list) -> Any:
    """First table row whose keyword starts a word in ``text``; None when nothing matches.

    Word-anchored, not substring: ``mat`` must not claim ``matt-white``, ``cloth`` must not
    claim ``oilcloth``, and ``can`` must not claim ``canvas``.
    """
    low = text.lower()
    for row in table:
        for word in row[0]:
            if re.search(r"\b" + re.escape(word), low):
                return row
    return None


def match_words(text: str, table: list) -> Any:
    """Like :func:`match_keywords` but whole-word (plural / participle tolerated).

    Prop and wear phrases need this: prefix matching lets ``car`` claim ``a cut card`` and
    ``ink`` claim ``sink``, which silently puts a toy car on a baize card table.
    """
    low = text.lower()
    for row in table:
        for word in row[0]:
            if re.search(r"\b" + re.escape(word) + r"(s|es|ed|ing)?\b", low):
                return row
    return None


DARK_WORDS = (
    "black",
    "dark",
    "charcoal",
    "slate",
    "ebonis",
    "graphite",
    "anthracite",
    "basalt",
    "near-black",
    "oiled",
    "stained",
    "(d)",
    "d via",
)
LIGHT_WORDS = (
    "white",
    "pale",
    "bleached",
    "ivory",
    "cream",
    "light-coloured",
    "blonde",
    "snow",
    "scrubbed",
    "matt-white",
    "(p)",
    "p via",
)


def surface_text(env: dict) -> str:
    """The catalogue's surface sentence, its material field and the tone ledger's note."""
    surface = env.get("surface") or {}
    return " ; ".join(
        part
        for part in (surface.get("what"), surface.get("material"), surface.get("tone_note"))
        if part
    )


def clause_score(clause: str, cls: str) -> int:
    """How strongly a clause claims to be THIS class (an explicit ``(D)`` / ``P via`` counts 3)."""
    low = clause.lower()
    words = DARK_WORDS if cls == "D" else LIGHT_WORDS
    other = LIGHT_WORDS if cls == "D" else DARK_WORDS
    weight = lambda w: 3 if w.endswith(")") or "via" in w else 1  # noqa: E731
    return sum(weight(w) for w in words if w in low) - sum(weight(w) for w in other if w in low)


def select_material(env: dict, cls: str, table: list) -> tuple[str, Any]:
    """The clause describing this class, and the material row it names.

    A surface line almost always names both options -- "honed quartz (P) or a soapstone slab
    (D)", "M (P via a linen cloth, D via a slate placemat)" -- so matching a material table
    against the whole sentence picks the wrong half about a third of the time. Split the
    sentence (plus the tone ledger's note, which is where an M place records how it reaches P
    or D at all), rank the clauses by their class markers, and take the best-ranked clause that
    actually names a material: a clause that only says "a black one" carries no material, and
    the sentence's other half is then the honest source.
    """
    text = surface_text(env)
    clauses = [c.strip() for c in re.split(r"\s+or\s+|[;,/]", text) if c.strip()]
    ranked = sorted(
        ((clause_score(c, cls), i, c) for i, c in enumerate(clauses)), key=lambda t: (-t[0], t[1])
    )
    for score, _, clause in ranked:
        row = match_keywords(clause, table)
        if row is not None and score > 0:
            return clause, row
    for _, _, clause in ranked:
        row = match_keywords(clause, table)
        if row is not None:
            return clause, row
    return text, match_keywords(text, table)


def runtime_gain(entry: dict, target: float) -> float:
    """The gain ``environments.resolve_surface`` will compute at build time.

    The validator works from ``albedo_rgb`` and the resolver from ``albedo_linear``; they agree
    to a few thousandths, which is enough to put a borderline scan on opposite sides of the
    one-stop rule. Both are checked, so a surface that validates also survives the build.
    """
    albedo = entry.get("albedo_linear")
    if not albedo or len(albedo) != 3:
        albedo = [srgb_to_linear(c) for c in entry.get("albedo_rgb") or [128, 128, 128]]
    current = 0.2126 * albedo[0] + 0.7152 * albedo[1] + 0.0722 * albedo[2]
    return y_of_l(target) / max(current, 1e-6)


def scan_usable(entry: dict | None) -> bool:
    """True when a PBR scan may carry a class surface (chroma <= 6, no banned ground hazard)."""
    if entry is None:
        return False
    if set(entry.get("ground_hazards") or []) & BANNED_GROUND_HAZARDS:
        return False
    albedo = entry.get("albedo_rgb")
    if not albedo or len(albedo) != 3:
        return False
    return chroma_of(list(albedo)) <= CLASS_CHROMA_MAX


def solve_target(cls: str, scan_l: float, wanted: float, entry: dict) -> float | None:
    """The class target L* closest to ``wanted`` that keeps the tint gain inside the band.

    Args:
        cls: ``D`` or ``P``.
        scan_l: The scan's measured L*.
        wanted: The target the material table asks for.
        entry: The scan's asset-index entry, for the runtime gain check.

    Returns:
        A target satisfying both the class rule and the gain band, or None when the scan is
        simply too far from the class (the caller then falls back to a flat colour).
    """
    lo_y, hi_y = GAIN_LO * y_of_l(scan_l), GAIN_HI * y_of_l(scan_l)
    candidates = (
        [wanted]
        + [wanted + step for step in range(1, 40)]
        + [wanted - step for step in range(1, 40)]
    )
    for target in candidates:
        if cls == "D" and not 3.0 <= target <= D_MAX_L:
            continue
        if cls == "P" and not P_MIN_L <= target <= 97.0:
            continue
        if lo_y <= y_of_l(target) <= hi_y and GAIN_LO <= runtime_gain(entry, target) <= GAIN_HI:
            return float(round(target))
    return None


def surface_entry(
    env: dict, cls: str, pbr_index: dict[str, dict], notes: list[str]
) -> dict[str, Any]:
    """Build one ``surface.<cls>`` entry from the catalogue's surface sentence."""
    key = env["key"]
    table = DARK_MATERIALS if cls == "D" else LIGHT_MATERIALS
    text, row = select_material(env, cls, table)
    if row is None:
        name, wanted, roughness, tile = DEFAULT_DARK if cls == "D" else DEFAULT_LIGHT
        ratios = (1.0, 1.0, 1.0)
    else:
        _, name, wanted, roughness, tile, ratios = row
    if key in GLOSSY:
        roughness = max(0.40, roughness - 0.15)
    roughness = round(max(0.35, min(1.0, roughness)), 2)
    normal_row = match_keywords(text, NORMAL_FOR)
    normal_from = normal_row[1] if normal_row else None

    scan = pbr_index.get(name) if name else None
    if name and scan_usable(scan):
        scan_l = lab_of(list(scan["albedo_rgb"]))[0]
        target = solve_target(cls, scan_l, wanted, scan)
        if target is not None:
            return {
                "pbr": name,
                "value_target_l": target,
                "roughness": roughness,
                "tile_m": tile,
                "note": f"{text[:100]} -- {name} (measured L* {scan_l:.1f}) tinted to L* "
                f"{target:g}, gain x{y_of_l(target) / y_of_l(scan_l):.2f}",
            }
        notes.append(
            f"{key}/{cls}: {name} is L* {scan_l:.1f}, more than one stop from the class target; "
            "flat colour with the scan's relief"
        )
    elif name:
        notes.append(
            f"{key}/{cls}: {name} is over chroma {CLASS_CHROMA_MAX:g} or carries a banned ground "
            "hazard; flat colour with the scan's relief"
        )
    else:
        notes.append(
            f"{key}/{cls}: no in-class scan exists for this material family; flat colour with "
            f"{normal_from or 'no'} relief"
        )
    target = float(wanted)
    if cls == "D":
        target = min(target, D_MAX_L)
    else:
        target = max(target, P_MIN_L)
    rgb = rgb_at_l(target, ratios)
    if chroma_of(rgb) > CLASS_CHROMA_MAX - 1.0:
        rgb = grey(target)
    entry: dict[str, Any] = {
        "pbr": None,
        "rgb": rgb,
        "value_target_l": round(lab_of(rgb)[0], 1),
        "roughness": roughness,
        "variation": 0.04,
        "note": f"{text[:100]} -- flat at the class target; relief from {normal_from or 'none'}",
    }
    if normal_from and normal_from in pbr_index:
        entry["normal_from"] = normal_from
    return entry


def board_for(env: dict, pbr_index: dict[str, dict]) -> dict[str, Any]:
    """Whether the place has a raised working plane, and what surrounds it."""
    key, m_per_unit = env["key"], float(env["m_per_unit"])
    enabled = m_per_unit <= BOARD_MAX_M_PER_UNIT and key not in FLOOR_LIKE
    if not enabled:
        return {"enabled": False, "height": 0.0, "rim": 0.0, "surround_pbr": None}
    surround = SURROUND_PBR.get(env["category"], "Concrete033")
    if surround not in pbr_index:
        surround = next(iter(pbr_index))
    return {"enabled": True, "height": 0.14, "rim": 0.32, "surround_pbr": surround}


# The play area is 8.2 of the world's 10 units across, so a margin band is ~0.9 units wide: a
# prop wider or taller than that is not dressing, it is an obstruction.
PROP_MAX_EXTENT = 0.75
PROP_MAX_HEIGHT = 0.9
PROP_MAX_LENGTH = 2.6
# environments.TALL_PROP_HEIGHT: above this a prop is tall and is stood off the play edge.
TALL_PROP_HEIGHT = 0.3


def units_for(
    metres: float, m_per_unit: float, lo: float = 0.07, hi: float = PROP_MAX_EXTENT
) -> float:
    """A physical size in metres as world units at this place's scale, clamped to the margin."""
    return round(min(hi, max(lo, metres / max(m_per_unit, 1e-6))), 3)


def frame_kit_for(env: dict, board: dict) -> list[dict]:
    """Built relief at the play edge: rails, kerbs, lips, channels, marks."""
    on_edge = "board" if board["enabled"] else "ground"
    on_out = "surround" if board["enabled"] else "ground"
    category, key = env["category"], env["key"]
    kit: list[dict[str, Any]] = []

    # 1. The edge of the working plane itself -- what makes the play area belong to the place.
    edge_pbr = {
        "workshop": "Wood062",
        "domestic": "Wood062",
        "food_drink": "Wood062",
        "retail": "Metal046B",
        "industrial": "Metal046B",
        "transport": "Concrete034",
        "sport_games": "Wood062",
        "institutional": "Metal046B",
        "lab_technical": "Metal046B",
        "performance": "Metal046B",
        "outdoor_nature": "Concrete034",
        "water": "Concrete034",
    }.get(category, "Metal046B")
    kit.append(
        {
            "type": "edge_strip",
            "on": on_edge,
            "sides": "all",
            "width": 0.20,
            "height": 0.07,
            "pbr": edge_pbr,
            "value_target_l": EDGE_TARGET_L.get(edge_pbr, 32),
            "note": "the working plane's own edge (lip / rail / kerb)",
        }
    )

    # 2. A shadow-casting upright in the margin -- the brief's "one frame box".
    kit.append(
        {
            "type": "box",
            "on": on_out,
            "corner": "top_right",
            "size": [0.55, 0.45],
            "height": 0.9,
            "rgb": grey(42),
            "note": "a standing fixture in the margin, there to cast a setting-specific shadow",
        }
    )

    # 3. A long horizontal in the far margin.
    kit.append(
        {
            "type": "rod",
            "on": on_out,
            "side": "top",
            "length": 4.0,
            "radius": 0.06,
            "rgb": cool_grey(58),
            "note": "an overhead or back rail crossing the top margin",
        }
    )

    # 4. A flat mark or ledge at the near margin, per category.
    if category in ("transport", "industrial", "outdoor_nature"):
        kit.append(
            {
                "type": "stripe_marks",
                "on": on_out,
                "side": "bottom",
                "style": "hazard",
                "width": 0.13,
                "offset": 0.30,
                "rgb": warm_grey(62),
                "note": "a painted edge marking outside the play area",
            }
        )
    elif category in ("lab_technical", "institutional"):
        kit.append(
            {
                "type": "ticks",
                "on": on_edge,
                "sides": "left,right",
                "width": 0.04,
                "length": 0.35,
                "pitch": 0.8,
                "rgb": grey(72),
                "note": "a graduated scale along the plane's edge",
            }
        )
    elif category in ("water",):
        kit.append(
            {
                "type": "channel",
                "on": on_out,
                "sides": "bottom",
                "width": 0.30,
                "depth": 0.10,
                "rgb": grey(30),
                "note": "an overflow channel along the near margin",
            }
        )
    else:
        kit.append(
            {
                "type": "slab",
                "on": on_out,
                "side": "left",
                "width": 0.35,
                "height": 0.02,
                "offset": 0.30,
                "rgb": warm_grey(66),
                "note": "a ledge / shelf board running down the left margin",
            }
        )

    # 5. Per-place signature relief.
    special: dict[str, dict[str, Any]] = {
        "air_hockey": {
            "type": "pocket",
            "on": on_edge,
            "at": "corners",
            "radius": 0.22,
            "rgb": grey(20),
            "note": "goal mouths recessed into the deck ends",
        },
        "bowling_lane": {
            "type": "channel",
            "on": on_edge,
            "sides": "left,right",
            "width": 0.42,
            "depth": 0.18,
            "rgb": grey(26),
            "note": "the gutters either side of the lane",
        },
        "curling_sheet": {
            "type": "arc_marks",
            "on": on_edge,
            "radius": 2.4,
            "rgb": grey(70),
            "note": "the painted house rings",
        },
        "shuffleboard_table": {
            "type": "ticks",
            "on": on_edge,
            "sides": "left,right",
            "width": 0.05,
            "length": 0.5,
            "pitch": 1.1,
            "rgb": grey(70),
            "note": "routed and inlaid score lines",
        },
        "optics_bench": {
            "type": "ticks",
            "on": on_edge,
            "sides": "top,bottom",
            "width": 0.03,
            "length": 0.2,
            "pitch": 0.4,
            "rgb": grey(44),
            "note": "the breadboard's tapped-hole pitch marks",
        },
        "conveyor_deck": {
            "type": "roller_bank",
            "on": on_out,
            "side": "bottom",
            "radius": 0.12,
            "count": 7,
            "rgb": cool_grey(52),
            "note": "the roller bank feeding the deck",
        },
        "sushi_belt": {
            "type": "roller_bank",
            "on": on_out,
            "side": "top",
            "radius": 0.08,
            "count": 9,
            "rgb": cool_grey(56),
            "note": "the belt's return rollers",
        },
        "checkout_belt": {
            "type": "roller_bank",
            "on": on_out,
            "side": "bottom",
            "radius": 0.08,
            "count": 7,
            "rgb": grey(34),
            "note": "the belt's drive rollers at the bagging end",
        },
        "bottling_line": {
            "type": "roller_bank",
            "on": on_out,
            "side": "top",
            "radius": 0.09,
            "count": 8,
            "rgb": cool_grey(60),
            "note": "the slat-chain drive",
        },
        "road_junction": {
            "type": "stripe_marks",
            "on": on_out,
            "side": "top",
            "style": "dashes",
            "width": 0.12,
            "offset": 0.4,
            "rgb": grey(78),
            "note": "thermoplastic lane dashes beyond the junction",
        },
        "pottery_bench": {
            "type": "lathe",
            "on": on_out,
            "corner": "bottom_left",
            "profile": "vase",
            "radius": 0.24,
            "height": 0.6,
            "rgb": warm_grey(58),
            "note": "a thrown pot drying at the bench end",
        },
        "circus_ring": {
            "type": "cone",
            "on": on_out,
            "corner": "top_left",
            "radius": 0.3,
            "height": 0.7,
            "rgb": warm_grey(52),
            "note": "a ring prop standing outside the curb",
        },
        "museum_plinth": {
            "type": "plate",
            "on": on_out,
            "side": "bottom",
            "count": 2,
            "radius": 0.12,
            "height": 0.01,
            "rgb": grey(74),
            "note": "floor marks holding visitors off the plinth",
        },
        "microscope_stage": {
            "type": "ticks",
            "on": on_edge,
            "sides": "bottom",
            "width": 0.02,
            "length": 0.14,
            "pitch": 0.25,
            "rgb": grey(66),
            "note": "the vernier scale on the mechanical stage",
        },
        "hedge_maze": {
            "type": "box",
            "on": on_out,
            "side": "left",
            "size": [0.5, 3.0],
            "height": 1.6,
            "rgb": grey(34),
            "note": "the clipped hedge wall down the left margin",
        },
        "aquarium_tank": {
            "type": "channel",
            "on": on_out,
            "sides": "top",
            "width": 0.2,
            "depth": 0.08,
            "rgb": grey(40),
            "note": "the filter weir along the back glass",
        },
    }
    if key in special:
        kit.append(special[key])
    return kit


def props_for(env: dict, board: dict, sun: bool, dropped: list[str]) -> list[dict]:
    """Signature silhouettes in the margin, built only from honest cue kinds."""
    m_per_unit = float(env["m_per_unit"])
    on = "surround" if board["enabled"] else "ground"
    mapped: list[tuple[str, str]] = []
    for text in env.get("props") or []:
        row = match_words(text, PROP_RULES)
        if row is None:
            dropped.append(f"{env['key']}: {text.strip()}")
            continue
        mapped.append((row[1], text))
    chosen: list[tuple[str, str]] = []
    for proc, text in mapped:
        if proc in {existing for existing, _ in chosen}:
            continue
        chosen.append((proc, text))
        if len(chosen) >= 3:
            break
    for fallback in PROP_FALLBACK.get(env["category"], ["cardboard_box", "rod", "mug"]):
        if len(chosen) >= 3:
            break
        if fallback not in {p for p, _ in chosen}:
            chosen.append((fallback, "category default (no catalogue prop mapped)"))

    props: list[dict[str, Any]] = []
    for position, (proc, text) in enumerate(chosen):
        family, metres = HONEST_PROPS[proc]
        size = units_for(metres, m_per_unit)
        prop: dict[str, Any] = {
            "model": f"proc:{proc}",
            "on": on,
            "anchor": PROP_ANCHORS[position % len(PROP_ANCHORS)],
            "rgb": warm_grey(52 + 9 * position),
            "note": text.strip()[:90],
        }
        if family == "rod":
            prop.update(
                {
                    "length": round(min(PROP_MAX_LENGTH, max(0.4, size * 2.4)), 3),
                    "radius": round(max(0.03, min(0.1, size * 0.09)), 3),
                }
            )
            height = prop["radius"] * 2
        elif family == "box":
            prop.update({"size": size, "height": size})
            height = size
        elif family == "lathe":
            prop.update(
                {
                    "radius": round(max(0.05, size * 0.22), 3),
                    "height": round(min(PROP_MAX_HEIGHT, max(0.18, size * 1.6)), 3),
                }
            )
            height = prop["height"]
        elif family == "cone":
            prop.update(
                {
                    "radius": round(max(0.06, size * 0.35), 3),
                    "height": round(min(PROP_MAX_HEIGHT, max(0.15, size)), 3),
                }
            )
            height = prop["height"]
        elif family == "plate":
            prop.update({"radius": max(0.08, size * 0.5), "height": 0.03})
            height = 0.03
        elif family == "cup":
            prop.update(
                {
                    "radius": round(max(0.06, size * 0.45), 3),
                    "height": round(min(PROP_MAX_HEIGHT, max(0.1, size)), 3),
                }
            )
            height = prop["height"]
        elif family == "ball":
            prop.update({"radius": max(0.05, size * 0.5)})
            height = prop["radius"] * 2
        elif family == "hoop":
            prop.update({"radius": max(0.08, size * 0.5), "tube": max(0.02, size * 0.12)})
            height = prop["tube"] * 2
        else:  # car
            prop.update({"size": [size, round(size * 0.4, 3)]})
            height = size * 0.18
        if height > TALL_PROP_HEIGHT:
            # SPEC section 3.1: a tall prop under a sun stands >= 1.0 out so its shadow leaves
            # the play area. Indoors the key is >= 60 deg and a shorter stand-off reads better.
            prop["tall"] = True
            prop["min_out"] = 1.0 if sun else 0.6
        props.append(prop)
    return props


def wear_for(env: dict, board: dict) -> list[str]:
    """Thin decals, always outside the play area."""
    where = "surround" if board["enabled"] else "margin"
    text = f"{env['surface'].get('what', '')} {env['name']} {env['category']}"
    out: list[str] = []
    low = text.lower()
    for words, name in WEAR_RULES:
        if match_words(low, [(words, name)]) is not None:
            out.append(f"{name}:{where}")
        if len(out) >= 3:
            break
    where_edge = "rail" if board["enabled"] else "margin"
    if len(out) < 2:
        out.append(f"dust_smudge:{where}")
    out.append(f"scuff_arcs:{where}")
    out.append(f"edge_wear:{where_edge}")
    seen: list[str] = []
    for item in out:
        if item not in seen:
            seen.append(item)
    return seen


def lighting_for(env: dict, hdri_index: dict[str, dict]) -> dict[str, Any]:
    """HDRI hints chosen from the measured index, and the key / sun rules."""
    key = env["key"]
    hints = [
        s for s in HDRI_OVERRIDE.get(key, CATEGORY_HDRI.get(env["category"], [])) if s in hdri_index
    ]
    if not hints:
        hints = ["storeroom"]
    warm_ok = key in WARM_OK
    if not warm_ok:
        clean = [s for s in hints if "warm" not in set(hdri_index[s].get("tags") or [])]
        hints = clean or ["storeroom"]
    sun = key in SUNLIT
    if sun and not any("outdoor" in set(hdri_index[s].get("tags") or []) for s in hints):
        hints.append("farmland_overcast")
    time = "night" if key in NIGHT else "evening" if key in EVENING else "day"
    lighting: dict[str, Any] = {
        "hdri_hints": hints,
        "key_k": 5500 if env["category"] in ("outdoor_nature", "transport", "water") else 5000,
        "key_elevation_min": 60,
        "sun": sun,
        "time": time,
        "warm_ok": warm_ok,
    }
    if sun:
        lighting.update(
            {
                "sun_elevation_min": 55,
                "tall_props_down_sun": True,
                "tall_props_min_out": 1.0,
            }
        )
    return lighting


def bindings_for(key: str, structures: dict[str, dict]) -> dict[str, Any]:
    """Bind shape-class unions to structure objects that actually list this environment."""
    bindings: dict[str, Any] = {"rect|line": None, "grid": None, "region": None}
    for name, doc in sorted(structures.items()):
        if key not in (doc.get("envs") or []):
            continue
        footprint = ((doc.get("footprint") or {}).get("top_down") or {}).get("class") or ""
        if "grid" in footprint:
            bindings["grid"] = bindings["grid"] or name
        elif "region" in footprint:
            bindings["region"] = bindings["region"] or name
        elif ("rect" in footprint or "line" in footprint) and bindings["rect|line"] is None:
            bindings["rect|line"] = name
    return bindings


# Fifteen catalogue places are not yet named by any object's ``envs`` list. They still need a
# non-empty ``object_classes``, so they carry a small category-plausible pool; the validator
# warns about the asymmetric pairing, which is exactly the object-registry work still owed.
GENERIC_OBJECTS: dict[str, list[str]] = {
    "domestic": ["plain_ball", "wood_block", "chalk_dot", "tape_strip"],
    "food_drink": ["plain_ball", "chalk_dot", "wood_block", "tape_strip"],
    "workshop": ["wood_block", "rod", "o_ring", "tape_strip"],
    "retail": ["wood_block", "printed_card", "tape_strip", "chalk_dot"],
    "sport_games": ["plain_ball", "hockey_puck", "chalk_dot", "tape_strip"],
    "transport": ["toy_car", "chalk_dot", "tape_strip", "rod"],
    "industrial": ["wood_block", "rod", "tape_strip", "chalk_dot"],
    "institutional": ["printed_card", "wood_block", "chalk_dot", "tape_strip"],
    "outdoor_nature": ["plain_ball", "wood_block", "chalk_dot", "rod"],
    "water": ["plain_ball", "hoop", "chalk_dot", "rod"],
    "performance": ["tape_strip", "chalk_dot", "wood_block", "rod"],
    "lab_technical": ["chalk_dot", "rod", "o_ring", "printed_card"],
}
GENERIC_FALLBACK = ["plain_ball", "wood_block", "chalk_dot", "tape_strip", "rod", "hoop"]


def object_classes_for(key: str, category: str, objects: dict[str, dict]) -> list[str]:
    """Object keys this place is paired with; a generic pool where the registry names none yet."""
    # Never truncate: an object that names this place must be named back, or the pairing is
    # asymmetric and ``validate_objects`` warns on the object rather than on the environment.
    listed = sorted(k for k, doc in objects.items() if key in (doc.get("envs") or []))
    if listed:
        return listed
    pool = GENERIC_OBJECTS.get(category, []) + GENERIC_FALLBACK
    out: list[str] = []
    for name in pool:
        if name in objects and name not in out:
            out.append(name)
        if len(out) >= 4:
            break
    return out


def backdrop_for(env: dict) -> dict[str, Any] | None:
    """For a side view the backdrop is the surface the gates sample, so it stays in class."""
    if "side" not in env["views"]:
        return None
    return {
        "class": "same_as_surface",
        "roughness": 0.75,
        "note": (env.get("backdrop") or {}).get("what", "")[:120],
    }


def build_environment(
    env: dict,
    index: int,
    pbr_index: dict[str, dict],
    hdri_index: dict[str, dict],
    objects: dict[str, dict],
    structures: dict[str, dict],
    notes: list[str],
    dropped: list[str],
) -> dict[str, Any]:
    """Turn one vocabulary entry into a registry document."""
    key = env["key"]
    offered = [c for c in ("D", "P") if c in (env["surface"].get("classes_offered") or [])]
    if not offered:
        offered = [env["surface"].get("lightness_class", "P")]
    board = board_for(env, pbr_index)
    lighting = lighting_for(env, hdri_index)
    props = props_for(env, board, bool(lighting["sun"]), dropped)
    kit = frame_kit_for(env, board)
    if board["enabled"]:
        widths = {"top": 0.0, "bottom": 0.0, "left": 0.0, "right": 0.0}
        for item in kit:
            if item.get("type") == "edge_strip" and item.get("on") == "board":
                sides = item.get("sides", "all")
                parts = list(widths) if sides in (None, "all") else str(sides).split(",")
                for side in parts:
                    widths[side.strip()] = widths.get(side.strip(), 0.0) + float(item["width"])
        board["rim"] = round(max(0.3, max(widths.values()) + 0.06), 2)
    views = [v for v in env["views"] if v in COVERAGE]
    mechanisms = list(CATEGORY_MECHANISMS.get(env["category"], [])) + MECHANISM_EXTRA.get(key, [])
    return {
        "schema": ENV_SCHEMA,
        "id": key,
        "catalogue_id": f"N{index:02d}",
        "scale": {
            "m_per_unit_nominal": float(env["m_per_unit"]),
            "frame_m": [float(env["frame_m"][0]), float(env["frame_m"][1])],
        },
        "views": views,
        "coverage": {v: COVERAGE[v] for v in views},
        "board": board,
        "surface": {cls: surface_entry(env, cls, pbr_index, notes) for cls in offered},
        "backdrop": backdrop_for(env),
        "structure_bindings": bindings_for(key, structures),
        "frame_kit": kit,
        "props": props,
        "wear": wear_for(env, board),
        "lighting": lighting,
        "object_classes": object_classes_for(key, env["category"], objects),
        "mechanisms": mechanisms,
        "provenance": {"pbr": "asset_index", "models": []},
        "notes": f"{env['name']} ({env['category']}). Scaffolded from the natural-2500 "
        f"environment vocabulary; tone note {env['surface'].get('tone_note', '')!r}.",
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--vocab", type=Path, default=DEFAULT_VOCAB, help="vocabulary JSON")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="registry directory")
    parser.add_argument("--asset-index", type=Path, default=DEFAULT_INDEX, help="asset index")
    parser.add_argument("--objects", type=Path, default=DEFAULT_OBJECTS, help="object registry")
    parser.add_argument("--summary", type=Path, default=None, help="write a build summary here")
    parser.add_argument("--only", nargs="*", default=None, help="only these environment keys")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="rewrite descriptors that already exist (the eight pilots are hand-tuned: do not)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Scaffold every vocabulary environment that has no descriptor yet."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    vocab = load_json(args.vocab).get("environments") or []
    pbr_index, hdri_index = load_asset_index(args.asset_index)
    objects = load_objects(args.objects)
    structures = {k: v for k, v in objects.items() if v.get("kind") == "structure"}
    args.out.mkdir(parents=True, exist_ok=True)

    notes: list[str] = []
    dropped: list[str] = []
    written, skipped = [], []
    offers = {"D": [], "P": []}
    for index, env in enumerate(vocab, start=1):
        key = env["key"]
        if args.only and key not in args.only:
            continue
        path = args.out / f"{key}.json"
        if path.exists() and not args.overwrite:
            skipped.append(key)
            continue
        doc = build_environment(
            env, index, pbr_index, hdri_index, objects, structures, notes, dropped
        )
        path.write_text(json.dumps(doc, indent=1) + "\n")
        written.append(key)
        for cls in doc["surface"]:
            if cls in offers:
                offers[cls].append(key)

    summary = {
        "vocabulary": str(args.vocab),
        "written": written,
        "skipped_existing": skipped,
        "offers_d": sorted(offers["D"]),
        "offers_p": sorted(offers["P"]),
        "flat_fallbacks": notes,
        "props_dropped": dropped,
    }
    logger.info(
        "wrote %d, skipped %d existing; D offered by %d, P by %d; %d flat fallbacks, "
        "%d props dropped",
        len(written),
        len(skipped),
        len(offers["D"]),
        len(offers["P"]),
        len(notes),
        len(dropped),
    )
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
