"""Check the stated grid-route convention on every ground-truth clip of a family, per clip.

``track_grid_agent.py`` reports one tally per family and was run on the 1,000 clips of the
balanced 100k. The 1M snapshot ships the same "horizontally first and then vertically" clause
(G-18 v8, G-12 v7) on all 10,000 clips, so this script tracks every clip and splits the result
by ``in_100k``. A leg counts against the clause when it has several shortest routes and the
ground truth did not take the horizontal-then-vertical one (a straight leg is consistent).

``--params`` is a JSONL with ``video``, ``in_100k`` and ``parameters`` per row.

    uv run python scripts/probe/route_check_1m.py --family G-18 --clips-root clips \\
        --params G-18.jsonl --out G-18_routes.json --workers 8
"""

from __future__ import annotations

import argparse
import collections
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import track_grid_agent as tga

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def check_clip(job: tuple[str, Path, dict]) -> dict:
    """Track one clip and classify each of its legs against the horizontal-first clause.

    Args:
        job: ``(family short id, path to ground_truth.mp4, generator parameters)``.

    Returns:
        ``status`` (``ok`` / ``rejected`` / ``missing``) and, when ``ok``, the shape of each
        ambiguous leg and whether every leg is a shortest route.
    """
    short, video, p = job
    if not video.exists():
        return {"status": "missing"}
    start, end = tga.to_xy(short, p["start"]), tga.to_xy(short, p["end"])
    try:
        path = tga.track_cells(video, start)
    except Exception as exc:  # a truncated or undecodable clip is reported, not fatal
        return {"status": "rejected", "why": f"decode: {exc}"}
    if (
        not path
        or path[0] != start
        or path[-1] != end
        or any(abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1 for a, b in zip(path, path[1:]))
    ):
        return {"status": "rejected", "why": "track"}
    stops, blocked = tga.waypoints_and_obstacles(short, p)
    legs, i = [], 0
    for stop in [*stops, end]:
        if stop not in path[i:]:
            return {"status": "rejected", "why": "waypoint"}
        j = path.index(stop, i)
        legs.append(path[i : j + 1])
        i = j
    shapes, shortest = [], True
    for leg in (x for x in legs if len(x) > 1):
        a, b = leg[0], leg[-1]
        shortest &= len(leg) - 1 == tga.bfs(a, blocked)[0].get(b)
        if tga.count_shortest(a, b, blocked) >= 2:
            shapes.append(tga.leg_shape(leg))
    return {"status": "ok", "ambiguous_leg_shapes": shapes, "all_legs_shortest": shortest}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--family", required=True)
    ap.add_argument("--clips-root", type=Path, required=True)
    ap.add_argument("--params", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    return ap.parse_args()


def main() -> None:
    """Track every clip of one family and write per-clip results plus a 100k/900k summary."""
    args = parse_args()
    rows = [json.loads(line) for line in args.params.read_text().splitlines()]
    jobs = [(args.family, args.clips_root / r["video"], r["parameters"]) for r in rows]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(check_clip, jobs, chunksize=16))
    summary: dict[str, collections.Counter] = {
        "100k": collections.Counter(),
        "900k": collections.Counter(),
    }
    per_clip = []
    for row, res in zip(rows, results):
        c = summary["100k" if row["in_100k"] else "900k"]
        c["clips"] += 1
        c[f"clips_{res['status']}"] += 1
        if res["status"] == "ok":
            shapes = res["ambiguous_leg_shapes"]
            c["clips_not_shortest"] += not res["all_legs_shortest"]
            c["clips_with_an_ambiguous_leg"] += bool(shapes)
            c["ambiguous_legs"] += len(shapes)
            for s in shapes:
                c[f"leg_{s}"] += 1
            bad = [s for s in shapes if s != "H-then-V"]
            c["clips_violating_h_first"] += bool(bad)
        per_clip.append({"video": row["video"], "in_100k": row["in_100k"], **res})
    report = {"family": args.family, "summary": {k: dict(v) for k, v in summary.items()}}
    args.out.write_text(json.dumps({**report, "clips": per_clip}, indent=0))
    logger.info("%s", json.dumps(report))


if __name__ == "__main__":
    main()
