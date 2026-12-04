"""Recover the route a grid family's ground truth takes, by tracking the agent in the GT clips.

The grid-navigation families ask for "the shortest path", and on an open 10x10 grid most
start/end pairs have many. Their generator parameters record the start, the end and the
waypoints or obstacles but not the route, and the generator sources are gone, so the route is
read off the video: mask the agent's colour, take the blob centroid per frame, map it to a
cell. Every recovered step must be grid-adjacent and the path must start and end where the
parameters say, or the clip is reported instead of used.

For each leg with more than one shortest route the script records the shape the ground truth
took (horizontal-then-vertical, vertical-then-horizontal, staircase) and which breadth-first
neighbour order reproduces it. A family whose ambiguous legs are ALL one shape has a
convention a prompt can state (G-12, G-18: horizontal first); a family that needs a specific
search order does not.

``--clips-root`` holds ``<family>/<task>/<sample>/ground_truth.mp4``; ``--params-dir`` holds one
``<SHORT>.jsonl`` per family with a ``video`` and a ``parameters`` field per row.

    uv run python scripts/probe/track_grid_agent.py --clips-root clips --params-dir params \\
        --families G-18 --out outputs/analysis/grid_routes_v8.json
"""

from __future__ import annotations

import argparse
import collections
import itertools
import json
import logging
from collections import deque
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

GRID = 10
DIRS = {"R": (1, 0), "L": (-1, 0), "D": (0, 1), "U": (0, -1)}  # screen axes: x right, y down
Cell = tuple[int, int]
ROW_COL_FAMILIES = {"G-12"}  # parameters stored as [row, col]; every other family uses [x, y]


def track_cells(video: Path, start: Cell) -> list[Cell] | None:
    """Return the agent's cell sequence in one clip, or None if the agent is not at ``start``.

    Args:
        video: a ``ground_truth.mp4``; the grid fills the frame.
        start: the start cell as ``(x, y)``.

    Returns:
        Cells the agent's centre passes within a quarter-cell of, in order, deduplicated.
    """
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cell = frames[0].shape[1] / GRID
    x0, y0 = int(start[0] * cell), int(start[1] * cell)
    colour = frames[0][int(y0 + cell / 2), int(x0 + cell / 2)].astype(int)
    patch = frames[0][y0 + 4 : int(y0 + cell) - 4, x0 + 4 : int(x0 + cell) - 4].astype(int)
    share = (np.abs(patch - colour).sum(-1) < 40).mean()
    corner = frames[0][y0 + 8, x0 + 8].astype(int)
    if not (0.08 < share < 0.75 and np.abs(corner - colour).sum() > 60):
        return None  # a centred disc covers part of its cell; a filled cell covers all of it
    cells: list[Cell] = []
    for frame in frames:
        mask = (np.abs(frame.astype(int) - colour).sum(-1) < 60).astype(np.uint8)
        n, _, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
        if n < 2:
            continue
        j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        if stats[j, cv2.CC_STAT_AREA] < 200:
            continue
        gx, gy = centroids[j][0] / cell - 0.5, centroids[j][1] / cell - 0.5
        if abs(gx - round(gx)) < 0.25 and abs(gy - round(gy)) < 0.25:
            here = (int(round(gx)), int(round(gy)))
            if not cells or cells[-1] != here:
                cells.append(here)
    return cells


def bfs(src: Cell, blocked: set[Cell], order: str = "RLDU") -> tuple[dict, dict]:
    """Breadth-first search; returns ``(distance, first-found parent)`` from ``src``."""
    dist, parent, queue = {src: 0}, {src: None}, deque([src])
    while queue:
        u = queue.popleft()
        for m in order:
            v = (u[0] + DIRS[m][0], u[1] + DIRS[m][1])
            if 0 <= v[0] < GRID and 0 <= v[1] < GRID and v not in blocked and v not in dist:
                dist[v], parent[v] = dist[u] + 1, u
                queue.append(v)
    return dist, parent


def count_shortest(a: Cell, b: Cell, blocked: set[Cell]) -> int:
    """Number of distinct shortest routes from ``a`` to ``b``."""
    dist, _ = bfs(a, blocked)
    ways = {a: 1}
    for v in sorted(dist, key=dist.get):
        if v != a:
            ways[v] = sum(
                ways.get((v[0] - dx, v[1] - dy), 0)
                for dx, dy in DIRS.values()
                if dist.get((v[0] - dx, v[1] - dy)) == dist[v] - 1
            )
    return ways.get(b, 0)


