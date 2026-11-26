"""O-47 sliding puzzle: slide numbered tiles into the blank until the board reads 1..n*n-1.

Facts measured 2026-11-22 on the 200 staged clips (1024^2 source, 16 fps):

* **Board.** ``size`` n = 3, 4 or 5; the board spans x, y 20..1004, so a cell is
  ``984 / n`` px. Grid lines 2 px ``(46, 51, 45)`` on ``(250, 253, 249)``. A tile is a
  square of side ``cell - 2 * round(0.05 * cell)`` (296 / 222 / 178 px) with a 2 px dark
  outline, filled with the ``tile_color_theme`` colour (measured, :data:`THEMES`); every
  tile of a clip has the same colour. Parameters are ``[row, col]``; the blank is value 0.
* **Numbers.** White DejaVu Sans Bold, :data:`FONT` px by board size, ink centred on the
  cell centre (PIL anchor "mm" sits :data:`DY` px too high for the digits' ink).
* **Timing.** The tiles rest for 5 frames; move ``k`` (0-based) starts on frame
  ``5 + 6 k`` and reaches the next cell on frame ``10 + 6 k`` with smoothstep easing
  (progress 0, .10, .35, .65, .90, 1 measured: 0, .11, .35, .65, .90, 1); the last move is
  followed by a 5-frame rest: ``frames = 10 + 6 * solution_length`` (200/200).
* **Route.** The parameters give start and target layouts and ``solution_length`` N, not
  the moves. The source's blank path is always an N-move walk with no immediate undo that
  solves the board (200/200 tracked). It is the only such walk on 178/200 clips; on the 22
  tied clips no fixed direction order (24 tried, as first-found DFS and as reversed
  scramble) reproduces the source better than chance (best 14/22), so the generator chose
  among them at random. Tied clips therefore take the TRACKED route from
  ``data/o47_routes.json`` (``scripts/blender_train/o47_track_routes.py``, read at the
  modelled rest frames, accepted only if it is one of the N-move walks). A tied clip with
  no tracked route falls back to the first walk in :data:`FALLBACK_ORDER` and is flagged
  ``route_tie_untracked`` (it is still a valid N-move solution).
* **Source defects** (register, plan 5.3): N exceeds the optimum on 560 of 10,000 clips
  (``n_moves_not_minimum`` in ``flagged_clips.csv``): the prompt's "exactly N moves" wins
  over "do not make extra moves" (D6, follow the clip) and the record carries the flag
  ``n_not_minimum`` when the BFS optimum is shorter.
"""

from __future__ import annotations

import json
from collections import deque
from functools import lru_cache
from pathlib import Path

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-47"
FPS = 16.0
REST, PER_MOVE, SLIDE, END_REST = 5, 6, 5, 5
B0, B1 = 20.0, 1004.0
BACKGROUND = (250, 253, 249)
GRID = (46, 51, 45)
WHITE = (255, 255, 255)
THEMES = {
    "blue": (72, 143, 226),
    "cyan": (16, 191, 189),
    "gold": (249, 173, 19),
    "green": (79, 195, 25),
    "lime": (158, 215, 14),
    "magenta": (194, 27, 125),
    "orange": (248, 140, 19),
    "pink": (234, 47, 147),
    "purple": (110, 43, 203),
    "red": (242, 33, 40),
}
FONT = {3: 48.5, 4: 38.5, 5: 33.0}
DY = {3: 11.4, 4: 9.7, 5: 7.6}
GLYPH_MAX_PX = 30
DIRS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
FALLBACK_ORDER = "ULDR"
ROUTES = Path(__file__).parent / "data" / "o47_routes.json"

Cell = tuple[int, int]


def cell_px(n: int) -> float:
    """Cell pitch in canvas px."""
    return (B1 - B0) / n


def centre(cell: Cell, n: int) -> tuple[float, float]:
    """Canvas centre ``(x, y)`` of ``[row, col]``."""
    c = cell_px(n)
    return B0 + (cell[1] + 0.5) * c, B0 + (cell[0] + 0.5) * c


def tile_side(n: int) -> float:
    """Outer side of a tile (outline included)."""
    c = cell_px(n)
    return c - 2 * round(0.05 * c)


def frames_of(moves: int) -> int:
    """Source frame count: ``10 + 6 * moves``."""
    return REST + PER_MOVE * moves + END_REST


