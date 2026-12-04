"""Count symbolic intervention pairs in two VBVR training families, without rendering.

Run from the dataset repository with its Python environment:
    .venv/bin/python -B docs/analysis/thinkgen-icml-2026-11-26/pair_feasibility.py

The count unit is a source layout with at least one admissible edit. Outputs include
example media IDs, counts before image/visibility review, and distinct source groups.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict, deque
from itertools import chain, permutations, product
from pathlib import Path

import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO.parent / "vbvr-blender-train/src"))
from think_gen.blender_train.adapters import g31, grid  # noqa: E402
from think_gen.blender_train.params import clip_id_from_video  # noqa: E402


def rows(directory, family):
    files = sorted(directory.glob(f"{family}.*.parquet"))
    if len(files) != 1:
        raise ValueError(f"Expected one {family} input shard in {directory}, found {files}")
    table = pq.read_table(files[0], columns=["ground_truth_video_path", "metadata_json"])
    for row in table.to_pylist():
        scene = json.loads(row["metadata_json"])
        yield (
            clip_id_from_video(row["ground_truth_video_path"]),
            scene["task_id"],
            scene["parameters"],
        )


def rooted_graph_key(n, edges, start, end):
    """Exact directed isomorphism key with start/end distinguished, independent of layout."""
    edges = set(edges)
    groups = defaultdict(list)
    for v in set(range(n)) - {start, end}:
        signature = (
            sum(dst == v for _, dst in edges),
            sum(src == v for src, _ in edges),
            (start, v) in edges,
            (v, start) in edges,
            (end, v) in edges,
            (v, end) in edges,
        )
        groups[signature].append(v)
    groups = [permutations(groups[key]) for key in sorted(groups)]
    codes = []
    for permuted in product(*groups):
        order = (start, end, *chain.from_iterable(permuted))
        rank = {v: i for i, v in enumerate(order)}
        codes.append(sum(1 << (rank[a] * n + rank[b]) for a, b in edges))
    return n, min(codes)


def graph_stats(directory):
    counts, examples = Counter(), {}
    ids, tasks, geometry, topologies, eligible_topologies, eligible_geometry = (
        set() for _ in range(6)
    )
    for media, task, p in rows(directory, "G-31"):
        ids.add(media)
        tasks.add(task)
        n, start, end = p["num_nodes"], p["start_node"], p["end_node"]
        edges = list(map(tuple, p["edges"]))
        xy = list(map(tuple, p["positions"]))
        layout = (
            xy[start],
            xy[end],
            tuple(sorted(xy)),
            tuple(sorted((xy[a], xy[b]) for a, b in edges)),
        )
        topology = rooted_graph_key(n, edges, start, end)
        geometry.add(layout)
        topologies.add(topology)
        original = g31.bfs_route(n, edges, start, end)
        if original != p["shortest_path"] or g31.count_shortest(n, edges, start, end) != 1:
            continue
        counts["unique_and_matches_stored_route"] += 1
        found = False
        for i, (a, b) in enumerate(edges):
            for x in range(n):
                if x in (a, b) or (a, x) in edges or (x, a) in edges:
                    continue
                edit = edges[:i] + [(a, x)] + edges[i + 1 :]
                if g31.count_shortest(n, edit, start, end) != 1:
                    continue
                other = g31.bfs_route(n, edit, start, end)
                if len(other) == len(original) and other != original:
                    examples.setdefault("unique", [media, (a, b), (a, x), original, other])
                    found = True
                    break
            if found:
                break
        if found:
            counts["unique_equal_length_pairs"] += 1
            eligible_topologies.add(topology)
            eligible_geometry.add(layout)
    return dict(
        counts,
        media_ids=len(ids),
        metadata_task_ids=len(tasks),
        source_layouts=len(geometry),
        rooted_topologies=len(topologies),
        eligible_source_layouts=len(eligible_geometry),
        eligible_rooted_topologies=len(eligible_topologies),
        examples=examples,
    )


def grid_key(start, end, obstacles):
    """Canonical grid geometry under the eight square symmetries, preserving start/end roles."""
    states = []
    points = [start, end, *obstacles]
    for _ in range(4):
        for cells in (points, [(grid.N - 1 - x, y) for x, y in points]):
            states.append((cells[0], cells[1], tuple(sorted(cells[2:]))))
        points = [(grid.N - 1 - y, x) for x, y in points]
    return min(states)


def distances(start, blocked):
    """BFS distance and number of shortest routes from the supplied start to every cell."""
    dist = {start: 0}
    ways = {start: 1}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in grid.DIRS.values():
            point = x + dx, y + dy
            if not (0 <= point[0] < grid.N and 0 <= point[1] < grid.N) or point in blocked:
                continue
            d = dist[x, y] + 1
            if point not in dist:
                dist[point], ways[point] = d, ways[x, y]
                queue.append(point)
            elif dist[point] == d:
                ways[point] += ways[x, y]
    return dist, ways


def optimal_cells(forward, backward, end):
    """Cells on any and on every shortest route, without committing to a BFS tie break."""
    dist, ways = forward
    back, tail = backward
    any_route = {c for c in dist if c in back and dist[c] + back[c] == dist[end]}
    every_route = {c for c in any_route if ways[c] * tail[c] == ways[end]}
    return any_route, every_route


def grid_stats(directory):
    counts, examples = Counter(), {}
    ids, tasks, layouts, symmetries, eligible, unique = (set() for _ in range(6))
    for media, task, p in rows(directory, "G-15"):
        ids.add(media)
        tasks.add(task)
        start, end = tuple(p["start"]), tuple(p["end"])
        obstacles = list(map(tuple, p["obstacles"]))
        blocked = set(obstacles)
        layouts.add((start, end, tuple(sorted(obstacles))))
        key = grid_key(start, end, obstacles)
        symmetries.add(key)
        dist, ways = distances(start, blocked)
        any_original, mandatory = optimal_cells((dist, ways), distances(end, blocked), end)
        d, n = dist[end], ways[end]
        counts["unique_source"] += n == 1
        # Equal-length optimal sets can be disjoint only if the new obstacle blocks
        # every old optimum. Any unblocked old optimum remains legal after the edit.
        original = grid.bfs_path(start, end, blocked, "LUDR")
        paired = unique_pair = False
        first_moves = {cell for cell in any_original if dist[cell] == 1}
        furthest_first_move_change = 0
        for new in original[1:-1]:
            if new not in mandatory:
                continue
            for old in sorted(obstacles):
                changed = blocked - {old} | {new}
                other_dist, other_ways = distances(start, changed)
                if other_dist.get(end) != d:
                    continue
                # On this stricter subset, the first legal optimal action changes
                # even though both obstacle cells are distant from the agent.
                separation = min(abs(start[0] - x) + abs(start[1] - y) for x, y in (old, new))
                if separation >= 2 and separation > furthest_first_move_change:
                    to_goal, _ = distances(end, changed)
                    if all(to_goal.get(cell) != d - 1 for cell in first_moves):
                        furthest_first_move_change = separation
                if not paired:
                    any_edited, mandatory_edited = optimal_cells(
                        (other_dist, other_ways), distances(end, changed), end
                    )
                    forced_change = (mandatory - any_edited) | (mandatory_edited - any_original)
                    remote = [
                        c
                        for c in sorted(forced_change)
                        if all(abs(c[0] - x) + abs(c[1] - y) >= 2 for x, y in (old, new))
                    ]
                    counts["first_edit_remote_compulsory_cell"] += bool(remote)
                    if remote:
                        examples.setdefault("remote", [media, old, new, remote[0]])
                paired = True
                if n == 1 and other_ways[end] == 1:
                    unique_pair = True
                    if "unique" not in examples:
                        examples["unique"] = [
                            media,
                            old,
                            new,
                            original,
                            grid.bfs_path(start, end, changed, "LUDR"),
                        ]
        counts["different_first_action_at_distance_2_or_more"] += furthest_first_move_change >= 2
        counts["different_first_action_at_distance_3_or_more"] += furthest_first_move_change >= 3
        if paired:
            eligible.add(key)
            counts["disjoint_equal_length_pairs"] += 1
        if unique_pair:
            unique.add(key)
            counts["unique_equal_length_pairs"] += 1
    return dict(
        counts,
        media_ids=len(ids),
        metadata_task_ids=len(tasks),
        source_layouts=len(layouts),
        source_layouts_up_to_square_symmetry=len(symmetries),
        eligible_up_to_square_symmetry=len(eligible),
        unique_pairs_up_to_square_symmetry=len(unique),
        examples=examples,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--shards",
        type=Path,
        default=REPO / "outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet.by-family",
    )
    args = parser.parse_args()
    for family, stats in (("G-31", graph_stats), ("G-15", grid_stats)):
        print(json.dumps({family: stats(args.shards)}, indent=2), flush=True)
