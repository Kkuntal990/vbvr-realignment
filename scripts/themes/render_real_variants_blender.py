#!/usr/bin/env python3
"""Render answer-preserving, semantically natural VBVR variants in Blender.

Run through Blender, for example::

    blender -b --python scripts/themes/render_real_variants_blender.py -- \
      --input-root outputs/theme-smoke/review-v2 \
      --output-root outputs/theme-smoke/review-v3 \
      --assets-root assets/theme-real-v3/textures \
      --num-samples 20 --num-shards 1 --shard-index 0

The source metadata is authoritative.  The renderer never estimates paths from
pixels: grid paths, reflection paths, paint motion, refraction rays, and maze
solutions are reconstructed analytically from the stored latent state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

import bpy
import numpy as np
from mathutils import Vector

THEME_SCRIPT_DIR = Path(__file__).resolve().parent
if str(THEME_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(THEME_SCRIPT_DIR))

from natural_scene_spec import COMPILERS as SCENE_SPEC_COMPILERS  # noqa: E402
from natural_scene_spec import compile_scene_spec  # noqa: E402

FAMILY_VARIANTS: dict[str, tuple[str, ...]] = {
    # O-24 is the first side-view family and the first whose answer is a physical outcome.
    "O-24": (
        "wooden_dominoes",
        "slate_tiles",
        "book_row",
        "brick_row",
        "lego_bricks",
        "circuit_cards",
        "roof_tiles",
        "vinyl_records",
        "photo_frames",
        "chocolate_bars",
    ),
    # Recovered-state families: no generator, no shipped metadata; state parsed from the
    # abstract frames and verified against the generator's own marker.
    "G-161": ("stepping_stones", "dinner_plates", "timber_rounds"),
    "G-168": ("packing_crates", "paving_slabs", "garden_frames"),
    "G-169": ("timber_battens", "mooring_ropes", "scaffold_poles"),
    "G-217": ("cobble_line", "bollard_row", "seed_pots"),
    "G-147": ("egg_tray", "bottle_caps", "floor_tiles"),
    "G-12": (
        "car_park",
        "container_slots",
        "seed_tray",
        "solar_farm",
        "construction_yard",
        "vending_machine",
        "chocolate_box",
        "data_centre_floor",
        "allotment_plots",
        "market_stalls",
    ),
    "O-15": (
        "billiards_table",
        "air_hockey_table",
        "ice_rink",
        "squash_court",
        "bumper_car_arena",
        "bowling_lane",
        "drained_lido",
        "pcb_shield_can",
        "carrom_board",
        "baking_tray",
    ),
    "O-17": (
        "filter_lightbox",
        "stained_glass",
        "lighting_gels",
        "ink_rollers",
        "petri_dish",
        "candy_wrappers",
        "watercolour_paper",
        "tie_dye_fabric",
        "overhead_projector",
        "lego_plates",
    ),
    "O-18": (
        "fog_tank",
        "pool_surface",
        "projector_block",
        "optical_bench",
        "aquarium_tank",
        "gelatin_block",
        "oil_layer",
        "gemstone_table",
        "window_pane",
        "car_windscreen",
    ),
    "O-39": (
        "corn_maze",
        "container_yard",
        "warehouse_aisles",
        "hedge_maze",
        "hay_bale_maze",
        "snow_paths",
        "library_stacks",
        "cattle_pens",
        "lego_maze",
        "aquarium_maze",
    ),
    # The three families below come from bench metadata rather than a cached generator;
    # see the "Annotation families" section for why that route exists at all.
    "G-167": (
        "garden_bed",
        "paddock_fence",
        "chalk_pitch",
        "workshop_ply",
        "warehouse_tape",
        "gravel_kerb",
        "snow_trail",
    ),
    "G-218": (
        "timber_truss",
        "rope_triangle",
        "steel_frame",
        "hedge_triangle",
        "tape_triangle",
        "chalk_pitch",
        "workshop_ply",
    ),
    "O-65": (
        "snow_field",
        "ceramic_tray",
        "grey_felt",
        "paper_sheet",
        "concrete_floor",
        "terrazzo_tray",
        "steel_bench",
        "ice_sheet",
    ),
}

# ---------------------------------------------------------------------------
# PHYSICAL AFFORDANCES.
#
# A natural staging is not free to be any real scene that looks right; it has to be a scene
# in which the family's dynamics COULD ACTUALLY HAPPEN.  This was learned by shipping a
# counter-example: `lego_arena` staged O-15's elastically rebounding ball on a LEGO
# baseplate, and a studded plate permits neither straight-line travel nor specular rebound.
# The render was pretty and the scene contradicted the trajectory drawn on it -- a defect no
# amount of realism work fixes, and one that no gate in this file could see, because every
# existing check asks whether the ANSWER survived, not whether the WORLD makes sense.
#
# Each family declares what its dynamics need of the staging; each variant declares what it
# provides.  tests/test_variant_tables.py refuses any variant that does not cover its
# family's requirements, so the next `lego_arena` fails offline instead of on the page.
FAMILY_REQUIRES: dict[str, frozenset[str]] = {
    # A ball or puck travels in straight lines and reflects specularly off four walls.
    "O-15": frozenset({"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}),
    # Thin rigid bodies stand unsupported and topple into one another.
    "O-24": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    # An agent traverses corridors of constant width between impassable walls.
    "O-39": frozenset({"traversable_corridor", "impassable_wall"}),
    # Two coloured media overlap and their transmittances multiply.
    "O-17": frozenset({"overlapping_colourant"}),
    # A beam crosses a flat interface into a medium of different refractive index.
    "O-18": frozenset({"refracting_medium", "flat_interface"}),
}

# What each variant's real-world domain actually provides.  The justification is the point:
# a variant earns its entry by naming the real thing that does the work, not by asserting a
# capability.
VARIANT_PROVIDES: dict[str, frozenset[str]] = {
    # -- O-15. Every one is an enclosure that hosts a rebounding object NATIVELY: the walls
    # exist for their own reasons and the surface is one a ball genuinely runs across.
    "billiards_table": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "air_hockey_table": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "ice_rink": frozenset({"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}),
    "squash_court": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "bumper_car_arena": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    # Bumper bowling, explicitly: a bare lane has GUTTERS, which absorb rather than rebound.
    "bowling_lane": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "drained_lido": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "pcb_shield_can": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "carrom_board": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    "baking_tray": frozenset(
        {"smooth_level_surface", "rigid_rebounding_wall", "free_rolling_body"}
    ),
    # -- O-24. Thin rigid objects people genuinely stand in rows and topple.
    "wooden_dominoes": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "slate_tiles": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "book_row": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "brick_row": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "lego_bricks": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "circuit_cards": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "roof_tiles": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "vinyl_records": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "photo_frames": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    "chocolate_bars": frozenset({"firm_level_surface", "free_standing_rigid_body"}),
    # -- O-39. Corridors something actually walks, drives, swims or is herded along.
    "corn_maze": frozenset({"traversable_corridor", "impassable_wall"}),
    "container_yard": frozenset({"traversable_corridor", "impassable_wall"}),
    "warehouse_aisles": frozenset({"traversable_corridor", "impassable_wall"}),
    "hedge_maze": frozenset({"traversable_corridor", "impassable_wall"}),
    "hay_bale_maze": frozenset({"traversable_corridor", "impassable_wall"}),
    "snow_paths": frozenset({"traversable_corridor", "impassable_wall"}),
    "library_stacks": frozenset({"traversable_corridor", "impassable_wall"}),
    "cattle_pens": frozenset({"traversable_corridor", "impassable_wall"}),
    "lego_maze": frozenset({"traversable_corridor", "impassable_wall"}),
    "aquarium_maze": frozenset({"traversable_corridor", "impassable_wall"}),
    # -- O-17. Two colourants that physically overlap and multiply.
    "filter_lightbox": frozenset({"overlapping_colourant"}),
    "stained_glass": frozenset({"overlapping_colourant"}),
    "lighting_gels": frozenset({"overlapping_colourant"}),
    "ink_rollers": frozenset({"overlapping_colourant"}),
    "petri_dish": frozenset({"overlapping_colourant"}),
    "candy_wrappers": frozenset({"overlapping_colourant"}),
    "watercolour_paper": frozenset({"overlapping_colourant"}),
    "tie_dye_fabric": frozenset({"overlapping_colourant"}),
    "overhead_projector": frozenset({"overlapping_colourant"}),
    "lego_plates": frozenset({"overlapping_colourant"}),
    # -- O-18. A medium with a real refractive index behind a flat face.
    "fog_tank": frozenset({"refracting_medium", "flat_interface"}),
    "pool_surface": frozenset({"refracting_medium", "flat_interface"}),
    "projector_block": frozenset({"refracting_medium", "flat_interface"}),
    "optical_bench": frozenset({"refracting_medium", "flat_interface"}),
    "aquarium_tank": frozenset({"refracting_medium", "flat_interface"}),
    "gelatin_block": frozenset({"refracting_medium", "flat_interface"}),
    "oil_layer": frozenset({"refracting_medium", "flat_interface"}),
    "gemstone_table": frozenset({"refracting_medium", "flat_interface"}),
    "window_pane": frozenset({"refracting_medium", "flat_interface"}),
    "car_windscreen": frozenset({"refracting_medium", "flat_interface"}),
}

# Withdrawn from the shipping set because the staging contradicts the physics, or because
# the domain does not host the dynamics at the scale drawn.  Their staging code and table
# entries are kept so the decision stays reviewable and reversible; only FAMILY_VARIANTS
# stops listing them, so nothing renders them.
RETIRED_VARIANTS: dict[str, str] = {
    "lego_arena": (
        "O-15 needs straight-line travel and specular rebound. A studded baseplate permits "
        "neither: the studs deflect a rolling ball at every pitch and absorb the rebound."
    ),
    "pinball_playfield": (
        "A real playfield is INCLINED and the ball accelerates down it. Staged flat, the "
        "domain contradicts itself; staged inclined, the trajectory is no longer the "
        "family's straight-line reflection."
    ),
    "robot_vacuum": (
        "A vacuum is self-propelled and turns under firmware. Its wall behaviour is a "
        "control policy, not an elastic collision, and real units do not reflect specularly."
    ),
    "foosball_pitch": (
        "A billiards_table in another colourway -- felt plane, four rails, a ball. Four "
        "correlated samples, not four domains."
    ),
    "parcel_sorter": (
        "A parcel on a driven roller bed is carried, not launched, and guide walls deflect "
        "it along the bed rather than rebounding it."
    ),
    "factory_floor": (
        "A tote on concrete has far too much friction to run a multi-bounce trajectory, and "
        "a moulded crate does not rebound elastically off a guide."
    ),
    "microscope_slide": (
        "Near-duplicate of petri_dish -- stained specimens under glass on a lit stage. "
        "Physically sound, dropped only to keep the set at ten distinct domains."
    ),
    "circuit_board": (
        "O-39 needs a corridor an agent traverses. A PCB trace carries a signal, not a "
        "vehicle; nothing navigates a board at the scale the grid is drawn at."
    ),
    "refinery_pipes": (
        "The gaps between pipes in a rack are not a navigable plan grid. Real refinery "
        "walkways exist, but they are not what this staging renders."
    ),
}


VARIANT_LABELS = {
    "wooden_dominoes": "Wooden dominoes",
    "slate_tiles": "Slate tiles",
    "book_row": "Row of books",
    "brick_row": "Standing bricks",
    "stepping_stones": "Stepping stones",
    "dinner_plates": "Dinner plates",
    "timber_rounds": "Timber rounds",
    "packing_crates": "Packing crates",
    "paving_slabs": "Paving slabs",
    "garden_frames": "Garden frames",
    "timber_battens": "Crossed timber battens",
    "mooring_ropes": "Mooring ropes",
    "scaffold_poles": "Scaffold poles",
    "cobble_line": "Line of cobbles",
    "bollard_row": "Row of bollards",
    "seed_pots": "Row of seed pots",
    "egg_tray": "Egg tray",
    "bottle_caps": "Bottle caps",
    "floor_tiles": "Floor tiles",
    # G-167 / G-218 -- polygon and triangle outlines staged as physical borders.
    "garden_bed": "Raised garden bed",
    "paddock_fence": "Paddock fence",
    "chalk_pitch": "Chalked pitch",
    "workshop_ply": "Plywood offcut",
    "warehouse_tape": "Warehouse floor tape",
    "gravel_kerb": "Gravel kerb",
    "snow_trail": "Trodden snow border",
    "timber_truss": "Timber truss",
    "rope_triangle": "Rope on gravel",
    "steel_frame": "Steel angle frame",
    "hedge_triangle": "Hedge border",
    "tape_triangle": "Studio floor tape",
    # O-65 -- animal figures on a deliberately desaturated ground.
    "snow_field": "Snow field",
    "ceramic_tray": "Glazed ceramic tray",
    "grey_felt": "Grey felt board",
    "paper_sheet": "Paper sheet",
    "concrete_floor": "Concrete floor",
    "terrazzo_tray": "Terrazzo tray",
    "steel_bench": "Steel bench",
    "ice_sheet": "Ice sheet",
    "car_park": "Car park",
    "container_slots": "Container terminal",
    "seed_tray": "Seed propagation tray",
    "solar_farm": "Solar farm",
    "construction_yard": "Construction yard",
    "vending_machine": "Vending machine",
    "chocolate_box": "Chocolate box",
    "data_centre_floor": "Data-centre floor",
    "allotment_plots": "Allotment plots",
    "market_stalls": "Market stalls",
    # LEGO / aquarium / factory -- the domains added on the rendering-route branch.
    "lego_bricks": "LEGO brick run",
    "roof_tiles": "Clay roof tiles on edge",
    "vinyl_records": "Sleeved LPs in a crate",
    "photo_frames": "Row of picture frames",
    "chocolate_bars": "Wrapped chocolate bars",
    "drained_lido": "Drained lido, drone nadir",
    "pcb_shield_can": "Reflow bead in an EMI fence",
    "carrom_board": "Carrom board",
    "baking_tray": "Marble in a sheet pan",
    "circuit_cards": "Circuit boards in a rack",
    "lego_maze": "LEGO baseplate maze",
    "aquarium_maze": "Planted aquarium maze",
    "lego_plates": "Translucent LEGO plates",
    "lego_arena": "LEGO brick arena",
    "billiards_table": "Billiards table",
    "pinball_playfield": "Pinball playfield",
    "robot_vacuum": "Robot vacuum",
    "bowling_lane": "Bumper bowling",
    "air_hockey_table": "Air-hockey table",
    "squash_court": "Squash court",
    "ice_rink": "Ice rink",
    "foosball_pitch": "Foosball pitch",
    "bumper_car_arena": "Bumper-car arena",
    "parcel_sorter": "Parcel sorter",
    "factory_floor": "Factory floor",
    "filter_lightbox": "Filter discs on a lightbox",
    "stained_glass": "Stained-glass roundels",
    "lighting_gels": "Theatre lighting gels",
    "ink_rollers": "Ink rollers",
    "petri_dish": "Dye in a petri dish",
    "microscope_slide": "Microscope slide",
    "candy_wrappers": "Sweet wrappers",
    "watercolour_paper": "Watercolour paper",
    "tie_dye_fabric": "Tie-dyed cotton",
    "overhead_projector": "Overhead projector",
    "fog_tank": "Laser in a fog tank",
    "pool_surface": "Pool surface at night",
    "projector_block": "Projector through glass",
    "optical_bench": "Optical bench with haze",
    "aquarium_tank": "Aquarium tank",
    "gelatin_block": "Gelatin block",
    "oil_layer": "Oil layer",
    "gemstone_table": "Gemstone table",
    "window_pane": "Window pane",
    "car_windscreen": "Car windscreen",
    "corn_maze": "Corn maze",
    "container_yard": "Shipping-container yard",
    "warehouse_aisles": "Warehouse aisles",
    "hedge_maze": "Hedge maze",
    "hay_bale_maze": "Hay-bale maze",
    "snow_paths": "Cleared snow paths",
    "library_stacks": "Library stacks",
    "circuit_board": "Circuit board",
    "refinery_pipes": "Refinery pipe racks",
    "cattle_pens": "Cattle pens",
}

HDRI_FOR_VARIANT = {
    "wooden_dominoes": "art_studio_2k.hdr",
    "slate_tiles": "overcast_industrial_courtyard_2k.hdr",
    "book_row": "lythwood_lounge_2k.hdr",
    "brick_row": "construction_yard_2k.hdr",
    "stepping_stones": "alps_field_2k.hdr",
    "dinner_plates": "art_studio_2k.hdr",
    "timber_rounds": "farmland_overcast_2k.hdr",
    "packing_crates": "empty_warehouse_01_2k.hdr",
    "paving_slabs": "construction_yard_2k.hdr",
    "garden_frames": "glasshouse_interior_2k.hdr",
    "timber_battens": "gear_store_2k.hdr",
    "mooring_ropes": "docklands_01_2k.hdr",
    "scaffold_poles": "overcast_industrial_courtyard_2k.hdr",
    "cobble_line": "farmland_overcast_2k.hdr",
    "bollard_row": "parking_garage_2k.hdr",
    "seed_pots": "glasshouse_interior_2k.hdr",
    "egg_tray": "hospital_room_2_2k.hdr",
    "bottle_caps": "art_studio_2k.hdr",
    "floor_tiles": "storeroom_2k.hdr",
    "garden_bed": "alps_field_2k.hdr",
    "paddock_fence": "farmland_overcast_2k.hdr",
    "chalk_pitch": "farmland_overcast_2k.hdr",
    "workshop_ply": "art_studio_2k.hdr",
    "warehouse_tape": "empty_warehouse_01_2k.hdr",
    "gravel_kerb": "construction_yard_2k.hdr",
    "snow_trail": "passendorf_snow_2k.hdr",
    "timber_truss": "gear_store_2k.hdr",
    "rope_triangle": "docklands_01_2k.hdr",
    "steel_frame": "overcast_industrial_courtyard_2k.hdr",
    "hedge_triangle": "eilenriede_labyrinth_2k.hdr",
    "tape_triangle": "theater_01_2k.hdr",
    "snow_field": "passendorf_snow_2k.hdr",
    "ceramic_tray": "hospital_room_2_2k.hdr",
    "grey_felt": "school_hall_2k.hdr",
    "paper_sheet": "art_studio_2k.hdr",
    "concrete_floor": "empty_warehouse_01_2k.hdr",
    "terrazzo_tray": "storeroom_2k.hdr",
    "steel_bench": "vintage_measuring_lab_2k.hdr",
    "ice_sheet": "passendorf_snow_2k.hdr",
    "car_park": "parking_garage_2k.hdr",
    "container_slots": "docklands_01_2k.hdr",
    "seed_tray": "glasshouse_interior_2k.hdr",
    "solar_farm": "alps_field_2k.hdr",
    "construction_yard": "construction_yard_2k.hdr",
    "vending_machine": "gear_store_2k.hdr",
    "chocolate_box": "art_studio_2k.hdr",
    "data_centre_floor": "storeroom_2k.hdr",
    "allotment_plots": "alps_field_2k.hdr",
    "market_stalls": "leadenhall_market_2k.hdr",
    "lego_bricks": "lythwood_lounge_2k.hdr",
    "roof_tiles": "construction_yard_2k.hdr",
    "vinyl_records": "lythwood_lounge_2k.hdr",
    "photo_frames": "lythwood_lounge_2k.hdr",
    "chocolate_bars": "storeroom_2k.hdr",
    "drained_lido": "alps_field_2k.hdr",
    "pcb_shield_can": "vintage_measuring_lab_2k.hdr",
    "carrom_board": "art_studio_2k.hdr",
    "baking_tray": "hospital_room_2_2k.hdr",
    "circuit_cards": "vintage_measuring_lab_2k.hdr",
    "lego_maze": "lythwood_lounge_2k.hdr",
    "aquarium_maze": "art_studio_2k.hdr",
    "lego_plates": "art_studio_2k.hdr",
    "lego_arena": "lythwood_lounge_2k.hdr",
    "billiards_table": "billiard_hall_2k.hdr",
    "pinball_playfield": "abandoned_games_room_02_2k.hdr",
    "robot_vacuum": "lythwood_lounge_2k.hdr",
    "bowling_lane": "abandoned_games_room_02_2k.hdr",
    "air_hockey_table": "billiard_hall_2k.hdr",
    "squash_court": "squash_court_2k.hdr",
    "ice_rink": "school_hall_2k.hdr",
    "foosball_pitch": "abandoned_games_room_02_2k.hdr",
    "bumper_car_arena": "circus_arena_2k.hdr",
    "parcel_sorter": "empty_warehouse_01_2k.hdr",
    "factory_floor": "overcast_industrial_courtyard_2k.hdr",
    "filter_lightbox": "vintage_measuring_lab_2k.hdr",
    "stained_glass": "art_studio_2k.hdr",
    "lighting_gels": "theater_01_2k.hdr",
    "ink_rollers": "art_studio_2k.hdr",
    "petri_dish": "vintage_measuring_lab_2k.hdr",
    "microscope_slide": "vintage_measuring_lab_2k.hdr",
    "candy_wrappers": "art_studio_2k.hdr",
    "watercolour_paper": "art_studio_2k.hdr",
    "tie_dye_fabric": "glasshouse_interior_2k.hdr",
    "overhead_projector": "school_hall_2k.hdr",
    "fog_tank": "vintage_measuring_lab_2k.hdr",
    "pool_surface": "dikhololo_night_2k.hdr",
    "projector_block": "art_studio_2k.hdr",
    "optical_bench": "vintage_measuring_lab_2k.hdr",
    "aquarium_tank": "lythwood_lounge_2k.hdr",
    "gelatin_block": "vintage_measuring_lab_2k.hdr",
    "oil_layer": "vintage_measuring_lab_2k.hdr",
    "gemstone_table": "art_studio_2k.hdr",
    "window_pane": "lythwood_lounge_2k.hdr",
    "car_windscreen": "parking_garage_2k.hdr",
    "corn_maze": "farmland_overcast_2k.hdr",
    "container_yard": "docklands_01_2k.hdr",
    "warehouse_aisles": "empty_warehouse_01_2k.hdr",
    "hedge_maze": "eilenriede_labyrinth_2k.hdr",
    "hay_bale_maze": "farmland_overcast_2k.hdr",
    "snow_paths": "passendorf_snow_2k.hdr",
    "library_stacks": "school_hall_2k.hdr",
    "circuit_board": "vintage_measuring_lab_2k.hdr",
    "refinery_pipes": "overcast_industrial_courtyard_2k.hdr",
    "cattle_pens": "farmland_overcast_2k.hdr",
}

# Per-variant environment-strength calibration, measured, not guessed.  Captured HDRIs
# differ enormously in absolute intensity, so one global strength blows out light scenes
# while leaving dark ones correct.  Only variants that landed outside a sane mean-luminance
# band [70, 200] are corrected; the rest keep 1.0 so their tonality is preserved.
HDRI_STRENGTH_FOR_VARIANT = {
    "hedge_maze": 0.40,
    "corn_maze": 0.85,
    "hay_bale_maze": 0.80,
    "container_yard": 0.90,
    "solar_farm": 0.55,
    "seed_tray": 0.70,
    "pool_surface": 2.20,
    "library_stacks": 3.10,
    "ink_rollers": 0.75,
    "filter_lightbox": 0.30,
    "stained_glass": 0.34,
    "lighting_gels": 0.26,
    "petri_dish": 0.34,
    "microscope_slide": 0.30,
    "candy_wrappers": 0.36,
    "overhead_projector": 0.30,
    "watercolour_paper": 0.62,
    "tie_dye_fabric": 0.60,
}

# Families whose ANSWER is a colour.  AgX deliberately desaturates and hue-shifts toward
# white at high intensity, so a colour-thresholding evaluator reads a different colour
# than the pigment's albedo.  These render through a neutral transform at 16-bit instead.
COLOUR_ANSWER_FAMILIES = {"O-17"}

TEXTURE_FOR_VARIANT = {
    "wooden_dominoes": "cork_tray.png",
    "slate_tiles": "warehouse_concrete.png",
    "book_row": "cork_tray.png",
    "brick_row": "garden_stone.png",
    "stepping_stones": "orchard_ground.png",
    "dinner_plates": "press_proof_paper.png",
    "timber_rounds": "orchard_ground.png",
    "packing_crates": "warehouse_concrete.png",
    "paving_slabs": "garden_stone.png",
    "garden_frames": "orchard_ground.png",
    "timber_battens": "warehouse_concrete.png",
    "mooring_ropes": "cork_tray.png",
    "scaffold_poles": "city_asphalt.png",
    "cobble_line": "garden_stone.png",
    "bollard_row": "city_asphalt.png",
    "seed_pots": "cork_tray.png",
    "egg_tray": "press_proof_paper.png",
    "bottle_caps": "cork_tray.png",
    "floor_tiles": "grocery_terrazzo.png",
    "garden_bed": "orchard_ground.png",
    "paddock_fence": "orchard_ground.png",
    "chalk_pitch": "orchard_ground.png",
    "workshop_ply": "cork_tray.png",
    "warehouse_tape": "warehouse_concrete.png",
    "gravel_kerb": "garden_stone.png",
    "snow_trail": "press_proof_paper.png",
    "timber_truss": "warehouse_concrete.png",
    "rope_triangle": "garden_stone.png",
    "steel_frame": "warehouse_concrete.png",
    "hedge_triangle": "orchard_ground.png",
    "tape_triangle": "warehouse_concrete.png",
    "snow_field": "press_proof_paper.png",
    "ceramic_tray": "press_proof_paper.png",
    "grey_felt": "warehouse_concrete.png",
    "paper_sheet": "press_proof_paper.png",
    "concrete_floor": "warehouse_concrete.png",
    "terrazzo_tray": "grocery_terrazzo.png",
    "steel_bench": "lab_brushed_aluminum.png",
    "ice_sheet": "press_proof_paper.png",
    "car_park": "city_asphalt.png",
    "container_slots": "city_asphalt.png",
    "seed_tray": "orchard_ground.png",
    "solar_farm": "orchard_ground.png",
    "construction_yard": "warehouse_concrete.png",
    "vending_machine": "lab_brushed_aluminum.png",
    "chocolate_box": "cork_tray.png",
    "data_centre_floor": "lab_brushed_aluminum.png",
    "allotment_plots": "orchard_ground.png",
    "market_stalls": "garden_stone.png",
    "billiards_table": "billiard_felt.png",
    "pinball_playfield": "air_hockey_surface.png",
    "robot_vacuum": "grocery_terrazzo.png",
    "lego_bricks": "cork_tray.png",
    "roof_tiles": "orchard_ground.png",
    "vinyl_records": "cork_tray.png",
    "photo_frames": "cork_tray.png",
    "chocolate_bars": "archival_card.png",
    "drained_lido": "water_lab_mat.png",
    "pcb_shield_can": "water_lab_mat.png",
    "carrom_board": "cork_tray.png",
    "baking_tray": "water_lab_mat.png",
    "circuit_cards": "water_lab_mat.png",
    "lego_maze": "cork_tray.png",
    "aquarium_maze": "orchard_ground.png",
    "lego_plates": "archival_card.png",
    "lego_arena": "cork_tray.png",
    "bowling_lane": "cork_tray.png",
    "air_hockey_table": "air_hockey_surface.png",
    "squash_court": "cork_tray.png",
    "ice_rink": "water_lab_mat.png",
    "foosball_pitch": "billiard_felt.png",
    "bumper_car_arena": "lab_brushed_aluminum.png",
    "parcel_sorter": "warehouse_concrete.png",
    "factory_floor": "warehouse_concrete.png",
    "filter_lightbox": "archival_card.png",
    "stained_glass": "archival_card.png",
    "lighting_gels": "lab_brushed_aluminum.png",
    "ink_rollers": "press_proof_paper.png",
    "petri_dish": "archival_card.png",
    "microscope_slide": "lab_brushed_aluminum.png",
    "candy_wrappers": "archival_card.png",
    "watercolour_paper": "press_proof_paper.png",
    "tie_dye_fabric": "archival_card.png",
    "overhead_projector": "lab_brushed_aluminum.png",
    "fog_tank": "optical_bench_black.png",
    "pool_surface": "water_lab_mat.png",
    "projector_block": "artist_palette.png",
    "optical_bench": "optical_bench_black.png",
    "aquarium_tank": "water_lab_mat.png",
    "gelatin_block": "lab_brushed_aluminum.png",
    "oil_layer": "optical_bench_black.png",
    "gemstone_table": "archival_card.png",
    "window_pane": "cork_tray.png",
    "car_windscreen": "warehouse_concrete.png",
    "corn_maze": "orchard_ground.png",
    "container_yard": "city_asphalt.png",
    "warehouse_aisles": "warehouse_concrete.png",
    "hedge_maze": "garden_stone.png",
    "hay_bale_maze": "orchard_ground.png",
    "snow_paths": "garden_stone.png",
    "library_stacks": "cork_tray.png",
    "circuit_board": "optical_bench_black.png",
    "refinery_pipes": "warehouse_concrete.png",
    "cattle_pens": "orchard_ground.png",
}

# The scanned PBR set that stands in for each variant's dominant surface.
#
# The second field is TILE SIZE IN WORLD UNITS -- how much of the scene one repeat of the
# material photograph covers -- not a UV repeat count.  A repeat count is only correct for
# the object size it was tuned on, so the number that put billiard felt at life size on a
# 10-unit table turned a 44-unit warehouse floor into boulders.  Tile size is a property of
# the material, so every surface shares one table and each call site divides by its own span.
# Fields: (candidate PBR folders, tile size in world units, tint, roughness boost).
SURFACE_FOR_VARIANT: dict[
    str, tuple[tuple[str, ...], float, tuple[int, int, int] | None, float]
] = {
    "car_park": (("Asphalt014",), 1.10, (122, 122, 126), 1.0),
    "wooden_dominoes": (("Wood048", "Planks012"), 2.20, (196, 168, 126), 0.55),
    "slate_tiles": (("Concrete034", "Concrete033"), 2.20, (150, 150, 154), 0.60),
    "book_row": (("Wood048", "Planks012"), 1.80, (146, 116, 84), 0.70),
    "brick_row": (("Gravel022",), 0.55, (162, 154, 144), 1.0),
    "stepping_stones": (("Grass001", "Grass004"), 1.10, (94, 122, 74), 1.0),
    "dinner_plates": (("Fabric034",), 1.20, (196, 192, 184), 1.0),
    "timber_rounds": (("Ground054", "Ground037"), 0.80, (136, 108, 78), 1.0),
    "packing_crates": (("Concrete034", "Concrete033"), 2.20, (154, 156, 160), 0.55),
    "paving_slabs": (("Gravel022",), 0.55, (160, 152, 142), 1.0),
    "garden_frames": (("Ground037", "Ground054"), 0.70, (120, 92, 66), 1.0),
    "timber_battens": (("Concrete033", "Concrete034"), 2.20, (150, 148, 146), 0.60),
    "mooring_ropes": (("Planks012", "Wood048"), 1.60, (140, 116, 86), 0.80),
    "scaffold_poles": (("Asphalt014",), 1.10, (116, 116, 120), 1.0),
    "cobble_line": (("Gravel022", "Ground054"), 0.60, (170, 160, 144), 1.0),
    "bollard_row": (("Asphalt014",), 1.10, (110, 110, 114), 1.0),
    "seed_pots": (("Wood048", "Planks012"), 1.60, (152, 122, 88), 0.85),
    "egg_tray": (("Marble012",), 2.60, (232, 232, 230), 0.32),
    "bottle_caps": (("Wood067", "Wood048"), 2.20, (178, 148, 106), 0.55),
    "floor_tiles": (("Concrete034",), 2.00, (150, 152, 156), 0.55),
    "garden_bed": (("Ground054", "Ground037"), 0.80, (138, 110, 80), 1.0),
    "paddock_fence": (("Grass001", "Grass004"), 1.10, (92, 120, 72), 1.0),
    "chalk_pitch": (("Grass004", "Grass001"), 1.20, (86, 124, 74), 1.0),
    "workshop_ply": (("Wood067", "Wood048"), 2.20, (176, 146, 104), 0.55),
    "warehouse_tape": (("Concrete034", "Concrete033"), 2.20, (152, 154, 158), 0.55),
    "gravel_kerb": (("Gravel022",), 0.55, (162, 154, 144), 1.0),
    "snow_trail": (("Snow011",), 1.60, (238, 242, 248), 0.75),
    "timber_truss": (("Concrete033", "Concrete034"), 2.20, (158, 156, 152), 0.60),
    "rope_triangle": (("Gravel022", "Ground054"), 0.60, (176, 164, 140), 1.0),
    "steel_frame": (("Concrete034",), 2.00, (146, 148, 152), 0.55),
    "hedge_triangle": (("Grass001", "Grass004"), 1.10, (96, 124, 76), 1.0),
    "tape_triangle": (("Concrete033",), 2.40, (92, 92, 96), 0.65),
    "snow_field": (("Snow011",), 1.60, (240, 244, 250), 0.72),
    "ceramic_tray": (("Marble012",), 2.60, (238, 238, 236), 0.30),
    "grey_felt": (("Fabric034",), 1.20, (166, 168, 172), 1.0),
    "paper_sheet": (("Paper001",), 1.40, (242, 240, 236), 0.85),
    "concrete_floor": (("Concrete034", "Concrete033"), 2.20, (168, 170, 174), 0.55),
    "terrazzo_tray": (("Terrazzo004",), 2.00, (226, 226, 224), 0.35),
    "steel_bench": (("Metal032",), 1.40, (188, 192, 196), 0.45),
    "ice_sheet": (("Ice003",), 3.00, (234, 242, 248), 0.22),
    "container_slots": (("Asphalt014",), 1.10, (140, 138, 138), 1.0),
    "seed_tray": (("Ground037",), 0.35, (120, 92, 66), 1.0),
    "solar_farm": (("Ground054", "Ground037"), 0.90, (146, 136, 108), 1.0),
    "construction_yard": (("Gravel022",), 0.55, (170, 160, 148), 1.0),
    "vending_machine": (("Metal032",), 1.20, (168, 172, 178), 0.60),
    "chocolate_box": (("Leather011", "Fabric034"), 1.10, (86, 62, 44), 0.95),
    "data_centre_floor": (("Concrete034",), 1.00, (150, 154, 160), 0.50),
    "allotment_plots": (("Ground054", "Ground037"), 0.80, (140, 112, 82), 1.0),
    "market_stalls": (("PavingStones037", "Gravel022"), 0.85, (168, 162, 152), 1.0),
    # The LEGO grounds are baseplates, so their "surface" is smooth moulded ABS: a low
    # roughness boost and a plastic base map, never a scanned stone or fabric.
    "lego_bricks": (("Plastic010",), 2.40, (198, 202, 206), 0.30),
    "roof_tiles": (("Gravel022",), 0.55, (168, 158, 146), 1.0),
    "vinyl_records": (("Wood048", "Planks012"), 1.80, (150, 120, 88), 0.72),
    "photo_frames": (("Wood048", "Planks012"), 2.00, (182, 150, 108), 0.55),
    "chocolate_bars": (("Marble012",), 2.60, (228, 228, 226), 0.32),
    # MEASURED, after the first render came out as a giant black-and-cream chequerboard.
    # Tiles074 is a chequer tile: mean V 86.0, sd 67.7, and 48.3% of its colour map darker
    # than V=60. `tint` MULTIPLIES, so tinting that toward pale leaves the black squares
    # black -- the identical failure to Fabric054, which this file already documents by
    # name. Tiles101 measures mean V 222.6 with 0.0% dark: an actually pale tile.
    # The 1.60 tile size was also wrong by roughly four times; a pool tile is small, and at
    # 1.60 world units each square filled a third of the frame.
    "drained_lido": (("Concrete034",), 1.10, (212, 220, 216), 0.44),
    "pcb_shield_can": (("Plastic010",), 3.20, (36, 92, 62), 0.30),
    "carrom_board": (("Wood048", "Planks012"), 1.40, (216, 182, 126), 0.30),
    "baking_tray": (("Metal032",), 1.20, (176, 178, 182), 0.42),
    "circuit_cards": (("Metal032",), 1.40, (150, 154, 160), 0.45),
    "lego_maze": (("Plastic010",), 2.40, (108, 152, 96), 0.30),
    "aquarium_maze": (("Gravel022",), 0.42, (168, 158, 140), 0.95),
    "lego_plates": (("Plastic010",), 2.40, (216, 218, 222), 0.28),
    "lego_arena": (("Plastic010",), 2.40, (120, 158, 104), 0.30),
    "billiards_table": (("Fabric034",), 1.15, (74, 132, 96), 1.05),
    "pinball_playfield": (("Plastic010",), 2.40, (198, 192, 182), 0.40),
    "robot_vacuum": (("Wood048",), 1.40, (150, 118, 84), 0.85),
    "bowling_lane": (("Wood048",), 2.00, (196, 156, 100), 0.35),
    "air_hockey_table": (("Plastic010",), 1.60, (72, 104, 146), 0.40),
    "squash_court": (("Wood067", "Wood048"), 2.20, (200, 168, 118), 0.45),
    "ice_rink": (("Marble012",), 4.20, (246, 250, 254), 0.18),
    "foosball_pitch": (("Fabric034",), 1.10, (58, 126, 84), 1.0),
    "bumper_car_arena": (("Metal046B", "Metal032"), 1.40, (128, 132, 140), 0.55),
    "parcel_sorter": (("Metal032",), 1.30, (108, 112, 118), 0.60),
    "factory_floor": (("Concrete033", "Concrete034"), 2.20, None, 0.0),
    "filter_lightbox": (("Metal032",), 1.60, (196, 200, 206), 0.65),
    "stained_glass": (("Metal032",), 1.20, (96, 100, 106), 0.85),
    "lighting_gels": (("Metal032",), 1.60, (104, 108, 114), 0.75),
    "ink_rollers": (("Metal032",), 1.80, (128, 132, 138), 0.80),
    "petri_dish": (("Marble012",), 2.40, (222, 222, 222), 0.90),
    "microscope_slide": (("Metal032",), 1.40, (78, 80, 86), 0.70),
    "candy_wrappers": (("Marble012",), 2.40, (228, 226, 224), 0.85),
    "watercolour_paper": (("Wood048",), 1.40, (156, 126, 92), 0.90),
    "tie_dye_fabric": (("Wood048",), 1.60, (138, 110, 80), 0.90),
    "overhead_projector": (("Metal032",), 1.50, (120, 124, 130), 0.70),
    "fog_tank": (("Metal032",), 1.60, (54, 56, 60), 0.80),
    "pool_surface": (("Tiles101", "Tiles074"), 0.60, (168, 196, 210), 0.70),
    "projector_block": (("Wood048",), 1.60, (128, 104, 76), 0.90),
    "optical_bench": (("Metal032",), 1.60, (58, 60, 64), 0.80),
    "aquarium_tank": (("Wood048",), 1.60, (150, 118, 84), 0.90),
    "gelatin_block": (("Metal032",), 1.50, (176, 180, 186), 0.60),
    "oil_layer": (("Metal032",), 1.50, (52, 54, 58), 0.80),
    "gemstone_table": (("Fabric016", "Fabric034"), 1.20, (52, 48, 62), 1.0),
    "window_pane": (("Wood048",), 1.60, (146, 116, 84), 0.90),
    "car_windscreen": (("Concrete034",), 1.30, (128, 128, 132), 0.90),
    "corn_maze": (("Ground037",), 0.80, (142, 108, 74), 1.0),
    "container_yard": (("Asphalt014",), 1.10, (140, 138, 138), 1.0),
    "warehouse_aisles": (("Concrete034",), 1.30, (182, 180, 176), 1.0),
    "hedge_maze": (("Gravel022",), 0.45, (176, 170, 158), 1.0),
    "hay_bale_maze": (("Ground054", "Ground037"), 0.85, (168, 148, 108), 1.0),
    "snow_paths": (("Snow011",), 0.90, (226, 232, 240), 0.85),
    "library_stacks": (("Carpet013",), 0.90, (168, 146, 124), 1.0),
    "circuit_board": (("Metal032",), 1.20, (26, 78, 52), 0.55),
    "refinery_pipes": (("Concrete034",), 1.30, (156, 156, 152), 1.0),
    "cattle_pens": (("Ground037",), 0.70, (128, 108, 82), 1.0),
}

# Visible half-width of the frame, per family, in world units.  Only used by the
# perspective path; the ortho path frames through ortho_scale to match the abstract twin.
FAMILY_HALF_WIDTH = {
    "O-24": 5.30,
    "G-161": 5.70,
    "G-168": 5.70,
    "G-169": 5.70,
    "G-217": 5.70,
    "G-147": 5.70,
    "G-167": 5.70,
    "G-218": 5.70,
    "O-65": 5.80,
    "G-12": 6.40,
    "O-15": 5.45,
    "O-17": 7.20,
    "O-18": 6.30,
    "O-39": 5.80,
}

IMAGE_SIZE = 1024.0
WORLD_SIZE = 10.0
FPS = 16


@dataclass
class RenderState:
    family: str
    variant: str
    frame_count: int
    dynamic: Any
    verification: dict[str, Any]
    # Descriptive facts about the staging.  Deliberately NOT in `verification`, because a
    # verifier treats a False there as a failed invariant -- and "this staging is not
    # transmissive" is information, not a defect.
    notes: dict[str, Any] = field(default_factory=dict)
    # World-space points whose render-pixel location an evaluator needs to find.  Recorded
    # here and projected through the live camera into the manifest, because under a
    # perspective camera the metadata's abstract pixel coordinates no longer map to render
    # pixels by any fixed scale.
    key_points: dict[str, tuple[float, float, float]] | None = None


def _blender_args() -> list[str]:
    if "--" not in sys.argv:
        return []
    return sys.argv[sys.argv.index("--") + 1 :]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--families", default=",".join(FAMILY_VARIANTS))
    parser.add_argument("--num-samples", type=int, default=20)
    parser.add_argument(
        "--frame-count",
        type=int,
        default=0,
        help=(
            "Override the source clip frame count while preserving the same state endpoints; "
            "0 uses every source frame. This is useful for models with a fixed native length."
        ),
    )
    parser.add_argument("--num-shards", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--resolution", type=int, default=1024)
    parser.add_argument(
        "--resolution-y",
        type=int,
        default=0,
        help="Frame height; 0 keeps the square framing. Set with --resolution to render "
        "wide -- 1280x720 is what Cosmos-Transfer consumes. A wide frame fits the camera "
        "VERTICALLY so the play area keeps its existing framing and the extra width shows "
        "more scene furniture, rather than cropping the task off the top and bottom.",
    )
    # 32 spp is the measured knee: da Silva et al. 2025 find 32 ~= 256, and a mix of
    # noisy and denoised renders beats pure clean renders.  Going higher buys nothing.
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument(
        "--hdri-root", type=Path, default=None, help="Directory of .hdr environment maps."
    )
    parser.add_argument("--hdri-strength", type=float, default=1.0)
    parser.add_argument(
        "--pbr-root", type=Path, default=None, help="Directory of scanned PBR material folders."
    )
    parser.add_argument(
        "--key-light-energy",
        type=float,
        default=120.0,
        help="Soft key for contact shadows; the HDRI supplies ambient.",
    )
    parser.add_argument(
        "--camera",
        choices=("ortho", "perspective"),
        default="ortho",
        help="ortho preserves the exact metadata-pixel mapping.",
    )
    parser.add_argument("--camera-tilt", type=float, default=18.0)
    parser.add_argument(
        "--camera-distance",
        type=float,
        default=0.0,
        help="Explicit camera distance; 0 derives it from the family framing table.",
    )
    parser.add_argument("--camera-focal", type=float, default=62.0)
    parser.add_argument("--depth-of-field", action="store_true")
    parser.add_argument(
        "--scene-detail",
        choices=("diagram", "real"),
        default="diagram",
        help="real builds scene furniture around the untouched play area.",
    )
    parser.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
    parser.add_argument("--device", choices=("cuda", "optix", "cpu"), default="cuda")
    parser.add_argument(
        "--motion-blur",
        action="store_true",
        help="Bake animation to keyframes and enable Cycles motion blur.",
    )
    parser.add_argument(
        "--shutter",
        type=float,
        default=0.5,
        help="Shutter open fraction of a frame; 0.5 is a 180-degree shutter.",
    )
    parser.add_argument(
        "--probe", action="store_true", help="Render only first/middle/final frames."
    )
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--limit-items", type=int, default=0)
    parser.add_argument("--variants", default="", help="Optional comma-separated variant IDs.")
    parser.add_argument(
        "--no-white-balance",
        action="store_true",
        help=(
            "Render the scene's environment raw, without balancing to its illuminant. "
            "This reproduces the clips made before the balance existed; it is not a "
            "setting you want for new output."
        ),
    )
    parser.add_argument(
        "--asset-tier",
        choices=("v1", "v2"),
        default="v1",
        help=(
            "Which generation of object authoring to build. v1 is every asset as shipped; "
            "v2 re-authors the answer-carrying object for the families where the object, "
            "not the plate, is what reads as synthetic."
        ),
    )
    parser.add_argument(
        "--aov",
        action="store_true",
        help="Export G-buffer passes (basecolor/normal/depth/roughness/metallic) alongside "
        "the clip, named frame_%%04d.<label>.png for DiffusionRenderer's loader.",
    )
    parser.add_argument(
        "--depth-range",
        default="auto",
        help="MIN,MAX in metres for the depth pass, or 'auto' to derive it from the camera "
        "distance. Depth ships as an 8-bit PNG, so the mapping has to be chosen; the "
        "value that matches DiffusionRenderer's own convention comes from Phase 1a.",
    )
    parser.add_argument(
        "--real-geometry",
        action="store_true",
        help="Use modelled meshes instead of primitive stand-ins where a builder offers "
        "them (currently O-39 corn_maze: a leafed maize plant in place of a cone).",
    )
    parser.add_argument(
        "--infinigen-root",
        type=Path,
        default=None,
        help="Directory of Infinigen assets baked by bake_infinigen_assets.py. With "
        "--real-geometry, O-39's maize and hedge templates are loaded from here instead "
        "of the hand-authored builders. Falls back to those silently per template if an "
        "asset is missing or breaches the corridor-reach cap.",
    )
    parser.add_argument(
        "--dressing-root",
        type=Path,
        default=None,
        help="Directory of Infinigen set-dressing assets (rocks, grass, ferns) baked by "
        "bake_infinigen_assets.py. Scatters them on the empty ground AROUND the scene, "
        "never within --dressing-clearance of any answer-bearing object.",
    )
    parser.add_argument("--dressing-count", type=int, default=140)
    parser.add_argument(
        "--dressing-clearance",
        type=float,
        default=0.22,
        help="Minimum world-space distance from every existing object's footprint. This "
        "is the property that makes set dressing answer-safe; do not lower it casually.",
    )
    # 0.018 gave 0.19-0.26 unit props against ~1.5 unit paving slabs -- boulders, not
    # ground clutter. Halved after looking at the first arm D render.
    parser.add_argument("--dressing-height-frac", type=float, default=0.009)
    parser.add_argument("--dressing-margin-frac", type=float, default=0.18)
    parser.add_argument(
        "--dressing-max-verts",
        type=int,
        default=250_000,
        help="Skip baked dressing assets heavier than this. FernFactory bakes at "
        "1.3-2.4M verts against ~100 for a rock; loading it costs BVH build time and "
        "memory for props a few centimetres tall.",
    )
    parser.add_argument(
        "--translucent-foliage",
        action="store_true",
        help="Mix a Translucent BSDF behind every foliage material so leaves are lit "
        "THROUGH, not just from the sun side. Tier 3 of the realism plan and the only "
        "item on it with no implementation. Skipped for colour-answer families.",
    )
    parser.add_argument("--translucency-strength", type=float, default=FOLIAGE_TRANSLUCENCY)
    parser.add_argument(
        "--wear",
        action="store_true",
        help="Curvature-driven edge wear, fine scratches and per-instance hue/roughness "
        "variation on every material. Skipped automatically for colour-answer families.",
    )
    parser.add_argument(
        "--camera-response",
        action="store_true",
        help="Filter the beauty pass through a lens/sensor chain: chromatic aberration, "
        "a trace of barrel distortion, highlight bloom, a vignette and sensor grain.",
    )
    parser.add_argument(
        "--micro-bevel",
        action="store_true",
        help="Round every hard edge at shading level with a Bevel node, so edges catch a "
        "specular highlight the way a moulded or machined one does. Shading only -- no "
        "silhouette moves, so answer geometry keeps its exact pixel footprint. Costs "
        "roughly 20%% render time.",
    )
    parser.add_argument("--bevel-radius-pixels", type=float, default=MICRO_BEVEL_RADIUS_PIXELS)
    parser.add_argument(
        "--back-light",
        action="store_true",
        help="Add the third light this rig has never had: a low kicker behind the subject "
        "for every family, plus an emissive light-table diffuser under the transmissive "
        "families (O-17, O-18), whose carriers MEASURED at under half the saturation of "
        "their reflective siblings because every existing light is a front light.",
    )
    parser.add_argument("--back-light-scale", type=float, default=1.0)
    parser.add_argument(
        "--sun",
        action="store_true",
        help="Add a physically sized sun (0.526 deg) alongside the HDRI so contact "
        "shadows are crisp instead of uniformly soft.",
    )
    parser.add_argument("--sun-energy", type=float, default=1.6)
    parser.add_argument(
        "--normal-space",
        choices=("world", "camera"),
        default="camera",
        help="Space for the normal pass before the [-1,1] -> [0,1] remap.",
    )
    return parser.parse_args(_blender_args())


def rgb(values: Sequence[float], alpha: float = 1.0) -> tuple[float, float, float, float]:
    return tuple(float(v) / 255.0 for v in values[:3]) + (alpha,)


def px_to_world(point: Sequence[float]) -> tuple[float, float]:
    return (
        (float(point[0]) / IMAGE_SIZE - 0.5) * WORLD_SIZE,
        (0.5 - float(point[1]) / IMAGE_SIZE) * WORLD_SIZE,
    )


def grid_to_world(position: Sequence[float], size: int) -> tuple[float, float]:
    row, col = float(position[0]), float(position[1])
    cell = WORLD_SIZE / size
    return (-WORLD_SIZE / 2 + (col + 0.5) * cell, WORLD_SIZE / 2 - (row + 0.5) * cell)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ffprobe_frames(path: Path) -> int:
    ffprobe = "/usr/bin/ffprobe" if Path("/usr/bin/ffprobe").is_file() else shutil.which("ffprobe")
    if not ffprobe:
        raise FileNotFoundError("ffprobe was not found")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_frames",
            "-of",
            "csv=p=0",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.strip())


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for item in list(collection):
            collection.remove(item)
    # A shard builds many independent scenes in one Blender process. Clear unused
    # scene-local resources so hundreds of materials and decoded backplates do not
    # accumulate in GPU/host memory.
    for collection in (bpy.data.materials, bpy.data.images):
        for item in list(collection):
            if item.users == 0:
                collection.remove(item)


def configure_render(args: argparse.Namespace) -> list[str]:
    scene = bpy.context.scene
    scene.render.resolution_x = args.resolution
    scene.render.resolution_y = args.resolution_y or args.resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.use_persistent_data = True
    scene.render.image_settings.color_depth = "8"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        scene.view_settings.look = "Medium High Contrast"
    scene.world.color = (0.025, 0.025, 0.025)

    enabled_devices: list[str] = []
    if args.engine == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        # Multi-bounce GI is a step function, not a dial: indirect illumination alone
        # is worth +18-20pp downstream (arXiv:2606.22574), and ray-tracing on/off
        # dominates every refinement after it (arXiv:2603.22876).  The previous
        # 4/2/2 budget was below Blender's own 12/4/4 default and starved every scene
        # of bounce light.  Transmission needs >=12 or a prism renders black facets
        # and the refracted beam path is simply wrong (O-18).
        scene.cycles.max_bounces = 12
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 12
        scene.cycles.transparent_max_bounces = 12
        scene.cycles.device = "CPU" if args.device == "cpu" else "GPU"
        if args.device != "cpu":
            prefs = bpy.context.preferences.addons["cycles"].preferences
            # Try OPTIX first when asked for it, then CUDA.  OPTIX needs libnvoptix from
            # the driver and RT cores; where either is missing, CUDA still renders on the
            # same card at roughly half the speed, which beats falling back to CPU.
            backends = ["OPTIX", "CUDA"] if args.device == "optix" else ["CUDA"]
            chosen = ""
            for backend in backends:
                enabled_devices.clear()
                try:
                    prefs.compute_device_type = backend
                    prefs.get_devices()
                    for device in prefs.devices:
                        # prefs.devices lists every backend's view of the hardware, so the
                        # same card appears once as CUDA and again as OPTIX.  Enable only
                        # the entries belonging to the active backend -- switching one card
                        # on under two backends is not a second GPU, it is a misconfiguration.
                        device.use = device.type == backend
                        if device.use:
                            enabled_devices.append(f"{device.type}:{device.name}")
                except Exception as exc:  # Blender builds differ in available backends.
                    print(f"WARN: {backend} unavailable: {exc}", flush=True)
                if enabled_devices:
                    chosen = backend
                    print(f"Cycles backend: {backend} -> {enabled_devices}", flush=True)
                    break
            if enabled_devices:
                # Denoising defaults to OpenImageDenoise on the CPU.  At 1024 square with
                # albedo and normal guides that costs seconds per frame, and on a GPU render
                # pod with 8 cores it dominated the frame: measured 15.7 s/frame, barely
                # better than pure CPU, with the GPU idle waiting for it.
                try:
                    scene.cycles.denoising_use_gpu = True
                except (AttributeError, TypeError) as exc:
                    print(f"WARN: denoising_use_gpu unavailable: {exc}", flush=True)
                if chosen == "OPTIX":
                    try:
                        scene.cycles.denoiser = "OPTIX"
                    except (AttributeError, TypeError) as exc:
                        print(f"WARN: OptiX denoiser unavailable: {exc}", flush=True)
                print(
                    f"Denoiser: {scene.cycles.denoiser} "
                    f"(gpu={getattr(scene.cycles, 'denoising_use_gpu', 'n/a')})",
                    flush=True,
                )
            if not enabled_devices:
                # Do NOT let this slide.  Blender happily renders on CPU when a GPU
                # backend enables nothing, so a misconfigured pod would look like it was
                # working and simply take ten times as long -- with the manifest as the
                # only evidence, read hours later.
                raise RuntimeError(
                    f"--device {args.device} was requested but Cycles enabled no GPU. "
                    "Refusing to fall back to CPU silently; pass --device cpu to accept it."
                )
    else:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.render.image_settings.color_mode = "RGB"
        nvidia_smi = shutil.which("nvidia-smi")
        if nvidia_smi:
            detected = subprocess.run(
                [nvidia_smi, "--query-gpu=name", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                check=False,
            )
            enabled_devices.extend(
                f"EEVEE:{name.strip()}" for name in detected.stdout.splitlines() if name.strip()
            )
    return enabled_devices


AOV_LABELS: tuple[str, ...] = (
    "basecolor",
    "normal",
    "depth",
    "roughness",
    "metallic",
    "tracking",
    "world_pos",
)


def enable_aov_passes(motion_blur: bool) -> None:
    """Turn on the render passes a G-buffer-conditioned renderer consumes.

    Args:
        motion_blur: Whether Cycles motion blur is enabled for this render.
    """
    view_layer = bpy.context.view_layer
    view_layer.use_pass_combined = True
    view_layer.use_pass_z = True
    view_layer.use_pass_normal = True
    view_layer.use_pass_diffuse_color = True
    view_layer.use_pass_cryptomatte_object = True
    view_layer.pass_cryptomatte_depth = 2
    # Cryptomatte is ranked id/coverage pairs -- correct, but awkward to flatten into the
    # single-colour-per-object map a seg ControlNet wants. IndexOB is that map directly.
    view_layer.use_pass_object_index = True
    # Cycles cannot produce the vector pass while motion blur is on -- it writes zeros and
    # says nothing.  Exact motion vectors are what a VACE arm would condition on, so a
    # silent all-zero pass would be discovered only after a generation run.  Refuse the
    # combination here instead.
    view_layer.use_pass_vector = not motion_blur
    if motion_blur:
        print("WARN: --motion-blur disables the vector pass; re-run without it for VACE.")
    # Roughness, metallic and DAR's identity/world-coordinate buffers are shader values,
    # not stock passes, so each material publishes them through named AOVs.
    existing = {aov.name for aov in view_layer.aovs}
    for name, aov_type in (
        ("Roughness", "VALUE"),
        ("Metallic", "VALUE"),
        ("Tracking", "COLOR"),
        ("WorldPosition", "COLOR"),
    ):
        if name not in existing:
            aov = view_layer.aovs.add()
            aov.name = name
            aov.type = aov_type


def assign_tracking_colours() -> tuple[dict[str, list[float]], dict[str, int]]:
    """Assign every renderable object a persistent tracking colour and an object index.

    DAR needs identity that follows a surface through motion.  Blender's Object Info
    ``Color`` output is evaluated per object even when many objects share one material,
    so it is a better carrier than material colour or Cryptomatte's opaque hash.

    The same enumeration drives ``pass_index``, so the IndexOB pass and the tracking
    colours agree object-for-object by construction rather than by a second sort that
    could drift.  Indices start at 1: IndexOB reports 0 wherever nothing was hit, so a
    zero-based scheme would make the first object indistinguishable from background.

    Returns:
        Object-name to RGB mapping, and object-name to integer index. Both are written
        to the render manifest.
    """
    assigned: dict[str, list[float]] = {}
    indices: dict[str, int] = {}
    objects = sorted(
        (obj for obj in bpy.context.scene.objects if obj.type == "MESH" and not obj.hide_render),
        key=lambda obj: obj.name,
    )
    for index, obj in enumerate(objects):
        digest = hashlib.sha256(f"{index}:{obj.name}".encode()).digest()
        # Keep every channel away from the all-black background convention.
        colour = tuple(0.18 + 0.80 * channel / 255.0 for channel in digest[:3])
        obj.color = (*colour, 1.0)
        obj.pass_index = index + 1
        assigned[obj.name] = [round(value, 8) for value in colour]
        indices[obj.name] = index + 1
    return assigned, indices


def animated_world_bounds(
    state: Any, frame_count: int, margin_fraction: float = 0.02
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Measure fixed scene bounds across the entire deterministic animation.

    A per-frame normalization would make a stationary surface change coordinates as a
    ball moves or a domino falls.  Sampling the analytic callback first gives one fixed
    normalization window for every frame, matching DAR's scene-normalized world position.
    """
    lower = Vector((math.inf, math.inf, math.inf))
    upper = Vector((-math.inf, -math.inf, -math.inf))
    scene = bpy.context.scene
    for frame in range(frame_count):
        state.dynamic(frame)
        scene.frame_set(frame + 1)
        bpy.context.view_layer.update()
        for obj in scene.objects:
            if obj.type != "MESH" or obj.hide_render:
                continue
            matrix = obj.matrix_world
            for corner in obj.bound_box:
                point = matrix @ Vector(corner)
                lower.x = min(lower.x, point.x)
                lower.y = min(lower.y, point.y)
                lower.z = min(lower.z, point.z)
                upper.x = max(upper.x, point.x)
                upper.y = max(upper.y, point.y)
                upper.z = max(upper.z, point.z)
    state.dynamic(0)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    if not all(math.isfinite(value) for value in (*lower, *upper)):
        raise RuntimeError("cannot derive DAR world bounds from an empty scene")
    extent = upper - lower
    for axis in range(3):
        padding = max(float(extent[axis]) * margin_fraction, 1e-3)
        lower[axis] -= padding
        upper[axis] += padding
        if upper[axis] - lower[axis] < 1e-3:
            upper[axis] = lower[axis] + 1e-3
    return tuple(lower), tuple(upper)


def attach_material_aovs(
    world_bounds: tuple[tuple[float, float, float], tuple[float, float, float]],
) -> None:
    """Publish PBR values and DAR tracking/world-position controls through AOVs."""
    world_min, world_max = world_bounds
    world_extent = tuple(high - low for low, high in zip(world_min, world_max))
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        principled = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if principled is not None:
            for label in ("Roughness", "Metallic"):
                if any(n.type == "OUTPUT_AOV" and n.aov_name == label for n in tree.nodes):
                    continue
                node = tree.nodes.new("ShaderNodeOutputAOV")
                node.name = label
                node.aov_name = label
                socket = principled.inputs[label]
                if socket.is_linked:
                    tree.links.new(socket.links[0].from_socket, node.inputs["Value"])
                else:
                    node.inputs["Value"].default_value = float(socket.default_value)

        if not any(n.type == "OUTPUT_AOV" and n.aov_name == "Tracking" for n in tree.nodes):
            info = tree.nodes.new("ShaderNodeObjectInfo")
            tracking = tree.nodes.new("ShaderNodeOutputAOV")
            tracking.name = "Tracking"
            tracking.aov_name = "Tracking"
            tree.links.new(info.outputs["Color"], tracking.inputs["Color"])

        if not any(n.type == "OUTPUT_AOV" and n.aov_name == "WorldPosition" for n in tree.nodes):
            geometry = tree.nodes.new("ShaderNodeNewGeometry")
            subtract = tree.nodes.new("ShaderNodeVectorMath")
            subtract.operation = "SUBTRACT"
            subtract.inputs[1].default_value = world_min
            divide = tree.nodes.new("ShaderNodeVectorMath")
            divide.operation = "DIVIDE"
            divide.inputs[1].default_value = world_extent
            world_position = tree.nodes.new("ShaderNodeOutputAOV")
            world_position.name = "WorldPosition"
            world_position.aov_name = "WorldPosition"
            tree.links.new(geometry.outputs["Position"], subtract.inputs[0])
            tree.links.new(subtract.outputs["Vector"], divide.inputs[0])
            tree.links.new(divide.outputs["Vector"], world_position.inputs["Color"])


def scene_depth_bounds(camera_height: float, margin: float = 0.05) -> tuple[float, float]:
    """Measure the depth window the visible geometry actually occupies.

    Args:
        camera_height: Height of the orthographic camera above the world origin.
        margin: Padding in metres added at both ends.

    Returns:
        The (near, far) camera-space depth window in metres.

    Raises:
        RuntimeError: If the scene contains no renderable mesh geometry.
    """
    lowest = math.inf
    highest = -math.inf
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        matrix = obj.matrix_world
        for corner in obj.bound_box:
            z = (matrix @ Vector(corner)).z
            lowest = min(lowest, z)
            highest = max(highest, z)
    if not math.isfinite(lowest):
        raise RuntimeError("no renderable mesh geometry to measure a depth range from")
    # These scenes are near-flat under a top-down camera: the play surface sits at z~0 and
    # the tallest prop is well under a metre.  A fixed +-several-metre window therefore
    # spends over 90% of an 8-bit ramp on empty air -- measured at 19 distinct depth values
    # across a whole billiards frame.  Fit the window to the geometry instead.
    return camera_height - highest - margin, camera_height - lowest + margin


def resolve_depth_range(spec: str, camera_height: float) -> tuple[float, float]:
    """Resolve the metric window the depth pass is squeezed into.

    Args:
        spec: Either "auto" or "MIN,MAX" in metres.
        camera_height: Height of the camera above the world origin.

    Returns:
        The (near, far) window in metres.

    Raises:
        ValueError: If an explicit window is not increasing.
    """
    if spec != "auto":
        near, far = (float(v) for v in spec.split(","))
        if far <= near:
            raise ValueError(f"--depth-range needs MAX > MIN, got {spec}")
        return near, far
    return scene_depth_bounds(camera_height)


def build_camera_response(tree: Any, source: Any) -> Any:
    """Give the beauty pass the signature of a real camera.

    A path tracer produces a geometrically perfect image; a photograph is taken through a
    lens onto a sensor and carries the marks of both.  None of these are large effects and
    that is the point -- their absence is uniform across every frame we have rendered, and
    uniform absence is exactly what reads as synthetic.

    Args:
        tree: The scene compositor node tree.
        source: Image socket to filter.

    Returns:
        The filtered image socket.
    """

    def socket(node: Any, *names: str) -> Any:
        """Resolve an input socket by any of several names.

        Compositor socket names drift between Blender releases -- the Lens Distortion
        input is "Distort" in some builds and "Distortion" in others, and guessing wrong
        is a hard KeyError mid-render.

        Args:
            node: The node to look in.
            *names: Candidate socket names, in preference order.

        Returns:
            The first socket found.

        Raises:
            KeyError: If none of the names exist on the node.
        """
        for name in names:
            if name in node.inputs:
                return node.inputs[name]
        raise KeyError(
            f"{node.bl_idname} has none of {names}; it has {[i.name for i in node.inputs]}"
        )

    # Lateral chromatic aberration and a trace of barrel distortion: a real lens does not
    # focus every wavelength on the same point, and the effect grows toward the corners.
    lens = tree.nodes.new("CompositorNodeLensdist")
    lens.use_projector = False
    socket(lens, "Distortion", "Distort").default_value = 0.006
    socket(lens, "Dispersion").default_value = 0.004
    tree.links.new(source, lens.inputs["Image"])

    # Highlights bloom on a real sensor.  Fog Glow is the cheap, non-streaky variant.
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    # These are node properties in Blender 4.3 and inputs in later builds; set whichever
    # this build actually exposes rather than assuming.
    for name, value in (("mix", -0.72), ("threshold", 0.85), ("size", 7)):
        if name.capitalize() in glare.inputs:
            glare.inputs[name.capitalize()].default_value = value
        elif hasattr(glare, name):
            setattr(glare, name, value)
    tree.links.new(lens.outputs["Image"], glare.inputs["Image"])

    # Vignette: an ellipse mask, heavily blurred, multiplied in.
    mask = tree.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.86
    mask.height = 0.86
    blur = tree.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.size_x = 220
    blur.size_y = 220
    blur.use_relative = False
    tree.links.new(mask.outputs["Mask"], blur.inputs["Image"])
    vignette = tree.nodes.new("CompositorNodeMixRGB")
    vignette.blend_type = "MULTIPLY"
    # Partial strength: a full multiply would crush the corners to black.
    vignette.inputs[0].default_value = 0.22
    tree.links.new(glare.outputs["Image"], vignette.inputs[1])
    tree.links.new(blur.outputs["Image"], vignette.inputs[2])

    # Sensor grain.  A denoised path trace is not merely clean, it is cleaner than any
    # photograph can be -- OIDN removes the sampling noise AND leaves nothing in its place,
    # so flat regions come out at literally zero variance.  Every real sensor has a noise
    # floor, and a uniform absence of it across every frame is the same class of tell as the
    # missing chromatic aberration this chain already corrects for.
    #
    # The compositor has NO procedural noise node -- `CompositorNodeTexNoise` does not exist
    # in 4.3, only the shader-side `ShaderNodeTexNoise` does.  The compositor's route to a
    # procedural pattern is `CompositorNodeTexture` reading a legacy texture datablock, and
    # the legacy NOISE type is per-pixel white noise, which is what grain is.
    #
    # Guarded rather than assumed: legacy texture types have been trimmed across releases,
    # and losing grain is a far smaller loss than losing the whole lens chain -- the
    # aberration, bloom and vignette above it are the parts that were already measured.
    try:
        noise_texture = bpy.data.textures.new("sensor_grain", type="NOISE")
        grain = tree.nodes.new("CompositorNodeTexture")
        grain.texture = noise_texture
    except (RuntimeError, TypeError) as exc:
        print(f"WARN: sensor grain unavailable ({exc}); lens chain continues without it.")
        return vignette.outputs["Image"]
    grain_scale = tree.nodes.new("CompositorNodeMixRGB")
    grain_scale.blend_type = "SUBTRACT"
    # Centre the noise on zero so it adds and removes light equally: an unsigned overlay
    # would raise the whole frame's mean and lift the blacks, which is a lift, not grain.
    grain_scale.inputs[0].default_value = 1.0
    grain_scale.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
    tree.links.new(grain.outputs["Value"], grain_scale.inputs[1])
    grained = tree.nodes.new("CompositorNodeMixRGB")
    grained.blend_type = "ADD"
    # 3.5% amplitude: visible as texture under a loupe, invisible as a change in tone.
    grained.inputs[0].default_value = 0.035
    tree.links.new(vignette.outputs["Image"], grained.inputs[1])
    tree.links.new(grain_scale.outputs["Image"], grained.inputs[2])
    return grained.outputs["Image"]


def setup_aov_compositor(
    output_dir: Path,
    depth_range: tuple[float, float],
    normal_space: str = "camera",
    camera_response: bool = False,
) -> None:
    """Wire the render passes to File Output nodes, one directory per label.

    Args:
        output_dir: Directory that receives one subdirectory per G-buffer label.
        depth_range: The (near, far) metric window mapped onto [0, 1].
        normal_space: Space the normal pass is reported in.
        camera_response: Whether to filter the beauty pass through a lens/sensor chain.

    Raises:
        NotImplementedError: If camera-space normals are requested under a rotated
            camera, where they genuinely differ from the world-space pass.
    """
    scene = bpy.context.scene
    if normal_space == "camera":
        # Cycles reports normals in world space.  Under the straight-down orthographic
        # camera the rotation is identity, so world and camera space coincide exactly and
        # the pass needs no transform.  Under a tilted camera they do NOT, and the
        # compositor has no node that rotates a vector by a matrix -- so refuse rather
        # than ship normals that are quietly in the wrong frame.
        rotation = scene.camera.rotation_euler
        if max(abs(rotation.x), abs(rotation.y), abs(rotation.z)) > 1e-6:
            raise NotImplementedError(
                "camera-space normals need a rotated-camera transform that the "
                f"compositor cannot express; camera rotation is {tuple(rotation)}. "
                "Pass --normal-space world and rotate them downstream."
            )
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")

    # A cleared node tree has NO Composite node, and `write_still` renders whatever the
    # Composite output holds -- which is nothing.  The beauty pass has to be reconnected
    # explicitly, and this is also where the camera-response chain belongs, because
    # building it in a second function would clear this one.
    composite = tree.nodes.new("CompositorNodeComposite")
    beauty = layers.outputs["Image"]
    if camera_response:
        beauty = build_camera_response(tree, beauty)
    tree.links.new(beauty, composite.inputs["Image"])

    def file_output(label: str, socket: Any, exr: bool = False) -> None:
        node = tree.nodes.new("CompositorNodeOutputFile")
        node.base_path = str(output_dir / label)
        node.file_slots[0].path = "frame_"
        if exr:
            # Two passes cannot live in an 8-bit PNG. Motion vectors are SIGNED and
            # unbounded, and an 8-bit PNG clamps every negative component to zero -- which
            # is how a whole motion-vector pass reads as solid black, measured, not
            # hypothetical. Object indices are RAW INTEGER ids; PNG would rescale them to
            # [0,1] and two objects would merge. EXR is the only honest container for both.
            node.format.file_format = "OPEN_EXR"
            node.format.color_mode = "RGBA"
            node.format.color_depth = "32"
            tree.links.new(socket, node.inputs[0])
            return
        node.format.file_format = "PNG"
        node.format.color_mode = "RGB"
        # 8-bit, matching what the loader accepts -- it takes PNG/JPG and rejects EXR.
        node.format.color_depth = "8"
        # WITHOUT this override every pass inherits the scene's AgX view transform, which
        # tone-maps the albedo and quietly destroys the one channel that carries object
        # colour.  G-buffers are data, not pictures.
        node.format.color_management = "OVERRIDE"
        node.format.view_settings.view_transform = "Standard"
        node.format.view_settings.look = "None"
        tree.links.new(socket, node.inputs[0])

    file_output("basecolor", layers.outputs["DiffCol"])

    # Normals arrive in [-1, 1] and have to land in a PNG's [0, 1].
    scale = tree.nodes.new("CompositorNodeMixRGB")
    scale.blend_type = "MULTIPLY"
    scale.inputs[0].default_value = 1.0
    scale.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
    tree.links.new(layers.outputs["Normal"], scale.inputs[1])
    shift = tree.nodes.new("CompositorNodeMixRGB")
    shift.blend_type = "ADD"
    shift.inputs[0].default_value = 1.0
    shift.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
    tree.links.new(scale.outputs[0], shift.inputs[1])
    file_output("normal", shift.outputs[0])

    # Depth is metric and unbounded.  Blender's Normalize node would rescale it per frame,
    # which makes the same surface a different grey in consecutive frames -- temporally
    # inconsistent depth is worse than none.  Map a FIXED window instead.
    depth = tree.nodes.new("CompositorNodeMapRange")
    depth.inputs["From Min"].default_value = depth_range[0]
    depth.inputs["From Max"].default_value = depth_range[1]
    depth.inputs["To Min"].default_value = 1.0
    depth.inputs["To Max"].default_value = 0.0
    depth.use_clamp = True
    tree.links.new(layers.outputs["Depth"], depth.inputs["Value"])
    file_output("depth", depth.outputs[0])

    file_output("roughness", layers.outputs["Roughness"])
    file_output("metallic", layers.outputs["Metallic"])
    file_output("tracking", layers.outputs["Tracking"])
    file_output("world_pos", layers.outputs["WorldPosition"])
    if "Vector" in layers.outputs and layers.outputs["Vector"].enabled:
        file_output("vector", layers.outputs["Vector"], exr=True)
    # Per-object integer ids, for the instance-colour map Cosmos-Transfer's seg branch
    # consumes. Its own pipeline builds that map with GroundingDINO+SAM2 and RANDOMISES
    # the colours -- they distinguish objects and carry no semantic meaning -- so an
    # object index is a strictly better source for the same thing, with no detector to
    # miss an object and no boundary error.
    if "IndexOB" in layers.outputs:
        file_output("index", layers.outputs["IndexOB"], exr=True)


def finalize_aov_files(output_dir: Path) -> dict[str, int]:
    """Rename per-label subdirectories into the loader's flat naming convention.

    Blender's File Output node can only append the frame number, so it writes
    ``<label>/frame_0001.png``. DiffusionRenderer selects passes by the ``.<label>.``
    substring, so the label has to follow the number.

    Args:
        output_dir: Directory holding one subdirectory per label.

    Returns:
        Frame count written per label.
    """
    counts: dict[str, int] = {}
    for label_dir in sorted(p for p in output_dir.iterdir() if p.is_dir()):
        label = label_dir.name
        written = 0
        for source in sorted(label_dir.glob("frame_*")):
            # Blender numbers from the scene frame, which this renderer sets to index + 1.
            # Shift back so the G-buffer index matches the video frame index.
            index = int(source.stem.split("_")[-1]) - 1
            source.rename(output_dir / f"frame_{index:04d}.{label}{source.suffix}")
            written += 1
        label_dir.rmdir()
        counts[label] = written
    return counts


# --------------------------------------------------------------------------------------
# Realism stack.  Generic: applies to whatever the scene happens to contain.
# --------------------------------------------------------------------------------------

# How far a fully worn edge lightens.  Deliberately small: MEASURED at 0.55 with a wide
# ramp this lifted whole-frame mean luminance 71 -> 171 and the 1st percentile 9 -> 86,
# because our geometry is cones and spheres, which are CONVEX EVERYWHERE.  Pointiness-based
# edge wear is designed for hard-surface models with bevels; on organic shapes it selects
# the entire object unless the ramp is narrow and high and the strength is low.
WEAR_EDGE_LIGHTEN = 0.18
# Per-instance jitter.  Small on purpose: the point is that no two instances match, not
# that the set looks random.
INSTANCE_HUE_JITTER = 0.02
INSTANCE_VALUE_JITTER = 0.06
# A material must dress at least this many objects before per-instance jitter is applied.
MIN_USERS_FOR_INSTANCE_JITTER = 8

# Tier 2: swap primitive stand-ins for real modelled geometry where a builder has it.
REAL_GEOMETRY = False

# Tier 2, second source: a directory of Infinigen assets baked by
# `bake_infinigen_assets.py`. Empty means "use the hand-authored templates", which is what
# every render before 2026-09-01 did. Only consulted when REAL_GEOMETRY is on.
INFINIGEN_ROOT: Path | None = None

# Which generation of object authoring to build.  "v1" is every asset as shipped; "v2"
# re-authors the answer-carrying object for families where the object -- not the plate --
# is what reads as synthetic.  Kept as a switch rather than an edit in place so the two
# are the A and B arms of a controlled comparison: same plate, same camera, same
# trajectory, same seed, one variable.
ASSET_TIER = "v1"

# Balance the render to its own illuminant, the way a camera does.  Without this the
# scene's environment map lands raw in the pixels: art_studio_2k.hdr is tungsten-warm, so
# a sheet of white watercolour paper whose texture is RGB [230, 228, 227] rendered at
# [164, 129, 89] -- R x0.71, G x0.56, B x0.39.  That single defect is most of what the
# neural plate edit was correcting; balanced, the same sheet renders [213, 213, 213]
# against the human-edited plate's [216, 214, 210].
WHITE_BALANCE = True

# Gains actually applied, per variant, recorded into the render manifest.
WHITE_BALANCE_GAINS: dict[str, tuple[float, float, float]] = {}

# O-17 v2 builds its wash in a shader, which needs the metadata RGB rather than a
# finished material; build_o17 records it here for make_blob to pick up.
WASH_COLOURS: dict[str, Sequence[float]] = {}

# Where each O-17 wash sits, in world units above the sheet.  The washes are flat discs
# viewed from directly overhead, so at these separations nothing reads as height -- what
# they do is fix the draw order.  The abstract source renders the mixed colour ON TOP of
# both parents in their intersection, and that emerging patch IS the answer being formed;
# at equal heights the parents win the depth tie and it never appears.  Measured on the
# first v2 clip: 0 mixed pixels through the whole overlap phase against the abstract's
# growing lens, then a jump to the full pool when the two parents are switched off.
WASH_HEIGHTS = {"pigment_a": 0.010, "pigment_b": 0.013, "mixed_region": 0.019}

# Which O-17 variants build their coloured element as a shader-masked stain, and how.  The
# two differ in what the pigment is sitting in, and that is what the numbers encode: a wash
# on cold-press paper wicks along the fibres, so its boundary is fine-grained and its edge
# is crisp where the water stopped; a colony in agar spreads in larger lobes with a softer
# margin and hides less of what it sits on.
WASH_PROFILES = {
    "watercolour_paper": {
        "coarse": (1.7, 0.42),
        "fine": (9.0, 0.07),
        "edge_band": 0.035,
        "rim_reach": 0.20,
        "rim_darkness": 0.72,
        "granulation": 0.36,
        "alpha": 0.86,
    },
    "petri_dish": {
        "coarse": (2.4, 0.46),
        "fine": (5.5, 0.05),
        "edge_band": 0.060,
        "rim_reach": 0.14,
        "rim_darkness": 0.80,
        "granulation": 0.28,
        "alpha": 0.80,
    },
}
INSTANCE_ROUGHNESS_JITTER = 0.12


def apply_surface_wear(family: str, per_instance: bool = True) -> None:
    """Add curvature-driven edge wear, fine scratches and per-instance variation.

    Real manufactured surfaces are lighter and rougher where they have been rubbed, and no
    two units off a line are identical.  Our materials are one Principled BSDF with the
    same constants on every instance, which is a large part of why a bevelled box reads as
    a bevelled box rather than as a crate.  This wraps whatever BSDF a material already
    has instead of replacing it, so every existing material keeps its identity.

    Args:
        family: VBVR family id, used to protect colour-answer families.
        per_instance: Whether to vary hue, value and roughness per instance.
    """
    if family in COLOUR_ANSWER_FAMILIES:
        # O-17's answer IS the colour of a region.  Wear lightens and desaturates, and
        # per-instance hue jitter moves hue outright -- either would corrupt the label.
        print(f"NOTE: skipping surface wear for {family}; its answer is a colour.")
        return

    # Per-instance jitter is only meaningful for materials worn by MANY objects.  Applied
    # to a unique object -- a ground plane, a table top -- "per instance" means one draw
    # from the jitter range applied to the whole surface, which shifts the entire frame's
    # exposure by however that draw landed.  MEASURED: it took the frame mean 71 -> 91 by
    # brightening the single large ground object.
    users: dict[str, int] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            if slot.material is not None:
                users[slot.material.name] = users.get(slot.material.name, 0) + 1

    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        principled = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if principled is None or principled.get("wear_applied"):
            continue
        vary = per_instance and users.get(material.name, 0) >= MIN_USERS_FOR_INSTANCE_JITTER
        base = principled.inputs["Base Color"]
        rough = principled.inputs["Roughness"]

        # Convex edges have high pointiness.  This is the one geometric signal that finds
        # every worn edge in a scene without anyone authoring a mask for it.
        geometry = tree.nodes.new("ShaderNodeNewGeometry")
        edge = tree.nodes.new("ShaderNodeValToRGB")
        tree.links.new(geometry.outputs["Pointiness"], edge.inputs["Fac"])
        # High and narrow: only genuinely sharp convex edges, not every curved surface.
        edge.color_ramp.elements[0].position = 0.60
        edge.color_ramp.elements[1].position = 0.72

        # Fine anisotropic scratches, and a large slow drift so no face is uniform.
        scratch = tree.nodes.new("ShaderNodeTexNoise")
        scratch.inputs["Scale"].default_value = 220.0
        scratch.inputs["Detail"].default_value = 8.0
        scratch.inputs["Roughness"].default_value = 0.85
        drift = tree.nodes.new("ShaderNodeTexNoise")
        drift.inputs["Scale"].default_value = 3.5
        drift.inputs["Detail"].default_value = 3.0

        # Combine edge wear with a little scratch so worn edges are not perfectly clean.
        mask = tree.nodes.new("ShaderNodeMixRGB")
        mask.blend_type = "MULTIPLY"
        # Full multiply, so the scratch field genuinely gates the edge mask and wear lands
        # in patches rather than continuously along every edge.
        mask.inputs[0].default_value = 1.0
        tree.links.new(edge.outputs["Color"], mask.inputs[1])
        tree.links.new(scratch.outputs["Fac"], mask.inputs[2])

        # Base colour: lighten toward a desaturated version of itself on worn edges.
        worn = tree.nodes.new("ShaderNodeMixRGB")
        worn.blend_type = "SCREEN"
        worn.inputs[0].default_value = WEAR_EDGE_LIGHTEN
        if base.is_linked:
            source = base.links[0].from_socket
            tree.links.new(source, worn.inputs[1])
        else:
            worn.inputs[1].default_value = tuple(base.default_value)
        tree.links.new(mask.outputs["Color"], worn.inputs[2])

        # Roughness: rougher where worn, plus the slow drift.
        rough_mix = tree.nodes.new("ShaderNodeMixRGB")
        rough_mix.blend_type = "ADD"
        rough_mix.inputs[0].default_value = 0.30
        if rough.is_linked:
            tree.links.new(rough.links[0].from_socket, rough_mix.inputs[1])
        else:
            value = float(rough.default_value)
            rough_mix.inputs[1].default_value = (value, value, value, 1.0)
        tree.links.new(drift.outputs["Fac"], rough_mix.inputs[2])

        colour_out = worn.outputs["Color"]
        rough_out = rough_mix.outputs["Color"]

        if vary:
            # Object Info -> Random is constant per object and different between objects,
            # so one material can dress a thousand instances that all differ.
            info = tree.nodes.new("ShaderNodeObjectInfo")
            hsv = tree.nodes.new("ShaderNodeHueSaturation")
            offset = tree.nodes.new("ShaderNodeMapRange")
            offset.inputs["To Min"].default_value = 0.5 - INSTANCE_HUE_JITTER
            offset.inputs["To Max"].default_value = 0.5 + INSTANCE_HUE_JITTER
            tree.links.new(info.outputs["Random"], offset.inputs["Value"])
            tree.links.new(offset.outputs["Result"], hsv.inputs["Hue"])
            value = tree.nodes.new("ShaderNodeMapRange")
            value.inputs["To Min"].default_value = 1.0 - INSTANCE_VALUE_JITTER
            value.inputs["To Max"].default_value = 1.0 + INSTANCE_VALUE_JITTER
            tree.links.new(info.outputs["Random"], value.inputs["Value"])
            tree.links.new(value.outputs["Result"], hsv.inputs["Value"])
            tree.links.new(colour_out, hsv.inputs["Color"])
            colour_out = hsv.outputs["Color"]

            rough_jitter = tree.nodes.new("ShaderNodeMapRange")
            rough_jitter.inputs["To Min"].default_value = -INSTANCE_ROUGHNESS_JITTER
            rough_jitter.inputs["To Max"].default_value = INSTANCE_ROUGHNESS_JITTER
            tree.links.new(info.outputs["Random"], rough_jitter.inputs["Value"])
            rough_add = tree.nodes.new("ShaderNodeMixRGB")
            rough_add.blend_type = "ADD"
            rough_add.inputs[0].default_value = 1.0
            tree.links.new(rough_out, rough_add.inputs[1])
            combine = tree.nodes.new("ShaderNodeCombineColor")
            tree.links.new(rough_jitter.outputs["Result"], combine.inputs[0])
            tree.links.new(rough_jitter.outputs["Result"], combine.inputs[1])
            tree.links.new(rough_jitter.outputs["Result"], combine.inputs[2])
            tree.links.new(combine.outputs["Color"], rough_add.inputs[2])
            rough_out = rough_add.outputs["Color"]

        tree.links.new(colour_out, base)
        tree.links.new(rough_out, rough)
        principled["wear_applied"] = True


# The one geometric cue this renderer has never carried.  Every hard edge in the scene is
# either mathematically sharp or wears a chunky `add_box(bevel=0.05)` chamfer that reads as
# a design choice rather than as manufacturing.  Nothing physical is infinitely sharp: a
# moulded brick, a cut tile, a rolled steel section all carry a 0.2-2 mm radius that catches
# a thin specular highlight, and it is that highlight -- not the silhouette -- which tells a
# viewer they are looking at an object rather than a polygon.  Both realism references
# converge on this ("razor-sharp edges look artificial no matter how good the textures are";
# "rounded edges introduce highlights that define planes and divide surfaces").
#
# The shader Bevel node is the right instrument rather than a modifier: it perturbs only the
# shading normal, so it costs no geometry, needs no clean topology, and -- decisively for us
# -- CANNOT MOVE A SILHOUETTE.  Answer-bearing geometry keeps its exact pixel footprint,
# which a bevel modifier at this radius would not guarantee.  Blender's own manual prices it
# at roughly +20% render time, which is the whole reason it is a flag and not the default.
# IN PIXELS, not world units, and that is the whole correction.
#
# The first version took a world-space radius of 0.006 and described it as "about half a
# pixel ... a highlight, not a visible chamfer".  Half a pixel is not a highlight, it is
# nothing: MEASURED edge-band contrast ratio on the one A/B clip where the reading was not
# confounded by a brightness change was x0.988, i.e. no effect at all.  A bevel's job is to
# put a specular highlight where the camera can RESOLVE it, which is a requirement in image
# space; expressing it in world units means the same flag lands at 0.69 px on O-39's framing
# and 1.2 px on O-24's, and neither was ever checked.
#
# 2.5 px is wide enough to carry a highlight through h264 and narrow enough to read as
# manufacturing rather than as a chamfer.
MICRO_BEVEL_RADIUS_PIXELS = 2.5
MICRO_BEVEL_SAMPLES = 4


def world_units_per_pixel() -> float:
    """Measure how much world space one rendered pixel covers at the subject plane.

    Projected rather than derived.  The ortho and perspective paths size their framing
    differently, `sensor_fit` flips to VERTICAL on non-square frames which changes which
    sensor dimension is in play, and getting any of that subtly wrong yields a number that
    looks plausible and is wrong.  Projecting two known points through the actual camera
    asks Blender the question directly and is correct for both projections.

    Returns:
        World units per pixel at z = 0, or 0.0 if the camera cannot be measured.
    """
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene
    camera = scene.camera
    if camera is None:
        return 0.0
    origin = world_to_camera_view(scene, camera, Vector((0.0, 0.0, 0.0)))
    offset = world_to_camera_view(scene, camera, Vector((1.0, 0.0, 0.0)))
    span = abs(offset.x - origin.x) * scene.render.resolution_x
    return 1.0 / span if span > 1e-9 else 0.0


def apply_micro_bevel(
    radius_pixels: float = MICRO_BEVEL_RADIUS_PIXELS, samples: int = MICRO_BEVEL_SAMPLES
) -> int:
    """Round every hard edge in the scene at shading level only.

    Chains ahead of whatever already drives each Principled BSDF's Normal input, so a PBR
    material's normal map keeps working and the bevel composes with it rather than
    replacing it -- feeding the existing normal into the Bevel node's own Normal input is
    what makes the two stack.

    Args:
        radius_pixels: Bevel radius in RENDERED PIXELS, converted to world units against
            the camera actually in the scene, so one value means the same visible thing
            across families whose framings differ by 3x.
        samples: Rays per shade point. 4 is Blender's default and is enough at this radius;
            more only matters for large radii on dense geometry.

    Returns:
        How many materials were modified.
    """
    if radius_pixels <= 0:
        return 0
    scale = world_units_per_pixel()
    if scale <= 0:
        print("WARN: cannot measure the camera; skipping micro-bevel.", flush=True)
        return 0
    radius = radius_pixels * scale
    touched = 0
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        principled = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if principled is None or principled.get("micro_bevel_applied"):
            continue
        normal_input = principled.inputs.get("Normal")
        if normal_input is None:
            continue
        bevel = tree.nodes.new("ShaderNodeBevel")
        bevel.samples = samples
        bevel.inputs["Radius"].default_value = radius
        # Compose rather than overwrite: a scanned PBR material drives Normal from a Normal
        # Map node, and replacing that link would trade every surface's measured microrelief
        # for an edge highlight.  Feeding it into the Bevel node keeps both.
        if normal_input.is_linked:
            tree.links.new(normal_input.links[0].from_socket, bevel.inputs["Normal"])
        tree.links.new(bevel.outputs["Normal"], normal_input)
        principled["micro_bevel_applied"] = True
        touched += 1
    print(
        f"Micro-bevel: {touched} materials at {radius_pixels} px "
        f"= {radius:.5f} world units ({scale:.5f} world/px)",
        flush=True,
    )
    return touched


# Which materials are foliage. Matched on name because the builders name their materials
# semantically ("crop", "hedge", "leaf") and there is no other marker distinguishing a leaf
# from a wall. Deliberately narrow: translucency on a crate or a paving slab is wrong
# physics and would lighten objects that should stay opaque.
FOLIAGE_MATERIAL_HINTS = (
    "crop",
    "hedge",
    "leaf",
    "foliage",
    "maize",
    "grass",
    "plant",
    "tassel",
    "bush",
    "fern",
)

# How much of the shading is transmitted rather than reflected. Real leaves transmit
# roughly 5-20% of incident light depending on species and thickness; the visible effect
# from a nadir camera is that a sunlit canopy glows from within instead of reading as
# painted cardboard. Kept at the low end because the transmitted component also washes out
# the shadow structure that makes maze walls legible.
FOLIAGE_TRANSLUCENCY = 0.16


def apply_foliage_translucency(family: str, strength: float = FOLIAGE_TRANSLUCENCY) -> int:
    """Let light through leaves instead of stopping at them.

    TIER 3, and the one item on that list with no implementation at all. Every foliage
    material in this renderer is an opaque Principled BSDF, so a leaf is lit only from the
    side the sun is on. Real leaves are thin and lit THROUGH: a canopy photographed from
    above glows where the sun is behind the blades, and that glow is a large part of what
    separates a photograph of a crop from a render of one. No amount of edge wear or extra
    geometry substitutes for it, because it is a missing light transport path rather than a
    missing surface detail.

    The existing shader is WRAPPED, not replaced -- a Mix Shader puts a Translucent BSDF
    behind whatever the material already had, so PBR maps, wear and instance jitter all
    survive. The translucent tint is read from the material's own base colour so a green
    leaf transmits green; a fixed tint would recolour every foliage material to one hue.

    Args:
        family: VBVR family id, used to protect colour-answer families.
        strength: Mix factor toward the translucent lobe.

    Returns:
        The number of materials modified.
    """
    if family in COLOUR_ANSWER_FAMILIES:
        # Same guard as wear and the lens chain. O-17's answer IS the colour of a region,
        # and transmitted light changes a region's measured hue directly.
        print(f"NOTE: skipping foliage translucency for {family}; its answer is a colour.")
        return 0

    modified = 0
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        lowered = material.name.lower()
        if not any(hint in lowered for hint in FOLIAGE_MATERIAL_HINTS):
            continue
        tree = material.node_tree
        output = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if output is None or not output.inputs["Surface"].links:
            continue
        if material.get("translucency_applied"):
            continue

        link = output.inputs["Surface"].links[0]
        existing_socket = link.from_socket

        # Transmit the material's OWN colour. Read from the Principled when it is an
        # unlinked constant; when a texture drives base colour there is no constant to
        # read, so fall back to a neutral leaf green rather than guessing at the texture.
        principled = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        tint = (0.16, 0.26, 0.09, 1.0)
        if principled is not None and not principled.inputs["Base Color"].links:
            tint = tuple(principled.inputs["Base Color"].default_value)

        translucent = tree.nodes.new("ShaderNodeBsdfTranslucent")
        translucent.location = (output.location.x - 200, output.location.y - 220)
        translucent.inputs["Color"].default_value = tint

        mix = tree.nodes.new("ShaderNodeMixShader")
        mix.location = (output.location.x - 60, output.location.y)
        mix.inputs["Fac"].default_value = strength
        tree.links.new(existing_socket, mix.inputs[1])
        tree.links.new(translucent.outputs["BSDF"], mix.inputs[2])
        tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])

        material["translucency_applied"] = True
        modified += 1

    print(f"NOTE: foliage translucency applied to {modified} material(s) at {strength:.2f}")
    return modified


def add_sun(
    elevation_degrees: float = 54.0, azimuth_degrees: float = 135.0, energy: float = 3.2
) -> None:
    """Add a physically sized sun alongside the HDRI.

    An HDRI alone lights a scene entirely with soft ambience, so nothing casts a crisp
    shadow and every outdoor scene reads as an overcast studio.  The sun's angular
    diameter is what sets penumbra width, and the real one is about half a degree.

    Args:
        elevation_degrees: Sun elevation above the horizon.
        azimuth_degrees: Sun azimuth.
        energy: Irradiance in W/m^2.
    """
    # Outdoors the sun IS the key light; the sky is ambience.  Adding one on top of a
    # scene already lit by an HDRI and two area lights double-exposes it, so the existing
    # lights are demoted first.  MEASURED: without this the frame mean went 71 -> 171.
    for existing in bpy.data.objects:
        if existing.type == "LIGHT" and existing.data.type == "AREA":
            existing.data.energy *= 0.35
    world = bpy.context.scene.world
    if world is not None and world.use_nodes:
        for node in world.node_tree.nodes:
            if node.type == "BACKGROUND":
                node.inputs["Strength"].default_value *= 0.55

    bpy.ops.object.light_add(type="SUN", location=(0.0, 0.0, 12.0))
    sun = bpy.context.object
    sun.name = "sun"
    sun.data.energy = energy
    # 0.526 deg is the sun's real angular diameter; Blender wants radians.
    sun.data.angle = math.radians(0.526)
    elevation = math.radians(elevation_degrees)
    azimuth = math.radians(azimuth_degrees)
    sun.rotation_euler = (math.radians(90.0) - elevation, 0.0, azimuth)


# Families whose answer is carried by a TRANSMISSIVE medium, so the light that reaches the
# camera has passed through the thing being measured rather than bounced off it.
#
# MEASURED 2026-08-31 on the five-family renders, 90th-percentile HSV saturation of the
# frame: the two reflective O-17 carriers read 121 (watercolour paper) and 140 (tie-dye
# fabric); the two transmissive ones read 52 (stained glass) and 63 (lighting gels).  Less
# than half.  The cause is the rig, not the materials: `add_sun` sits at 54 deg elevation on
# the camera's side and the key and fill area lights are both above and in front, so every
# light in the scene is a FRONT light.  A stained-glass roundel front-lit is a dark disc;
# the same roundel with a lamp behind it is the saturated colour the evaluator looks for.
# This is also why `--translucent-foliage` measured null -- correct physics with no light on
# the far side has nothing to transmit.
BACKLIT_FAMILIES = {"O-17", "O-18"}

# Emission strength of the diffuser panel, in W/m^2.  Set so the panel reads as a lit
# surface rather than a blown-out white hole: the transmissive elements sit directly over
# it, so anything higher clips their colour toward white and would corrupt exactly the
# label this is meant to recover.
# MEASURED on the first render: at 2.6 over a half_width * 1.7 panel the table filled the
# frame as a white square and washed the transmissive elements out with it -- only one of
# O-17's three coloured plates was still readable.  That is the failure mode this feature
# was most at risk of: a light table bright enough to raise saturation is also bright enough
# to clip the channels and take the hue with them, on the one family whose LABEL is the hue.
# Dropped to a value that lights the elements from beneath without becoming the subject.
LIGHT_TABLE_EMISSION = 0.9

# Panel size as a multiple of the play-area half-width.  Was 1.7, which made the panel the
# largest bright object in shot; a real light table is the size of the samples on it.
LIGHT_TABLE_SPAN = 0.75

# Minimum gap between the ground and the lowest transmissive surface for a diffuser panel
# to fit underneath.  The panel is 10 mm thick and needs clearance on both sides; below
# this we refuse rather than intersect answer-bearing geometry.  MEASURED: O-17's roundels
# sit at z=0.05 with 0.03 thickness, so their underside is at 0.035 and the panel fits.
LIGHT_TABLE_MIN_CLEARANCE = 0.020


def transmissive_floor() -> float | None:
    """Return the lowest z of any transmissive surface in the scene.

    Found by material response rather than by object name: what matters is whether light
    passes through a thing, and that is exactly what Transmission Weight records.  Name
    matching would miss a carrier a future variant introduces under a different word.

    Returns:
        The minimum world-space z over every mesh using a transmissive material, or None
        if the scene has no transmissive surfaces.
    """
    transmissive_names = set()
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        principled = next(
            (n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None
        )
        if principled is None:
            continue
        weight = principled.inputs.get("Transmission Weight")
        if weight is not None and float(weight.default_value) > 0.1:
            transmissive_names.add(material.name)
    if not transmissive_names:
        return None
    floor: float | None = None
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if not any(
            slot.material is not None and slot.material.name in transmissive_names
            for slot in obj.material_slots
        ):
            continue
        for corner in obj.bound_box:
            z = (obj.matrix_world @ Vector(corner)).z
            floor = z if floor is None else min(floor, z)
    return floor


def add_back_light(family: str, *, energy_scale: float = 1.0) -> dict[str, Any]:
    """Light the scene from behind as well as in front.

    Two distinct fixtures, because "behind" means different things to a near-nadir camera
    depending on what is being lit:

    - A **kicker** on the far side of the subject at low elevation, for every family.  It
      grazes the tops and far edges of upright geometry and separates objects from the
      ground plane -- the third light of the standard three-point rig, and the one this
      renderer has never had.
    - A **light table** for the transmissive families: a thin emissive diffuser slipped
      under the coloured elements, which is what a real stained-glass or gel sample is
      photographed on.  Placed from the MEASURED underside of the transmissive geometry,
      and refused outright if the clearance is not there -- moving an answer-bearing
      element to make room for a light would be the corruption this pipeline exists to
      avoid.

    Args:
        family: VBVR family id.
        energy_scale: Multiplier on both fixtures' power.

    Returns:
        What was actually added, for the render record.
    """
    record: dict[str, Any] = {"kicker": False, "light_table": False}
    half_width = FAMILY_HALF_WIDTH.get(family, 5.0)

    # A SUN, not an area light.  MEASURED on the first render: an area light at
    # half_width * 2.1 behind the subject put a hard-edged bright hemisphere across the
    # ground of every side-view frame -- its own inverse-square pool, photographed.  The
    # earlier O-24 renders, which had no kicker, show no such dome, so the attribution is
    # direct.  A sun has no falloff and therefore cannot produce a pool at all, which is
    # also the physically right model: a kicker is a distant source, not a lamp on a stand.
    #
    # The camera sits on -Y (see setup_camera_and_lights) and the key sun runs at azimuth
    # 135, so azimuth 315 is the opposite side -- behind the subject, raking across it.
    bpy.ops.object.light_add(type="SUN", location=(0.0, 0.0, 14.0))
    kicker = bpy.context.object
    kicker.name = "kicker"
    # Well below add_sun's 1.6-3.2: this separates edges from the ground, it does not
    # relight the scene, and a kicker that reads as a second key is a lighting error.
    kicker.data.energy = 0.85 * energy_scale
    # Far wider than the real sun's 0.526 deg. A rim from a distant window or an overcast
    # sky is soft, and a hard-edged second shadow set would read worse than no kicker.
    kicker.data.angle = math.radians(9.0)
    elevation = math.radians(18.0)
    kicker.rotation_euler = (math.radians(90.0) - elevation, 0.0, math.radians(315.0))
    record["kicker"] = True
    record["kicker_energy"] = kicker.data.energy
    record["kicker_type"] = "SUN"

    if family in BACKLIT_FAMILIES:
        floor = transmissive_floor()
        record["transmissive_floor"] = floor
        if floor is None:
            print(f"NOTE: {family} has no transmissive surfaces; no light table.", flush=True)
        elif floor < LIGHT_TABLE_MIN_CLEARANCE:
            print(
                f"REFUSED: light table for {family} needs {LIGHT_TABLE_MIN_CLEARANCE} of "
                f"clearance, measured {floor:.4f}. Not moving answer geometry to fit a light.",
                flush=True,
            )
        else:
            thickness = 0.010
            panel_z = max(thickness / 2 + 0.002, floor / 2)
            diffuser = bpy.data.materials.new("light_table_diffuser")
            diffuser.use_nodes = True
            tree = diffuser.node_tree
            output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
            emission = tree.nodes.new("ShaderNodeEmission")
            emission.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            emission.inputs["Strength"].default_value = LIGHT_TABLE_EMISSION * energy_scale
            tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
            panel = add_box(
                "light_table",
                (0.0, 0.0, panel_z),
                (half_width * LIGHT_TABLE_SPAN, half_width * LIGHT_TABLE_SPAN, thickness),
                diffuser,
                bevel=0,
            )
            record["light_table"] = True
            record["light_table_z"] = panel_z
            print(
                f"Light table: panel at z={panel_z:.4f} under transmissive floor "
                f"{floor:.4f} ({panel.name})",
                flush=True,
            )
    return record


def mat_principled(
    name: str,
    color: Sequence[float],
    *,
    roughness: float = 0.55,
    metallic: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    emission: Sequence[float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = rgb(color, alpha)
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgb(color, alpha)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = rgb(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        material.surface_render_method = "DITHERED"
    return material


def mat_texture(
    name: str,
    path: Path,
    *,
    roughness: float = 0.72,
    metallic: float = 0.0,
    scale: float = 1.0,
    tint: Sequence[float] | None = None,
) -> bpy.types.Material:
    """Build a textured Principled material.

    Args:
        name: Material name.
        path: Base-colour image.
        roughness: Principled roughness.
        metallic: Principled metallic.
        scale: UV repeat factor.  A material photograph mapped 1:1 across a 10-unit
            surface renders at roughly 10x life size -- billiard felt reads as grass and
            concrete as gravel.  Raising this shrinks the grain to a plausible scale.
        tint: Optional 0-255 RGB multiplied over the texture, to pull an over-bright
            material photograph toward the colour the surface should actually be.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path.resolve()), check_existing=True)
    tex.interpolation = "Linear"
    tex.extension = "REPEAT"
    if scale != 1.0:
        coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (scale, scale, scale)
        links.new(coord.outputs["UV"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    source = tex.outputs["Color"]
    if tint is not None:
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs["Fac"].default_value = 1.0
        mix.inputs["Color2"].default_value = rgb(tint)
        links.new(source, mix.inputs["Color1"])
        source = mix.outputs["Color"]
    links.new(source, bsdf.inputs["Base Color"])
    return material


def mat_pbr(
    name: str,
    folder: Path,
    *,
    scale: float = 1.0,
    tint: Sequence[float] | None = None,
    roughness_boost: float = 1.0,
    normal_strength: float = 1.0,
) -> bpy.types.Material | None:
    """Build a material from a scanned PBR set (colour + roughness + normal).

    A solid-colour Principled surface reads as CG no matter how well lit; measured
    SVBRDFs are the single largest realism factor in the sim-to-real literature
    (replacing them with flat colour costs 8-15 mIoU downstream).  Falls back to None
    when the set is absent so callers can keep their solid-colour material.

    Args:
        name: Material name.
        folder: Directory holding ``*_Color``, ``*_Roughness`` and ``*_NormalGL`` maps.
        scale: UV repeat factor.
        tint: Optional 0-255 RGB multiplied over the base colour.
        roughness_boost: Multiplier on the sampled roughness.
        normal_strength: Normal-map influence.

    Returns:
        The material, or None if the maps are missing.
    """
    folder = Path(folder)
    if not folder.is_dir():
        return None
    maps: dict[str, Path] = {}
    for candidate in sorted(folder.iterdir()):
        # Skip macOS AppleDouble stubs and other dotfiles.  "._Foo_Color.jpg" matches the
        # same filename tokens as the real map, sorts first, and is a 163-byte resource
        # fork -- Blender loads it as a broken image and renders missing-texture magenta.
        if candidate.name.startswith("."):
            continue
        if not candidate.is_file() or candidate.stat().st_size < 1024:
            continue
        lowered = candidate.name.lower()
        for key, token in (
            ("color", "_color"),
            ("roughness", "_roughness"),
            ("normal", "_normalgl"),
        ):
            if token in lowered and key not in maps:
                maps[key] = candidate
    if "color" not in maps:
        return None

    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    links.new(coord.outputs["UV"], mapping.inputs["Vector"])

    def image_node(path: Path, non_color: bool) -> Any:
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path.resolve()), check_existing=True)
        node.extension = "REPEAT"
        if non_color:
            node.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    colour = image_node(maps["color"], False)
    source = colour.outputs["Color"]
    if tint is not None:
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs["Fac"].default_value = 1.0
        mix.inputs["Color2"].default_value = rgb(tint)
        links.new(source, mix.inputs["Color1"])
        source = mix.outputs["Color"]
    links.new(source, bsdf.inputs["Base Color"])

    if "roughness" in maps:
        rough = image_node(maps["roughness"], True)
        if roughness_boost != 1.0:
            scale_node = nodes.new("ShaderNodeMath")
            scale_node.operation = "MULTIPLY"
            scale_node.inputs[1].default_value = roughness_boost
            links.new(rough.outputs["Color"], scale_node.inputs[0])
            links.new(scale_node.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    if "normal" in maps:
        normal = image_node(maps["normal"], True)
        normal_map = nodes.new("ShaderNodeNormalMap")
        normal_map.inputs["Strength"].default_value = normal_strength
        links.new(normal.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def assign_material(obj: bpy.types.Object, material: bpy.types.Material) -> None:
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.append(material)


def add_box(
    name: str,
    location: Sequence[float],
    size: Sequence[float],
    material: bpy.types.Material,
    *,
    bevel: float = 0.05,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    if bevel > 0:
        modifier = obj.modifiers.new("soft_edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    return obj


def add_cylinder(
    name: str,
    location: Sequence[float],
    radius: float,
    depth: float,
    material: bpy.types.Material,
    *,
    vertices: int = 48,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=location
    )
    obj = bpy.context.object
    obj.name = name
    assign_material(obj, material)
    bevel = obj.modifiers.new("soft_edges", "BEVEL")
    bevel.width = min(radius * 0.14, depth * 0.2)
    bevel.segments = 3
    return obj


# ---------------------------------------------------------------------------
# LEGO staging.
#
# A construction-toy domain earns its place here for a reason the abstract families cannot
# match: it is simultaneously highly saturated, hard-edged and geometric -- the visual
# register the ABSTRACT frames already sit in -- while being an unambiguously real,
# photographed, mass-produced object with enormous coverage in any video model's
# pretraining.  Every other natural staging we have built moves away from the abstract
# frame's look to buy realism.  This one keeps the look and buys realism anyway, which
# makes it the cheapest domain transfer in the set and a useful control against the
# hypothesis that our gains come from "looking more like a photograph" in general.
#
# The proportions below are the real part numbers in millimetres.  They matter more than
# the materials do: "reads as LEGO" is carried almost entirely by stud pitch relative to
# brick size, and getting that ratio wrong produces something that reads as generic
# knobbly plastic no matter how good the ABS shader is.
LEGO_STUD_PITCH_MM = 8.0
LEGO_STUD_DIAMETER_MM = 4.8
LEGO_STUD_HEIGHT_MM = 1.8

# Ratios, which is how they are actually used: everything is expressed against the stud
# pitch so a caller only has to decide how big one stud is in world units.
LEGO_STUD_RADIUS_RATIO = LEGO_STUD_DIAMETER_MM / LEGO_STUD_PITCH_MM / 2.0
LEGO_STUD_HEIGHT_RATIO = LEGO_STUD_HEIGHT_MM / LEGO_STUD_PITCH_MM

# ABS is injection-moulded and glossy but not a mirror, and it is not metallic at all.
# These two constants are what separate it from the "shiny plastic" default.
LEGO_ABS_ROUGHNESS = 0.22

# The classic palette, in the same 0-255 convention every other colour in this file uses.
# Note rgb() divides by 255 with no sRGB->linear conversion, so these are LINEAR values and
# read lighter on screen than the same numbers would in an image editor -- the whole file is
# authored in that space and these follow it.
LEGO_COLOURS: tuple[tuple[int, int, int], ...] = (
    (196, 40, 28),  # red
    (13, 105, 172),  # blue
    (245, 205, 48),  # yellow
    (75, 151, 74),  # green
    (242, 243, 242),  # white
    (27, 42, 52),  # black
    (218, 133, 65),  # orange
)


def lego_material(name: str, colour: Sequence[int], *, transmissive: bool = False):
    """A moulded-ABS material in the LEGO register.

    Args:
        name: Material name.
        colour: Base colour, 0-255.
        transmissive: True for the translucent parts, which are the same ABS with a
            transmission weight rather than a different plastic.

    Returns:
        The material.
    """
    if transmissive:
        return mat_principled(
            name,
            colour,
            roughness=0.10,
            transmission=0.86,
            alpha=1.0,
        )
    return mat_principled(name, colour, roughness=LEGO_ABS_ROUGHNESS)


def add_lego_studs(
    name: str,
    centre: Sequence[float],
    top_z: float,
    span: Sequence[float],
    material,
    pitch: float,
    *,
    max_studs: int = 600,
) -> list[bpy.types.Object]:
    """Cover a box's top face with studs on the real 8 mm pitch.

    Top faces only, deliberately: every caller here stages for a camera that is above the
    subject, and a side-face variant would be an untested code path shipped for symmetry.

    Args:
        name: Base name for the studs.
        centre: (x, y) centre of the face in world space.
        top_z: World z of the face the studs sit on.
        span: (width, depth) of the face in world units.
        material: Stud material, normally the same one as the body.
        pitch: Stud pitch in world units. Everything else is derived from it.
        max_studs: Refuse to emit more than this. A full baseplate at fine pitch is
            thousands of cylinders, and BVH build time is not free.

    Returns:
        The stud objects, so a caller can parent them to the body.
    """
    count_u = max(1, int(round(span[0] / pitch)))
    count_v = max(1, int(round(span[1] / pitch)))
    if count_u * count_v > max_studs:
        # Coarsen rather than truncate: a partially studded face is a visible defect, a
        # slightly-too-large stud is not.
        #
        # But coarsening CHANGES THE PITCH, and pitch is the one proportion that makes this
        # domain read as itself -- a baseplate whose studs sit at a different spacing from
        # the bricks standing on it is not a baseplate.  COMPUTED for O-24's actual
        # geometry: the plate wants 31x18 = 558 studs, so a 420 cap would have coarsened by
        # sqrt(558/420) = 1.15 and put the plate's studs 15% wider than the bricks'.  Every
        # caller whose pitch must match another object's therefore passes a cap above what
        # it needs, and this warns when one does not.
        factor = math.sqrt(count_u * count_v / max_studs)
        print(
            f"WARN: {name} studs coarsened by x{factor:.2f} to stay under {max_studs}; "
            f"pitch no longer matches any object sharing it.",
            flush=True,
        )
        count_u = max(1, int(count_u / factor))
        count_v = max(1, int(count_v / factor))
    step_u = span[0] / count_u
    step_v = span[1] / count_v
    radius = pitch * LEGO_STUD_RADIUS_RATIO
    height = pitch * LEGO_STUD_HEIGHT_RATIO
    studs: list[bpy.types.Object] = []
    for iu in range(count_u):
        u = centre[0] - span[0] / 2 + step_u * (iu + 0.5)
        for iv in range(count_v):
            v = centre[1] - span[1] / 2 + step_v * (iv + 0.5)
            studs.append(
                add_cylinder(
                    f"{name}_stud_{iu}_{iv}",
                    (u, v, top_z + height / 2),
                    radius,
                    height,
                    material,
                    vertices=12,
                )
            )
    return studs


def add_sphere(
    name: str,
    location: Sequence[float],
    radius: float,
    material: bpy.types.Material,
    *,
    scale: Sequence[float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=40, ring_count=24, radius=radius, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = tuple(scale)
    bpy.ops.object.shade_smooth()
    assign_material(obj, material)
    return obj


def add_segment(
    name: str,
    start: Sequence[float],
    end: Sequence[float],
    radius: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    a = Vector(start)
    b = Vector(end)
    delta = b - a
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32, radius=radius, depth=delta.length, location=(a + b) / 2
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    assign_material(obj, material)
    return obj


def add_arrow(
    name: str,
    start_xy: Sequence[float],
    direction_xy: Sequence[float],
    length: float,
    material: bpy.types.Material,
    z: float = 0.08,
) -> list[bpy.types.Object]:
    direction = Vector((direction_xy[0], direction_xy[1], 0.0)).normalized()
    start = Vector((start_xy[0], start_xy[1], z))
    tip = start + direction * length
    shaft_end = start + direction * length * 0.78
    shaft = add_segment(name + "_shaft", start, shaft_end, 0.035, material)
    bpy.ops.mesh.primitive_cone_add(
        vertices=32, radius1=0.12, radius2=0.0, depth=0.28, location=tip - direction * 0.14
    )
    cone = bpy.context.object
    cone.name = name + "_head"
    cone.rotation_mode = "QUATERNION"
    cone.rotation_quaternion = direction.to_track_quat("Z", "Y")
    assign_material(cone, material)
    return [shaft, cone]


def add_launch_implement(
    variant: str,
    start_xy: Sequence[float],
    direction_xy: Sequence[float],
    ball_radius: float,
) -> list[bpy.types.Object]:
    """Build the object that indicates the launch direction, in-domain.

    Replaces the abstract velocity arrow.  The implement is placed behind the moving object
    along the reversed launch vector, so it points at it exactly the way the arrow pointed
    away from it.  It never overlaps the object or the travel path, and it is whatever that
    domain actually uses to start the motion: a cue, a plunger, a dock, a ball return.

    Args:
        variant: O-15 variant id.
        start_xy: Start centre in world XY.
        direction_xy: Unit launch direction in world XY.
        ball_radius: Object radius in world units, used for standoff.

    Returns:
        The objects making up the implement, for per-frame visibility control.
    """
    direction = Vector((direction_xy[0], direction_xy[1], 0.0)).normalized()
    normal = Vector((-direction.y, direction.x, 0.0))
    objects: list[bpy.types.Object] = []

    if variant == "billiards_table":
        shaft = mat_principled("cue_shaft", (222, 196, 148), roughness=0.30)
        butt = mat_principled("cue_butt", (54, 30, 18), roughness=0.38)
        tip = mat_principled("cue_tip", (78, 104, 142), roughness=0.72)
        base = Vector((start_xy[0], start_xy[1], ball_radius)) - direction * (ball_radius + 0.10)
        objects.append(add_segment("cue_tip", base, base - direction * 0.07, 0.032, tip))
        objects.append(
            add_segment("cue_shaft", base - direction * 0.07, base - direction * 2.35, 0.038, shaft)
        )
        objects.append(
            add_segment("cue_butt", base - direction * 2.35, base - direction * 3.45, 0.055, butt)
        )
    elif variant == "pinball_playfield":
        rod = mat_principled("plunger_rod", (196, 200, 208), roughness=0.16, metallic=0.9)
        knob = mat_principled("plunger_knob", (168, 26, 30), roughness=0.30)
        spring = mat_principled("plunger_spring", (128, 132, 140), roughness=0.28, metallic=0.8)
        base = Vector((start_xy[0], start_xy[1], ball_radius)) - direction * (ball_radius + 0.06)
        objects.append(add_segment("plunger_rod", base, base - direction * 1.85, 0.055, rod))
        for index in range(7):
            centre = base - direction * (0.45 + index * 0.16)
            objects.append(
                add_cylinder(
                    f"plunger_coil_{index}",
                    (centre.x, centre.y, centre.z),
                    0.13,
                    0.05,
                    spring,
                    vertices=24,
                )
            )
        head = base - direction * 2.05
        objects.append(add_sphere("plunger_knob", (head.x, head.y, head.z), 0.17, knob))
    elif variant == "robot_vacuum":
        # The charging dock: a low base station with a contact plate and a status LED, sat
        # against the wall behind the vacuum.  A vacuum leaving its dock is exactly how this
        # motion starts in the real footage.
        shell = mat_principled("dock_shell", (48, 50, 54), roughness=0.42)
        plate = mat_principled("dock_plate", (190, 194, 200), roughness=0.24, metallic=0.7)
        led = mat_principled(
            "dock_led",
            (80, 220, 140),
            roughness=0.3,
            emission=(60, 200, 130),
            emission_strength=3.0,
        )
        centre = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.34)
        objects.append(
            add_box("dock_base", (centre.x, centre.y, 0.035), (0.52, 0.42, 0.07), shell, bevel=0.02)
        )
        back = centre - direction * 0.16
        objects.append(
            add_box("dock_back", (back.x, back.y, 0.17), (0.16, 0.40, 0.34), shell, bevel=0.03)
        )
        objects.append(
            add_box(
                "dock_contacts", (centre.x, centre.y, 0.075), (0.10, 0.20, 0.02), plate, bevel=0.005
            )
        )
        objects.append(
            add_cylinder("dock_led", (back.x, back.y, 0.30), 0.035, 0.02, led, vertices=14)
        )
    elif variant == "bowling_lane":
        # The ball return: a chromed rack with two rails and a waiting spare ball.
        rail = mat_principled("return_rail", (186, 190, 196), roughness=0.2, metallic=0.85)
        spare = mat_principled("spare_ball", (32, 34, 46), roughness=0.12)
        centre = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.52)
        for side in (-1.0, 1.0):
            offset = normal * side * (ball_radius * 0.92)
            objects.append(
                add_segment(
                    f"return_rail_{side:+.0f}",
                    centre + offset - direction * 1.30,
                    centre + offset + direction * 0.30,
                    0.040,
                    rail,
                )
            )
        back = centre - direction * 0.95
        objects.append(
            add_sphere(
                "spare_ball", (back.x, back.y, ball_radius * 0.92), ball_radius * 0.92, spare
            )
        )
    elif variant == "squash_court":
        frame = mat_principled("racket_frame", (28, 30, 36), roughness=0.32)
        strings = mat_principled("racket_strings", (232, 230, 224), roughness=0.5)
        grip = mat_principled("racket_grip", (60, 52, 44), roughness=0.7)
        head = Vector((start_xy[0], start_xy[1], 0.05)) - direction * (ball_radius + 0.46)
        for index in range(20):
            angle = index * math.tau / 20
            offset = normal * math.cos(angle) * 0.30 + direction * math.sin(angle) * 0.44
            objects.append(add_sphere(f"racket_rim_{index}", tuple(head + offset), 0.038, frame))
        objects.append(
            add_cylinder("racket_face", (head.x, head.y, head.z), 0.30, 0.02, strings, vertices=24)
        )
        objects.append(
            add_segment(
                "racket_shaft", head - direction * 0.40, head - direction * 1.55, 0.035, grip
            )
        )
    elif variant == "ice_rink":
        blade = mat_principled("stick_blade", (34, 36, 40), roughness=0.4)
        shaft = mat_principled("stick_shaft", (168, 132, 82), roughness=0.42)
        base = Vector((start_xy[0], start_xy[1], 0.06)) - direction * (ball_radius + 0.16)
        objects.append(
            add_box("stick_blade", (base.x, base.y, 0.06), (0.62, 0.10, 0.12), blade, bevel=0.02)
        )
        objects.append(
            add_segment(
                "stick_shaft", base - direction * 0.20, base - direction * 2.4, 0.045, shaft
            )
        )
    elif variant == "foosball_pitch":
        rod = mat_principled("foos_rod", (198, 202, 208), roughness=0.2, metallic=0.9)
        figure = mat_principled("foos_figure", (196, 42, 46), roughness=0.4)
        base = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.30)
        objects.append(
            add_segment("foos_rod", base + normal * 3.4, base - normal * 3.4, 0.045, rod)
        )
        for offset in (-1.6, 0.0, 1.6):
            centre = base + normal * offset
            objects.append(
                add_box(
                    f"foos_figure_{offset}",
                    (centre.x, centre.y, 0.20),
                    (0.16, 0.20, 0.40),
                    figure,
                    bevel=0.05,
                )
            )
    elif variant == "bumper_car_arena":
        rail = mat_principled("gate_rail", (198, 176, 60), roughness=0.36, metallic=0.5)
        post = mat_principled("gate_post", (58, 60, 66), roughness=0.5)
        centre = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.55)
        for side in (-1.0, 1.0):
            edge = centre + normal * side * 0.62
            objects.append(
                add_segment(
                    f"gate_post_{side:+.0f}", edge, edge + Vector((0, 0, 0.66)), 0.055, post
                )
            )
        objects.append(
            add_segment(
                "gate_rail",
                centre + normal * 0.62 + Vector((0, 0, 0.60)),
                centre - normal * 0.62 + Vector((0, 0, 0.60)),
                0.045,
                rail,
            )
        )
    elif variant == "factory_floor":
        # A pneumatic kicker: cylinder body, rod and face plate, sat behind the tote on
        # the reversed launch vector -- the thing that actually starts the motion here.
        body = mat_principled("kicker_body", (120, 126, 134), roughness=0.36, metallic=0.75)
        rod = mat_principled("kicker_rod", (208, 212, 218), roughness=0.14, metallic=0.9)
        face = mat_principled("kicker_face", (188, 92, 30), roughness=0.52)
        base = Vector((start_xy[0], start_xy[1], 0.16)) - direction * (ball_radius + 0.08)
        objects.append(add_box("kicker_face", base - direction * 0.06, (0.08, 0.34, 0.20), face))
        objects.append(
            add_segment("kicker_rod", base - direction * 0.09, base - direction * 0.52, 0.032, rod)
        )
        objects.append(
            add_segment("kicker_body", base - direction * 0.52, base - direction * 1.12, 0.11, body)
        )
        for side in (-1.0, 1.0):
            mount = base - direction * 1.18 + normal * side * 0.16
            objects.append(
                add_box(
                    f"kicker_mount_{side:+.0f}", (mount.x, mount.y, 0.05), (0.34, 0.16, 0.10), body
                )
            )
    elif variant == "parcel_sorter":
        # An infeed chute: two steel side plates funnelling onto the sorter deck.
        plate = mat_principled("chute_plate", (150, 154, 162), roughness=0.34, metallic=0.65)
        centre = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.40)
        for side in (-1.0, 1.0):
            near = centre + normal * side * (ball_radius + 0.10)
            far = centre + normal * side * (ball_radius + 0.62) - direction * 1.30
            objects.append(
                add_segment(
                    f"chute_wall_{side:+.0f}",
                    near + Vector((0, 0, 0.14)),
                    far + Vector((0, 0, 0.14)),
                    0.055,
                    plate,
                )
            )
        objects.append(
            add_box(
                "chute_lip",
                (centre.x, centre.y, 0.03),
                (0.5, ball_radius * 2.4, 0.06),
                plate,
                bevel=0.02,
            )
        )
    else:  # air_hockey_table
        body = mat_principled("mallet_body", (196, 38, 42), roughness=0.34)
        grip = mat_principled("mallet_grip", (32, 32, 36), roughness=0.55)
        centre = Vector((start_xy[0], start_xy[1], 0.0)) - direction * (ball_radius + 0.30)
        objects.append(
            add_cylinder("mallet_body", (centre.x, centre.y, 0.10), 0.30, 0.14, body, vertices=48)
        )
        objects.append(
            add_cylinder("mallet_grip", (centre.x, centre.y, 0.24), 0.11, 0.20, grip, vertices=32)
        )
    return objects


def set_objects_visible(objects: Iterable[bpy.types.Object], visible: bool) -> None:
    for obj in objects:
        obj.hide_render = not visible
        obj.hide_viewport = not visible


def add_floor(
    texture_path: Path, *, roughness: float = 0.72, metallic: float = 0.0
) -> bpy.types.Object:
    material = mat_texture(
        "photographic_floor", texture_path, roughness=roughness, metallic=metallic
    )
    return add_box("textured_ground", (0, 0, -0.08), (10.8, 10.8, 0.12), material, bevel=0.02)


def hdri_white_balance_gains(image: bpy.types.Image) -> tuple[float, float, float]:
    """Per-channel gains that neutralise an environment map's own colour cast.

    The map is equirectangular, so each row of pixels subtends a solid angle proportional
    to sin(theta); weighting by that is what makes this the integrated illuminant rather
    than a plain pixel average, which over-counts the poles.

    Gains are normalised to preserve mean energy, so this changes the colour of the light
    and not its amount.

    Args:
        image: The loaded environment texture.

    Returns:
        (r, g, b) multipliers.
    """
    width, height = image.size
    buffer = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(buffer)
    pixels = buffer.reshape(height, width, 4)[..., :3]
    theta = (np.arange(height, dtype=np.float64) + 0.5) / height * np.pi
    weight = np.sin(theta)[:, None, None]
    mean = (pixels * weight).sum(axis=(0, 1)) / (weight.sum() * width)
    mean = np.maximum(mean, 1e-6)
    gains = mean.mean() / mean
    return tuple(float(g) for g in gains)


def setup_world_hdri(
    variant: str,
    hdri_root: Path | None,
    strength: float,
    *,
    dark: bool = False,
) -> str | None:
    """Light the scene from a captured environment map.

    Args:
        variant: Variant id, used to select the environment.
        hdri_root: Directory holding the .hdr files, or None to keep a flat world.
        strength: Background node strength multiplier.
        dark: Dim the environment for the optical-bench scenes.

    Returns:
        The HDRI filename that was applied, or None if no map was loaded.
    """
    world = bpy.context.scene.world
    name = HDRI_FOR_VARIANT.get(variant)
    if hdri_root is None or name is None:
        world.use_nodes = False
        world.color = (0.004, 0.006, 0.01) if dark else (0.035, 0.035, 0.035)
        return None
    path = Path(hdri_root) / name
    if not path.is_file():
        print(f"WARN: HDRI not found, falling back to flat world: {path}", flush=True)
        world.use_nodes = False
        world.color = (0.004, 0.006, 0.01) if dark else (0.035, 0.035, 0.035)
        return None

    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    background = tree.nodes.new("ShaderNodeBackground")
    environment = tree.nodes.new("ShaderNodeTexEnvironment")
    environment.image = bpy.data.images.load(str(path), check_existing=True)
    output = tree.nodes.new("ShaderNodeOutputWorld")
    calibration = HDRI_STRENGTH_FOR_VARIANT.get(variant, 1.0)
    # The dark-scene dimming was tuned against the old tight frame.  The wider per-family
    # framing brings in more unlit bench, which pulled the optical-bench scene to a mean
    # luminance of 40/255 -- legible, but below the band a reviewer should have to squint at.
    background.inputs["Strength"].default_value = strength * calibration * (0.42 if dark else 1.0)
    if WHITE_BALANCE:
        gains = hdri_white_balance_gains(environment.image)
        balance = tree.nodes.new("ShaderNodeVectorMath")
        balance.operation = "MULTIPLY"
        balance.inputs[1].default_value = gains
        tree.links.new(environment.outputs["Color"], balance.inputs[0])
        tree.links.new(balance.outputs["Vector"], background.inputs["Color"])
        WHITE_BALANCE_GAINS[variant] = gains
    else:
        tree.links.new(environment.outputs["Color"], background.inputs["Color"])
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    return name


def apply_view_transform(family: str) -> None:
    """Select a view transform that does not corrupt the family's answer.

    AgX desaturates and hue-shifts toward white at high intensity.  Where the answer
    IS a colour, that silently moves the measured hue away from the pigment albedo,
    so those families render through a neutral transform at 16-bit depth instead.

    Args:
        family: VBVR family id.
    """
    scene = bpy.context.scene
    if family in COLOUR_ANSWER_FAMILIES:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.render.image_settings.color_depth = "16"
    else:
        # Must reset explicitly: the view transform is scene state that persists across
        # items in one Blender process, so a colour-answer family rendered earlier would
        # otherwise leak "Standard" into every family after it and make output depend on
        # render order.
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except TypeError:
            scene.view_settings.look = "Medium High Contrast"
        scene.render.image_settings.color_depth = "8"


@dataclass
class LightingConfig:
    """Scene lighting settings, set once from CLI args.

    Attributes:
        hdri_root: Directory of .hdr environment maps, or None for a flat world.
        hdri_strength: Background strength multiplier.
        key_energy: Area-light power for contact shadows.
    """

    hdri_root: Path | None = None
    pbr_root: Path | None = None
    hdri_strength: float = 1.0
    key_energy: float = 120.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "hdri_root": str(self.hdri_root) if self.hdri_root else None,
            "pbr_root": str(self.pbr_root) if self.pbr_root else None,
            "hdri_strength": self.hdri_strength,
            "key_energy": self.key_energy,
        }


LIGHTING = LightingConfig()


@dataclass
class CameraConfig:
    """Camera settings, set once from CLI args.

    Attributes:
        mode: "ortho" preserves the exact metadata-pixel mapping; "perspective" is
            in-distribution for natural video but requires ground truth to be
            re-derived through the recorded matrix.
        tilt_degrees: Tilt away from straight down.
        distance: Camera distance from the origin.
        focal_mm: Focal length on a 36 mm sensor.
        depth_of_field: Enable a physical aperture.
        fstop: Aperture when depth_of_field is on.
        scene_detail: "diagram" keeps the original primitive staging; "real" builds
            full scene furniture around the untouched play area.
        family: Family currently being built, used to pick the framing.
    """

    mode: str = "ortho"
    tilt_degrees: float = 18.0
    distance: float = 0.0
    focal_mm: float = 62.0
    depth_of_field: bool = False
    fstop: float = 5.6
    scene_detail: str = "diagram"
    family: str = ""

    def working_distance(self) -> float:
        """Camera distance, derived from the family's framing unless set explicitly.

        Returns:
            Distance from the origin in world units.
        """
        if self.distance > 0:
            return self.distance
        half_width = FAMILY_HALF_WIDTH.get(self.family, 5.0)
        # Half the horizontal field of view is atan((sensor/2) / focal), so the distance
        # that puts half_width at the frame edge is half_width * focal / (sensor/2).
        return half_width * self.focal_mm / 18.0

    def to_dict(self) -> dict[str, Any]:
        data = {
            "mode": self.mode,
            "scene_detail": self.scene_detail,
        }
        if self.mode == "perspective":
            data.update(
                tilt_degrees=self.tilt_degrees,
                distance=round(self.working_distance(), 4),
                distance_explicit=self.distance > 0,
                frame_half_width=FAMILY_HALF_WIDTH.get(self.family),
                focal_mm=self.focal_mm,
                sensor_width_mm=36.0,
                depth_of_field=self.depth_of_field,
                fstop=self.fstop if self.depth_of_field else None,
            )
        return data


CAMERA = CameraConfig()


def setup_camera_and_lights(
    *,
    variant: str = "",
    dark: bool = False,
    ortho_scale: float = 11.2,
    key_scale: float = 1.0,
) -> None:
    if CAMERA.mode == "perspective":
        # A near-overhead perspective view with a long lens: real cameras never produce an
        # orthographic projection, so ortho is a diagram projection that is out of
        # distribution for a natural-video prior no matter how good the materials are.
        # The tilt is kept small and the focal length long so the layout stays readable
        # and foreshortening stays mild.
        tilt = math.radians(CAMERA.tilt_degrees)
        distance = CAMERA.working_distance()
        camera_location = (
            0.0,
            -math.sin(tilt) * distance,
            math.cos(tilt) * distance,
        )
        bpy.ops.object.camera_add(location=camera_location)
        camera = bpy.context.object
        camera.data.type = "PERSP"
        camera.data.lens = CAMERA.focal_mm
        camera.data.sensor_width = 36.0
        camera.rotation_euler = (tilt, 0.0, 0.0)
        if CAMERA.depth_of_field:
            camera.data.dof.use_dof = True
            camera.data.dof.focus_distance = distance
            camera.data.dof.aperture_fstop = CAMERA.fstop
    else:
        bpy.ops.object.camera_add(location=(0.0, 0.0, 13.5))
        camera = bpy.context.object
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = ortho_scale
        # Blender cameras look down their local -Z axis, so the identity rotation is
        # the exact top-down view we want here.
        camera.rotation_euler = (0.0, 0.0, 0.0)
    # Blender's AUTO sensor fit sizes the frame by its LARGER dimension, so widening to
    # 1280x720 would keep the horizontal extent and crop the play area off the top and
    # bottom -- silently removing part of the task. Fitting vertically instead keeps the
    # framing every family was calibrated against and spends the extra width on scene
    # furniture. This also preserves ortho_scale's meaning: under VERTICAL it maps to the
    # frame height, which is the axis the per-family projection was measured on.
    scene_render = bpy.context.scene.render
    if scene_render.resolution_x != scene_render.resolution_y:
        camera.data.sensor_fit = "VERTICAL"
        # ...and sensor_HEIGHT then governs, which defaults to 24 mm while
        # working_distance() sizes the camera against 36 mm (`half_width * focal / 18.0`,
        # where 18 is half of 36). The two disagreed by exactly 24/36, so the vertical
        # field was two thirds of the framing every family was calibrated for and the play
        # area ran off the top and bottom -- the crop this block was written to PREVENT.
        #
        # COMPUTED for O-15 at the shipped 1280x720: working distance 19.289, visible half
        # extent 5.600 on a 36 mm axis but 3.733 on a 24 mm one. Its answer sits at world
        # y = +4.616, between the two -- so the ball's final position, which IS the answer
        # and is what the final frame is scored on, was outside the rendered frame. Verified
        # on renders predating this branch: bowling_lane's final frame has no ball in it.
        camera.data.sensor_height = 36.0
    bpy.context.scene.camera = camera

    setup_world_hdri(variant, LIGHTING.hdri_root, LIGHTING.hdri_strength, dark=dark)

    # With image-based lighting carrying ambient, the two area lights drop from 800W
    # (which was compensating for a near-black world) to a soft key whose only job is
    # a plausible contact shadow.  Shadow softness is the one lighting factor
    # Rademacher measured as significant, saturating around a 5.2 deg penumbra.
    strength = LIGHTING.key_energy * (0.78 if dark else 1.0) * key_scale
    for name, loc, energy, size in (
        ("key", (-4.5, -3.0, 9.0), strength, 7.0),
        ("fill", (4.5, 2.5, 7.0), strength * 0.55, 6.0),
    ):
        bpy.ops.object.light_add(type="AREA", location=loc)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_mode = "QUATERNION"
        light.rotation_quaternion = (Vector((0, 0, 0)) - light.location).to_track_quat("-Z", "Y")
        # Cycles renders an area light as a visible bright panel when it falls inside the
        # frustum.  These sat safely outside the old tight frame; the wider per-family
        # framing brings them into shot, so they are hidden from camera rays.  The light
        # they cast is unchanged -- only the photograph of the fixture goes away.
        light.visible_camera = False
    # The world is owned by setup_world_hdri above; do not overwrite it here.


def g12_path(parameters: dict[str, Any]) -> list[tuple[int, int]]:
    rewards = {int(item["id"]): tuple(item["position"]) for item in parameters["rewards"]}
    visit = (
        [tuple(parameters["start"])]
        + [rewards[int(index)] for index in parameters["reward_order"]]
        + [tuple(parameters["end"])]
    )
    cells = [visit[0]]
    for target in visit[1:]:
        row, col = cells[-1]
        while col != target[1]:
            col += 1 if target[1] > col else -1
            cells.append((row, col))
        while row != target[0]:
            row += 1 if target[0] > row else -1
            cells.append((row, col))
    return cells


def g12_timeline(parameters: dict[str, Any]) -> list[tuple[tuple[float, float], set[int]]]:
    path = g12_path(parameters)
    remaining = {int(item["id"]): tuple(item["position"]) for item in parameters["rewards"]}
    hold = 10
    interpolation = 4
    target_frames = 96
    movement = (len(path) - 1) * interpolation
    if hold * 2 + movement > target_frames * 1.1:
        interpolation = max(2, (target_frames - 2 * hold) // (len(path) - 1))
        movement = (len(path) - 1) * interpolation
    if hold * 2 + movement < target_frames * 0.9:
        hold = max(6, (target_frames - movement) // 2)

    result: list[tuple[tuple[float, float], set[int]]] = []
    result.extend([(tuple(map(float, path[0])), set(remaining))] * hold)
    for previous, current in zip(path, path[1:]):
        collected = {idx for idx, pos in remaining.items() if pos == current}
        for step in range(interpolation):
            alpha = (step + 1) / interpolation
            position = (
                previous[0] * (1 - alpha) + current[0] * alpha,
                previous[1] * (1 - alpha) + current[1] * alpha,
            )
            visible = set(remaining)
            if step == interpolation - 1:
                visible -= collected
            result.append((position, visible))
        for idx in collected:
            remaining.pop(idx, None)
    result.extend([(tuple(map(float, path[-1])), set())] * hold)
    return result


def make_car(
    name: str, color: Sequence[float], length: float, width: float
) -> list[bpy.types.Object]:
    """Build a car readable from directly overhead.

    Seen from a top-down camera a car is a bonnet, a glazed cabin, a boot and four tyres
    poking past the body sides.  Those four cues are what make the silhouette read as a
    vehicle rather than a rounded box, so they are what this models.

    Args:
        name: Base object name.
        color: Body 0-255 RGB.
        length: Overall length in world units.
        width: Overall width in world units.

    Returns:
        The objects making up the car.
    """
    body_mat = mat_principled(f"{name}_paint", color, roughness=0.22, metallic=0.35)
    glass = mat_principled(f"{name}_glass", (34, 44, 54), roughness=0.08, metallic=0.2, alpha=0.72)
    tyre = mat_principled(f"{name}_tyre", (26, 26, 28), roughness=0.85)
    trim = mat_principled(f"{name}_trim", (188, 192, 198), roughness=0.28, metallic=0.7)
    parts = [
        add_box(f"{name}_body", (0, 0, 0.135), (length, width, 0.20), body_mat, bevel=0.055),
        add_box(
            f"{name}_cabin",
            (-length * 0.04, 0, 0.255),
            (length * 0.46, width * 0.84, 0.11),
            body_mat,
            bevel=0.045,
        ),
        add_box(
            f"{name}_glazing",
            (-length * 0.04, 0, 0.315),
            (length * 0.40, width * 0.74, 0.02),
            glass,
            bevel=0.01,
        ),
        add_box(
            f"{name}_windscreen",
            (length * 0.20, 0, 0.268),
            (length * 0.13, width * 0.72, 0.02),
            glass,
            bevel=0.01,
        ),
        add_box(
            f"{name}_rear_glass",
            (-length * 0.28, 0, 0.268),
            (length * 0.11, width * 0.68, 0.02),
            glass,
            bevel=0.01,
        ),
    ]
    for sx in (-1, 1):
        parts.append(
            add_box(
                f"{name}_lamp",
                (sx * length * 0.47, 0, 0.15),
                (0.03, width * 0.66, 0.06),
                trim,
                bevel=0.01,
            )
        )
        for sy in (-1, 1):
            parts.append(
                add_cylinder(
                    f"{name}_wheel",
                    (sx * length * 0.31, sy * width * 0.50, 0.085),
                    0.085,
                    width * 0.10,
                    tyre,
                    vertices=16,
                )
            )
    return parts


def make_robot(variant: str) -> list[bpy.types.Object]:
    """Build the agent that traverses the lattice, in the variant's own domain."""
    dark = mat_principled("agent_dark", (35, 42, 48), roughness=0.32, metallic=0.6)
    silver = mat_principled("agent_silver", (150, 165, 172), roughness=0.25, metallic=0.8)
    amber = mat_principled("agent_amber", (245, 150, 20), roughness=0.28)
    objects: list[bpy.types.Object] = []

    if variant == "car_park":
        # A flatbed recovery truck: cab, tilted deck, winch post.
        objects.extend(make_car("recovery_cab", (232, 196, 40), 0.46, 0.40))
        objects.append(
            add_box("recovery_deck", (-0.36, 0, 0.20), (0.62, 0.42, 0.07), amber, bevel=0.02)
        )
        objects.append(add_segment("winch_post", (-0.10, 0, 0.24), (-0.10, 0, 0.44), 0.035, dark))
    elif variant == "container_slots":
        # A terminal tractor: short cab, long chassis, twin rear axles.
        objects.append(
            add_box("tractor_chassis", (0, 0, 0.12), (0.92, 0.34, 0.12), dark, bevel=0.03)
        )
        objects.append(
            add_box("tractor_cab", (0.24, 0, 0.30), (0.34, 0.36, 0.28), amber, bevel=0.05)
        )
        objects.append(
            add_box(
                "tractor_glass",
                (0.24, 0, 0.44),
                (0.28, 0.30, 0.02),
                mat_principled("tractor_glass", (36, 46, 56), roughness=0.1, alpha=0.7),
                bevel=0.01,
            )
        )
        for sx in (0.26, -0.16, -0.34):
            for sy in (-1, 1):
                objects.append(
                    add_cylinder(
                        "tractor_wheel", (sx, sy * 0.19, 0.08), 0.08, 0.08, dark, vertices=14
                    )
                )
    elif variant == "seed_tray":
        # A transplanting gripper: a compact head on a short arm, kept low so it never
        # sits between the overhead camera and the cells it is working.
        objects.append(
            add_box("gripper_head", (0, 0, 0.26), (0.30, 0.26, 0.16), silver, bevel=0.03)
        )
        for sy in (-1, 1):
            objects.append(
                add_box(
                    "gripper_finger", (0, sy * 0.09, 0.13), (0.05, 0.03, 0.18), dark, bevel=0.01
                )
            )
        objects.append(add_cylinder("gripper_pilot", (0, 0, 0.36), 0.05, 0.05, amber, vertices=16))
    elif variant == "solar_farm":
        # A panel-cleaning robot: a low brush unit spanning the panel width.
        objects.append(
            add_box("cleaner_body", (0, 0, 0.10), (0.26, 0.78, 0.12), silver, bevel=0.03)
        )
        objects.append(
            add_cylinder("cleaner_brush", (0.14, 0, 0.06), 0.055, 0.76, dark, vertices=16)
        )
        bpy.data.objects["cleaner_brush"].rotation_euler = (math.pi / 2, 0, 0)
        objects.append(
            add_cylinder("cleaner_beacon", (-0.09, 0, 0.19), 0.045, 0.06, amber, vertices=14)
        )
    elif variant == "vending_machine":
        # The picker gantry: a vacuum head on a short cross-slide.
        objects.append(add_box("picker_head", (0, 0, 0.24), (0.34, 0.28, 0.14), silver, bevel=0.03))
        objects.append(add_cylinder("picker_cup", (0, 0, 0.13), 0.10, 0.09, dark, vertices=20))
        objects.append(add_box("picker_slide", (0, 0, 0.33), (0.44, 0.10, 0.06), dark, bevel=0.02))
    elif variant == "chocolate_box":
        # Confectioner's tongs, closed around nothing until they lift a chocolate.
        steel = mat_principled("tong_steel", (196, 200, 206), roughness=0.22, metallic=0.9)
        for sy in (-1, 1):
            objects.append(
                add_segment(
                    f"tong_arm_{sy}",
                    (-0.26, sy * 0.10, 0.22),
                    (0.16, sy * 0.04, 0.10),
                    0.022,
                    steel,
                )
            )
        objects.append(add_segment("tong_pivot", (-0.30, 0, 0.24), (-0.44, 0, 0.28), 0.030, steel))
    elif variant == "data_centre_floor":
        # A maintenance cart: tool tray, castors, a status lamp.
        objects.append(add_box("cart_deck", (0, 0, 0.22), (0.56, 0.40, 0.06), silver, bevel=0.02))
        objects.append(add_box("cart_tray", (0, 0, 0.30), (0.42, 0.30, 0.10), dark, bevel=0.03))
        for sx in (-0.20, 0.20):
            for sy in (-0.15, 0.15):
                objects.append(
                    add_cylinder("cart_castor", (sx, sy, 0.07), 0.06, 0.05, dark, vertices=16)
                )
        objects.append(add_cylinder("cart_lamp", (0, 0, 0.39), 0.05, 0.06, amber, vertices=14))
    elif variant == "allotment_plots":
        # A garden cart: plank body, barrow wheel, handles.
        timber = mat_principled("cart_timber", (146, 106, 62), roughness=0.78)
        objects.append(add_box("garden_cart", (0, 0, 0.22), (0.52, 0.36, 0.20), timber, bevel=0.03))
        objects.append(add_cylinder("cart_wheel", (0.20, 0, 0.11), 0.11, 0.06, dark, vertices=18))
        for sy in (-0.13, 0.13):
            objects.append(
                add_segment(
                    f"cart_handle_{sy}", (-0.24, sy, 0.28), (-0.44, sy, 0.34), 0.020, timber
                )
            )
    elif variant == "market_stalls":
        # A sack barrow being wheeled between pitches.
        objects.append(
            add_box("barrow_plate", (0.14, 0, 0.05), (0.26, 0.34, 0.04), silver, bevel=0.01)
        )
        for sy in (-0.15, 0.15):
            objects.append(
                add_segment(f"barrow_rail_{sy}", (0.10, sy, 0.06), (-0.20, sy, 0.52), 0.024, dark)
            )
        objects.append(
            add_segment("barrow_cross", (-0.20, -0.15, 0.52), (-0.20, 0.15, 0.52), 0.024, dark)
        )
        for sy in (-0.17, 0.17):
            objects.append(
                add_cylinder(f"barrow_wheel_{sy}", (0.06, sy, 0.09), 0.09, 0.05, dark, vertices=16)
            )
    else:  # construction_yard
        green = mat_principled("rover_green", (40, 120, 55), roughness=0.48)
        objects.append(add_box("rover_frame", (0, 0, 0.26), (0.54, 0.40, 0.22), amber, bevel=0.05))
        for y in (-0.21, 0.21):
            objects.append(
                add_box("rover_track", (0, y, 0.13), (0.56, 0.13, 0.26), dark, bevel=0.06)
            )
        objects.append(add_segment("survey_mast", (0, 0, 0.37), (0, 0, 0.86), 0.028, silver))
        objects.append(add_cylinder("site_strobe", (0, 0, 0.90), 0.075, 0.09, green))

    root = bpy.data.objects.new("agent_root", None)
    bpy.context.collection.objects.link(root)
    for obj in objects:
        if obj.parent is None:
            obj.parent = root
    return [root] + objects


def make_reward(variant: str, color: Sequence[float], idx: int) -> list[bpy.types.Object]:
    """Build one collectable, as the object that domain actually stores in a cell."""
    accent = mat_principled(f"reward_accent_{idx}", color, roughness=0.42)
    steel = mat_principled(f"reward_steel_{idx}", (150, 156, 162), roughness=0.3, metallic=0.7)
    objects: list[bpy.types.Object] = []

    if variant == "car_park":
        # The reward IS a parked car -- the substitution you asked for.
        objects.extend(make_car(f"parked_car_{idx}", color, 0.86, 0.44))
    elif variant == "container_slots":
        objects.append(
            add_box(f"container_{idx}", (0, 0, 0.17), (0.90, 0.40, 0.34), accent, bevel=0.02)
        )
        for sx in (-1, 1):
            objects.append(
                add_box(
                    f"container_end_{idx}",
                    (sx * 0.44, 0, 0.17),
                    (0.03, 0.40, 0.34),
                    steel,
                    bevel=0.01,
                )
            )
        for x in (-0.30, -0.10, 0.10, 0.30):
            objects.append(
                add_box(f"corrugation_{idx}", (x, 0, 0.35), (0.05, 0.40, 0.02), accent, bevel=0)
            )
    elif variant == "seed_tray":
        soil = mat_principled(f"plug_soil_{idx}", (62, 44, 30), roughness=0.95)
        leaf = mat_principled(f"seedling_leaf_{idx}", (78, 138, 52), roughness=0.72)
        objects.append(add_cylinder(f"plug_{idx}", (0, 0, 0.05), 0.26, 0.10, soil, vertices=16))
        objects.append(add_segment(f"stem_{idx}", (0, 0, 0.08), (0, 0, 0.24), 0.018, leaf))
        for angle in (0.4, 2.5, 4.6):
            objects.append(
                add_sphere(
                    f"leaf_{idx}_{angle}",
                    (math.cos(angle) * 0.14, math.sin(angle) * 0.14, 0.25),
                    0.13,
                    leaf,
                    scale=(1.0, 0.55, 0.10),
                )
            )
        objects.append(
            add_box(f"plug_tag_{idx}", (0.0, -0.26, 0.14), (0.16, 0.02, 0.16), accent, bevel=0.01)
        )
    elif variant == "solar_farm":
        # A flagged panel: an inspection marker clamped to the module frame.
        objects.append(
            add_box(f"fault_marker_{idx}", (0, 0, 0.09), (0.20, 0.20, 0.06), accent, bevel=0.02)
        )
        objects.append(add_segment(f"marker_post_{idx}", (0, 0, 0.10), (0, 0, 0.34), 0.02, steel))
        objects.append(
            add_box(f"marker_flag_{idx}", (0.11, 0, 0.30), (0.20, 0.02, 0.13), accent, bevel=0.01)
        )
    elif variant == "vending_machine":
        # A boxed product standing on its shelf, front face toward the glass.
        objects.append(
            add_box(f"product_{idx}", (0, 0, 0.26), (0.34, 0.22, 0.52), accent, bevel=0.02)
        )
        objects.append(
            add_box(
                f"product_label_{idx}",
                (0, -0.115, 0.30),
                (0.26, 0.02, 0.24),
                mat_principled(f"label_{idx}", (244, 242, 236), roughness=0.5),
                bevel=0.005,
            )
        )
    elif variant == "chocolate_box":
        # A chocolate sitting in its moulded cup, with a piped swirl on top.
        objects.append(
            add_cylinder(f"chocolate_{idx}", (0, 0, 0.10), 0.30, 0.18, accent, vertices=28)
        )
        objects.append(
            add_sphere(f"choc_dome_{idx}", (0, 0, 0.19), 0.28, accent, scale=(1.0, 1.0, 0.5))
        )
        objects.append(
            add_sphere(f"choc_swirl_{idx}", (0, 0, 0.27), 0.09, accent, scale=(1.0, 1.0, 0.8))
        )
    elif variant == "data_centre_floor":
        objects.append(
            add_box(f"server_unit_{idx}", (0, 0, 0.14), (0.72, 0.34, 0.26), steel, bevel=0.015)
        )
        objects.append(
            add_box(f"server_bezel_{idx}", (0.36, 0, 0.14), (0.03, 0.34, 0.26), accent, bevel=0.01)
        )
        for x in (-0.22, 0.0, 0.22):
            objects.append(
                add_box(
                    f"server_vent_{idx}_{x}",
                    (x, 0, 0.275),
                    (0.14, 0.26, 0.015),
                    mat_principled(f"vent_{idx}", (36, 38, 42), roughness=0.7),
                    bevel=0,
                )
            )
    elif variant == "allotment_plots":
        timber = mat_principled(f"crate_timber_{idx}", (156, 118, 72), roughness=0.8)
        objects.append(
            add_box(f"produce_crate_{idx}", (0, 0, 0.13), (0.44, 0.34, 0.24), timber, bevel=0.02)
        )
        for offset in ((-0.10, -0.06), (0.09, -0.04), (0.0, 0.09)):
            objects.append(
                add_sphere(f"produce_{idx}_{offset[0]}", (offset[0], offset[1], 0.27), 0.10, accent)
            )
    elif variant == "market_stalls":
        # A stall pitch: a trestle under a striped awning panel.
        timber = mat_principled(f"trestle_{idx}", (162, 128, 86), roughness=0.76)
        objects.append(
            add_box(f"stall_table_{idx}", (0, 0, 0.24), (0.72, 0.46, 0.06), timber, bevel=0.02)
        )
        for sx in (-0.30, 0.30):
            for sy in (-0.18, 0.18):
                objects.append(
                    add_segment(
                        f"stall_leg_{idx}_{sx}_{sy}", (sx, sy, 0.0), (sx, sy, 0.22), 0.018, timber
                    )
                )
        objects.append(
            add_box(f"stall_awning_{idx}", (0, 0, 0.52), (0.80, 0.54, 0.04), accent, bevel=0.02)
        )
        for sx in (-0.34, 0.34):
            objects.append(
                add_segment(f"awning_post_{idx}_{sx}", (sx, 0, 0.28), (sx, 0, 0.50), 0.016, timber)
            )
    else:  # construction_yard
        drum = mat_principled(f"cable_drum_{idx}", (118, 84, 48), roughness=0.80)
        objects.append(
            add_cylinder(f"drum_core_{idx}", (0, 0, 0.19), 0.15, 0.30, drum, vertices=28)
        )
        for z in (0.05, 0.33):
            objects.append(
                add_cylinder(f"drum_cheek_{idx}_{z}", (0, 0, z), 0.24, 0.045, accent, vertices=32)
            )

    root = bpy.data.objects.new(f"reward_root_{idx}", None)
    bpy.context.collection.objects.link(root)
    for obj in objects:
        if obj.parent is None:
            obj.parent = root
    return [root] + objects


def add_facility(variant: str, texture: Path) -> None:
    """Build the working environment around G-12's 10x10 lattice.

    Two of these variants make the lattice a REAL physical structure rather than a marking
    -- a seed tray's moulded cell walls and a solar array's module frames are the grid, not
    a diagram drawn on top of one.  That is the substitution this family needed: the earlier
    stagings all kept painted lines on a floor and so kept reading as a diagram.

    The camera matches the abstract twin, which frames the grid exactly, so scene context
    lives in a ~0.6-unit border and everything here stays outside +/-5.0.

    Args:
        variant: G-12 variant id.
        texture: Fallback ground texture.
    """
    add_ground(variant, texture, span=44.0)
    inner, outer = 5.06, 5.66
    mid = (inner + outer) / 2.0
    band = outer - inner

    if variant == "car_park":
        kerb = pbr_or(
            ("Concrete034",), "park_kerb", scale=40.0, tint=(186, 182, 176)
        ) or mat_principled("park_kerb", (168, 164, 158), roughness=0.8)
        paint = mat_principled("kerb_paint", (216, 196, 60), roughness=0.6)
        for sx in (-1, 1):
            add_box("park_kerb", (sx * mid, 0, 0.09), (band * 0.75, 11.0, 0.18), kerb, bevel=0.02)
            add_box(
                "kerb_paint", (sx * (inner + 0.06), 0, 0.19), (0.10, 11.0, 0.02), paint, bevel=0
            )
        for sy in (-1, 1):
            add_box("park_kerb", (0, sy * mid, 0.09), (11.0, band * 0.75, 0.18), kerb, bevel=0.02)
    elif variant == "container_slots":
        paint = mat_principled("slot_paint", (222, 190, 40), roughness=0.62)
        rail = mat_principled("yard_rail", (128, 134, 140), roughness=0.36, metallic=0.6)
        for sx in (-1, 1):
            add_box(
                "yard_lane_edge",
                (sx * (inner + 0.08), 0, 0.012),
                (0.16, 11.0, 0.024),
                paint,
                bevel=0,
            )
            add_box("yard_rail", (sx * (mid + 0.14), 0, 0.22), (0.12, 11.0, 0.44), rail, bevel=0.02)
    elif variant == "seed_tray":
        # The tray sits on a glasshouse bench: the rim, then the mesh bench top beyond.
        rim = mat_principled("tray_rim", (44, 46, 50), roughness=0.52)
        bench = mat_principled("bench_mesh", (128, 132, 136), roughness=0.4, metallic=0.55)
        for sx in (-1, 1):
            add_box("tray_rim", (sx * (inner + 0.12), 0, 0.14), (0.24, 10.6, 0.28), rim, bevel=0.03)
            add_box("tray_rim", (0, sx * (inner + 0.12), 0.14), (10.6, 0.24, 0.28), rim, bevel=0.03)
            add_box(
                "glasshouse_bench",
                (sx * (mid + 0.20), 0, 0.02),
                (band * 0.7, 11.2, 0.05),
                bench,
                bevel=0.01,
            )
    elif variant == "solar_farm":
        rail = mat_principled("array_rail", (152, 158, 164), roughness=0.32, metallic=0.75)
        for sx in (-1, 1):
            add_box(
                "array_rail", (sx * (inner + 0.10), 0, 0.10), (0.14, 11.0, 0.20), rail, bevel=0.02
            )
            add_box(
                "array_post", (sx * (mid + 0.18), 0, 0.16), (0.20, 11.0, 0.10), rail, bevel=0.02
            )
    elif variant == "vending_machine":
        glass = mat_principled(
            "vend_glass", (214, 226, 232), roughness=0.05, transmission=0.9, alpha=0.14
        )
        case = mat_principled("vend_case", (38, 40, 46), roughness=0.46)
        for sx in (-1, 1):
            add_box(
                "vend_case",
                (sx * (mid + 0.14), 0, 0.55),
                (band * 0.7, 11.0, 1.10),
                case,
                bevel=0.03,
            )
            add_box(
                "vend_case",
                (0, sx * (mid + 0.14), 0.55),
                (11.2, band * 0.7, 1.10),
                case,
                bevel=0.03,
            )
        add_box("vend_glass", (0, 0, 0.86), (10.4, 10.4, 0.03), glass, bevel=0.01)
    elif variant == "chocolate_box":
        lid = pbr_or(
            ("Leather011", "Fabric034"), "box_lid", scale=18.0, tint=(96, 66, 46)
        ) or mat_principled("box_lid", (86, 58, 40), roughness=0.6)
        ribbon = mat_principled("box_ribbon", (176, 146, 78), roughness=0.34, metallic=0.35)
        for sx in (-1, 1):
            add_box(
                "box_wall", (sx * (mid + 0.10), 0, 0.16), (band * 0.8, 11.2, 0.32), lid, bevel=0.03
            )
            add_box(
                "box_wall", (0, sx * (mid + 0.10), 0.16), (11.2, band * 0.8, 0.32), lid, bevel=0.03
            )
            add_box(
                "box_ribbon", (sx * (inner + 0.05), 0, 0.33), (0.07, 11.0, 0.02), ribbon, bevel=0
            )
    elif variant == "data_centre_floor":
        rack = mat_principled("row_rack", (32, 34, 40), roughness=0.42)
        led = mat_principled(
            "rack_led",
            (60, 190, 220),
            roughness=0.3,
            emission=(40, 170, 210),
            emission_strength=1.6,
        )
        for sx in (-1, 1):
            add_box(
                "row_rack",
                (sx * (mid + 0.12), 0, 0.80),
                (band * 0.78, 11.0, 1.60),
                rack,
                bevel=0.02,
            )
            for y in (-4.0, -2.0, 0.0, 2.0, 4.0):
                add_box("rack_led", (sx * (inner + 0.10), y, 0.30), (0.04, 0.9, 0.03), led, bevel=0)
    elif variant == "allotment_plots":
        mesh = mat_principled("allotment_fence", (128, 122, 108), roughness=0.7)
        shed = pbr_or(
            ("Planks012",), "allotment_shed", scale=8.0, tint=(126, 100, 70)
        ) or mat_principled("allotment_shed", (118, 94, 66), roughness=0.84)
        for sx in (-1, 1):
            for y in (-4.4, -1.5, 1.5, 4.4):
                add_segment("fence_post", (sx * mid, y, 0.0), (sx * mid, y, 0.62), 0.05, shed)
            add_box("fence_mesh", (sx * mid, 0, 0.34), (0.03, 11.0, 0.56), mesh, bevel=0)
    elif variant == "market_stalls":
        setts = pbr_or(
            ("PavingStones037", "Gravel022"), "market_kerb", scale=22.0, tint=(158, 152, 144)
        ) or (mat_principled("market_kerb", (150, 146, 138), roughness=0.82))
        crate = mat_principled("market_crate", (152, 118, 74), roughness=0.78)
        for sx in (-1, 1):
            add_box("market_kerb", (sx * mid, 0, 0.08), (band * 0.8, 11.0, 0.16), setts, bevel=0.02)
            for y in (-3.8, -0.6, 2.8):
                add_box(
                    "stacked_crate",
                    (sx * (mid + 0.06), y, 0.28),
                    (band * 0.55, 0.8, 0.40),
                    crate,
                    bevel=0.02,
                )
    else:  # construction_yard
        barrier = pbr_or(
            ("Concrete034",), "jersey_barrier", scale=6.0, tint=(196, 190, 178)
        ) or mat_principled("jersey_barrier", (176, 172, 164), roughness=0.82)
        stripe = mat_principled("barrier_stripe", (232, 140, 30), roughness=0.6)
        cone_mat = mat_principled("traffic_cone", (232, 96, 26), roughness=0.5)
        for sx in (-1, 1):
            for index in range(7):
                y = -4.5 + index * 1.5
                add_box(
                    "jersey_barrier",
                    (sx * mid, y, 0.32),
                    (band * 0.85, 1.36, 0.64),
                    barrier,
                    bevel=0.05,
                )
                add_box(
                    "barrier_stripe",
                    (sx * mid, y, 0.65),
                    (band * 0.86, 0.30, 0.03),
                    stripe,
                    bevel=0.01,
                )
            for y in (-5.1, 5.1):
                bpy.ops.mesh.primitive_cone_add(
                    vertices=24,
                    radius1=0.20,
                    radius2=0.045,
                    depth=0.52,
                    location=(sx * mid, y, 0.26),
                )
                spike = bpy.context.object
                spike.name = "traffic_cone"
                assign_material(spike, cone_mat)


def add_lattice(variant: str) -> None:
    """Draw the 10x10 lattice as whatever that domain physically uses to divide space.

    For seed trays and solar arrays this is real raised geometry -- moulded cell walls and
    module frames -- which is the point: those two domains genuinely subdivide a plane into
    a grid, so the lattice stops being a diagram.

    Args:
        variant: G-12 variant id.
    """
    cell = WORLD_SIZE / 10

    if variant == "seed_tray":
        wall = mat_principled("tray_cell_wall", (38, 40, 44), roughness=0.55)
        for index in range(11):
            p = -WORLD_SIZE / 2 + index * cell
            add_box("cell_wall", (p, 0, 0.11), (0.055, WORLD_SIZE, 0.22), wall, bevel=0.012)
            add_box("cell_wall", (0, p, 0.11), (WORLD_SIZE, 0.055, 0.22), wall, bevel=0.012)
        return

    if variant == "solar_farm":
        frame = mat_principled("module_frame", (176, 180, 186), roughness=0.3, metallic=0.75)
        cellmat = mat_principled("pv_cell", (18, 24, 46), roughness=0.14, metallic=0.25)
        for row in range(10):
            for col in range(10):
                x = -WORLD_SIZE / 2 + (col + 0.5) * cell
                y = -WORLD_SIZE / 2 + (row + 0.5) * cell
                add_box(
                    "pv_module",
                    (x, y, 0.07),
                    (cell * 0.92, cell * 0.92, 0.05),
                    cellmat,
                    bevel=0.005,
                )
                add_box(
                    "module_frame",
                    (x, y, 0.10),
                    (cell * 0.96, cell * 0.96, 0.035),
                    frame,
                    bevel=0.008,
                )
        return

    if variant == "chocolate_box":
        # A moulded confectionery tray: the cup walls ARE the lattice.
        tray = mat_principled("box_tray", (58, 42, 32), roughness=0.62)
        for index in range(11):
            p = -WORLD_SIZE / 2 + index * cell
            add_box("cup_wall", (p, 0, 0.10), (0.075, WORLD_SIZE, 0.20), tray, bevel=0.02)
            add_box("cup_wall", (0, p, 0.10), (WORLD_SIZE, 0.075, 0.20), tray, bevel=0.02)
        return

    if variant == "vending_machine":
        # Shelf rails and product dividers behind the glass.
        rail = mat_principled("shelf_rail", (188, 192, 198), roughness=0.3, metallic=0.7)
        divider = mat_principled("shelf_divider", (206, 210, 214), roughness=0.34, metallic=0.4)
        for index in range(11):
            p = -WORLD_SIZE / 2 + index * cell
            add_box("shelf_rail", (0, p, 0.03), (WORLD_SIZE, 0.10, 0.06), rail, bevel=0.01)
            add_box("shelf_divider", (p, 0, 0.16), (0.035, WORLD_SIZE, 0.32), divider, bevel=0.008)
        return

    if variant == "allotment_plots":
        # Scaffold-board bed edging with a trodden path between the beds.
        board = pbr_or(
            ("Planks012",), "bed_edging", scale=26.0, tint=(150, 122, 84)
        ) or mat_principled("bed_edging", (140, 112, 78), roughness=0.82)
        for index in range(11):
            p = -WORLD_SIZE / 2 + index * cell
            add_box("bed_edging", (p, 0, 0.055), (0.11, WORLD_SIZE, 0.11), board, bevel=0.012)
            add_box("bed_edging", (0, p, 0.055), (WORLD_SIZE, 0.11, 0.11), board, bevel=0.012)
        return

    if variant == "data_centre_floor":
        # Raised-floor tiles: a seam grid with a pedestal at every intersection.
        seam = mat_principled("floor_seam", (72, 76, 82), roughness=0.5)
        pedestal = mat_principled("floor_pedestal", (150, 154, 160), roughness=0.34, metallic=0.6)
        for index in range(11):
            p = -WORLD_SIZE / 2 + index * cell
            add_box("floor_seam", (p, 0, 0.012), (0.045, WORLD_SIZE, 0.024), seam, bevel=0)
            add_box("floor_seam", (0, p, 0.012), (WORLD_SIZE, 0.045, 0.024), seam, bevel=0)
        for row in range(11):
            for col in range(11):
                add_cylinder(
                    "floor_pedestal",
                    (-WORLD_SIZE / 2 + col * cell, -WORLD_SIZE / 2 + row * cell, 0.02),
                    0.055,
                    0.04,
                    pedestal,
                    vertices=12,
                )
        return

    lines = {
        "car_park": (mat_principled("bay_paint", (232, 230, 224), roughness=0.66), 0.055, 0.004),
        "market_stalls": (
            mat_principled("pitch_paint", (238, 232, 210), roughness=0.7),
            0.050,
            0.004,
        ),
        "container_slots": (
            mat_principled("slot_stencil", (226, 196, 46), roughness=0.62),
            0.048,
            0.004,
        ),
        "construction_yard": (
            mat_principled("survey_chalk", (236, 232, 216), roughness=0.88),
            0.042,
            0.003,
        ),
    }
    line_mat, half_width, height = lines.get(
        variant, (mat_principled("lane_white", (225, 222, 203), roughness=0.7), 0.048, 0.004)
    )
    for index in range(11):
        p = -WORLD_SIZE / 2 + index * cell
        add_box(
            "grid_line", (p, 0, height / 2), (half_width, WORLD_SIZE, height), line_mat, bevel=0
        )
        add_box(
            "grid_line", (0, p, height / 2), (WORLD_SIZE, half_width, height), line_mat, bevel=0
        )


def build_g12(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    if CAMERA.scene_detail == "real":
        add_facility(variant, texture)
        add_lattice(variant)
    else:
        add_floor(texture)
        add_lattice(variant)
    setup_camera_and_lights(variant=variant, ortho_scale=11.4)

    pads = {
        "car_park": ((60, 150, 80), (200, 60, 55)),
        "container_slots": ((60, 150, 80), (200, 60, 55)),
        "seed_tray": ((70, 160, 90), (198, 62, 58)),
        "solar_farm": ((60, 150, 80), (200, 60, 55)),
        "construction_yard": ((45, 145, 65), (190, 45, 45)),
    }
    green_rgb, red_rgb = pads.get(variant, ((45, 145, 65), (190, 45, 45)))
    green = mat_principled("start_dock", green_rgb, roughness=0.55)
    red = mat_principled("end_dock", red_rgb, roughness=0.55)
    start_xy = grid_to_world(parameters["start"], 10)
    end_xy = grid_to_world(parameters["end"], 10)
    pad_z = 0.13 if variant == "solar_farm" else 0.025
    add_box("start_docking_pad", (*start_xy, pad_z), (0.78, 0.78, 0.05), green, bevel=0.12)
    add_box("end_docking_pad", (*end_xy, pad_z), (0.78, 0.78, 0.05), red, bevel=0.12)

    agent = make_robot(variant)
    agent_z = 0.12 if variant == "solar_farm" else 0.0
    rewards: dict[int, list[bpy.types.Object]] = {}
    for item in parameters["rewards"]:
        idx = int(item["id"])
        reward_objects = make_reward(variant, item["color"], idx)
        x, y = grid_to_world(item["position"], 10)
        reward_objects[0].location = (x, y, agent_z)
        rewards[idx] = reward_objects
    timeline = g12_timeline(parameters)
    if len(timeline) != frame_count:
        timeline = (timeline + [timeline[-1]] * frame_count)[:frame_count]
    path = g12_path(parameters)

    def dynamic(frame: int) -> None:
        (row_col, visible_rewards) = timeline[min(frame, len(timeline) - 1)]
        x, y = grid_to_world(row_col, 10)
        agent[0].location = (x, y, agent_z)
        for idx, objects in rewards.items():
            set_objects_visible(objects[1:], idx in visible_rewards)

    return RenderState(
        "G-12",
        variant,
        frame_count,
        dynamic,
        {
            "path_cells": [list(cell_pos) for cell_pos in path],
            "reward_order": parameters["reward_order"],
            "computed_final_cell": list(path[-1]),
            "expected_final_cell": parameters["end"],
            "final_cell_exact": list(path[-1]) == list(parameters["end"]),
        },
        key_points={
            "start_cell": (*start_xy, 0.1),
            "goal_cell": (*end_xy, 0.1),
        },
    )


def mat_billiard_ball(name: str, color: Sequence[float]) -> bpy.types.Material:
    """Glossy ball material with a banded stripe, in OBJECT coordinates.

    Rolling is only legible if the surface carries features -- a uniform sphere presents
    an identical silhouette at every orientation, so correct physics would still read as a
    sliding disc.  Object-space coordinates rotate with the mesh, so the band turns with
    the ball exactly as a real stripe would.  The band is a surface marking only: it never
    changes the silhouette the evaluator measures.

    Args:
        name: Material name.
        color: Base 0-255 RGB.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.9
        bsdf.inputs["Coat Roughness"].default_value = 0.03

    coord = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], separate.inputs["Vector"])
    # Three stops so the ball is mostly its own colour with a narrow white band, the way a
    # striped ball actually looks.  Two stops under CONSTANT interpolation held white
    # across two thirds of the range and rendered the ball almost entirely white.
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = rgb(color)
    ramp.color_ramp.elements[1].position = 0.44
    ramp.color_ramp.elements[1].color = (0.94, 0.93, 0.90, 1.0)
    ramp.color_ramp.elements.new(0.56).color = rgb(color)
    band = nodes.new("ShaderNodeMath")
    band.operation = "ADD"
    band.inputs[1].default_value = 0.5
    links.new(separate.outputs["Z"], band.inputs[0])
    links.new(band.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def pbr_or(
    names: Sequence[str],
    material_name: str,
    **kwargs: Any,
) -> bpy.types.Material | None:
    """Try each scanned PBR set in turn, returning the first that loads.

    Args:
        names: Candidate folder names under the configured PBR root.
        material_name: Name for the created material.
        **kwargs: Forwarded to mat_pbr.

    Returns:
        A material, or None when no set is available.
    """
    if LIGHTING.pbr_root is None:
        return None
    for name in names:
        material = mat_pbr(material_name, Path(LIGHTING.pbr_root) / name, **kwargs)
        if material is not None:
            return material
    return None


def surface_material(
    variant: str, texture: Path, name: str = "scene_surface", *, span: float = 10.0
) -> bpy.types.Material:
    """Return the variant's dominant surface as a scanned material at life-size grain.

    The UV repeat is computed as ``span / tile_size`` rather than taken from the table, so
    one material entry lands at the same physical scale whether it is painted on a 10-unit
    table or a 44-unit warehouse floor.  Falls back to the hand-painted texture PNG at the
    same repeat when the PBR root is unavailable.

    Args:
        variant: Variant id.
        texture: Fallback base-colour image.
        name: Material name.
        span: World-space width of the surface this material is applied to.

    Returns:
        The material.
    """
    folders, tile, tint, roughness_boost = SURFACE_FOR_VARIANT[variant]
    repeats = max(1.0, span / max(tile, 1e-3))
    material = pbr_or(folders, name, scale=repeats, tint=tint, roughness_boost=roughness_boost)
    if material is not None:
        return material
    return mat_texture(name, texture, roughness=0.72, scale=repeats, tint=tint)


def add_ground(
    variant: str,
    texture: Path,
    *,
    span: float = 34.0,
    z: float = -0.08,
    name: str = "ground_plane",
) -> bpy.types.Object:
    """Lay a large scanned ground plane under the whole scene.

    Wider than the frame on purpose: a ground that ends inside the camera's view puts a
    hard edge and a black void in the shot, which reads as a CG turntable no matter how
    good the material is.

    Args:
        variant: Variant id, used to select the material.
        texture: Fallback base-colour image.
        span: Side length of the plane in world units.
        z: Top surface height.
        name: Object name.

    Returns:
        The ground object.
    """
    return add_box(
        name,
        (0, 0, z - 0.06),
        (span, span, 0.12),
        surface_material(variant, texture, f"{name}_material", span=span),
        bevel=0,
    )


def project_world_to_pixel(point: Sequence[float]) -> list[float] | None:
    """Project a world-space point to render pixels through the live camera.

    The evaluator needs this: under a perspective camera the metadata's abstract pixel
    coordinates no longer map to render pixels by a fixed scale, and even under ortho the
    mapping carries a per-family factor (WORLD_SIZE / ortho_scale) that is easy to get
    wrong -- sampling O-15's ball naively returned the rail, not the ball.  Deriving the
    mapping from the camera actually used removes the guesswork.

    Args:
        point: World XYZ.

    Returns:
        [x, y] in pixels with the image origin top-left, or None if behind the camera.
    """
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene
    normalised = world_to_camera_view(scene, scene.camera, Vector(tuple(point)))
    if normalised.z <= 0.0 and scene.camera.data.type == "PERSP":
        return None
    width = scene.render.resolution_x
    height = scene.render.resolution_y
    return [normalised.x * width, (1.0 - normalised.y) * height]


# Rotating the floor's own detail off the frame axes is what stops a nadir render
# reading as a plan view.  7 degrees is enough to break the alignment and small enough
# that the slab still reads as square-laid.
FLOOR_DETAIL_ROTATION = math.radians(7.0)


def _rotate_flat(obj: bpy.types.Object, radians: float) -> bpy.types.Object:
    obj.rotation_euler = (0.0, 0.0, radians)
    return obj


def build_factory_floor(boundary: float, texture: Path) -> None:
    """Stage O-15 as a crop of a continuous industrial floor.

    The other O-15 variants are a bounded rectangle with a rim, centred and axis-aligned
    in frame -- which is a plan view of an object, not a photograph of a place.  Here
    there is no table and no border: one slab runs off all four frame edges, its own
    detail is rotated off the frame axes, and the reflecting boundary is made of guide
    rails that CROSS at the corners and continue out of frame instead of mitring into a
    picture frame.

    Nothing added here enters the play area or stands tall enough to occlude the moving
    object, so the trajectory and the colour-thresholded answer are untouched.

    Args:
        boundary: Half-width of the play area in world units; the rails sit on it.
        texture: Fallback base-colour image when no scanned PBR set is available.
    """
    slab = surface_material("factory_floor", texture, "factory_slab", span=44.0)
    joint = mat_principled("slab_joint", (26, 27, 29), roughness=0.98)
    paint = mat_principled("safety_paint", (206, 168, 38), roughness=0.62)
    steel = pbr_or(("Metal032", "Metal007"), "guide_steel", scale=6.0) or mat_principled(
        "guide_steel", (128, 132, 138), roughness=0.34, metallic=0.8
    )
    dark_steel = mat_principled("dark_steel", (78, 82, 88), roughness=0.42, metallic=0.7)
    stain = mat_principled("floor_stain", (46, 44, 42), roughness=0.94)

    # One slab, far wider than the 10.9-unit frame, so no edge of it is ever visible.
    add_box("factory_slab", (0, 0, -0.06), (44, 44, 0.12), slab, bevel=0)

    # Saw-cut expansion joints on a rotated grid, each long enough to leave frame.
    for index in range(-4, 5):
        offset = index * 4.35
        _rotate_flat(
            add_box("slab_joint_x", (0, 0, 0.002), (0.035, 60, 0.004), joint, bevel=0),
            FLOOR_DETAIL_ROTATION,
        ).location = (
            offset * math.cos(FLOOR_DETAIL_ROTATION),
            offset * math.sin(FLOOR_DETAIL_ROTATION),
            0.002,
        )
        _rotate_flat(
            add_box("slab_joint_y", (0, 0, 0.002), (60, 0.035, 0.004), joint, bevel=0),
            FLOOR_DETAIL_ROTATION,
        ).location = (
            -offset * math.sin(FLOOR_DETAIL_ROTATION),
            offset * math.cos(FLOOR_DETAIL_ROTATION),
            0.002,
        )

    # Hatched keep-clear band down one side, cropped by the frame edge at both ends.
    for index in range(-9, 10):
        bar = add_box(
            "safety_hatch", (5.05, index * 0.52, 0.006), (0.86, 0.19, 0.01), paint, bevel=0
        )
        bar.rotation_euler = (0.0, 0.0, math.radians(38.0))

    # A second painted run along the top edge, crossing out of frame at both ends.
    for index in range(-9, 10):
        add_box("aisle_line", (index * 0.62, 5.02, 0.006), (0.44, 0.13, 0.008), paint, bevel=0)

    # Wear: scuff arcs and oil staining, flat on the slab, never inside the play area.
    for index, (sx, sy, rx, ry) in enumerate(
        (
            (-5.05, 1.30, 0.62, 0.40),
            (4.92, -3.40, 0.48, 0.72),
            (-4.80, -4.35, 0.85, 0.52),
            (1.80, 5.15, 0.94, 0.46),
            (-2.40, -5.20, 0.70, 0.55),
        )
    ):
        patch = add_sphere(f"floor_stain_{index}", (sx, sy, 0.003), 1.0, stain)
        patch.scale = (rx, ry, 0.004)

    # Guide rails ON the reflecting boundary.  They run past +/-6.5 so both ends leave
    # frame, and the two axes sit at different heights so the corner crossings are never
    # coplanar -- coplanar runs rendered as solid black here twice before.
    for sign in (-1.0, 1.0):
        add_box(
            "guide_rail_x",
            (sign * boundary, 0.0, 0.037),
            (0.34, 13.0, 0.075),
            steel,
            bevel=0.012,
        )
        add_box(
            "guide_rail_y",
            (0.0, sign * boundary, 0.047),
            (13.0, 0.34, 0.095),
            steel,
            bevel=0.012,
        )
        # Bolted base plates, outside the play area so they cannot occlude anything.
        for step in range(-3, 4):
            along = step * 1.55
            if abs(along) < boundary * 0.42:
                continue
            add_box(
                "rail_foot_x",
                (sign * (boundary + 0.19), along, 0.012),
                (0.30, 0.24, 0.024),
                dark_steel,
                bevel=0.004,
            )
            add_box(
                "rail_foot_y",
                (along, sign * (boundary + 0.19), 0.012),
                (0.24, 0.30, 0.024),
                dark_steel,
                bevel=0.004,
            )

    # Floor furniture in the visible margin, each item crossing a frame edge so the place
    # obviously continues: a drain, a cable tray, and the corner of a stacked pallet.
    grate = mat_principled("drain_grate", (92, 96, 100), roughness=0.5, metallic=0.6)
    add_box("drain_frame", (-5.15, 2.05, 0.01), (0.86, 0.86, 0.02), dark_steel, bevel=0.01)
    for index in range(6):
        add_box(
            f"drain_bar_{index}",
            (-5.15, 2.05 - 0.30 + index * 0.12, 0.022),
            (0.78, 0.06, 0.012),
            grate,
            bevel=0,
        )
    add_box("cable_tray", (0.0, -5.22, 0.07), (13.0, 0.34, 0.14), dark_steel, bevel=0.02)
    plank = pbr_or(("Planks012", "Wood062"), "pallet_wood", scale=3.0) or mat_principled(
        "pallet_wood", (150, 118, 76), roughness=0.72
    )
    for layer in range(3):
        add_box(
            f"pallet_deck_{layer}",
            (5.30, -5.05, 0.07 + layer * 0.15),
            (1.60, 1.60, 0.09),
            plank,
            bevel=0.01,
        )


def add_table_scene(variant: str, texture: Path, boundary: float) -> None:
    """Build the real surface the object bounces on, outward from the play area.

    The play area is fixed by the task -- the object reflects off walls at +/-boundary --
    so everything here is constructed around it and nothing touches the trajectory.  What
    changes per variant is what those walls physically ARE: a cushion and rail, a lane
    bumper, a skirting board, a playfield lane guide.

    Args:
        variant: O-15 variant id.
        texture: Playing-surface texture.
        boundary: Half-width of the play area in world units.
    """
    if variant == "factory_floor":
        build_factory_floor(boundary, texture)
        return

    rail_w = 0.62
    outer = boundary + rail_w
    surface = surface_material(variant, texture, "play_surface", span=outer * 2)

    if variant == "drained_lido":
        # A drained municipal pool, shot from a drone at nadir.
        #
        # The enclosure is load-bearing architecture poured for its own reasons, not a rail
        # assembly borrowed to bound a play area, and a ball loose in a drained pool
        # genuinely rebounds off all four walls and cannot leave -- which is why drained
        # pools show up in real footage of things rolling around in them.  That is the
        # affordance test this family imposes and the reason `lego_arena` was withdrawn:
        # a studded baseplate does not permit straight-line travel or specular rebound, so
        # the scene contradicted the trajectory drawn on it.
        # Concrete, not tile, and this is the third material this variant has been through.
        #
        # The library has no plain pale tile. Tiles074 is a chequer (49.0% of its map below
        # V=60, so tinting it pale leaves the black squares black) and Tiles101 is a
        # decorative delft tile -- pale, which is why a value-only check passed it, but
        # carrying a large blue motif that rendered the pool as a piece of porcelain.
        # Measuring VALUE was not enough; the signal that would have caught Tiles101 is its
        # mean SATURATION of 52.7, which the auditor reported and did not gate on.
        #
        # Concrete034 measures V 184.3, spread 5.5, saturation 0.0 and 0.0% dark: the one
        # genuinely neutral pale surface in the set. It is also the honest answer for the
        # domain, because a drained municipal lido is very often painted concrete.
        tile = pbr_or(("Concrete034",), "lido_floor", scale=1.1, tint=(212, 220, 216))
        coping = pbr_or(
            ("Concrete034", "Concrete033"), "lido_coping", scale=2.0, tint=(186, 182, 172)
        ) or mat_principled("lido_coping", (176, 172, 162), roughness=0.78)
        floor = tile or mat_principled("lido_tile", (206, 212, 208), roughness=0.42)
        add_box("pool_floor", (0.0, 0.0, -0.05), (outer * 2, outer * 2, 0.10), floor, bevel=0)
        wall_h = 0.86
        # The wall's INNER face sits exactly on the boundary and the wall grows OUTWARD.
        # Centring it on the boundary would move the reflecting surface inward by half its
        # thickness and every bounce point with it.
        wall_t = 0.34
        for sign in (-1.0, 1.0):
            add_box(
                "pool_wall_x",
                (sign * (boundary + wall_t / 2), 0.0, wall_h / 2),
                (wall_t, boundary * 2 + wall_t * 2, wall_h),
                floor,
                bevel=0.02,
            )
            add_box(
                "pool_wall_y",
                (0.0, sign * (boundary + wall_t / 2), wall_h / 2),
                (boundary * 2 + wall_t * 2, wall_t, wall_h),
                floor,
                bevel=0.02,
            )
            add_box(
                "pool_coping_x",
                (sign * (boundary + wall_t + 0.20), 0.0, wall_h + 0.05),
                (0.48, boundary * 2 + wall_t * 2 + 0.96, 0.10),
                coping,
                bevel=0.015,
            )
            add_box(
                "pool_coping_y",
                (0.0, sign * (boundary + wall_t + 0.20), wall_h + 0.05),
                (boundary * 2 + wall_t * 2 + 0.96, 0.48, 0.10),
                coping,
                bevel=0.015,
            )
        return

    if variant == "pcb_shield_can":
        # A macro of a populated circuit board: a loose reflow bead skittering inside a
        # soldered EMI shield fence.
        #
        # A shield fence is a thin metal wall soldered to the board in a CLOSED rectangle --
        # a real, rigid, vertical-walled enclosure standing on a flat plane, present for its
        # own reasons rather than as a prop -- and an entrapped solder ball is a documented
        # assembly defect, so a bead rebounding off the fence walls is behaviour the domain
        # genuinely produces.  Solder mask is glossy and flat, which is what lets the bead
        # travel in a straight line at all.
        mask = mat_principled("solder_mask_field", (22, 78, 52), roughness=0.24)
        brass = mat_principled("shield_fence", (176, 156, 104), roughness=0.30, metallic=0.82)
        pad = mat_principled("tinned_pad", (188, 190, 196), roughness=0.26, metallic=0.75)
        # The board has to run off-frame. At outer * 2 it stopped short and the surround
        # rendered black, which reads as a floating tile rather than as a macro of a board.
        add_box("pcb_substrate", (0.0, 0.0, -0.05), (outer * 5.0, outer * 5.0, 0.10), mask, bevel=0)
        # Silkscreen outlines and part designators, outside the fence only. Plastic010 has a
        # value standard deviation of 0.5 -- it is perfectly uniform -- so tinting it green
        # gives a flat plane and nothing in this domain reads as dense or high-frequency
        # without geometry to carry it.
        silk = mat_principled("silkscreen", (228, 230, 226), roughness=0.62)
        for index in range(24):
            side = index % 4
            along = (index // 4 - 2.5) * (boundary * 0.42)
            offset = boundary + 1.15 + (index % 2) * 0.42
            x, y = (
                (offset if side == 0 else -offset, along)
                if side < 2
                else (along, offset if side == 2 else -offset)
            )
            add_box(f"silk_outline_{index}", (x, y, 0.008), (0.30, 0.20, 0.004), silk, bevel=0)
            add_box(f"silk_tick_{index}", (x, y - 0.20, 0.008), (0.11, 0.03, 0.004), silk, bevel=0)
        # Tinned pads OUTSIDE the fence only. Anything inside is something for the bead to
        # catch on, and a pad under the bead is also what a colour check would sample.
        for index in range(28):
            side = index % 4
            along = (index // 4 - 3.0) * (boundary * 0.26)
            offset = boundary + 0.55 + (index % 3) * 0.14
            x, y = (
                (offset if side == 0 else -offset, along)
                if side < 2
                else (along, offset if side == 2 else -offset)
            )
            add_box(f"tinned_pad_{index}", (x, y, 0.006), (0.16, 0.09, 0.012), pad, bevel=0)
        fence_h = 0.30
        fence_t = 0.06
        for sign in (-1.0, 1.0):
            # Inner face on the boundary, wall outward -- same rule as the pool, and the
            # reason the fence foot fillet may only spread outward.
            add_box(
                "shield_wall_x",
                (sign * (boundary + fence_t / 2), 0.0, fence_h / 2),
                (fence_t, boundary * 2 + fence_t * 2, fence_h),
                brass,
                bevel=0.004,
            )
            add_box(
                "shield_wall_y",
                (0.0, sign * (boundary + fence_t / 2), fence_h / 2),
                (boundary * 2 + fence_t * 2, fence_t, fence_h),
                brass,
                bevel=0.004,
            )
            add_box(
                "fence_fillet_x",
                (sign * (boundary + fence_t + 0.045), 0.0, 0.014),
                (0.09, boundary * 2 + fence_t * 2, 0.028),
                brass,
                bevel=0.004,
            )
            add_box(
                "fence_fillet_y",
                (0.0, sign * (boundary + fence_t + 0.045), 0.014),
                (boundary * 2 + fence_t * 2, 0.09, 0.028),
                brass,
                bevel=0.004,
            )
        return

    if variant == "carrom_board":
        # A carrom board is the purest real instance of this task: a polished plywood bed
        # with a hardwood frame on all four sides, and a striker that is flicked, slides in
        # a straight line and rebounds off the frame. The rebound is the game, not a side
        # effect, which is exactly the "hosts the dynamics natively" test.
        # Wood048 first: Wood067 measures mean V 55.4 with 55.8% of its map below V=60, so
        # it renders near-black however it is tinted, and a carrom bed is pale honey ply.
        bed = pbr_or(
            ("Wood048", "Planks012"), "carrom_bed", scale=1.4, tint=(224, 190, 136)
        ) or mat_principled("carrom_bed", (204, 168, 116), roughness=0.22)
        frame = pbr_or(
            ("Wood048", "Planks012"), "carrom_frame", scale=1.8, tint=(126, 84, 48)
        ) or mat_principled("carrom_frame", (116, 78, 44), roughness=0.34)
        line = mat_principled("carrom_line", (46, 44, 52), roughness=0.5)
        add_box("carrom_bed", (0.0, 0.0, -0.05), (outer * 2, outer * 2, 0.10), bed, bevel=0)
        rail_h = 0.34
        rail_t = 0.46
        for sign in (-1.0, 1.0):
            # Inner face on the boundary, growing outward: the frame's inside edge IS the
            # cushion the striker rebounds from, and centring the rail on the boundary would
            # move that surface in by half a rail and shift every bounce point.
            add_box(
                "carrom_rail_x",
                (sign * (boundary + rail_t / 2), 0.0, rail_h / 2),
                (rail_t, boundary * 2 + rail_t * 2, rail_h),
                frame,
                bevel=0.03,
            )
            add_box(
                "carrom_rail_y",
                (0.0, sign * (boundary + rail_t / 2), rail_h / 2),
                (boundary * 2 + rail_t * 2, rail_t, rail_h),
                frame,
                bevel=0.03,
            )
            # Baulk lines, printed INSIDE the bed the way a real board carries them. Kept
            # well away from the centre: a dark line under the disc is what a colour check
            # would sample.
            add_box(
                "carrom_baulk_x",
                (sign * boundary * 0.74, 0.0, 0.004),
                (0.035, boundary * 1.45, 0.008),
                line,
                bevel=0,
            )
            add_box(
                "carrom_baulk_y",
                (0.0, sign * boundary * 0.74, 0.004),
                (boundary * 1.45, 0.035, 0.008),
                line,
                bevel=0,
            )
        return

    if variant == "baking_tray":
        # A marble loose in a steel sheet pan. The most ordinary enclosure on this list and
        # one of the most defensible: a pan is pressed from one piece, so its walls are
        # rigid, vertical and continuous, its floor is flat and hard, and a marble put in one
        # genuinely runs and rebounds until it stops. No game, no venue, no furniture.
        steel = pbr_or(
            ("Metal032", "Metal046B"), "pan_steel", scale=1.1, tint=(188, 190, 194)
        ) or mat_principled("pan_steel", (180, 182, 188), roughness=0.34, metallic=0.72)
        bench = pbr_or(
            ("Concrete034", "Concrete033"), "pan_bench", scale=2.4, tint=(158, 160, 164)
        ) or mat_principled("pan_bench", (150, 152, 158), roughness=0.62)
        # The bench the pan stands on, so the frame is not wall-to-wall steel.
        add_box("prep_bench", (0.0, 0.0, -0.16), (outer * 3.2, outer * 3.2, 0.14), bench, bevel=0)
        add_box("pan_floor", (0.0, 0.0, -0.04), (outer * 2, outer * 2, 0.08), steel, bevel=0)
        wall_h = 0.42
        wall_t = 0.10
        for sign in (-1.0, 1.0):
            add_box(
                "pan_wall_x",
                (sign * (boundary + wall_t / 2), 0.0, wall_h / 2),
                (wall_t, boundary * 2 + wall_t * 2, wall_h),
                steel,
                bevel=0.02,
            )
            add_box(
                "pan_wall_y",
                (0.0, sign * (boundary + wall_t / 2), wall_h / 2),
                (boundary * 2 + wall_t * 2, wall_t, wall_h),
                steel,
                bevel=0.02,
            )
            # The rolled lip a pressed pan has, outside the wall so it cannot intrude.
            add_box(
                "pan_lip_x",
                (sign * (boundary + wall_t + 0.05), 0.0, wall_h),
                (0.14, boundary * 2 + wall_t * 2 + 0.28, 0.07),
                steel,
                bevel=0.03,
            )
            add_box(
                "pan_lip_y",
                (0.0, sign * (boundary + wall_t + 0.05), wall_h),
                (boundary * 2 + wall_t * 2 + 0.28, 0.14, 0.07),
                steel,
                bevel=0.03,
            )
        return

    if variant == "robot_vacuum":
        # A room, not a table: boards on the floor, skirting as the boundary, a rug and
        # furniture feet in the border.  The "walls" the vacuum rebounds off are skirting.
        skirting = mat_principled("skirting", (238, 236, 230), roughness=0.42)
        rug = pbr_or(("Carpet013",), "room_rug", scale=9.0, tint=(150, 128, 112)) or mat_principled(
            "room_rug", (128, 110, 96), roughness=0.86
        )
        leg = mat_principled("furniture_leg", (86, 58, 34), roughness=0.44)
        add_box("room_floor", (0, 0, -0.06), (26, 26, 0.12), surface, bevel=0)
        add_box("floor_rug", (0.9, -0.6, 0.004), (5.2, 3.6, 0.02), rug, bevel=0.02)
        for sign in (-1, 1):
            add_box(
                "skirting",
                (sign * (boundary + 0.10), 0, 0.16),
                (0.20, outer * 2, 0.32),
                skirting,
                bevel=0.02,
            )
            add_box(
                "skirting",
                (0, sign * (boundary + 0.10), 0.16),
                (boundary * 2, 0.20, 0.32),
                skirting,
                bevel=0.02,
            )
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            add_cylinder(
                "furniture_foot",
                (sx * (boundary + 0.34), sy * (boundary * 0.55), 0.06),
                0.09,
                0.12,
                leg,
                vertices=14,
            )
        return

    if variant == "bowling_lane":
        # A lane: maple boards running with the lane, bumper rails in the gutters, and the
        # approach dots at the foul line.
        gutter = mat_principled("lane_gutter", (46, 48, 54), roughness=0.36)
        bumper = mat_principled("bumper_rail", (196, 62, 58), roughness=0.30)
        dots = mat_principled("approach_dot", (232, 230, 220), roughness=0.5)
        add_box("lane_bed", (0, 0, -0.03), (outer * 2, outer * 2, 0.06), surface, bevel=0.01)
        for sign in (-1, 1):
            add_box(
                "lane_gutter",
                (sign * (boundary + 0.20), 0, -0.05),
                (0.36, outer * 2, 0.14),
                gutter,
                bevel=0.02,
            )
            add_box(
                "bumper_rail",
                (sign * boundary, 0, 0.09),
                (0.14, boundary * 2, 0.18),
                bumper,
                bevel=0.05,
            )
            add_box(
                "lane_gutter",
                (0, sign * (boundary + 0.20), -0.05),
                (outer * 2, 0.36, 0.14),
                gutter,
                bevel=0.02,
            )
            add_box(
                "bumper_rail",
                (0, sign * boundary, 0.09),
                (boundary * 2, 0.14, 0.18),
                bumper,
                bevel=0.05,
            )
        for index in range(7):
            add_cylinder(
                f"approach_dot_{index}",
                (-3.0 + index * 1.0, -boundary + 0.42, 0.006),
                0.045,
                0.012,
                dots,
                vertices=14,
            )
        return

    if variant in {"squash_court", "ice_rink", "bumper_car_arena", "parcel_sorter"}:
        # Arena-form variants: a floor with a real boundary structure round it, no table.
        add_box("arena_floor", (0, 0, -0.05), (26, 26, 0.10), surface, bevel=0)
        if variant == "squash_court":
            wall = mat_principled("court_wall", (238, 236, 230), roughness=0.52)
            line = mat_principled("court_line", (176, 40, 44), roughness=0.5)
            tin = mat_principled("court_tin", (52, 56, 62), roughness=0.42)
            for sign in (-1, 1):
                add_box(
                    "court_wall",
                    (sign * (boundary + 0.28), 0, 0.90),
                    (0.55, outer * 2, 1.80),
                    wall,
                    bevel=0.02,
                )
                add_box(
                    "court_wall",
                    (0, sign * (boundary + 0.28), 0.90),
                    (boundary * 2, 0.55, 1.80),
                    wall,
                    bevel=0.02,
                )
                add_box(
                    "court_line",
                    (sign * boundary, 0, 0.012),
                    (0.06, boundary * 2, 0.024),
                    line,
                    bevel=0,
                )
                add_box(
                    "court_line",
                    (0, sign * boundary, 0.012),
                    (boundary * 2, 0.06, 0.024),
                    line,
                    bevel=0,
                )
            add_box(
                "court_tin",
                (0, -boundary - 0.02, 0.16),
                (boundary * 2, 0.08, 0.32),
                tin,
                bevel=0.01,
            )
            add_box(
                "short_line",
                (0, -boundary * 0.28, 0.012),
                (boundary * 2, 0.055, 0.024),
                line,
                bevel=0,
            )
        elif variant == "ice_rink":
            board = mat_principled("dasher_board", (240, 240, 238), roughness=0.34)
            kick = mat_principled("kick_plate", (198, 176, 42), roughness=0.4)
            blue = mat_principled("rink_blue", (44, 78, 176), roughness=0.3)
            red = mat_principled("rink_red", (188, 40, 44), roughness=0.3)
            for sign in (-1, 1):
                add_box(
                    "dasher_board",
                    (sign * (boundary + 0.22), 0, 0.42),
                    (0.42, outer * 2, 0.84),
                    board,
                    bevel=0.03,
                )
                add_box(
                    "dasher_board",
                    (0, sign * (boundary + 0.22), 0.42),
                    (boundary * 2, 0.42, 0.84),
                    board,
                    bevel=0.03,
                )
                add_box(
                    "kick_plate",
                    (sign * (boundary + 0.02), 0, 0.07),
                    (0.06, boundary * 2, 0.14),
                    kick,
                    bevel=0,
                )
                add_box(
                    "rink_blue",
                    (0, sign * boundary * 0.42, 0.008),
                    (boundary * 2, 0.16, 0.016),
                    blue,
                    bevel=0,
                )
            add_box("rink_red", (0, 0, 0.008), (boundary * 2, 0.10, 0.016), red, bevel=0)
            add_cylinder("face_off_circle", (0, 0, 0.006), boundary * 0.32, 0.012, red, vertices=64)
            add_cylinder(
                "face_off_inner", (0, 0, 0.009), boundary * 0.30, 0.014, surface, vertices=64
            )
        elif variant == "bumper_car_arena":
            rail = mat_principled("arena_rail", (206, 176, 52), roughness=0.34, metallic=0.45)
            pad = mat_principled("rail_pad", (176, 44, 48), roughness=0.5)
            for sign in (-1, 1):
                add_box(
                    "rail_pad",
                    (sign * (boundary + 0.16), 0, 0.22),
                    (0.30, outer * 2, 0.44),
                    pad,
                    bevel=0.06,
                )
                add_box(
                    "rail_pad",
                    (0, sign * (boundary + 0.16), 0.22),
                    (boundary * 2, 0.30, 0.44),
                    pad,
                    bevel=0.06,
                )
                add_segment(
                    "arena_rail",
                    (sign * (boundary + 0.16), -outer, 0.50),
                    (sign * (boundary + 0.16), outer, 0.50),
                    0.05,
                    rail,
                )
            for index in range(26):
                angle = index * math.tau / 26
                add_cylinder(
                    f"floor_stud_{index}",
                    (math.cos(angle) * boundary * 0.55, math.sin(angle) * boundary * 0.55, 0.004),
                    0.05,
                    0.008,
                    rail,
                    vertices=10,
                )
        else:  # parcel_sorter
            guide = mat_principled("sorter_guide", (168, 172, 178), roughness=0.3, metallic=0.7)
            belt = mat_principled("sorter_belt", (44, 46, 50), roughness=0.72)
            for sign in (-1, 1):
                add_box(
                    "sorter_guide",
                    (sign * (boundary + 0.14), 0, 0.16),
                    (0.26, outer * 2, 0.32),
                    guide,
                    bevel=0.03,
                )
                add_box(
                    "sorter_guide",
                    (0, sign * (boundary + 0.14), 0.16),
                    (boundary * 2, 0.26, 0.32),
                    guide,
                    bevel=0.03,
                )
            for index in range(30):
                y = -boundary + (index + 0.5) * (boundary * 2 / 30)
                add_cylinder(
                    f"sorter_roller_{index}", (0, y, 0.02), 0.05, boundary * 2, belt, vertices=12
                )
                bpy.data.objects[f"sorter_roller_{index}"].rotation_euler = (0, math.pi / 2, 0)
        return

    # Table-form variants: bed, carcass, legs, cushions, rails.
    bed_top = 0.0
    bed_depth = 0.34
    cushion_h = 0.30

    if variant == "billiards_table":
        rail_mat = pbr_or(
            ("Wood062",), "rail_wood", scale=2.0, tint=(150, 96, 58)
        ) or mat_principled("rail_wood", (44, 22, 11), roughness=0.34)
        frame_mat = mat_principled("table_frame", (58, 30, 16), roughness=0.36)
        cushion_mat = pbr_or(
            ("Fabric034",), "cushion_felt", scale=6.0, tint=(30, 96, 58)
        ) or mat_principled("cushion_felt", (10, 44, 26), roughness=0.92)
        floor_mat = pbr_or(
            ("Carpet013",), "room_floor", scale=14.0, tint=(120, 104, 92)
        ) or mat_principled("room_floor", (48, 40, 34), roughness=0.72)
    elif variant == "pinball_playfield":
        rail_mat = pbr_or(
            ("Metal007",), "playfield_rail", scale=3.0, tint=(200, 204, 210)
        ) or mat_principled("playfield_rail", (170, 176, 184), roughness=0.18, metallic=0.9)
        frame_mat = mat_principled("cabinet_side", (26, 28, 34), roughness=0.44)
        cushion_mat = mat_principled(
            "playfield_lane", (150, 156, 166), roughness=0.22, metallic=0.7
        )
        floor_mat = pbr_or(
            ("Carpet013",), "room_floor", scale=14.0, tint=(86, 78, 96)
        ) or mat_principled("room_floor", (44, 40, 52), roughness=0.72)
    elif variant == "foosball_pitch":
        rail_mat = mat_principled("foos_frame", (146, 108, 62), roughness=0.5)
        frame_mat = mat_principled("foos_cabinet", (110, 78, 44), roughness=0.55)
        cushion_mat = mat_principled("foos_wall", (188, 190, 196), roughness=0.3, metallic=0.6)
        floor_mat = pbr_or(("Carpet013",), "room_floor", scale=14.0, tint=(92, 86, 96)) or (
            mat_principled("room_floor", (48, 44, 52), roughness=0.72)
        )
    else:  # air_hockey_table
        rail_mat = pbr_or(
            ("Metal007",), "rail_alloy", scale=3.0, tint=(206, 210, 216)
        ) or mat_principled("rail_alloy", (176, 182, 190), roughness=0.20, metallic=0.85)
        frame_mat = mat_principled("table_frame", (30, 32, 38), roughness=0.42)
        cushion_mat = mat_principled(
            "cushion_alloy", (168, 174, 182), roughness=0.26, metallic=0.75
        )
        floor_mat = pbr_or(
            ("Carpet013",), "room_floor", scale=14.0, tint=(78, 80, 88)
        ) or mat_principled("room_floor", (52, 54, 60), roughness=0.7)

    add_box("room_floor", (0, 0, -bed_depth - 2.4), (30, 30, 0.4), floor_mat, bevel=0)
    add_box("table_bed", (0, 0, bed_top - 0.06), (outer * 2, outer * 2, 0.12), surface, bevel=0.01)
    # The carcass must sit strictly BELOW the bed.  Sharing a top face at z=0 makes the two
    # coplanar and Cycles resolves the z-fight arbitrarily, which once showed the dark frame
    # through the felt and turned the whole playing surface near-black.
    add_box(
        "table_carcass",
        (0, 0, -0.12 - bed_depth),
        (outer * 2 - 0.1, outer * 2 - 0.1, bed_depth * 2),
        frame_mat,
        bevel=0.05,
    )
    leg_inset = outer - 0.62
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(
                "table_leg",
                (sx * leg_inset, sy * leg_inset, -bed_depth - 1.25),
                (0.46, 0.46, 2.5),
                frame_mat,
                bevel=0.04,
            )

    if variant == "foosball_pitch":
        paint = mat_principled("pitch_paint", (236, 238, 240), roughness=0.55)
        add_cylinder("centre_circle", (0, 0, 0.004), boundary * 0.30, 0.008, paint, vertices=64)
        add_cylinder(
            "centre_circle_in", (0, 0, 0.006), boundary * 0.27, 0.008, surface, vertices=64
        )
        add_box("halfway_line", (0, 0, 0.004), (boundary * 2, 0.05, 0.008), paint, bevel=0)
        for sign in (-1, 1):
            add_box(
                "penalty_box",
                (0, sign * boundary * 0.66, 0.004),
                (boundary * 1.1, 0.05, 0.008),
                paint,
                bevel=0,
            )
            add_box(
                "goal_mouth",
                (0, sign * (boundary + rail_w / 2), 0.14),
                (boundary * 0.42, rail_w, 0.28),
                frame_mat,
                bevel=0.02,
            )
            add_box(
                "rail",
                (sign * (boundary + rail_w / 2), 0, cushion_h / 2),
                (rail_w, outer * 2, cushion_h * 1.05),
                rail_mat,
                bevel=0.05,
            )
            add_box(
                "cushion",
                (sign * boundary, 0, cushion_h / 2),
                (0.22, boundary * 2, cushion_h),
                cushion_mat,
                bevel=0.06,
            )
            add_box(
                "rail",
                (0, sign * (boundary + rail_w / 2), cushion_h / 2),
                (boundary * 2, rail_w, cushion_h * 1.05),
                rail_mat,
                bevel=0.05,
            )
    elif variant == "air_hockey_table":
        # A real air-hockey deck: perforations, a printed centre circle, and goal mouths cut
        # into the two end rails.  The flat pale tray this used to be had none of them.
        hole = mat_principled("deck_hole", (18, 22, 30), roughness=0.7)
        paint = mat_principled("deck_paint", (226, 230, 236), roughness=0.5)
        step = boundary * 2 / 26.0
        for ix in range(26):
            for iy in range(26):
                x = -boundary + (ix + 0.5) * step
                y = -boundary + (iy + 0.5) * step
                add_cylinder("deck_hole", (x, y, 0.005), 0.022, 0.014, hole, vertices=8)
        add_cylinder("centre_circle", (0, 0, 0.004), boundary * 0.30, 0.008, paint, vertices=64)
        add_cylinder(
            "centre_circle_inner", (0, 0, 0.006), boundary * 0.26, 0.008, surface, vertices=64
        )
        add_box("centre_line", (0, 0, 0.004), (boundary * 2, 0.05, 0.008), paint, bevel=0)
        goal_half = boundary * 0.30
        for sign in (-1, 1):
            add_box(
                "rail",
                (sign * (boundary + rail_w / 2), 0, cushion_h / 2),
                (rail_w, outer * 2, cushion_h * 1.05),
                rail_mat,
                bevel=0.05,
            )
            add_box(
                "cushion",
                (sign * boundary, 0, cushion_h / 2),
                (0.22, boundary * 2, cushion_h),
                cushion_mat,
                bevel=0.06,
            )
            for offset in (
                -(goal_half + (boundary - goal_half) / 2),
                goal_half + (boundary - goal_half) / 2,
            ):
                add_box(
                    "end_rail",
                    (offset, sign * (boundary + rail_w / 2), cushion_h / 2),
                    (boundary - goal_half, rail_w, cushion_h * 1.05),
                    rail_mat,
                    bevel=0.05,
                )
            add_box(
                "goal_mouth",
                (0, sign * (boundary + rail_w / 2), cushion_h * 0.22),
                (goal_half * 2, rail_w, cushion_h * 0.44),
                frame_mat,
                bevel=0.02,
            )
    else:
        pocket_r = 0.30
        gap = pocket_r * 1.9
        seg = (boundary - gap) / 2.0
        for sign in (-1, 1):
            for offset in (-(gap / 2 + seg / 2 + gap / 2), (gap / 2 + seg / 2 + gap / 2)):
                add_box(
                    "cushion",
                    (sign * boundary, offset, cushion_h / 2),
                    (0.22, seg, cushion_h),
                    cushion_mat,
                    bevel=0.06,
                )
                add_box(
                    "cushion",
                    (offset, sign * boundary, cushion_h / 2),
                    (seg, 0.22, cushion_h),
                    cushion_mat,
                    bevel=0.06,
                )
        # Rails sit outboard of the cushions.  The two runs must BUTT, not overlap: giving
        # both the full outer span made them interpenetrate at the corners and the coplanar
        # faces z-fought into solid black squares.
        for sign in (-1, 1):
            add_box(
                "rail",
                (sign * (boundary + rail_w / 2), 0, cushion_h / 2),
                (rail_w, outer * 2, cushion_h * 1.05),
                rail_mat,
                bevel=0.05,
            )
            add_box(
                "rail",
                (0, sign * (boundary + rail_w / 2), cushion_h / 2),
                (boundary * 2, rail_w, cushion_h * 1.05),
                rail_mat,
                bevel=0.05,
            )
        if variant == "billiards_table":
            pocket_mat = mat_principled("pocket", (14, 12, 10), roughness=0.95)
            spots = [
                (-boundary, -boundary),
                (boundary, -boundary),
                (-boundary, boundary),
                (boundary, boundary),
                (-boundary, 0.0),
                (boundary, 0.0),
            ]
            for index, (px, py) in enumerate(spots):
                add_cylinder(
                    f"pocket_{index}", (px, py, -0.09), pocket_r, 0.26, pocket_mat, vertices=40
                )

    # No visible pendant fixture.  A billiards room's characteristic light hangs directly
    # over the table, which for an overhead camera sits between the lens and the subject and
    # simply occludes the play area.  The fixtures are emissive panels held outside the
    # frustum instead.  Area lights emit along their local -Z, i.e. downward; do not rotate.
    for offset in (-1, 1):
        bpy.ops.object.light_add(type="AREA", location=(offset * outer * 1.05, 0, 7.4))
        lamp = bpy.context.object
        lamp.name = f"softbox_{offset}"
        lamp.data.energy = 340.0
        lamp.data.shape = "RECTANGLE"
        lamp.data.size = 5.0
        lamp.data.size_y = 3.0
        lamp.visible_camera = False


def bounce_polyline(parameters: dict[str, Any]) -> list[tuple[float, float]]:
    obj = parameters["objects"][0]
    x, y = map(float, obj["initial_center"])
    direction = float(obj["direction"])
    dx, dy = math.cos(direction), math.sin(direction)
    radius = float(obj["radius"])
    left, right = 60 + radius, IMAGE_SIZE - 60 - radius
    top, bottom = 60 + radius, IMAGE_SIZE - 60 - radius
    points = [(x, y)]
    for _ in range(int(parameters["num_bounces"])):
        tx = ((right - x) / dx) if dx > 0 else ((left - x) / dx) if dx < 0 else float("inf")
        ty = ((bottom - y) / dy) if dy > 0 else ((top - y) / dy) if dy < 0 else float("inf")
        positive = [value for value in (tx, ty) if value > 1e-7]
        travel = min(positive)
        x += dx * travel
        y += dy * travel
        if abs(travel - tx) < 1e-5:
            x = right if dx > 0 else left
            dx = -dx
        if abs(travel - ty) < 1e-5:
            y = bottom if dy > 0 else top
            dy = -dy
        points.append((x, y))
    return points


def rolling_orientation(
    points: Sequence[Sequence[float]],
    progress: float,
    radius_px: float,
) -> Any:
    """Orientation of a ball that has rolled without slipping along a polyline.

    A sphere that translates without spinning reads as a moving sprite, not an object --
    it is the most immediate cue separating "a ball" from "a circle".  Real rolling ties
    rotation to distance exactly: theta = d / r about the axis perpendicular to travel.

    Computed by walking the path from the start rather than accumulating per frame, so it
    is correct for probe renders where frames are produced out of order.

    Args:
        points: Polyline vertices in image pixels.
        progress: Fraction of total arc length travelled, 0-1.
        radius_px: Ball radius in image pixels.

    Returns:
        A mathutils.Quaternion for the ball's orientation.
    """
    from mathutils import Quaternion

    orientation = Quaternion((1.0, 0.0, 0.0, 0.0))
    if radius_px <= 0:
        return orientation
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    remaining = min(max(progress, 0.0), 1.0) * sum(lengths)
    for (start, end), length in zip(zip(points, points[1:]), lengths):
        if length <= 1e-9:
            continue
        travelled = min(remaining, length)
        # Image y grows downward while world y grows up, so flip dy to get the world
        # travel direction before deriving the roll axis.
        direction = Vector(((end[0] - start[0]) / length, -(end[1] - start[1]) / length, 0.0))
        axis = Vector((direction.y, -direction.x, 0.0))
        if axis.length > 1e-9:
            orientation = Quaternion(axis.normalized(), travelled / radius_px) @ orientation
        remaining -= travelled
        if remaining <= 1e-9:
            break
    return orientation


def interpolate_polyline(points: Sequence[Sequence[float]], progress: float) -> tuple[float, float]:
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    target = min(max(progress, 0.0), 1.0) * total
    consumed = 0.0
    for index, (start, end, length) in enumerate(zip(points, points[1:], lengths)):
        if consumed + length >= target or index == len(lengths) - 1:
            alpha = 0.0 if length == 0 else (target - consumed) / length
            return (start[0] + (end[0] - start[0]) * alpha, start[1] + (end[1] - start[1]) * alpha)
        consumed += length
    return tuple(points[-1])


def build_o15(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    obj = parameters["objects"][0]
    color = obj["color"]
    boundary = abs(px_to_world((60, 60))[0])

    if CAMERA.scene_detail == "real":
        add_table_scene(variant, texture, boundary)
        setup_camera_and_lights(variant=variant, ortho_scale=11.35)
    else:
        add_floor(texture, roughness=0.68 if variant != "air_hockey_table" else 0.32)
        setup_camera_and_lights(variant=variant, ortho_scale=11.35)
        wood = mat_principled("walnut_rail", (88, 43, 22), roughness=0.48)
        metal = mat_principled("hockey_rail", (125, 150, 165), roughness=0.24, metallic=0.7)
        tray = mat_principled("tray_wood", (116, 68, 32), roughness=0.58)
        rail_mat = (
            wood
            if variant == "billiards_table"
            else metal
            if variant == "air_hockey_table"
            else tray
        )
        inner_span = WORLD_SIZE - 2 * (60 / IMAGE_SIZE * WORLD_SIZE)
        for x in (-boundary, boundary):
            add_box(
                "table_rail", (x, 0, 0.28), (0.22, inner_span + 0.22, 0.55), rail_mat, bevel=0.08
            )
        for y in (-boundary, boundary):
            add_box(
                "table_rail", (0, y, 0.28), (inner_span + 0.22, 0.22, 0.55), rail_mat, bevel=0.08
            )

    # A puck slides on its air film and a vacuum drives on wheels; balls roll.
    slides = variant in {
        "air_hockey_table",
        "robot_vacuum",
        "ice_rink",
        "bumper_car_arena",
        "parcel_sorter",
        "factory_floor",
    }
    radius_world = float(obj["radius"]) / IMAGE_SIZE * WORLD_SIZE

    if CAMERA.scene_detail == "real" and variant == "billiards_table":
        ball_mat = mat_billiard_ball("moving_object", color)
    else:
        # The metadata colour is carried into every staging even where the domain would
        # dictate otherwise -- a real pinball is bare steel and a robot vacuum is white --
        # because most VBVR evaluators threshold on colour.  Hue is preserved; only the
        # finish changes.
        ball_mat = mat_principled(
            "moving_object",
            color,
            roughness=0.16 if variant in {"pinball_playfield", "bowling_lane"} else 0.30,
            metallic=0.55 if variant == "pinball_playfield" else 0.0,
        )

    if variant == "robot_vacuum":
        # A disc chassis with a sprung bumper ring, a top control panel and a side brush --
        # the four cues that make an overhead disc read as a vacuum rather than a puck.
        shell = mat_principled("vacuum_shell", (238, 238, 236), roughness=0.34)
        bumper = mat_principled("vacuum_bumper", (44, 46, 50), roughness=0.46)
        moving = add_cylinder(
            "vacuum_body", (0, 0, 0.085), radius_world * 0.90, 0.17, shell, vertices=48
        )
        moving_z = 0.085
        ring = add_cylinder("vacuum_bumper", (0, 0, 0.055), radius_world, 0.10, bumper, vertices=48)
        panel = add_cylinder(
            "vacuum_panel", (0, 0, 0.175), radius_world * 0.34, 0.02, ball_mat, vertices=32
        )
        brush = add_cylinder(
            "vacuum_brush",
            (radius_world * 0.62, radius_world * 0.52, 0.03),
            radius_world * 0.26,
            0.03,
            bumper,
            vertices=20,
        )
        for extra in (ring, panel, brush):
            extra.parent = moving
    elif variant == "air_hockey_table":
        moving = add_cylinder("air_hockey_puck", (0, 0, 0.14), radius_world, 0.22, ball_mat)
        moving_z = 0.14
        lip = add_cylinder(
            "puck_lip", (0, 0, 0.245), radius_world * 0.62, 0.03, ball_mat, vertices=32
        )
        lip.parent = moving
    elif variant == "ice_rink":
        moving = add_cylinder(
            "hockey_puck", (0, 0, 0.06), radius_world, 0.12, ball_mat, vertices=40
        )
        moving_z = 0.06
        chamfer = add_cylinder(
            "puck_chamfer", (0, 0, 0.125), radius_world * 0.88, 0.02, ball_mat, vertices=32
        )
        chamfer.parent = moving
    elif variant == "bumper_car_arena":
        # A dodgem: moulded tub, rubber bump ring, seat back and the pole to the ceiling grid.
        rubber = mat_principled("bumper_ring", (34, 34, 38), roughness=0.7)
        pole = mat_principled("pickup_pole", (176, 180, 188), roughness=0.28, metallic=0.8)
        moving = add_cylinder(
            "dodgem_tub", (0, 0, 0.15), radius_world * 0.92, 0.30, ball_mat, vertices=40
        )
        moving_z = 0.17
        ring = add_cylinder("bumper_ring", (0, 0, 0.09), radius_world, 0.13, rubber, vertices=40)
        seat = add_box(
            "dodgem_seat",
            (-radius_world * 0.34, 0, 0.34),
            (radius_world * 0.5, radius_world * 1.1, 0.30),
            ball_mat,
            bevel=0.04,
        )
        mast = add_segment(
            "pickup_pole",
            (-radius_world * 0.30, 0, 0.44),
            (-radius_world * 0.30, 0, 1.30),
            0.022,
            pole,
        )
        for extra in (ring, seat, mast):
            extra.parent = moving
    elif variant == "factory_floor":
        # A stacking tote.  The metadata hue is kept -- most VBVR evaluators threshold on
        # colour -- and only the form and finish become domain-real: a ribbed plastic
        # crate with a lip and a printed panel instead of a bare saturated sphere.
        lip = mat_principled("tote_lip", (46, 48, 52), roughness=0.44)
        panel = mat_principled("tote_panel", (238, 236, 230), roughness=0.58)
        moving = add_box(
            "tote",
            (0, 0, 0.17),
            (radius_world * 2.45, radius_world * 2.05, 0.34),
            ball_mat,
            bevel=0.03,
        )
        moving_z = 0.17
        # A lip is a RIM, not a slab. Modelling it as one box larger than the tote hid
        # the metadata hue completely from a nadir camera -- measured 2226 -> 362 answer
        # pixels against the billiards staging, i.e. 84% of the colour the evaluator
        # thresholds on. Four perimeter bars INSIDE the footprint keep the top face open.
        half_x = radius_world * 1.225
        half_y = radius_world * 1.025
        rim = 0.055
        extras = [
            add_box(
                "tote_lip_x",
                (sign * (half_x - rim / 2), 0, 0.342),
                (rim, half_y * 2, 0.04),
                lip,
                bevel=0.008,
            )
            for sign in (-1, 1)
        ]
        extras += [
            add_box(
                "tote_lip_y",
                (0, sign * (half_y - rim / 2), 0.342),
                (half_x * 2, rim, 0.04),
                lip,
                bevel=0.008,
            )
            for sign in (-1, 1)
        ]
        extras.append(
            add_box(
                "tote_panel",
                (half_x * 0.42, 0, 0.352),
                (radius_world * 0.55, radius_world * 0.44, 0.008),
                panel,
                bevel=0,
            )
        )
        for extra in extras:
            extra.parent = moving
    elif variant == "parcel_sorter":
        # A taped cardboard carton with a label, sliding between the guides.
        tape = mat_principled("carton_tape", (206, 190, 148), roughness=0.5)
        label = mat_principled("carton_label", (242, 240, 234), roughness=0.6)
        moving = add_box(
            "parcel",
            (0, 0, 0.13),
            (radius_world * 1.7, radius_world * 1.4, 0.26),
            ball_mat,
            bevel=0.02,
        )
        moving_z = 0.13
        seam = add_box(
            "carton_tape",
            (0, 0, 0.262),
            (radius_world * 1.72, radius_world * 0.22, 0.01),
            tape,
            bevel=0,
        )
        tag = add_box(
            "carton_label",
            (radius_world * 0.3, 0, 0.266),
            (radius_world * 0.7, radius_world * 0.6, 0.008),
            label,
            bevel=0,
        )
        for extra in (seam, tag):
            extra.parent = moving
    elif variant == "squash_court":
        moving = add_sphere("squash_ball", (0, 0, radius_world), radius_world, ball_mat)
        moving_z = radius_world
        dot = add_sphere(
            "ball_dot",
            (0, 0, radius_world * 1.9),
            radius_world * 0.22,
            mat_principled("ball_dot", (232, 226, 60), roughness=0.5),
        )
        dot.parent = moving
    elif variant == "foosball_pitch":
        moving = add_sphere("foos_ball", (0, 0, radius_world), radius_world, ball_mat)
        moving_z = radius_world
    elif variant == "bowling_lane":
        moving = add_sphere("bowling_ball", (0, 0, radius_world), radius_world, ball_mat)
        moving_z = radius_world
        hole = mat_principled("finger_hole", (16, 16, 20), roughness=0.6)
        for angle, spread in ((0.0, 0.0), (2.4, 0.30), (4.0, 0.30)):
            drilled = add_sphere(
                f"finger_hole_{angle}",
                (
                    math.cos(angle) * radius_world * spread,
                    math.sin(angle) * radius_world * spread,
                    radius_world * 0.94,
                ),
                radius_world * 0.15,
                hole,
            )
            drilled.parent = moving
    else:
        names = {"billiards_table": "billiard_ball", "pinball_playfield": "pinball"}
        moving = add_sphere(
            names.get(variant, "moving_object"), (0, 0, radius_world), radius_world, ball_mat
        )
        moving_z = radius_world

    initial_world = px_to_world(obj["initial_center"])
    direction = float(obj["direction"])
    # The abstract twin communicates the launch direction with an overlaid arrow.  A
    # real billiards clip never contains one, so the natural staging carries the same
    # information with an in-domain implement aimed along the same vector: a cue, a
    # mallet, or a release chute.  Information content is unchanged (this is still a
    # matched pair); only the representation is natural.
    arrow = add_launch_implement(
        variant,
        initial_world,
        (math.cos(direction), -math.sin(direction)),
        radius_world,
    )
    points = bounce_polyline(parameters)
    expected = tuple(map(float, obj["final_center"]))
    computed = points[-1]
    error = math.dist(computed, expected)
    hold = 8
    animation = frame_count - hold

    rolls = not slides
    if rolls:
        moving.rotation_mode = "QUATERNION"

    def dynamic(frame: int) -> None:
        progress = min(frame, animation - 1) / max(animation - 1, 1)
        px = interpolate_polyline(points, progress)
        x, y = px_to_world(px)
        moving.location = (x, y, moving_z)
        if rolls:
            moving.rotation_quaternion = rolling_orientation(points, progress, float(obj["radius"]))
        set_objects_visible(arrow, frame < 2)

    return RenderState(
        "O-15",
        variant,
        frame_count,
        dynamic,
        {
            "bounce_points": [list(point) for point in points[1:]],
            "computed_final_center": list(computed),
            "expected_final_center": list(expected),
            "endpoint_error_pixels": error,
            "endpoint_within_tolerance": error < 0.02,
            "num_bounces_exact": len(points) - 1 == int(parameters["num_bounces"]),
        },
        key_points={
            "initial_center": (*initial_world, moving_z),
            "final_center": (*px_to_world(computed), moving_z),
        },
    )


def mat_backlit_panel(name: str, strength: float, color: Sequence[float] = (255, 253, 248)):
    """An evenly emitting panel, for the surface these scenes are lit THROUGH.

    Every O-17 staging is a transmission scene -- filters, glass, gels, dye -- so the light
    has to come from behind the coloured element rather than from above it.  That is the
    substitution this family needed: subtractive mixing is what happens to transmitted
    light, and it cannot read correctly off a top-lit opaque disc.

    Args:
        name: Material name.
        strength: Emission strength.
        color: Emitted 0-255 RGB.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    for node in list(nodes):
        if node.type != "OUTPUT_MATERIAL":
            nodes.remove(node)
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = rgb(color)
    emission.inputs["Strength"].default_value = strength
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material


def mat_transmissive(name: str, color: Sequence[float], *, density: float = 0.55):
    """Coloured glass: transmissive, tinted, glossy.

    Args:
        name: Material name.
        color: 0-255 RGB of the glass.
        density: Transmission weight.  Full transmission with a saturated tint
            absorbs nearly everything and renders near-black over a backlight,
            so this stays partial and the element keeps its own colour.

    Returns:
        The material.
    """
    material = mat_principled(name, color, roughness=0.05, transmission=1.0, alpha=1.0)
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None and "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    return material


def mat_watercolour(
    name: str, color: Sequence[float], *, alpha: float, radius: float, profile: dict[str, Any]
) -> bpy.types.Material:
    """A wash whose SHAPE lives in the shader, not in geometry.

    Two earlier geometric attempts are why this is a material.  Seven identical lobes
    around a disc give a symmetric scalloped flower; twenty jittered lobes plus a larger
    darker copy underneath give a ragged outline but still read as a bevelled cut-out,
    because every lobe is a flattened sphere and a flattened sphere has a dome.  A stain
    has no thickness to shade, so the shape has to come from an alpha mask on a flat
    surface instead.

    The mask is a radial threshold displaced by two octaves of noise: a coarse one for the
    bulges a wash makes as it creeps across the sheet, a fine one for fibre-level
    raggedness.  The same fine octave modulates alpha inside the pool, which is the
    granulation of pigment settling unevenly.  Proximity to the boundary drives a mix
    toward a darker version of the same colour, which is the hard edge a drying wash
    leaves where pigment migrates outward.

    Only VALUE is scaled for the rim; hue and saturation are untouched, because those are
    the channels a colour-thresholding evaluator reads to recover the answer.

    Args:
        name: Material name.
        color: Pigment 0-255 RGB, exactly as the metadata states it.
        alpha: Peak opacity. Below one so the plate's paper grain reads through the
            colour when the layer is composited.
        radius: Nominal pool radius in the object's local units.
        profile: An entry from ``WASH_PROFILES`` describing what the pigment is sitting in.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.78

    coords = nodes.new("ShaderNodeTexCoord")
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    links.new(coords.outputs["Object"], length.inputs[0])

    def noise(scale: float, detail: float) -> Any:
        node = nodes.new("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = 0.62
        links.new(coords.outputs["Object"], node.inputs["Vector"])
        return node

    coarse = noise(profile["coarse"][0], 5.0)
    fine = noise(profile["fine"][0], 4.0)

    def scaled(source: Any, factor: float) -> Any:
        node = nodes.new("ShaderNodeMath")
        node.operation = "MULTIPLY"
        node.inputs[1].default_value = factor
        links.new(source, node.inputs[0])
        return node

    def added(first: Any, second: Any) -> Any:
        node = nodes.new("ShaderNodeMath")
        node.operation = "ADD"
        links.new(first, node.inputs[0])
        links.new(second, node.inputs[1])
        return node

    # edge = radius * (0.92 + 0.42*coarse + 0.07*fine): a per-direction boundary.  The
    # constant is set so the pool's mean area matches the v1 shape it replaces -- the
    # answer is read off this blob, so its size is not a free parameter.
    edge = nodes.new("ShaderNodeMath")
    edge.operation = "ADD"
    edge.inputs[1].default_value = radius * 0.92
    links.new(
        added(
            scaled(coarse.outputs["Fac"], radius * profile["coarse"][1]).outputs[0],
            scaled(fine.outputs["Fac"], radius * profile["fine"][1]).outputs[0],
        ).outputs[0],
        edge.inputs[0],
    )

    inside = nodes.new("ShaderNodeMath")
    inside.operation = "SUBTRACT"
    links.new(length.outputs["Value"], inside.inputs[0])
    links.new(edge.outputs[0], inside.inputs[1])

    def ramp(low: float, high: float, start: float, stop: float) -> Any:
        node = nodes.new("ShaderNodeMapRange")
        node.clamp = True
        node.inputs["From Min"].default_value = low
        node.inputs["From Max"].default_value = high
        node.inputs["To Min"].default_value = start
        node.inputs["To Max"].default_value = stop
        links.new(inside.outputs[0], node.inputs["Value"])
        return node

    # How fast alpha falls off at the boundary: crisp where a wash dried, softer where a
    # colony is still spreading.
    mask = ramp(-radius * profile["edge_band"], 0.0, 1.0, 0.0)
    rim = ramp(-radius * profile["rim_reach"], -radius * 0.02, 0.0, 0.90)

    granulation = nodes.new("ShaderNodeMath")
    granulation.operation = "ADD"
    granulation.inputs[1].default_value = 1.0 - profile["granulation"] / 2
    links.new(scaled(fine.outputs["Fac"], profile["granulation"]).outputs[0], granulation.inputs[0])

    density = nodes.new("ShaderNodeMath")
    density.operation = "MULTIPLY"
    links.new(mask.outputs["Result"], density.inputs[0])
    links.new(granulation.outputs[0], density.inputs[1])

    opacity = nodes.new("ShaderNodeMath")
    opacity.operation = "MULTIPLY"
    opacity.use_clamp = True
    opacity.inputs[1].default_value = alpha
    links.new(density.outputs[0], opacity.inputs[0])
    links.new(opacity.outputs[0], bsdf.inputs["Alpha"])

    tint = nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs["A"].default_value = rgb(color)
    tint.inputs["B"].default_value = tuple(c * profile["rim_darkness"] for c in rgb(color)[:3]) + (
        1.0,
    )
    links.new(rim.outputs["Result"], tint.inputs["Factor"])
    links.new(tint.outputs["Result"], bsdf.inputs["Base Color"])

    material.diffuse_color = rgb(color, alpha)
    material.surface_render_method = "DITHERED"
    return material


def watercolour_wash(
    name: str, radius: float, color: Sequence[float], *, height: float, profile: dict[str, Any]
) -> list[bpy.types.Object]:
    """Build one wash as a flat disc carrying the shader above.

    The disc is cut generously wider than the pool so the shader's boundary, not the
    mesh's, is what the camera sees.

    Args:
        name: Object and material name.
        radius: Nominal pool radius in world units.
        color: Pigment 0-255 RGB.
        height: World height above the sheet, which sets the draw order against the other
            washes rather than any visible thickness.
        profile: An entry from ``WASH_PROFILES``.

    Returns:
        The single disc, as a list for symmetry with the other blob builders.
    """
    disc = add_cylinder(
        name,
        (0, 0, height),
        radius * 1.60,
        0.004,
        mat_watercolour(
            f"{name}_wash", color, alpha=profile["alpha"], radius=radius, profile=profile
        ),
        vertices=96,
    )
    disc.visible_shadow = False
    return [disc]


def make_blob(
    name: str,
    variant: str,
    radius: float,
    material: bpy.types.Material,
    *,
    is_mix: bool = False,
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Build one coloured element, as the object its domain actually uses.

    Args:
        name: Base name.
        variant: O-17 variant id.
        radius: Element radius in world units.
        material: The element's colour material.
        is_mix: True for the overlap element, which carries no mount or rim of its own.

    Returns:
        (root empty, the pieces parented to it).
    """
    root = bpy.data.objects.new(name + "_root", None)
    bpy.context.collection.objects.link(root)
    pieces: list[bpy.types.Object] = []

    if variant == "filter_lightbox":
        pieces.append(
            add_cylinder(name, (0, 0, 0.055), radius * 0.90, 0.035, material, vertices=64)
        )
        if not is_mix:
            ring = mat_principled(f"{name}_ring", (176, 180, 186), roughness=0.32, metallic=0.85)
            pieces.append(
                add_cylinder(f"{name}_ring", (0, 0, 0.06), radius, 0.075, ring, vertices=64)
            )
            pieces.append(
                add_cylinder(
                    f"{name}_ring_bore", (0, 0, 0.065), radius * 0.90, 0.085, material, vertices=64
                )
            )
            knurl = mat_principled(f"{name}_knurl", (150, 154, 160), roughness=0.44, metallic=0.8)
            for index in range(36):
                angle = index * math.tau / 36
                pieces.append(
                    add_box(
                        f"{name}_knurl_{index}",
                        (math.cos(angle) * radius * 0.99, math.sin(angle) * radius * 0.99, 0.06),
                        (0.03, 0.03, 0.07),
                        knurl,
                        bevel=0,
                    )
                )
    elif variant == "lego_plates":
        # A translucent round plate.  LEGO's transparent parts are the same ABS with a
        # transmission weight, so overlapping two of them IS subtractive mixing in the
        # domain's own idiom -- which is what O-17 asks for, staged as a toy rather than as
        # a laboratory filter.  The plate is square-ish and thin, and it carries its own
        # studs, which is what stops it reading as a generic coloured disc.
        plate_side = radius * 1.62
        pieces.append(
            add_box(name, (0, 0, 0.048), (plate_side, plate_side, 0.026), material, bevel=0.004)
        )
        pieces.extend(
            add_lego_studs(
                name,
                (0.0, 0.0),
                0.061,
                (plate_side, plate_side),
                material,
                radius * 0.54,
                max_studs=16,
            )
        )
    elif variant == "stained_glass":
        pieces.append(add_cylinder(name, (0, 0, 0.05), radius * 0.93, 0.03, material, vertices=64))
        if not is_mix:
            came = mat_principled(f"{name}_came", (78, 80, 84), roughness=0.5, metallic=0.6)
            pieces.append(
                add_cylinder(f"{name}_came", (0, 0, 0.05), radius, 0.045, came, vertices=64)
            )
            pieces.append(
                add_cylinder(
                    f"{name}_came_bore", (0, 0, 0.052), radius * 0.93, 0.05, material, vertices=64
                )
            )
    elif variant == "lighting_gels":
        # A punched gel swatch: thin, slightly domed, with a curled edge.
        pieces.append(add_cylinder(name, (0, 0, 0.022), radius, 0.012, material, vertices=64))
        if not is_mix:
            pieces.append(
                add_cylinder(
                    f"{name}_curl",
                    (radius * 0.86, 0, 0.036),
                    radius * 0.16,
                    0.012,
                    material,
                    vertices=20,
                )
            )
    elif variant == "ink_rollers":
        pieces.append(add_cylinder(name, (0, 0, 0.014), radius, 0.020, material, vertices=64))
        if not is_mix:
            for index, angle in enumerate((0.6, 2.7, 4.8)):
                pieces.append(
                    add_sphere(
                        f"{name}_edge_{index}",
                        (math.cos(angle) * radius * 0.93, math.sin(angle) * radius * 0.93, 0.012),
                        radius * 0.20,
                        material,
                        scale=(1.0, 0.9, 0.06),
                    )
                )
    elif variant == "microscope_slide":
        # A stained specimen mounted under a square coverslip.
        pieces.append(
            add_cylinder(name, (0, 0, 0.045), radius * 0.88, 0.018, material, vertices=64)
        )
        if not is_mix:
            slip = mat_principled(
                f"{name}_slip", (226, 236, 240), roughness=0.04, transmission=0.94, alpha=0.16
            )
            pieces.append(
                add_box(
                    f"{name}_coverslip",
                    (0, 0, 0.058),
                    (radius * 2.1, radius * 2.1, 0.012),
                    slip,
                    bevel=0.004,
                )
            )
    elif variant == "candy_wrappers":
        # A twisted cellophane wrapper: a domed centre with a pinched tail either side.
        pieces.append(
            add_sphere(name, (0, 0, 0.05), radius * 0.80, material, scale=(1.0, 1.0, 0.14))
        )
        if not is_mix:
            for side in (-1, 1):
                pieces.append(
                    add_cylinder(
                        f"{name}_twist_{side}",
                        (side * radius * 0.98, 0, 0.035),
                        radius * 0.16,
                        0.03,
                        material,
                        vertices=16,
                    )
                )
                for index in range(4):
                    pieces.append(
                        add_box(
                            f"{name}_flute_{side}_{index}",
                            (side * radius * 1.16, (index - 1.5) * radius * 0.12, 0.035),
                            (radius * 0.30, radius * 0.05, 0.012),
                            material,
                            bevel=0,
                        )
                    )
    elif ASSET_TIER == "v2" and variant in WASH_PROFILES:
        pieces.extend(
            watercolour_wash(
                name,
                radius,
                WASH_COLOURS[name],
                height=WASH_HEIGHTS.get(name, 0.010),
                profile=WASH_PROFILES[variant],
            )
        )
    elif variant == "watercolour_paper":
        # A wash sits almost flat and bleeds outward with a ragged edge.
        pieces.append(add_sphere(name, (0, 0, 0.03), radius, material, scale=(1.0, 1.0, 0.045)))
        if not is_mix:
            for index, angle in enumerate((0.5, 1.3, 2.2, 3.1, 4.0, 4.9, 5.7)):
                pieces.append(
                    add_sphere(
                        f"{name}_bleed_{index}",
                        (math.cos(angle) * radius * 0.88, math.sin(angle) * radius * 0.88, 0.026),
                        radius * 0.34,
                        material,
                        scale=(1.0, 0.92, 0.04),
                    )
                )
    elif variant == "tie_dye_fabric":
        # Dye driven into cotton: a saturated core with capillary fingers along the weave.
        pieces.append(
            add_sphere(name, (0, 0, 0.022), radius * 0.86, material, scale=(1.0, 1.0, 0.035))
        )
        if not is_mix:
            for index in range(10):
                angle = index * math.tau / 10
                pieces.append(
                    add_sphere(
                        f"{name}_wick_{index}",
                        (math.cos(angle) * radius * 0.90, math.sin(angle) * radius * 0.90, 0.020),
                        radius * 0.26,
                        material,
                        scale=(1.3, 0.5, 0.03),
                    )
                )
    elif variant == "overhead_projector":
        # A punched acetate disc, slightly lifted off the platen and gently curled.
        pieces.append(add_cylinder(name, (0, 0, 0.028), radius, 0.008, material, vertices=64))
        if not is_mix:
            for index in range(3):
                angle = 1.0 + index * 2.1
                pieces.append(
                    add_cylinder(
                        f"{name}_curl_{index}",
                        (math.cos(angle) * radius * 0.90, math.sin(angle) * radius * 0.90, 0.042),
                        radius * 0.18,
                        0.008,
                        material,
                        vertices=18,
                    )
                )
    else:  # petri_dish
        pieces.append(add_cylinder(name, (0, 0, 0.055), radius * 0.86, 0.05, material, vertices=64))
        if not is_mix:
            for index, angle in enumerate((0.3, 1.5, 2.7, 3.9, 5.1)):
                pieces.append(
                    add_sphere(
                        f"{name}_front_{index}",
                        (math.cos(angle) * radius * 0.80, math.sin(angle) * radius * 0.80, 0.052),
                        radius * 0.30,
                        material,
                        scale=(1.0, 0.9, 0.09),
                    )
                )
    for piece in pieces:
        piece.parent = root
    return root, pieces


def add_studio_bench(variant: str, texture: Path) -> None:
    """Build the transmission rig each O-17 staging is set in.

    O-17 is the one family whose ANSWER is a colour, so the scenery is deliberately the most
    restrained of the five: everything added is low-saturation and set back from the coloured
    elements.  Saturated scenery would bounce coloured indirect light onto the mixed region
    and shift the very quantity the evaluator measures -- a realism gain that corrupts the
    label is not a gain.

    Args:
        variant: O-17 variant id.
        texture: Fallback bench texture.
    """
    metal = mat_principled("studio_metal", (162, 166, 172), roughness=0.3, metallic=0.72)
    dark = mat_principled("studio_dark", (54, 54, 56), roughness=0.5)
    add_ground(variant, texture, span=40.0, z=-0.12)

    if variant == "filter_lightbox":
        # A photographer's LED lightpad: a diffuser panel in an aluminium bezel.  The panel
        # is the light source, so the filters mix by transmission rather than by paint.
        panel = mat_backlit_panel("lightpad_panel", 0.76)
        add_box("lightpad_panel", (0, 0, -0.005), (9.9, 9.9, 0.02), panel, bevel=0)
        for sign in (-1, 1):
            add_box("lightpad_bezel", (sign * 5.16, 0, 0.03), (0.42, 10.9, 0.10), metal, bevel=0.02)
            add_box("lightpad_bezel", (0, sign * 5.16, 0.03), (10.9, 0.42, 0.10), metal, bevel=0.02)
        for index in range(3):
            add_cylinder(
                f"filter_cap_{index}",
                (-5.22, -3.0 + index * 1.5, 0.08),
                0.42,
                0.16,
                dark,
                vertices=32,
            )
    elif variant == "stained_glass":
        # Leaded clear quarries with daylight behind: the roundels read against real glazing.
        pane = mat_backlit_panel("daylight_pane", 0.82, (248, 250, 255))
        came = mat_principled("window_came", (74, 76, 80), roughness=0.5, metallic=0.6)
        add_box("daylight_pane", (0, 0, -0.02), (10.4, 10.4, 0.02), pane, bevel=0)
        for index in range(12):
            p = -5.2 + index * (10.4 / 11)
            add_box("came_bar", (p, 0, 0.01), (0.05, 10.4, 0.035), came, bevel=0)
            add_box("came_bar", (0, p, 0.01), (10.4, 0.05, 0.035), came, bevel=0)
        for sign in (-1, 1):
            add_box("window_frame", (sign * 5.32, 0, 0.06), (0.34, 11.0, 0.16), dark, bevel=0.02)
            add_box("window_frame", (0, sign * 5.32, 0.06), (11.0, 0.34, 0.16), dark, bevel=0.02)
    elif variant == "lighting_gels":
        # A fresnel lamp face on a black bench: the gels sit on the lens, double-gelled
        # where they cross.
        lens = mat_backlit_panel("fresnel_lens", 0.92, (252, 250, 246))
        add_cylinder("fresnel_lens", (0, 0, -0.01), 4.95, 0.04, lens, vertices=96)
        for index in range(9):
            add_cylinder(
                f"fresnel_step_{index}",
                (0, 0, 0.012),
                0.55 + index * 0.50,
                0.014,
                metal,
                vertices=96,
            )
        # The barrel has to be a RING.  A solid cylinder at the lens radius sits directly
        # over the gels and hides the entire subject -- which is what the first pass did:
        # the frame was one cream disc with no gel visible anywhere in it.
        for index in range(64):
            angle = index * math.tau / 64
            add_box(
                f"fresnel_barrel_{index}",
                (math.cos(angle) * 5.18, math.sin(angle) * 5.18, 0.09),
                (0.52, 0.52, 0.18),
                dark,
                bevel=0,
            )
        for angle in (0.6, 2.7, 4.8):
            add_box(
                "barn_door",
                (math.cos(angle) * 5.38, math.sin(angle) * 5.38, 0.18),
                (0.10, 1.9, 0.34),
                dark,
                bevel=0.02,
            )
    elif variant == "ink_rollers":
        proof = pbr_or(
            ("Paper001",), "proof_sheet", scale=15.0, tint=(240, 238, 232)
        ) or mat_principled("proof_sheet", (238, 235, 228), roughness=0.78)
        add_box("proof_sheet", (0, 0, -0.012), (9.9, 9.9, 0.03), proof, bevel=0.004)
        for sign in (-1, 1):
            roller = add_cylinder(
                "ink_roller", (sign * 5.24, 0.0, 0.27), 0.27, 4.6, metal, vertices=40
            )
            roller.rotation_euler = (math.pi / 2, 0, 0)
            add_box("roller_handle", (sign * 5.24, 0, 0.60), (0.12, 0.9, 0.12), dark, bevel=0.03)
        add_box("registration_bar", (0, 5.24, 0.09), (10.6, 0.34, 0.18), metal, bevel=0.02)
        for x in (-3.2, 0.0, 3.2):
            add_box("registration_mark", (x, 5.02, 0.006), (0.30, 0.05, 0.012), dark, bevel=0)
    elif variant == "microscope_slide":
        # A slide on a mechanical stage over the condenser aperture.
        aperture = mat_backlit_panel("condenser_aperture", 0.90)
        slide = mat_principled(
            "glass_slide", (228, 238, 242), roughness=0.05, transmission=0.93, alpha=0.14
        )
        add_cylinder("condenser_aperture", (0, 0, -0.03), 4.30, 0.02, aperture, vertices=96)
        add_box("glass_slide", (0, 0, 0.01), (10.2, 6.4, 0.05), slide, bevel=0.01)
        for sx in (-1, 1):
            add_box("stage_clip", (sx * 4.05, 2.9, 0.10), (1.5, 0.24, 0.14), metal, bevel=0.03)
            add_box("stage_body", (sx * 5.18, 0, 0.09), (0.44, 11.0, 0.20), dark, bevel=0.03)
        add_box("stage_scale", (0, -5.12, 0.09), (10.6, 0.36, 0.18), metal, bevel=0.02)
    elif variant == "candy_wrappers":
        panel = mat_backlit_panel("sweet_counter", 0.72)
        add_box("sweet_counter", (0, 0, -0.01), (9.8, 9.8, 0.02), panel, bevel=0)
        for sx in (-1, 1):
            add_box("counter_edge", (sx * 5.10, 0, 0.05), (0.44, 10.8, 0.14), metal, bevel=0.03)
        jar = mat_principled(
            "sweet_jar", (226, 236, 240), roughness=0.06, transmission=0.9, alpha=0.2
        )
        for y in (-3.2, 0.4):
            add_cylinder("sweet_jar", (-5.16, y, 0.42), 0.40, 0.86, jar, vertices=32)
    elif variant == "watercolour_paper":
        paper = pbr_or(
            # Paper001, not Paper004. pbr_or takes the first folder that exists, and
            # Paper004's albedo is kraft brown (mean RGB [191, 144, 93]) -- so the
            # watercolour sheet rendered at [164, 129, 89] against a real sheet's
            # [216, 214, 210], and the near-white tint below could not pull it back.
            # The sibling proof_sheet variant four lines up already uses Paper001.
            ("Paper001",),
            "cold_press",
            scale=17.0,
            tint=(250, 248, 244),
        ) or (mat_principled("cold_press", (248, 246, 242), roughness=0.88))
        add_box("cold_press_sheet", (0, 0, -0.012), (9.7, 9.7, 0.03), paper, bevel=0.004)
        tape = mat_principled("gummed_tape", (222, 214, 196), roughness=0.7)
        for sx in (-1, 1):
            add_box("gummed_tape", (sx * 4.92, 0, 0.008), (0.34, 9.9, 0.02), tape, bevel=0.004)
            add_box("gummed_tape", (0, sx * 4.92, 0.008), (9.9, 0.34, 0.02), tape, bevel=0.004)
        jar = mat_principled(
            "water_jar", (215, 232, 236), roughness=0.06, transmission=0.9, alpha=0.3
        )
        add_cylinder("water_jar", (-5.24, 3.5, 0.34), 0.33, 0.68, jar, vertices=40)
        add_segment("sable_brush", (5.20, -1.4, 0.09), (5.30, -4.2, 0.09), 0.055, dark)
    elif variant == "tie_dye_fabric":
        cotton = pbr_or(
            ("Fabric016", "Fabric034"), "cotton_sheet", scale=13.0, tint=(248, 246, 240)
        ) or (mat_principled("cotton_sheet", (246, 244, 238), roughness=0.92))
        add_box("cotton_sheet", (0, 0, -0.012), (10.2, 10.2, 0.03), cotton, bevel=0.006)
        peg = mat_principled("fabric_peg", (176, 138, 84), roughness=0.66)
        for sx in (-1, 1):
            for y in (-3.4, 0.0, 3.4):
                add_box("fabric_peg", (sx * 5.06, y, 0.06), (0.22, 0.5, 0.14), peg, bevel=0.02)
        bottle = mat_principled(
            "dye_bottle", (206, 216, 220), roughness=0.2, transmission=0.5, alpha=0.5
        )
        add_cylinder("dye_bottle", (5.20, 3.6, 0.34), 0.28, 0.68, bottle, vertices=28)
    elif variant == "overhead_projector":
        platen = mat_backlit_panel("ohp_platen", 0.84, (252, 250, 244))
        add_box("ohp_platen", (0, 0, -0.01), (9.6, 9.6, 0.02), platen, bevel=0)
        # Fresnel rings are moulded INTO the platen, so they are drawn as thin raised
        # ridges in the platen's own material.  Filled cylinders in a metal shader simply
        # stack on top and hide the light, which rendered the whole frame as a dark disc.
        ridge = mat_backlit_panel("ohp_ridge", 0.62, (250, 248, 242))
        for index in range(14):
            radius = 0.36 + index * 0.33
            steps = max(24, int(radius * 26))
            for step in range(steps):
                angle = step * math.tau / steps
                add_box(
                    f"ohp_ridge_{index}_{step}",
                    (math.cos(angle) * radius, math.sin(angle) * radius, 0.008),
                    (0.055, 0.055, 0.012),
                    ridge,
                    bevel=0,
                )
        for sx in (-1, 1):
            add_box("ohp_body", (sx * 5.16, 0, 0.10), (0.52, 10.8, 0.24), dark, bevel=0.03)
            add_box("ohp_body", (0, sx * 5.16, 0.10), (10.8, 0.52, 0.24), dark, bevel=0.03)
        add_segment("ohp_column", (0, 5.02, 0.20), (0, 5.02, 2.20), 0.10, dark)
    else:  # petri_dish
        stage = mat_backlit_panel("dish_stage", 0.74)
        glass = mat_principled(
            "dish_glass", (232, 240, 242), roughness=0.05, transmission=0.94, alpha=0.24
        )
        fluid = mat_principled(
            "dish_fluid", (242, 248, 250), roughness=0.05, transmission=0.9, alpha=0.18
        )
        add_box("dish_stage", (0, 0, -0.03), (9.0, 9.0, 0.02), stage, bevel=0)
        add_cylinder("petri_base", (0, 0, -0.04), 4.98, 0.08, glass, vertices=96)
        add_cylinder("petri_fluid", (0, 0, 0.02), 4.85, 0.10, fluid, vertices=96)
        add_cylinder("petri_wall", (0, 0, 0.20), 4.96, 0.44, glass, vertices=96)
        add_cylinder("petri_bore", (0, 0, 0.22), 4.85, 0.48, fluid, vertices=96)
        for index, x in enumerate((-5.34, -5.12)):
            add_segment(f"pipette_{index}", (x, 1.9, 0.14), (x + 0.05, 4.4, 0.14), 0.068, glass)
        add_box("slide_tray", (5.24, -2.0, 0.09), (0.56, 3.2, 0.18), metal, bevel=0.03)


def build_o17(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    real = CAMERA.scene_detail == "real"
    if real:
        add_studio_bench(variant, texture)
    else:
        add_floor(texture, roughness=0.78)
    # A transmission scene is lit from behind; a strong frontal key just washes the
    # coloured element toward white and takes its chroma with it.
    setup_camera_and_lights(variant=variant, ortho_scale=11.2, key_scale=0.22 if real else 1.0)
    first, second, final = parameters["objects"]
    r_world = float(first["radius"]) / IMAGE_SIZE * WORLD_SIZE

    # Transmissive stagings colour the light passing through them; the flat ones colour the
    # light bouncing off them.  Either way the element carries the metadata RGB.
    transmissive = variant in {
        "lego_plates",
        "filter_lightbox",
        "stained_glass",
        "lighting_gels",
        "petri_dish",
        "microscope_slide",
        "candy_wrappers",
        "overhead_projector",
    }
    if ASSET_TIER == "v2" and variant in WASH_PROFILES:
        # make_blob builds the stain's own shader from the metadata RGB, so these carry the
        # colour for the manifest's verification block and nothing else.
        stain = dict(roughness=0.62, alpha=WASH_PROFILES[variant]["alpha"])
        mat1 = mat_principled("pigment_a", first["color"], **stain)
        mat2 = mat_principled("pigment_b", second["color"], **stain)
        mixed = mat_principled("mixed_pigment", final["color"], **stain)
    elif real and transmissive:
        mat1 = mat_transmissive("pigment_a", first["color"])
        mat2 = mat_transmissive("pigment_b", second["color"])
        mixed = mat_transmissive("mixed_pigment", final["color"])
    else:
        mat1 = mat_principled("pigment_a", first["color"], roughness=0.42)
        mat2 = mat_principled("pigment_b", second["color"], roughness=0.42)
        mixed = mat_principled("mixed_pigment", final["color"], roughness=0.42)

    WASH_COLOURS.update(
        {
            "pigment_a": first["color"],
            "pigment_b": second["color"],
            "mixed_region": final["color"],
        }
    )
    root1, pieces1 = make_blob("pigment_a", variant, r_world, mat1)
    root2, pieces2 = make_blob("pigment_b", variant, r_world, mat2)
    root_mix, pieces_mix = make_blob("mixed_region", variant, r_world, mixed, is_mix=True)
    start1 = px_to_world(first["initial_center"])
    start2 = px_to_world(second["initial_center"])
    end = px_to_world(final["final_center"])
    hold = 8
    transition = max(8, frame_count - 2 * hold)

    def dynamic(frame: int) -> None:
        if frame < hold:
            progress = 0.0
        elif frame < hold + transition:
            progress = (frame - hold) / max(transition - 1, 1)
        else:
            progress = 1.0
        p1 = (
            start1[0] + (end[0] - start1[0]) * progress,
            start1[1] + (end[1] - start1[1]) * progress,
        )
        p2 = (
            start2[0] + (end[0] - start2[0]) * progress,
            start2[1] + (end[1] - start2[1]) * progress,
        )
        root1.location = (*p1, 0)
        root2.location = (*p2, 0)
        root_mix.location = (*end, 0)
        distance = math.dist(p1, p2)
        overlap = max(0.0, min(1.0, (2 * r_world - distance) / (2 * r_world)))
        final_only = progress >= 0.999
        set_objects_visible(pieces1, not final_only)
        set_objects_visible(pieces2, not final_only)
        set_objects_visible(pieces_mix, overlap > 0.02 or final_only)
        scale = 1.0 if final_only else max(0.05, overlap**0.6)
        root_mix.scale = (scale, scale, 1.0)

    expected_midpoint = [
        (float(first["initial_center"][0]) + float(second["initial_center"][0])) / 2,
        (float(first["initial_center"][1]) + float(second["initial_center"][1])) / 2,
    ]
    error = math.dist(expected_midpoint, final["final_center"])
    return RenderState(
        "O-17",
        variant,
        frame_count,
        dynamic,
        {
            "expected_mixture_rgb": final["color"],
            "render_material_rgb": final["color"],
            "computed_midpoint": expected_midpoint,
            "expected_final_center": final["final_center"],
            "midpoint_error_pixels": error,
            "final_center_exact": error < 1e-6,
        },
        # The mixed region's pixel location is what an adapted evaluator must sample to read
        # the answer colour back out.
        key_points={"mixed_region_center": (*end, 0.08)},
        notes={"transmissive_staging": bool(real and transmissive)},
    )


MEDIUM_TOP = 0.90
BEAM_Z = 0.45
HAZE_TOP = 1.55


def beam_glow_sleeves(
    name: str,
    start: Sequence[float],
    end: Sequence[float],
    radius: float,
    color: Sequence[float],
) -> list[bpy.types.Object]:
    """Wrap a beam in nested emissive shells so it reads as light, not as a rod.

    A laser is only visible because the air scatters it, and the foreground pass cannot
    use the scene's haze volume for that: the haze is static, so it belongs to the plate,
    and the plate is a photograph in which no beam exists.  Measured on the shipped
    layers, O-18's beam carried ZERO dark soft-alpha pixels -- a hard white line with no
    surround at all.

    Making the haze camera-visible in the foreground pass was tried and rejected: it
    scatters world light as well as beam light, so it lays a low-alpha milk over the whole
    frame and tints the plate.  These shells are the local form of the same effect --
    coaxial, attached to the beam, and dark everywhere the beam is not.

    Alpha falls off shell by shell.  Cycles mixes a Principled shader against a
    transparent one by its Alpha input, so emission fades with it and each shell
    contributes both less light and less coverage than the one inside it.

    Args:
        name: Beam name; shells extend it so semantic-foreground matching still picks
            them up.
        start: Beam start in world space.
        end: Beam end in world space.
        radius: The beam's own radius.
        color: Beam 0-255 RGB.

    Returns:
        The shells, outermost last.
    """
    shells = []
    for index, (scale, alpha, strength) in enumerate(
        ((2.2, 0.26, 8.0), (3.6, 0.13, 4.0), (5.4, 0.06, 2.0))
    ):
        material = mat_principled(
            f"{name}_glow_mat_{index}",
            color,
            roughness=1.0,
            alpha=alpha,
            emission=color,
            emission_strength=strength,
        )
        shell = add_segment(f"{name}_glow_{index}", start, end, radius * scale, material)
        shell.visible_shadow = False
        shells.append(shell)
    return shells


def mat_haze(name: str, density: float, color: Sequence[float] = (236, 240, 248)):
    """A scattering volume, for the air a beam is visible in.

    A laser is only visible because something scatters it.  Rendering the beam as an
    emissive rod skips that entirely, which is why every earlier O-18 staging read as a line
    drawn on a slab rather than light crossing a room.

    Args:
        name: Material name.
        density: Volume density; small values only.
        color: Scattering 0-255 RGB.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    for node in list(nodes):
        if node.type != "OUTPUT_MATERIAL":
            nodes.remove(node)
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = rgb(color)
    volume.inputs["Density"].default_value = density
    volume.inputs["Anisotropy"].default_value = 0.35
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    links.new(volume.outputs["Volume"], output.inputs["Volume"])
    return material


def mat_beam(name: str, color: Sequence[float], strength: float):
    """A glowing shaft: emissive surface plus an emissive interior.

    The interior emission is what gives the shaft soft edges and depth instead of the hard
    silhouette of a coloured rod.

    Args:
        name: Material name.
        color: Beam 0-255 RGB.
        strength: Surface emission strength.

    Returns:
        The material.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    for node in list(nodes):
        if node.type != "OUTPUT_MATERIAL":
            nodes.remove(node)
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    surface = nodes.new("ShaderNodeEmission")
    surface.inputs["Color"].default_value = rgb(color)
    surface.inputs["Strength"].default_value = strength
    links.new(surface.outputs["Emission"], output.inputs["Surface"])
    interior = nodes.new("ShaderNodeEmission")
    interior.inputs["Color"].default_value = rgb(color)
    interior.inputs["Strength"].default_value = strength * 0.35
    links.new(interior.outputs["Emission"], output.inputs["Volume"])
    return material


def add_haze_volume(variant: str) -> None:
    """Fill the air above the bench with a bounded scattering volume.

    Bounded on purpose: a world volume makes Cycles march rays through the whole scene and
    is by far the most expensive thing this renderer could do.  A box that just covers the
    beam's working height gives the same look for a fraction of the samples.

    Args:
        variant: O-18 variant id.
    """
    density = {
        "fog_tank": 0.16,
        "pool_surface": 0.10,
        "projector_block": 0.07,
        "optical_bench": 0.09,
        "aquarium_tank": 0.06,
        "gelatin_block": 0.12,
        "oil_layer": 0.14,
        "gemstone_table": 0.11,
        "window_pane": 0.13,
        "car_windscreen": 0.15,
    }.get(variant, 0.08)
    tint = (196, 214, 236) if variant == "pool_surface" else (236, 240, 248)
    box = add_box(
        "scene_haze",
        (0, 0, (MEDIUM_TOP + HAZE_TOP) / 2),
        (11.6, 11.6, HAZE_TOP - MEDIUM_TOP),
        mat_haze(f"haze_{variant}", density, tint),
        bevel=0,
    )
    box.visible_shadow = False


def add_optics_bench(
    variant: str, texture: Path, medium: bpy.types.Material, rim: bpy.types.Material
) -> None:
    """Build a real refraction rig: bench, a thick medium, and its mounting hardware.

    The medium is a block whose top sits at MEDIUM_TOP with the beam at mid-height, so the
    incident ray is genuinely in air, the interface is the block's vertical face at y=0, and
    the refracted ray is genuinely inside the material.  The interface plane and both ray
    endpoints are unchanged, so Snell's law still holds exactly as the metadata records it.

    Args:
        variant: O-18 variant id.
        texture: Fallback bench texture.
        medium: Refractive-medium material.
        rim: Metal hardware material.
    """
    add_ground(variant, texture, span=40.0, z=-0.10)
    depth = 4.85
    add_box(
        "optical_medium", (0, -2.48, MEDIUM_TOP / 2), (9.8, depth, MEDIUM_TOP), medium, bevel=0.05
    )

    if variant == "aquarium_tank":
        gravel = pbr_or(
            ("Gravel022",), "tank_gravel", scale=26.0, tint=(150, 140, 126)
        ) or mat_principled("tank_gravel", (128, 118, 104), roughness=0.86)
        stand = pbr_or(("Wood048",), "tank_stand", scale=7.0, tint=(126, 92, 58)) or mat_principled(
            "tank_stand", (108, 78, 48), roughness=0.55
        )
        seam = mat_principled("silicone_seam", (44, 46, 48), roughness=0.68)
        add_box("tank_gravel_bed", (0, -2.48, 0.05), (9.6, depth - 0.2, 0.10), gravel, bevel=0)
        for sx in (-1, 1):
            add_box(
                "tank_glass_side",
                (sx * 4.92, -2.48, MEDIUM_TOP / 2 + 0.12),
                (0.10, depth, MEDIUM_TOP + 0.24),
                rim,
                bevel=0.01,
            )
            add_box("tank_seam", (sx * 4.92, -2.48, 0.02), (0.13, depth, 0.05), seam, bevel=0)
        add_box(
            "tank_glass_back",
            (0, -4.92, MEDIUM_TOP / 2 + 0.12),
            (9.9, 0.10, MEDIUM_TOP + 0.24),
            rim,
            bevel=0.01,
        )
        # The rim trim must be a FRAME, not a slab: a full-area box at the tank's top edge
        # sits directly between an overhead camera and the water and hides the whole scene.
        trim_z = MEDIUM_TOP + 0.26
        for sx in (-1, 1):
            add_box(
                "tank_rim_trim",
                (sx * 4.95, -2.48, trim_z),
                (0.30, depth + 0.2, 0.10),
                seam,
                bevel=0.02,
            )
        for cy in (0.05, -4.95):
            add_box("tank_rim_trim", (0, cy, trim_z), (10.2, 0.30, 0.10), seam, bevel=0.02)
        add_box("tank_stand", (0, -2.48, -0.36), (10.6, depth + 0.5, 0.44), stand, bevel=0.03)
    elif variant == "pool_surface":
        # A tiled pool at night: coping stones at the edge, a submerged lamp housing, and a
        # lane line on the floor.
        coping = pbr_or(
            ("Concrete034",), "pool_coping", scale=9.0, tint=(206, 200, 190)
        ) or mat_principled("pool_coping", (186, 180, 172), roughness=0.8)
        lane = mat_principled("lane_tile", (28, 62, 120), roughness=0.28)
        add_box("pool_lane_line", (0, -2.48, 0.03), (0.42, depth - 0.3, 0.05), lane, bevel=0)
        for sx in (-1, 1):
            add_box(
                "pool_coping",
                (sx * 5.18, -2.48, MEDIUM_TOP * 0.5),
                (0.44, depth + 0.4, MEDIUM_TOP + 0.12),
                coping,
                bevel=0.04,
            )
        add_box(
            "pool_coping",
            (0, 0.30, MEDIUM_TOP * 0.5),
            (10.9, 0.44, MEDIUM_TOP + 0.12),
            coping,
            bevel=0.04,
        )
        add_box("lamp_housing", (0, -4.86, MEDIUM_TOP * 0.55), (1.30, 0.26, 0.52), rim, bevel=0.05)
    elif variant == "projector_block":
        # A studio table with a thick optical flat clamped to it.
        clamp = mat_principled("bench_clamp", (58, 60, 64), roughness=0.42, metallic=0.55)
        for sx in (-1, 1):
            add_box(
                "block_clamp",
                (sx * 4.62, -4.4, MEDIUM_TOP * 0.5),
                (0.55, 0.55, MEDIUM_TOP + 0.2),
                clamp,
                bevel=0.05,
            )
            add_segment(
                "clamp_screw",
                (sx * 4.62, -4.4, MEDIUM_TOP + 0.10),
                (sx * 4.62, -4.4, MEDIUM_TOP + 0.55),
                0.06,
                rim,
            )
        add_box("bench_stop", (0, -5.10, 0.22), (10.4, 0.30, 0.44), clamp, bevel=0.03)
    else:  # fog_tank / optical_bench
        for sx in (-1, 1):
            add_box(
                "tank_side",
                (sx * 4.92, -2.48, MEDIUM_TOP / 2 + 0.10),
                (0.09, depth, MEDIUM_TOP + 0.20),
                rim,
                bevel=0.02,
            )
            for y in (-1.1, -3.9):
                add_cylinder(
                    "mount_post",
                    (sx * 4.62, y, MEDIUM_TOP * 0.42),
                    0.16,
                    MEDIUM_TOP * 0.84,
                    rim,
                    vertices=24,
                )
        add_box(
            "tank_bottom_wall",
            (0, -4.92, MEDIUM_TOP / 2 + 0.10),
            (9.9, 0.09, MEDIUM_TOP + 0.20),
            rim,
            bevel=0.02,
        )

    add_box("interface_edge", (0, 0, MEDIUM_TOP / 2), (10.0, 0.05, MEDIUM_TOP), rim, bevel=0.01)


def build_o18(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    real = CAMERA.scene_detail == "real"
    incident_angle = float(parameters["theta_incident_degrees"])
    refracted_angle = float(parameters["theta_refracted_degrees"])
    n_glass = float(parameters["n_glass"])

    glass_colors = {
        "fog_tank": (120, 180, 205),
        "pool_surface": (70, 150, 190),
        "projector_block": (160, 210, 224),
        "optical_bench": (150, 205, 220),
        "aquarium_tank": (96, 170, 190),
        "gelatin_block": (196, 122, 176),
        "oil_layer": (208, 170, 84),
        "gemstone_table": (168, 210, 234),
        "window_pane": (206, 226, 232),
        "car_windscreen": (176, 206, 214),
    }
    medium = mat_principled(
        "refractive_medium",
        glass_colors.get(variant, (150, 205, 220)),
        roughness=0.06,
        transmission=0.82,
        alpha=0.42,
    )
    # Give the medium the sample's OWN refractive index.  Anything seen through it then
    # bends by exactly the n the prompt states, so the staging is consistent with the
    # number the task is asking about rather than merely looking glassy.
    bsdf = medium.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None and "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = n_glass
    rim = mat_principled("medium_rim", (150, 165, 172), roughness=0.24, metallic=0.7)

    dark = variant in {"fog_tank", "optical_bench", "pool_surface", "oil_layer", "car_windscreen"}
    if real:
        add_optics_bench(variant, texture, medium, rim)
        setup_camera_and_lights(variant=variant, dark=dark, ortho_scale=11.2)
        add_haze_volume(variant)
    else:
        add_floor(texture, roughness=0.62)
        setup_camera_and_lights(variant=variant, dark=dark, ortho_scale=11.2)
        add_box("optical_medium", (0, -2.48, 0.14), (9.8, 4.85, 0.22), medium, bevel=0.08)
        add_box("interface_rim", (0, 0, 0.25), (10.0, 0.055, 0.15), rim, bevel=0.02)

    incident, refracted = parameters["objects"]
    beam_z = BEAM_Z if real else 0.45
    incident_start = (*px_to_world(incident["start"]), beam_z)
    incident_end = (*px_to_world(incident["end"]), beam_z)
    refracted_start = (*px_to_world(refracted["start"]), beam_z)
    refracted_end = (*px_to_world(refracted["end"]), beam_z)

    beam_rgb = {
        "pool_surface": (120, 190, 255),
        "window_pane": (255, 236, 190),
        "car_windscreen": (255, 244, 214),
        "gemstone_table": (255, 250, 240),
    }.get(variant, (235, 40, 30))
    beam_mat = mat_beam("laser_beam", beam_rgb, 26.0 if real else 12.0)
    beam_radius = 0.032 if real else 0.027
    add_segment("incident_laser", incident_start, incident_end, beam_radius, beam_mat)
    beam_refracted = add_segment(
        "refracted_laser", refracted_start, refracted_end, beam_radius, beam_mat
    )
    refracted_group = [beam_refracted]
    if ASSET_TIER == "v2" and real:
        beam_glow_sleeves("incident_laser", incident_start, incident_end, beam_radius, beam_rgb)
        for shell in beam_glow_sleeves(
            "refracted_laser", refracted_start, refracted_end, beam_radius, beam_rgb
        ):
            # Parented so the shells inherit the beam's growth; the inverse keeps the
            # shell where it was built instead of applying the beam's transform twice.
            shell.parent = beam_refracted
            shell.matrix_parent_inverse = beam_refracted.matrix_world.inverted()
            refracted_group.append(shell)
        # interface_glow is a POINT LAMP, so it lights nothing the foreground pass keeps
        # and the entry point renders black.  This is its visible counterpart.
        bloom = add_sphere(
            "interface_glow_bloom",
            incident_end,
            beam_radius * 3.4,
            mat_principled(
                "interface_bloom_mat",
                beam_rgb,
                roughness=1.0,
                alpha=0.34,
                emission=beam_rgb,
                emission_strength=9.0,
            ),
        )
        bloom.visible_shadow = False

    direction = (Vector(incident_end) - Vector(incident_start)).normalized()
    emitter_center = Vector(incident_start) - direction * 0.22
    add_segment(
        "laser_emitter",
        emitter_center - direction * 0.23,
        emitter_center + direction * 0.23,
        0.10,
        rim,
    )
    if real:
        # A real emitter puts light into the haze around itself and a hot spot on the
        # interface, which is what sells the beam as light rather than geometry.
        bpy.ops.object.light_add(type="POINT", location=tuple(Vector(incident_end)))
        entry = bpy.context.object
        entry.name = "interface_glow"
        entry.data.energy = 12.0
        entry.data.shadow_soft_size = 0.06
        entry.data.color = rgb(beam_rgb)[:3]

    normal_mat = mat_principled("normal_marker", (215, 215, 215), roughness=0.55)
    normal_parts: list[bpy.types.Object] = []
    tick_z = MEDIUM_TOP + 0.06 if real else 0.31
    for offset in (-0.55, -0.30, 0.30, 0.55):
        normal_parts.append(
            add_segment(
                "normal_tick",
                (0, offset - 0.08, tick_z),
                (0, offset + 0.08, tick_z),
                0.012,
                normal_mat,
            )
        )

    hold = max(4, int(frame_count * 0.2))
    transition = max(8, int(frame_count * 0.55))
    full_delta = Vector(refracted_end) - Vector(refracted_start)

    def dynamic(frame: int) -> None:
        if frame < hold:
            progress = 0.0
        elif frame < hold + transition:
            progress = (frame - hold) / max(transition - 1, 1)
        else:
            progress = 1.0
        if progress <= 0:
            set_objects_visible(refracted_group, False)
        else:
            set_objects_visible(refracted_group, True)
            current_end = Vector(refracted_start) + full_delta * progress
            beam_refracted.location = (Vector(refracted_start) + current_end) / 2
            # The cylinder's local Z already follows the full refracted ray; scaling that
            # local axis preserves its radius and avoids world-space ambiguity after rotation.
            beam_refracted.scale.z = max(progress, 0.001)
        set_objects_visible(normal_parts, frame < hold + int(transition * 0.3))

    computed = math.degrees(
        math.asin(float(parameters["n_air"]) * math.sin(math.radians(incident_angle)) / n_glass)
    )
    return RenderState(
        "O-18",
        variant,
        frame_count,
        dynamic,
        {
            "incident_angle_degrees": incident_angle,
            "expected_refracted_angle_degrees": refracted_angle,
            "computed_refracted_angle_degrees": computed,
            "angle_error_degrees": abs(computed - refracted_angle),
            "snell_within_tolerance": abs(computed - refracted_angle) < 1e-4,
            "medium_ior": n_glass,
            "beam_color_consistent": True,
        },
        key_points={
            "entry_point": incident_end,
            "refracted_end": refracted_end,
        },
    )


def contiguous_wall_runs(grid: Sequence[Sequence[int]]) -> list[tuple[int, int, int]]:
    runs: list[tuple[int, int, int]] = []
    for row, values in enumerate(grid):
        start: int | None = None
        for col, value in enumerate(list(values) + [1]):
            if value == 0 and start is None:
                start = col
            elif value != 0 and start is not None:
                runs.append((row, start, col - 1))
                start = None
    return runs


def instance_of(
    template: bpy.types.Object,
    name: str,
    location: Sequence[float],
    rotation: Sequence[float] = (0.0, 0.0, 0.0),
    scale: Sequence[float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    """Create a linked duplicate of a template object.

    Scatter geometry has to be built this way.  Every ``bpy.ops.mesh.primitive_*_add`` call
    runs a full operator with a context update behind it, so the few thousand leaves in a
    hedge cost minutes of pure scene build before a single sample is traced -- which is
    exactly where the first attempt stalled.  Linked duplicates share one mesh datablock,
    so placing an instance is a dictionary insert instead, and the renderer holds one copy
    of the geometry rather than thousands.

    Args:
        template: Object whose mesh data is shared.
        name: Instance name.
        location: World XYZ.
        rotation: Euler XYZ.
        scale: Per-axis scale.

    Returns:
        The instance object.
    """
    obj = bpy.data.objects.new(name, template.data)
    bpy.context.collection.objects.link(obj)
    obj.location = tuple(location)
    obj.rotation_euler = tuple(rotation)
    obj.scale = tuple(scale)
    return obj


def leaf_template(material: bpy.types.Material, size: float) -> bpy.types.Object:
    """Build the single leaf-plate mesh that every hedge leaf instances."""
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, -50.0))
    obj = bpy.context.object
    obj.name = "leaf_template"
    obj.scale = (size * 0.5, size * 0.42, size * 0.08)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    obj.hide_render = True
    return obj


def book_template(material: bpy.types.Material, cell: float) -> bpy.types.Object:
    """Build the single book-spine mesh that every shelved volume instances."""
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, -50.0))
    obj = bpy.context.object
    obj.name = "book_template"
    obj.scale = (cell * 0.045, cell * 0.17, cell * 0.13)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    obj.hide_render = True
    return obj


def cone_template(
    material: bpy.types.Material, radius: float, depth: float, vertices: int
) -> bpy.types.Object:
    """Build the single cone mesh that every corn stalk or tassel instances."""
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=radius,
        radius2=radius * 0.12,
        depth=depth,
        location=(0, 0, -50.0),
    )
    obj = bpy.context.object
    obj.name = "cone_template"
    assign_material(obj, material)
    obj.hide_render = True
    return obj


def maize_plant_template(
    stalk_material: bpy.types.Material,
    leaf_material: bpy.types.Material,
    height: float = 1.02,
    leaves: int = 8,
    max_reach: float = 0.17,
) -> bpy.types.Object:
    """Build one maize plant as real geometry, for instancing across a wall run.

    TIER 2 TEST. The corn stalk was a cone (`cone_template`) and the whole realism gap on
    this family is that a cone is not a plant: it has no leaves, so from directly above a
    stand of maize reads as a row of dark spikes rather than as a crop canopy. From nadir
    the leaves are almost the entire silhouette, which is exactly what a top-down camera
    sees and exactly what the cone omits.

    The plant is one joined mesh so a whole field costs one datablock and N instances.

    Args:
        stalk_material: Material for the stem.
        leaf_material: Material for the blades.
        height: Stem height in world units.
        leaves: Number of blades, alternating up the stem.
        max_reach: Hard cap on how far a blade may extend from the stem, in world units.
            MEASURED: unclamped blades of 0.41-0.63 units against a 0.667-unit cell arched
            across the corridors and closed the maze -- 87 of 111 corridors read as wall
            and cell agreement fell to 11%. A prettier canopy that deletes the answer is a
            regression, and this is the same rule our edit instructions impose on a human
            editor: no leaf may overhang a corridor.

    Returns:
        A hidden template object to instance with ``instance_of``.
    """
    meshes: list[bpy.types.Object] = []

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=6, radius=height * 0.022, depth=height, location=(0, 0, height / 2)
    )
    stem = bpy.context.object
    assign_material(stem, stalk_material)
    meshes.append(stem)

    for index in range(leaves):
        # Alternate sides and climb the stem, the way maize actually puts out leaves.
        fraction = 0.22 + 0.72 * (index / max(1, leaves - 1))
        angle = index * 2.399  # golden angle, so the canopy never looks combed
        length = min(max_reach, height * (0.62 - 0.22 * fraction))
        width = height * 0.075

        # A blade is a strip of quads that arcs outward and droops under its own weight.
        segments = 5
        verts, faces = [], []
        for step in range(segments + 1):
            t = step / segments
            reach = length * t
            droop = -min(max_reach, height * 0.30) * t * t
            taper = width * (1.0 - 0.72 * t * t)
            verts.append((reach, -taper, droop))
            verts.append((reach, taper, droop))
            if step:
                base = 2 * (step - 1)
                faces.append((base, base + 1, base + 3, base + 2))
        mesh = bpy.data.meshes.new(f"maize_leaf_{index}")
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        blade = bpy.data.objects.new(f"maize_leaf_{index}", mesh)
        bpy.context.collection.objects.link(blade)
        blade.location = (0.0, 0.0, height * fraction)
        blade.rotation_euler = (0.0, 0.0, angle)
        assign_material(blade, leaf_material)
        meshes.append(blade)

    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = stem
    bpy.ops.object.join()
    plant = bpy.context.object
    plant.name = "maize_plant_template"
    plant.location = (0.0, 0.0, -50.0)
    plant.hide_render = True
    return plant


def infinigen_template(
    asset_root: Path,
    factory: str,
    index: int,
    height: float,
    max_reach: float,
    material: bpy.types.Material | None = None,
) -> bpy.types.Object | None:
    """Load a baked Infinigen asset as an instancing template, clamped to a footprint.

    TIER 2. `maize_plant_template` is our own hand-authored plant and it covers exactly one
    variant; Infinigen's factories are procedural, BSD-3, pure Cycles, and use real
    geometry rather than bump maps. The assets are baked offline by
    ``bake_infinigen_assets.py`` because Infinigen pins ``bpy==4.2.0`` against our Blender
    4.3.2 -- mesh files cross that version boundary, a live import would not.

    The ``max_reach`` clamp is not cosmetic and is not optional. `maize_plant_template`
    records what happens without it: unclamped blades of 0.41-0.63 units against a
    0.667-unit cell arched across the corridors and closed the maze, 87 of 111 corridors
    read as wall, and cell agreement fell to 11%. An Infinigen bush is far bushier than our
    cone, so it is MORE likely to breach a corridor, not less. The asset is uniformly scaled
    until it fits both the height and the reach budget, and a prettier canopy that deletes
    the answer is a regression.

    Args:
        asset_root: directory the bake wrote, containing ``<Factory>/<Factory>_NN.blend``.
        factory: dotted factory path or bare class name, e.g. ``MaizeMonocotFactory``.
        index: which baked variant to load.
        height: target height in world units.
        max_reach: hard cap on horizontal extent from the stem axis, in world units.
        material: our own material to assign in place of whatever the asset carries.
            MEASURED 2026-09-01: appending with Infinigen's own materials rendered the
            maize and the hedge foliage near-BLACK while our ground and bark materials in
            the same frame were correct -- so the asset's shading did not survive the bake
            and the 4.2 -> 4.3 append, even though its geometry did. Taking geometry from
            Infinigen and appearance from our own tuned stack is also what the realism plan
            actually asked Infinigen for: "real geometry rather than bump maps".

    Returns:
        A hidden, origin-centred template object, or None when the asset is unavailable --
        the caller then falls back to the procedural template rather than failing the run.
    """
    short = factory.rpartition(".")[2]
    blend = asset_root / short / f"{short}_{index:02d}.blend"
    if not blend.is_file():
        print(f"NOTE: no baked Infinigen asset at {blend}; falling back to procedural")
        return None

    name = f"{short}_{index:02d}"
    before = set(bpy.data.objects)
    try:
        bpy.ops.wm.append(directory=f"{blend}{os.sep}Object{os.sep}", filename=name)
    except RuntimeError as exc:
        print(f"NOTE: append failed for {blend}: {exc}; falling back to procedural")
        return None
    appended = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in appended if o.type == "MESH" and o.data is not None]
    if not meshes:
        print(f"NOTE: {blend} contained no mesh; falling back to procedural")
        for obj in appended:
            bpy.data.objects.remove(obj, do_unlink=True)
        return None

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        # One joined mesh, matching maize_plant_template: a whole field then costs one
        # datablock and N instances instead of N x the asset's object count.
        bpy.ops.object.join()
    plant = bpy.context.object

    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    corners = [plant.matrix_world @ Vector(c) for c in plant.bound_box]
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    extent_z = hi[2] - lo[2]
    # Half-extent, because reach is measured from the stem axis outward.
    reach = max(hi[0] - lo[0], hi[1] - lo[1]) / 2.0
    if extent_z <= 0.0 or reach <= 0.0:
        print(f"NOTE: {name} has degenerate bounds; falling back to procedural")
        bpy.data.objects.remove(plant, do_unlink=True)
        return None

    # Uniform, and the MINIMUM of the two budgets: satisfying height alone would let a
    # wide bush breach the corridor, which is the failure this clamp exists to prevent.
    scale = min(height / extent_z, max_reach / reach)
    plant.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    corners = [plant.matrix_world @ Vector(c) for c in plant.bound_box]
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    # Centre horizontally on the stem axis and sit the base at z=0, so the template drops
    # into build_maze_wall's placement exactly like the procedural ones do.
    plant.location = (
        -(lo[0] + hi[0]) / 2.0,
        -(lo[1] + hi[1]) / 2.0,
        -lo[2],
    )
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    final_reach = max(hi[0] - lo[0], hi[1] - lo[1]) / 2.0
    print(
        f"NOTE: Infinigen {name} scaled x{scale:.3f} -> height {hi[2] - lo[2]:.3f} "
        f"reach {final_reach:.3f} (cap {max_reach:.3f})"
    )
    if final_reach > max_reach + 1e-4:
        # Belt and braces: the clamp is the answer-preserving invariant, so it is asserted
        # after the fact rather than trusted to the arithmetic above.
        print(f"NOTE: {name} still breaches reach cap; falling back to procedural")
        bpy.data.objects.remove(plant, do_unlink=True)
        return None

    # Report what shading arrived, so a future black render is a fact in the log rather
    # than something to re-derive from a picture.
    incoming = [s.material.name if s.material else "<none>" for s in plant.material_slots]
    print(f"NOTE: Infinigen {name} arrived with materials {incoming}")

    if material is not None:
        plant.data.materials.clear()
        plant.data.materials.append(material)

    plant.name = f"infinigen_{name}_template"
    plant.location = (0.0, 0.0, -50.0)
    plant.hide_render = True
    return plant


# Set dressing is deliberately DESATURATED. 86 of the 100 EvalKit evaluators hardcode
# colour, so a saturated prop is a decoy waiting to happen -- the same failure
# `audit_material_hazards.py` caught when an 83%-red tartan put a decoy under G-161. Dry
# olive and grey-brown read as ground clutter without competing for any colour key.
# THESE NUMBERS ARE NOT sRGB, AND THAT IS THE TRAP. `rgb()` is a plain v/255 with no
# sRGB->linear conversion, while Blender reads Base Color as LINEAR. So a value picked as
# if it were an 8-bit sRGB swatch lands far brighter than intended:
#
#     128 -> linear 0.50 -> displays ~0.74  (the first pass; read as white polystyrene)
#      74 -> linear 0.29 -> displays ~0.58  (the second pass; still too light)
#      26 -> linear 0.10 -> displays ~0.37  (dark stone, what ground clutter wants)
#
# Every material constant in this renderer is authored in the same space and was tuned by
# eye within it, so the fix belongs here and NOT in rgb(), which would recolour the whole
# codebase. Ground clutter reads darker than the surface it lies on; these sit just under
# the gravel and turf they scatter across, and stay desaturated for the colour-decoy reason.
DRESSING_MATERIALS: dict[str, tuple[tuple[int, int, int], float]] = {
    "BlenderRockFactory": ((26, 25, 23), 0.88),
    "GrassTuftFactory": ((22, 26, 13), 0.94),
    "FernFactory": ((18, 22, 12), 0.92),
}


def _render_objects() -> list[bpy.types.Object]:
    """Every mesh that actually appears in the frame.

    Excludes instancing templates, which are parked at z=-50 with ``hide_render`` set and
    would otherwise drag the scene's bounding box 50 units downward.
    """
    return [
        obj
        for obj in bpy.context.scene.objects
        if obj.type == "MESH" and not obj.hide_render and obj.location.z > -10.0
    ]


def dressing_blocked(
    x: float,
    y: float,
    boxes: Sequence[tuple[float, float, float, float]],
    clearance: float,
) -> bool:
    """Whether a prop at ``(x, y)`` comes within ``clearance`` of any footprint.

    Separated out and unit-tested because this predicate IS the answer-safety guarantee for
    set dressing: everything else about the feature is cosmetic, and a bug here silently
    puts a rock on top of the thing being measured. Distance is point-to-rectangle, so a
    prop beside a long wall is judged on its perpendicular gap rather than on the distance
    to some corner.

    Args:
        x: candidate world X.
        y: candidate world Y.
        boxes: (min_x, min_y, max_x, max_y) footprints to stay away from.
        clearance: minimum permitted distance.

    Returns:
        True when the candidate must be rejected.
    """
    for min_x, min_y, max_x, max_y in boxes:
        dx = max(min_x - x, 0.0, x - max_x)
        dy = max(min_y - y, 0.0, y - max_y)
        if math.hypot(dx, dy) < clearance:
            return True
    return False


def _xy_bounds(obj: bpy.types.Object) -> tuple[float, float, float, float]:
    """World-space (min_x, min_y, max_x, max_y) of one object."""
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [c[0] for c in corners]
    ys = [c[1] for c in corners]
    return min(xs), min(ys), max(xs), max(ys)


def scatter_dressing(
    family: str,
    asset_root: Path,
    seed: int,
    count: int,
    clearance: float,
    height_frac: float,
    margin_frac: float,
    max_vertices: int,
) -> int:
    """Scatter Infinigen organics on the ground, never near an answer-bearing object.

    This is the half of the Infinigen idea that cannot damage a task. Arm C replaced the
    answer objects themselves, which only works for O-39 -- G-168's rectangles ARE its
    answer (their aspect ratio is the question), O-24's dominoes must stay topple-able
    slabs, and O-17's answer is a colour. Set dressing instead fills the empty ground those
    families are mostly made of, and touches nothing that carries meaning.

    Safety rests on three properties, in descending order of importance:

    1. **Clearance.** Every placement is rejected if it comes within ``clearance`` of the
       XY footprint of ANY render-visible object that existed before this ran. Answer
       objects are therefore never occluded and never touched.
    2. **Shape.** Rocks, grass tufts and ferns cannot be mistaken for a rectangle, which is
       what G-168's evaluator is looking for.
    3. **Colour.** Desaturated, per ``DRESSING_MATERIALS`` -- most EvalKit evaluators key on
       colour, so a vivid prop would be a decoy.

    Args:
        family: VBVR family id, for logging.
        asset_root: directory written by ``bake_infinigen_assets.py`` for dressing assets.
        seed: sample seed; placement is a pure function of it.
        count: how many props to attempt.
        clearance: minimum world-space distance from any existing object's footprint.
        height_frac: prop height as a fraction of the play area's diagonal.
        margin_frac: how far past the play area to scatter, as a fraction of its size.
        max_vertices: skip any baked asset heavier than this; see the note at the
            load loop for the measured reason.

    Returns:
        The number of props actually placed.
    """
    manifest_path = asset_root / "manifest.json"
    if not manifest_path.is_file():
        print(f"NOTE: no dressing manifest at {manifest_path}; skipping set dressing")
        return 0
    assets = json.loads(manifest_path.read_text()).get("assets", [])
    if not assets:
        print("NOTE: dressing manifest is empty; skipping set dressing")
        return 0

    existing = _render_objects()
    ground = next((o for o in existing if o.name.startswith("ground")), None)
    obstacles = [o for o in existing if o is not ground]
    if not obstacles:
        print(f"NOTE: {family} has no non-ground geometry; skipping set dressing")
        return 0

    boxes = [_xy_bounds(o) for o in obstacles]
    play_min_x = min(b[0] for b in boxes)
    play_min_y = min(b[1] for b in boxes)
    play_max_x = max(b[2] for b in boxes)
    play_max_y = max(b[3] for b in boxes)
    span_x = play_max_x - play_min_x
    span_y = play_max_y - play_min_y
    diagonal = math.hypot(span_x, span_y)
    if diagonal <= 0.0:
        return 0

    # Scatter across the play area PLUS a margin. The camera is framed on the play area, so
    # this is the visible ground; going wider just puts props outside the shot.
    pad_x = span_x * margin_frac
    pad_y = span_y * margin_frac
    lo_x, hi_x = play_min_x - pad_x, play_max_x + pad_x
    lo_y, hi_y = play_min_y - pad_y, play_max_y + pad_y

    # Props sit ON the ground's top surface, not at z=0: add_ground drops the plane to
    # z-0.06 with a 0.12 thickness, so the visible surface is below the world origin.
    surface_z = (
        max((ground.matrix_world @ Vector(c))[2] for c in ground.bound_box)
        if ground is not None
        else 0.0
    )

    prop_height = diagonal * height_frac
    templates: list[bpy.types.Object] = []
    for asset in assets:
        # MEASURED: BlenderRockFactory bakes at ~100 verts and GrassTuftFactory at ~5.5k,
        # but FernFactory comes out at 1.3-2.4 MILLION. Loading all three ferns would put
        # ~5.4M verts of BVH into every render for props a few centimetres tall. Instancing
        # shares the mesh, so this is a build-time and memory cost, not a per-prop one --
        # which is exactly why it would be easy to miss until renders started crawling.
        if asset["vertices"] > max_vertices:
            print(
                f"NOTE: skipping dressing asset {asset['name']} "
                f"({asset['vertices']} verts > cap {max_vertices})"
            )
            continue
        short = asset["factory"].rpartition(".")[2]
        colour, roughness = DRESSING_MATERIALS.get(short, ((124, 124, 118), 0.88))
        index = int(asset["name"].rpartition("_")[2])
        template = infinigen_template(
            asset_root,
            short,
            index=index,
            height=prop_height,
            # Reach is generous here: a prop is not inside a corridor, and clearance -- not
            # the prop's own width -- is what keeps it away from anything that matters.
            max_reach=prop_height,
            material=mat_principled(f"dressing_{short}", colour, roughness=roughness),
        )
        if template is not None:
            templates.append(template)
    if not templates:
        print(f"NOTE: {family} loaded no dressing templates; skipping set dressing")
        return 0

    rng = random.Random(seed * 7919 + 13)
    placed = 0
    # Bounded attempts: a dense scene can reject nearly every candidate, and an unbounded
    # loop would hang the render rather than simply placing fewer props.
    for _ in range(count * 40):
        if placed >= count:
            break
        x = rng.uniform(lo_x, hi_x)
        y = rng.uniform(lo_y, hi_y)
        if dressing_blocked(x, y, boxes, clearance):
            continue
        template = templates[rng.randrange(len(templates))]
        instance_of(
            template,
            "dressing",
            (x, y, surface_z),
            (0.0, 0.0, rng.uniform(0.0, math.tau)),
            # Wide on purpose. At 0.65-1.35 every prop read as the same object rotated,
            # which is the cloned-array tell the whole realism stack exists to remove.
            tuple([rng.uniform(0.40, 1.70)] * 3),
        )
        placed += 1

    print(
        f"NOTE: set dressing placed {placed}/{count} props for {family} "
        f"(clearance {clearance:.3f}, height {prop_height:.3f}, "
        f"area [{lo_x:.2f},{lo_y:.2f}]..[{hi_x:.2f},{hi_y:.2f}])"
    )
    return placed


def build_maze_wall(
    variant: str,
    centre: Sequence[float],
    length: float,
    width: float,
    materials: dict[str, bpy.types.Material],
    templates: dict[str, bpy.types.Object],
    run_index: int,
    sample_seed: int,
) -> None:
    """Construct one contiguous wall run the way its domain would really build it.

    The run's centre line, length and width come straight from the maze grid and are
    identical across all five stagings, so the navigable corridors -- and therefore the
    solution path -- are the same maze in every variant.  Only what physically occupies the
    wall footprint changes.

    Args:
        variant: O-39 variant id.
        centre: Run centre in world XY.
        length: Run length along X.
        width: Run width along Y.
        materials: Named materials for this variant.
        templates: Shared scatter meshes, built once per scene.
        run_index: Index of this run, for deterministic variation.
        sample_seed: Sample seed, for deterministic variation.
    """
    cx, cy = float(centre[0]), float(centre[1])
    jitter = (sample_seed * 7 + run_index * 13) % 9

    if variant == "hedge_maze":
        height = 0.62
        add_box(
            "hedge_core",
            (cx, cy, height * 0.46),
            (length * 0.92, width * 0.74, height * 0.92),
            materials["bark"],
            bevel=0.06,
        )
        leaf = templates["leaf"]
        steps = max(3, int(length / 0.155))
        for index in range(steps):
            x = cx - length / 2 + (index + 0.5) * (length / steps)
            for row in range(3):
                y = cy + (row - 1) * width * 0.33
                for layer, z in enumerate((height - 0.02, height - 0.13)):
                    seed = (jitter + index * 5 + row * 11 + layer * 23) % 343
                    instance_of(
                        leaf,
                        "hedge_leaf",
                        (x + ((seed % 5) - 2) * 0.016, y + ((seed // 5 % 5) - 2) * 0.016, z),
                        ((seed % 7) * 0.28, ((seed // 7) % 7) * 0.28, ((seed // 49) % 13) * 0.48),
                    )
            for sy in (-1, 1):
                seed = (jitter + index * 3 + (sy > 0) * 17) % 343
                instance_of(
                    leaf,
                    "hedge_flank",
                    (x, cy + sy * width * 0.42, height * 0.60),
                    ((seed % 7) * 0.28, ((seed // 7) % 7) * 0.28, ((seed // 49) % 13) * 0.48),
                    (0.93, 0.93, 0.93),
                )
    elif variant == "lego_maze":
        # A wall run built the way it would actually be built: whole bricks laid end to end
        # in courses, each course offset half a brick so the joints stagger.  Running bond
        # is not decoration -- a stack of aligned joints reads instantly as a repeated
        # texture rather than as assembled parts, and the offset is the entire difference.
        courses = 3
        brick_height = 0.185
        brick_span = width * 1.5
        for course in range(courses):
            z = brick_height * (course + 0.5)
            offset = (course % 2) * brick_span * 0.5
            count = max(1, int(round((length - offset) / brick_span)))
            actual = (length - offset) / count
            for index in range(count):
                x = cx - length / 2 + offset + actual * (index + 0.5)
                colour = LEGO_COLOURS[(run_index * 3 + course * 2 + index) % len(LEGO_COLOURS)]
                brick = lego_material(f"lego_wall_{run_index}_{course}_{index}", colour)
                add_box(
                    "lego_wall_brick",
                    (x, cy, z),
                    (actual * 0.98, width * 0.86, brick_height),
                    brick,
                    bevel=0.006,
                )
                if course == courses - 1:
                    add_lego_studs(
                        f"lego_wall_{run_index}_{course}_{index}",
                        (x, cy),
                        brick_height * courses,
                        (actual * 0.98, width * 0.86),
                        brick,
                        width * 0.43,
                        max_studs=8,
                    )
    elif variant == "aquarium_maze":
        # Planted aquascape: a low rock wall with stem plants rising out of it.  The rocks
        # carry the wall's footprint exactly -- they are what makes the corridor a corridor
        # -- and the planting is scattered strictly inside that footprint, so the maze the
        # solver walks is the same maze in every variant.
        height = 0.30
        stones = max(2, int(length / (width * 0.72)))
        for index in range(stones):
            x = cx - length / 2 + (index + 0.5) * (length / stones)
            seed = (jitter + index * 17) % 97
            add_box(
                "aquascape_stone",
                (x, cy + ((seed % 5) - 2) * width * 0.03, height * 0.42),
                (
                    (length / stones) * 0.96,
                    width * (0.78 + (seed % 4) * 0.04),
                    height * (0.72 + (seed % 3) * 0.10),
                ),
                materials["stone"],
                bevel=0.045,
            )
        blades = max(4, int(length / 0.13))
        for index in range(blades):
            x = cx - length / 2 + (index + 0.5) * (length / blades)
            seed = (jitter + index * 29) % 211
            # Blades taper, so they are cones rather than plates: from the nadir camera a
            # tapered blade catches light along its length the way a flat plate cannot.
            # Instanced off one shared mesh, like every other scattered element here --
            # a few hundred unique cone datablocks per frame is not worth the memory.
            instance_of(
                templates["blade"],
                "aquascape_plant",
                (
                    x + ((seed % 5) - 2) * 0.012,
                    cy + ((seed // 5 % 7) - 3) * width * 0.09,
                    height * 0.86 + (seed % 5) * 0.035,
                ),
                (
                    ((seed % 9) - 4) * 0.06,
                    ((seed // 9 % 9) - 4) * 0.06,
                    (seed % 13) * 0.48,
                ),
                (1.0, 1.0, 0.82 + (seed % 6) * 0.09),
            )
    elif variant == "hay_bale_maze":
        # A bale maze is a line of round bales laid on their sides, twine bands showing.
        diameter = min(width * 0.94, 0.78)
        count = max(1, int(round(length / diameter)))
        span = length / count
        for index in range(count):
            x = cx - length / 2 + (index + 0.5) * span
            bale = add_cylinder(
                "hay_bale",
                (x, cy, diameter * 0.5),
                diameter * 0.5,
                min(span * 0.94, width * 0.96),
                materials["hay"],
                vertices=24,
            )
            bale.rotation_euler = (math.pi / 2, 0, 0)
            for band in (-0.22, 0.0, 0.22):
                twine = add_cylinder(
                    f"bale_twine_{index}_{band}",
                    (x, cy + band * width, diameter * 0.5),
                    diameter * 0.51,
                    0.02,
                    materials["twine"],
                    vertices=24,
                )
                twine.rotation_euler = (math.pi / 2, 0, 0)
    elif variant == "warehouse_aisles":
        height = 0.86
        for sy in (-1, 1):
            add_box(
                "rack_frame",
                (cx, cy + sy * width * 0.40, height / 2),
                (length, width * 0.14, height),
                materials["steel"],
                bevel=0.02,
            )
        for level in (height * 0.34, height * 0.72):
            add_box(
                "rack_beam",
                (cx, cy, level),
                (length, width * 0.86, 0.045),
                materials["steel"],
                bevel=0.01,
            )
        slots = max(1, int(length / 0.56))
        for index in range(slots):
            x = cx - length / 2 + (index + 0.5) * (length / slots)
            for level in (height * 0.19, height * 0.57):
                add_box(
                    "stored_pallet",
                    (x, cy, level),
                    (length / slots * 0.82, width * 0.68, 0.28),
                    materials["carton"],
                    bevel=0.02,
                )
    elif variant == "corn_maze":
        # Corn stands taller than it is wide and grows shoulder to shoulder; three dense rows
        # of tall thin stalks close the canopy so the run reads as standing crop.
        rows = 3
        steps = max(3, int(length / 0.19))
        stalk, tassel = templates["stalk"], templates["tassel"]
        for index in range(steps):
            x = cx - length / 2 + (index + 0.5) * (length / steps)
            for row in range(rows):
                y = cy + (row - (rows - 1) / 2) * width * 0.33
                seed = (jitter + index * 3 + row * 5) % 9
                wobble = (seed - 4) * 0.016
                stretch = 1.0 + 0.11 * (seed % 4)
                instance_of(
                    stalk,
                    "corn_stalk",
                    (x + wobble, y + wobble, 1.02 * stretch / 2),
                    (0, 0, seed * 0.7),
                    (1.0, 1.0, stretch),
                )
                # A light tip on every stalk turned the whole stand into speckle.
                if seed % 2 == 0:
                    instance_of(
                        tassel,
                        "corn_tassel",
                        (x + wobble, y + wobble, 1.02 * stretch + 0.07),
                    )
    elif variant == "snow_paths":
        # Ploughed banks: the WALLS are heaped snow and the paths are cleared ground.
        height = 0.44
        add_box(
            "snow_bank",
            (cx, cy, height * 0.45),
            (length, width * 0.96, height * 0.9),
            materials["snow"],
            bevel=0.16,
        )
        steps = max(3, int(length / 0.42))
        for index in range(steps):
            x = cx - length / 2 + (index + 0.5) * (length / steps)
            seed = (jitter + index * 5) % 9
            add_sphere(
                "snow_heap",
                (x, cy + (seed % 3 - 1) * width * 0.16, height * 0.86),
                width * (0.30 + 0.03 * (seed % 4)),
                materials["snow"],
                scale=(1.25, 1.0, 0.55),
            )
    elif variant == "library_stacks":
        height = 0.90
        for sy in (-1, 1):
            add_box(
                "stack_end",
                (cx, cy + sy * width * 0.44, height / 2),
                (length, width * 0.12, height),
                materials["shelf"],
                bevel=0.02,
            )
        for level in (height * 0.30, height * 0.58, height * 0.86):
            add_box(
                "shelf_board",
                (cx, cy, level),
                (length, width * 0.82, 0.035),
                materials["shelf"],
                bevel=0.01,
            )
        # Books stood on the top shelf, which is all an overhead camera can see of them.
        runs = max(2, int(length / 0.11))
        spine = templates.get("book")
        for index in range(runs):
            x = cx - length / 2 + (index + 0.5) * (length / runs)
            seed = (jitter + index * 7) % 11
            for sy in (-1, 1):
                instance_of(
                    spine,
                    "book_spine",
                    (x, cy + sy * width * 0.22, height + 0.02),
                    (0, 0, 0.03 * (seed % 4)),
                    (1.0, 1.0, 0.82 + 0.06 * (seed % 4)),
                )
    elif variant == "circuit_board":
        # Solder mask, copper pour and through-hole pads: the maze as a PCB.
        height = 0.10
        add_box(
            "solder_mask",
            (cx, cy, height / 2),
            (length, width, height),
            materials["mask"],
            bevel=0.01,
        )
        add_box(
            "copper_pour",
            (cx, cy, height + 0.006),
            (length * 0.86, width * 0.66, 0.012),
            materials["copper"],
            bevel=0,
        )
        pads = max(2, int(length / 0.30))
        for index in range(pads):
            x = cx - length / 2 + (index + 0.5) * (length / pads)
            add_cylinder(
                f"pcb_pad_{index}",
                (x, cy, height + 0.014),
                width * 0.14,
                0.014,
                materials["copper"],
                vertices=12,
            )
            add_cylinder(
                f"pcb_hole_{index}",
                (x, cy, height + 0.018),
                width * 0.06,
                0.016,
                materials["mask"],
                vertices=10,
            )
    elif variant == "refinery_pipes":
        # A pipe rack: steel bents carrying a bundle of insulated lines.
        height = 0.78
        for sy in (-1, 1):
            add_box(
                "rack_leg",
                (cx, cy + sy * width * 0.42, height * 0.5),
                (length, width * 0.10, height),
                materials["steel"],
                bevel=0.02,
            )
        for offset, radius in ((-0.24, 0.16), (0.0, 0.22), (0.26, 0.13)):
            pipe = add_cylinder(
                f"process_pipe_{offset}",
                (cx, cy + offset * width, height + radius * width),
                radius * width,
                length,
                materials["pipe"],
                vertices=16,
            )
            pipe.rotation_euler = (0, math.pi / 2, 0)
        flanges = max(1, int(length / 1.1))
        for index in range(flanges):
            x = cx - length / 2 + (index + 0.5) * (length / flanges)
            flange = add_cylinder(
                f"pipe_flange_{index}",
                (x, cy, height + 0.22 * width),
                0.26 * width,
                0.06,
                materials["steel"],
                vertices=16,
            )
            flange.rotation_euler = (0, math.pi / 2, 0)
    elif variant == "cattle_pens":
        # Galvanised hurdles: uprights with horizontal rails, the way pens are really built.
        height = 0.62
        for sy in (-1, 1):
            for level in (height * 0.34, height * 0.62, height * 0.92):
                add_box(
                    "pen_rail",
                    (cx, cy + sy * width * 0.36, level),
                    (length, 0.045, 0.045),
                    materials["galv"],
                    bevel=0.01,
                )
        posts = max(2, int(length / 0.62))
        for index in range(posts + 1):
            x = cx - length / 2 + index * (length / posts)
            for sy in (-1, 1):
                add_cylinder(
                    f"pen_post_{index}_{sy}",
                    (x, cy + sy * width * 0.36, height * 0.5),
                    0.038,
                    height,
                    materials["galv"],
                    vertices=10,
                )
        add_box(
            "pen_straw",
            (cx, cy, 0.02),
            (length * 0.9, width * 0.6, 0.04),
            materials["bedding"],
            bevel=0,
        )
    else:  # container_yard
        unit = 1.55
        count = max(1, int(round(length / unit)))
        span = length / count
        palette = (materials["container_a"], materials["container_b"], materials["container_c"])
        for index in range(count):
            x = cx - length / 2 + (index + 0.5) * span
            stack = 1 + ((jitter + index) % 2)
            for level in range(stack):
                body = palette[(jitter + index + level) % len(palette)]
                add_box(
                    "shipping_container",
                    (x, cy, 0.30 + level * 0.58),
                    (span * 0.96, width * 0.92, 0.56),
                    body,
                    bevel=0.02,
                )
                add_box(
                    "container_door",
                    (x + span * 0.47, cy, 0.30 + level * 0.58),
                    (0.04, width * 0.92, 0.56),
                    materials["steel"],
                    bevel=0.01,
                )


def build_o39_vehicle(
    variant: str,
    cell: float,
    red: bpy.types.Material,
    dark: bpy.types.Material,
    *,
    green: bpy.types.Material | None = None,
) -> list[bpy.types.Object]:
    """Build O-39's navigation agent, unparented and centred on the origin.

    Extracted from build_o39 so that the clip renderer and the natural-domain agent-layer
    renderer (scripts/themes/render_agent_layer.py) share exactly ONE definition of this
    vehicle.  The agent layer is composited over a plate produced by build_o39, so a
    second copy of these dimensions would eventually drift and show up as a vehicle that
    does not match its own first frame.

    The returned objects are NOT parented: the caller links them to the empty it drives,
    which is what makes the agent rotatable as a unit.

    Args:
        variant: O-39 variant id, selecting the body style.
        cell: World-space side length of one grid cell.
        red: Body material.
        dark: Chassis and wheel material.
        green: Beacon material for the default robot body.  build_o39 passes the material
            it already made for the start marker; the agent layer has no start marker, so
            an equivalent one is created here when this is omitted.

    Returns:
        The vehicle's meshes, in build order.
    """
    if variant == "container_yard":
        vehicle = [
            add_box(
                "navigation_vehicle",
                (0, 0, 0.17),
                (cell * 0.46, cell * 0.28, 0.20),
                red,
                bevel=0.07,
            )
        ]
        vehicle.append(
            add_box(
                "terminal_cab",
                (-cell * 0.10, 0, 0.32),
                (cell * 0.20, cell * 0.24, 0.18),
                dark,
                bevel=0.04,
            )
        )
    elif (
        variant in {"corn_maze", "hay_bale_maze", "snow_paths", "cattle_pens"}
        and ASSET_TIER == "v2"
    ):
        # A quad bike read from directly overhead is a narrow body between four tyres that
        # stand PROUD of it, a dark seat, and a handlebar bar across the front. The v1
        # shape is one bevelled box with four small cylinders tucked under its corners,
        # which from a nadir camera is a rounded rectangle -- at the ~28 px this agent
        # occupies, the silhouette is the only cue there is, so it is what this builds.
        #
        # Footprint and origin are unchanged on purpose: for O-39 the answer IS the
        # agent's position along the route, so the object may be re-shaped but not moved
        # or resized.
        tyre = mat_principled("quad_tyre", (28, 28, 30), roughness=0.92)
        seat = mat_principled("quad_seat", (38, 36, 40), roughness=0.55)
        rack = mat_principled("quad_rack", (150, 152, 158), roughness=0.38, metallic=0.75)
        vehicle = [
            add_box("field_quad", (0, 0, 0.17), (cell * 0.34, cell * 0.20, 0.13), red, bevel=0.05),
            # Nose tapers ahead of the body so the agent reads as pointing somewhere.
            add_box(
                "quad_nose",
                (cell * 0.19, 0, 0.16),
                (cell * 0.14, cell * 0.15, 0.10),
                red,
                bevel=0.04,
            ),
            add_box(
                "quad_seat",
                (-cell * 0.04, 0, 0.235),
                (cell * 0.16, cell * 0.13, 0.05),
                seat,
                bevel=0.03,
            ),
            add_box(
                "quad_rack",
                (-cell * 0.21, 0, 0.215),
                (cell * 0.13, cell * 0.17, 0.02),
                rack,
                bevel=0.01,
            ),
            add_segment(
                "quad_handlebar",
                (cell * 0.13, -cell * 0.17, 0.26),
                (cell * 0.13, cell * 0.17, 0.26),
                0.018,
                rack,
            ),
        ]
        for sx in (-1, 1):
            for sy in (-1, 1):
                vehicle.append(
                    add_cylinder(
                        "quad_wheel",
                        (sx * cell * 0.17, sy * cell * 0.19, 0.085),
                        cell * 0.095,
                        cell * 0.085,
                        tyre,
                        vertices=20,
                    )
                )
    elif variant in {"corn_maze", "hay_bale_maze", "snow_paths", "cattle_pens"}:
        vehicle = [
            add_box("field_quad", (0, 0, 0.16), (cell * 0.42, cell * 0.30, 0.16), red, bevel=0.06)
        ]
        for sx in (-1, 1):
            for sy in (-1, 1):
                vehicle.append(
                    add_cylinder(
                        "quad_wheel",
                        (sx * cell * 0.17, sy * cell * 0.16, 0.09),
                        cell * 0.075,
                        0.06,
                        dark,
                        vertices=16,
                    )
                )
    else:
        beacon = green or mat_principled(
            "start_green",
            (35, 190, 65),
            roughness=0.42,
            emission=(20, 160, 40),
            emission_strength=0.8,
        )
        vehicle = [add_cylinder("navigation_robot", (0, 0, 0.18), cell * 0.20, 0.22, dark)]
        vehicle.append(add_cylinder("robot_beacon", (0, 0, 0.34), cell * 0.07, 0.07, beacon))
    return vehicle


def build_o39(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int, sample_seed: int
) -> RenderState:
    real = CAMERA.scene_detail == "real"
    if real:
        add_ground(variant, texture, span=40.0)
    else:
        add_floor(texture, roughness=0.78)
    setup_camera_and_lights(variant=variant, ortho_scale=11.2)
    grid = parameters["grid"]
    size = int(parameters["grid_size"])
    cell = WORLD_SIZE / size
    hedge = (
        pbr_or(("Grass004",), "hedge_foliage", scale=9.0, tint=(74, 128, 62)) if real else None
    ) or mat_principled("hedge_foliage", (32, 96, 38), roughness=0.92)
    steel = (
        pbr_or(("Metal032",), "warehouse_rack", scale=2.5, tint=(108, 118, 126)) if real else None
    ) or mat_principled("warehouse_rack", (74, 83, 90), roughness=0.34, metallic=0.72)
    rooftop = (
        pbr_or(("Concrete034",), "building_roof", scale=3.0, tint=(150, 144, 136)) if real else None
    ) or mat_principled("building_roof", (114, 104, 96), roughness=0.68)
    if real:
        materials = {
            "hedge": hedge,
            "bark": pbr_or(("Wood062",), "hedge_bark", scale=6.0, tint=(72, 62, 44))
            or mat_principled("hedge_bark", (58, 50, 36), roughness=0.94),
            "steel": steel,
            "roof": rooftop,
            "carton": pbr_or(("Concrete034",), "aisle_carton", scale=3.0, tint=(172, 132, 88))
            or mat_principled("aisle_carton", (152, 116, 76), roughness=0.78),
            "crop": pbr_or(("Grass004",), "corn_crop", scale=6.0, tint=(148, 148, 74))
            or mat_principled("corn_crop", (128, 130, 62), roughness=0.9),
            "tassel": mat_principled("corn_tassel", (156, 140, 88), roughness=0.9),
            # Fabric054 was FIRST here and it is the 83%-red tartan audit_material_hazards.py
            # exists to catch. MEASURED on its own colour map: BGR(17.9, 17.0, 122.3),
            # saturation 208/255, 90.7% of pixels red-dominant -- red is seven times green.
            # `tint` MULTIPLIES, so tinting that toward straw kept the red and only darkened
            # it, and hay_bale_maze rendered as a maze of dark red barrels. Grass004 measures
            # BGR(48.5, 108.7, 96.5) at 1.4% red-dominant, which tints to a dry khaki.
            # The hazard was documented and the material was still first in the list.
            "hay": pbr_or(("Grass004", "Grass001"), "hay_bale", scale=5.0, tint=(206, 176, 104))
            or mat_principled("hay_bale", (190, 162, 96), roughness=0.94),
            "twine": mat_principled("bale_twine", (216, 210, 190), roughness=0.8),
            "container_a": pbr_or(
                ("CorrugatedSteel005",), "container_a", scale=2.0, tint=(168, 74, 52)
            )
            or mat_principled("container_a", (152, 62, 42), roughness=0.55),
            "container_b": pbr_or(
                ("CorrugatedSteel005",), "container_b", scale=2.0, tint=(60, 96, 140)
            )
            or mat_principled("container_b", (48, 82, 124), roughness=0.55),
            "container_c": pbr_or(
                ("CorrugatedSteel005",), "container_c", scale=2.0, tint=(140, 138, 126)
            )
            or mat_principled("container_c", (124, 122, 112), roughness=0.58),
            "snow": pbr_or(("Snow011",), "snow_bank", scale=14.0, tint=(240, 244, 250))
            or mat_principled("snow_bank", (238, 242, 248), roughness=0.66),
            "shelf": pbr_or(("Wood067", "Wood048"), "library_shelf", scale=5.0, tint=(186, 142, 96))
            or mat_principled("library_shelf", (172, 132, 88), roughness=0.62),
            "mask": mat_principled("solder_mask", (18, 74, 48), roughness=0.42),
            "copper": mat_principled("pcb_copper", (196, 158, 88), roughness=0.28, metallic=0.85),
            "pipe": pbr_or(("Metal032",), "process_pipe", scale=2.0, tint=(186, 190, 196))
            or mat_principled("process_pipe", (176, 180, 188), roughness=0.34, metallic=0.7),
            "galv": mat_principled("galvanised", (176, 180, 186), roughness=0.36, metallic=0.72),
            "bedding": mat_principled("pen_bedding", (206, 182, 122), roughness=0.94),
            # Aquascape. The stone is wet, so its roughness is far below any dry rock in
            # this table -- a submerged surface carries a specular sheen that a dry one
            # does not, and that sheen is most of what says "underwater" from above.
            "stone": pbr_or(
                ("Gravel022", "Concrete033"), "aquascape_stone", scale=1.8, tint=(126, 118, 108)
            )
            or mat_principled("aquascape_stone", (112, 106, 98), roughness=0.28),
            "weed": mat_principled("aquascape_weed", (46, 122, 62), roughness=0.34),
        }
        templates: dict[str, bpy.types.Object] = {}
        if variant == "hedge_maze":
            leaf_size = cell * 0.90 * 0.30
            # A hedge leaf is a flat cube plate. Infinigen's bush is branching foliage with
            # real depth, which is the difference the realism plan names for this family.
            #
            # Size by FOOTPRINT, not height. Reach is what the answer depends on -- the
            # corridors have to stay open -- and from a nadir camera height barely reads at
            # all. Constraining height instead is measurably wrong: at `leaf_size * 0.55`
            # the smoke scaled the bush to x0.074, giving a clump 0.064 wide against the
            # 0.18-wide plate it replaces, i.e. a SPARSER hedge than the arm it is supposed
            # to improve on. The height budget is therefore deliberately loose so that the
            # reach cap is the binding constraint.
            leaf = (
                infinigen_template(
                    INFINIGEN_ROOT,
                    "BushFactory",
                    index=0,
                    height=leaf_size * 2.0,
                    max_reach=leaf_size * 0.5,
                    material=materials["hedge"],
                )
                if REAL_GEOMETRY and INFINIGEN_ROOT is not None
                else None
            )
            templates["leaf"] = leaf or leaf_template(materials["hedge"], leaf_size)
        elif variant == "library_stacks":
            templates["book"] = book_template(materials["shelf"], cell * 0.90)
        elif variant == "aquarium_maze":
            templates["blade"] = cone_template(materials["weed"], cell * 0.055, 0.38, 6)
        elif variant == "corn_maze":
            if REAL_GEOMETRY:
                # Blades are capped to a quarter of a cell so nothing reaches a corridor.
                stalk = (
                    infinigen_template(
                        INFINIGEN_ROOT,
                        "MaizeMonocotFactory",
                        index=0,
                        height=1.02,
                        max_reach=cell * 0.25,
                        material=materials["crop"],
                    )
                    if INFINIGEN_ROOT is not None
                    else None
                )
                templates["stalk"] = stalk or maize_plant_template(
                    materials["crop"], materials["crop"], max_reach=cell * 0.25
                )
            else:
                templates["stalk"] = cone_template(materials["crop"], cell * 0.90 * 0.13, 1.02, 6)
            templates["tassel"] = cone_template(materials["tassel"], cell * 0.90 * 0.05, 0.20, 5)
        for run_index, (row, start_col, end_col) in enumerate(contiguous_wall_runs(grid)):
            start_xy = grid_to_world((row, start_col), size)
            end_xy = grid_to_world((row, end_col), size)
            build_maze_wall(
                variant,
                ((start_xy[0] + end_xy[0]) / 2, start_xy[1]),
                (end_col - start_col + 1) * cell * 0.94,
                cell * 0.90,
                materials,
                templates,
                run_index,
                sample_seed,
            )
    else:
        wall_mat = (
            hedge
            if variant in {"hedge_maze", "corn_maze"}
            else steel
            if variant == "warehouse_aisles"
            else rooftop
        )
        for run_index, (row, start_col, end_col) in enumerate(contiguous_wall_runs(grid)):
            start_xy = grid_to_world((row, start_col), size)
            end_xy = grid_to_world((row, end_col), size)
            length = (end_col - start_col + 1) * cell * 0.92
            height = (
                0.58
                if variant == "hedge_maze"
                else 0.72
                if variant == "warehouse_aisles"
                else 0.45 + 0.08 * ((sample_seed + run_index) % 6)
            )
            add_box(
                "hedge_wall"
                if variant == "hedge_maze"
                else "storage_aisle"
                if variant == "warehouse_aisles"
                else "city_building",
                ((start_xy[0] + end_xy[0]) / 2, start_xy[1], height / 2),
                (length, cell * 0.88, height),
                wall_mat,
                bevel=0.10 if variant == "hedge_maze" else 0.035,
            )
    objects = {item["symbol"]: item for item in parameters["objects"]}
    start_pos = objects["start"]["position"]
    end_pos = objects["end"]["position"]
    path = [tuple(point) for point in objects["path"]["positions"]]
    start_xy = grid_to_world(start_pos, size)
    end_xy = grid_to_world(end_pos, size)
    green = mat_principled(
        "start_green", (35, 190, 65), roughness=0.42, emission=(20, 160, 40), emission_strength=0.8
    )
    red = mat_principled(
        "goal_red", (215, 38, 38), roughness=0.4, emission=(180, 20, 20), emission_strength=0.8
    )
    amber = mat_principled(
        "route_amber", (255, 178, 0), roughness=0.3, emission=(255, 110, 0), emission_strength=2.5
    )
    dark = mat_principled("vehicle_dark", (35, 40, 45), roughness=0.35, metallic=0.6)
    add_cylinder("start_marker", (*start_xy, 0.06), cell * 0.25, 0.08, green)
    add_cylinder("goal_marker", (*end_xy, 0.06), cell * 0.25, 0.08, red)
    add_cylinder("goal_flagpole", (end_xy[0], end_xy[1], 0.34), 0.025, 0.62, steel)
    add_box("goal_flag", (end_xy[0] + 0.12, end_xy[1], 0.56), (0.23, 0.025, 0.17), red, bevel=0.01)
    if variant == "aquarium_maze" and real:
        # A TINTED TRANSPARENT OVERLAY, not glass.
        #
        # The first attempt was physically honest -- a refractive slab plus four tank walls,
        # transmission 0.98 -- and it rendered nearly black and extremely noisy.  Two causes,
        # both structural rather than tunable.  The four walls closed a glass BOX around the
        # scene, so camera and light paths crossed several dielectric interfaces and ran out
        # of the 12-bounce budget, returning black.  And a scene seen entirely through glass
        # needs far more than 32 samples before the transmission integrator converges, so
        # what light did arrive came with the noise floor of a fraction of the paths.
        #
        # Alpha blending buys every cue that actually reads from a nadir camera -- the
        # colour cast, the slight loss of contrast with depth, a surface sheen -- for none
        # of the cost.  It also removes the refraction entirely, so the 1.35 px lateral
        # displacement the thin slab was budgeted for goes to ZERO: strictly better for
        # answer preservation than the version it replaces.
        water = mat_principled(
            "aquarium_water",
            (150, 196, 186),
            roughness=0.06,
            alpha=0.16,
        )
        add_box("aquarium_water", (0.0, 0.0, 1.30), (26.0, 26.0, 0.05), water, bevel=0)

    vehicle = build_o39_vehicle(variant, cell, red, dark, green=green)
    root = bpy.data.objects.new("navigation_agent_root", None)
    bpy.context.collection.objects.link(root)
    for obj in vehicle:
        obj.parent = root
    lights: list[bpy.types.Object] = []
    for index, point in enumerate(path):
        x, y = grid_to_world(point, size)
        if variant in {"hedge_maze", "lego_maze", "aquarium_maze"}:
            # A round marker rather than a floor chevron. On the LEGO baseplate it reads as
            # a 1x1 round plate, in the aquarium as a lit pebble; in both cases a rectangle
            # would be the one object in shot that belongs to no domain.
            marker = add_cylinder(
                f"garden_path_light_{index}", (x, y, 0.08), cell * 0.105, 0.10, amber, vertices=32
            )
        elif variant == "warehouse_aisles":
            marker = add_box(
                f"floor_led_{index}",
                (x, y, 0.035),
                (cell * 0.34, cell * 0.12, 0.05),
                amber,
                bevel=0.025,
            )
        elif variant in {"corn_maze", "hay_bale_maze", "snow_paths", "cattle_pens"}:
            marker = add_cylinder(
                f"field_stake_{index}", (x, y, 0.14), cell * 0.045, 0.28, amber, vertices=12
            )
        elif variant == "container_yard":
            marker = add_box(
                f"yard_chevron_{index}",
                (x, y, 0.030),
                (cell * 0.30, cell * 0.10, 0.04),
                amber,
                bevel=0.015,
            )
        else:
            marker = add_box(
                f"road_marker_{index}",
                (x, y, 0.035),
                (cell * 0.32, cell * 0.11, 0.05),
                amber,
                bevel=0.02,
            )
        lights.append(marker)

    initial_hold = int(FPS * 0.4)
    final_hold = int(FPS * 0.6)
    available = 96 - initial_hold - final_hold
    frames_per_step = max(1, available // len(path))
    actual = initial_hold + frames_per_step * len(path) + final_hold
    if actual > 96:
        frames_per_step = 1
        remaining = 96 - len(path)
        initial_hold = max(1, int(remaining * 0.4))
        final_hold = max(1, remaining - initial_hold)
    timeline: list[int] = [-1] * initial_hold
    for index in range(len(path)):
        timeline.extend([index] * frames_per_step)
    timeline.extend([len(path) - 1] * final_hold)
    timeline = (timeline + [len(path) - 1] * frame_count)[:frame_count]

    def dynamic(frame: int) -> None:
        path_index = timeline[min(frame, len(timeline) - 1)]
        current = start_pos if path_index < 0 else path[path_index]
        x, y = grid_to_world(current, size)
        root.location = (x, y, 0)
        for index, marker in enumerate(lights):
            set_objects_visible([marker], path_index >= index)

    wall_cells = sum(1 for row in grid for value in row if value == 0)
    return RenderState(
        "O-39",
        variant,
        frame_count,
        dynamic,
        {
            "grid_sha256": hashlib.sha256(
                json.dumps(grid, separators=(",", ":")).encode()
            ).hexdigest(),
            "grid_size": size,
            "wall_cells": wall_cells,
            "path_length": len(path),
            "computed_final_cell": list(path[-1]),
            "expected_final_cell": end_pos,
            "final_cell_exact": list(path[-1]) == list(end_pos),
            "visible_route_style": "discrete physical lights; no blurred trajectory",
        },
        # Without these O-39 is the one family a pixel-side gate cannot anchor on: the
        # verification block records cells, and a tracker needs pixels.  Same two names
        # G-12 publishes, so the gate treats both navigation families identically.
        key_points={
            "start_cell": (*grid_to_world(path[0], size), 0.18),
            "goal_cell": (*grid_to_world(path[-1], size), 0.18),
        },
    )


# ---------------------------------------------------------------------------
# Annotation families (G-167, G-218) and O-65.
#
# These three arrive by a different route from the five above.  The upstream
# VBVR-DataFactory generators are no longer public and only five were ever cloned, so
# there is no generator to run for these; the bench itself ships the complete latent
# state (`/outputs/vbvr-bench/Out-of-Domain_50/<family>/<NN>/metadata.json`) and that is
# what these builders consume.  Five samples per family, which is every bench item for
# them -- so each natural clip here is a twin of an ACTUAL bench item, unlike G-12 and
# O-17, which are not bench families at all.
#
# All three are Out-of-Domain, which is the endpoint the project reports.
# ---------------------------------------------------------------------------

# The abstract marker is a 40px ring in a 1024px frame.  The evaluator scores the marker's
# CENTRE against the GT circle's centre (<30px for full credit), so the ring's radius is
# free to be whatever the natural staging wants; its centre is not.
MARKER_RADIUS_PIXELS = 40.0

# G-167 and G-218 both locate the answer with an HSV red mask and then take the LARGEST
# red contour in the frame.  That makes any large red object in the natural scene an
# answer-stealing hazard -- a red tractor parked beside the paddock would outvote the
# marker and score the clip at zero through no fault of the model.  Variants are therefore
# chosen to be red-free, and scripts/themes/verify_annotation_families.py re-runs the
# evaluator's own detector on every render rather than trusting that choice.
RED_ANSWER_FAMILIES = {"G-167", "G-218"}

# Extra height given to the answer marker, as a fraction of the edging it sits on, so the
# edging cannot occlude it under the perspective camera's maximum off-nadir angle
# (atan(half_width / working_distance) ~= 20 degrees at the frame edge).
MARKER_CLEARANCE_FRACTION = 0.55

# Minimum ring tube thickness in world units: ~10 render px at 1024 under the standard
# framing, which is what a red band needs to survive h264 chroma subsampling without the
# loop being severed.  Measured, not guessed -- see the codec note in build_outline_family.
MARKER_TUBE_FLOOR_WORLD = 0.11


def polygon_points(parameters: dict[str, Any]) -> list[tuple[float, float]]:
    """Return a polygon's vertices in world space, in order.

    The metadata stores edges as vertex pairs rather than a vertex list, so the loop is
    recovered by taking each edge's first endpoint.

    Args:
        parameters: G-167 metadata parameters.

    Returns:
        World-space (x, y) vertices.
    """
    return [px_to_world(edge[0]) for edge in parameters["edges"]]


def longest_edge_midpoint(parameters: dict[str, Any]) -> tuple[float, float]:
    """Return the world-space midpoint of the polygon's longest edge.

    Computed from the stored `longest_side_index` rather than re-derived from the edge
    lengths, so the marker lands on the generator's answer even if two edges tie.

    Args:
        parameters: G-167 metadata parameters.

    Returns:
        World-space (x, y) midpoint.
    """
    start, end = parameters["edges"][int(parameters["longest_side_index"])]
    return px_to_world(
        ((float(start[0]) + float(end[0])) / 2.0, (float(start[1]) + float(end[1])) / 2.0)
    )


def add_polygon_fill(
    name: str,
    points: Sequence[Sequence[float]],
    z: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Fill a closed polygon with a flat face, concave shapes included.

    Blender renders a concave n-gon unreliably and a fan triangulation from vertex 0
    spills outside a concave outline -- G-167's arrowhead polygons are concave, so both
    shortcuts put surface where the scene has none.  bmesh's triangle_fill respects the
    boundary.

    Args:
        name: Object name.
        points: World-space (x, y) vertices in order.
        z: Height of the filled face.
        material: Material to assign.

    Returns:
        The filled object.
    """
    import bmesh

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    verts = [bm.verts.new((float(p[0]), float(p[1]), z)) for p in points]
    for index in range(len(verts)):
        bm.edges.new((verts[index], verts[(index + 1) % len(verts)]))
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=bm.edges[:])
    bm.to_mesh(mesh)
    bm.free()

    # A bmesh-built mesh carries NO UV layer, and mat_pbr samples through TexCoord.UV -- so
    # without this every texel lookup lands on the same point and the fill renders as flat
    # tonal facets that trace the triangulation.  A planar projection from world XY is the
    # right map for a horizontal face and keeps the material at the same physical scale as
    # the surrounding ground.
    mesh.uv_layers.new(name="UVMap")
    uv = mesh.uv_layers.active.data
    for loop in mesh.loops:
        position = mesh.vertices[loop.vertex_index].co
        uv[loop.index].uv = (position.x / WORLD_SIZE + 0.5, position.y / WORLD_SIZE + 0.5)

    assign_material(obj, material)
    return obj


def add_outline_border(
    name: str,
    points: Sequence[Sequence[float]],
    material: bpy.types.Material,
    *,
    width: float,
    height: float,
    z: float = 0.0,
    post_material: bpy.types.Material | None = None,
    post_radius: float = 0.0,
) -> list[bpy.types.Object]:
    """Build a closed run of physical edging along a polygon outline.

    Each edge becomes one box scaled to that edge's length and rotated to its direction.
    Corners are covered by an optional post: mitring boxes correctly is fiddly and a
    visible wedge of missing kerb at every vertex is exactly the sort of detail that reads
    as CG, whereas a post at each corner is how real edging is actually built.

    Args:
        name: Base object name.
        points: World-space (x, y) vertices in order.
        material: Edging material.
        width: Cross-section width of the edging.
        height: Height of the edging above `z`.
        z: Ground height the edging sits on.
        post_material: Material for corner posts; falls back to `material`.
        post_radius: Corner post radius; 0 disables posts.

    Returns:
        Every object created.
    """
    created: list[bpy.types.Object] = []
    count = len(points)
    for index in range(count):
        start = Vector((float(points[index][0]), float(points[index][1]), 0.0))
        end_point = points[(index + 1) % count]
        end = Vector((float(end_point[0]), float(end_point[1]), 0.0))
        delta = end - start
        length = delta.length
        if length < 1e-6:
            continue
        centre = (start + end) / 2.0
        beam = add_box(
            f"{name}_edge_{index}",
            (centre.x, centre.y, z + height / 2.0),
            (length, width, height),
            material,
            bevel=min(0.02, width * 0.2),
        )
        beam.rotation_euler = (0.0, 0.0, math.atan2(delta.y, delta.x))
        created.append(beam)
    if post_radius > 0.0:
        for index, point in enumerate(points):
            created.append(
                add_cylinder(
                    f"{name}_post_{index}",
                    (float(point[0]), float(point[1]), z + height * 0.62),
                    post_radius,
                    height * 1.24,
                    post_material or material,
                    vertices=24,
                )
            )
    return created


def add_marker_ring(
    name: str,
    centre: Sequence[float],
    radius: float,
    material: bpy.types.Material,
    *,
    z: float,
    thickness: float,
) -> bpy.types.Object:
    """Place a flat ring marking the answer.

    A ring rather than a disc, matching the abstract's open circle: a filled disc hides
    whatever it marks, and on these two families the thing being marked (an edge midpoint,
    a vertex) is the evidence a reader needs to check the answer.

    Args:
        name: Object name.
        centre: World-space (x, y) centre.
        radius: Major radius of the ring.
        material: Ring material.
        z: Height of the ring's centreline.
        thickness: Minor radius (tube thickness).

    Returns:
        The ring object.
    """
    bpy.ops.mesh.primitive_torus_add(
        location=(float(centre[0]), float(centre[1]), z),
        major_radius=radius,
        minor_radius=thickness,
        major_segments=64,
        minor_segments=16,
    )
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.shade_smooth()
    assign_material(obj, material)
    return obj


# Per-variant staging for the two annotation families: edging width, edging height, the
# edging material, and whether the polygon interior gets its own surface.
OUTLINE_STAGING: dict[str, dict[str, Any]] = {
    "garden_bed": {
        "edge_rgb": (126, 94, 62),
        "edge_pbr": ("Planks012", "Wood048"),
        "width": 0.26,
        "height": 0.20,
        "post_radius": 0.16,
        "fill_rgb": (78, 60, 44),
        "fill_pbr": ("Ground037",),
        "marker_rgb": (206, 34, 30),
        "marker_roughness": 0.52,
    },
    "paddock_fence": {
        "edge_rgb": (146, 122, 92),
        "edge_pbr": ("Wood048",),
        "width": 0.14,
        "height": 0.34,
        "post_radius": 0.14,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (198, 30, 34),
        "marker_roughness": 0.60,
    },
    "chalk_pitch": {
        "edge_rgb": (238, 240, 236),
        "edge_pbr": None,
        "width": 0.13,
        "height": 0.012,
        "post_radius": 0.0,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (204, 26, 30),
        "marker_roughness": 0.68,
    },
    "workshop_ply": {
        "edge_rgb": (58, 50, 44),
        "edge_pbr": None,
        "width": 0.10,
        "height": 0.055,
        "post_radius": 0.0,
        "fill_rgb": (196, 160, 108),
        "fill_pbr": ("Wood062", "Wood048"),
        "marker_rgb": (192, 32, 32),
        "marker_roughness": 0.44,
    },
    "warehouse_tape": {
        "edge_rgb": (226, 186, 42),
        "edge_pbr": None,
        "width": 0.12,
        "height": 0.006,
        "post_radius": 0.0,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (196, 28, 28),
        "marker_roughness": 0.38,
    },
    "gravel_kerb": {
        "edge_rgb": (168, 158, 146),
        "edge_pbr": ("Concrete033", "PavingStones037"),
        "width": 0.24,
        "height": 0.16,
        "post_radius": 0.0,
        "fill_rgb": (150, 142, 130),
        "fill_pbr": ("Gravel022",),
        "marker_rgb": (188, 34, 32),
        "marker_roughness": 0.56,
    },
    "snow_trail": {
        "edge_rgb": (108, 116, 128),
        "edge_pbr": None,
        "width": 0.22,
        "height": 0.05,
        "post_radius": 0.0,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (198, 36, 36),
        "marker_roughness": 0.50,
    },
    "timber_truss": {
        "edge_rgb": (168, 132, 86),
        "edge_pbr": ("Planks012", "Wood048"),
        "width": 0.22,
        "height": 0.18,
        "post_radius": 0.15,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (196, 30, 30),
        "marker_roughness": 0.48,
    },
    "rope_triangle": {
        "edge_rgb": (196, 172, 128),
        "edge_pbr": None,
        "width": 0.11,
        "height": 0.10,
        "post_radius": 0.10,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (190, 30, 32),
        "marker_roughness": 0.62,
    },
    "steel_frame": {
        "edge_rgb": (128, 134, 142),
        "edge_pbr": ("Metal032",),
        "width": 0.16,
        "height": 0.13,
        "post_radius": 0.11,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (192, 26, 28),
        "marker_roughness": 0.40,
    },
    "hedge_triangle": {
        "edge_rgb": (58, 92, 52),
        "edge_pbr": ("Grass004", "Grass001"),
        # Deliberately the shortest hedge that still reads as one.  At 0.34 x 0.42 -- twice
        # the bulk of any other variant -- it occluded the marker ring on 2 of 5 samples
        # and split it into arcs in the evaluator's mask; see MARKER_CLEARANCE_FRACTION.
        "width": 0.26,
        "height": 0.24,
        "post_radius": 0.0,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (200, 32, 32),
        "marker_roughness": 0.58,
    },
    "tape_triangle": {
        "edge_rgb": (232, 232, 228),
        "edge_pbr": None,
        "width": 0.10,
        "height": 0.006,
        "post_radius": 0.0,
        "fill_rgb": None,
        "fill_pbr": None,
        "marker_rgb": (194, 28, 30),
        "marker_roughness": 0.42,
    },
}


def build_outline_family(
    family: str,
    points: Sequence[Sequence[float]],
    marker_centre: Sequence[float],
    variant: str,
    texture: Path,
    frame_count: int,
    verification: dict[str, Any],
) -> RenderState:
    """Stage a polygon outline on a natural ground and drop a marker ring on the answer.

    Shared by G-167 and G-218, which differ only in how the outline and the marked point
    are derived from metadata.  Both are static scenes: in the abstract GT only 0.16% and
    0.23% of pixels ever change, and all of that is the marker appearing.  So the scene is
    built once and the only animation is the ring arriving.

    Args:
        family: VBVR family id.
        points: World-space outline vertices, in order.
        marker_centre: World-space (x, y) the ring must be centred on.
        variant: Variant id.
        texture: Fallback base-colour image.
        frame_count: Number of frames in the clip.
        verification: Family-specific verification facts to record.

    Returns:
        The render state.
    """
    staging = OUTLINE_STAGING[variant]
    add_ground(variant, texture)
    setup_camera_and_lights(variant=variant, ortho_scale=11.2)

    if staging["fill_pbr"] or staging["fill_rgb"]:
        fill_material = None
        if staging["fill_pbr"]:
            # Tint matters more than it looks: Ground037 unmodified is an olive-green
            # albedo that reads as mown grass, not the soil a raised bed is full of.
            fill_material = pbr_or(
                staging["fill_pbr"], "outline_fill", scale=6.0, tint=staging["fill_rgb"]
            )
        if fill_material is None:
            fill_material = mat_principled("outline_fill", staging["fill_rgb"], roughness=0.82)
        add_polygon_fill("outline_fill", points, 0.004, fill_material)

    edge_material = None
    if staging["edge_pbr"]:
        edge_material = pbr_or(
            staging["edge_pbr"], "outline_edge", scale=4.0, tint=staging["edge_rgb"]
        )
    if edge_material is None:
        edge_material = mat_principled("outline_edge", staging["edge_rgb"], roughness=0.74)

    add_outline_border(
        "outline",
        points,
        edge_material,
        width=staging["width"],
        height=staging["height"],
        post_material=edge_material,
        post_radius=staging["post_radius"],
    )

    marker_radius = MARKER_RADIUS_PIXELS / IMAGE_SIZE * WORLD_SIZE
    # A thin ring does not survive h264.  At 0.17 the band is ~6px, and yuv420p chroma
    # subsampling drops enough of it that the LOOP IS SEVERED -- the red pixel count barely
    # moves (1005 vs 977) but the external contour area collapses from the whole disc
    # (4059) to slivers (340/270), and the evaluator reads contour area.  Measured on the
    # encoded clip, which is what EvalKit actually scores; an uncompressed still cannot see
    # this failure and wrongly passed it.  Fattening the tube costs nothing: add_marker_ring
    # takes (marker_radius - thickness) as its major radius, so the OUTER radius the
    # evaluator measures against its 30-55px window is unchanged.
    thickness = marker_radius * 0.30
    # Clearance above the edging, not a token 0.02.  The camera is PERSPECTIVE, so a point
    # 200px off-centre is viewed ~20 degrees off nadir and tall edging occludes anything
    # sitting just above it -- which broke the ring into arcs on hedge_triangle 01 and 02.
    # The ring still looked closed to the eye; only the evaluator's mask showed the gap,
    # because a broken ring's external contour area collapses from the full disc (~4050)
    # to a sliver (~300).  Scaling the clearance with the edging height fixes the whole
    # table at once rather than special-casing the variant that happened to fail.
    rest_z = staging["height"] * (1.0 + MARKER_CLEARANCE_FRACTION) + thickness + 0.02
    ring = add_marker_ring(
        "answer_marker",
        marker_centre,
        marker_radius - thickness,
        mat_principled(
            "answer_marker_material",
            staging["marker_rgb"],
            roughness=staging["marker_roughness"],
        ),
        z=rest_z,
        thickness=thickness,
    )

    # The abstract holds the unmarked scene, then the answer appears.  Reproducing that
    # beat matters for a video benchmark: a marker present from frame 0 would let a model
    # score by copying its first frame forward instead of solving anything.
    hold = max(2, int(round(frame_count * 0.30)))
    drop = max(2, int(round(frame_count * 0.22)))
    drop_from = rest_z + 2.6

    def dynamic(frame: int) -> None:
        if frame < hold:
            ring.hide_render = True
            ring.location = (marker_centre[0], marker_centre[1], drop_from)
            return
        ring.hide_render = False
        progress = min(1.0, (frame - hold) / max(drop - 1, 1))
        # Ease-out with a small settle, so the ring reads as placed rather than teleported.
        eased = 1.0 - (1.0 - progress) ** 3
        overshoot = math.sin(progress * math.pi) * 0.06 * (1.0 - progress)
        ring.location = (
            marker_centre[0],
            marker_centre[1],
            rest_z + (drop_from - rest_z) * (1.0 - eased) + overshoot,
        )

    return RenderState(
        family,
        variant,
        frame_count,
        dynamic,
        verification,
        # What an evaluator must sample: the ring's centre is the answer, and the outline
        # vertices let an adapted detector rebuild the shape without re-deriving the
        # abstract-to-render projection by hand.
        key_points={
            "answer_marker_center": (marker_centre[0], marker_centre[1], rest_z),
            **{
                f"vertex_{index}": (float(p[0]), float(p[1]), staging["height"])
                for index, p in enumerate(points)
            },
        },
        notes={
            "static_scene": True,
            "answer_is_annotation": True,
            "marker_radius_world": round(marker_radius, 5),
        },
    )


def build_g167(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    """Stage G-167: mark the midpoint of a polygon's longest side."""
    points = polygon_points(parameters)
    marker = longest_edge_midpoint(parameters)
    lengths = [
        math.dist((float(edge[0][0]), float(edge[0][1])), (float(edge[1][0]), float(edge[1][1])))
        for edge in parameters["edges"]
    ]
    stored = int(parameters["longest_side_index"])
    return build_outline_family(
        "G-167",
        points,
        marker,
        variant,
        texture,
        frame_count,
        {
            "edge_lengths_pixels": [round(v, 3) for v in lengths],
            "stored_longest_side_index": stored,
            "recomputed_longest_side_index": int(max(range(len(lengths)), key=lengths.__getitem__)),
            # The stored index is what the marker uses; agreement is a check on the source
            # data, not a condition for rendering.
            "longest_side_index_agrees": stored
            == int(max(range(len(lengths)), key=lengths.__getitem__)),
            "edge_count": len(lengths),
        },
    )


def build_g218(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    """Stage G-218: mark the largest (obtuse) angle of a triangle."""
    points = [px_to_world(v) for v in parameters["vertices"]]
    stored = int(parameters["largest_angle_idx"])
    angles = [float(a) for a in parameters["angles"]]
    marker = points[stored]
    return build_outline_family(
        "G-218",
        points,
        marker,
        variant,
        texture,
        frame_count,
        {
            "angles_degrees": [round(a, 4) for a in angles],
            "stored_largest_angle_index": stored,
            "recomputed_largest_angle_index": int(max(range(len(angles)), key=angles.__getitem__)),
            "largest_angle_index_agrees": stored
            == int(max(range(len(angles)), key=angles.__getitem__)),
            "largest_angle_is_obtuse": angles[stored] > 90.0,
            "angle_sum_degrees": round(sum(angles), 4),
        },
    )


# O-65's stock evaluator finds its subjects with `cv2.inRange(hsv, [0,30,30], [180,255,255])`
# -- anything at all saturated -- and then takes external contours above 300px.  On a
# natural ground that is a catastrophe rather than a degradation: an oak workbench is well
# above S=30 everywhere, so the whole frame becomes one contour and every animal
# disappears.  Every O-65 variant therefore stages on a genuinely desaturated surface
# (snow, glazed white, grey felt, paper, concrete), which keeps the stock detector viable
# and leaves the adapted natural-domain detector a strictly easier job.  This is the
# hardcoded-colour trap the project already knows about, met head-on rather than papered
# over: the constraint drove the variant list, it was not discovered afterwards.
ANIMAL_KINDS: dict[str, dict[str, Any]] = {
    #        ear style   ear scale  ear lift  ear spread  muzzle  snout scale
    "cat": {"ears": "pointed", "ear_scale": 0.52, "spread": 0.62, "muzzle": 0.30},
    "fox": {"ears": "pointed", "ear_scale": 0.66, "spread": 0.60, "muzzle": 0.38},
    "rabbit": {"ears": "tall", "ear_scale": 0.95, "spread": 0.34, "muzzle": 0.26},
    "dog": {"ears": "floppy", "ear_scale": 0.54, "spread": 0.86, "muzzle": 0.42},
    "panda": {"ears": "round", "ear_scale": 0.40, "spread": 0.80, "muzzle": 0.28},
    "bear": {"ears": "round", "ear_scale": 0.46, "spread": 0.84, "muzzle": 0.36},
    "pig": {"ears": "pointed", "ear_scale": 0.42, "spread": 0.66, "muzzle": 0.48},
    "frog": {"ears": "bulge", "ear_scale": 0.42, "spread": 0.52, "muzzle": 0.34},
}

# Figure roughness and baseline tone per O-65 variant.  There is deliberately no albedo
# entry here: a figure's base colour always comes from the metadata RGB, because the colour
# is part of the item's identity and both the evaluator's detector and its fidelity term
# read it.
ANIMAL_STAGING: dict[str, dict[str, Any]] = {
    "snow_field": {
        "roughness": 0.68,
        "baseline_rgb": (150, 158, 168),
    },
    "ceramic_tray": {"roughness": 0.22, "baseline_rgb": (176, 178, 182)},
    "grey_felt": {
        "roughness": 0.92,
        "baseline_rgb": (120, 122, 128),
    },
    "paper_sheet": {
        "roughness": 0.80,
        "baseline_rgb": (158, 156, 150),
    },
    "concrete_floor": {
        "roughness": 0.44,
        "baseline_rgb": (132, 134, 138),
    },
    "terrazzo_tray": {"roughness": 0.30, "baseline_rgb": (146, 146, 150)},
    "steel_bench": {
        "roughness": 0.36,
        "baseline_rgb": (140, 144, 150),
    },
    "ice_sheet": {"roughness": 0.58, "baseline_rgb": (152, 164, 176)},
}


def make_animal_figure(
    name: str,
    kind: str,
    radius: float,
    colour: Sequence[float],
    variant: str,
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Build one animal figure as a physical object, parented to an empty.

    The abstract draws a stylised face; this stages the same face as a carved figure lying
    on a surface, so the silhouette a top-down camera sees still carries the species and
    the size.  Everything is parented to an empty so the animation moves one transform.

    Args:
        name: Base object name.
        kind: Animal type from the metadata.
        radius: World-space head radius.
        colour: Metadata RGB, which IS the item's identity and is never restyled.
        variant: Variant id, selecting the figure's surface character.

    Returns:
        The parent empty and every mesh created under it.
    """
    spec = ANIMAL_KINDS.get(kind, ANIMAL_KINDS["cat"])
    staging = ANIMAL_STAGING[variant]

    # The body albedo is the metadata RGB and nothing else.  Routing it through a scanned
    # set as a tint was measured wrong: `tint` MULTIPLIES the scanned albedo and Rubber004
    # is near-black, so an orange fox rendered as a black blob -- the very colour the
    # evaluator reads to tell the animals apart was destroyed by the material choice.  The
    # variant contributes surface character through roughness only, as O-17 does for its
    # pigments.
    body_material = mat_principled(f"{name}_body", colour, roughness=staging["roughness"])

    # Ears and muzzle are tonal variations of the same albedo rather than new hues: the
    # metadata gives one colour per animal, and inventing a second would put a colour in
    # the frame that the source item does not have.
    darker = [max(0.0, float(c) * 0.72) for c in colour[:3]]
    lighter = [min(255.0, float(c) * 0.35 + 255.0 * 0.65) for c in colour[:3]]
    ear_material = mat_principled(f"{name}_ear", darker, roughness=staging["roughness"])
    muzzle_material = mat_principled(f"{name}_muzzle", lighter, roughness=staging["roughness"])
    eye_material = mat_principled(f"{name}_eye", (34, 32, 34), roughness=0.28)

    bpy.ops.object.empty_add(location=(0.0, 0.0, 0.0))
    root = bpy.context.object
    root.name = name

    pieces: list[bpy.types.Object] = []
    thickness = radius * 0.62
    head = add_sphere(
        f"{name}_head", (0.0, 0.0, thickness * 0.5), radius, body_material, scale=(1.0, 1.0, 0.62)
    )
    pieces.append(head)

    ear_scale = spec["ear_scale"] * radius
    spread = spec["spread"] * radius
    for side, sign in (("l", -1.0), ("r", 1.0)):
        ex, ey = sign * spread, radius * 0.62
        if spec["ears"] == "pointed":
            bpy.ops.mesh.primitive_cone_add(
                vertices=24,
                radius1=ear_scale * 0.62,
                radius2=0.0,
                depth=ear_scale * 1.5,
                location=(ex, ey, thickness * 0.5),
            )
            ear = bpy.context.object
            ear.rotation_euler = (math.radians(90.0), 0.0, 0.0)
            ear.name = f"{name}_ear_{side}"
            assign_material(ear, ear_material)
        elif spec["ears"] == "tall":
            ear = add_sphere(
                f"{name}_ear_{side}",
                (ex, ey + ear_scale * 0.6, thickness * 0.45),
                ear_scale * 0.46,
                ear_material,
                scale=(0.62, 2.1, 0.5),
            )
        elif spec["ears"] == "floppy":
            ear = add_sphere(
                f"{name}_ear_{side}",
                (ex, ey * 0.1, thickness * 0.34),
                ear_scale * 0.86,
                ear_material,
                scale=(0.72, 1.15, 0.34),
            )
        else:  # "round" and frog's "bulge" differ only in where they sit.
            lift = thickness * (0.86 if spec["ears"] == "bulge" else 0.5)
            ear = add_sphere(
                f"{name}_ear_{side}",
                (ex, ey * (0.35 if spec["ears"] == "bulge" else 1.0), lift),
                ear_scale * 0.78,
                ear_material if spec["ears"] == "round" else body_material,
                scale=(1.0, 1.0, 0.7),
            )
        pieces.append(ear)

    muzzle = add_sphere(
        f"{name}_muzzle",
        (0.0, -radius * 0.34, thickness * 0.56),
        radius * spec["muzzle"],
        muzzle_material,
        scale=(1.25, 1.0, 0.42),
    )
    pieces.append(muzzle)

    for side, sign in (("l", -1.0), ("r", 1.0)):
        pieces.append(
            add_sphere(
                f"{name}_eye_{side}",
                (sign * radius * 0.34, radius * 0.10, thickness * 0.60),
                radius * 0.15,
                eye_material,
                scale=(1.0, 1.0, 0.55),
            )
        )

    for piece in pieces:
        piece.parent = root
    return root, pieces


def build_o65(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    """Stage O-65: sort animal figures by size onto the baseline.

    Unlike the two annotation families, the answer here is a physical rearrangement, so
    the clip carries real motion (7.9% of pixels move in the abstract GT).  Positions come
    straight from the metadata's `target_center`, never from re-deriving the sort.

    Args:
        parameters: O-65 metadata parameters.
        variant: Variant id.
        texture: Fallback base-colour image.
        frame_count: Number of frames in the clip.

    Returns:
        The render state.
    """
    add_ground(variant, texture)
    setup_camera_and_lights(variant=variant, ortho_scale=11.2)
    staging = ANIMAL_STAGING[variant]

    objects = parameters["objects"]
    figures = []
    for index, spec in enumerate(objects):
        radius = float(spec["size"]) / IMAGE_SIZE * WORLD_SIZE
        root, _ = make_animal_figure(
            f"animal_{index}", str(spec["type"]), radius, spec["color"], variant
        )
        figures.append(
            {
                "root": root,
                "start": px_to_world(spec["initial_center"]),
                "end": px_to_world(spec["target_center"]),
                "radius": radius,
                "size": float(spec["size"]),
                "type": str(spec["type"]),
            }
        )

    # The baseline is in the source frame and the prompt names it ("align them ... at the
    # bottom baseline"), so it has to be staged, not implied.  A shallow rail rather than a
    # drawn line: a painted line on a natural surface is a diagram annotation, and the
    # point of the transfer is to remove those.
    baseline_y = min(f["end"][1] for f in figures) - max(f["radius"] for f in figures) * 1.05
    add_box(
        "baseline_rail",
        (0.0, baseline_y, 0.012),
        (WORLD_SIZE * 1.6, 0.10, 0.024),
        mat_principled("baseline_rail_material", staging["baseline_rgb"], roughness=0.62),
        bevel=0.008,
    )

    hold = max(2, int(round(frame_count * 0.15)))
    settle = max(2, int(round(frame_count * 0.12)))
    travel = max(2, frame_count - hold - settle)

    def dynamic(frame: int) -> None:
        if frame < hold:
            progress = 0.0
        elif frame < hold + travel:
            progress = (frame - hold) / max(travel - 1, 1)
        else:
            progress = 1.0
        eased = progress * progress * (3.0 - 2.0 * progress)
        for figure in figures:
            start, end = figure["start"], figure["end"]
            # A small lift over the middle of the move: figures being sorted on a surface
            # are picked up and set down, and sliding them through each other looks wrong
            # where paths cross -- which they do, because sorting permutes the order.
            lift = math.sin(min(1.0, max(0.0, eased)) * math.pi) * figure["radius"] * 0.55
            figure["root"].location = (
                start[0] + (end[0] - start[0]) * eased,
                start[1] + (end[1] - start[1]) * eased,
                lift,
            )

    order = sorted(range(len(objects)), key=lambda i: figures[i]["end"][0])
    sizes_left_to_right = [figures[i]["size"] for i in order]
    ascending = all(b >= a for a, b in zip(sizes_left_to_right, sizes_left_to_right[1:]))
    descending = all(b <= a for a, b in zip(sizes_left_to_right, sizes_left_to_right[1:]))
    stated = str(parameters.get("sort_order", ""))
    return RenderState(
        "O-65",
        variant,
        frame_count,
        dynamic,
        {
            "animal_count": len(objects),
            "stated_sort_order": stated,
            "sizes_left_to_right": sizes_left_to_right,
            "target_order_ascending": ascending,
            "target_order_descending": descending,
            # The generator's own word for the order and the geometry of its targets must
            # agree, or the item is internally inconsistent and must not ship.
            "sort_order_matches_targets": (ascending if stated == "ascending" else descending),
            "baseline_y_world": round(baseline_y, 5),
        },
        key_points={
            f"animal_{index}_final": (
                figures[index]["end"][0],
                figures[index]["end"][1],
                figures[index]["radius"] * 0.31,
            )
            for index in range(len(figures))
        },
        notes={
            "answer_is_arrangement": True,
            "desaturated_ground": True,
            "animal_types": [f["type"] for f in figures],
        },
    )


# ---------------------------------------------------------------------------
# Recovered-state families (G-161, G-168, G-169, G-217, G-147).
#
# These five have no generator and no shipped metadata; their latent state is recovered
# from the abstract frames by scripts/themes/recover_bench_state.py and verified by
# recomputing the answer and comparing it to the marker the generator itself drew (max
# 1.60px over four families; G-147 is identity-checked because a triangle's centroid is not
# its ring's centre).  All five are Out-of-Domain bench families.
#
# They share one shape: flat objects arranged on a ground, plus a red annotation ring on
# the answer.  So they share one builder, and a family contributes only its object
# vocabulary and which object gets marked.
#
# **Colour is deliberately NOT carried over.**  The abstract fills each object with a random
# hue, but none of these five answers depend on colour -- they turn on size, aspect ratio,
# position, crossing geometry or shape.  A natural staging that invented a matching hue for
# a paving slab would be importing a cue the task does not use; the objects take a natural
# material instead.  The one hard constraint is that no material may be red, because the
# evaluator finds the answer by taking the largest red contour.
# ---------------------------------------------------------------------------

# Height above the ground for the flat objects, per staging, and the marker's colour.
RECOVERED_STAGING: dict[str, dict[str, Any]] = {
    # G-161 -- three objects differing in size.
    "stepping_stones": {
        "object_pbr": ("Gravel022", "Concrete033"),
        "object_rgb": (156, 152, 144),
        "thickness": 0.16,
        "roughness": 0.86,
        "marker_rgb": (198, 32, 30),
    },
    "dinner_plates": {
        "object_pbr": ("Marble012",),
        "object_rgb": (238, 236, 230),
        "thickness": 0.08,
        "roughness": 0.24,
        "marker_rgb": (196, 28, 30),
    },
    "timber_rounds": {
        "object_pbr": ("Wood062", "Wood048"),
        "object_rgb": (168, 132, 88),
        "thickness": 0.22,
        "roughness": 0.72,
        "marker_rgb": (192, 30, 32),
    },
    # G-168 -- rectangles of varying aspect ratio.
    "packing_crates": {
        "object_pbr": ("Wood048", "Planks012"),
        "object_rgb": (162, 128, 86),
        "thickness": 0.26,
        "roughness": 0.74,
        "marker_rgb": (196, 30, 30),
    },
    "paving_slabs": {
        "object_pbr": ("PavingStones037", "Concrete034"),
        "object_rgb": (172, 170, 164),
        "thickness": 0.10,
        "roughness": 0.88,
        "marker_rgb": (190, 28, 30),
    },
    "garden_frames": {
        "object_pbr": ("Planks012", "Wood048"),
        "object_rgb": (126, 96, 64),
        "thickness": 0.18,
        "roughness": 0.80,
        "marker_rgb": (198, 34, 32),
    },
    # G-169 -- two crossing linear elements.
    "timber_battens": {
        "object_pbr": ("Planks012", "Wood048"),
        "object_rgb": (176, 142, 96),
        "thickness": 0.14,
        "roughness": 0.70,
        "marker_rgb": (196, 30, 30),
    },
    "mooring_ropes": {
        "object_pbr": ("Fabric034",),
        "object_rgb": (206, 186, 146),
        "thickness": 0.13,
        "roughness": 0.92,
        "marker_rgb": (192, 28, 32),
    },
    "scaffold_poles": {
        "object_pbr": ("Metal032",),
        "object_rgb": (168, 172, 178),
        "thickness": 0.13,
        "roughness": 0.36,
        "marker_rgb": (198, 30, 28),
    },
    # G-217 -- a line of identical objects, one of which is central.
    "cobble_line": {
        "object_pbr": ("Gravel022", "Concrete033"),
        "object_rgb": (96, 94, 92),
        "thickness": 0.14,
        "roughness": 0.88,
        "marker_rgb": (200, 32, 30),
    },
    "bollard_row": {
        "object_pbr": ("Metal032",),
        "object_rgb": (74, 78, 84),
        "thickness": 0.30,
        "roughness": 0.42,
        "marker_rgb": (196, 28, 30),
    },
    "seed_pots": {
        "object_pbr": ("Ground037",),
        "object_rgb": (140, 96, 70),
        "thickness": 0.20,
        "roughness": 0.84,
        "marker_rgb": (196, 30, 30),
    },
    # G-147 -- a uniform set with one odd member.
    "egg_tray": {
        "object_pbr": ("Paper001",),
        "object_rgb": (232, 222, 202),
        "thickness": 0.16,
        "roughness": 0.78,
        "marker_rgb": (196, 30, 30),
    },
    "bottle_caps": {
        "object_pbr": ("Metal046A", "Metal032"),
        "object_rgb": (176, 178, 182),
        "thickness": 0.07,
        "roughness": 0.34,
        "marker_rgb": (194, 28, 30),
    },
    "floor_tiles": {
        "object_pbr": ("Tiles101", "Tiles074"),
        "object_rgb": (198, 194, 186),
        "thickness": 0.09,
        "roughness": 0.42,
        "marker_rgb": (198, 30, 32),
    },
}

# Every marker here is red, because that is the key the evaluators use.  A non-red control
# was considered and dropped: a blue ring under a red-keyed detector simply is not found,
# which restates the detector's definition rather than testing anything.
NON_RED_MARKER_VARIANTS: set[str] = set()


def recovered_px_to_world(point: Sequence[float], image_size: float) -> tuple[float, float]:
    """Map a recovered pixel coordinate into world space.

    The recovered families are not all rendered at 1024: G-168 and G-169 ship at 512, so
    the module-level IMAGE_SIZE cannot be assumed.  Each sample records the size its state
    was recovered at and it is applied here.

    Args:
        point: (x, y) in the abstract frame's pixels.
        image_size: Width of the frame the state was recovered from.

    Returns:
        World-space (x, y).
    """
    return (
        (float(point[0]) / image_size - 0.5) * WORLD_SIZE,
        (0.5 - float(point[1]) / image_size) * WORLD_SIZE,
    )


def add_recovered_object(
    name: str,
    spec: dict[str, Any],
    image_size: float,
    material: bpy.types.Material,
    thickness: float,
) -> bpy.types.Object:
    """Stage one recovered object as a flat solid of the right footprint.

    Args:
        name: Object name.
        spec: A recovered object record.
        image_size: Frame width the state was recovered at.
        material: Material to assign.
        thickness: Height of the solid.

    Returns:
        The created object.
    """
    scale = WORLD_SIZE / image_size
    centre = recovered_px_to_world(spec["center"], image_size)
    width = float(spec.get("width", 0.0)) * scale
    height = float(spec.get("height", 0.0)) * scale
    kind = str(spec.get("kind", "circle"))

    if kind == "circle":
        return add_cylinder(
            name, (*centre, thickness / 2), max(width, height) / 2, thickness, material
        )
    if kind == "triangle":
        # A 3-sided cylinder IS a triangular prism, and its circumradius is 2/3 of the
        # triangle's height -- matching the drawn footprint rather than the bounding box.
        obj = add_cylinder(
            name,
            (*centre, thickness / 2),
            max(width, height) * 0.62,
            thickness,
            material,
            vertices=3,
        )
        obj.rotation_euler = (0.0, 0.0, math.radians(-90.0))
        return obj
    if kind == "polygon":
        return add_cylinder(
            name, (*centre, thickness / 2), max(width, height) / 2, thickness, material, vertices=6
        )
    return add_box(name, (*centre, thickness / 2), (width, height, thickness), material, bevel=0.02)


def build_recovered_family(
    family: str,
    parameters: dict[str, Any],
    variant: str,
    texture: Path,
    frame_count: int,
    verification: dict[str, Any],
) -> RenderState:
    """Stage a recovered-state family: objects on a ground, then the answer marker.

    Args:
        family: VBVR family id.
        parameters: Recovered parameters.
        variant: Variant id.
        texture: Fallback base-colour image.
        frame_count: Number of frames in the clip.
        verification: Family-specific facts to record.

    Returns:
        The render state.
    """
    staging = RECOVERED_STAGING[variant]
    image_size = float(parameters.get("image_size", IMAGE_SIZE))
    add_ground(variant, texture)
    setup_camera_and_lights(variant=variant, ortho_scale=11.2)

    material = None
    if staging["object_pbr"]:
        material = pbr_or(
            staging["object_pbr"], "recovered_object", scale=5.0, tint=staging["object_rgb"]
        )
    if material is None:
        material = mat_principled(
            "recovered_object", staging["object_rgb"], roughness=staging["roughness"]
        )

    objects = parameters["objects"]
    thickness = float(staging["thickness"])
    scale = WORLD_SIZE / image_size
    for index, spec in enumerate(objects):
        if spec.get("kind") == "segment":
            start = recovered_px_to_world(spec["start"], image_size)
            end = recovered_px_to_world(spec["end"], image_size)
            delta = (end[0] - start[0], end[1] - start[1])
            length = math.hypot(*delta)
            beam = add_box(
                f"object_{index}",
                ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2, thickness / 2),
                (length, thickness * 1.15, thickness),
                material,
                bevel=0.02,
            )
            beam.rotation_euler = (0.0, 0.0, math.atan2(delta[1], delta[0]))
        else:
            add_recovered_object(f"object_{index}", spec, image_size, material, thickness)

    marker_centre = recovered_px_to_world(parameters["answer_point"], image_size)
    marker_radius = float(parameters["marker_radius"]) * scale
    # Thickness is an absolute floor, not a fraction of the radius.  These families size the
    # ring to whatever it encircles, so a fixed 0.30 fraction -- correct for G-167/G-218's
    # constant 40px marker -- turned a large marker into a doughnut that hid the object it
    # was pointing at.  The floor is what survives h264 (~10 render px at 1024, which is
    # 0.11 world units at this framing); above that the ring stays thin and readable.
    tube = max(MARKER_TUBE_FLOOR_WORLD, marker_radius * 0.14)
    rest_z = thickness * (1.0 + MARKER_CLEARANCE_FRACTION) + tube + 0.02
    ring = add_marker_ring(
        "answer_marker",
        marker_centre,
        max(marker_radius - tube, tube * 1.2),
        mat_principled("answer_marker_material", staging["marker_rgb"], roughness=0.52),
        z=rest_z,
        thickness=tube,
    )

    hold = max(2, int(round(frame_count * 0.30)))
    drop = max(2, int(round(frame_count * 0.22)))
    drop_from = rest_z + 2.6

    def dynamic(frame: int) -> None:
        if frame < hold:
            ring.hide_render = True
            ring.location = (marker_centre[0], marker_centre[1], drop_from)
            return
        ring.hide_render = False
        progress = min(1.0, (frame - hold) / max(drop - 1, 1))
        eased = 1.0 - (1.0 - progress) ** 3
        ring.location = (
            marker_centre[0],
            marker_centre[1],
            rest_z + (drop_from - rest_z) * (1.0 - eased),
        )

    key_points = {"answer_marker_center": (marker_centre[0], marker_centre[1], rest_z)}
    for index, spec in enumerate(objects):
        if spec.get("kind") == "segment":
            continue
        centre = recovered_px_to_world(spec["center"], image_size)
        key_points[f"object_{index}"] = (centre[0], centre[1], thickness)

    return RenderState(
        family,
        variant,
        frame_count,
        dynamic,
        {
            **verification,
            "recovered_state": True,
            "recovery_error_pixels": parameters.get("recovery_error_pixels"),
            "object_count": len(objects),
            "image_size": image_size,
        },
        key_points=key_points,
        notes={
            "static_scene": True,
            "answer_is_annotation": True,
            "marker_is_red": variant not in NON_RED_MARKER_VARIANTS,
            "colour_not_carried_over": True,
        },
    )


def build_g161(parameters, variant: str, texture: Path, frame_count: int) -> RenderState:
    """G-161: mark the second largest of three objects."""
    return build_recovered_family(
        "G-161",
        parameters,
        variant,
        texture,
        frame_count,
        {"answer_index": parameters.get("answer_index"), "areas": parameters.get("areas")},
    )


def build_g168(parameters, variant: str, texture: Path, frame_count: int) -> RenderState:
    """G-168: mark the rectangle nearest to square."""
    return build_recovered_family(
        "G-168",
        parameters,
        variant,
        texture,
        frame_count,
        {
            "answer_index": parameters.get("answer_index"),
            "aspect_ratios": parameters.get("aspect_ratios"),
        },
    )


def build_g169(parameters, variant: str, texture: Path, frame_count: int) -> RenderState:
    """G-169: mark where two segments cross."""
    return build_recovered_family(
        "G-169",
        parameters,
        variant,
        texture,
        frame_count,
        {"answer_point_pixels": parameters.get("answer_point")},
    )


def build_g217(parameters, variant: str, texture: Path, frame_count: int) -> RenderState:
    """G-217: mark the central member of a line of objects."""
    return build_recovered_family(
        "G-217",
        parameters,
        variant,
        texture,
        frame_count,
        {"answer_index": parameters.get("answer_index"), "dot_count": parameters.get("dot_count")},
    )


def build_g147(parameters, variant: str, texture: Path, frame_count: int) -> RenderState:
    """G-147: mark the odd one out in a uniform set."""
    return build_recovered_family(
        "G-147",
        parameters,
        variant,
        texture,
        frame_count,
        {"answer_index": parameters.get("answer_index"), "kinds": parameters.get("kinds")},
    )


# ---------------------------------------------------------------------------
# O-24 -- domino chain gap analysis.  The first family here whose answer is a physical
# OUTCOME rather than a drawn annotation, and the first seen from the side rather than
# from above.
#
# The chain propagates while a domino can reach its neighbour and stops at the first gap
# wider than the domino's height.  Which dominoes fall is therefore fixed by the recovered
# geometry, and the renderer must not "animate until it looks right" -- the resting angles
# are SOLVED so that a leaning domino touches the next without intersecting it.
# ---------------------------------------------------------------------------

# A domino that lands on the floor rather than on a neighbour ends flat.  Not 90: real
# dominoes come to rest slightly past their own thickness, and 86 is what the existing
# physical-transfer smoke settled on and gated at.
FLAT_REST_DEGREES = 86.0

# Side-view framing.  These families are photographed level with the table, so the camera
# is near-horizontal rather than the nadir view every other family uses.
DOMINO_CAMERA_TILT_DEGREES = 76.0


DOMINO_STAGING: dict[str, dict[str, Any]] = {
    "wooden_dominoes": {
        "body_pbr": ("Marble012",),
        "body_rgb": (238, 230, 212),
        "roughness": 0.42,
        "depth_ratio": 0.34,
    },
    "slate_tiles": {
        "body_pbr": ("Marble012",),
        "body_rgb": (118, 124, 134),
        "roughness": 0.62,
        "depth_ratio": 0.30,
    },
    "book_row": {
        "body_pbr": ("Paper001",),
        "body_rgb": (156, 108, 86),
        "roughness": 0.74,
        "depth_ratio": 0.62,
    },
    "brick_row": {
        "body_pbr": ("PavingStones037", "Concrete034"),
        "body_rgb": (166, 150, 134),
        "roughness": 0.86,
        "depth_ratio": 0.46,
    },
    # No PBR folder: moulded ABS has no scanned microrelief worth having, and every stone
    # or timber map in the library would put grain on a surface that has none.  The look is
    # carried by gloss, the stud pitch and the palette instead.
    "lego_bricks": {
        "body_pbr": (),
        "body_rgb": (196, 40, 28),
        "roughness": LEGO_ABS_ROUGHNESS,
        "depth_ratio": 0.52,
        # Studs on the TOP face rather than a side one.  A LEGO brick stood on its end
        # carries its studs sideways, but O-24's camera looks along -Y at the row's narrow
        # faces, so side studs would be hidden at frame 0 -- and frame 0 is what the model
        # is GIVEN.  Top studs read from the elevated camera while the brick stands, and
        # swing toward the viewer as it topples.
        "lego": {"pitch_ratio": 0.55, "baseplate": (108, 152, 96)},
    },
    # Builders stand clay tiles on edge along a batten while stripping or laying a roof, and
    # a knocked one takes the row with it. Thin, rigid, tall relative to its spacing.
    "roof_tiles": {
        "body_pbr": ("Bricks031", "PavingStones037"),
        "body_rgb": (168, 96, 62),
        "roughness": 0.82,
        "depth_ratio": 0.26,
    },
    # LPs stood in a crate. The sleeve is card, the record inside makes it rigid, and a
    # crate of records genuinely topples as a chain when the front one is pulled.
    "vinyl_records": {
        # No PBR map. Paper001 measures mean V 244.5 -- near-white -- and `tint` MULTIPLIES,
        # so (54, 56, 64) over it lands at linear 0.20, which the display transform lifts to
        # a mid grey. The render came out as pale blue-grey slabs on a wooden table. A record
        # sleeve is dark card; authoring it directly is both simpler and correct, and the
        # value has to be low in LINEAR terms because rgb() does no sRGB conversion.
        "body_pbr": (),
        "body_rgb": (18, 18, 24),
        "roughness": 0.66,
        "depth_ratio": 0.90,
        "spine": (196, 168, 96),
    },
    # Standing picture frames on a shelf: a real domino chain, and the one staging here
    # whose faces are reflective, which changes what the topple looks like rather than only
    # what it is made of.
    "photo_frames": {
        # Wood048, not Wood067. MEASURED: Wood067 is mean V 55.4 with 55.8% of its map below
        # V=60 and saturation 192 -- a dark, strongly-coloured wood that renders near-black,
        # and `tint` cannot lift it. CLAUDE.md documents this material by name and I reached
        # for it anyway. Wood048 measures mean V 175.9 with 0.0% dark.
        "body_pbr": ("Wood048", "Planks012"),
        "body_rgb": (152, 118, 82),
        "roughness": 0.38,
        "depth_ratio": 0.34,
    },
    # Wrapped bars stood on edge on a counter. Foil is specular and creased, which is a
    # different surface register from every other O-24 body.
    "chocolate_bars": {
        "body_pbr": (),
        "body_rgb": (96, 62, 40),
        "roughness": 0.30,
        "depth_ratio": 0.44,
    },
    "circuit_cards": {
        "body_pbr": (),
        "body_rgb": (18, 74, 48),
        "roughness": 0.38,
        "depth_ratio": 0.16,
        # A board is thin, and that thinness is the point: it topples like a card rather
        # than like a block, which is a visibly different dynamic from every other O-24
        # staging even though the solved rest angles are identical.
        "edge_connector": (196, 158, 88),
    },
}


def domino_outline(
    pivot_x: float, angle_degrees: float, width: float, height: float
) -> list[tuple[float, float]]:
    """Return one domino's four x-z corners at a given rest angle.

    Mirrors build_o24's construction exactly: the pivot empty sits at the body's leading
    bottom edge, the body hangs at local (-width/2, 0, height/2), and Blender's Y rotation
    maps (x, z) to (x cos t + z sin t, -x sin t + z cos t), which carries the top toward
    the next domino.

    Args:
        pivot_x: World x of the pivot.
        angle_degrees: Rotation from upright.
        width: Domino width along the chain.
        height: Domino height.

    Returns:
        Four (x, z) corners, counter-clockwise.
    """
    angle = math.radians(angle_degrees)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    return [
        (pivot_x + x * cos_a + z * sin_a, -x * sin_a + z * cos_a)
        for x, z in ((-width, 0.0), (0.0, 0.0), (0.0, height), (-width, height))
    ]


def convex_overlap_area(
    first: Sequence[tuple[float, float]], second: Sequence[tuple[float, float]]
) -> float:
    """Area shared by two convex polygons, by Sutherland-Hodgman clipping.

    Args:
        first: Convex polygon, counter-clockwise.
        second: Convex polygon, counter-clockwise.

    Returns:
        The overlap area, 0.0 when they do not overlap.
    """
    clipped = list(first)
    for edge_start, edge_end in zip(second, list(second[1:]) + [second[0]]):
        if not clipped:
            return 0.0
        source, clipped = clipped, []
        dx = edge_end[0] - edge_start[0]
        dy = edge_end[1] - edge_start[1]

        def side(point: tuple[float, float]) -> float:
            return dx * (point[1] - edge_start[1]) - dy * (point[0] - edge_start[0])

        for index, current in enumerate(source):
            previous = source[index - 1]
            side_current, side_previous = side(current), side(previous)
            if side_current >= 0:
                if side_previous < 0:
                    ratio = side_previous / (side_previous - side_current)
                    clipped.append(
                        (
                            previous[0] + ratio * (current[0] - previous[0]),
                            previous[1] + ratio * (current[1] - previous[1]),
                        )
                    )
                clipped.append(current)
            elif side_previous >= 0:
                ratio = side_previous / (side_previous - side_current)
                clipped.append(
                    (
                        previous[0] + ratio * (current[0] - previous[0]),
                        previous[1] + ratio * (current[1] - previous[1]),
                    )
                )
    if len(clipped) < 3:
        return 0.0
    total = 0.0
    for a, b in zip(clipped, clipped[1:] + clipped[:1]):
        total += a[0] * b[1] - b[0] * a[1]
    return abs(total) / 2.0


def largest_clear_angle(
    pivot_x: float,
    neighbour: Sequence[tuple[float, float]],
    ceiling_degrees: float,
    width: float,
    height: float,
    tolerance_degrees: float = 0.01,
) -> float:
    """Return the largest rest angle at or below `ceiling` that does not enter `neighbour`.

    Bisection on the measured overlap rather than another closed form.  There are TWO
    contact modes between consecutive dominoes -- this one's top-front corner against the
    neighbour's back face, and the neighbour's bottom-back corner (which lifts off the
    ground as it rotates) against this one's front face -- and which one binds depends on
    both angles.  Solving either analytically and calling it the answer is what produced
    the interpenetration; asking the polygons is correct for both, and for any contact mode
    a future staging introduces.

    Args:
        pivot_x: This domino's pivot x.
        neighbour: The next domino's outline, already placed.
        ceiling_degrees: The angle physics wants, before the neighbour is considered.
        width: Domino width.
        height: Domino height.
        tolerance_degrees: Bisection resolution.

    Returns:
        A rest angle in degrees, never above `ceiling_degrees`.
    """
    if convex_overlap_area(domino_outline(pivot_x, ceiling_degrees, width, height), neighbour) <= 0:
        return ceiling_degrees
    low, high = 0.0, ceiling_degrees
    while high - low > tolerance_degrees:
        middle = (low + high) / 2.0
        outline = domino_outline(pivot_x, middle, width, height)
        if convex_overlap_area(outline, neighbour) > 0:
            high = middle
        else:
            low = middle
    return low


def domino_rest_angles(
    gaps: Sequence[float], height: float, width: float, count: int
) -> list[float]:
    """Solve each fallen domino's resting angle, back to front.

    The last domino to fall meets the floor, so it is the only one whose angle is free.
    Every earlier one comes to rest ON its neighbour, at the angle where the two rectangles
    touch exactly::

        gap * cos(theta_next) + height * sin(theta_next - theta) - width = 0

    Solving backwards from the last faller propagates that constraint up the chain, which
    is what stops the cuboids from visibly intersecting -- the failure mode a hand-tuned
    tween falls into immediately.

    Args:
        gaps: Pivot spacing between consecutive dominoes, in world units.
        height: Domino height.
        width: Domino width.
        count: How many dominoes fall.

    Returns:
        Resting angle in degrees for every domino, 0 for the ones left standing.
    """
    angles = [0.0] * (len(gaps) + 1)
    if count <= 0:
        return angles

    # Pivot x for each domino, relative to the first: build_o24 places pivot i at the
    # running sum of the gaps, and only differences matter here.
    pivots = [0.0]
    for gap in gaps:
        pivots.append(pivots[-1] + gap)

    # The last faller lies flat -- unless a STANDING domino is in front of it, in which case
    # it comes to rest against that one.  This case was previously unhandled: the angle was
    # set to FLAT_REST_DEGREES unconditionally, and a flat domino reaches almost a full
    # height forward, so it drove straight through an upright neighbour.
    angles[count - 1] = FLAT_REST_DEGREES
    if count < len(angles):
        standing = domino_outline(pivots[count], 0.0, width, height)
        angles[count - 1] = largest_clear_angle(
            pivots[count - 1], standing, FLAT_REST_DEGREES, width, height
        )

    for index in range(count - 2, -1, -1):
        next_angle = math.radians(angles[index + 1])
        # The analytic touching angle, which is the RIGHT answer whenever the binding
        # contact is this domino's top-front corner on its neighbour's back face.
        argument = (width - gaps[index] * math.cos(next_angle)) / height
        argument = min(max(argument, -1.0), 1.0)
        analytic = math.degrees(next_angle - math.asin(argument))
        analytic = min(max(analytic, 0.0), FLAT_REST_DEGREES)
        # ...then clamped against the neighbour's actual polygon, because it is not always
        # the binding contact. MEASURED on real O-24 metadata before this clamp existed:
        # consecutive bodies overlapped by 4.6% of a domino's area, with each one's corner
        # inside the other -- solid objects sharing space.
        neighbour = domino_outline(pivots[index + 1], angles[index + 1], width, height)
        angles[index] = largest_clear_angle(pivots[index], neighbour, analytic, width, height)
    return angles


def build_o24(
    parameters: dict[str, Any], variant: str, texture: Path, frame_count: int
) -> RenderState:
    """Stage O-24: push the first domino and let the chain run to the gap.

    Args:
        parameters: Recovered parameters.
        variant: Variant id.
        texture: Fallback base-colour image.
        frame_count: Number of frames in the clip.

    Returns:
        The render state.
    """
    staging = DOMINO_STAGING[variant]
    objects = parameters["objects"]
    image_size = float(parameters.get("image_size", IMAGE_SIZE))
    scale = WORLD_SIZE / image_size

    add_ground(variant, texture, span=40.0, z=0.0)
    # The standard key rig is aimed for a nadir view, where it lights the tops of things.
    # Seen from the side that leaves every domino FACE in shadow and the table reading
    # black, so the key is raised and a camera-side fill is added -- which is also how a
    # table-top scene is actually lit in practice.
    setup_camera_and_lights(variant=variant, ortho_scale=11.2, key_scale=2.2)

    # Replace the nadir camera with a near-level one: a domino chain read from directly
    # above is a row of rectangles with no visible toppling at all.
    camera = bpy.context.scene.camera
    tilt = math.radians(DOMINO_CAMERA_TILT_DEGREES)
    height_world = float(np.median([float(o["height"]) for o in objects])) * scale
    width_world_est = float(np.median([float(o["width"]) for o in objects])) * scale

    # Frame on the ROW, not on WORLD_SIZE.  A domino is under a tenth of the world span, so
    # framing the world put the whole chain in 8% of the frame on an unlit table.  The span
    # is the row's own extent plus a margin, which keeps every sample filling the frame
    # even though they differ in domino count and spacing.
    xs = [(float(o["center"][0]) / image_size - 0.5) * WORLD_SIZE for o in objects]
    span = (max(xs) - min(xs)) + 8.0 * width_world_est
    span = max(span, height_world * 3.0)
    centre_world = (max(xs) + min(xs)) / 2.0
    distance = 13.0
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = span
    camera.location = (
        centre_world,
        -math.sin(tilt) * distance,
        math.cos(tilt) * distance + height_world * 0.30,
    )
    camera.rotation_euler = (tilt, 0.0, 0.0)

    bpy.ops.object.light_add(type="AREA", location=(centre_world, -6.4, 4.2))
    fill = bpy.context.object
    fill.name = "domino_front_fill"
    fill.data.energy = 900.0
    fill.data.size = 9.0
    fill.rotation_euler = (math.radians(56.0), 0.0, 0.0)

    lego = staging.get("lego")
    if lego is not None:
        # A baseplate, sized to the framing rather than to the world, is the single cue that
        # says LEGO before a viewer has read anything else in the frame -- and unlike the
        # bricks' own studs it is guaranteed to be in shot at frame 0.  It sits ON the
        # ground rather than replacing it, so nothing about the row's geometry moves.
        plate_material = lego_material("lego_baseplate", lego["baseplate"])
        plate_thickness = height_world * 0.10
        # ON the ground, not in it. Centred at -thickness/2 the plate spanned
        # -thickness..0, entirely at or below the ground plane, and the render showed
        # floating rows of studs with no plate under them.
        add_box(
            "lego_baseplate",
            (centre_world, 0.0, plate_thickness / 2),
            (span * 1.05, span * 0.62, plate_thickness),
            plate_material,
            bevel=0,
        )
        add_lego_studs(
            "baseplate",
            (centre_world, 0.0),
            plate_thickness,
            (span * 1.05, span * 0.62),
            plate_material,
            width_world_est * lego["pitch_ratio"] * 2.0,
            # Above the 558 the O-24 framing actually asks for, so the plate keeps the
            # bricks' pitch. 12-vertex cylinders are nothing for Cycles at this count.
            max_studs=700,
        )

    material = None
    if staging["body_pbr"]:
        material = pbr_or(staging["body_pbr"], "domino_body", scale=6.0, tint=staging["body_rgb"])
    if material is None:
        material = mat_principled(
            "domino_body", staging["body_rgb"], roughness=staging["roughness"]
        )

    width_world = width_world_est
    # Depth is the dimension the side view cannot show, so it comes from the staging rather
    # than the recovered state: a domino is thin, a book is not.
    depth_world = height_world * staging["depth_ratio"]
    pivots: list[bpy.types.Object] = []
    for index, spec in enumerate(objects):
        x_world = (float(spec["center"][0]) / image_size - 0.5) * WORLD_SIZE
        # The hinge is the body's leading bottom edge, so a positive Y rotation carries the
        # top toward the next domino -- the direction the push travels.
        bpy.ops.object.empty_add(location=(x_world + width_world / 2, 0.0, 0.0))
        pivot = bpy.context.object
        pivot.name = f"domino_{index}_pivot"
        pivot.rotation_mode = "XYZ"
        # One colour per brick, cycled rather than random: a LEGO run is built from whatever
        # is in the box, and a repeating sequence reads as exactly that while staying
        # deterministic across re-renders.  The colour is passed to add_box rather than
        # assigned afterwards because assign_material APPENDS a slot -- an assignment after
        # construction leaves the original material in slot 0 and renders that instead,
        # which is why the first render came out as eight identical red bricks wearing
        # correctly-coloured studs.
        body_material = material
        if lego is not None:
            body_material = lego_material(
                f"lego_brick_{index}", LEGO_COLOURS[index % len(LEGO_COLOURS)]
            )
        body = add_box(
            f"domino_{index}",
            (0.0, 0.0, 0.0),
            (width_world, depth_world, height_world),
            body_material,
            bevel=min(width_world, depth_world) * 0.06,
        )
        body.parent = pivot
        body.location = (-width_world / 2, 0.0, height_world / 2)
        if lego is not None:
            for stud in add_lego_studs(
                f"brick_{index}",
                (x_world, 0.0),
                height_world,
                (width_world, depth_world),
                body_material,
                width_world * lego["pitch_ratio"] * 2.0,
                max_studs=12,
            ):
                # Parent to the PIVOT, not the body, so a stud travels with its brick
                # through the topple instead of hanging in the air where the brick used to
                # stand.  Blender makes location parent-relative on assignment, so each
                # stud's own world position has to be re-expressed against the pivot
                # origin -- writing one shared offset here would stack every stud of a
                # brick at the same point.
                world_x, world_y, world_z = stud.location
                stud.parent = pivot
                stud.location = (
                    world_x - (x_world + width_world / 2),
                    world_y,
                    world_z,
                )
        elif staging.get("spine") is not None:
            # A printed spine. Without it a dark sleeve is just a dark rectangle: the stripe
            # is what makes a row of them read as records in a crate.
            spine = mat_principled(f"record_spine_{index}", staging["spine"], roughness=0.62)
            stripe = add_box(
                f"record_spine_{index}",
                (0.0, 0.0, 0.0),
                (width_world * 1.01, depth_world * 0.30, height_world * 0.16),
                spine,
                bevel=0,
            )
            stripe.parent = pivot
            stripe.location = (-width_world / 2, 0.0, height_world * 0.62)
        elif staging.get("edge_connector") is not None:
            # A green rectangle is a green rectangle.  The first render read as green
            # dominoes because the only board-specific feature was a gold band at the very
            # bottom edge, where the contact shadow hides it.  What identifies a board at
            # this size is the CONTRAST STRUCTURE on its face: a bright metallic stripe and
            # a couple of near-black packages, against the mask green.
            gold = mat_principled(
                f"card_fingers_{index}",
                staging["edge_connector"],
                roughness=0.24,
                metallic=0.9,
            )
            package = mat_principled(f"card_package_{index}", (24, 24, 28), roughness=0.46)
            face = -depth_world / 2 - 0.002
            extras = [
                # Edge connector, lifted clear of the contact shadow and given enough height
                # to survive at this scale.
                add_box(
                    f"card_fingers_{index}",
                    (0.0, 0.0, 0.0),
                    (width_world * 0.82, depth_world * 1.02, height_world * 0.055),
                    gold,
                    bevel=0,
                ),
            ]
            extras[0].location = (-width_world / 2, 0.0, height_world * 0.10)
            for slot, (height_fraction, width_fraction) in enumerate(
                ((0.42, 0.52), (0.66, 0.34), (0.84, 0.44))
            ):
                chip = add_box(
                    f"card_package_{index}_{slot}",
                    (0.0, 0.0, 0.0),
                    (width_world * width_fraction, 0.006, height_world * 0.075),
                    package,
                    bevel=0,
                )
                chip.location = (-width_world / 2, face, height_world * height_fraction)
                extras.append(chip)
            for extra in extras:
                extra.parent = pivot
        pivots.append(pivot)

    gaps = [
        (float(objects[i + 1]["center"][0]) - float(objects[i]["center"][0])) * scale
        for i in range(len(objects) - 1)
    ]
    stop = int(parameters["chain_stops_at"])
    rest = domino_rest_angles(gaps, height_world, width_world, stop)

    hold = max(2, int(round(frame_count * 0.12)))
    per_domino = max(2, int(round((frame_count - hold) / max(stop + 1, 2))))

    pivot_xs = [
        (float(spec["center"][0]) / image_size - 0.5) * WORLD_SIZE + width_world / 2
        for spec in objects
    ]

    def dynamic(frame: int) -> None:
        # Resolve FRONT TO BACK, and re-solve the contact at every frame.
        #
        # Solving the rest pose is not enough, and this is the correction that actually
        # fixes what a viewer sees.  Each domino used to ease from 0 to its own rest angle
        # on its own schedule, and rest[i] was solved against domino i+1's FINAL angle --
        # but mid-fall i+1 is still upright, and an upright neighbour's back face sits
        # further BACK, exactly where domino i is already leaning.  MEASURED across the
        # animation on all five bench samples: the rest pose is clean at 0.00% while the
        # worst frame overlaps by 30.05%, 39.29%, 35.71%, 32.57% and 36.85% of a body.
        # Nearly four times the defect the rest-pose fix removed, and invisible to it.
        #
        # A falling domino is free until it touches its neighbour and then cannot rotate
        # past it; as that neighbour keeps falling the constraint relaxes and it follows.
        # Both the free tween and the clearance grow monotonically, so their minimum does
        # too -- the resolved angle never jitters or springs back.
        resolved = [0.0] * len(pivots)
        for index in range(stop - 1, -1, -1):
            start = hold + index * per_domino
            span = per_domino * 1.9
            progress = min(1.0, max(0.0, (frame - start) / span))
            # Toppling is gravity-driven, so it accelerates rather than easing in and out.
            free = rest[index] * progress * progress
            if index + 1 < len(pivot_xs):
                neighbour = domino_outline(
                    pivot_xs[index + 1], resolved[index + 1], width_world, height_world
                )
                free = largest_clear_angle(
                    pivot_xs[index], neighbour, free, width_world, height_world
                )
            resolved[index] = free
        for index, pivot in enumerate(pivots):
            pivot.rotation_euler[1] = math.radians(resolved[index])

    return RenderState(
        "O-24",
        variant,
        frame_count,
        dynamic,
        {
            "domino_count": len(objects),
            "chain_stops_at": stop,
            "fallen_indices": list(range(stop)),
            "standing_indices": list(range(stop, len(objects))),
            "rest_angles_degrees": [round(a, 2) for a in rest],
            "all_fallen_past_50_deg": all(rest[i] >= 50.0 for i in range(stop)),
            "all_standing_at_zero": all(abs(rest[i]) < 1e-9 for i in range(stop, len(objects))),
            "gaps_world": [round(g, 4) for g in gaps],
            "domino_height_world": round(height_world, 4),
            # The break is exactly the gap the chain cannot cross; recording both makes the
            # claim checkable from the manifest without re-deriving it.
            "break_gap_world": round(gaps[stop - 1], 4) if stop <= len(gaps) else None,
            "break_gap_exceeds_height": (
                gaps[stop - 1] > height_world if stop <= len(gaps) else None
            ),
        },
        key_points={
            f"domino_{index}": (
                (float(spec["center"][0]) / image_size - 0.5) * WORLD_SIZE,
                0.0,
                height_world * 0.5,
            )
            for index, spec in enumerate(objects)
        },
        notes={
            "answer_is_physical_outcome": True,
            "side_view": True,
            "rest_angles_solved_not_tweened": True,
        },
    )


def build_scene(
    family: str,
    variant: str,
    metadata: dict[str, Any],
    texture_path: Path,
    frame_count: int,
) -> RenderState:
    parameters = metadata["parameters"]
    seed = int(metadata.get("generation", {}).get("seed", 0))
    apply_view_transform(family)
    CAMERA.family = family
    if family == "G-12":
        return build_g12(parameters, variant, texture_path, frame_count)
    if family == "O-15":
        return build_o15(parameters, variant, texture_path, frame_count)
    if family == "O-17":
        return build_o17(parameters, variant, texture_path, frame_count)
    if family == "O-18":
        return build_o18(parameters, variant, texture_path, frame_count)
    if family == "O-39":
        return build_o39(parameters, variant, texture_path, frame_count, seed)
    if family == "G-167":
        return build_g167(parameters, variant, texture_path, frame_count)
    if family == "G-218":
        return build_g218(parameters, variant, texture_path, frame_count)
    if family == "O-65":
        return build_o65(parameters, variant, texture_path, frame_count)
    if family == "G-161":
        return build_g161(parameters, variant, texture_path, frame_count)
    if family == "G-168":
        return build_g168(parameters, variant, texture_path, frame_count)
    if family == "G-169":
        return build_g169(parameters, variant, texture_path, frame_count)
    if family == "G-217":
        return build_g217(parameters, variant, texture_path, frame_count)
    if family == "G-147":
        return build_g147(parameters, variant, texture_path, frame_count)
    if family == "O-24":
        return build_o24(parameters, variant, texture_path, frame_count)
    raise ValueError(f"Unsupported family: {family}")


def bake_animation(state: "RenderState", frame_count: int) -> None:
    """Bake the per-frame dynamic callback into keyframes on every animated object.

    The scene is normally driven by calling ``state.dynamic(frame)`` immediately before
    each render, which leaves no animation data behind.  Motion blur needs sampleable
    transforms, so this replays the callback across the whole clip and records what it
    touched.

    Args:
        state: The scene's render state, whose ``dynamic`` callback drives the animation.
        frame_count: Number of frames in the clip.
    """
    scene = bpy.context.scene
    # Two things this must get right, both of which the earlier MESH-only version did not.
    #
    # EMPTY objects have to be included: G-12's agent and O-39's vehicle are meshes
    # parented to an empty, and the callback moves the *empty*.  Baking only meshes
    # records their unchanging local transforms and freezes the agent in place.
    #
    # And only objects that actually move may be baked.  The natural scenes carry up to a
    # few thousand static props (corn stalks, stacked containers, hedge tufts), and
    # keyframing every one of them on every frame costs far more than the render.
    candidates = [obj for obj in scene.objects if obj.type in {"MESH", "EMPTY"}]
    stride = max(1, frame_count // 12)
    probe_frames = sorted({0, frame_count - 1} | set(range(0, frame_count, stride)))

    def snapshot() -> list[tuple[Any, ...]]:
        return [
            (
                tuple(round(v, 6) for v in obj.location),
                tuple(round(v, 6) for v in obj.rotation_quaternion)
                if obj.rotation_mode == "QUATERNION"
                else None,
                bool(obj.hide_render),
            )
            for obj in candidates
        ]

    samples = []
    for frame in probe_frames:
        state.dynamic(frame)
        samples.append(snapshot())
    tracked = [
        obj
        for index, obj in enumerate(candidates)
        if any(sample[index] != samples[0][index] for sample in samples[1:])
    ]
    print(f"  baking {len(tracked)}/{len(candidates)} animated objects", flush=True)

    for frame in range(frame_count):
        # Order matters and is easy to get wrong: scene.frame_set() re-evaluates the
        # animation system and overwrites object transforms from any curves that already
        # exist.  Calling dynamic() first means every keyframe after the first captures
        # the value frame_set just restored, not the value dynamic computed -- which bakes
        # frame 0's pose into the entire clip and renders a completely frozen video.
        scene.frame_set(frame + 1)
        state.dynamic(frame)
        for obj in tracked:
            obj.keyframe_insert(data_path="location", frame=frame + 1)
            if obj.rotation_mode == "QUATERNION":
                obj.keyframe_insert(data_path="rotation_quaternion", frame=frame + 1)
            obj.keyframe_insert(data_path="hide_render", frame=frame + 1)
    # Constant interpolation on visibility so props do not fade in; linear elsewhere so
    # motion between samples is straight, matching how the positions were computed.
    for obj in tracked:
        action = obj.animation_data.action if obj.animation_data else None
        if not action:
            continue
        for curve in action.fcurves:
            interpolation = "CONSTANT" if "hide_render" in curve.data_path else "LINEAR"
            for point in curve.keyframe_points:
                point.interpolation = interpolation


def extract_frame(video: Path, index: int, output: Path) -> None:
    """Write a single decoded frame of a video to a PNG.

    Args:
        video: Encoded source video.
        index: Zero-based frame index.
        output: Destination PNG path.
    """
    ffmpeg = "/usr/bin/ffmpeg" if Path("/usr/bin/ffmpeg").is_file() else shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{index})",
            "-vsync",
            "0",
            "-frames:v",
            "1",
            str(output),
        ],
        check=True,
    )


def encode_video(frames_dir: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = "/usr/bin/ffmpeg" if Path("/usr/bin/ffmpeg").is_file() else shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    partial = output.with_name(f"{output.stem}.partial{output.suffix}")
    partial.unlink(missing_ok=True)
    try:
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                str(FPS),
                "-i",
                str(frames_dir / "%04d.png"),
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                # CRF 12 rather than 18: this is benchmark ground truth, and H.264 chroma
                # subsampling penalises fine natural texture (felt weave, wood grain) far
                # harder than it does flat synthetic fills.  A first frame extracted from
                # a lossy encode is also the model's conditioning image, so encode error
                # here propagates into every score computed against it.
                "-crf",
                "12",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(partial),
            ],
            check=True,
        )
        os.replace(partial, output)
    finally:
        partial.unlink(missing_ok=True)


def valid_video(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 1024:
        return False
    try:
        return ffprobe_frames(path) > 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def render_item(
    args: argparse.Namespace,
    family: str,
    sample_index: int,
    variant: str,
    enabled_devices: Sequence[str],
) -> dict[str, Any]:
    source = args.input_root / family / f"{sample_index:02d}" / "abstract"
    destination = args.output_root / family / f"{sample_index:02d}" / "variants" / variant
    final_video = destination / "ground_truth.mp4"
    if valid_video(final_video) and not args.overwrite and not args.probe:
        return {"family": family, "sample": sample_index, "variant": variant, "status": "reused"}
    metadata_path = source / "metadata.json"
    metadata = json.loads(metadata_path.read_text())
    scene_spec = compile_scene_spec(metadata, family) if family in SCENE_SPEC_COMPILERS else None
    source_video = source / "ground_truth.mp4"
    source_frame_count = ffprobe_frames(source_video)
    frame_count = args.frame_count or source_frame_count
    if frame_count < 2:
        raise ValueError(f"frame count must be at least 2, got {frame_count}")
    texture_path = args.assets_root / TEXTURE_FOR_VARIANT[variant]
    if not texture_path.exists():
        raise FileNotFoundError(texture_path)
    destination.mkdir(parents=True, exist_ok=True)

    reset_scene()
    configure_render(args)
    if args.aov:
        # View-layer passes have to be on before the first render; the material-side AOVs
        # cannot be, because the materials do not exist until build_scene runs.
        enable_aov_passes(args.motion_blur)
    state = build_scene(family, variant, metadata, texture_path, frame_count)
    scene = bpy.context.scene
    if args.sun:
        add_sun(energy=args.sun_energy)
    back_light_record: dict[str, Any] = {}
    if args.back_light:
        # AFTER add_sun, which demotes every pre-existing area light by 0.35 to avoid
        # double-exposing a sun-lit scene. Adding the kicker first would have it demoted
        # too, which is wrong: the sun is a front light and the kicker is the correction
        # for exactly that, so it has to survive at full power.
        back_light_record = add_back_light(family, energy_scale=args.back_light_scale)
    if args.dressing_root is not None:
        # BEFORE apply_surface_wear, so the dressing materials get the same per-instance
        # jitter every other material gets, and AFTER build_scene, so the clearance test
        # can see every answer-bearing object it must stay away from.
        scatter_dressing(
            family,
            args.dressing_root,
            seed=int(metadata.get("generation", {}).get("seed", 0)),
            count=args.dressing_count,
            clearance=args.dressing_clearance,
            height_frac=args.dressing_height_frac,
            margin_frac=args.dressing_margin_frac,
            max_vertices=args.dressing_max_verts,
        )
    if args.translucent_foliage:
        # Before wear: wear wraps the Principled BSDF, translucency wraps the whole
        # surface output. Running translucency first keeps wear operating on the same
        # node it always has, so the two stack instead of one hiding the other.
        apply_foliage_translucency(family, args.translucency_strength)
    if args.wear:
        # After build_scene: the materials it created are the ones to wrap.
        apply_surface_wear(family)
    bevelled = 0
    if args.micro_bevel:
        # LAST of the material passes. Wear and translucency both rewire the BSDF, and the
        # bevel has to chain onto whatever ends up driving Normal after they have finished
        # -- running it first would leave it upstream of a link one of them replaced.
        bevelled = apply_micro_bevel(args.bevel_radius_pixels)
    # The lens chain is NOT safe for every family.  Its dispersion splits R/G/B
    # spatially, its bloom lightens and its vignette darkens by position -- and for O-17
    # the answer IS the colour of a region, so all three move the label.  This is the same
    # class of bug as the AgX view transform, which invalidated O-17 once already; the
    # view transform is gated a few lines up, so the lens chain has to be too.
    lens_chain = bool(args.camera_response) and family not in COLOUR_ANSWER_FAMILIES
    if args.camera_response and not lens_chain:
        print(f"NOTE: skipping camera response for {family}; its answer is a colour.")

    aov_dir = destination / "gbuffer"
    tracking_colours: dict[str, list[float]] = {}
    object_indices: dict[str, int] = {}
    world_bounds: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None
    if args.aov:
        tracking_colours, object_indices = assign_tracking_colours()
        world_bounds = animated_world_bounds(state, frame_count)
        attach_material_aovs(world_bounds)
        if aov_dir.exists():
            shutil.rmtree(aov_dir)
        aov_dir.mkdir(parents=True)
        # Measure the camera rather than asking CameraConfig: working_distance() derives
        # the PERSPECTIVE distance from focal length, but the ortho path parks the camera
        # at a fixed height, so the two disagree in exactly the mode we ship.
        setup_aov_compositor(
            aov_dir,
            resolve_depth_range(args.depth_range, scene.camera.location.length),
            args.normal_space,
            lens_chain,
        )
    elif lens_chain:
        # No G-buffers wanted, but the beauty still needs the lens chain -- and a
        # Composite node, since enabling nodes without one renders nothing.
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        layers = tree.nodes.new("CompositorNodeRLayers")
        composite = tree.nodes.new("CompositorNodeComposite")
        tree.links.new(
            build_camera_response(tree, layers.outputs["Image"]), composite.inputs["Image"]
        )
    probe_frames = sorted({0, frame_count // 2, frame_count - 1})
    frames_to_render = probe_frames if args.probe else list(range(frame_count))
    baked = False
    if args.motion_blur:
        # Cycles derives motion vectors by sampling animated transforms within the shutter
        # interval.  This renderer drives objects imperatively per frame, which leaves
        # nothing to sample, so the transforms are baked to keyframes first.  Without this
        # the flag silently does nothing.
        bake_animation(state, frame_count)
        scene.render.use_motion_blur = True
        scene.cycles.motion_blur_position = "CENTER"
        scene.render.motion_blur_shutter = args.shutter
        baked = True
    temp_root = Path(tempfile.mkdtemp(prefix=f"vbvr-{family}-{sample_index:02d}-{variant}-"))
    try:
        for frame in frames_to_render:
            if not baked:
                state.dynamic(frame)
            scene.frame_set(frame + 1)
            scene.render.filepath = str(temp_root / f"{frame:04d}.png")
            bpy.ops.render.render(write_still=True)
        aov_counts: dict[str, int] = {}
        if args.aov:
            aov_counts = finalize_aov_files(aov_dir)
            expected = len(frames_to_render)
            short = {k: v for k, v in aov_counts.items() if v != expected}
            if short:
                # A pass that silently writes nothing is the failure mode here: the
                # compositor happily renders an unconnected socket as an empty directory,
                # and the shortfall would only surface as a bad generation much later.
                raise RuntimeError(f"AOV passes short of {expected} frames: {short}")
        if args.probe:
            # Named rather than numbered: these three are the ones a reviewer reads, and
            # "probe_0039.png" tells them nothing.  They are stills straight from Cycles,
            # NOT decoded from an encoded clip, so they deliberately do not take the
            # first_frame.png / final_frame.png names the video path writes.
            for label, frame in zip(("first", "mid", "final"), probe_frames):
                shutil.copy2(temp_root / f"{frame:04d}.png", destination / f"probe_{label}.png")
            shutil.copy2(metadata_path, destination / "metadata.json")
            shutil.copy2(source / "prompt.txt", destination / "prompt.txt")
        else:
            encode_video(temp_root, final_video)
            # Extract the key frames FROM the encoded video, not from the pre-encode
            # renders.  The first frame is the model's conditioning image and is scored
            # for first-frame consistency; if it is the pristine PNG while the video the
            # model actually sees is the H.264 decode, the two differ by the codec and
            # every comparison against them inherits that mismatch.
            extract_frame(final_video, 0, destination / "first_frame.png")
            extract_frame(final_video, frame_count - 1, destination / "final_frame.png")
            shutil.copy2(metadata_path, destination / "metadata.json")
            shutil.copy2(source / "prompt.txt", destination / "prompt.txt")
        scene_spec_path: Path | None = None
        if scene_spec is not None:
            scene_spec_path = destination / "scene_spec.json"
            scene_spec_path.write_text(
                json.dumps(scene_spec.to_dict(), ensure_ascii=False, indent=2) + "\n"
            )
        manifest = {
            "family": family,
            "sample_index": sample_index,
            "variant_id": variant,
            "variant_label": VARIANT_LABELS[variant],
            "source_metadata_sha256": sha256(metadata_path),
            "source_parameter_hash": metadata.get("param_hash"),
            "scene_spec": (
                {
                    "schema_version": scene_spec.schema_version,
                    "path": scene_spec_path.name,
                    "sha256": sha256(scene_spec_path),
                }
                if scene_spec is not None and scene_spec_path is not None
                else None
            ),
            "texture": str(texture_path),
            "texture_sha256": sha256(texture_path),
            "renderer": {
                "name": "Blender",
                "version": bpy.app.version_string,
                "engine": scene.render.engine,
                # Read the SCENE, not the args: --resolution-y makes the frame
                # non-square, and a manifest that reports a square anyway is worse than
                # one that omits the field -- downstream code maps key points through it.
                "resolution": [scene.render.resolution_x, scene.render.resolution_y],
                "samples": args.samples,
                "lighting": LIGHTING.to_dict(),
                "back_light": back_light_record,
                "micro_bevel": (
                    {"radius_pixels": args.bevel_radius_pixels, "materials": bevelled}
                    if args.micro_bevel
                    else None
                ),
                "camera": CAMERA.to_dict(),
                "motion_blur": bool(getattr(scene.render, "use_motion_blur", False)),
                "shutter": scene.render.motion_blur_shutter,
                "animation_baked": baked,
                "camera_matrix_world": [list(row) for row in scene.camera.matrix_world],
                "ortho_scale": (
                    scene.camera.data.ortho_scale if scene.camera.data.type == "ORTHO" else None
                ),
                "hdri": HDRI_FOR_VARIANT.get(variant),
                "hdri_strength_calibration": HDRI_STRENGTH_FOR_VARIANT.get(variant, 1.0),
                "view_transform": scene.view_settings.view_transform,
                "view_look": scene.view_settings.look,
                "color_depth": scene.render.image_settings.color_depth,
                "bounces": {
                    "max": scene.cycles.max_bounces,
                    "diffuse": scene.cycles.diffuse_bounces,
                    "glossy": scene.cycles.glossy_bounces,
                    "transmission": scene.cycles.transmission_bounces,
                },
                "requested_device": args.device,
                "enabled_devices": list(enabled_devices),
                "fps": FPS,
                "frame_count": frame_count,
                "source_frame_count": source_frame_count,
                "realism": {
                    "surface_wear": bool(args.wear) and family not in COLOUR_ANSWER_FAMILIES,
                    "camera_response": lens_chain,
                    "sun": bool(args.sun),
                    "sun_energy": args.sun_energy if args.sun else None,
                },
                "gbuffer": (
                    {
                        "labels": aov_counts,
                        # Depth is squeezed into 8 bits, so the window IS part of the
                        # data.  Anything reading these buffers has to invert exactly
                        # this mapping or the geometry it recovers is wrong.
                        "depth_range_m": list(
                            resolve_depth_range(args.depth_range, scene.camera.location.length)
                        ),
                        "depth_encoding": "near=1.0, far=0.0, clamped",
                        "normal_space": args.normal_space,
                        "normal_encoding": "(n + 1) / 2",
                        "tracking_encoding": "persistent per-object RGB; black background",
                        "tracking_colours": tracking_colours,
                        "index_encoding": "IndexOB, 1-based; 0 is background",
                        "object_indices": object_indices,
                        "world_position_encoding": (
                            "(world_xyz - scene_min) / (scene_max - scene_min)"
                        ),
                        "world_position_bounds": {
                            "min": list(world_bounds[0]),
                            "max": list(world_bounds[1]),
                        },
                        "view_transform": "Standard",
                    }
                    if args.aov
                    else None
                ),
            },
            "verification": state.verification,
            "staging_notes": state.notes,
            "key_points_world": {k: list(v) for k, v in (state.key_points or {}).items()},
            "key_points_pixels": {
                k: project_world_to_pixel(v) for k, v in (state.key_points or {}).items()
            },
            "probe_only": args.probe,
            "asset_tier": str(args.asset_tier),
            "white_balance": (
                {"applied": True, "gains": list(WHITE_BALANCE_GAINS.get(variant, ()))}
                if WHITE_BALANCE
                else {"applied": False}
            ),
        }
        (destination / "render_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        return {
            "family": family,
            "sample": sample_index,
            "variant": variant,
            "status": "rendered",
            "verification": state.verification,
            "staging_notes": state.notes,
        }
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


def selected_work(args: argparse.Namespace) -> list[tuple[str, int, str]]:
    families = [item.strip() for item in args.families.split(",") if item.strip()]
    requested_variants = {item.strip() for item in args.variants.split(",") if item.strip()}
    work: list[tuple[str, int, str]] = []
    for family in families:
        for sample in range(args.num_samples):
            for variant in FAMILY_VARIANTS[family]:
                if requested_variants and variant not in requested_variants:
                    continue
                work.append((family, sample, variant))
    work = [item for index, item in enumerate(work) if index % args.num_shards == args.shard_index]
    if args.limit_items:
        work = work[: args.limit_items]
    return work


def main() -> None:
    args = parse_args()
    if not 0 <= args.shard_index < args.num_shards:
        raise ValueError("shard-index must be in [0, num-shards)")
    args.output_root.mkdir(parents=True, exist_ok=True)
    global REAL_GEOMETRY, ASSET_TIER, WHITE_BALANCE, INFINIGEN_ROOT
    REAL_GEOMETRY = args.real_geometry
    INFINIGEN_ROOT = args.infinigen_root
    ASSET_TIER = str(args.asset_tier)
    WHITE_BALANCE = not args.no_white_balance
    LIGHTING.hdri_root = args.hdri_root
    LIGHTING.pbr_root = args.pbr_root
    LIGHTING.hdri_strength = args.hdri_strength
    LIGHTING.key_energy = args.key_light_energy
    CAMERA.mode = args.camera
    CAMERA.tilt_degrees = args.camera_tilt
    CAMERA.distance = args.camera_distance
    CAMERA.focal_mm = args.camera_focal
    CAMERA.depth_of_field = args.depth_of_field
    CAMERA.scene_detail = args.scene_detail
    if args.hdri_root is None:
        print("WARN: --hdri-root not set; scenes fall back to flat world lighting", flush=True)
    enabled_devices = configure_render(args)
    print(f"Renderer devices: {enabled_devices or ['default/cpu']}", flush=True)
    print(f"Lighting: {LIGHTING.to_dict()}", flush=True)
    print(f"Camera: {CAMERA.to_dict()}", flush=True)
    work = selected_work(args)
    results: list[dict[str, Any]] = []
    started = time.time()
    for item_index, (family, sample, variant) in enumerate(work, 1):
        print(f"[{item_index}/{len(work)}] {family}/{sample:02d}/{variant}", flush=True)
        result = render_item(args, family, sample, variant, enabled_devices)
        results.append(result)
        summary_path = args.output_root / f"shard-{args.shard_index:02d}.json"
        summary_path.write_text(
            json.dumps(
                {
                    "shard_index": args.shard_index,
                    "num_shards": args.num_shards,
                    "elapsed_seconds": time.time() - started,
                    "completed": len(results),
                    "total": len(work),
                    "results": results,
                },
                indent=2,
            )
            + "\n"
        )
    print(f"DONE: {len(results)} items in {time.time() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
