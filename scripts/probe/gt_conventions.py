"""Check prompt rules against the ground truth, using the generator parameters VBVR ships.

``Video-Reason/VBVR-Dataset``'s ``data/metadata.parquet`` carries a ``metadata_json`` column
with the generator parameters of every clip (scene layout, hidden state, the solution). That
makes several well-posedness questions exact and CPU-only, with no generator source and no
video decode: does the path the ground truth takes obey a constraint the prompt never states,
which of two readings of a rule does the ground truth follow, is the stated action space true.

Each check returns counts over the 1,000 training clips of one family; the v8 rule files
(``scripts/data/review_edits_v8/``) quote them. Families whose parameters do not record the
route (the grid families) are handled by ``track_grid_agent.py`` instead.

    uv run python scripts/probe/gt_conventions.py --parquet <VBVR metadata.parquet> \\
        --metadata outputs/v7/metadata.csv --out outputs/analysis/gt_conventions_v8.json
"""

from __future__ import annotations

import argparse
import collections
import csv
import glob
import json
import logging
import math
import os
from collections import deque
from collections.abc import Callable
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
csv.field_size_limit(10**9)

Rows = list[dict]
MOVES = ((0, 1), (1, 0), (0, -1), (-1, 0))
CYCLE = ("red", "yellow", "green", "yellow")  # Red -> Yellow -> Green -> Yellow -> Red
PHASE_SECONDS = 4


def load_family_rows(parquet: Path, metadata: Path, families: set[str]) -> dict[str, Rows]:
    """Join the VBVR parquet to our training rows and group by family short id.

    Args:
        parquet: VBVR ``metadata.parquet`` (1M rows, ``metadata_json`` per clip).
        metadata: our ``video,prompt`` training CSV; only its rows are kept.
        families: short ids to load (``G-41``).

    Returns:
        ``{short: [{"video", "prompt", "parameters"}, ...]}``.
    """
    import pyarrow.parquet as pq

    with metadata.open(newline="", encoding="utf-8") as fh:
        prompts = {r["video"]: r["prompt"] for r in csv.DictReader(fh)}
    table = pq.ParquetFile(parquet).read(
        columns=["generator", "metadata_json", "ground_truth_video_path"]
    )
    out: dict[str, Rows] = collections.defaultdict(list)
    for gen, meta, video in zip(*(table.column(c).to_pylist() for c in table.column_names)):
        short = gen.split("_")[0]
        if short in families and video in prompts:
            out[short].append(
                {
                    "video": video,
                    "prompt": prompts[video],
                    "parameters": json.loads(meta)["parameters"],
                }
            )
    return out


