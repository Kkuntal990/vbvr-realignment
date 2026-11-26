"""G-16 training design: the eval "Warehouse barcode census" (card ``G-16-S1``).

Transferred: the eval card (``warehouse_floor`` environment with racks of stock cartons,
``robots`` kit, 44 deg perspective camera, fill 0.70, ``max_span`` 17, no stop numbers
because the visiting order is the answer) run through the eval's own generic binder
(:mod:`.generic`). Only the input changes: ``input.json`` is synthesised from the task
record (robot path per frame, 100 cells with start / end / block colours, route in
``input_audit.cell_path``, ``[row, col]``). Each block takes its parameter colour (blue,
purple, pink or yellow); the bench samples were all blue.

Fixed eval defects (plan D5; all three flags are on all five r2 bench clips and visible in
the release frames):

* **Blocks were hollow tape outlines** (flag ``render_attribute_mismatch``): start, end and
  blocks are now the kit's filled ``pad`` style (the same painted bays as G-13) instead of
  ``tape``. Beyond the flag, g16-probe1 showed the outlines fail on training colours the
  bench never had: a 3 px pink outline on pale concrete is barely visible at 512^2.
* **Racks stood on the top grid row.** ``props_warehouse`` puts the racks 1.2 in front
  of the back wall (front face at y = 7.5) while the 17-unit grid runs to y = 8.5, so a
  robot or block in row 0 sat inside the bottom shelf. The design uses the same
  environment with the back wall moved from 9.5 to :data:`WALL_Y` (``warehouse_floor_g16``,
  registered at build time), which puts the rack front behind the grid.
* **A pallet lay on the top-right cells** (flag ``render_occluded``): it is moved off the
  grid's right edge. The three yellow lane stripes that crossed the grid are removed (the
  two outside it stay): yellow is one of G-16's block colours, so a stripe through the
  grid reads as a yellow block. :func:`build` refuses the clip if any prop still
  overlaps the grid footprint.

Other deviations: robot at 0.78 of a cell, not 0.62 (as G-15: legibility at 512^2); path
points mapped through ``q * 1024 / 1020`` (source 102 px cells onto the binder's 102.4 px
lattice). The prompt says "painted" squares so text and scene agree. No nuisance
variation yet (generic binder has no seed).
"""

from __future__ import annotations

import json
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-16"
VERSION = "g16-v2"
CARD = "G-16-S1"
ENV = "warehouse_floor_g16"
WALL_Y = 11.0
WAYPOINT_STYLE = "pad"
ELEMENT_CELLS = 0.78
PLAIN = (230, 230, 230)
LATTICE = 1024 / 1020  # source 102 px cells -> binder 102.4 px cells
ANCHOR_Z = 0.30  # of the robot's size: inside the chassis/shell
PROPS = ("Rack beam", "Rack upright", "Stock carton", "Pallet deck", "Floor lane paint")
CLEAR = 0.25  # world units every prop keeps from the grid footprint
PROMPT_RULES = [
    ("The scene shows a 10x10 grid with",
     "A warehouse floor is painted with a 10x10 grid of lanes, with"),
    ("a green start square (containing an orange circular agent)",
     "a green painted start square (containing an orange warehouse robot)"),
    ("a red end square", "a red painted end square"),
    ("multiple rectangular blocks", "several squares painted in other colors"),
    ("the agent", "the robot"),
    ("all colored blocks", "all of these colored squares"),
    ("every colored block", "every one of these colored squares"),
]  # fmt: skip


def to_lattice(x: float, y: float) -> list[float]:
    """Source canvas point -> the binder's 102.4 px lattice."""
    return [round(x * LATTICE, 3), round(y * LATTICE, 3)]


def eval_input(rec: TaskRecord) -> dict:
    """The eval binder's ``input.json`` for this record."""
    agent = rec.entity("agent")
    marks = {tuple(e.attrs["cell"]): e.color for e in rec.entities if e.kind == "block"}
    marks[tuple(rec.scene["start"])] = rec.entity("start").color
    marks[tuple(rec.scene["end"])] = rec.entity("end").color
    cells = [
        {"row": r, "col": c, "rgb": list(marks.get((c, r), PLAIN)), "blocked": False}
        for r in range(rec.scene["cells"])
        for c in range(rec.scene["cells"])
    ]
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": [
            {
                "rgb": list(agent.color),
                "path": [to_lattice(s["x"], s["y"]) for s in agent.track],
                "size": None,
            }
        ],
        "regions": [],
        "cells": cells,
        "input_audit": {"cell_path": [[r, c] for c, r in rec.answer["route"]]},
    }


def register_environment() -> None:
    """``warehouse_floor`` with the back wall (and so the racks) set back behind the grid."""
    import stage as st

    if ENV not in st.ENVIRONMENTS:
        st.ENVIRONMENTS[ENV] = dict(st.ENVIRONMENTS["warehouse_floor"], wall_y=WALL_Y)


def clear_grid(bounds: tuple[float, float, float, float]) -> dict:
    """Move or remove props on the grid footprint; raise if one still overlaps it."""
    import bpy

    x0, y0, x1, y1 = bounds
    moved, removed = [], []
    for ob in list(bpy.data.objects):
        if ob.name.startswith("Floor lane paint") and x0 - CLEAR < ob.location.x < x1 + CLEAR:
            removed.append(ob.name)
            bpy.data.objects.remove(ob, do_unlink=True)
        elif ob.name.startswith("Pallet deck"):
            ob.location.x = x1 + CLEAR + ob.dimensions.x / 2 + 0.4
            moved.append(ob.name)
    bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if not ob.name.startswith(PROPS) or ob.type != "MESH":
            continue
        xs = [(ob.matrix_world @ v.co).x for v in ob.data.vertices]
        ys = [(ob.matrix_world @ v.co).y for v in ob.data.vertices]
        if (
            min(xs) < x1 + CLEAR
            and max(xs) > x0 - CLEAR
            and min(ys) < y1 + CLEAR
            and (max(ys) > y0 - CLEAR)
        ):
            raise ValueError(f"prop {ob.name} overlaps the grid footprint")
    return {"moved": moved, "removed": removed}


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    card = dict(
        cards["cards"][CARD],
        element_cells=ELEMENT_CELLS,
        environment=ENV,
        waypoint_style=WAYPOINT_STYLE,
    )
    register_environment()
    P = eval_input(rec)
    cam, framing = generic.build(P, card)
    import bpy
    import render_any as ra

    corners = [generic.world_xy(0, 0), generic.world_xy(1024, 1024)]
    bounds = (
        min(c[0] for c in corners),
        min(c[1] for c in corners),
        max(c[0] for c in corners),
        max(c[1] for c in corners),
    )
    props = clear_grid(bounds)
    robot = bpy.data.objects["Element 0"]
    size = ELEMENT_CELLS * 102.4 * ra.S  # the robot's footprint side in world units
    track = rec.entity("agent").track

    def anchor(f: int) -> tuple[float, float, float]:
        x, y = generic.world_xy(*to_lattice(track[f]["x"], track[f]["y"]))
        return (x, y, ANCHOR_Z * size)

    return Built(
        camera=cam,
        entity_objects={"agent": [robot]},
        anchors={"agent": anchor},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "environment": ENV,
            "wall_y": WALL_Y,
            "framing": framing,
            "grid_bounds": [round(v, 3) for v in bounds],
            "props": props,
            "identity_entities": ["agent"],
            "element_cells": ELEMENT_CELLS,
            "waypoint_style": WAYPOINT_STYLE,
        },
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
    )
