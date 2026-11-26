"""G-16 grid go through blocks: reach the red end after visiting every coloured block.

Facts fitted 2026-11-21 on the 200 staged clips (agent tracked per frame, every rule
below checked against every tracked route; ``scripts/blender_train/g13_fit.py --family G-16``):

* **convention:** parameters are ``[row, col]`` (start, end and every block position),
  unlike G-13 / G-15. Read off the pixels (the agent's first-frame cell) and asserted by
  G1 on every clip; the audit's ``[x, y]`` note is wrong.
* cells are 102 px; grid lines 4 px ``(178, 180, 177)`` on ``(251, 253, 250)``; start
  ``(0, 198, 0)``, end ``(241, 65, 52)`` and the blocks (parameter colour) are 95 px squares
  centred in their cells; the agent is an orange ``(252, 162, 0)`` disc of radius 25.
* **visiting order:** the generator enumerates permutations of ``blocks`` (parameter list
  order) and keeps the LAST one of minimal Manhattan length start -> blocks -> end. The
  recorded ``order`` field is the FIRST such permutation, so on tied clips the video visits
  the blocks in a different order than ``order`` says (76 of 200 staged clips); the last
  minimum reproduces 200/200, the ``order`` field 124/200.
* **legs:** BFS with neighbour order right, down, left, up, with the end cell blocked on
  every leg but the last (200/200). Blocks the route passes over on the way are visited
  again when their turn comes (they are stops, not a set). When the end blocks every
  shortest leg the leg detours by two cells (``detour_leg``); the route steps on the end
  early only if the end walls a block in (``crosses_end_early``).
* timing: holds 8 frames (movement shows from frame 9), 4 frames per cell at constant
  speed, holds 8 frames at the end: ``frames = 16 + 4 * moves`` (200/200; re-checked on the
  1,000 balanced-100k clips in ``/outputs/vbvr``: 1,000/1,000, which also confirms the
  route LENGTH, detours included, on clips the rules were not fitted on).
* parameters may list two same-colour blocks on one cell (903 of 10,000): one cell, one
  block entity; the route visits it once per listing (a zero-length leg).
"""

from __future__ import annotations

import itertools

from think_gen.blender_train.adapters.grid import CELL, N, bfs_path, centre, count_shortest
from think_gen.blender_train.adapters.grid import positions as grid_positions
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-16"
FPS = 16.0
BFS_ORDER = "RDLU"
BACKGROUND = (251, 253, 250)
GRID = (178, 180, 177)
START, END, AGENT = (0, 198, 0), (241, 65, 52), (252, 162, 0)
AGENT_R = 25
SQUARE = 95
HOLD_IN, HOLD_OUT, PER_CELL = 8, 8, 4

Cell = tuple[int, int]


def xy(rc: list[int]) -> Cell:
    """Parameter ``[row, col]`` -> grid ``(col, row)``."""
    return int(rc[1]), int(rc[0])


def manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def visit_order(start: Cell, blocks: list[Cell], end: Cell) -> tuple[int, ...]:
    """Last permutation (itertools order over ``blocks``) of minimal Manhattan length."""
    best, best_len = None, None
    for perm in itertools.permutations(range(len(blocks))):
        stops = [start, *(blocks[i] for i in perm), end]
        length = sum(manhattan(a, b) for a, b in zip(stops, stops[1:]))
        if best_len is None or length <= best_len:
            best, best_len = perm, length
    return best  # type: ignore[return-value]


def route(start: Cell, stops: list[Cell], end: Cell) -> tuple[list[Cell], list[int], bool]:
    """Cell route through ``stops`` to ``end``; returns (route, detour legs, crossed end)."""
    path = [start]
    detours = []
    crossed = False
    targets = [*stops, end]
    for i, b in enumerate(targets):
        a = path[-1]
        last = i == len(targets) - 1
        blocked = set() if last or end in (a, b) else {end}
        try:
            leg = bfs_path(a, b, blocked, BFS_ORDER)
        except ValueError:
            leg = bfs_path(a, b, set(), BFS_ORDER)
        if len(leg) - 1 > manhattan(a, b):
            detours.append(i)
        if not last and end in leg[1:]:
            crossed = True
        path += leg[1:]
    return path, detours, crossed


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-16 record."""
    p = clip.parameters
    start, end = xy(p["start"]), xy(p["end"])
    blocks = [xy(b["position"]) for b in p["blocks"]]
    perm = visit_order(start, blocks, end)
    stops = [blocks[i] for i in perm]
    path, detours, crossed = route(start, stops, end)
    moves = len(path) - 1
    frames = HOLD_IN + PER_CELL * moves + HOLD_OUT
    move_start = HOLD_IN
    move_end = move_start + PER_CELL * moves
    pos = grid_positions(path, frames, move_start, move_end)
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
        Entity("start", "start_cell", "marker", Geom("rect", sq), START,
               constant_track(frames, x=centre(start)[0], y=centre(start)[1])),
        Entity("end", "end_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1])),
    ]  # fmt: skip
    seen: dict[Cell, int] = {}
    for i, (b, c) in enumerate(zip(p["blocks"], blocks)):
        if c in seen:
            continue  # a second listing on the same cell: drawn once
        seen[c] = i
        x, y = centre(c)
        ents.append(
            Entity(
                f"block_{len(seen) - 1}",
                "block",
                "marker",
                Geom("rect", sq),
                tuple(int(v) for v in b["color"]),
                constant_track(frames, x=x, y=y),
                attrs={"cell": list(c), "color_name": b["color_name"], "order": b["order"]},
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
    stop_seq = [start, *stops, end]
    ties = 1
    for a, b in zip(stop_seq, stop_seq[1:]):
        ties *= max(count_shortest(a, b, []), 1)
    recorded = [xy(b["position"]) for b in sorted(p["blocks"], key=lambda b: b["order"])]
    flags = []
    if ties > 1:
        flags.append("tied_routes")
    if stops != recorded:
        flags.append("order_field_differs")
    if detours:
        flags.append("detour_leg")
    if crossed:
        flags.append("crosses_end_early")
    if len(seen) < len(blocks):
        flags.append("shared_block_cell")
    arrive, j = [], 0
    for s in stop_seq[1:]:
        j = j if path[j] == s else next(i for i in range(j + 1, len(path)) if path[i] == s)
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
            "visit_order": [list(c) for c in stops],
            "stop_steps": arrive,
            "detour_legs": detours,
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "convention": "row_col",
            "start": list(start),
            "end": list(end),
            "blocks": [list(c) for c in seen],
        },
        events=[
            {"frame": move_start, "type": "move_start"},
            {"frame": move_end, "type": "arrive"},
        ]
        + [
            {"frame": move_start + PER_CELL * a, "type": "stop", "cell": list(stop_seq[i + 1])}
            for i, a in enumerate(arrive[:-1])
        ],
        flags=flags,
    )
