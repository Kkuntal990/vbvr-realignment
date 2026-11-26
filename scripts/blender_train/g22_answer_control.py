"""G-22 supplementary G1 controls: the attention box does not end on the other object.

The standard four controls (drop, shift, late, recolor) never leave the box on the wrong
object. With two identical objects the only wrong answers are a box that stays where it
started (``frozen``) and a box that starts on the other object and moves back
(``reversed``: the opposite ``direction``). G1 must reject both on every clip.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g22_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
FAMILY = "G-22"
CONTROLS = ("frozen", "reversed")


def frozen(rec: TaskRecord) -> TaskRecord:
    """The record with every box side held at its frame-0 state."""
    r = copy.deepcopy(rec)
    for e in r.entities:
        if e.kind == "attention_box_side":
            e.track = [dict(e.track[0]) for _ in e.track]
    return r


def reversed_clip(clip: SourceClip) -> SourceClip:
    """The clip with the opposite direction (box starts on the other object)."""
    c = copy.deepcopy(clip)
    d = c.parameters["direction"]
    c.parameters["direction"] = "left_to_right" if d == "right_to_left" else "right_to_left"
    return c


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    return {
        "clip": clip.clip_id,
        "frozen": check_clip(frozen(rec), video).passed,
        "reversed": check_clip(adapters.build(reversed_clip(clip)), video).passed,
    }


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    report = {
        "family": FAMILY,
        "controls": list(CONTROLS),
        "checked": len(rows),
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in CONTROLS},
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{FAMILY}_answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
