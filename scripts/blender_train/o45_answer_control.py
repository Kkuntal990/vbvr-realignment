"""Family control for O-45 (gate G1 supplement).

The four standard G1 perturbations act on the first task entity only. ``wrong_answer``
replaces what the dissolve reveals and must be rejected by G1:

* colour types: the answer circle in the shown colour farthest from the answer (skipped
  when that is within the gate's 60 RGB tolerance: G1 cannot tell them apart);
* shape / mixed: another shape of the clip's cycle (else a square / circle);
* direction: the arrow turned a quarter turn;
* numbers: the answer plus one, with the answer row re-laid out by glyph width as the
  source does.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o45_answer_control.py \
        --limit 200 [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o45
from think_gen.blender_train.gate_g1 import COLOR_TOL, check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
FAMILY = "O-45"
TURN = {
    "top": "left", "left": "bottom", "bottom": "right", "right": "top",
    "top-left": "bottom-left", "bottom-left": "bottom-right",
    "bottom-right": "top-right", "top-right": "top-left",
}  # fmt: skip


def wrong_answer(rec: TaskRecord) -> TaskRecord | None:
    """The record with a wrong element revealed (None if G1 cannot see the difference)."""
    r = copy.deepcopy(rec)
    sc = r.scene
    n, ttype = sc["n"], sc["task_type"]
    ans = r.entity("answer")
    if sc["kind"] == "arithmetic":
        v = int(sc["values"][-1]) + 1
        after = [str(x) for x in sc["values"][:-1]] + [str(v)]
        xs = o45.number_layout(after, n)
        for i, x in enumerate(xs):
            e = ans if i == n - 1 else r.entity(f"num_{i}")
            for s in e.track:
                s["x"] = x
        ans.geom.params["text"] = str(v)
        return r
    if ttype == "color_cycle":
        cols = [tuple(c) for c in sc["colors"][:-1]]
        wrong = max(cols, key=lambda c: math.dist(c, ans.color))
        if math.dist(wrong, ans.color) <= COLOR_TOL:
            return None
        ans.color = wrong
        return r
    if ttype == "direction_cycle":
        d = TURN[sc["values"][-1]]
        x = sc["slots"][-1]
        parts = o45.arrow_parts(d, o45.SCALE[n])
        ents = [ans, r.entity("answer_head1"), r.entity("answer_head2")]
        for e, (dx, dy, g, ang) in zip(ents, parts):
            e.geom = g
            for s in e.track:
                s["x"], s["y"], s["angle"] = round(x + dx, 2), round(o45.MID_Y + dy, 2), ang
        return r
    shapes = [s for s in sc["shapes"] if s != sc["shapes"][-1]]
    other = shapes[0] if shapes else ("square" if sc["shapes"][-1] == "circle" else "circle")
    ans.geom = o45.shape_geom(other, o45.SCALE[n])
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "type": rec.scene["task_type"]}
    bad = wrong_answer(rec)
    if bad is not None:
        res = check_clip(bad, video)
        out["wrong_answer"] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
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
    checked = [r for r in rows if "wrong_answer" in r]
    bad = [r for r in checked if r["wrong_answer"]["wrongly_passed"]]
    logger.info(
        json.dumps(
            {
                "family": FAMILY,
                "wrong_answer": {
                    "checked": len(checked),
                    "skipped": len(rows) - len(checked),
                    "wrongly_passed": [r["clip"] for r in bad],
                },
            }
        )
    )
    for r in bad:
        logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