def smoothstep(u: float) -> float:
    """Ease of one slide."""
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def solved_layout(n: int) -> dict[Cell, int]:
    """The goal board: ``1..n*n-1`` in reading order, the blank (0) bottom right."""
    return {(r, c): (r * n + c + 1) % (n * n) for r in range(n) for c in range(n)}


def layouts(p: dict) -> tuple[dict[Cell, int], dict[Cell, int]]:
    """Initial and target layouts ``{(row, col): value}`` (0 = blank)."""
    start = {tuple(o["initial_position"]): int(o["value"]) for o in p["objects"]}
    goal = {tuple(o["target_position"]): int(o["value"]) for o in p["objects"]}
    return start, goal  # type: ignore[return-value]


def walks(start: dict[Cell, int], goal: dict[Cell, int], n: int, length: int,
          limit: int = 64) -> list[list[Cell]]:  # fmt: skip
    """Blank paths of exactly ``length`` moves, no immediate undo, that turn start into goal.

    Depth-first in :data:`FALLBACK_ORDER`, pruned by the tiles' Manhattan distance (a move
    changes it by one, so ``left - h`` must be non-negative and even). At most ``limit``.
    """
    where = {v: c for c, v in goal.items()}
    lay = dict(start)
    blank = next(c for c, v in start.items() if v == 0)

    def dist(c: Cell, v: int) -> int:
        return abs(c[0] - where[v][0]) + abs(c[1] - where[v][1])

    h0 = sum(dist(c, v) for c, v in lay.items() if v)
    found: list[list[Cell]] = []
    path = [blank]

    def rec(left: int, h: int) -> None:
        if len(found) >= limit or left < h or (left - h) % 2:
            return
        if left == 0:
            if lay == goal:
                found.append(list(path))
            return
        here = path[-1]
        for d in FALLBACK_ORDER:
            dr, dc = DIRS[d]
            nx = (here[0] + dr, here[1] + dc)
            if not (0 <= nx[0] < n and 0 <= nx[1] < n):
                continue
            if len(path) >= 2 and nx == path[-2]:
                continue
            v = lay[nx]
            gain = dist(here, v) - dist(nx, v)
            lay[here], lay[nx] = v, 0
            path.append(nx)
            rec(left - 1, h + gain)
            path.pop()
            lay[nx], lay[here] = v, 0

    rec(length, h0)
    return found


def optimum(start: dict[Cell, int], goal: dict[Cell, int], n: int, cap: int) -> int | None:
    """BFS optimum when it is at most ``cap`` moves (bidirectional), else None."""
    key = lambda d: tuple(d[(r, c)] for r in range(n) for c in range(n))  # noqa: E731
    a, b = key(start), key(goal)
    if a == b:
        return 0
    fronts = [{a: 0}, {b: 0}]
    queues = [deque([a]), deque([b])]
    depth = [0, 0]
    while queues[0] and queues[1] and depth[0] + depth[1] < cap:
        side = 0 if len(queues[0]) <= len(queues[1]) else 1
        depth[side] += 1
        for _ in range(len(queues[side])):
            s = queues[side].popleft()
            z = s.index(0)
            r, c = divmod(z, n)
            for dr, dc in DIRS.values():
                rr, cc = r + dr, c + dc
                if 0 <= rr < n and 0 <= cc < n:
                    t = list(s)
                    t[z], t[rr * n + cc] = t[rr * n + cc], 0
                    t = tuple(t)
                    if t in fronts[side]:
                        continue
                    fronts[side][t] = depth[side]
                    if t in fronts[1 - side]:
                        return depth[side] + fronts[1 - side][t]
                    queues[side].append(t)
    return None


@lru_cache(maxsize=1)
def tracked_routes() -> dict[str, list[list[int]]]:
    """``clip_id -> blank path`` tracked from the source video (tied clips only)."""
    return json.loads(ROUTES.read_text()) if ROUTES.exists() else {}


