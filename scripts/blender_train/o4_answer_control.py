"""O-4 supplementary G1 controls: wrong substitutions the standard perturbations never make.

The standard controls drop, shift, delay or recolour the first symbol, which is rarely the
target. Each of these must be rejected:

* ``wrong_shape``  - the new symbol has the next shape in ``SHAPES`` (same colour);
* ``wrong_color``  - the new symbol has the next colour in ``COLORS`` (same shape);
* ``wrong_slot``   - the neighbouring symbol is replaced; the marked one stays;
* ``no_change``    - nothing is replaced (the new symbol never appears);
* ``wrong_border`` - the red border marks the neighbouring symbol.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o4_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o4
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
CONTROLS = ("wrong_shape", "wrong_color", "wrong_slot", "no_change", "wrong_border")
SHAPES = ["square", "hexagon", "diamond", "circle", "triangle", "star"]
COLORS = [(50, 100, 220), (50, 200, 200), (50, 180, 50), (255, 140, 50),
          (255, 100, 150), (180, 50, 180), (220, 50, 50), (230, 200, 50)]  # fmt: skip


def mutate(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    t, n = rec.answer["target_index"], rec.scene["n"]
    nb = t + 1 if t + 1 < n else t - 1
    new = r.entity("new_symbol")
    if kind == "wrong_shape":
        shape = SHAPES[(SHAPES.index(new.attrs["shape"]) + 1) % len(SHAPES)]
        new.geom = o4.shape_geom(shape)
    elif kind == "wrong_color":
        new.color = COLORS[(COLORS.index(tuple(new.color)) + 1) % len(COLORS)]
    elif kind == "wrong_slot":
        # The dissolve moves to the neighbour; each symbol stays in its own slot.
        old, other = r.entity(f"sym_{t}"), r.entity(f"sym_{nb}")
        old_track, other_track = old.track, other.track
        old.track = [dict(s, x=o4.slot_x(t, n)) for s in other_track]
        other.track = [dict(s, x=o4.slot_x(nb, n)) for s in old_track]
        for s in new.track:
            s["x"] = o4.slot_x(nb, n)
    elif kind == "no_change":
        old = r.entity(f"sym_{t}")
        for s in old.track:
            s.pop("alpha", None)
            s["visible"] = True
        for s in new.track:
            s["visible"] = False
            s.pop("alpha", None)
    elif kind == "wrong_border":
        for s in r.entity("border").track:
            s["x"] = o4.slot_x(nb, n)
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rec = adapters.build(clip)
    out = []
    for kind in CONTROLS:
        res = check_clip(mutate(rec, kind), video)
        out.append({"clip": clip.clip_id, "control": kind, "passed": res.passed,
                    "n": rec.scene["n"], "reasons": res.reasons[:3]})  # fmt: skip
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o4.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(o4.FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    summary = {
        k: [
            sum(r["control"] == k for r in rows),
            sum(r["control"] == k and r["passed"] for r in rows),
        ]
        for k in CONTROLS
    }
    report = {
        "checked_and_wrongly_passed": summary,
        "wrongly_passed": [r for r in rows if r["passed"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-4.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
