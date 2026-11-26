"""G-45 key-door matching: fetch the target-colour key, then walk to the same-colour door.

Facts measured 2026-11-22 on the 200 staged clips (``scripts/blender_train/g45_measure.py``
reproduces every number below):

* the canvas is a 13 x 13 maze of ``1024 / 13`` px cells (walls black, open cells
  (249, 254, 248)); ``grid[row][col]`` is 1 for a wall; key / door ``pos`` and
  ``agent_start_position`` are ``[row, col]`` (the start is ``[1, 1]`` in all 10,000);
* every maze is a perfect maze (a spanning tree of its 71 open cells, 10,000 / 10,000), so
  the route is unique: tree path start -> target key, then target key -> target door. It
  reproduces the tracked route of 200 / 200 clips (with the register below) and needs no
  tie-break and no video;
* timing: two hold frames at the start, then constant speed along the cell-centre polyline,
  then one hold frame. Routes of at most 43 moves take two frames per cell (positions at
  arc length s = 0.5, 1.0, 1.5, ...); longer routes take one frame per cell and are sampled
  at the cell *midpoints* (s = 0.5, 1.5, ...) before the final frame lands on the door:
  ``frames = 3 + k * moves`` with ``k = 2 if moves <= 43 else 1`` (200 / 200; the split
  lies between 43 and 44 moves, the closest clips on either side);
* the target key disappears on the first frame whose arc length reaches the key
  (s >= s_key: k = 2 on the frame the agent stands on it, k = 1 half a cell past it,
  200 / 200); no other key or door ever changes. The agent is drawn over everything;
* drawing: agent disc r 23 px (0, 255, 0); keys filled diamonds, half-diagonal 29.5 px;
  doors hollow squares 57 px outer with a 2 px stroke, centred on their cell.

Source defect register (``data/g45_register.json``): in 4 of the 200 staged clips the
video shows *another instance of the same 10-clip generation batch* (its maze, items and
route belong to clip id + 6 or + 7: 00000170 -> 00000177, 00002060 -> 00002067,
00006033 -> 00006039, 00008091 -> 00008097; found by recovering the wall grid from the
first frame and matching it against all 10,000 parameter sets). Prompt and parameters of
the clip agree with each other, so the shipped record follows them (D6: the clip's own
parameters and prompt are well posed; only its abstract twin is wrong) and is flagged
``source_video_other_instance``. ``g1_record`` draws such a clip from the instance its
video shows, so G1 still tests the drawing and timing model on it. Rate 4 / 200 = 2 %
(about 200 of the 10,000 expected; the full count needs the 10,000 source videos).
"""

from __future__ import annotations

import json
from collections import deque
from functools import lru_cache
from pathlib import Path

from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-45"
FPS = 10.0
N = 13
CELL = 1024 / N
SLOW_MAX_MOVES = 43  # routes up to this length take 2 frames per cell, longer ones 1
BACKGROUND = (249, 254, 248)
WALL = (0, 0, 0)
AGENT = (0, 255, 0)
AGENT_R = 23.0
KEY_HALF_DIAG = 29.5
DOOR_HALF = 28.0  # stroke centre line; outer edge 57 px
DOOR_STROKE = 2
COLOR_NAMES = {(255, 0, 0): "red", (0, 0, 255): "blue", (255, 255, 0): "yellow"}
REGISTER = Path(__file__).parent / "data" / "g45_register.json"

Cell = tuple[int, int]


def centre(c: Cell) -> tuple[float, float]:
    """Canvas centre (x, y) of cell ``(row, col)``."""
    return (c[1] + 0.5) * CELL, (c[0] + 0.5) * CELL


def tree_path(grid: list[list[int]], a: Cell, b: Cell) -> list[Cell]:
    """The unique open-cell path from ``a`` to ``b`` in a perfect maze (BFS)."""
    prev: dict[Cell, Cell | None] = {a: None}
    q: deque[Cell] = deque([a])
    while q:
        c = q.popleft()
        if c == b:
            break
        for n in ((c[0] - 1, c[1]), (c[0] + 1, c[1]), (c[0], c[1] - 1), (c[0], c[1] + 1)):
            if 0 <= n[0] < N and 0 <= n[1] < N and grid[n[0]][n[1]] == 0 and n not in prev:
                prev[n] = c
                q.append(n)
    if b not in prev:
        raise ValueError(f"no path {a} -> {b}")
    path = [b]
    while prev[path[-1]] is not None:
        path.append(prev[path[-1]])  # type: ignore[arg-type]
    return path[::-1]


def is_tree(grid: list[list[int]]) -> bool:
    """True when the open cells form a connected tree (a perfect maze)."""
    cells = {(r, c) for r in range(N) for c in range(N) if grid[r][c] == 0}
    edges = sum(((r + 1, c) in cells) + ((r, c + 1) in cells) for r, c in cells)
    return edges == len(cells) - 1


def frames_per_cell(moves: int) -> int:
    """2 for routes of at most ``SLOW_MAX_MOVES`` moves, else 1."""
    return 2 if moves <= SLOW_MAX_MOVES else 1


def arc_lengths(moves: int) -> list[float]:
    """Arc length (in cells) along the route on every frame."""
    k = frames_per_cell(moves)
    frames = 3 + k * moves
    out = []
    for f in range(frames):
        if f <= 1:
            out.append(0.0)
        elif f >= frames - 1:
            out.append(float(moves))
        else:
            out.append((f - 1) / 2 if k == 2 else f - 1.5)
    return out


