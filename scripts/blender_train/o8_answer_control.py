"""Wrong-answer control and answer readout for O-8 (gate G1 supplement).

The O-8 answer is D's final rotation (46 values, 7.5 degrees apart). G1 explains every
source pixel within 6 px of a record entity of its colour plus a 3 px boundary band, so a
record whose D is off by one step (the shape's far corner moves 10-16 px, the marker dot
10 px) or by a symmetry of the outline (a hexagon at R + 60) can pass. This script

1. runs G1 on wrong-answer records for the first ``--g1-limit`` clips, for the record:
   ``step_minus`` / ``step_plus`` (R -+ 7.5), ``quarter`` (R + 90) and ``half`` (R + 180),
   skipping any that equals 0 or R modulo 360, and counts how many G1 wrongly passes;
2. reads both rotations from the source directly with the marker dot: the centroid of the
   largest dark disc in the B cell (first frame) and the D cell (last frame) gives the
   clockwise turn from the dot's rest angle (135 degrees). Each readout must be within
   ``TOL`` degrees of the record's ``rotation_angle``, and every wrong answer further.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o8_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--g1-limit 20] [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o8
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
TOL = 3.0  # degrees; wrong answers are >= 7.5 away
REST = math.degrees(math.atan2(-o8.DOT_AT[1], o8.DOT_AT[0]))  # 135: dot angle, y up


def wrong_answers(rot: float) -> dict[str, float]:
    """Wrong final rotations that are neither 0 nor the answer (mod 360)."""
    out = {}
    for k, d in (("step_minus", -7.5), ("step_plus", 7.5), ("quarter", 90.0), ("half", 180.0)):
        w = (rot + d) % 360
        if w % 360 not in (0.0, rot % 360):
            out[k] = w
    return out


def with_answer(rec: TaskRecord, rot: float) -> TaskRecord:
    """``rec`` with D turning to ``rot``."""
    r = copy.deepcopy(rec)
    d = r.entity("cell_D")
    obj = {"center": [d.track[0]["x"], d.track[0]["y"]], "symbol": d.attrs["symbol"],
           "color": list(d.color)}  # fmt: skip
    new = {e.id: e for e in o8.answer_cells(obj, rot)}
    r.entities = [new.get(e.id, e) for e in r.entities]
    r.answer = {**r.answer, "rotation_cw": rot}
    return r


def dot_turn(img: np.ndarray, cx: int, cy: int) -> float | None:
    """Clockwise turn (degrees, 0-360) of the marker dot in the cell centred at (cx, cy)."""
    w = img[cy - 140 : cy + 140, cx - 140 : cx + 140].astype(int)
    dark = (w.sum(-1) < 80).astype(np.uint8)  # the dot is ~(0, 2, 0); navy (0, 0, 139) is not
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(dark)
    if n < 2:
        return None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    x, y = cen[k] - 140
    return (REST - math.degrees(math.atan2(-y, x))) % 360


def ang_err(a: float, b: float) -> float:
    """Absolute angular difference in degrees."""
    return abs((a - b + 180) % 360 - 180)


def _one(args: tuple) -> dict:
    clip, video, first, final, run_g1 = args
    rec = adapters.build(clip)
    rot = float(rec.answer["rotation_cw"])
    f0 = np.asarray(Image.open(first).convert("RGB"))
    fl = np.asarray(Image.open(final).convert("RGB"))
    b, d = rec.entity("cell_B"), rec.entity("cell_D")
    got_b = dot_turn(f0, int(b.track[0]["x"]), int(b.track[0]["y"]))
    got_d = dot_turn(fl, int(d.track[-1]["x"]), int(d.track[-1]["y"]))
    wrong = wrong_answers(rot)
    out = {
        "clip": clip.clip_id,
        "rotation": rot,
        "readout_b": None if got_b is None else round(got_b, 2),
        "readout_d": None if got_d is None else round(got_d, 2),
        "readout_ok": got_b is not None
        and got_d is not None
        and ang_err(got_b, rot) <= TOL
        and ang_err(got_d, rot) <= TOL,
        "wrong_rejected_by_readout": got_d is not None
        and all(ang_err(got_d, w) > TOL for w in wrong.values()),
    }
    if run_g1:
        out["g1_wrongly_passed"] = {
            k: check_clip(with_answer(rec, w), video).passed for k, w in wrong.items()
        }
    return out


def _init() -> None:
    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--g1-limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "O-8"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("O-8", ids=set(ids))}
    jobs = [
        (clips[i], root / i / "ground_truth.mp4", root / i / "first_frame.png",
         root / i / "final_frame.png", n < a.g1_limit)
        for n, i in enumerate(ids)
        if i in clips
    ]  # fmt: skip
    with ProcessPoolExecutor(a.workers, initializer=_init) as ex:
        rows = list(ex.map(_one, jobs))
    g1 = [r["g1_wrongly_passed"] for r in rows if "g1_wrongly_passed" in r]
    kinds = ("step_minus", "step_plus", "quarter", "half")
    report = {
        "clips": len(rows),
        "tolerance_deg": TOL,
        "readout_correct": sum(r["readout_ok"] for r in rows),
        "max_readout_error_deg": max(
            max(ang_err(r["readout_b"], r["rotation"]), ang_err(r["readout_d"], r["rotation"]))
            for r in rows
            if r["readout_b"] is not None and r["readout_d"] is not None
        ),
        "wrong_answers_rejected_by_readout": sum(r["wrong_rejected_by_readout"] for r in rows),
        "g1_wrong_answer_records": sum(len(x) for x in g1),
        "g1_wrongly_passed": sum(sum(x.values()) for x in g1),
        "g1_wrongly_passed_by_kind": {k: sum(x.get(k, False) for x in g1) for k in kinds},
        "misses": [r for r in rows if not (r["readout_ok"] and r["wrong_rejected_by_readout"])],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-8-answer-control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "misses"}))


if __name__ == "__main__":
    main()
