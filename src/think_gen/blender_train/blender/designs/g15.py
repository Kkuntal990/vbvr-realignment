"""G-15 training design: the eval "After-hours pool cleaner" (card ``G-15-S1``).

Transferred unchanged: the eval card (``pool_deck`` environment, ``robots`` kit, 44 deg
perspective camera, fill 0.70, agent at 0.62 of a cell, tape waypoints) run through the
eval's own generic binder (:mod:`.generic`). Only the input changes: instead of state
recovered from the abstract video, ``input.json`` is synthesised from the task record
(agent path per frame, 100 cells with start / goal colours and blocked flags, and the
route in ``input_audit.cell_path``, ``[row, col]`` as the binder expects).

Known limits carried over from the eval design (owner-accepted): obstacles render as grey
blocks and the setting reads as a pale tiled room. No nuisance variation yet: the generic
binder has no seed, so every clip shares one room and light.
"""

from __future__ import annotations

import json
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-15"
VERSION = "g15-v2"
CARD = "G-15-S1"
ELEMENT_CELLS = 0.78
PLAIN = (230, 230, 230)
PROMPT_RULES = [
    ("The scene shows a 10x10 grid", "A tiled pool deck is marked out as a 10x10 grid"),
    ("a yellow circular agent", "a yellow pool-cleaning robot"),
    ("multiple black X marks indicating obstacles", "grey blocks standing on some cells"),
    ("the agent", "the robot"),
    ("cells marked with black X obstacles", "cells holding a grey block"),
]


def eval_input(rec: TaskRecord) -> dict:
    """The eval binder's ``input.json`` for this record."""
    agent = rec.entity("agent")
    start, end = rec.scene["start"], rec.scene["end"]
    blocked = {tuple(e.attrs["cell"]) for e in rec.entities if e.kind == "obstacle"}
    cells = []
    for row in range(rec.scene["cells"]):
        for col in range(rec.scene["cells"]):
            rgb = PLAIN
            if [col, row] == start:
                rgb = rec.entity("start").color
            elif [col, row] == end:
                rgb = rec.entity("end").color
            cells.append(
                {"row": row, "col": col, "rgb": list(rgb), "blocked": (col, row) in blocked}
            )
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
                "path": [[s["x"], s["y"]] for s in agent.track],
                "size": None,
            }
        ],
        "regions": [],
        "cells": cells,
        "input_audit": {"cell_path": [[c, r][::-1] for c, r in rec.answer["route"]]},
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    # Deviation from the eval card (documented): the robot is drawn at 0.78 of a cell, not
    # 0.62. At the training resolution (512^2) the eval size spans 20-23 px, under the
    # verifier's 24 px legibility floor (defect class 3: "mover tiny").
    card = dict(cards["cards"][CARD], element_cells=ELEMENT_CELLS)
    P = eval_input(rec)
    cam, framing = generic.build(P, card)
    import bpy

    agent = bpy.data.objects["Element 0"]
    track = rec.entity("agent").track

    def anchor(f: int) -> tuple[float, float, float]:
        x, y = generic.world_xy(track[f]["x"], track[f]["y"])
        return (x, y, 0.15)

    prompt = phrase_map(rec.prompt, PROMPT_RULES)
    return Built(
        camera=cam,
        entity_objects={"agent": [agent]},
        anchors={"agent": anchor},
        prompt=prompt,
        audit={"card": CARD, "framing": framing, "identity_entities": ["agent"]},
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
    )
