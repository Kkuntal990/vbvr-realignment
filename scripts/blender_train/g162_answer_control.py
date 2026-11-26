"""Wrong-answer controls for G-162 (gate G1 supplement).

The four standard G1 perturbations never change *which* clock is circled or where a hand
points. This script makes those wrong records and requires G1 to reject every one:

* ``ring_moved``    the red circle is drawn round the next clock instead of the target;
* ``rival_twelve``  the next clock's hand is recorded at 12 o'clock (two candidates);
* ``target_off``    the target's hand is recorded 23 deg off 12 o'clock (the smallest
                    distractor angle in the family), so the record has no 12 o'clock clock.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g162_answer_control.py \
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
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
FAMILY = "G-162"
KINDS = ("ring_moved", "rival_twelve", "target_off")


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    hands = [e for e in r.entities if e.kind == "hour_hand"]
    ring = r.entity("ring")
    t = int(ring.attrs["clock"])
    other = hands[(t + 1) % len(hands)]
    if kind == "ring_moved":
        for s in ring.track:
            s["x"], s["y"] = other.track[0]["x"], other.track[0]["y"]
    elif kind == "rival_twelve":
        for s in other.track:
            s["angle"] = 90.0
    elif kind == "target_off":
        for s in hands[t].track:
            s["angle"] = 90.0 - 23.0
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
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": FAMILY, "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
