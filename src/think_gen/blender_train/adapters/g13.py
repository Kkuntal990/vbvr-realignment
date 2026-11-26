"""G-13 grid number sequence: visit the yellow cells 1, 2, 3 in order, then the red end.

Facts fitted 2026-11-21 on the 200 staged clips (agent tracked per frame, then the rule
below checked against every tracked route, ``scripts/blender_train/g13_fit.py --family
G-13``); the frame-count formula was re-checked on the 1,000 clips of the balanced 100k
(``/outputs/vbvr``): 1,000/1,000, including the 72-frame 13-move case and padded 9-12-move
clips, neither of which the staged 200 cover well.

* cells are 102 px, parameters are ``[col, row]`` (``[x, y]``); start and end are whole
  cells (green ``(0, 255, 0)``, red ``(251, 0, 0)``), numbered cells are yellow
  ``(253, 254, 0)`` with a black numeral, grid lines 2 px ``(149, 151, 148)`` on
  ``(251, 253, 250)``; the agent is an orange ``(253, 163, 0)`` disc of radius 34.
* route: each leg (start -> 1 -> 2 -> 3 -> end) is the generator's BFS with neighbour
  order down, right, up, left, with the numbered cells still to be visited *after* the
  leg's target treated as blocked. This reproduces 200/200 tracked routes. When a later
  number sits on every shortest leg the route detours by two cells (``detour_leg`` flag);
  the agent never steps on a later number before its turn.
* timing: constant speed through cell centres, ``k`` frames per cell with ``k = 4`` for
  up to 17 moves, 3 for 18-20 and 2 above. Motion ``k * moves`` frames; the clip holds
  ``h`` frames before and after, ``h = 10`` unless the motion is at most 50 frames, in
  which case the clip is padded to 80 frames (``h = (80 - motion) / 2``). The first
  movement shows on frame ``h``; ``frames = 2 h + k * moves``.
* the numerals are not rasterised: numbered cells are marked ``outlined`` so G1 accepts
  dark pixels inside them (the numeral is a parameter, not recovered state).
"""

from __future__ import annotations

from think_gen.blender_train.adapters.grid import CELL, N, bfs_path, centre, count_shortest
from think_gen.blender_train.adapters.grid import positions as grid_positions
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-13"
FPS = 16.0
BFS_ORDER = "DRUL"
BACKGROUND = (251, 253, 250)
GRID = (149, 151, 148)
START, END, NUMBER, AGENT = (0, 255, 0), (251, 0, 0), (253, 254, 0), (253, 163, 0)
AGENT_R = 34
PAD_FRAMES, PAD_MAX_MOTION, HOLD = 80, 50, 10


def per_cell(moves: int) -> int:
    """Frames per cell: 4 up to 17 moves, 3 for 18-20, 2 above."""
    return 4 if moves <= 17 else 3 if moves <= 20 else 2


def timing(moves: int) -> tuple[int, int, int]:
    """``(frames, hold, per_cell)`` for a route of ``moves`` cells."""
    k = per_cell(moves)
    motion = k * moves
    hold = (PAD_FRAMES - motion) // 2 if motion <= PAD_MAX_MOTION else HOLD
    return 2 * hold + motion, hold, k


def route(start: tuple, numbers: list[tuple], end: tuple) -> tuple[list[tuple], list[int]]:
    """Full cell route and the indices of the legs that detour around a later number."""
    stops = [start, *numbers, end]
    path = [start]
    detours = []
    for i in range(len(stops) - 1):
        a, b = stops[i], stops[i + 1]
        blocked = {c for c in numbers[i + 1 :] if c not in (a, b)}
        leg = bfs_path(a, b, blocked, BFS_ORDER)
        if len(leg) - 1 > abs(a[0] - b[0]) + abs(a[1] - b[1]):
            detours.append(i)
        path += leg[1:]
    return path, detours


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-13 record."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    nums = sorted(p["number_positions"], key=lambda n: n["number"])
    cells = [tuple(n["position"]) for n in nums]
    path, detours = route(start, cells, end)
    moves = len(path) - 1
    frames, hold, k = timing(moves)
    move_start = hold - 1
    move_end = move_start + k * moves
    pos = grid_positions(path, frames, move_start, move_end)
    sq = {"w": CELL - 2, "h": CELL - 2}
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
        Entity("end", "end_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1])),
    ]  # fmt: skip
    for n, c in zip(nums, cells):
        x, y = centre(c)
        ents.append(
            Entity(
                f"number_{n['number']}",
                "numbered_cell",
                "marker",
                Geom("rect", sq),
                NUMBER,
                constant_track(frames, x=x, y=y),
                attrs={"cell": list(c), "number": int(n["number"]), "outlined": True},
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
    stops = [start, *cells, end]
    ties = 1
    for a, b in zip(stops, stops[1:]):
        ties *= count_shortest(a, b, [])
    flags = []
    if ties > 1:
        flags.append("tied_routes")
    if detours:
        flags.append("detour_leg")
    # Index along the route at which each stop is reached (first visit after the last).
    arrive, j = [], 0
    for s in stops[1:]:
        j = next(i for i in range(j + 1, len(path)) if path[i] == s)
        arrive.append(j)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "route": [list(c) for c in path],
            "moves": moves,
            "stop_steps": arrive,
            "detour_legs": detours,
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "start": list(start),
            "end": list(end),
            "numbers": [list(c) for c in cells],
            "hold": hold,
            "per_cell": k,
        },
        events=[
            {"frame": move_start, "type": "move_start"},
            {"frame": move_end, "type": "arrive"},
        ]
        + [
            {"frame": move_start + k * a, "type": "stop", "number": i + 1}
            for i, a in enumerate(arrive[:-1])
        ],
        flags=flags,
    )
