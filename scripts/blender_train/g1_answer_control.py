"""Wrong-answer controls for G-1 (object trajectory) and G-2 (reorder objects), gate G1 supplement.

The four standard G1 perturbations move every task entity together, so none of them asks
whether G1 can tell a wrong *answer* from the right one. Here each record is replaced by a
plausible wrong solution and G1 must reject every one:

G-1
  ``stop_short``   the object stops at 75 % of the way to the outline;
  ``wrong_target`` the object travels the same distance in a direction turned 90 deg;
  ``wrong_shape``  the object is drawn as another shape class (its outline unchanged).
G-2
  ``wrong_pair``   the first partner swaps with a different object (the second partner's
                   neighbour), so the wrong two objects change places;
  ``mirrored``     ordinals counted from the right (the mirror-image pair swaps);
  ``no_swap``      nothing moves.

A control whose wrong record draws the same final picture as the right one (e.g. the
wrong pair is two identical objects) is skipped and counted: it cannot be told apart.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g1_answer_control.py \
        --family G-1 --source outputs/blender-train-1m/source --limit 40 [--workers 8]

Writes ``outputs/blender-train-1m/g1/<F>.answer_control.json``.
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g1, g2
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.raster import render
from think_gen.blender_train.record import TaskRecord, state

logger = logging.getLogger(__name__)
CONTROLS = {
    "G-1": ("stop_short", "wrong_target", "wrong_shape"),
    "G-2": ("wrong_pair", "mirrored", "no_swap"),
}
OTHER_SHAPE = {"circle": "square", "square": "triangle", "triangle": "diamond", "diamond": "circle"}


def _g1_wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    r = copy.deepcopy(rec)
    obj = r.entity("object")
    sx, sy = rec.scene["start"]
    ex, ey = rec.scene["end"]
    if kind == "wrong_shape":
        other = OTHER_SHAPE[obj.attrs["shape"]]
        obj.geom = g1.shape_geom(other)
        obj.attrs["shape"] = other
        return r
    if kind == "stop_short":
        tx, ty = sx + 0.75 * (ex - sx), sy + 0.75 * (ey - sy)
    else:  # wrong_target: same distance, direction turned 90 deg (towards the canvas centre)
        dx, dy = ex - sx, ey - sy
        cands = [(sx - dy, sy + dx), (sx + dy, sy - dx)]
        tx, ty = min(cands, key=lambda p: math.hypot(p[0] - 512, p[1] - 512))
    obj.track = [
        state(sx + (tx - sx) * g1.progress(f), sy + (ty - sy) * g1.progress(f))
        for f in range(r.frames)
    ]
    return r


def _g2_wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    n = rec.scene["num_objects"]
    i, j = rec.scene["swap"]
    if kind == "no_swap":
        pair = None
    elif kind == "mirrored":
        pair = (n - 1 - i, n - 1 - j)
    else:  # wrong_pair: i swaps with j's neighbour (towards i if possible)
        k = j - 1 if j > i else j + 1
        if k == i:
            k = j + 1 if j > i else j - 1
        if not 0 <= k < n or k == i:
            return None
        pair = (i, k)
    if pair is not None and sorted(pair) == sorted((i, j)):
        return None
    r = copy.deepcopy(rec)
    xs = rec.scene["slots_x"]
    y = rec.scene["row_y"]
    for e in r.entities:
        k = int(e.attrs["slot"])
        if pair is not None and k in pair:
            t = xs[pair[1] if k == pair[0] else pair[0]]
            e.track = [state(xs[k] + (t - xs[k]) * g2.progress(f), y) for f in range(r.frames)]
        else:
            e.track = [state(xs[k], y) for _ in range(r.frames)]
    return r


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """The record with a wrong answer of type ``kind`` (None when not constructible)."""
    return _g1_wrong(rec, kind) if rec.family == "G-1" else _g2_wrong(rec, kind)


def same_final(a: TaskRecord, b: TaskRecord) -> bool:
    """Whether two records draw the same last frame (a control that cannot be seen)."""
    fa = np.asarray(render(a, a.frames - 1, size=256)).astype(int)
    fb = np.asarray(render(b, b.frames - 1, size=256)).astype(int)
    return int((np.abs(fa - fb).sum(-1) > 30).sum()) < 20


def _one(args: tuple) -> dict:
    family, clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "controls": {}}
    for kind in CONTROLS[family]:
        bad = wrong(rec, kind)
        if bad is None:
            out["controls"][kind] = "n/a"
            continue
        if same_final(rec, bad):
            out["controls"][kind] = "invisible"
            continue
        res = check_clip(bad, video)
        out["controls"][kind] = "WRONGLY_PASSED" if res.passed else "rejected"
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=sorted(CONTROLS))
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [(a.family, clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {k: {} for k in CONTROLS[a.family]}
    for r in rows:
        for k, v in r["controls"].items():
            summary[k][v] = summary[k].get(v, 0) + 1
    report = {
        "family": a.family,
        "clips": len(rows),
        "summary": summary,
        "wrongly_passed": [r["clip"] for r in rows if "WRONGLY_PASSED" in r["controls"].values()],
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.family}.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
