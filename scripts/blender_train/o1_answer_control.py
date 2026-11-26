"""O-1 supplementary G1 controls: a wrong mixture in the zone.

The standard controls drop, shift, delay or invert the zone fill; none of them fills it
with a plausible WRONG mixture. On every staged clip three records with a wrong answer are
checked against the source:

* ``physical_sum`` - the zone in the colour the two lights really add to (linear radiance
  sum, what a physically "correct" renderer would show);
* ``average``      - the mean of the two light colours (mixing as paint would);
* ``left_only``    - the left light's colour alone (no mixing).

Each must be rejected by G1. The fill is scored at the family's tightened agreement
tolerance (``g1_agree_tol`` = 20 RGB, adapter ``o1``); a wrong colour within that distance
of the right one cannot be seen at that tolerance and is counted as ``indistinguishable``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/cluster_run.py --name o1-ac -- \
        .venv/bin/python scripts/blender_train/o1_answer_control.py \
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
from think_gen.blender_train.adapters.o1 import G1_TOL
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)
FAMILY = "O-1"
CONTROLS = ("physical_sum", "average", "left_only")


def lin(c) -> np.ndarray:
    """sRGB 0-255 -> linear."""
    v = np.asarray(c, float) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(v) -> np.ndarray:
    """Linear -> sRGB 0-255."""
    v = np.clip(np.asarray(v, float), 0, 1)
    return 255 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def wrong_colour(params: dict, kind: str) -> list[int]:
    """The zone colour under a wrong rule."""
    a, b = (np.asarray(params[k], float) for k in ("color1", "color2"))
    if kind == "physical_sum":
        return [int(round(v)) for v in enc(lin(a) + lin(b))]
    if kind == "average":
        return [int(round(v)) for v in (a + b) / 2]
    return [int(v) for v in a]


def with_answer(clip: SourceClip, color: list[int]) -> SourceClip:
    """The clip with its recorded result replaced."""
    c = copy.deepcopy(clip)
    c.parameters["result"] = color
    return c


def _one(args: tuple) -> list[dict]:
    clip, video = args
    right = clip.parameters["result"]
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
                "distinguishable": gap > G1_TOL,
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
