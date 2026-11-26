"""G-46 keys and doors: fetch the one key, then walk to the one door, by shortest paths.

A sibling of G-45 (:mod:`.g45`): the same 13 x 13 perfect-maze canvas, drawing constants
and route solver, with one key and one door and its own timing.

Facts measured 2026-11-23 by tracking the agent centroid on source clips (00004623, 00006715
and the threshold clips named below; ``tests/blender_train/test_g46.py`` pins them) and
confirmed on the 200 staged clips by gate G1:

* canvas 1024^2 at 16 fps, a 13 x 13 maze of ``1024 / 13`` px cells (walls black, open
  cells (249, 254, 248)); ``grid[row][col]`` is 1 for a wall; ``agent_start_position`` and
  the key / door ``pos`` are ``[row, col]``. The start varies (96 distinct cells over the
  10,000 clips), unlike G-45;
* every maze is a perfect maze (10,000 / 10,000), so both legs (start -> key, key -> door)
  are unique tree paths: the route needs no tie-break and no video;
* drawing as G-45: agent disc r 23 px (0, 255, 0) drawn over everything; the key a filled
  diamond (half-diagonal about 30.5 px); the door a hollow square about 58 px outer with a
  2 px stroke. Key and door colours come from a six-colour palette (red, orange, yellow,
  cyan, blue, magenta) and always differ from each other;
* timing (``m1`` = moves to the key, ``m2`` = moves on to the door, ``m = m1 + m2``): two
  frames at the start; then the agent moves at constant speed along the cell-centre
  polyline to the key; two "collect" frames on the key cell with the key gone; then on to
  the door, where the clip ends. Routes with ``4 + 2 m <= MAX_SLOW_FRAMES`` take two frames
  per cell (arc length 0.5, 1, ..., m1 | m1 | m1 | m1 + 0.5, ..., m); longer routes take one,
  sampled at the cell midpoints on the first leg and at the cell centres on the second
  (0.5, 1.5, ..., m1 - 0.5 | m1 | m1 | m1 + 1, ..., m): ``frames = 4 + k m``. The split
  lies between 69 moves (142 frames: 00001785, 00004680, 00008230) and 70 moves (74 frames:
  00000435), so ``MAX_SLOW_FRAMES = 142``. The key is drawn up to and including the last
  frame of the first leg and never after.

Source defect register (all 10,000 clips): ``door_on_key_route`` - the door cell lies on
the unique path to the key, so the agent crosses the door before fetching the key (14
clips). The prompt orders the visits ("first ... the key, then ... the door"), which the
clip obeys; it is followed and flagged (D6).
"""

from __future__ import annotations

from think_gen.blender_train.adapters.g45 import (
    AGENT,
    AGENT_R,
    BACKGROUND,
    CELL,
    DOOR_HALF,
    DOOR_STROKE,
    KEY_HALF_DIAG,
    WALL,
    N,
    centre,
    is_tree,
    point_at,
    tree_path,
    wall_runs,
)
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-46"
FPS = 16.0
MAX_SLOW_FRAMES = 142  # 4 + 2 m <= this -> two frames per cell (69 moves: 142, 70: 74)
COLOR_NAMES = {
    (255, 0, 0): "red",
    (255, 128, 0): "orange",
    (255, 255, 0): "yellow",
    (0, 255, 255): "cyan",
    (0, 0, 255): "blue",
    (255, 0, 255): "magenta",
}

Cell = tuple[int, int]


def frames_per_cell(moves: int) -> int:
    """2 when ``4 + 2 * moves <= MAX_SLOW_FRAMES``, else 1."""
    return 2 if 4 + 2 * moves <= MAX_SLOW_FRAMES else 1


def schedule(m1: int, m2: int) -> tuple[list[float], int]:
    """Arc length (cells) on every frame and the first frame without the key."""
    k = frames_per_cell(m1 + m2)
    ss = [0.0, 0.0]
    if k == 2:
        ss += [j / 2 for j in range(1, 2 * m1 + 1)]
    else:
        ss += [j + 0.5 for j in range(m1)]
    gone = len(ss)
    ss += [float(m1), float(m1)]
    if k == 2:
        ss += [m1 + j / 2 for j in range(1, 2 * m2 + 1)]
    else:
        ss += [float(m1 + j) for j in range(1, m2 + 1)]
    return ss, gone


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-46 record from the clip's parameters."""
    p = clip.parameters
    grid = p["grid"]
    start = tuple(p["agent_start_position"])
    kpos, dpos = tuple(p["key"]["pos"]), tuple(p["door"]["pos"])
    kcol, dcol = tuple(p["key"]["color"]), tuple(p["door"]["color"])
    to_key = tree_path(grid, start, kpos)
    to_door = tree_path(grid, kpos, dpos)
    route = to_key + to_door[1:]
    m1, m2 = len(to_key) - 1, len(to_door) - 1
    ss, gone = schedule(m1, m2)
    frames = len(ss)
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
    dx, dy = centre(dpos)
    ents.append(
        Entity(
            "door",
            "door",
            "marker",
            Geom("outline", {"points": [[-h, -h], [h, -h], [h, h], [-h, h]],
                             "width": DOOR_STROKE}),
            dcol,
            constant_track(frames, x=dx, y=dy),
            answer_dependent=True,
            attrs={"cell": list(dpos), "colour": COLOR_NAMES[dcol]},
        )
    )  # fmt: skip
    k = KEY_HALF_DIAG
    kx, ky = centre(kpos)
    ents.append(
        Entity(
            "key",
            "key",
            "task",
            Geom("poly", {"points": [[0, -k], [k, 0], [0, k], [-k, 0]]}),
            kcol,
            [state(kx, ky, visible=f < gone) for f in range(frames)],
            answer_dependent=True,
            attrs={"cell": list(kpos), "colour": COLOR_NAMES[kcol]},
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
    flags = []
    if dpos in to_key:
        flags.append("door_on_key_route")
    if not is_tree(grid):
        flags.append("maze_not_perfect")
    arrive_key = next(f for f, s in enumerate(ss) if s >= m1)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "route": [list(c) for c in route],
            "reach_key_frame": arrive_key,
            "moves": m1 + m2,
            "moves_to_key": m1,
            "moves_to_door": m2,
            "pickup_frame": gone,
            "frames_per_cell": frames_per_cell(m1 + m2),
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "grid": grid,
            "start": list(start),
            "key_colour": COLOR_NAMES[kcol],
            "door_colour": COLOR_NAMES[dcol],
        },
        events=[
            {"frame": 2, "type": "move_start"},
            {"frame": gone, "type": "pickup", "entity": "key"},
            {"frame": frames - 1, "type": "arrive"},
        ],
        flags=flags,
    )
