"""Wrong-answer controls for G-7 (gate G1 supplement).

G-7's answer is which bin each item ends in, and the order in which the items move. The
standard G1 perturbations shift every item by 40 px or delay all of them together; none puts
an item into a wrong bin or swaps two items' turns. This script builds both from the
source-faithful record (:func:`think_gen.blender_train.adapters.g7.g1_record`) and requires
G1 to reject them:

* ``wrong_bin``   - the first item lands in the next bin (same offset inside the bin);
* ``wrong_order`` - the first item and the first item of another bin trade turns.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g7_answer_control.py \
        --source outputs/blender-train-1m/source --limit 40 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g7
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

logger = logging.getLogger(__name__)
KINDS = ("wrong_bin", "wrong_order")


def _retrack(rec: TaskRecord, eid: str, a: tuple, z: tuple, k: int) -> None:
    """Move item ``eid`` (and its drawn outline) from ``a`` to ``z`` on item ``k``'s turn."""
    track = [
        state(a[0] + (z[0] - a[0]) * g7.progress(f, k), a[1] + (z[1] - a[1]) * g7.progress(f, k))
        for f in range(rec.frames)
    ]
    for e in rec.entities:
        if e.id == eid or e.attrs.get("part_of") == eid:
            e.track = [dict(s) for s in track]


def wrong_answer(clip: SourceClip, kind: str) -> TaskRecord:
    """The source-faithful record with one wrong bin or two items' turns swapped."""
    p = clip.parameters
    rec = copy.deepcopy(g7.g1_record(clip))
    items, bins = p["items"], {b["id"]: b for b in p["bins"]}
    it0 = items[0]
    a0 = (it0["initial_x"], it0["initial_y"])
    if kind == "wrong_bin":
        b0 = bins[it0["bin_index"]]
        b1 = bins[(it0["bin_index"] + 1) % len(bins)]
        z = (b1["x"] + it0["final_x"] - b0["x"], it0["final_y"])
        _retrack(rec, "item_0", a0, z, 0)
        return rec
    j = next(k for k, it in enumerate(items) if it["bin_index"] != it0["bin_index"])
    itj = items[j]
    _retrack(rec, "item_0", a0, (it0["final_x"], it0["final_y"]), j)
    _retrack(rec, f"item_{j}", (itj["initial_x"], itj["initial_y"]),
             (itj["final_x"], itj["final_y"]), 0)  # fmt: skip
    return rec


def _one(args: tuple) -> dict:
    clip, video = args
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        out[kind] = check_clip(wrong_answer(clip, kind), video).passed
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "G-7"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-7", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        k: {"checked": len(rows), "wrongly_passed": [r["clip"] for r in rows if r[k]]}
        for k in KINDS
    }
    logger.info(json.dumps({"family": "G-7", "clips": len(rows), "controls": summary}))


if __name__ == "__main__":
    main()
