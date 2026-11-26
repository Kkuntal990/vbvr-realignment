"""G-26 wrong-answer controls for gate G1: the arrow must mark the named object.

The standard G1 controls perturb whole tracks; the G-26 answer is WHICH object the arrow
marks after the swap. The matching wrong answers: the arrow under the other object
(``other_object``), the objects left in place with the arrow under the named object's
start (``no_swap``), and no arrow at all (``no_arrow``). Each must be rejected by
:func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g26_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g26
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("other_object", "no_swap", "no_arrow")


def wrong(clip, rec: TaskRecord, kind: str) -> TaskRecord:  # noqa: ANN001
    """A wrong-answer copy of ``rec``."""
    if kind == "other_object":
        other = "original_right" if rec.answer["arrow"] == "original_left" else "original_left"
        r = g26.build(clip, arrow=other)
        r.validate()
        return r
    r = copy.deepcopy(rec)
    if kind == "no_arrow":
        r.entities = [e for e in r.entities if e.id != "arrow"]
        return r
    # no_swap: objects stay where they started; arrow under the named object's start.
    for e in r.entities:
        if e.id in ("object1", "object2"):
            e.track = [dict(e.track[0]) for _ in e.track]
    target = r.entity(rec.answer["target"])
    for s in r.entity("arrow").track:
        s["x"] = target.track[0]["x"]
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "true_passed": check_clip(rec, video).passed}
    out["wrongly_passed"] = {k: check_clip(wrong(clip, rec, k), video).passed for k in KINDS}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    root = a.source / "G-26"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-26", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        "clips": len(rows),
        "true_passed": sum(r["true_passed"] for r in rows),
        "wrongly_passed": {k: sum(r["wrongly_passed"][k] for r in rows) for k in KINDS},
        "passing_wrong": [(r["clip"], k) for r in rows for k in KINDS if r["wrongly_passed"][k]],
    }
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
