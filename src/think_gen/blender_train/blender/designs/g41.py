"""G-41 training design: the eval "Wooden number puzzle" (card ``G-41-S1``, ``number_board``).

Transferred unchanged: the eval builder ``review_dynamics.number_board_scene`` (maple
workbench, walnut puzzle-board frame, sixteen bevelled cream tiles with the cost engraved
in black, green START and red GOAL tiles with their captions, a turned yellow wooden pawn
standing below the number so it stays readable, top-down orthographic camera) run through
:mod:`.review`. ``P`` is synthesised from the record: ``costs`` = the parameter grid
(``grid[row][col]``, tile (r, c) at world (-4.5 + 3c, 4.5 - 3r)) and the pawn's canvas path
per frame from the record's cell track (the builder maps it back with ``int(q / 256)``).

Deviations from the eval card, each for a stated reason:

* **Pawn enlarged ``PAWN_SCALE`` x** about its foot. The eval pawn's foot is 0.66 world
  units across, 24 px at 512^2 under this camera (14.05 units across the frame), exactly at
  the verifier's 24 px legibility floor (defect class 3, as G-15 / G-18); x1.5 gives 36 px
  and still stands clear of the number (foot top 0.05 below the tile centre, numerals from
  ~0.3 above it) and inside the tile.
* **Render cost** (plan Appendix A: 262 s per clip at eval). The eval run declared
  ``frame_cache = "all"`` (``review_closeups.render`` then renders every frame: 180 Cycles
  renders at 1024^2 / 96 spp for a pawn that occupies 15 positions). The pawn jumps cell to
  cell and nothing else moves, so :func:`build` returns a ``state_key`` = the pawn's cell:
  15 renders per 91-frame clip. Geometry and samples are unchanged (look unchanged).

Prompt: the v8 text is constant over all 10,000 clips; :data:`PROMPT_RULES` maps it to the
r2 eval prompt's vocabulary (tiles, START / GOAL, pawn). No nuisance variation yet.
"""

from __future__ import annotations

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-41"
VERSION = "g41-v1"
CARD = "G-41-S1"
CELL_PX = 256
PITCH = 3.0  # world units between tile centres (builder)
PAWN_DY = -0.45  # builder: pawn below the tile centre so the number stays visible
PAWN_Z = 0.36
PAWN_TOP = 0.95  # head top above the pawn root (0.71 + 0.24), unscaled
PAWN_SCALE = 1.5
TILE_TOP = 0.35
PROMPT_RULES = [
    ("a 4x4 grid with cost values displayed in each cell",
     "a 4x4 wooden puzzle board with a cost value engraved on each tile"),
    ("a green start cell (containing a yellow Pac-Man agent)",
     "a green START tile (holding a yellow pawn)"),
    ("a red goal cell at the bottom-right", "a red GOAL tile at the bottom-right"),
    ("Starting from the green start cell, the agent",
     "Starting from the green START tile, the pawn"),
    ("adjacent cells", "adjacent tiles"),
    ("any cell more than once", "any tile more than once"),
    ("Move the agent to the red goal cell", "Move the pawn to the red GOAL tile"),
    ("cells visited along the path", "tiles visited along the path"),
]  # fmt: skip


def tile_xy(cell: list[int]) -> tuple[float, float]:
    """World centre of tile ``[row, col]`` (builder layout)."""
    r, c = cell
    return (-4.5 + PITCH * c, 4.5 - PITCH * r)


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    agent = rec.entity("agent")
    path = [[c * CELL_PX + CELL_PX / 2, r * CELL_PX + CELL_PX / 2] for r, c in
            (s["cell"] for s in agent.track)]  # fmt: skip
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "costs": rec.scene["costs"],
        "objects": [{"path": path}],
        "route": rec.answer["route"],
        "checks": {"cost": rec.answer["cost"], "max_cost": rec.answer["max_cost"]},
    }


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - DesignContext -> Built (bpy-only)
    """Build the scene for one record."""
    import bpy

    from think_gen.blender_train.blender.common import Built, phrase_map
    from think_gen.blender_train.blender.designs import review

    P = eval_input(rec)
    cam, audit = review.build(P, review.card(CARD))
    pawn = bpy.data.objects["Yellow puzzle pawn"]
    pawn.scale = (PAWN_SCALE,) * 3
    tiles = [o for o in bpy.data.objects if o.name.startswith("Numbered puzzle tile")]
    if len(tiles) != 16:
        raise RuntimeError(f"builder made {len(tiles)} tiles")

    def tile_at(cell: list[int]):  # noqa: ANN202
        x, y = tile_xy(cell)
        return min(tiles, key=lambda o: (o.location.x - x) ** 2 + (o.location.y - y) ** 2)

    start, goal = tile_at([0, 0]), tile_at([3, 3])
    bpy.context.view_layer.update()
    track = rec.entity("agent").track

    def pawn_anchor(f: int) -> tuple[float, float, float]:
        x, y = tile_xy(track[f]["cell"])
        return (x, y + PAWN_DY, PAWN_Z + PAWN_SCALE * PAWN_TOP)

    def tile_anchor(cell: list[int]):  # noqa: ANN202
        x, y = tile_xy(cell)
        # Right of the pawn and below the number: bare tile surface on every frame.
        return lambda f: (x + 1.0, y - 0.3, TILE_TOP)

    pawn_parts = [pawn, *pawn.children_recursive]
    return Built(
        camera=cam,
        entity_objects={"agent": [pawn], "start": [start], "goal": [goal]},
        anchors={"agent": pawn_anchor, "start": tile_anchor([0, 0]), "goal": tile_anchor([3, 3])},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={
            "agent": [o for o in pawn_parts if o.type == "MESH"],
            "start": [start],
            "goal": [goal],
        },
        audit={
            "card": CARD,
            "identity_entities": ["agent", "start", "goal"],
            "pawn_scale": PAWN_SCALE,
            "route": audit.get("route"),
            "camera_plane": audit.get("camera_plane"),
            "hdri": audit.get("hdri"),
        },
        state_key=lambda f: "cell:%d,%d" % tuple(track[f]["cell"]),
    )
