"""Family controls for O-38 (gate G1 supplement).

The four standard G1 perturbations act on the first task entity only, which in O-38 is the
bottom-most object and often partly covered. These controls aim at the answer - which
objects vanish - and must all be rejected by G1:

* ``wrong_keep``  - the most visible non-majority object does not fade;
* ``wrong_fade``  - the most visible majority object fades like the others;
* ``wrong_keep_small`` - the smallest fully visible non-majority object does not fade (a
  small object sits near other objects' 3 px edge bands, the known G1 gap).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o38_answer_control.py \
        --limit 200 [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o38
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, TaskRecord, constant_track

logger = logging.getLogger(__name__)
FAMILY = "O-38"


def _pick(rec: TaskRecord, majority: bool, small: bool = False) -> Entity | None:
    objs = [e for e in rec.entities if e.attrs["majority"] == majority]
    if small:
        objs = [e for e in objs if e.attrs["visible0"] >= 0.999]
        return min(objs, key=lambda e: e.attrs["size"]) if objs else None
    return max(objs, key=lambda e: (e.attrs["visible0"] * e.attrs["size"] ** 2, e.id))


def _keep(rec: TaskRecord, small: bool) -> TaskRecord | None:
    r = copy.deepcopy(rec)
    e = _pick(r, False, small)
    if e is None:
        return None
    s = e.track[0]
    e.track = constant_track(r.frames, x=s["x"], y=s["y"])
    e.attrs.pop("xfade", None)  # now in both pictures of the dissolve
    return r


def wrong_keep(rec: TaskRecord) -> TaskRecord | None:
    """A non-majority object stays."""
    return _keep(rec, False)


def wrong_keep_small(rec: TaskRecord) -> TaskRecord | None:
    """The smallest fully visible non-majority object stays."""
    return _keep(rec, True)


def wrong_fade(rec: TaskRecord) -> TaskRecord | None:
    """A majority object fades."""
    r = copy.deepcopy(rec)
    e = _pick(r, True)
    s = e.track[0]
    e.track = o38.fading_track(s["x"], s["y"], r.frames)
    e.attrs["xfade"] = "before"  # only in the first picture of the dissolve
    return r


CONTROLS = {
    "wrong_keep": wrong_keep,
    "wrong_fade": wrong_fade,
    "wrong_keep_small": wrong_keep_small,
}


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for name, fn in CONTROLS.items():
        bad = fn(rec)
        if bad is None:
            continue
        res = check_clip(bad, video)
        out[name] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {}
    for name in CONTROLS:
        checked = [r for r in rows if name in r]
        summary[name] = {
            "checked": len(checked),
            "wrongly_passed": [r["clip"] for r in checked if r[name]["wrongly_passed"]],
        }
    logger.info(json.dumps({"family": FAMILY, **summary}))
    for r in rows:
        if any(r.get(n, {}).get("wrongly_passed") for n in CONTROLS):
            logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
