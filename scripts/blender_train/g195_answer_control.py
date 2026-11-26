"""Wrong-answer controls for G-195 (gate G1 supplement).

The four standard G1 perturbations never change *which* rectangle is circled or how close a
rectangle is to 2:1. This script makes records with a wrong answer and requires G1 (with the
adapter's ``g1_check`` size supplement) to reject every one:

* ``ring_moved``   the ring is drawn round the next rectangle (with that rectangle's radius);
* ``ring_dropped`` no ring at all;
* ``rival_2to1``   the rectangle closest to 2:1 after the target is recorded exactly 2:1
                   (long side kept), so the record's own answer would be wrong.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g195_answer_control.py \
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
from think_gen.blender_train.adapters import g195
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("ring_moved", "ring_dropped", "rival_2to1")


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    rects = [e for e in r.entities if e.kind == "rectangle"]
    ring = r.entity("ring")
    t = next(i for i, e in enumerate(rects) if e.id == ring.attrs["target"])
    if kind == "ring_moved":
        o = rects[(t + 1) % len(rects)]
        ring.attrs["target"] = o.id
        ring.geom.params["r"] = round(g195.ring_radius(o.attrs["width"], o.attrs["height"]), 3)
        for s in ring.track:
            s["x"], s["y"] = o.track[0]["x"], o.track[0]["y"]
    elif kind == "ring_dropped":
        r.entities.remove(ring)
    elif kind == "rival_2to1":
        rival = min((e for e in rects if e.id != rects[t].id), key=lambda e: e.attrs["ratio_error"])
        w, h = rival.attrs["width"], rival.attrs["height"]
        if w >= h:
            rival.geom.params["h"] = w / 2
        else:
            rival.geom.params["w"] = h / 2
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
        res = check_clip(wrong(rec, kind), video, None, g195.g1_check)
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
    root = a.source / "G-195"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-195", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-195", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
