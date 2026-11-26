"""Wrong-answer controls for O-66 (gate G1 supplement).

O-66's answer is which bin each animal ends in. The standard G1 perturbations drop, shift
(all animals together), delay or recolour; none puts one animal into a wrong bin. This
script builds two such records from the source-faithful record
(:func:`think_gen.blender_train.adapters.o66.g1_record`) and requires G1 to reject them:

* ``wrong_bin``  - the first animal ends in the same slot of the next bin;
* ``swap_bins``  - the first animal and an animal of another colour trade destinations.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o66_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import o66
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

logger = logging.getLogger(__name__)
KINDS = ("wrong_bin", "swap_bins")
BIN_PITCH = 291  # x distance between neighbouring bins (151 / 442 / 733)


def _retrack(rec: TaskRecord, aid: str, a: list, z: list) -> None:
    """Move animal ``aid`` (and its face parts) from ``a`` to ``z`` on the source timing."""
    track = [
        state(a[0] + (z[0] - a[0]) * o66.progress(f), a[1] + (z[1] - a[1]) * o66.progress(f))
        for f in range(rec.frames)
    ]
    for e in rec.entities:
        if e.id == aid or e.attrs.get("part_of") == aid:
            e.track = [dict(s) for s in track]


def wrong_answer(clip: SourceClip, kind: str) -> TaskRecord:
    """The source-faithful record with one animal in a wrong bin, or two swapped."""
    rec = copy.deepcopy(o66.g1_record(clip))
    animals = [e for e in rec.entities if e.kind == "animal"]
    a0 = animals[0]
    s0, g0 = a0.attrs["start"], a0.attrs["target"]
    if kind == "wrong_bin":
        x = g0[0] + BIN_PITCH if g0[0] + BIN_PITCH < 900 else g0[0] - 2 * BIN_PITCH
        _retrack(rec, a0.id, s0, [x, g0[1]])
        return rec
    other = next(e for e in animals if e.attrs["bin"] != a0.attrs["bin"])
    _retrack(rec, a0.id, s0, other.attrs["target"])
    _retrack(rec, other.id, other.attrs["start"], g0)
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
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o66.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(o66.FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        k: {"checked": len(rows), "wrongly_passed": [r["clip"] for r in rows if r[k]]}
        for k in KINDS
    }
    logger.info(json.dumps({"family": o66.FAMILY, "clips": len(rows), "controls": summary}))


if __name__ == "__main__":
    main()
