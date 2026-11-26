"""G-12 grid, collect awards: visit every reward cell, then the end cell, on a 10 x 10 grid.

The generator source is on disk
(``vbvr-realignment/outputs/theme-smoke/repos/G-12_grid_obtaining_award_data-generator``,
``src/generator.py`` + ``src/config.py``); its drawing and timing code is ported here and the
port is checked against the pixels of the 200 staged clips by gate G1.

Facts (generator source, confirmed on the staged clips):

* canvas 1024^2 at 16 fps, white background; grey (180, 180, 180) grid lines 2 px wide at
  ``102 k`` (k = 0..10), so cells are ``1024 // 10 = 102`` px and centres ``102 i + 51``;
  parameters are ``[row, col]``;
* start / end cells are filled squares inset 2 px (99 px wide, PIL inclusive), start
  (90, 155, 90) green, end (210, 50, 50) red, both drawn for the whole clip;
* rewards are one shape class per clip (``shape``: diamond / circle / triangle / star) of
  half-size ``s = 102 // 5 = 20`` px (star inner radius 0.382 s), filled with the reward's
  own colour (30-colour pastel palette, repeats allowed) and outlined black 2 px;
* the agent is an orange (255, 165, 0) disc of radius ``102 // 6 = 17`` px drawn last;
* two palette colours, (255, 255, 200) and (200, 255, 255), lie within 60 RGB of the white
  background, so G1 sees those rewards only through their black outline
  (``scene["g1_open_px"] = 2``);
* route: the legs start -> rewards in ``reward_order`` -> end, each leg **all column
  (horizontal) steps first, then all row steps** (generator ``segment``). The 1M route check
  (``outputs/vbvr-1m/hf/route_check/G-12_routes.json``, video tracker on all 10,000 clips)
  found 31,548 / 31,548 ambiguous legs horizontal-first and every clip shortest;
* a reward disappears on the frame the agent arrives on its cell, the first time the route
  enters that cell (generator ``remaining`` set): a leg that crosses a reward scheduled for
  later collects it early (``collects_out_of_order``), and the final hold draws none;
* timing (generator ``_create_animation_frames``): hold ``h = 10``, ``k = 4`` frames per cell;
  if ``2 h + k m > 105.6`` (m = moves) then ``k = max(2, 76 // m)``; if then
  ``2 h + k m < 86.4`` then ``h = max(6, (96 - k m) // 2)``; ``frames = 2 h + k m``. Within
  a step the agent is at ``int(prev (1 - a) + cur a)``, ``a = j / k``, ``j = 1..k``.

Source defect register (counted over all 10,000 clips by ``scripts/blender_train/
g12_register.py``; D6 policy: follow the clip, flag, never re-route):

* ``crosses_end_early`` - the horizontal-first legs step on the red end cell before the last
  reward (the prompt says "collects all ... before reaching the red end point"). The clip is
  well posed if "reaching" means arriving to stop; re-routing would break the stated
  horizontal-first rule, so the clip is followed. 952 clips.
* ``collects_out_of_order`` - a leg crosses a reward scheduled later, which is collected
  there (the source's own behaviour). 542 clips.
* ``tied_order`` - another reward order has the same minimum length and a different
  horizontal-first cell sequence; the clip's ``reward_order`` is followed. 4,112 clips (the
  prompt cannot tell them apart; no frame-visible tie-break exists, 1M audit).
* ``order_not_minimal`` - 0 clips: every recorded order has the minimum Manhattan length.

Nothing is refused: all 10,000 clips are well posed under the follow-the-clip policy.
Timing distribution over the 10,000 (register script): 4 frames per cell 4,068 clips, 3 in
3,055, 2 in 2,877; frame counts 88-104.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-12"
FPS = 16.0
N = 10
CELL = 102  # 1024 // 10
GRID = (180, 180, 180)
BACKGROUND = (255, 255, 255)
START, END, AGENT = (90, 155, 90), (210, 50, 50), (255, 165, 0)
AGENT_R = 17.0  # 102 // 6
REWARD_S = 20.0  # 102 // 5
SQUARE = 99.0  # start/end fill: [c*102+2, (c+1)*102-2] inclusive
HOLD, STEP = 10, 4
TARGET = 96  # int(16 fps * 6 s)

Cell = tuple[int, int]  # (row, col)


def centre(c: Cell) -> tuple[int, int]:
    """Canvas centre (x, y) of cell ``(row, col)`` (generator ``_cell_center``)."""
    return c[1] * CELL + CELL // 2, c[0] * CELL + CELL // 2


def segment(a: Cell, b: Cell) -> list[Cell]:
    """One leg: all column steps first, then all row steps (generator ``segment``)."""
    path = [a]
    r, c = a
    while c != b[1]:
        c += 1 if b[1] > c else -1
        path.append((r, c))
    while r != b[0]:
        r += 1 if b[0] > r else -1
        path.append((r, c))
    return path


def route(start: Cell, stops: list[Cell], end: Cell) -> list[Cell]:
    """The cell sequence start -> stops (in order) -> end, horizontal-first legs."""
    pts = [start, *stops, end]
    cells = [start]
    for a, b in zip(pts, pts[1:]):
        cells.extend(segment(a, b)[1:])
    return cells


def timing(moves: int) -> tuple[int, int]:
    """``(hold, frames_per_cell)`` of the generator for a route of ``moves`` steps."""
    hold, k = HOLD, STEP
    if 2 * hold + k * moves > TARGET * 1.1:
        avail = TARGET - 2 * hold
        if avail > 0 and moves > 0:
            k = max(2, avail // moves)
    if 2 * hold + k * moves < TARGET * 0.9:
        avail = TARGET - k * moves
        if avail > 0:
            hold = max(6, avail // 2)
    return hold, k


def agent_track(cells: list[Cell]) -> tuple[list[tuple[int, int]], list[int], int, int]:
    """Per-frame agent centre, the frame each cell is reached, hold and step frames."""
    moves = len(cells) - 1
    hold, k = timing(moves)
    pos = [centre(cells[0])] * hold
    arrive = [hold - 1]
    for i in range(1, len(cells)):
        (x0, y0), (x1, y1) = centre(cells[i - 1]), centre(cells[i])
        for j in range(1, k + 1):
            a = j / k
            pos.append((int(x0 * (1 - a) + x1 * a), int(y0 * (1 - a) + y1 * a)))
        arrive.append(len(pos) - 1)
    pos += [centre(cells[-1])] * hold
    return pos, arrive, hold, k


def shape_points(shape: str, s: float = REWARD_S) -> list[list[float]]:
    """Local outline of one reward shape around its cell centre (y down)."""
    if shape == "diamond":
        return [[0, -s], [s, 0], [0, s], [-s, 0]]
    if shape == "triangle":
        return [[0, -s], [s, s], [-s, s]]
    if shape == "star":
        pts = []
        for i in range(10):
            a = math.radians(-90 + i * 36)
            r = s if i % 2 == 0 else s * 0.382
            pts.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
        return pts
    raise ValueError(shape)


def pickups(cells: list[Cell], arrive: list[int], rewards: dict[int, Cell]) -> dict[int, int]:
    """Reward id -> frame it disappears (first arrival of the route on its cell)."""
    out: dict[int, int] = {}
    for i, c in enumerate(cells[1:], 1):
        for rid, rc in rewards.items():
            if rid not in out and rc == c:
                out[rid] = arrive[i]
    return out


def defects(p: dict) -> list[str]:
    """Register flags of one clip (``crosses_end_early``, ``collects_out_of_order``)."""
    rewards = {r["id"]: tuple(r["position"]) for r in p["rewards"]}
    stops = [rewards[i] for i in p["reward_order"]]
    cells = route(tuple(p["start"]), stops, tuple(p["end"]))
    flags = []
    last_stop = max(cells.index(s) for s in stops)
    if tuple(p["end"]) in cells[1:last_stop]:
        flags.append("crosses_end_early")
    first = {rid: cells.index(rc) for rid, rc in rewards.items()}
    if [rid for rid in sorted(first, key=first.get)] != list(p["reward_order"]):
        flags.append("collects_out_of_order")
    return flags


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-12 record from the clip's parameters."""
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    rewards = {r["id"]: tuple(r["position"]) for r in p["rewards"]}
    stops = [rewards[i] for i in p["reward_order"]]
    cells = route(start, stops, end)
    pos, arrive, hold, k = agent_track(cells)
    frames = len(pos)
    gone = pickups(cells, arrive, rewards)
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
               constant_track(frames, x=centre(start)[0], y=centre(start)[1]),
               attrs={"cell": list(start)}),
        Entity("end", "end_cell", "marker", Geom("rect", sq), END,
               constant_track(frames, x=centre(end)[0], y=centre(end)[1]),
               attrs={"cell": list(end)}),
    ]  # fmt: skip
    pts = shape_points(p["shape"]) if p["shape"] != "circle" else None
    for r in sorted(p["rewards"], key=lambda r: r["id"]):
        rid, rc = r["id"], tuple(r["position"])
        x, y = centre(rc)
        geom = Geom("circle", {"r": REWARD_S}) if pts is None else Geom("poly", {"points": pts})
        ents.append(
            Entity(
                f"reward_{rid}",
                "reward",
                "task",
                geom,
                tuple(r["color"]),
                [state(x, y, visible=f < gone[rid]) for f in range(frames)],
                answer_dependent=True,
                attrs={"cell": list(rc), "shape": p["shape"],
                       "order": p["reward_order"].index(rid)},
            )
        )  # fmt: skip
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
    collected = sorted(gone, key=gone.get)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "route": [list(c) for c in cells],
            "moves": len(cells) - 1,
            "reward_order": list(p["reward_order"]),
            "collected_order": collected,
            "pickup_frames": {str(k_): v for k_, v in sorted(gone.items())},
            "hold": hold,
            "frames_per_cell": k,
        },
        background=BACKGROUND,
        scene={
            "cells": N,
            "cell_px": CELL,
            "start": list(start),
            "end": list(end),
            "shape": p["shape"],
            "arrive_frames": arrive,
            # G1 opening 2 px (default 3): pale rewards (255, 255, 200) / (200, 255, 255)
            # lie within FG_TOL of the white background, so a missing one leaves only its
            # 2 px black outline, which a 3 x 3 opening erased (drop control blind on 2 / 20
            # clips, cluster G1 2026-11-23).
            "g1_open_px": 2,
        },
        events=[
            {"frame": hold, "type": "move_start"},
            *[
                {"frame": gone[rid], "type": "pickup", "entity": f"reward_{rid}"}
                for rid in collected
            ],
            {"frame": arrive[-1], "type": "arrive"},
        ],  # fmt: skip
        flags=defects(p),
    )
