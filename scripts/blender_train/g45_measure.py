"""Measure the G-45 source facts the adapter relies on, from the staged source videos.

For every staged clip:

* recover the wall grid from ``first_frame.png`` (median of each cell interior < 60) and
  compare it with the clip's parameters; on a mismatch, find the parameter set among all
  10,000 whose grid matches (the register in ``adapters/data/g45_register.json``);
* track the green agent's centroid on every frame and turn it into a cell route (frames
  sit on cell centres or on midpoints between two cells);
* compare with the adapter: route (tree path start -> target key -> target door), frame
  count ``3 + k * moves``, and the frame on which the target key's pixels leave its cell.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g45_measure.py [--limit 200]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters import g45
from think_gen.blender_train.params import iter_family

CELL = g45.CELL


def recover_grid(first_frame: Path) -> list[list[int]]:
    """Wall grid from the abstract first frame."""
    im = cv2.imread(str(first_frame), cv2.IMREAD_GRAYSCALE)
    return [
        [int(np.median(im[int(r * CELL) + 5 : int((r + 1) * CELL) - 5,
                          int(c * CELL) + 5 : int((c + 1) * CELL) - 5]) < 60)
         for c in range(g45.N)]
        for r in range(g45.N)
    ]  # fmt: skip


def track(video: Path, key_cell: tuple, key_color: list) -> tuple[list, list]:
    """Agent centroid (cell units) and target-key pixel count in its cell, per frame."""
    cv2.setNumThreads(1)
    cap = cv2.VideoCapture(str(video))
    pts, counts = [], []
    r, c = key_cell
    y0, y1, x0, x1 = int(r * CELL), int((r + 1) * CELL), int(c * CELL), int((c + 1) * CELL)
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = f[:, :, ::-1].astype(np.int16)
        h = f[::2, ::2]
        g = (h[..., 1] > 180) & (h[..., 0] < 90) & (h[..., 2] < 90)
        ys, xs = np.nonzero(g)
        pts.append((xs.mean() * 2 / CELL - 0.5, ys.mean() * 2 / CELL - 0.5) if len(xs) else None)
        counts.append(int((np.abs(f[y0:y1, x0:x1] - key_color).sum(-1) < 120).sum()))
    return pts, counts


def route_from_track(pts: list) -> list | None:
    """Cell route ``(row, col)`` from per-frame centroids (cell centres or midpoints)."""
    q = [(round(x * 2) / 2, round(y * 2) / 2) for x, y in pts]
    cur = (int(q[0][1]), int(q[0][0]))
    route = [cur]
    for x, y in q[1:]:
        if x == int(x) and y == int(y):
            nxt = (int(y), int(x))
            if nxt == cur:
                continue
        else:
            nxt = (round(2 * y - cur[0]), round(2 * x - cur[1]))
        if abs(nxt[0] - cur[0]) + abs(nxt[1] - cur[1]) != 1:
            return None
        route.append(nxt)
        cur = nxt
    return route


def measure(job: tuple) -> dict:
    """All facts for one clip."""
    clip, drawn, root = job
    d = root / clip.clip_id
    rec = g45._record(clip, drawn, [])
    tgt = rec.answer["target"]
    key = rec.entity(f"key_{tgt}")
    pts, counts = track(d / "ground_truth.mp4", tuple(key.attrs["cell"]), list(key.color))
    out = {"clip": clip.clip_id, "frames": len(pts), "pred_frames": rec.frames}
    if any(p is None for p in pts):
        out["route_ok"] = False
        return out
    out["route_ok"] = route_from_track(pts) == [tuple(c) for c in rec.answer["route"]]
    base = counts[0]
    present = [n >= 0.4 * base for n in counts]
    last = max(f for f, p in enumerate(present) if p)
    out["pickup"] = last + 1
    out["pred_pickup"] = rec.answer["pickup_frame"]
    out["moves"] = rec.answer["moves"]
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    root = a.source / "G-45"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    every = list(iter_family("G-45"))
    by_grid = {json.dumps(c.parameters["grid"]): c for c in every}
    staged = {c.clip_id: c for c in every if c.clip_id in set(ids)}
    found, jobs = {}, []
    trees = sum(g45.is_tree(c.parameters["grid"]) for c in every)
    for i in ids:
        clip = staged[i]
        grid = recover_grid(root / i / "first_frame.png")
        drawn = clip.parameters
        if grid != clip.parameters["grid"]:
            match = by_grid.get(json.dumps(grid))
            found[i] = match.clip_id if match else None
            drawn = match.parameters if match else drawn
        jobs.append((clip, drawn, root))
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(measure, jobs))
    summary = Counter()
    for r in rows:
        summary["frames_ok"] += r["frames"] == r["pred_frames"]
        summary["route_ok"] += bool(r.get("route_ok"))
        summary["pickup_ok"] += r.get("pickup") == r.get("pred_pickup")
    fast = sorted(r["moves"] for r in rows if r.get("moves") and r["frames"] == 3 + r["moves"])
    slow = sorted(r["moves"] for r in rows if r.get("moves") and r["frames"] == 3 + 2 * r["moves"])
    print(json.dumps({
        "clips": len(rows), **summary, "perfect_mazes_of_10000": trees,
        "video_shows_instance": found, "register": g45.register(),
        "slow_moves_max": slow[-1] if slow else None, "fast_moves_min": fast[0] if fast else None,
        "mismatches": [r for r in rows if not (r.get("route_ok") and r["frames"] == r["pred_frames"]
                                               and r.get("pickup") == r.get("pred_pickup"))],
    }, indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