def check_g41(rows: Rows) -> dict:
    """G-41: is the ground truth the maximum-cost path WITHOUT repeating a cell?"""
    c: collections.Counter = collections.Counter()
    n_best: list[int] = []
    for r in rows:
        grid = r["parameters"]["grid"]
        path = [tuple(x) for x in r["parameters"]["path"]]
        n = len(grid)
        best = [-1, 0]

        def dfs(cell: tuple[int, int], seen: set, total: int, grid=grid, n=n, best=best) -> None:
            if cell == (n - 1, n - 1):
                if total > best[0]:
                    best[0], best[1] = total, 1
                elif total == best[0]:
                    best[1] += 1
                return
            for dr, dc in MOVES:
                nxt = (cell[0] + dr, cell[1] + dc)
                if 0 <= nxt[0] < n and 0 <= nxt[1] < n and nxt not in seen:
                    seen.add(nxt)
                    dfs(nxt, seen, total + grid[nxt[0]][nxt[1]])
                    seen.discard(nxt)

        dfs((0, 0), {(0, 0)}, grid[0][0])
        c["no_cell_repeated"] += len(set(path)) == len(path)
        c["gt_cost_is_max_over_non_repeating_paths"] += sum(grid[a][b] for a, b in path) == best[0]
        c["all_costs_positive"] += all(v > 0 for row in grid for v in row)
        n_best.append(best[1])
    n_best.sort()
    return {
        **c,
        "max_cost_routes_per_clip": {
            "min": n_best[0],
            "median": n_best[len(n_best) // 2],
            "max": n_best[-1],
        },
    }


def check_g165(rows: Rows) -> dict:
    """G-165: where do the two circles touch, and at equal speed?"""
    c: collections.Counter = collections.Counter()
    for r in rows:
        a, b = r["parameters"]["circles"]
        tp = r["parameters"]["tangent_point"]
        da = math.dist(a["start_position"], a["final_position"])
        db = math.dist(b["start_position"], b["final_position"])
        c["tangent_point_is_image_centre"] += abs(tp[0] - 512) < 1 and abs(tp[1] - 512) < 1
        c["equal_travel_within_2pct"] += abs(da - db) <= 0.02 * max(da, db)
        gap = math.dist(a["final_position"], b["final_position"])
        c["finals_externally_tangent"] += abs(gap - a["radius"] - b["radius"]) <= 1
    return dict(c)


def _simulate_light(state: str, countdown: int, elapsed: int, yellow_then_red: bool) -> tuple:
    """Advance one traffic light; it switches the moment its countdown reaches 0."""
    i = {"red": 0, "green": 2, "yellow": 3 if yellow_then_red else 1}[state]
    while elapsed >= countdown:
        elapsed -= countdown
        i = (i + 1) % 4
        countdown = PHASE_SECONDS
    return CYCLE[i], countdown - elapsed


def check_o52(rows: Rows) -> dict:
    """O-52: which yellow phase is an initially-yellow light in?"""
    c: collections.Counter = collections.Counter()
    for r in rows:
        p = r["parameters"]
        clip_ambiguous = False
        for o in p["objects"]:
            if not o.get("is_active", True):
                continue
            c["active_lights"] += 1
            gt = (o["final_state"], o["final_countdown"])
            args = (o["initial_state"], o["initial_countdown"], p["time_elapsed"])
            to_red, to_green = _simulate_light(*args, True), _simulate_light(*args, False)
            c["reproduced_if_yellow_turns_red"] += to_red == gt
            c["reproduced_if_yellow_turns_green"] += to_green == gt
            if o["initial_state"] == "yellow":
                c["initially_yellow_lights"] += 1
                if to_red != to_green:
                    c["yellow_lights_where_the_reading_changes_the_answer"] += 1
                    clip_ambiguous = True
        c["clips_where_the_reading_changes_the_answer"] += clip_ambiguous
        c["rows_simulate_1_seconds"] += "Simulate 1 seconds" in r["prompt"]
    return dict(c)


def check_o44(rows: Rows) -> dict:
    """O-44: are the rotations multiples of 90 degrees, and is the end state one closed loop?"""
    c: collections.Counter = collections.Counter()
    for r in rows:
        objs = sorted(
            r["parameters"]["objects"], key=lambda o: (o["position"][1], o["position"][0])
        )
        openings = tuple(
            "".join(k[0] for k in ("top", "right", "bottom", "left") if o["pipe_pattern"][k])
            for o in objs
        )
        c["ends_in_closed_square_loop"] += openings == ("rb", "bl", "tr", "tl")
        c["all_target_angles_zero"] += all(o["target_angle"] % 360 == 0 for o in objs)
        for o in objs:
            if o["rotation_angle"] % 360:
                c["squares_that_rotate"] += 1
                c["rotating_squares_not_a_multiple_of_90"] += o["rotation_angle"] % 90 != 0
    return dict(c)


def check_o53(rows: Rows) -> dict:
    """O-53: does the answer need the clock TIME, or only the frame plus the offset?"""
    c: collections.Counter = collections.Counter()
    for r in rows:
        p = r["parameters"]
        hands = {o["symbol"]: o for o in p["objects"]}
        turn = hands["hour_hand"]["final_angle"] - hands["hour_hand"]["initial_angle"]
        expect = 30 * p["hours_to_add"]
        c["minute_hand_never_moves"] += (
            hands["minute_hand"]["initial_angle"] == hands["minute_hand"]["final_angle"]
        )
        c["hour_hand_turns_30deg_per_hour"] += (
            min((turn - expect) % 360, (turn + expect) % 360) < 0.01
        )
        c["final_frame_equals_first"] += p["hours_to_add"] % 12 == 0
    return dict(c)


def check_o47(rows: Rows) -> dict:
    """O-47: is the "exactly N moves" in the prompt the optimum (3x3 boards only)?"""
    import re

    c: collections.Counter = collections.Counter()
    for r in rows:
        p = r["parameters"]
        m = re.search(r"(\d+) moves?", r["prompt"])
        c["prompt_n_equals_solution_length"] += bool(m) and int(m.group(1)) == p["solution_length"]
        if p["size"] != 3:
            continue
        start, goal = [0] * 9, [0] * 9
        for o in p["objects"]:
            if o.get("value"):
                start[o["initial_position"][0] * 3 + o["initial_position"][1]] = o["value"]
                goal[o["target_position"][0] * 3 + o["target_position"][1]] = o["value"]
        seen, queue, best = {tuple(start)}, deque([(tuple(start), 0)]), None
        while queue:
            s, d = queue.popleft()
            if s == tuple(goal):
                best = d
                break
            z = s.index(0)
            for dr, dc in MOVES:
                rr, cc = z // 3 + dr, z % 3 + dc
                if 0 <= rr < 3 and 0 <= cc < 3:
                    nxt = list(s)
                    nxt[z], nxt[rr * 3 + cc] = nxt[rr * 3 + cc], nxt[z]
                    if tuple(nxt) not in seen:
                        seen.add(tuple(nxt))
                        queue.append((tuple(nxt), d + 1))
        c["boards_3x3"] += 1
        c["solution_length_is_optimal_3x3"] += best == p["solution_length"]
    return dict(c)


def _check_graph(rows: Rows, directed: bool) -> dict:
    """G-31 / G-32: is the minimum-hop path unique, and what picks the ground truth on ties?"""
    c: collections.Counter = collections.Counter()
    for r in rows:
        p = r["parameters"]
        adj: dict[int, list[int]] = collections.defaultdict(list)
        if directed:
            for a, b in p["edges"]:
                adj[a].append(b)
            gt = p["shortest_path"]
        else:
            adj.update({int(k): list(v) for k, v in p["edges"].items()})
            gt = p["path"]
        s, t = p["start_node"], p["end_node"]
        dist, parent, queue = {s: 0}, {s: None}, deque([s])
        while queue:
            u = queue.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v], parent[v] = dist[u] + 1, u
                    queue.append(v)
        count = {s: 1}
        for v in sorted(dist, key=dist.get):
            if v != s:
                count[v] = sum(count[u] for u in dist if dist[u] == dist[v] - 1 and v in adj[u])
        first_found = [t]
        while parent[first_found[-1]] is not None:
            first_found.append(parent[first_found[-1]])
        c["gt_is_minimum_hops"] += len(gt) - 1 == dist[t]
        if count[t] > 1:
            c["clips_with_several_minimum_hop_paths"] += 1
            c["tie_resolved_by_generator_edge_order"] += gt == first_found[::-1]
    return dict(c)


