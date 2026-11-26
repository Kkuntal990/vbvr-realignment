"""Wrong-answer controls for G-4 (gate G1 supplement).

G-4's answer is *which* objects get an outline. The four standard G1 perturbations drop,
shift, delay or recolour the first object; none of them outlines a wrong object or leaves a
target unmarked. This script builds three wrong answers per clip from the source-faithful
record (:func:`think_gen.blender_train.adapters.g4.g1_record`) and requires G1 to reject
every one:

* ``moved``   - one target's outline drawn round a non-target object instead;
* ``missing`` - one target left without an outline;
* ``extra``   - an outline added round a non-target object.

``moved`` and ``extra`` are skipped on clips where every object is a target.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g4_answer_control.py \
        --source outputs/blender-train-1m/source --limit 40 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g4
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("moved", "missing", "extra")


def _band_for(rec: TaskRecord, like: Entity, obj: Entity, eid: str) -> Entity:
    """An outline entity with ``like``'s timing and colour round ``obj``."""
    e = copy.deepcopy(like)
    e.id = eid
    e.geom = g4.outline_geom(obj.attrs["shape"], float(obj.attrs["size"]))
    e.attrs = {k: v for k, v in like.attrs.items() if k != "target"}
    e.attrs["target"] = obj.id
    x, y = obj.track[0]["x"], obj.track[0]["y"]
    for s in e.track:
        s["x"], s["y"] = x, y
    return e


def wrong_answer(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """``rec`` with a wrong set of outlined objects (None if the clip cannot have one)."""
    r = copy.deepcopy(rec)
    bands = [e for e in r.entities if e.kind == "outline_band"]
    targets = {e.attrs["target"] for e in bands}
    others = [e for e in r.entities if e.id.startswith("obj_") and e.id not in targets]
    # Prefer a band that is a plain inset outline (not a resized rectangle's frame).
    plain = [e for e in bands if r.entity(e.attrs["target"]).attrs["shape"] != "rectangle"]
    band = (plain or bands)[0]
    if kind == "missing":
        r.entities = [e for e in r.entities if e is not band]
        return r
    if not others:
        return None
    other = others[0]
    if kind == "moved":
        idx = r.entities.index(band)
        r.entities[idx] = _band_for(r, band, other, band.id)
        return r
    r.entities.append(_band_for(r, band, other, f"outline_extra_{other.id}"))
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    rec = g4.g1_record(clip)
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        bad = wrong_answer(rec, kind)
        out[kind] = None if bad is None else check_clip(bad, video).passed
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
    root = a.source / "G-4"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-4", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        k: {
            "checked": sum(r[k] is not None for r in rows),
            "wrongly_passed": [r["clip"] for r in rows if r[k]],
        }
        for k in KINDS
    }
    logger.info(json.dumps({"family": "G-4", "clips": len(rows), "controls": summary}))


if __name__ == "__main__":
    main()
