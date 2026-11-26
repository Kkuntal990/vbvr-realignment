"""G-17 grid, avoid the red blocks: move the agent from the blue start to the green end.

Facts fitted 2026-11-23 on the staged source clips (``scripts/blender_train/g17_fit.py``):

* drawing: cells are 102 px, parameters are ``[col, row]``; start, end and every obstacle
  are filled squares inset 4 px (94 px): blue start ``(0, 98, 252)``, green end
  ``(0, 253, 0)``, red obstacles ``(251, 0, 0)``; grid lines ``(196, 198, 195)`` on
  ``(251, 253, 250)``; the agent is a yellow ``(252, 198, 0)`` disc of radius 34 (the v8
  prompt no longer names its colour or shape). This is G-15's generator with red squares
  in place of black X marks and a green instead of a red goal.
* route: the generator's BFS with neighbour order left, up, down, right around the
  obstacles (G-15's order). Tracked on the 200 staged clips: 199 / 199 decoded routes
  reproduced, including all 16 detour clips (L,D,U,R next best at 198; every other order
  <= 161); clip 00000231 failed to decode in the fit pod and passes G1. 169 of 200 clips
  have several shortest paths (``tied_routes`` flag), so the order is load-bearing.
  Unlike G-14 (A*), a plain BFS matches the detours here.
* timing: hold 10 frames, one cell per 5 frames at constant speed along the cell-centre
  polyline, hold 10 frames: ``frames = 20 + 5 * moves`` (199 / 199 frame counts; tracked
  centre within 3 px of the record on every frame, median 0.69 px).
* 5-12 obstacles per clip; start, end and obstacles never share a cell (10,000 / 10,000).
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

FAMILY = "G-17"
FPS = 16.0
HOLD, PER_CELL = 10, 5
BFS_ORDER = "LUDR"
BACKGROUND = (251, 253, 250)
GRID = (196, 198, 195)
START, END, AGENT, OBSTACLE = (0, 98, 252), (0, 253, 0), (252, 198, 0), (251, 0, 0)
AGENT_R = 34
CELL_INSET = 4


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-17 record."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    obstacles = [tuple(o) for o in p["obstacles"]]
    path = bfs_path(start, end, obstacles, BFS_ORDER)
    moves = len(path) - 1
    frames = 2 * HOLD + PER_CELL * moves
    pos = positions(path, frames, HOLD, HOLD + PER_CELL * moves)
    sq = {"w": CELL - 2 * CELL_INSET, "h": CELL - 2 * CELL_INSET}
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
               constant_track(frames, x=centre(start)[0], y=centre(start)[1]),
               attrs={"cell": list(start)}),
        Entity("end", "goal_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1]),
               attrs={"cell": list(end)}),
    ]  # fmt: skip
    for i, c in enumerate(obstacles):
        x, y = centre(c)
        ents.append(
            Entity(
                f"obstacle_{i}",
                "obstacle",
                "marker",
                Geom("rect", sq),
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
            Geom("circle", {"r": AGENT_R}),
            AGENT,
            [state(x, y) for x, y in pos],
            answer_dependent=True,
        )
    )
    ties = count_shortest(start, end, obstacles)
    manhattan = abs(start[0] - end[0]) + abs(start[1] - end[1])
    flags = ["tied_routes"] if ties > 1 else []
    if moves > manhattan:
        flags.append("detour")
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
        scene={
            "cells": N,
            "cell_px": CELL,
            "start": list(start),
            "end": list(end),
            "obstacles": [list(c) for c in obstacles],
        },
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
