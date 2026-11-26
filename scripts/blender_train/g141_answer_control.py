"""Wrong-answer controls for G-141 (gate G1 supplement).

The four standard G1 perturbations never change *which* polygon is circled or how many
sides a polygon has; a heptagon recorded as an octagon differs from the source by ~2 px of
outline, inside G1's edge band. This script makes those wrong records and requires G1 (with
the adapter's ``g1_check`` side-count supplement) to reject every one:

* ``ring_moved``   the ring is drawn round the next polygon instead of the target;
* ``target_minus`` the target polygon is recorded with one side fewer;
* ``rival_plus``   the most-sided non-target polygon is recorded with one side more than the
                   target (so the record's own answer would be wrong).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g141_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g141
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("ring_moved", "target_minus", "rival_plus")


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    shapes = [e for e in r.entities if e.kind == "polygon"]
    ring = r.entity("ring")
    t = next(i for i, e in enumerate(shapes) if e.id == ring.attrs["target"])
    if kind == "ring_moved":
        other = shapes[(t + 1) % len(shapes)]
        ring.attrs["target"] = other.id
        ring.geom.params["r"] = round(g141.RING_GROW * other.attrs["size"], 3)
        for s in ring.track:
            s["x"], s["y"] = other.track[0]["x"], other.track[0]["y"]
    elif kind == "target_minus":
        e = shapes[t]
        e.geom.params["points"] = g141.polygon(e.attrs["num_edges"] - 1, e.attrs["size"])
    elif kind == "rival_plus":
        rival = max((e for e in shapes if e.id != shapes[t].id), key=lambda e: e.attrs["num_edges"])
        rival.geom.params["points"] = g141.polygon(
            shapes[t].attrs["num_edges"] + 1, rival.attrs["size"]
        )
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
        res = check_clip(wrong(rec, kind), video, None, g141.g1_check)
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
    root = a.source / "G-141"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-141", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-141", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