def leg_shape(leg: list[Cell]) -> str:
    """Name the shape of one leg: straight, H-then-V, V-then-H or staircase."""
    runs = [
        k for k, _ in itertools.groupby("H" if a[1] == b[1] else "V" for a, b in zip(leg, leg[1:]))
    ]
    if len(runs) <= 1:
        return "straight"
    return {("H", "V"): "H-then-V", ("V", "H"): "V-then-H"}.get(tuple(runs), "staircase")


def to_xy(short: str, point: list[int]) -> Cell:
    """Convert a parameter coordinate to screen ``(x, y)``."""
    return (point[1], point[0]) if short in ROW_COL_FAMILIES else (point[0], point[1])


def waypoints_and_obstacles(short: str, p: dict) -> tuple[list[Cell], set[Cell]]:
    """Ordered waypoints and blocked cells for one clip, from its generator parameters."""
    if short in ("G-15", "G-17"):
        return [], {tuple(o) for o in p["obstacles"]}
    if short == "G-13":
        return [
            tuple(x["position"]) for x in sorted(p["number_positions"], key=lambda x: x["number"])
        ], set()
    if short == "G-14":
        return [
            tuple(x["position"]) for x in sorted(p["color_stops"], key=lambda x: x["order"])
        ], set()
    if short == "G-12":
        by_id = {r["id"]: to_xy(short, r["position"]) for r in p["rewards"]}
        return [by_id[i] for i in p["reward_order"]], set()
    return [], set()  # G-18: one open leg from start to end


def analyse_family(short: str, clips_root: Path, params_file: Path) -> dict:
    """Track every available clip of one family and tally the shape of its ambiguous legs."""
    params = {}
    for line in params_file.read_text().splitlines():
        row = json.loads(line)
        params[row["video"]] = row.get("parameters") or row["meta"]["parameters"]
    c: collections.Counter = collections.Counter()
    shapes: collections.Counter = collections.Counter()
    orders: collections.Counter = collections.Counter()
    for video in sorted(clips_root.glob(f"{short}_*/*/*/ground_truth.mp4")):
        p = params[str(video.relative_to(clips_root))]
        start, end = to_xy(short, p["start"]), to_xy(short, p["end"])
        path = track_cells(video, start)
        c["clips"] += 1
        if (
            not path
            or path[0] != start
            or path[-1] != end
            or any(abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1 for a, b in zip(path, path[1:]))
        ):
            c["clips_rejected"] += 1
            continue
        stops, blocked = waypoints_and_obstacles(short, p)
        legs, i = [], 0
        for stop in [*stops, end]:
            if stop not in path[i:]:
                legs = None
                break
            j = path.index(stop, i)
            legs.append(path[i : j + 1])
            i = j
        if legs is None:
            c["clips_rejected"] += 1
            continue
        clip_ambiguous = False
        for leg in (x for x in legs if len(x) > 1):
            a, b = leg[0], leg[-1]
            c["legs"] += 1
            c["legs_shortest"] += len(leg) - 1 == bfs(a, blocked)[0].get(b)
            if count_shortest(a, b, blocked) < 2:
                continue
            clip_ambiguous = True
            c["legs_with_several_shortest_routes"] += 1
            shapes[leg_shape(leg)] += 1
            for order in ("".join(o) for o in itertools.permutations("RLDU")):
                _, parent = bfs(a, blocked, order)
                route = [b]
                while parent[route[-1]] is not None:
                    route.append(parent[route[-1]])
                orders[order] += route[::-1] == leg
        c["clips_with_an_ambiguous_leg"] += clip_ambiguous
    best = orders.most_common(1)[0] if orders else ("", 0)
    return {
        **c,
        "shape_of_gt_on_ambiguous_legs": dict(shapes),
        "best_bfs_neighbour_order": {"order": best[0], "legs_reproduced": best[1]},
    }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--clips-root", type=Path, required=True)
    p.add_argument("--params-dir", type=Path, required=True, help="<SHORT>.jsonl per family")
    p.add_argument(
        "--families", nargs="+", default=["G-12", "G-13", "G-14", "G-15", "G-17", "G-18"]
    )
    p.add_argument("--out", type=Path, default=Path("outputs/analysis/grid_routes.json"))
    return p.parse_args()


def main() -> None:
    """Track the requested families and write one JSON report."""
    args = parse_args()
    report = {}
    for short in args.families:
        report[short] = analyse_family(short, args.clips_root, args.params_dir / f"{short}.jsonl")
        logger.info("%-5s %s", short, json.dumps(report[short]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1))
    logger.info("wrote %s", args.out)


if __name__ == "__main__":
    main()
