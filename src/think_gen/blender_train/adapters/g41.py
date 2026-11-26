"""G-41 grid highest cost: walk the agent from the top-left to the bottom-right cell of a
4 x 4 cost grid along the simple path with the highest total cost.

Parameters (all 10,000 clips): ``grid`` 4 x 4 costs from {10, 20, 30, 40, 50} (row-major,
``grid[row][col]``) and ``path``: 15 cells (one cell is always skipped), ``[row, col]``,
from ``[0, 0]`` to ``[3, 3]``.

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source``):

* 91 frames at 16 fps (200/200); background (251, 253, 250); 256 px cells, light grey
  (~197, 199, 196) 2 px grid lines at x, y = 256 k; start cell filled green (~76, 175, 80),
  goal cell red (~242, 66, 53), whole cell;
* **path is ``[row, col]``**: on clip 00000003 (``path[1] = [1, 0]``) the agent's first
  move is DOWN (tracked centre y 148 -> 404 on frame 13). ``grid[path[k][0]][path[k][1]]``
  is the cost the agent collects, and under that reading the recorded path is a
  maximum-cost simple path on 10,000 of 10,000 clips (exhaustive over the 184 simple
  paths; ties are common, the r1 audit's known A4 ambiguity);
* the agent is a yellow (255, 255, 0) disc of radius 64 (incl. a 1-2 px black outline) at
  cell centre + (0, +20) px, with a white wedge "mouth" inside; it JUMPS cell to cell, no
  interpolation: start cell on frames 0..12, cell k (k = 1..13) on frames 8 + 5k .. 12 + 5k,
  goal cell on frames 78..90 (``frames = 13 + 5 * 13 + 13 = 91``);
* each cost is printed in black under the agent; glyph outlines are calibrated per value
  from source first frames (``data/g41_digits.json``, by
  ``scripts/blender_train/g41_calibrate_digits.py``: ~113-133 occurrences per value, every
  occurrence within ~130 px XOR of the reference, i.e. codec edge noise). Holes of 0 and 4
  are drawn as entities in the cell's colour on top of the glyph.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-41"
N, CELL = 4, 256
FPS = 16.0
HOLD_START, PER_CELL, HOLD_END = 13, 5, 13
BACKGROUND = (251, 253, 250)
GRID = (197, 199, 196)
START = (76, 175, 80)
GOAL = (242, 66, 53)
AGENT = (255, 255, 0)
INK = (0, 0, 0)
AGENT_R = 64.0
AGENT_DY = 20.0


@lru_cache(maxsize=1)
def digits() -> dict:
    """Calibrated glyph outlines per cost value (cell-centred canvas px)."""
    return json.loads((Path(__file__).parent / "data" / "g41_digits.json").read_text())["values"]


def centre(cell: list[int]) -> tuple[float, float]:
    """Canvas centre of ``[row, col]``."""
    r, c = cell
    return (c * CELL + CELL / 2, r * CELL + CELL / 2)


def cell_on_frame(path: list[list[int]], f: int) -> list[int]:
    """The cell the agent occupies on frame ``f`` (it jumps, no interpolation)."""
    k = 0 if f < HOLD_START else min(len(path) - 1, 1 + (f - HOLD_START) // PER_CELL)
    return path[k]


def path_cost(grid: list[list[int]], path: list[list[int]]) -> int:
    """Total cost of the cells on ``path``."""
    return sum(grid[r][c] for r, c in path)


def simple_paths(n: int = N) -> list[list[tuple[int, int]]]:
    """Every simple 4-connected path from (0, 0) to (n-1, n-1)."""
    out: list[list[tuple[int, int]]] = []

    def walk(p: list[tuple[int, int]], seen: set) -> None:
        r, c = p[-1]
        if (r, c) == (n - 1, n - 1):
            out.append(list(p))
            return
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (r + dr, c + dc)
            if 0 <= q[0] < n and 0 <= q[1] < n and q not in seen:
                seen.add(q)
                p.append(q)
                walk(p, seen)
                p.pop()
                seen.remove(q)

    walk([(0, 0)], {(0, 0)})
    return out


@lru_cache(maxsize=1)
def _paths() -> list[list[tuple[int, int]]]:
    return simple_paths()


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-41 record."""
    p = clip.parameters
    grid, path = p["grid"], [list(q) for q in p["path"]]
    frames = HOLD_START + PER_CELL * (len(path) - 2) + HOLD_END
    lib = digits()
    ents: list[Entity] = [
        Entity("grid", "board_grid", "static",
               Geom("grid", {"rows": N, "cols": N, "cell": CELL, "origin": [0, 0]}),
               GRID, constant_track(frames, x=512, y=512)),
        Entity("start", "start_cell", "marker", Geom("rect", {"w": CELL - 2, "h": CELL - 2}),
               START, constant_track(frames, x=CELL / 2 + 1, y=CELL / 2 + 1),
               attrs={"cell": [0, 0]}),
        # The canvas edge cuts the frame line to 1-2 px, so the goal fill ends at 1021.
        Entity("goal", "goal_cell", "marker", Geom("rect", {"w": CELL - 4, "h": CELL - 4}),
               GOAL, constant_track(frames, x=3.5 * CELL, y=3.5 * CELL),
               attrs={"cell": [N - 1, N - 1]}),
    ]  # fmt: skip
    for r in range(N):
        for c in range(N):
            v = grid[r][c]
            g = lib[str(v)]
            x, y = centre([r, c])
            tile = START if (r, c) == (0, 0) else GOAL if (r, c) == (N - 1, N - 1) else BACKGROUND
            for k, pts in enumerate(g["outer"]):
                ents.append(
                    Entity(f"cost_{r}_{c}_{k}", "cost_glyph", "static",
                           Geom("poly", {"points": pts}),
                           INK, constant_track(frames, x=x, y=y),
                           attrs={"cell": [r, c], "value": v})
                )  # fmt: skip
            for k, pts in enumerate(g["holes"]):
                ents.append(
                    Entity(f"cost_{r}_{c}_hole{k}", "cost_glyph_hole", "static",
                           Geom("poly", {"points": pts}), tile, constant_track(frames, x=x, y=y),
                           attrs={"cell": [r, c], "value": v, "g1_explain_only": True})
                )  # fmt: skip
    track = []
    for f in range(frames):
        x, y = centre(cell_on_frame(path, f))
        track.append(state(x, y + AGENT_DY, cell=cell_on_frame(path, f)))
    ents.append(
        Entity("agent", "agent", "task", Geom("circle", {"r": AGENT_R}), AGENT, track,
               answer_dependent=True)
    )  # fmt: skip
    cost = path_cost(grid, path)
    best = max(path_cost(grid, q) for q in _paths())
    ties = sum(path_cost(grid, q) == best for q in _paths())
    flags = []
    if cost != best:
        flags.append("path_not_maximum")
    if ties > 1:
        flags.append("tied_maximum_paths")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"route": path, "cost": cost, "max_cost": best, "tied_paths": ties},
        background=BACKGROUND,
        scene={"costs": grid, "cells": N},
        events=[{"frame": HOLD_START, "type": "move_start"}]
        + [
            {"frame": HOLD_START + PER_CELL * (k - 1), "type": "cell", "cell": path[k]}
            for k in range(2, len(path))
        ],
        flags=flags,
    )
