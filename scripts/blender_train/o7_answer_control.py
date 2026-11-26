"""Wrong-answer control and answer readout for O-7 (gate G1 supplement).

The O-7 answer is D's final colour. G1 scores colour with a 60 RGB tolerance, so a record
whose D colour is wrong by less than that (597 of 10,000 clips change colour by < 60 RGB
in total) is not rejected by the standard checks. This script

1. runs G1 on wrong-answer records for the first ``--g1-limit`` clips, for the record:
   ``no_change`` (D keeps the source colour) and ``nearest`` (D fades to the palette colour
   nearest the true target among those at least ``LEGIBLE`` RGB from it - the 400-colour
   palette has 225 colours with a neighbour closer than that, which no render or codec can
   be asked to separate), and counts how many G1 wrongly passes;
2. reads the answer from the source's last frame directly: the median colour of D's
   interior (the record's D mask eroded 6 px, away from the outline and seams) must lie
   within ``TOL`` RGB of the record's target, and every wrong answer must lie further than
   ``TOL`` from the readout.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o7_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--g1-limit 20] [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o7
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.raster import entity_mask
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
TOL = 12.0  # RGB; the readout's own error is measured and reported (max_readout_error)
LEGIBLE = 25.0  # the verifier's MIN_COLOR_SEP and the design's refusal bar


@lru_cache(maxsize=1)
def palette() -> tuple[tuple[int, int, int], ...]:
    """Every source/target colour of the family (400)."""
    cols = set()
    for c in iter_family("O-7"):
        cols.add(tuple(c.parameters["source_color"]))
        cols.add(tuple(c.parameters["target_color"]))
    return tuple(sorted(cols))


def wrong_answers(rec: TaskRecord, pal: tuple) -> dict[str, list[int]]:
    """Wrong D colours: no change, and the nearest legibly different palette colour."""
    tgt = np.asarray(rec.scene["target_color"])
    src = list(rec.scene["source_color"])
    others = [
        c for c in pal
        if list(c) != src and float(np.linalg.norm(np.subtract(c, tgt))) >= LEGIBLE
    ]  # fmt: skip
    near = min(others, key=lambda c: float(np.linalg.norm(np.subtract(c, tgt))))
    return {"no_change": src, "nearest": list(near)}


def with_answer(rec: TaskRecord, color: list[int]) -> TaskRecord:
    """``rec`` with D fading to ``color``."""
    r = copy.deepcopy(rec)
    d = r.entity("cell_D")
    d.track = o7.d_track([d.track[0]["x"], d.track[0]["y"]], r.scene["source_color"], color)
    d.color = tuple(color)
    r.answer = {**r.answer, "color": list(color)}
    return r


def readout(rec: TaskRecord, last: np.ndarray) -> list[float]:
    """Median RGB of D's interior on the source's last frame."""
    d = rec.entity("cell_D")
    m = entity_mask(rec, d, rec.frames - 1).astype(np.uint8)
    m = cv2.erode(m, np.ones((13, 13), np.uint8)).astype(bool)
    return np.median(last[m], axis=0).tolist()


def _one(args: tuple) -> dict:
    clip, video, final, run_g1, pal = args
    rec = adapters.build(clip)
    last = np.asarray(Image.open(final).convert("RGB")).astype(float)
    got = readout(rec, last)
    tgt = rec.scene["target_color"]
    err = float(np.linalg.norm(np.subtract(got, tgt)))
    wrong = wrong_answers(rec, pal)
    dist = {k: round(float(np.linalg.norm(np.subtract(got, v))), 1) for k, v in wrong.items()}
    out = {
        "clip": clip.clip_id,
        "flags": rec.flags,
        "readout": [round(v, 1) for v in got],
        "target": tgt,
        "readout_error": round(err, 2),
        "readout_ok": err <= TOL,
        "wrong_distance": dist,
        "wrong_rejected_by_readout": all(v > TOL for v in dist.values()),
    }
    if run_g1:
        out["g1_wrongly_passed"] = {
            k: check_clip(with_answer(rec, v), video).passed for k, v in wrong.items()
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
    root = a.source / "O-7"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("O-7", ids=set(ids))}
    pal = palette()
    jobs = [
        (clips[i], root / i / "ground_truth.mp4", root / i / "final_frame.png", n < a.g1_limit,
         pal)
        for n, i in enumerate(ids)
        if i in clips
    ]  # fmt: skip
    with ProcessPoolExecutor(a.workers, initializer=_init) as ex:
        rows = list(ex.map(_one, jobs))
    g1 = [r["g1_wrongly_passed"] for r in rows if "g1_wrongly_passed" in r]
    report = {
        "clips": len(rows),
        "tolerance_rgb": TOL,
        "readout_correct": sum(r["readout_ok"] for r in rows),
        "max_readout_error": max(r["readout_error"] for r in rows),
        "wrong_answers_rejected_by_readout": sum(r["wrong_rejected_by_readout"] for r in rows),
        "g1_wrong_answer_records": sum(len(x) for x in g1),
        "g1_wrongly_passed": sum(sum(x.values()) for x in g1),
        "g1_wrongly_passed_by_kind": {
            k: sum(x[k] for x in g1) for k in ("no_change", "nearest") if g1
        },
        "misses": [r for r in rows if not (r["readout_ok"] and r["wrong_rejected_by_readout"])],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-7-answer-control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "misses"}))


if __name__ == "__main__":
    main()
