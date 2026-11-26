"""O-47 wrong-answer controls for gate G1: a wrong solution or wrong numbering must be rejected.

The standard controls drop, move, delay or recolour a tile. Every O-47 tile has the same
colour, so the answer lives in WHICH numbered tile moves where. These keep the board, the
colour and the slide timing and change only that:

* ``other_walk``   - tied clips: a different N-move walk that also solves the board;
* ``swap_numbers`` - two tiles' numbers exchanged (every position right, identities wrong);
* ``short``        - the last move never happens (the board stops one move short).

Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o47_answer_control.py --limit 40
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

from think_gen.blender_train.adapters import o47
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("other_walk", "swap_numbers", "short")


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    rec = o47.build(clip)
    if kind == "other_walk":
        p = clip.parameters
        start, goal = o47.layouts(p)
        ws = o47.walks(start, goal, int(p["size"]), int(p["solution_length"]))
        mine = [tuple(c) for c in rec.answer["blank_path"]]
        other = next((w for w in ws if w != mine), None)
        if other is None:
            return None
        with mock.patch.object(o47, "route", lambda c: (other, len(ws), "control")):
            return o47.build(clip)
    if kind == "swap_numbers":
        bad = copy.deepcopy(rec)
        a, b = bad.entity("number_1"), bad.entity("number_2")
        a.geom.params["text"], b.geom.params["text"] = "2", "1"
        return bad
    path = [tuple(c) for c in rec.answer["blank_path"]][:-1]
    if len(path) < 2:
        return None
    with (
        mock.patch.object(o47, "route", lambda c: (path, 1, "control")),
        mock.patch.object(o47, "frames_of", lambda moves: rec.frames),
    ):
        try:
            return o47.build(clip)
        except ValueError:
            pass
    # build() refuses a route that does not reach the target; replay it by hand instead.
    bad = copy.deepcopy(rec)
    last = rec.answer["moves"][-1]
    t = bad.entity(f"tile_{last['tile']}")
    n = bad.entity(f"number_{last['tile']}")
    s0 = t.track[last["start"]]
    for f in range(last["start"], rec.frames):
        t.track[f] = dict(s0)
        n.track[f] = dict(n.track[last["start"]])
    return bad


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(o47.build(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--ties", action="store_true", help="only clips with a tracked tied route")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    root = a.source / "O-47"
    ids = sorted(p.name for p in root.iterdir())
    if a.ties:
        ids = [i for i in ids if i in o47.tracked_routes()]
    ids = ids[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("O-47", ids=set(ids))]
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
