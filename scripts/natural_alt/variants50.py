#!/usr/bin/env python3
"""Fifty natural stagings: ten per family, curated, as element-wise substitution maps.

Sources, in order of weight: the four staging rules in the owner's "Ten families, hundred
stagings" spec (would it exist anyway; intrinsic boundary; no tabletop trap; answer colour
must not collide); the Gemini ideator's proposals (`outputs/analysis/variant_ideas.json`,
2026-09-05 -- kept where they passed the rules, e.g. salt-pan grid, AGV floor, curling
sheet, magnetic beads); the reference sweeps (laser refraction tanks made visible with milk
or chalk dust, warehouse robot grids, orchards, container yards); and the ten natural-v9
stagings already rendered, which are *avoided* so the new set is genuinely different.

Each family has fixed abstract ELEMENTS (read from the clip by ``abstract_state``); a
variant supplies one real substitute per element.  ``build()`` expands them into the JSON
``vipe_plate.py`` consumes.  Kinds: ``ground`` and ``structure`` are static and never
counted; ``object`` is counted and located by the plate gate; ``appearing`` and
``annotation`` are described but not counted at frame 0.

The one deliberate tabletop staging per family is marked ``tabletop`` in ``scale``; the
rules allow at most one, and it must be a real thing people photograph from above.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Element:
    """One abstract element every variant must substitute."""

    key: str
    abstract: str
    kind: str  # ground | structure | object | appearing | annotation
    invariant: str
    expected_count: int | None = None
    colours: tuple[str, ...] = ()  # abstract colour names this element's tracks may carry
    pick: str = "all"  # among matching tracks: all | largest | smallest | topmost | bottommost


@dataclass(frozen=True)
class Variant:
    """One natural staging: a real substitute per element, plus its justification."""

    id: str
    place: str
    scale: str
    exists_anyway: str
    boundary: str
    lighting: str
    reals: dict[str, str]
    hazards: tuple[str, ...] = field(default_factory=tuple)


SAME = "of exactly the same size, position and shape"

ELEMENTS: dict[str, list[Element]] = {
    "G-12": [
        Element("ground", "the white background", "ground", "covering the whole frame"),
        Element(
            "grid",
            "the thin grey grid lines forming ten by ten equal square cells",
            "structure",
            "with every line in exactly the same place, so the cells stay identical",
        ),
        Element("start", "the solid green square", "object", SAME, 1, ("green",), "largest"),
        Element("goal", "the solid red square", "object", SAME, 1, ("red",), "largest"),
        Element(
            "agent", "the small orange circle", "object", SAME, 1, ("orange", "yellow"), "largest"
        ),
        Element(
            "rewards",
            "the three small diamond shapes (orange, purple and red)",
            "object",
            "each in exactly its own cell, the same size, each keeping its own colour",
            3,
            ("orange", "yellow", "purple", "red", "pink"),
            "all",
        ),
    ],
    "O-15": [
        Element(
            "ground", "the white field inside the border", "ground", "covering the whole interior"
        ),
        Element(
            "walls",
            "the thin dark square border",
            "structure",
            "as the four walls of exactly the same size and position, the only boundary",
        ),
        Element("ball", "the green circle", "object", SAME, 1, ("green",), "largest"),
        Element(
            "arrow",
            "the small orange arrow touching the circle",
            "annotation",
            "as something real that would launch it in that direction, in exactly that place",
        ),
    ],
    "O-17": [
        Element("ground", "the white background", "ground", "covering the whole frame"),
        Element(
            "disc_a",
            "the dark red-orange circle",
            "object",
            SAME,
            1,
            ("red", "orange", "pink"),
            "topmost",
        ),
        Element(
            "disc_b",
            "the lighter salmon-pink circle",
            "object",
            SAME,
            1,
            ("red", "orange", "pink"),
            "bottommost",
        ),
        Element(
            "overlap",
            "the region where the two circles will overlap",
            "appearing",
            "which must show exactly the colour the source shows there, whatever a real "
            "material would do",
        ),
    ],
    "O-18": [
        Element(
            "upper",
            "the white area above the horizontal line",
            "ground",
            "covering the whole upper part",
        ),
        Element(
            "lower",
            "the white area below the horizontal line",
            "ground",
            "covering the whole lower part",
        ),
        Element(
            "interface",
            "the thin horizontal line with short hatch marks",
            "structure",
            "as the exact boundary between the two, at exactly the same height",
        ),
        Element(
            "incident",
            "the thin blue line coming down from the top",
            "object",
            "at exactly the same angle and position, ending exactly where it meets the boundary",
            1,
            ("blue", "teal", "purple"),
            "largest",
        ),
        Element(
            "refracted",
            "the thin red line that grows downward from that point",
            "appearing",
            "at exactly its angle, from exactly that point, as long as the source shows it",
        ),
        Element(
            "label",
            "the small text label near the boundary",
            "annotation",
            "removed, leaving the surface plain",
        ),
    ],
    "O-39": [
        Element("ground", "the white corridors", "ground", "covering every corridor"),
        Element(
            "walls",
            "the thick black maze walls",
            "structure",
            "with every wall and every gap in exactly the same place, so the maze is identical",
        ),
        Element("start", "the green dot at the left", "object", SAME, 1, ("green",), "largest"),
        Element(
            "goal", "the small red flag at the right", "object", SAME, 1, ("red", "pink"), "largest"
        ),
        Element(
            "trail",
            "the yellow dots that will appear along the corridors",
            "appearing",
            "each one exactly where and when the source places it, staying once placed",
        ),
    ],
}

V: dict[str, list[Variant]] = {
    "G-12": [
        Variant(
            "warehouse_agv_floor",
            "a fulfilment-centre floor with a painted grid for guided robots",
            "room",
            "grid-marked AGV floors are standard in automated warehouses",
            "the painted grid itself; robots only travel cell to cell along it",
            "even white LED hall lighting",
            {
                "ground": "grey epoxy warehouse floor",
                "grid": "painted yellow floor-grid lines",
                "start": "a green painted charging pad",
                "agent": "an orange box-shaped guided robot",
                "goal": "a red painted dock pad",
                "rewards": "three small parcels, one orange, one purple, one red",
            },
        ),
        Variant(
            "salt_pan_harvest",
            "an evaporative salt farm seen from a drone",
            "aerial",
            "salt pans are laid out as grids of shallow ponds separated by berms",
            "the earthen berms between ponds; a vehicle drives only along them",
            "harsh midday sun, long thin shadows",
            {
                "ground": "white crystallised salt pans",
                "grid": "narrow earthen berms between the pans",
                "start": "a green tarpaulin laid on a pan",
                "agent": "an orange harvesting tractor seen from above",
                "goal": "a red tarpaulin laid on a pan",
                "rewards": "three stacked salt-sack pallets wrapped in orange, purple and red",
            },
        ),
        Variant(
            "tiled_floor_robot_vacuum",
            "a large tiled kitchen floor with a robot vacuum",
            "room",
            "robot vacuums crossing tiled floors are filmed by ceiling cameras every day",
            "the tile grout lines; the vacuum follows them tile to tile",
            "soft window daylight",
            {
                "ground": "pale ceramic floor tiles",
                "grid": "the dark grout lines between tiles",
                "start": "a green rubber mat on one tile",
                "agent": "a round orange robot vacuum",
                "goal": "a red rubber mat on one tile",
                "rewards": "three small crumpled sweet wrappers, one orange, one purple, one red",
            },
        ),
        Variant(
            "orchard_planting_grid",
            "a newly planted orchard block seen from a drone",
            "aerial",
            "orchards are planted on a square grid with mown lanes between trees",
            "the mown lanes between tree squares; the cart drives only along them",
            "low golden evening sun",
            {
                "ground": "mown grass squares each with a young tree in the centre",
                "grid": "bare-earth lanes between the squares",
                "start": "a green shade cloth pegged on one square",
                "agent": "an orange utility cart seen from above",
                "goal": "a red shade cloth pegged on one square",
                "rewards": "three fruit-picking crates, one orange, one purple, one red",
            },
        ),
        Variant(
            "wafer_pick_and_place",
            "a semiconductor die tray under a pick-and-place head",
            "tabletop",
            "pick-and-place machines move over die trays on a grid every second of the day",
            "the tray's cell walls; the head indexes cell to cell",
            "flat white cleanroom light",
            {
                "ground": "a matte black plastic die tray",
                "grid": "the raised cell walls of the tray",
                "start": "a green marker sticker on one cell",
                "agent": "an orange vacuum pick-up nozzle seen from directly above",
                "goal": "a red marker sticker on one cell",
                "rewards": "three small square chips, with orange, purple and red markings",
            },
        ),
        Variant(
            "snowfield_supply_depot",
            "a snow depot with ploughed lanes seen from above",
            "aerial",
            "supply depots in snow are ploughed into grids so tracked vehicles can reach "
            "every stack",
            "the snow banks between ploughed lanes",
            "flat overcast winter light",
            {
                "ground": "packed snow squares",
                "grid": "ploughed lanes with low snow banks",
                "start": "a green tarpaulin staked on the snow",
                "agent": "an orange tracked snow vehicle from above",
                "goal": "a red tarpaulin staked on the snow",
                "rewards": "three supply crates, one orange, one purple, one red",
            },
        ),
        Variant(
            "crop_trial_plots",
            "an agricultural research station's trial plots from a drone",
            "aerial",
            "crop trials are sown as grids of equal plots with bare access strips",
            "the bare-earth access strips between plots",
            "bright hazy daylight",
            {
                "ground": "squares of young green crop",
                "grid": "bare-earth access strips",
                "start": "a green sampling flag on one plot",
                "agent": "an orange all-terrain quad bike from above",
                "goal": "a red sampling flag on one plot",
                "rewards": "three sample bags, one orange, one purple, one red",
            },
        ),
        Variant(
            "airport_apron_stands",
            "an airport cargo apron with marked stands from above",
            "aerial",
            "aprons are painted into stands; tugs drive only along the marked lanes between them",
            "the painted stand markings and lanes",
            "flat grey daylight",
            {
                "ground": "grey concrete apron slabs",
                "grid": "painted white stand lines and taxi lanes",
                "start": "a green painted stand",
                "agent": "an orange baggage tug from above",
                "goal": "a red painted stand",
                "rewards": "three cargo containers, one orange, one purple, one red",
            },
        ),
        Variant(
            "cargo_ship_hatches",
            "a container ship's deck of hatch covers from a crane camera",
            "aerial",
            "ship decks are a grid of hatch covers, and deck gantries move along them",
            "the raised coamings around each hatch",
            "cool harbour daylight",
            {
                "ground": "steel hatch covers painted grey",
                "grid": "the raised coamings between hatches",
                "start": "a green painted hatch",
                "agent": "an orange deck crane trolley from above",
                "goal": "a red painted hatch",
                "rewards": "three shipping containers, one orange, one purple, one red",
            },
        ),
        Variant(
            "hospital_ward_bays",
            "a hospital ward floor with taped bays and a delivery robot",
            "room",
            "hospital delivery robots follow taped floor grids between bays",
            "the taped bay boundaries",
            "even fluorescent light",
            {
                "ground": "pale vinyl hospital floor",
                "grid": "yellow floor tape marking equal bays",
                "start": "a green rubber floor mat",
                "agent": "an orange autonomous delivery cart from above",
                "goal": "a red rubber floor mat",
                "rewards": "three medical supply boxes, one orange, one purple, one red",
            },
        ),
    ],
    "O-15": [
        Variant(
            "curling_house_stone",
            "an indoor curling sheet with the boards around it",
            "room",
            "curling is played on a bounded sheet and filmed from overhead",
            "the sheet's side boards and end boards",
            "cool even arena light",
            {
                "ground": "pebbled white curling ice",
                "walls": "the wooden side and end boards",
                "ball": "a round green-handled curling stone from above",
                "arrow": "a curling broom lying on the ice pointing the way",
            },
        ),
        Variant(
            "shuffleboard_court",
            "an outdoor shuffleboard court on a cruise deck",
            "yard",
            "shuffleboard courts are bounded rectangles filmed from the deck above",
            "the raised timber edging of the court",
            "bright sun with soft shade",
            {
                "ground": "smooth painted concrete court surface",
                "walls": "the raised timber edge rails",
                "ball": "a green shuffleboard disc",
                "arrow": "a shuffleboard cue lying on the court pointing the way",
            },
        ),
        Variant(
            "dry_fountain_basin",
            "an empty plaza fountain basin seen from a drone",
            "aerial",
            "dry fountain basins are bounded by a stone lip and are common in plazas",
            "the stone lip of the basin",
            "flat overcast daylight",
            {
                "ground": "the basin's pale stone floor",
                "walls": "the low stone lip of the basin",
                "ball": "a green rubber ball",
                "arrow": "a child's push-scooter lying on the basin floor pointing the way",
            },
        ),
        Variant(
            "dice_tray_leather",
            "a leather dice tray on a games table",
            "tabletop",
            "dice trays are the real object that keeps a rolling piece inside four walls",
            "the tray's padded walls",
            "warm lamp light",
            {
                "ground": "green-free tan suede tray floor",
                "walls": "the tray's raised padded leather walls",
                "ball": "a green marble",
                "arrow": "a small wooden dice cup tipped on its side pointing the way",
            },
        ),
        Variant(
            "livestock_handling_yard",
            "a square cattle handling yard seen from a drone",
            "yard",
            "handling yards are fenced squares; a loose animal runs along the fence",
            "the steel rail fence",
            "hazy afternoon sun",
            {
                "ground": "hard-packed dirt",
                "walls": "the galvanised steel rail fence",
                "ball": "a round green hay bale seen from above",
                "arrow": "a farm gate swung open pointing the way",
            },
        ),
        Variant(
            "agv_calibration_bay",
            "a robotics lab's fenced test floor",
            "room",
            "robot test bays are fenced squares with padded barriers",
            "the padded safety barriers",
            "flat white lab light",
            {
                "ground": "grey rubber floor matting",
                "walls": "yellow-and-black padded safety barriers",
                "ball": "a green spherical rolling robot",
                "arrow": "a launch ramp on the floor pointing the way",
            },
        ),
        Variant(
            "courtyard_patio",
            "a walled residential courtyard from a rooftop camera",
            "yard",
            "walled patios are everywhere and get filmed from above by security cameras",
            "the courtyard walls",
            "soft evening light",
            {
                "ground": "sandstone paving",
                "walls": "the low rendered courtyard walls",
                "ball": "a green football",
                "arrow": "a garden broom lying on the paving pointing the way",
            },
        ),
        Variant(
            "swimming_pool_drained",
            "a drained square swimming pool from a diving-board camera",
            "yard",
            "drained pools are bounded by their own walls and often filmed for maintenance",
            "the tiled pool walls",
            "bright sun with hard shadows",
            {
                "ground": "pale blue pool-floor tiles",
                "walls": "the tiled pool walls with a coping edge",
                "ball": "a green rubber ball",
                "arrow": "a pool skimmer pole lying on the tiles pointing the way",
            },
        ),
        Variant(
            "bumper_pool_arena",
            "a bumper-car arena floor between sessions",
            "room",
            "bumper-car arenas are bounded rectangles filmed from the rafters",
            "the rubber-faced arena barrier",
            "coloured fairground lighting",
            {
                "ground": "polished steel arena floor",
                "walls": "the black rubber-faced arena barrier",
                "ball": "a green bumper car from above",
                "arrow": "a chalk arrow drawn on the floor by the operator",
            },
        ),
        Variant(
            "greenhouse_gravel_bed",
            "a walled gravel propagation bed in a greenhouse",
            "room",
            "greenhouse beds are bounded by low walls and photographed from the roof walkway",
            "the bed's low concrete walls",
            "diffuse greenhouse light",
            {
                "ground": "fine pale gravel",
                "walls": "the low concrete bed walls",
                "ball": "a green watering can seen from above",
                "arrow": "a hose lying across the gravel pointing the way",
            },
        ),
    ],
    "O-17": [
        Variant(
            "lighting_gel_light_table",
            "two round theatre lighting gels on a light table",
            "tabletop",
            "gel filters are sorted and overlapped on light tables in every theatre",
            "the light table's frame",
            "backlit white panel",
            {
                "ground": "a glowing white light-table panel with a steel frame",
                "disc_a": "a round dark red-orange lighting gel",
                "disc_b": "a round salmon-pink lighting gel",
                "overlap": "the overlap of the two gels",
            },
        ),
        Variant(
            "pool_floats_drift",
            "two round pool floats drifting together in a pool",
            "yard",
            "pool floats drift and touch in every backyard pool",
            "the pool edge",
            "bright sun",
            {
                "ground": "still light-blue pool water seen from above",
                "disc_a": "a round dark red-orange inflatable float",
                "disc_b": "a round salmon-pink inflatable float",
                "overlap": "where the floats overlap",
            },
        ),
        Variant(
            "magnetic_beads_microscope",
            "two coloured microbeads under a microscope",
            "micro",
            "magnetic beads are drawn together under a microscope in biophysics labs",
            "the field of view",
            "bright-field microscope illumination",
            {
                "ground": "a bright-field microscope background",
                "disc_a": "a round dark red-orange microbead",
                "disc_b": "a round salmon-pink microbead",
                "overlap": "where the beads overlap",
            },
        ),
        Variant(
            "latte_art_drops",
            "two drops of coloured syrup on milk foam",
            "tabletop",
            "syrup drops on foam are poured and merge in cafes daily",
            "the cup rim",
            "warm cafe light",
            {
                "ground": "smooth white milk foam in a wide cup",
                "disc_a": "a round drop of dark red-orange syrup",
                "disc_b": "a round drop of salmon-pink syrup",
                "overlap": "where the drops merge",
            },
        ),
        Variant(
            "stage_spotlights_floor",
            "two spotlight pools on a black stage floor",
            "room",
            "two follow-spots crossing on a stage is a nightly sight",
            "the stage edge",
            "dark theatre with two spots",
            {
                "ground": "a matte black stage floor",
                "disc_a": "a round pool of dark red-orange spotlight",
                "disc_b": "a round pool of salmon-pink spotlight",
                "overlap": "where the two spotlight pools overlap",
            },
        ),
        Variant(
            "paint_test_puddles",
            "two puddles of wet paint on a test board",
            "yard",
            "coatings labs pour test puddles that run together",
            "the board's edge",
            "flat daylight",
            {
                "ground": "a white primed test board",
                "disc_a": "a round puddle of dark red-orange paint",
                "disc_b": "a round puddle of salmon-pink paint",
                "overlap": "where the paints meet",
            },
        ),
        Variant(
            "ice_rink_curling_stones",
            "two round coloured discs sliding on an ice sheet",
            "room",
            "two stones sliding together on ice is a real collision people film",
            "the rink boards",
            "cool arena light",
            {
                "ground": "white ice",
                "disc_a": "a round dark red-orange stone from above",
                "disc_b": "a round salmon-pink stone from above",
                "overlap": "where the stones overlap in the picture",
            },
        ),
        Variant(
            "oil_drops_on_water",
            "two oil drops on a water tray",
            "tabletop",
            "oil drops on water are a classic kitchen-table experiment",
            "the tray edge",
            "soft daylight",
            {
                "ground": "a shallow white tray of still water",
                "disc_a": "a round drop of dark red-orange tinted oil",
                "disc_b": "a round drop of salmon-pink tinted oil",
                "overlap": "where the drops merge",
            },
        ),
        Variant(
            "gym_mats_floor",
            "two round gym mats on a sports-hall floor",
            "room",
            "round mats get slid together across gym floors",
            "the hall walls",
            "even hall lighting",
            {
                "ground": "a pale wooden sports-hall floor",
                "disc_a": "a round dark red-orange gym mat",
                "disc_b": "a round salmon-pink gym mat",
                "overlap": "where the mats overlap",
            },
        ),
        Variant(
            "dye_drops_petri",
            "two dye drops on an agar plate",
            "micro",
            "dye drops diffusing together on agar is a school-lab staple",
            "the dish rim",
            "lab bench light",
            {
                "ground": "a clear agar plate over white",
                "disc_a": "a round drop of dark red-orange dye",
                "disc_b": "a round drop of salmon-pink dye",
                "overlap": "where the dyes meet",
            },
        ),
    ],
    "O-18": [
        Variant(
            "refraction_tank_milk",
            "a laser refraction tank of milky water on a bench",
            "tabletop",
            "the classic school demonstration: a laser into a tank of water clouded with a "
            "drop of milk",
            "the tank walls",
            "dim lab with the beam glowing",
            {
                "upper": "the dark bench surface above the tank",
                "lower": "milky water inside a clear acrylic tank",
                "interface": "the water surface, as the tank's near edge",
                "incident": "a thin bright red laser beam",
                "refracted": "the continuing laser beam inside the water",
                "label": "nothing",
            },
        ),
        Variant(
            "swimming_pool_sunbeam",
            "a sunbeam entering a clear pool, seen from the pool deck",
            "yard",
            "sunbeams bend into swimming pools every afternoon",
            "the pool wall",
            "strong low sun",
            {
                "upper": "pale pool-deck tiles",
                "lower": "clear blue pool water",
                "interface": "the pool's water surface at the wall",
                "incident": "a thin bright shaft of sunlight through mist",
                "refracted": "the continuing shaft of light under water",
                "label": "nothing",
            },
        ),
        Variant(
            "glass_block_optics_bench",
            "a laser into a glass block on an optics bench",
            "tabletop",
            "it is the textbook optics experiment",
            "the block's edge",
            "dark bench with the beam glowing",
            {
                "upper": "the dark anodised bench",
                "lower": "a clear polished glass block",
                "interface": "the block's top face",
                "incident": "a thin bright red laser beam",
                "refracted": "the continuing laser beam inside the glass",
                "label": "nothing",
            },
        ),
        Variant(
            "aquarium_torch",
            "a torch beam into a fish tank in a dark room",
            "room",
            "shining a torch into a tank is something every child has done",
            "the tank glass",
            "dark room, torch beam visible in dust",
            {
                "upper": "the dim room above the tank",
                "lower": "clear water in a glass tank with fine sediment",
                "interface": "the water surface",
                "incident": "a thin bright white torch beam",
                "refracted": "the continuing beam under water",
                "label": "nothing",
            },
        ),
        Variant(
            "ice_hole_sunlight",
            "sunlight entering a hole cut in lake ice",
            "yard",
            "ice fishers see light bend into the water through the hole",
            "the hole's rim",
            "bright winter sun",
            {
                "upper": "snow-covered lake ice",
                "lower": "dark clear lake water in the hole",
                "interface": "the water surface in the hole",
                "incident": "a thin bright shaft of sunlight",
                "refracted": "the continuing shaft under the water",
                "label": "nothing",
            },
        ),
        Variant(
            "gelatin_dessert_laser",
            "a laser pointer into a clear gelatin block",
            "tabletop",
            "a laser through jelly is a popular kitchen physics demo",
            "the jelly's edge",
            "dim kitchen, beam glowing",
            {
                "upper": "a white plate",
                "lower": "a clear pale gelatin block",
                "interface": "the jelly's top face",
                "incident": "a thin bright green laser beam",
                "refracted": "the continuing beam inside the jelly",
                "label": "nothing",
            },
        ),
        Variant(
            "oil_layer_beaker",
            "a laser into a beaker of clear oil",
            "tabletop",
            "oil-layer refraction is a standard lab bench demonstration",
            "the beaker wall",
            "dark lab bench",
            {
                "upper": "the dark bench",
                "lower": "clear golden oil in a glass beaker",
                "interface": "the oil surface",
                "incident": "a thin bright red laser beam",
                "refracted": "the continuing beam inside the oil",
                "label": "nothing",
            },
        ),
        Variant(
            "fog_tank_laser",
            "a laser into a fog-filled acrylic tank",
            "tabletop",
            "fog tanks are how optics demos make beams visible",
            "the tank walls",
            "dark room, fog glowing",
            {
                "upper": "the dark room above the tank",
                "lower": "dense white fog inside a clear tank",
                "interface": "the tank's top edge",
                "incident": "a thin bright red laser beam",
                "refracted": "the continuing beam through the fog",
                "label": "nothing",
            },
        ),
        Variant(
            "river_shallows_sun",
            "sunlight entering clear river shallows, from a bridge",
            "yard",
            "beams of sun bend into clear shallows under every bridge",
            "the river bank",
            "bright sun",
            {
                "upper": "pale pebbles on the bank",
                "lower": "clear shallow river water over gravel",
                "interface": "the water's edge",
                "incident": "a thin bright shaft of sunlight",
                "refracted": "the continuing shaft under the water",
                "label": "nothing",
            },
        ),
        Variant(
            "car_windscreen_headlight",
            "a headlight beam entering a rain-wet windscreen",
            "room",
            "headlights refract through wet glass every night",
            "the windscreen frame",
            "night, beam visible in rain",
            {
                "upper": "dark night air with fine rain",
                "lower": "thick clear laminated glass",
                "interface": "the glass surface",
                "incident": "a thin bright white headlight beam",
                "refracted": "the continuing beam inside the glass",
                "label": "nothing",
            },
        ),
    ],
    "O-39": [
        Variant(
            "corn_maze_flags",
            "a corn maze from a drone with marker flags",
            "aerial",
            "corn mazes exist for their own sake and are filmed by drone",
            "the standing corn walls",
            "late-summer sun",
            {
                "ground": "mown dirt paths",
                "walls": "tall standing corn",
                "start": "a green flag",
                "goal": "a small red flag",
                "trail": "small yellow marker flags",
            },
        ),
        Variant(
            "office_cubicle_grid",
            "an open-plan office floor of partitions from a ceiling camera",
            "room",
            "cubicle partitions form real mazes on office floors",
            "the partition walls",
            "even office lighting",
            {
                "ground": "grey carpet tile aisles",
                "walls": "grey fabric partition walls",
                "start": "a green cushion on the floor",
                "goal": "a small red flag on a stand",
                "trail": "yellow sticky notes on the floor",
            },
        ),
        Variant(
            "indoor_karting_barriers",
            "an indoor karting circuit of modular barriers from the rafters",
            "room",
            "karting circuits are built from movable barriers into maze-like layouts",
            "the plastic barriers",
            "flat hall lighting",
            {
                "ground": "dark asphalt",
                "walls": "red-and-white plastic track barriers",
                "start": "a green painted start box",
                "goal": "a small red chequered flag",
                "trail": "yellow track cones",
            },
        ),
        Variant(
            "archaeological_walkways",
            "an excavation site of trenches and baulks from above",
            "yard",
            "dig sites are grids of trenches separated by earth baulks",
            "the earth baulks",
            "hard morning sun",
            {
                "ground": "sandy trench floors",
                "walls": "unexcavated earth baulks",
                "start": "a green survey marker",
                "goal": "a small red survey flag",
                "trail": "yellow find-marker pegs",
            },
        ),
        Variant(
            "server_room_aisles",
            "a data-centre hall of rack rows from the ceiling",
            "room",
            "rack rows and containment doors make real corridors",
            "the rack rows",
            "cool white LED light",
            {
                "ground": "white raised-floor tiles",
                "walls": "black server rack rows",
                "start": "a green floor sticker",
                "goal": "a small red floor flag",
                "trail": "yellow cable-marker discs",
            },
        ),
        Variant(
            "water_treatment_baffles",
            "a water-treatment settling tank with baffle walls from above",
            "yard",
            "baffled tanks are built as serpentine mazes to slow water",
            "the concrete baffles",
            "flat overcast light",
            {
                "ground": "still dark water channels",
                "walls": "concrete baffle walls",
                "start": "a green float",
                "goal": "a small red float flag",
                "trail": "yellow tracer floats",
            },
        ),
        Variant(
            "hedge_maze_stakes",
            "a formal hedge maze from a drone",
            "aerial",
            "hedge mazes exist for their own sake",
            "the clipped hedges",
            "soft overcast daylight",
            {
                "ground": "fine gravel paths",
                "walls": "clipped boxwood hedges",
                "start": "a green gate marker",
                "goal": "a small red pennant",
                "trail": "yellow garden stakes",
            },
        ),
        Variant(
            "baggage_hall_chutes",
            "an airport baggage hall of conveyor walls from above",
            "room",
            "baggage halls are mazes of conveyors and guards",
            "the conveyor guard walls",
            "even industrial light",
            {
                "ground": "grey concrete floor",
                "walls": "steel conveyor guard walls",
                "start": "a green painted mark",
                "goal": "a small red flag on a post",
                "trail": "yellow tote markers",
            },
        ),
        Variant(
            "dog_agility_course",
            "a dog agility course of low hurdles from a gantry camera",
            "yard",
            "agility courses are laid out as walled corridors",
            "the low white hurdle walls",
            "bright arena light",
            {
                "ground": "green artificial turf",
                "walls": "low white hurdle boards",
                "start": "a green start mat",
                "goal": "a small red finish flag",
                "trail": "yellow tennis balls",
            },
        ),
        Variant(
            "container_yard_lanes",
            "a container yard of stacked rows from a drone",
            "aerial",
            "container yards are mazes of stacked rows",
            "the container stacks",
            "hazy port daylight",
            {
                "ground": "grey concrete lanes",
                "walls": "stacked steel shipping containers",
                "start": "a green painted mark",
                "goal": "a small red flag",
                "trail": "yellow traffic cones",
            },
        ),
    ],
}


def build() -> dict[str, list[dict[str, Any]]]:
    """Expand the compact tables into the JSON ``vipe_plate.py`` reads.

    Returns:
        ``{family: [variant_dict, ...]}`` with ``element_map`` lists.
    """
    out: dict[str, list[dict[str, Any]]] = {}
    for family, variants in V.items():
        elements = ELEMENTS[family]
        rows = []
        for v in variants:
            missing = [e.key for e in elements if e.key not in v.reals]
            if missing:
                raise ValueError(f"{family}/{v.id} lacks substitutes for {missing}")
            element_map = [
                {
                    "abstract": e.abstract,
                    "real": v.reals[e.key],
                    "invariant": e.invariant,
                    "kind": e.kind,
                    "expected_count": e.expected_count,
                    "key": e.key,
                    "colours": list(e.colours),
                    "pick": e.pick,
                }
                for e in elements
            ]
            rows.append(
                {
                    "id": v.id,
                    "place": v.place,
                    "scale": v.scale,
                    "exists_anyway": v.exists_anyway,
                    "boundary": v.boundary,
                    "lighting": v.lighting,
                    "hazards": list(v.hazards),
                    "element_map": element_map,
                }
            )
        out[family] = rows
    return out


def main(argv: list[str] | None = None) -> int:
    """Write ``variants50.json`` next to this file, or to the path given.

    Args:
        argv: Optional ``[out_path]``.

    Returns:
        Process exit code.
    """
    import sys  # noqa: PLC0415

    args = argv if argv is not None else sys.argv[1:]
    out = Path(args[0]) if args else Path(__file__).with_suffix(".json")
    data = build()
    out.write_text(json.dumps(data, indent=1))
    n = sum(len(v) for v in data.values())
    scales = {f: [v["scale"] for v in vs] for f, vs in data.items()}
    print(f"{n} variants -> {out}")
    for f, s in scales.items():
        print(
            f"  {f}: "
            + " ".join(f"{k}={s.count(k)}" for k in ("tabletop", "room", "yard", "aerial", "micro"))
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
