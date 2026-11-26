"""Wrong-answer controls for G-200 (gate G1 supplement).

G-200's answer is which number gets the circle, and it rests on the printed digits. The
standard G1 perturbations drop, shift, delay or recolour an entity; none circles the wrong
number or prints a wrong value. This script builds both from the record and requires G1 to
reject them:

* ``wrong_choice`` - the circle grows round the runner-up instead of the maximum;
* ``wrong_digits`` - the maximum is printed one lower (``96`` -> ``95``), same centre and
  colour, so only the glyphs differ.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g200_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g200
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("wrong_choice", "wrong_digits")


def wrong_answer(clip: SourceClip, kind: str) -> TaskRecord:
    """The record with the circle on the runner-up, or the maximum printed one lower."""
    rec = copy.deepcopy(g200.build(clip))
    nums = rec.answer["numbers"]
    target = rec.answer["max_index"]
    if kind == "wrong_choice":
        other = max((i for i in range(len(nums)) if i != target), key=lambda i: nums[i])
        cx, cy = rec.entity(f"number_{other}").attrs["center"]
        for s in rec.entity("ring").track:
            s["x"], s["y"] = cx, cy
        return rec
    e = rec.entity(f"number_{target}")
    text = str(nums[target] - 1)
    bx0, by0, bx1, by1 = g200.text_box(text)
    cx, cy = e.attrs["center"]
    e.geom.params["text"] = text
    for s in e.track:
        s["x"] = cx - (bx1 - bx0) / 2
        s["y"] = cy - (by1 - by0) / 2 + g200.TEXT_DY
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
    root = a.source / g200.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(g200.FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        k: {"checked": len(rows), "wrongly_passed": [r["clip"] for r in rows if r[k]]}
        for k in KINDS
    }
    logger.info(json.dumps({"family": g200.FAMILY, "clips": len(rows), "controls": summary}))


if __name__ == "__main__":
    main()
