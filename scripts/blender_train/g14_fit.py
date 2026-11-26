"""Check the G-14 / G-17 route and timing rules against tracked source clips.

Tracks the agent (G-14 purple, G-17 yellow) in every ``ground_truth.mp4`` under
``--source/<family>``, maps its centroid to the cell it passes through (within 6 px of a
cell centre), and compares the cell sequence, the frame count and the per-frame centre with
the adapter's record. It also scores every alternative route rule (all 24 BFS neighbour
orders, for a BFS rooted at the leg's start, a BFS rooted at its goal, and A*; for G-14
also which cells a leg treats as blocked), so the adapter's rule is the
one the source supports, not an assumption. Evidence for ``adapters/g14.py`` and
``adapters/g17.py``.

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g14_fit.py --family G-14 \
        --source outputs/blender-train-1m/source --workers 8 [--out PATH]

Run it through ``cluster_run.py`` (it decodes 200 videos).
"""

from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters.g14 import astar_path
from think_gen.blender_train.adapters.grid import bfs_path
from think_gen.blender_train.params import clip_id_from_video, iter_family

CELL = 102
AGENT = {"G-14": (127, 0, 126), "G-17": (252, 198, 0)}
ORDERS = ["".join(o) for o in itertools.permutations("UDLR")]


def track(job: tuple[str, Path]) -> tuple[int, list[list[int]], list]:
    """(frame count, agent cell sequence, per-frame centroid or None) of one source clip."""
    family, path = job
    cv2.setNumThreads(1)
    col = np.array(AGENT[family][::-1], np.int16)  # BGR
    cap = cv2.VideoCapture(str(path))
    n, seq, cents = 0, [], []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        n += 1
        m = np.abs(f.astype(np.int16) - col).sum(-1) < 90
        ys, xs = np.nonzero(m)
        if len(xs) < 200:
            cents.append(None)
            continue
        x, y = xs.mean() + 0.5, ys.mean() + 0.5
        cents.append((round(float(x), 2), round(float(y), 2)))
        c = [round((x - CELL / 2) / CELL), round((y - CELL / 2) / CELL)]
        near = abs(x - CELL / 2 - CELL * c[0]) < 6 and abs(y - CELL / 2 - CELL * c[1]) < 6
        if near and (not seq or seq[-1] != c):
            seq.append(c)
    cap.release()
    return n, seq, cents


METHODS = ("bfs", "bfs_from_goal", "astar")


def leg(a: tuple, b: tuple, blocked: set, order: str, method: str = "bfs") -> list | None:
    """One leg ``a -> b`` under a candidate search: BFS from ``a`` (parents of the first
    discovery), BFS rooted at ``b`` (parents followed from ``a``), or A* (Manhattan
    heuristic, FIFO among equal f, ``adapters.g14.astar_path``)."""
    try:
        if method == "bfs_from_goal":
            return bfs_path(b, a, blocked, order)[::-1]
        if method == "astar":
            return astar_path(a, b, blocked, order)
        return bfs_path(a, b, blocked, order)
    except ValueError:
        return None


def route14(p: dict, order: str, variant: str, method: str = "bfs") -> list[list[int]]:
    """G-14 route under a candidate rule (``variant`` names what a leg treats as blocked)."""
    st = sorted(p["color_stops"], key=lambda s: s["order"])
    cells = [tuple(s["position"]) for s in st]
    end = tuple(p["end"])
    stops = [tuple(p["start"]), *cells, end]
    path = [stops[0]]
    for i in range(len(stops) - 1):
        a, b = stops[i], stops[i + 1]
        later = {c for c in cells[i + 1 :] if c not in (a, b)}
        with_end = later | ({end} if b != end else set())
        if variant == "none":
            seg = leg(a, b, set(), order, method)
        elif variant == "later":
            seg = leg(a, b, later, order, method)
        elif variant == "later+end":
            seg = leg(a, b, with_end, order, method) or leg(a, b, later, order, method)
        else:  # "later+end_unless_longer": the end only when avoiding it costs nothing
            free = leg(a, b, later, order, method)
            avoid = leg(a, b, with_end, order, method)
            seg = avoid if avoid is not None and len(avoid) == len(free) else free
        path += seg[1:]
    return [list(c) for c in path]


def route17(p: dict, order: str, method: str = "bfs") -> list[list[int]]:
    """G-17 route under a candidate search and neighbour order."""
    obst = set(tuple(o) for o in p["obstacles"])
    return [list(c) for c in leg(tuple(p["start"]), tuple(p["end"]), obst, order, method)]


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=sorted(AGENT))
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    root = a.source / a.family
    vids = {clip_id_from_video(str(p)): p for p in sorted(root.rglob("ground_truth.mp4"))}
    with ProcessPoolExecutor(a.workers) as ex:
        tracked = dict(
            zip(vids, ex.map(track, [(a.family, v) for v in vids.values()], chunksize=4))
        )
    stats: Counter = Counter()
    rules: Counter = Counter()
    flags: Counter = Counter()
    bad: dict[str, dict] = {}
    centre_err: list[float] = []
    tracked_routes: dict[str, list] = {}
    variants = ["none", "later", "later+end", "later+end_unless_longer"]
    for clip in iter_family(a.family, ids=set(vids)):
        rec = adapters.build(clip)
        n, seq, cents = tracked[clip.clip_id]
        ok_route = rec.answer["route"] == seq
        ok_frames = rec.frames == n
        stats["clips"] += 1
        stats["route"] += ok_route
        stats["frames"] += ok_frames
        flags.update(rec.flags)
        track_ = rec.entity("agent").track
        errs = [
            float(np.hypot(c[0] - s["x"], c[1] - s["y"]))
            for c, s in zip(cents, track_)
            if c is not None
        ]
        if errs:
            centre_err.append(float(np.median(errs)))
            stats["frames_centre_within_3px"] += max(errs) <= 3.0
        for order in ORDERS:
            for meth in METHODS:
                tag = f"{order}/{meth}"
                if a.family == "G-14":
                    for v in variants:
                        rules[f"{tag}/{v}"] += route14(clip.parameters, order, v, meth) == seq
                else:
                    rules[tag] += route17(clip.parameters, order, meth) == seq
        tracked_routes[clip.clip_id] = seq
        if not (ok_route and ok_frames):
            bad[clip.clip_id] = {"frames": [rec.frames, n], "route_ok": ok_route,
                                 "flags": rec.flags}  # fmt: skip
    out = {
        "family": a.family,
        **stats,
        "median_centre_error_px": round(float(np.median(centre_err)), 3) if centre_err else None,
        "worst_clip_median_centre_error_px": round(max(centre_err), 3) if centre_err else None,
        "flags": dict(flags),
        "rules_top": rules.most_common(8),
        "mismatch": bad,
        "tracked_routes": tracked_routes,
    }
    text = json.dumps(out, indent=1)
    print(text)
    if a.out:
        a.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