def route(clip: SourceClip) -> tuple[list[Cell], int, str]:
    """The clip's blank path, the number of N-move walks, and where the path came from."""
    p = clip.parameters
    n, length = int(p["size"]), int(p["solution_length"])
    start, goal = layouts(p)
    ws = walks(start, goal, n, length)
    if not ws:
        raise ValueError(f"{clip.clip_id}: no {length}-move walk solves the board")
    tracked = tracked_routes().get(clip.clip_id)
    if tracked is not None:
        path = [tuple(c) for c in tracked]
        if path not in ws:
            raise ValueError(f"{clip.clip_id}: tracked route is not an {length}-move solution")
        return path, len(ws), "tracked"  # type: ignore[return-value]
    return ws[0], len(ws), "unique" if len(ws) == 1 else "fallback"


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-47 record."""
    p = clip.parameters
    n = int(p["size"])
    start, goal = layouts(p)
    path, n_walks, source = route(clip)
    moves = len(path) - 1
    frames = frames_of(moves)
    color = THEMES[p["tile_color_theme"]]
    cell = cell_px(n)
    side = tile_side(n)
    # Per-tile track: rest on cell centres, smoothstep slide on its move.
    pos = {v: c for c, v in start.items() if v}
    tracks = {v: [centre(c, n)] * frames for v, c in pos.items()}
    tracks = {v: list(t) for v, t in tracks.items()}
    lay = dict(start)
    move_list = []
    for k in range(moves):
        here, nxt = path[k], path[k + 1]
        v = lay[nxt]
        s0, s1 = centre(nxt, n), centre(here, n)
        f0 = REST + PER_MOVE * k
        for f in range(f0, frames):
            u = smoothstep((f - f0) / SLIDE)
            tracks[v][f] = (s0[0] + (s1[0] - s0[0]) * u, s0[1] + (s1[1] - s0[1]) * u)
        lay[here], lay[nxt] = v, 0
        move_list.append({"tile": v, "from": list(nxt), "to": list(here), "start": f0,
                          "end": f0 + SLIDE})  # fmt: skip
    if lay != goal:
        raise ValueError(f"{clip.clip_id}: replayed route does not reach the target layout")
    ents: list[Entity] = [
        Entity(
            "grid",
            "board_grid",
            "static",
            Geom("grid", {"rows": n, "cols": n, "cell": cell, "origin": [B0, B0]}),
            GRID,
            constant_track(frames, x=512, y=512),
        )
    ]
    # The tile that moves first leads (the G1 drop / recolor controls act on it).
    first = move_list[0]["tile"] if move_list else 1
    order = [first] + [v for v in sorted(tracks) if v != first]
    for v in order:
        ents.append(
            Entity(
                f"tile_{v}",
                "tile",
                "task",
                Geom("rect", {"w": side, "h": side}),
                color,
                [state(x, y) for x, y in tracks[v]],
                answer_dependent=True,
                attrs={"number": v, "start": list(pos[v]), "target": list(
                    next(c for c, w in goal.items() if w == v))},
            )
        )  # fmt: skip
    for v in order:
        ents.append(
            Entity(
                f"number_{v}",
                "tile_number",
                "task",
                Geom("text", {"text": str(v), "size": FONT[n], "anchor": "mm",
                              "font": "DejaVuSans-Bold.ttf"}),
                WHITE,
                [state(x, y + DY[n]) for x, y in tracks[v]],
                answer_dependent=True,
                attrs={"part_of": f"tile_{v}", "g1_glyph_max_px": GLYPH_MAX_PX},
            )
        )  # fmt: skip
    flags = []
    if n_walks > 1:
        flags.append("tied_routes")
    if source == "fallback":
        flags.append("route_tie_untracked")
    best = optimum(start, goal, n, moves - 1)
    if best is not None and best < moves:
        flags.append("n_not_minimum")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "blank_path": [list(c) for c in path],
            "moves": move_list,
            "solution_length": moves,
            "route_source": source,
            "n_move_walks": n_walks,
            "optimum": best if best is not None else moves,
        },
        background=BACKGROUND,
        scene={
            "size": n,
            "cell_px": cell,
            "tile_px": side,
            "board": [B0, B0, B1, B1],
            "theme": p["tile_color_theme"],
            "initial_layout": [[start[(r, c)] for c in range(n)] for r in range(n)],
            "target_layout": [[goal[(r, c)] for c in range(n)] for r in range(n)],
        },
        events=[{"frame": m["start"], "type": "move_start"} for m in move_list]
        + [{"frame": m["end"], "type": "move_end"} for m in move_list],
        flags=flags,
    )
