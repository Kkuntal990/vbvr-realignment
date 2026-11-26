"""Wrong-answer control for the static-mark families G-138 and G-158 (gate G1 supplement).

The four standard G1 perturbations never move the answer mark onto a different object. For
families whose whole answer is *which* object gets the mark, this script does: it moves
the G-138 contour to another shape, or a G-158 ring onto a solid point, and requires G1 to
reject every such record.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g138_answer_control.py \
        --family G-138 --limit 20 [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g138
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)


def wrong_answer(rec: TaskRecord) -> TaskRecord | None:
    """The record with its answer mark moved to a non-answer object (None if impossible)."""
    r = copy.deepcopy(rec)
    if r.family == "G-138":
        mark = r.entity("contour")
        other = next(
            e for e in r.entities if e.kind != "answer_contour" and e.id != mark.attrs["target"]
        )
        mark.attrs["target"] = other.id
        mark.geom = g138.contour_geom(other.kind, tuple(other.attrs["size"]))
    else:
        rings = [e for e in r.entities if e.kind == "marker_ring"]
        solids = [e for e in r.entities if e.kind == "solid_point"]
        if not rings or not solids:
            return None
        mark, other = rings[0], solids[0]
        mark.attrs["target"] = other.id
    x, y = other.track[0]["x"], other.track[0]["y"]
    for s in mark.track:
        s["x"], s["y"] = x, y
    return r


def _one(args: tuple) -> dict:
    family, clip, video = args
    rec = adapters.build(clip)
    cal = getattr(adapters.adapter(family), "calibrate", None)
    bad = wrong_answer(rec)
    if bad is None:
        return {"clip": clip.clip_id, "skipped": True}
    res = check_clip(bad, video, cal)
    return {"clip": clip.clip_id, "wrongly_passed": res.passed, "reasons": res.reasons[:3]}


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["G-138", "G-158"])
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [(a.family, clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    checked = [r for r in rows if not r.get("skipped")]
    blind = [r["clip"] for r in checked if r["wrongly_passed"]]
    logger.info(json.dumps({"family": a.family, "checked": len(checked), "wrongly_passed": blind}))
    for r in checked[:3]:
        logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
