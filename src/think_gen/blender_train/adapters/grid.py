"""Shared helpers for the 10 x 10 grid-navigation families (G-12 ... G-18).

Cells are addressed ``(col, row)``; centres are ``CELL / 2 + CELL * i`` canvas px. Agents
move at constant speed along the polyline through cell centres, holding at both ends.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterable, Sequence

CELL = 102.0
N = 10
Cell = tuple[int, int]
DIRS: dict[str, Cell] = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}


def centre(c: Sequence[int]) -> tuple[float, float]:
    """Canvas centre of cell ``(col, row)``."""
    return CELL / 2 + CELL * c[0], CELL / 2 + CELL * c[1]


def bfs_path(start: Cell, end: Cell, blocked: Iterable[Cell], order: str = "UDLR") -> list[Cell]:
    """Shortest 4-connected path; ties broken by neighbour ``order`` (generator BFS order)."""
    block = set(map(tuple, blocked))
    prev: dict[Cell, Cell | None] = {start: None}
    q: deque[Cell] = deque([start])
    while q:
        c = q.popleft()
        if c == end:
            break
        for d in order:
            dx, dy = DIRS[d]
            n = (c[0] + dx, c[1] + dy)
            if 0 <= n[0] < N and 0 <= n[1] < N and n not in block and n not in prev:
                prev[n] = c
                q.append(n)
    if end not in prev:
        raise ValueError(f"no path {start} -> {end}")
    path = [end]
    while prev[path[-1]] is not None:
        path.append(prev[path[-1]])  # type: ignore[arg-type]
    return path[::-1]


def count_shortest(start: Cell, end: Cell, blocked: Iterable[Cell]) -> int:
    """Number of distinct shortest paths (to flag tied clips)."""
    block = set(map(tuple, blocked))
    dist = {start: 0}
    ways = {start: 1}
    q: deque[Cell] = deque([start])
    while q:
        c = q.popleft()
        for dx, dy in DIRS.values():
            n = (c[0] + dx, c[1] + dy)
            if not (0 <= n[0] < N and 0 <= n[1] < N) or n in block:
                continue
            if n not in dist:
                dist[n] = dist[c] + 1
                ways[n] = ways[c]
                q.append(n)
            elif dist[n] == dist[c] + 1:
                ways[n] += ways[c]
    return ways.get(end, 0)


def positions(path: Sequence[Cell], frames: int, move_start: int, move_end: int) -> list[tuple]:
    """Agent centre on every frame: constant speed along the cell-centre polyline."""
    pts = [centre(c) for c in path]
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    out = []
    for f in range(frames):
        if total == 0 or f <= move_start:
            out.append(pts[0])
            continue
        if f >= move_end:
            out.append(pts[-1])
            continue
        s = total * (f - move_start) / (move_end - move_start)
        i = 0
        while i < len(seg) - 1 and s > seg[i]:
            s -= seg[i]
            i += 1
        t = s / seg[i] if seg[i] else 0.0
        out.append(
            (
                pts[i][0] + t * (pts[i + 1][0] - pts[i][0]),
                pts[i][1] + t * (pts[i + 1][1] - pts[i][1]),
            )
        )
    return out