def point_at(route: list[Cell], s: float) -> tuple[float, float]:
    """Canvas point at arc length ``s`` along the cell-centre polyline."""
    i = min(int(s), len(route) - 2) if len(route) > 1 else 0
    if len(route) == 1:
        return centre(route[0])
    t = s - i
    (x0, y0), (x1, y1) = centre(route[i]), centre(route[i + 1])
    return x0 + t * (x1 - x0), y0 + t * (y1 - y0)


def wall_runs(grid: list[list[int]]) -> list[tuple[int, int, int]]:
    """Horizontal runs of wall cells as ``(row, col0, col1)`` (inclusive)."""
    runs = []
    for r in range(N):
        c = 0
        while c < N:
            if grid[r][c]:
                c0 = c
                while c + 1 < N and grid[r][c + 1]:
                    c += 1
                runs.append((r, c0, c))
            c += 1
    return runs


@lru_cache(maxsize=1)
def register() -> dict[str, str]:
    """``clip_id -> clip_id of the instance its source video shows`` (measured)."""
    if not REGISTER.exists():
        return {}
    return json.loads(REGISTER.read_text())["video_shows_instance"]


def _record(clip: SourceClip, params: dict, flags: list[str]) -> TaskRecord:
    grid = params["grid"]
    start = tuple(params["agent_start_position"])
    target = tuple(params["target_color"])
    key = next(k for k in params["keys"] if tuple(k["color"]) == target)
    door = next(d for d in params["doors"] if tuple(d["color"]) == target)
    to_key = tree_path(grid, start, tuple(key["pos"]))
    route = to_key + tree_path(grid, tuple(key["pos"]), tuple(door["pos"]))[1:]
    moves = len(route) - 1
    s_key = len(to_key) - 1
    ss = arc_lengths(moves)
    frames = len(ss)
    pickup = next(f for f, s in enumerate(ss) if s >= s_key)
    ents: list[Entity] = []
    for i, (r, c0, c1) in enumerate(wall_runs(grid)):
        x0, x1 = c0 * CELL, (c1 + 1) * CELL
        ents.append(
            Entity(
                f"wall_{i}",
                "wall",
                "static",
                Geom("rect", {"w": x1 - x0, "h": CELL}),
                WALL,
                constant_track(frames, x=(x0 + x1) / 2, y=(r + 0.5) * CELL),
                attrs={"row": r, "cols": [c0, c1]},
            )
        )
    h = DOOR_HALF
    square = [[-h, -h], [h, -h], [h, h], [-h, h]]
    for d in params["doors"]:
        name = COLOR_NAMES[tuple(d["color"])]
        x, y = centre(tuple(d["pos"]))
        is_target = tuple(d["color"]) == target
        ents.append(
            Entity(
                f"door_{name}",
                "door",
                "marker",
                Geom("outline", {"points": square, "width": DOOR_STROKE}),
                tuple(d["color"]),
                constant_track(frames, x=x, y=y),
                answer_dependent=is_target,
                attrs={"cell": list(d["pos"]), "target": is_target},
            )
        )
    k = KEY_HALF_DIAG
    diamond = [[0, -k], [k, 0], [0, k], [-k, 0]]
    for kk in params["keys"]:
        name = COLOR_NAMES[tuple(kk["color"])]
        x, y = centre(tuple(kk["pos"]))
        is_target = tuple(kk["color"]) == target
        track = [state(x, y, visible=not (is_target and f >= pickup)) for f in range(frames)]
        ents.append(
            Entity(
                f"key_{name}",
                "key",
                "task" if is_target else "marker",
                Geom("poly", {"points": diamond}),
                tuple(kk["color"]),
                track,
                answer_dependent=is_target,
                attrs={"cell": list(kk["pos"]), "target": is_target},
            )
        )
    ents.append(
        Entity(
            "agent",
            "agent",
            "task",
            Geom("circle", {"r": AGENT_R}),
            AGENT,
            [state(*point_at(route, s)) for s in ss],
            answer_dependent=True,
        )
    )
    if not is_tree(grid):
        flags = [*flags, "maze_not_perfect"]
    first_move = 2
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "target": COLOR_NAMES[target],
            "route": [list(c) for c in route],
            "moves": moves,
            "key_index": s_key,
            "pickup_frame": pickup,
            "frames_per_cell": frames_per_cell(moves),
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "grid": grid,
            "start": list(start),
            "target": COLOR_NAMES[target],
        },
        events=[
            {"frame": first_move, "type": "move_start"},
            {"frame": pickup, "type": "pickup", "entity": f"key_{COLOR_NAMES[target]}"},
            {"frame": frames - 1, "type": "arrive"},
        ],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-45 record from the clip's own parameters."""
    flags = []
    if clip.clip_id in register():
        flags.append("source_video_other_instance")
    return _record(clip, clip.parameters, flags)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source video draws it (register clips: the sibling's instance)."""
    other = register().get(clip.clip_id)
    if other is None:
        return build(clip)
    sib = next(iter_family(FAMILY, ids={other}))
    rec = _record(clip, sib.parameters, ["source_video_other_instance", f"g1_drawn_as_{other}"])
    return rec