CHECKS: dict[str, Callable[[Rows], dict]] = {
    "G-41": check_g41,
    "G-165": check_g165,
    "O-52": check_o52,
    "O-44": check_o44,
    "O-53": check_o53,
    "O-47": check_o47,
    "G-31": lambda rows: _check_graph(rows, directed=True),
    "G-32": lambda rows: _check_graph(rows, directed=False),
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parquet", type=str, required=True, help="VBVR metadata.parquet (glob ok)")
    p.add_argument("--metadata", type=Path, required=True, help="our video,prompt training CSV")
    p.add_argument("--families", nargs="*", default=sorted(CHECKS))
    p.add_argument("--out", type=Path, default=Path("outputs/analysis/gt_conventions.json"))
    return p.parse_args()


def main() -> None:
    """Run the parameter checks and write one JSON report."""
    args = parse_args()
    matches = sorted(glob.glob(os.path.expanduser(args.parquet)))
    if not matches:
        raise SystemExit(f"no parquet matches {args.parquet}")
    rows = load_family_rows(Path(matches[0]), args.metadata, set(args.families))
    report = {"parquet": matches[0], "metadata": str(args.metadata), "families": {}}
    for short in args.families:
        result = {"clips": len(rows[short]), **CHECKS[short](rows[short])}
        report["families"][short] = result
        logger.info("%-6s %s", short, json.dumps(result))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1))
    logger.info("wrote %s", args.out)


if __name__ == "__main__":
    main()
