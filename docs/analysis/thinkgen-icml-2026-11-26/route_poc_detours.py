"""Score a local navigation heuristic and split saved planner outcomes by detour length."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
from route_pair_learning import grid, tied_route_transfer


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def markers(board):
    return [tuple(map(int, np.argwhere(channel)[0][::-1])) for channel in board[1:3]]


def greedy_route_length(board, order):
    """Take the legal unvisited neighbor nearest the goal, breaking ties in order."""
    current, goal = markers(board)
    seen = {current}
    height, width = board.shape[1:]
    while current != goal:
        candidates = []
        for direction in order:
            dx, dy = grid.DIRS[direction]
            x, y = current[0] + dx, current[1] + dy
            if 0 <= x < width and 0 <= y < height and not board[0, y, x] and (x, y) not in seen:
                candidates.append((x, y))
        if not candidates:
            return None
        current = min(candidates, key=lambda step: manhattan(step, goal))
        seen.add(current)
    return len(seen) - 1


def stratify(outcomes, overheads):
    return {
        "all": int(sum(outcomes)),
        "no_detour": sum(
            int(ok) for ok, extra in zip(outcomes, overheads, strict=True) if extra == 0
        ),
        "detour": sum(int(ok) for ok, extra in zip(outcomes, overheads, strict=True) if extra > 0),
    }


def main(root):
    pairs = tied_route_transfer()
    ids = [media for media, _, _ in pairs]
    overheads = [length - manhattan(*markers(boards[0])) for _, boards, length in pairs]
    result = {
        "pair_count": len(pairs),
        "extra_moves_over_manhattan": dict(sorted(Counter(overheads).items())),
        "greedy_both_worlds_correct": {},
        "planner_both_worlds_correct": {},
    }
    for order in ("LUDR", "RDLU", "ULRD", "DRLU"):
        outcomes = [
            all(greedy_route_length(board, order) == length for board in boards)
            for _, boards, length in pairs
        ]
        result["greedy_both_worlds_correct"][order] = stratify(outcomes, overheads)
    arms = {}
    for name in ("pair-learning", "random-start", "dense-learning", "state-controls"):
        data = json.loads((root / f"transfer-{name}.json").read_text())
        if data["transfer_ids"] != ids:
            raise ValueError(f"Transfer sample or ordering differs for {name}")
        for row in data["runs"]:
            arms.setdefault(row["arm"], []).append(row)
            result["planner_both_worlds_correct"].setdefault(row["arm"], {})[row["seed"]] = (
                stratify(row["transfer_pair_outcomes"], overheads)
            )
    result["paired_comparisons"] = {}
    for left, right in (
        ("dense", "individual"),
        ("random_start", "random_hard"),
        ("paired", "individual"),
    ):
        comparison = {}
        for split, field in (("unique", "full_pair_outcomes"), ("tied", "transfer_pair_outcomes")):

            def outcome(arm):
                return np.array([r[field] for r in sorted(arms[arm], key=lambda r: r["seed"])])

            by_source = (outcome(left) - outcome(right)).mean(axis=0)
            rng = np.random.default_rng(2711)
            draws = rng.choice(by_source, size=(30000, len(by_source)), replace=True).mean(axis=1)
            comparison[split] = dict(
                pairs=len(by_source),
                delta=float(by_source.mean()),
                interval=np.quantile(draws, [0.025, 0.975]).tolist(),
            )
        result["paired_comparisons"][left + "_minus_" + right] = comparison
    (root / "detours.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
