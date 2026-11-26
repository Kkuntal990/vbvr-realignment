"""G-13 training design: the eval "Hospital specimen courier" (card ``G-13-S1``).

Transferred unchanged: the eval card (``hospital_service_room`` environment with the walls
set back and the supply cart parked off the grid, ``robots`` kit, 44 deg perspective
camera, fill 0.66, ``max_span`` 24 so the 10 x 10 lane grid stays inside the room, painted
``pad`` bays with the stop numbers painted on them) run through the eval's own generic
binder (:mod:`.generic`). Only the input changes: ``input.json`` is synthesised from the
task record (robot path per frame, 100 cells with start / end / number colours, and the
route in ``input_audit.cell_path``, ``[row, col]``).

The binder numbers the stops by their first visit along ``cell_path``. The adapter's route
never steps on a later number before its turn (that is the generator's rule, 200/200), so
the painted numerals are the parameter numbers; :func:`build` re-derives them with the
binder's own ``waypoint_roles`` and refuses the clip if they ever differ.

Deviations from the eval card (each for a stated reason):

* **Robot at 0.86 of a cell, not 0.62; pads at 0.92, not 0.84.** The room-fitted span puts
  the far row well back: at G-15's 0.78 the robot spans 23 px on row 0 at 512^2
  (g13-probe1, clip 00003269), under the verifier's 24 px floor (defect class 3, "mover
  tiny"). The pads grow with it so the green start / red end / yellow rim still shows
  around the robot standing on them; numerals keep their eval size.
* **Source lattice.** The binder's lattice is 102.4 px per cell (1024 / 10); the source
  draws 102 px cells. Path points are mapped through ``q * 1024 / 1020`` so the robot
  stops on the pad centres the binder paints (up to 0.04 cell off at the far columns
  otherwise).

The span is fixed: every G-13 clip uses the full 10 x 10 lattice, so the room-fitted
``max_span`` 24 gives one calibration and one camera for all 10,000 clips (plan
Appendix A "room-fitted span"). No nuisance variation yet (same as the pathfinder
designs): the generic binder has no seed.
"""

from __future__ import annotations

import json
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-13"
VERSION = "g13-v2"
CARD = "G-13-S1"
ELEMENT_CELLS = 0.86
PAD_CELLS = 0.92
EVAL_PAD_CELLS = 0.84  # kits.waypoint(style="pad")
PADS = ("Start pad", "Goal pad", "Stop pad")
PLAIN = (230, 230, 230)
LATTICE = 1024 / 1020  # source 102 px cells -> binder 102.4 px cells
ANCHOR_Z = 0.30  # of the robot's size: inside the chassis/shell
PROMPT_RULES = [
    ("The scene shows a 10x10 grid with",
     "A hospital service-room floor is painted with a 10x10 grid of lanes, with"),
    ("green start point", "green start pad"),
    ("red end point", "red end pad"),
    ("yellow cells marked with numbers", "yellow pads painted with the numbers"),
    ("An orange circular agent", "An orange courier robot"),
    ("The agent", "The robot"),
    ("the agent", "the robot"),
    ("numbered yellow cells", "numbered yellow pads"),
    ("numbered cells", "numbered pads"),
]  # fmt: skip


def to_lattice(x: float, y: float) -> list[float]:
    """Source canvas point -> the binder's 102.4 px lattice."""
    return [round(x * LATTICE, 3), round(y * LATTICE, 3)]


def eval_input(rec: TaskRecord) -> dict:
    """The eval binder's ``input.json`` for this record."""
    agent = rec.entity("agent")
    marks = {tuple(rec.scene["start"]): rec.entity("start").color,
             tuple(rec.scene["end"]): rec.entity("end").color}  # fmt: skip
    for e in rec.entities:
        if e.kind == "numbered_cell":
            marks[tuple(e.attrs["cell"])] = e.color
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


def check_numbers(P: dict, rec: TaskRecord) -> dict:
    """The binder's stop labels must equal the parameter numbers; returns the role map."""
    import render_any as ra

    roles = ra.waypoint_roles(P, ra.lattice(P))
    for e in rec.entities:
        if e.kind != "numbered_cell":
            continue
        c, r = e.attrs["cell"]
        got = roles.get((r, c), {})
        if got.get("role") != "stop" or got.get("label") != str(e.attrs["number"]):
            raise ValueError(f"{rec.clip_id}: cell {(c, r)} labelled {got}, want {e.id}")
    for eid, role in (("start", "start"), ("end", "goal")):
        c, r = rec.scene[eid]
        if roles.get((r, c), {}).get("role") != role:
            raise ValueError(f"{rec.clip_id}: {eid} cell labelled {roles.get((r, c))}")
    return roles


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    card = dict(cards["cards"][CARD], element_cells=ELEMENT_CELLS)
    P = eval_input(rec)
    roles = check_numbers(P, rec)
    cam, framing = generic.build(P, card)
    import bpy
    import render_any as ra

    pads = [o for o in bpy.data.objects if o.name.startswith(PADS)]
    if len(pads) != 5:
        raise RuntimeError(f"{rec.clip_id}: binder made {len(pads)} pads, want 5")
    for o in pads:  # pads grow with the robot so a coloured rim stays visible around it
        o.scale.x *= PAD_CELLS / EVAL_PAD_CELLS
        o.scale.y *= PAD_CELLS / EVAL_PAD_CELLS
    bpy.context.view_layer.update()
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
            "framing": framing,
            "identity_entities": ["agent"],
            "element_cells": ELEMENT_CELLS,
            "stop_labels": {f"{r},{c}": v["label"] for (r, c), v in roles.items()},
        },
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
    )
