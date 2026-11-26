"""G-35 wrong-answer controls for gate G1: a ball that ends elsewhere must be rejected.

The standard controls move, delay, drop or recolour the whole ball. The G-35 answer is
which target the ball comes to rest on (and the route that brings it there), so these
controls keep the start, the arrow and the source's time law and change only the route:

* ``next_target`` / ``prev_target``: the same route, its last leg ending on the
  neighbouring target circle instead (the wrong answer, one ring off);
* ``aim+2`` / ``aim-2``: the start direction turned by 2 deg, reflected exactly off the
  walls for the source route's length (every contact moves);
* ``contact-1`` / ``contact+1``: the exact reflection route to the same target with one
  contact fewer (vertical walls first) / one more on the vertical walls (a different bank
  shot to the same ring).

Each is replayed through :func:`adapters.g35.source_track` and must be rejected by
:func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g35_answer_control.py \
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

from think_gen.blender_train.adapters import g35
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("next_target", "prev_target", "aim+2", "aim-2", "contact-1", "contact+1")


def reflect_path(start: np.ndarray, angle_deg: float, length: float) -> np.ndarray:
    """Exact reflection route in the box from ``start`` along ``angle_deg`` (y up)."""
    p = start.astype(float).copy()
    a = math.radians(angle_deg)
    v = np.array([math.cos(a), -math.sin(a)])
    pts, left = [p.copy()], length
    while left > 1e-6:
        t, k = math.inf, 0
        for kk in (0, 1):
            if v[kk] > 1e-12:
                tt = (g35.HI - p[kk]) / v[kk]
            elif v[kk] < -1e-12:
                tt = (g35.LO - p[kk]) / v[kk]
            else:
                continue
            if tt < t:
                t, k = tt, kk
        if t <= 1e-9:  # on a wall, heading into it: reflect in place
            v[k] = -v[k]
            continue
        step = min(t, left)
        p = p + v * step
        left -= step
        pts.append(p.copy())
        if step == t:
            v[k] = -v[k]
    return np.array(pts)


def wrong(rec: TaskRecord, clip, kind: str) -> TaskRecord | None:
    """A copy of the G1 record whose ball follows a wrong route in the same frames."""
    p = clip.parameters
    src = g35.source_points(p)
    start = src[0]
    circles = {c["id"]: np.array(c["position"], float) for c in p["circles"]}
    tid = int(p["target_circle"])
    if kind in ("next_target", "prev_target"):
        other = tid + (1 if kind == "next_target" else -1)
        if other not in circles:
            return None
        route = src.copy()
        route[-1] = circles[other]
    elif kind.startswith("aim"):
        length = float(np.linalg.norm(np.diff(src, axis=0), axis=1).sum())
        route = reflect_path(start, float(p["angle"]) + (2.0 if kind == "aim+2" else -2.0), length)
    else:
        hx, hy, _ = g35.contacts(src)
        if kind == "contact+1":
            hx += 1
        elif hx > 0:
            hx -= 1
        elif hy > 0:
            hy -= 1
        else:
            return None
        try:
            route, _, _ = g35.exact_route(tuple(start), tuple(circles[tid]), hx, hy)
        except ValueError:
            return None
    r = copy.deepcopy(rec)
    r.entity("ball").track = [state(x, y) for x, y in g35.source_track(route)]
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = g35.g1_record(clip)
    out = {"clip": clip.clip_id, "true": check_clip(rec, video).passed, "wrong": {}}
    for k in KINDS:
        w = wrong(rec, clip, k)
        if w is not None:
            out["wrong"][k] = check_clip(w, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    root = a.source / "G-35"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-35", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(k in r["wrong"] for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(r["wrong"].get(k, False) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
