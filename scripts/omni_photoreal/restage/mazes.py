"""The O-39 mazes read from the abstract first frames: walls, start, end and the solution."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[3]
BENCH = REPO / "outputs/bench500/vbvr-bench/Out-of-Domain_50/O-39_maze_data-generator"
CELLS = 15


def read(sample: str) -> dict:
    """Wall grid, start cell, end cell and shortest route (row, col) of one sample."""
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    cell = frame.shape[0] / CELLS
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    walls = np.zeros((CELLS, CELLS), bool)
    for r in range(CELLS):
        for c in range(CELLS):
            y0, y1, x0, x1 = (
                int((k + f) * cell) for k, f in ((r, 0.3), (r, 0.7), (c, 0.3), (c, 0.7))
            )
            walls[r, c] = frame[y0:y1, x0:x1].max(axis=2).mean() < 80  # black, not a marker

    def cell_of(mask: np.ndarray) -> tuple[int, int]:
        ys, xs = np.nonzero(mask)
        return int(ys.mean() // cell), int(xs.mean() // cell)

    start = cell_of(cv2.inRange(hsv, (40, 120, 80), (80, 255, 255)))
    red = cv2.inRange(hsv, (0, 120, 80), (10, 255, 255)) | cv2.inRange(
        hsv, (170, 120, 80), (180, 255, 255)
    )
    end = cell_of(red)
    walls[start] = walls[end] = False
    previous: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        if here == end:
            break
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            there = (here[0] + dr, here[1] + dc)
            inside = 0 <= there[0] < CELLS and 0 <= there[1] < CELLS
            if inside and not walls[there] and there not in previous:
                previous[there] = here
                queue.append(there)
    route = [end]
    while previous[route[-1]] is not None:
        route.append(previous[route[-1]])
    return {"walls": walls, "start": start, "end": end, "route": route[::-1]}


def marked(sample: str) -> np.ndarray:
    """Cells the abstract final frame marks with a yellow dot."""
    frame = cv2.imread(str(BENCH / sample / "final_frame.png"))
    cell = frame.shape[0] / CELLS
    yellow = cv2.inRange(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV), (20, 150, 150), (35, 255, 255))
    grid = np.zeros((CELLS, CELLS), bool)
    for r in range(CELLS):
        for c in range(CELLS):
            grid[r, c] = (
                yellow[
                    int(r * cell) : int((r + 1) * cell), int(c * cell) : int((c + 1) * cell)
                ].mean()
                > 40
            )
    return grid


if __name__ == "__main__":
    for name in ("00000", "00001", "00002", "00003", "00004"):
        maze, dots = read(name), marked(name)
        route = maze["route"]
        steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(route, route[1:])]
        turns = sum(1 for a, b in zip(steps, steps[1:]) if a != b)
        on = sum(bool(dots[cell]) for cell in route)
        print(
            name,
            "start",
            maze["start"],
            "end",
            maze["end"],
            "cells",
            len(route),
            "turns",
            turns,
            "yellow cells",
            int(dots.sum()),
            "of them on the route",
            on,
        )
