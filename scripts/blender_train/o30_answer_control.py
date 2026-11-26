"""O-30 supplementary G1 control: the waiting books sent to the wrong gaps.

The standard four controls never seat a book in another gap. ``swap_gaps`` exchanges the
destinations of two incoming books of different heights (the first such pair), so each
slides to the other's gap at the source's timing; G1 must reject every one.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o30_answer_control.py \
        [--limit 20] [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o30
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)


def swapped(clip: SourceClip) -> SourceClip | None:
    """The clip with two differently tall incoming books' destinations exchanged."""
    c = copy.deepcopy(clip)
    new = [o for o in c.parameters["objects"] if o["type"] == "new"]
    for i, a in enumerate(new):
        for b in new[i + 1 :]:
            if abs(a["height"] - b["height"]) > 1:
                a["final_center"], b["final_center"] = b["final_center"], a["final_center"]
                return c
    return None


def _one(args: tuple) -> dict:
    clip, video = args
    c = swapped(clip)
    if c is None:
        return {"clip": clip.clip_id, "control": "swap_gaps", "passed": None}
    res = check_clip(adapters.build(c), video, o30.calibrate)
    return {"clip": clip.clip_id, "control": "swap_gaps", "passed": res.passed}


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o30.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(o30.FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    checked = [r for r in rows if r["passed"] is not None]
    report = {
        "family": o30.FAMILY,
        "control": "swap_gaps",
        "checked": len(checked),
        "wrongly_passed": sum(r["passed"] for r in checked),
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-30_answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
