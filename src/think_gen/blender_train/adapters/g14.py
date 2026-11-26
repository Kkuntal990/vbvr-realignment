"""G-14 grid colour sequence: visit three coloured cells in the stated order, then the red end.

Facts fitted 2026-11-23 on the staged source clips (purple agent tracked per frame, every
candidate rule checked against every tracked route, ``scripts/blender_train/g14_fit.py``):

* drawing: cells are 102 px, parameters are ``[col, row]`` (``[x, y]``); start, end and
  coloured cells are whole cells inset 2 px each side (98 px squares): green start
  ``(0, 254, 0)``, red end ``(250, 0, 0)``, blue ``(0, 0, 248)``, yellow ``(253, 254, 0)``,
  orange ``(253, 163, 0)`` (the parameters' nominal ``(0, 0, 255)``, ``(255, 255, 0)``,
  ``(255, 165, 0)`` after the codec). Grid lines 2 px ``(196, 198, 195)`` on
  ``(251, 253, 250)``; the agent is a purple ``(127, 0, 126)`` disc of radius 34.
* every clip has exactly three stops, always blue, yellow and orange, in one of the six
  orders (the ``order`` field; the v8 prompt names the same order, 10,000 / 10,000).
* route: each leg (start -> 1 -> 2 -> 3 -> end) is an A* search (Manhattan heuristic,
  neighbours pushed left, up, down, right, equal f popped first-in first-out), with the
  stops still to be visited after the leg's target AND the red end cell treated as blocked
  (the end only while it is not the leg's target). Tracked on the 200 staged clips: this
  rule reproduces 200 / 200 routes (next best: A* that blocks the end only when that is
  free, 198; BFS L,U,D,R from the start or from the goal, 197; any rule that never blocks
  the end, <= 169). On open legs A* equals BFS in the same order; they differ only on
  detour legs, where the source hugs the blocking stop (leaves the line one cell early,
  rejoins at once) and BFS missed 3 of the 6 (00000437, 00001403, 00001825). Frame counts
  200 / 200; tracked centre within 3 px of the record on every frame (median 0.74 px).
  The prompt's "allowed to pass
  through the red end point ... if needed" is the fallback: if blocking the end disconnects
  a leg, the leg is re-run with the end open (``end_passed`` flag, 0 of 10,000 clips). A
  leg longer than its Manhattan distance is a detour (``detour_leg`` flag).
* timing: the G-13 generator's, unchanged (frames per cell ``k = 4`` for up to 17 moves,
  3 for 18-20, 2 above; hold 10 frames, or pad to 80 frames when the motion is at most 50
  frames; ``frames = 2 h + k * moves``; the first movement shows on frame ``h``).
"""

from __future__ import annotations

import heapq
import itertools

from think_gen.blender_train.adapters.grid import CELL, DIRS, N, centre, count_shortest
from think_gen.blender_train.adapters.grid import positions as grid_positions
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-14"
FPS = 16.0
BFS_ORDER = "LUDR"
BACKGROUND = (251, 253, 250)
GRID = (196, 198, 195)
START, END, AGENT = (0, 254, 0), (250, 0, 0), (127, 0, 126)
# Nominal parameter colour -> (name, colour as the source video shows it).
STOP_COLORS = {
    (0, 0, 255): ("blue", (0, 0, 248)),
    (255, 255, 0): ("yellow", (253, 254, 0)),
    (255, 165, 0): ("orange", (253, 163, 0)),
}
AGENT_R = 34
CELL_INSET = 2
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


