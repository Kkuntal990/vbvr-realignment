"""G-18 training design: the eval "Shipyard plate transfer" (card ``G-18-S1``, ``route_closeup``).

Transferred unchanged: the eval builder ``review_closeups.route_scene`` (concrete shipyard
apron, worn painted 10 x 10 lane grid, outlined START / DESTINATION bays with black
plaques, plate-transfer trolley in the agent colour carrying three steel plates, crane
runway rails, steel stock and safety bollards outside the grid, ``docklands_01_2k`` HDRI,
64 deg perspective camera at fill 0.88) run through :mod:`.review`. Only the input
changes: ``P`` is synthesised from the task record (100 cells with the start / end colours,
the trolley path per frame, and ``input_audit.cell_path`` in ``[row, col]``).

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Source lattice.** The builder's lattice is 102.4 px per cell (1024 / 10); the source
  draws 102 px cells (centres ``51 + 102 i``). Path points are mapped through
  ``q * 1024 / 1020`` so the trolley stops on the bay centres the builder paints instead
  of up to 0.04 cell off them at the far columns.
* **Whole grid in frame (eval flag ``render_cropped``, all 5 bench clips).** The eval
  camera fitted the route's bounding box plus 1.1 cells, so 3-7 of the 10 rows or
  columns ran off the frame while the prompt says "a 10x10 grid"; the brief requires
  nothing clipped. The camera is fitted with the eval's own ``close_camera`` (same
  elevation, fill and lens) to the full lattice instead, so the framing is one fixed
  view for every clip.
* **Trolley enlarged.** At the full-grid framing a 0.58-cell trolley spans 20-25 px at
  512^2 (computed from the camera), under the verifier's 24 px legibility floor (defect
  class 3, as G-15). The trolley root is scaled by ``TROLLEY_SCALE`` in x and z (wheels
  stay round and on the floor); y is unchanged so the trolley still clears the bay
  plaque, as the eval builder intended ("never a canopy over the mover").
* **Bay outlines thickened** from 0.045 to ``OUTLINE_CELLS`` of a cell: at the full-grid
  framing the eval width is under 2 px, too thin to carry the bay colour at 512^2.

The builder's ``assert`` that exactly a start and a goal are marked (plan Appendix A,
"two-waypoint assert") holds by construction: G-18 has no waypoints and no obstacles in
any of its 10,000 clips (parameters are ``start``, ``end`` and three colours only).

Prompt: the v8 text is constant over all 10,000 clips; :data:`PROMPT_RULES` maps its
abstract nouns to the r2 eval prompt's vocabulary (START / DESTINATION bay, trolley) and
keep the v8 route clause ("horizontally first and then vertically"). No nuisance
variation yet (same as the pathfinder designs): every clip shares the yard and light.
"""

from __future__ import annotations

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-18"
VERSION = "g18-v1"
CARD = "G-18-S1"
PLAIN = (230, 230, 230)
LATTICE = 1024 / 1020  # source 102 px cells -> builder 102.4 px cells
SCALE = 12.0 / 1024  # builder world units per canvas px
CELL_W = 102.4 * SCALE
GRID_BOUNDS = (-6.05, -6.05, 6.05, 6.05, 0.40)
TROLLEY_SCALE = 1.35
OUTLINE_CELLS = 0.08
EVAL_OUTLINE_CELLS = 0.045
PLAQUE_OFFSET = 0.33  # cells below the bay centre (builder constant)
TROLLEY_Z = 0.25
LABELS = {"start": "START", "end": "DESTINATION"}
BODY_PARTS = ("Trolley chassis", "Color identity panel", "Retaining bracket")  # agent enamel
PROMPT_RULES = [
    ("The scene shows a 10x10 grid", "The scene shows a 10x10 grid painted on a shipyard floor"),
    ("a start square (containing a circular agent)",
     "a START bay (containing a plate-transfer trolley)"),
    ("an end square", "a DESTINATION bay"),
    ("the start square", "the START bay"),
    ("the agent", "the trolley"),
    ("the end square", "the DESTINATION bay"),
]  # fmt: skip


def to_lattice(x: float, y: float) -> list[float]:
    """Source canvas point -> the builder's 102.4 px lattice."""
    return [round(x * LATTICE, 3), round(y * LATTICE, 3)]


def world_xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas point -> world xy, as ``route_scene.xy`` maps the lattice point."""
    qx, qy = to_lattice(x, y)
    return (qx - 512) * SCALE, (512 - qy) * SCALE


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    agent = rec.entity("agent")
    start, end = rec.scene["start"], rec.scene["end"]
    cells = []
    for row in range(rec.scene["cells"]):
        for col in range(rec.scene["cells"]):
            rgb = PLAIN
            if [col, row] == start:
                rgb = rec.entity("start").color
            elif [col, row] == end:
                rgb = rec.entity("end").color
            cells.append({"row": row, "col": col, "rgb": list(rgb), "blocked": False})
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


def _bay_parts(label: str) -> list:
    import bpy

    return [o for o in bpy.data.objects if o.name == label or o.name.startswith(label + " ")]


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    from review_closeups import close_camera

    c = review.card(CARD)
    P = eval_input(rec)
    cam, audit = review.build(P, c)
    # Full-grid framing (eval flag render_cropped): refit the eval camera to the lattice.
    bpy.data.objects.remove(cam, do_unlink=True)
    cam = close_camera(GRID_BOUNDS, c["elevation"], c["fill"])
    bpy.context.scene.camera = cam
    trolley = bpy.data.objects["Plate transfer trolley"]
    trolley.scale = (TROLLEY_SCALE, 1.0, TROLLEY_SCALE)
    k = OUTLINE_CELLS / EVAL_OUTLINE_CELLS
    bays = {}
    for eid, label in LABELS.items():
        parts = _bay_parts(label)
        if not parts:
            raise RuntimeError(f"builder made no {label} bay")
        for o in parts:
            if o.name.startswith(label + " side"):
                o.scale.x *= k
            elif o.name.startswith(label + " end"):
                o.scale.y *= k
        bays[eid] = parts
    bpy.context.view_layer.update()
    paint = {
        eid: [o for o in ps if o.name.startswith((f"{LABELS[eid]} side", f"{LABELS[eid]} end"))]
        for eid, ps in bays.items()
    }
    body = [o for o in trolley.children_recursive if o.name.startswith(BODY_PARTS)]
    track = rec.entity("agent").track

    def trolley_anchor(f: int) -> tuple[float, float, float]:
        x, y = world_xy(track[f]["x"], track[f]["y"])
        return (x, y, TROLLEY_Z)

    def bay_anchor(eid: str):
        s = rec.entity(eid).track[0]
        x, y = world_xy(s["x"], s["y"])
        return lambda f: (x, y - PLAQUE_OFFSET * CELL_W, 0.04)

    return Built(
        camera=cam,
        entity_objects={"agent": [trolley], "start": bays["start"], "end": bays["end"]},
        anchors={"agent": trolley_anchor, "start": bay_anchor("start"), "end": bay_anchor("end")},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": body, **paint},
        audit={
            "card": CARD,
            "identity_entities": ["agent", "start", "end"],
            "framing": "full_grid",
            "grid_bounds": list(GRID_BOUNDS),
            "trolley_scale": [TROLLEY_SCALE, 1.0, TROLLEY_SCALE],
            "outline_cells": OUTLINE_CELLS,
            "hdri": audit.get("hdri"),
            "endpoints": audit.get("endpoints"),
            "units_per_px": audit.get("units_per_px"),
        },
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
    )
