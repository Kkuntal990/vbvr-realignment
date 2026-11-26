"""Wrong-answer controls for G-165 (gate G1 supplement).

G1's standard controls drop, shift, delay and recolour entities; none of them puts the mark
on a wrong point or stops the circles in a wrong place while the mark stays put. This script
makes wrong records and requires G1 to reject every one:

* ``mark_low``      the mark is centred 30 px below the tangent point (inside the lower disc);
* ``mark_centre``   the mark is centred on the upper disc's final centre;
* ``gap``           both circles stop 20 px short of x = 512 (not touching), mark unchanged;
* ``overshoot``     both circles run 25 px past x = 512, mark unchanged;
* ``sides_swapped`` the upper circle comes from the right and the lower from the left.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g165_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g165
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("mark_low", "mark_centre", "gap", "overshoot", "sides_swapped")


def _retarget(r: TaskRecord, i: int, x0: float, x1: float) -> None:
    """Circle ``i`` (and its outline) slides from ``x0`` to ``x1`` on the source schedule."""
    for eid in (f"circle_{i}", f"outline_{i}"):
        for f, s in enumerate(r.entity(eid).track):
            s["x"] = round(x0 + (x1 - x0) * g165.progress(f), 2)


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    c0, c1 = r.entity("circle_0"), r.entity("circle_1")
    if kind in ("mark_low", "mark_centre"):
        dx, dy = (0.0, 30.0) if kind == "mark_low" else (0.0, -c0.attrs["radius"])
        for eid in ("mark_ring", "mark_dot"):
            for s in r.entity(eid).track:
                s["x"] += dx
                s["y"] += dy
    elif kind == "gap":
        _retarget(r, 0, c0.attrs["start"][0], 512.0 - 20.0)
        _retarget(r, 1, c1.attrs["start"][0], 512.0 + 20.0)
    elif kind == "overshoot":
        _retarget(r, 0, c0.attrs["start"][0], 512.0 + 25.0)
        _retarget(r, 1, c1.attrs["start"][0], 512.0 - 25.0)
    elif kind == "sides_swapped":
        _retarget(r, 0, 1024.0 - c0.attrs["start"][0], 512.0)
        _retarget(r, 1, 1024.0 - c1.attrs["start"][0], 512.0)
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        res = check_clip(wrong(rec, kind), video)
        out[kind] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "G-165"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-165", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-165", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