def astar_path(
    start: tuple, goal: tuple, blocked: set, order: str = BFS_ORDER
) -> list[tuple]:
    """A* on the 4-connected grid: Manhattan heuristic, neighbours pushed in ``order``,
    equal ``f`` popped first-in first-out, parent replaced only on a strictly shorter ``g``.

    On an open grid this returns the same route as BFS with the same order; it differs only
    round obstacles, where it hugs them (leaves the straight line one cell before the
    blocked cell and rejoins as soon as possible), as the source does.
    """
    def h(c: tuple) -> int:
        return abs(c[0] - goal[0]) + abs(c[1] - goal[1])

    tick = itertools.count()
    g = {start: 0}
    prev: dict[tuple, tuple | None] = {start: None}
    heap = [(h(start), next(tick), start)]
    closed: set[tuple] = set()
    while heap:
        _, _, c = heapq.heappop(heap)
        if c in closed:
            continue
        closed.add(c)
        if c == goal:
            break
        for d in order:
            dx, dy = DIRS[d]
            n = (c[0] + dx, c[1] + dy)
            if not (0 <= n[0] < N and 0 <= n[1] < N) or n in blocked:
                continue
            if n not in g or g[c] + 1 < g[n]:
                g[n], prev[n] = g[c] + 1, c
                heapq.heappush(heap, (g[n] + h(n), next(tick), n))
    if goal not in prev:
        raise ValueError(f"no path {start} -> {goal}")
    path = [goal]
    while prev[path[-1]] is not None:
        path.append(prev[path[-1]])  # type: ignore[arg-type]
    return path[::-1]


def route(
    start: tuple, stops: list[tuple], end: tuple, order: str = BFS_ORDER
) -> tuple[list[tuple], list[int], list[int]]:
    """Full cell route, the legs that detour, and the legs that had to cross the end."""
    legs_to = [*stops, end]
    path = [start]
    detours, crossed = [], []
    a = start
    for i, b in enumerate(legs_to):
        later = {c for c in stops[i + 1 :] if c not in (a, b)}
        block = later | ({end} if b != end and a != end else set())
        try:
            leg = astar_path(a, b, block, order)
        except ValueError:
            leg = astar_path(a, b, later, order)
            crossed.append(i)
        if len(leg) - 1 > abs(a[0] - b[0]) + abs(a[1] - b[1]):
            detours.append(i)
        path += leg[1:]
        a = b
    return path, detours, crossed


def stops_of(p: dict) -> list[dict]:
    """The colour stops in visiting order."""
    return sorted(p["color_stops"], key=lambda s: s["order"])


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-14 record."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    stops = stops_of(p)
    cells = [tuple(s["position"]) for s in stops]
    path, detours, crossed = route(start, cells, end)
    moves = len(path) - 1
    frames, hold, k = timing(moves)
    move_start = hold - 1
    move_end = move_start + k * moves
    pos = grid_positions(path, frames, move_start, move_end)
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
        Entity("end", "end_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1]),
               attrs={"cell": list(end)}),
    ]  # fmt: skip
    names = []
    for s, c in zip(stops, cells):
        name, shown = STOP_COLORS[tuple(s["color"])]
        names.append(name)
        x, y = centre(c)
        ents.append(
            Entity(
                f"stop_{name}",
                "color_cell",
                "marker",
                Geom("rect", sq),
                shown,
                constant_track(frames, x=x, y=y),
                attrs={"cell": list(c), "order": int(s["order"]), "color_name": name},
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
    legs = [start, *cells, end]
    ties = 1
    for a, b in zip(legs, legs[1:]):
        ties *= count_shortest(a, b, [])
    flags = []
    if ties > 1:
        flags.append("tied_routes")
    if detours:
        flags.append("detour_leg")
    if crossed:
        flags.append("end_passed")
    arrive, j = [], 0
    for s in legs[1:]:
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
            "order": names,
            "stop_steps": arrive,
            "detour_legs": detours,
            "end_crossed_legs": crossed,
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "start": list(start),
            "end": list(end),
            "stops": [list(c) for c in cells],
            "hold": hold,
            "per_cell": k,
        },
        events=[
            {"frame": move_start, "type": "move_start"},
            {"frame": move_end, "type": "arrive"},
        ]
        + [
            {"frame": move_start + k * a, "type": "stop", "color": n}
            for a, n in zip(arrive[:-1], names)
        ]
        # Every cell centre is a key frame (as G-15): G1 then compares the route cell by cell,
        # so a different tie-break or an order swap cannot hide between sampled frames.
        + [
            {"frame": move_start + k * i, "type": "cell", "cell": list(path[i])}
            for i in range(1, moves)
            if i not in arrive
        ],
        flags=flags,
    )
