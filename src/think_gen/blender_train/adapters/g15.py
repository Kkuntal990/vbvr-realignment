"""G-15 grid, avoid obstacles: move the agent from start to end by a shortest path.

Facts fitted 2026-11-16 on 200 staged clips:

* cells are 102 px; parameters are ``[col, row]``;
* the route is the generator's BFS with neighbour order left, up, down, right: it
  reproduces the tracked route of 200/200 clips, so routes need no video even though
  ~80 % of clips have several shortest paths (``tied_routes`` flag);
* the agent holds for 10 frames, moves one cell per 5 frames at constant speed along the
  cell-centre polyline, then holds for 10 frames: ``frames = 20 + 5 * moves`` (200/200).
"""

from __future__ import annotations

from think_gen.blender_train.adapters.grid import (
    CELL,
    N,
    bfs_path,
    centre,
    count_shortest,
    positions,
)
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-15"
FPS = 16.0
HOLD, PER_CELL = 10, 5
BFS_ORDER = "LUDR"
BACKGROUND = (251, 253, 250)
GRID = (196, 198, 195)
START, END, AGENT, OBSTACLE = (0, 98, 252), (251, 48, 46), (253, 199, 0), (0, 0, 0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-15 record."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    obstacles = [tuple(o) for o in p["obstacles"]]
    path = bfs_path(start, end, obstacles, BFS_ORDER)
    moves = len(path) - 1
    frames = 2 * HOLD + PER_CELL * moves
    pos = positions(path, frames, HOLD, HOLD + PER_CELL * moves)
    sq = {"w": CELL - 8, "h": CELL - 8}
    ents = [
        Entity(
            "grid",
            "floor_grid",
            "static",
            Geom("grid", {"rows": N, "cols": N, "cell": CELL, "origin": [0, 0]}),
            GRID,
            constant_track(frames, x=512, y=512),
        ),
        Entity("start", "start_cell", "marker", Geom("rect", sq), START,
               constant_track(frames, x=centre(start)[0], y=centre(start)[1])),
        Entity("end", "goal_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1])),
    ]  # fmt: skip
    for i, c in enumerate(obstacles):
        x, y = centre(c)
        ents.append(
            Entity(
                f"obstacle_{i}",
                "obstacle",
                "marker",
                Geom("cross", {"size": 71, "width": 5}),
                OBSTACLE,
                constant_track(frames, x=x, y=y),
                attrs={"cell": list(c)},
            )
        )
    ents.append(
        Entity(
            "agent",
            "agent",
            "task",
            Geom("circle", {"r": 34}),
            AGENT,
            [state(x, y) for x, y in pos],
            answer_dependent=True,
        )
    )
    ties = count_shortest(start, end, obstacles)
    flags = ["tied_routes"] if ties > 1 else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"route": [list(c) for c in path], "moves": moves, "shortest_paths": ties},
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
