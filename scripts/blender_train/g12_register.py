"""G-12 source-defect register over all 10,000 clips (CPU, about a minute).

Counts, per clip, from the parameters and the ported generator route
(:mod:`think_gen.blender_train.adapters.g12`):

* ``crosses_end_early``     - the horizontal-first legs step on the end cell before the last
                              reward;
* ``collects_out_of_order`` - a leg crosses a reward scheduled later (collected there);
* ``tied_order``            - another reward order has the same minimum Manhattan length and
                              a different horizontal-first cell sequence;
* ``order_not_minimal``     - the recorded order is longer than the minimum (expected 0);
* frame-count and frames-per-cell distribution of the timing model.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g12_register.py [--out PATH]
"""

from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

from think_gen.blender_train.adapters import g12
from think_gen.blender_train.params import iter_family


def manhattan(a: tuple, b: tuple) -> int:
    """Grid distance."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def tour(start: tuple, stops: list, end: tuple) -> int:
    """Length of start -> stops -> end."""
    pts = [start, *stops, end]
    return sum(manhattan(a, b) for a, b in zip(pts, pts[1:]))


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--out", type=Path, default=Path("outputs/blender-train-1m/g1/G-12_register.json")
    )
    a = ap.parse_args()
    counts: Counter = Counter()
    frames: Counter = Counter()
    per_cell: Counter = Counter()
    examples: dict[str, list[str]] = {}
    for clip in iter_family("G-12"):
        p = clip.parameters
        start, end = tuple(p["start"]), tuple(p["end"])
        rewards = {r["id"]: tuple(r["position"]) for r in p["rewards"]}
        order = list(p["reward_order"])
        stops = [rewards[i] for i in order]
        best = min(
            tour(start, [rewards[i] for i in perm], end) for perm in itertools.permutations(rewards)
        )
        flags = g12.defects(p)
        if tour(start, stops, end) != best:
            flags.append("order_not_minimal")
        seq = g12.route(start, stops, end)
        alts = {
            tuple(g12.route(start, [rewards[i] for i in perm], end))
            for perm in itertools.permutations(rewards)
            if tour(start, [rewards[i] for i in perm], end) == best
        }
        if len(alts - {tuple(seq)}) > 0:
            flags.append("tied_order")
        for f in flags:
            counts[f] += 1
            examples.setdefault(f, [])
            if len(examples[f]) < 5:
                examples[f].append(clip.clip_id)
        counts["clips"] += 1
        hold, k = g12.timing(len(seq) - 1)
        frames[2 * hold + k * (len(seq) - 1)] += 1
        per_cell[k] += 1
    report = {
        "family": "G-12",
        "counts": dict(counts),
        "examples": examples,
        "frames_per_cell": dict(sorted(per_cell.items())),
        "frame_counts": dict(sorted(frames.items())),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "examples"}))


if __name__ == "__main__":
    main()
