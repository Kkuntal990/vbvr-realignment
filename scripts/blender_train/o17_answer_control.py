"""O-17 supplementary G1 controls: a wrong mixed colour in the overlap.

The standard four controls move, delay, drop or recolour a FILTER (the first task entity);
none of them changes the answer, the overlap colour. On every staged clip two records with
a wrong answer are checked against the source:

* ``physical_product`` - the overlap in the colour two stacked absorbing filters really
  transmit, ``enc(lin(c1) * lin(c2))`` (what a renderer "correcting" the colour would show);
* ``additive_rule``    - O-16's rule for the same pair, ``norm(c1 + c2)`` (the colour the
  subtraction is taken from: the wrong operation).

Each must be rejected by G1. A wrong colour within G1's colour tolerance (60 RGB) of the
right one cannot be seen by any pixel comparison at that tolerance; those clips are counted
separately as ``indistinguishable`` and are not a blind control.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/cluster_run.py --name o17-ac -- \
        .venv/bin/python scripts/blender_train/o17_answer_control.py \
        --source outputs/blender-train-1m/source --limit 60 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import COLOR_TOL, check_clip
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)
FAMILY = "O-17"
CONTROLS = ("physical_product", "additive_rule")


def lin(c) -> np.ndarray:
    """sRGB 0-255 -> linear."""
    v = np.asarray(c, float) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(v) -> np.ndarray:
    """Linear -> sRGB 0-255."""
    v = np.clip(np.asarray(v, float), 0, 1)
    return 255 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def wrong_colour(params: dict, kind: str) -> list[int]:
    """The overlap colour under a wrong rule."""
    a, b = (np.asarray(o["color"], float) for o in params["objects"][:2])
    if kind == "physical_product":
        return [int(round(v)) for v in enc(lin(a) * lin(b))]
    s = a + b
    if s.max() > 255:
        s = np.floor(s * 255.0 / s.max())
    return [int(v) for v in s]


def with_answer(clip: SourceClip, color: list[int]) -> SourceClip:
    """The clip with its recorded mixed colour replaced."""
    c = copy.deepcopy(clip)
    c.parameters["objects"][2]["color"] = color
    return c


def _one(args: tuple) -> list[dict]:
    clip, video = args
    right = clip.parameters["objects"][2]["color"]
    out = []
    for kind in CONTROLS:
        wrong = wrong_colour(clip.parameters, kind)
        gap = float(np.linalg.norm(np.subtract(wrong, right)))
        res = check_clip(adapters.build(with_answer(clip, wrong)), video)
        out.append(
            {
                "clip": clip.clip_id,
                "control": kind,
                "gap_rgb": round(gap, 1),
                "distinguishable": gap > COLOR_TOL,
                "passed": res.passed,
            }
        )
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    report = {
        "family": FAMILY,
        "checked": len(jobs),
        "wrongly_passed": {
            k: sum(r["passed"] for r in rows if r["control"] == k and r["distinguishable"])
            for k in CONTROLS
        },
        "indistinguishable": {
            k: sum(not r["distinguishable"] for r in rows if r["control"] == k) for k in CONTROLS
        },
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{FAMILY}_answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
