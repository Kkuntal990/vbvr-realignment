"""O-75 wrong-answer controls for gate G1: settling to a wrong state must be rejected.

The standard controls drop, move, delay or recolour a liquid column. The O-75 answer is the
common level the columns settle to and how they get there, so these keep the apparatus,
the colour and the hold and change only the answer:

* ``wrong_level``  - the columns settle 6 cm above the mean (volume not conserved);
* ``low_level``    - the columns settle 6 cm below the mean;
* ``no_settling``  - the levels never move (k ~ 0);
* ``too_fast``     - k four times larger (wrong damping, reaches equilibrium early);
* ``swapped``      - the initial levels of the two most different tubes swapped.

Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o75_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import o75
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("wrong_level", "low_level", "no_settling", "too_fast", "swapped")


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    p = copy.deepcopy(clip.parameters)
    if kind == "wrong_level":
        p["equilibrium_level"] = float(p["equilibrium_level"]) + 60.0
    elif kind == "low_level":
        p["equilibrium_level"] = float(p["equilibrium_level"]) - 60.0
    elif kind == "no_settling":
        p["decay_constant"] = 1e-6
    elif kind == "too_fast":
        p["decay_constant"] = float(p["decay_constant"]) * 4
    else:
        cs = o75.centres(int(p["num_tubes"]))
        vis = [i for i in range(len(cs)) if cs[i] > 0]
        lv = [float(p["tubes"][i]["initial_level"]) for i in vis]
        a, b = vis[lv.index(min(lv))], vis[lv.index(max(lv))]
        if abs(lv[vis.index(a)] - lv[vis.index(b)]) < 30:
            return None
        ta, tb = p["tubes"][a], p["tubes"][b]
        ta["initial_level"], tb["initial_level"] = tb["initial_level"], ta["initial_level"]
    rec = o75.build(SourceClip(clip.family, clip.clip_id, clip.video, clip.prompt, p))
    # Keep the source's frame count: the controls test the answer, not the clip length.
    want = o75.frames_of(float(clip.parameters["total_time"]))
    if rec.frames != want:
        for e in rec.entities:
            e.track = (e.track + [e.track[-1]] * want)[:want]
        rec.frames = want
    return rec


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(o75.build(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    root = a.source / "O-75"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("O-75", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
