"""G-48 wrong-answer controls for gate G1: a ball that reaches another target must fail.

The standard controls move, delay, drop or recolour the whole ball. The G-48 answer is
which target the ball reaches, so these controls keep the start, the arrow and the clip's
timing and change only where the route ends:

* ``next_target`` / ``prev_target``: the route's last point moved to the neighbouring
  target (the ball and its trail end one target lower / higher);
* ``steeper`` / ``shallower``: the reflection route from the same start with the slope
  scaled by 1.15 / 0.87, run until it reaches the target column's depth (every contact
  moves, the end point is off the targets' column order).

Each replaces the ball track and the trail with the wrong route at the record's frame law
and must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g48_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import g48
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family

KINDS = ("next_target", "prev_target", "steeper", "shallower")


def zigzag(start: np.ndarray, slope: float, lo: float, hi: float, y_end: float) -> np.ndarray:
    """Reflection route between x = lo and x = hi from ``start`` (moving right and down)."""
    pts = [start.copy()]
    p, dx = start.copy(), 1.0
    while p[1] < y_end - 1e-6:
        wall = hi if dx > 0 else lo
        t = abs(wall - p[0])
        q = np.array([wall, p[1] + slope * t])
        if q[1] >= y_end:
            q = np.array([p[0] + dx * (y_end - p[1]) / slope, y_end])
            pts.append(q)
            break
        pts.append(q)
        p, dx = q, -dx
    return np.array(pts)


def wrong(clip, kind: str):
    """A params copy whose route ends elsewhere; None when the control does not apply."""
    p = copy.deepcopy(clip.parameters)
    route = np.array(p["bounce_points"], float)
    ids = sorted(int(t["id"]) for t in p["targets"])
    hit = int(p["hit_target_id"])
    if kind in ("next_target", "prev_target"):
        other = hit + (1 if kind == "next_target" else -1)
        if other not in ids:
            return None
        t = next(q for q in p["targets"] if int(q["id"]) == other)
        route[-1] = [t["x"], t["y"]]
    else:
        ln = g48.lane(float(p["wall_distance"]))
        d = route[1] - route[0]
        slope = abs(d[1] / d[0]) * (1.15 if kind == "steeper" else 0.87)
        route = zigzag(route[0], slope, ln["lo"], ln["hi"], float(route[-1][1]))
    p["bounce_points"] = route.tolist()
    return p


def record_for(clip, params: dict):
    """The record built from (possibly wrong) parameters, invariants unchecked."""
    c = copy.copy(clip)
    c.parameters = params
    orig = g48.check_params
    g48.check_params = lambda q: g48.lane(float(q["wall_distance"]))
    try:
        return g48.build(c)
    finally:
        g48.check_params = orig


def _one(args: tuple) -> dict:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = g48.build(clip)
    out = {"clip": clip.clip_id, "true": check_clip(rec, video).passed, "wrong": {}}
    for k in KINDS:
        p = wrong(clip, k)
        if p is not None:
            out["wrong"][k] = check_clip(record_for(clip, p), video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    root = a.source / "G-48"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-48", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(k in r["wrong"] for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(r["wrong"].get(k, False) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))
    _ = math


if __name__ == "__main__":
    main()
