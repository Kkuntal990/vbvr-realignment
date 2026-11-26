"""G-18 grid shortest path: move the agent from the start square to the end square.

The grid is empty (no obstacles, no waypoints): parameters are ``start``, ``end`` (both
``[col, row]``, i.e. ``[x, y]``) and three distinct hex colours from a 7-colour palette.

Facts measured 2026-11-21 on the 200 staged clips (``outputs/omni-train/train-r1/source``):

* canvas 1024^2 at 16 fps; background (249, 254, 248); black grid lines 2 px wide at
  ``x, y = 102 k`` (k = 0..10), so cells are 102 px and cell centres ``51 + 102 i``
  (same lattice as G-15, :mod:`.grid`);
* start and end squares are filled cells about 98 px wide; the agent is a filled disc of
  radius 34 drawn over them; both squares keep their colour for the whole clip (the agent
  covers the end square on arrival);
* the route is horizontal first, then vertical (the v8 prompt states it). The 1M route
  check (``outputs/vbvr-1m/hf/route_check/G-18_routes.json``, video tracker on all 10,000
  clips, 2026-11-10) found every clip ``ok`` and shortest, and all 8,257 clips with
  several shortest routes took the horizontal-then-vertical one (0 violations); the
  1,743 others are straight. No clip of G-18 is in ``outputs/vbvr-1m/hf/flagged_clips.csv``;
* timing as G-15: hold 10 frames, one cell per 5 frames at constant speed along the
  cell-centre polyline (tracked centroid within 1 px of the model on every frame), hold
  10 frames: ``frames = 20 + 5 * moves`` with ``moves = |dx| + |dy|`` (200/200 clips).

Parameter ranges over all 10,000 clips: moves 1..18 (straight routes 1,743); start, end
and agent colours always pairwise distinct.
"""

from __future__ import annotations

from think_gen.blender_train.adapters.grid import CELL, N, centre, positions
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import (
    Entity,
    Geom,
    TaskRecord,
    constant_track,
    rgb,
    state,
)

FAMILY = "G-18"
FPS = 16.0
HOLD, PER_CELL = 10, 5
BACKGROUND = (249, 254, 248)
GRID = (0, 0, 0)
SQUARE = 98.0
AGENT_R = 34.0

Cell = tuple[int, int]


def h_first_path(start: Cell, end: Cell) -> list[Cell]:
    """The source route: all horizontal steps first, then all vertical steps."""
    (x, y), (ex, ey) = start, end
    path = [(x, y)]
    while x != ex:
        x += 1 if ex > x else -1
        path.append((x, y))
    while y != ey:
        y += 1 if ey > y else -1
        path.append((x, y))
    return path


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-18 record."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    path = h_first_path(start, end)
    moves = len(path) - 1
    frames = 2 * HOLD + PER_CELL * moves
    pos = positions(path, frames, HOLD, HOLD + PER_CELL * moves)
    sq = {"w": SQUARE, "h": SQUARE}
    ents = [
        Entity(
            "grid",
            "floor_grid",
            "static",
            Geom("grid", {"rows": N, "cols": N, "cell": CELL, "origin": [0, 0]}),
            GRID,
            constant_track(frames, x=512, y=512),
        ),
        Entity("start", "start_cell", "marker", Geom("rect", sq), rgb(p["start_color"]),
               constant_track(frames, x=centre(start)[0], y=centre(start)[1]),
               attrs={"cell": list(start)}),
        Entity("end", "goal_cell", "marker", Geom("rect", sq), rgb(p["end_color"]),
               constant_track(frames, x=centre(end)[0], y=centre(end)[1]),
               attrs={"cell": list(end)}),
        Entity("agent", "agent", "task", Geom("circle", {"r": AGENT_R}), rgb(p["agent_color"]),
               [state(x, y) for x, y in pos], answer_dependent=True),
    ]  # fmt: skip
    dx, dy = abs(end[0] - start[0]), abs(end[1] - start[1])
    flags = ["h_then_v_tiebreak"] if dx and dy else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"route": [list(c) for c in path], "moves": moves, "corner": dx > 0 and dy > 0},
        background=BACKGROUND,
        scene={"cells": N, "cell_px": CELL, "start": list(start), "end": list(end)},
        events=[
            {"frame": HOLD, "type": "move_start"},
            {"frame": HOLD + PER_CELL * moves, "type": "arrive"},
        ]
        + [
            {"frame": HOLD + PER_CELL * k, "type": "cell", "cell": list(path[k])}
            for k in range(1, moves)
        ],
        flags=flags,
    )
