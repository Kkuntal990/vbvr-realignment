"""O-29 supplementary G1 controls: a wrong absorption order and a mistimed merge.

The standard four never change which cluster A absorbs or when. On every staged clip with
at least two merges:

* ``wrong_order`` - the first two merge steps exchanged (A absorbs the second target
  first), at the clip's own merge frames;
* ``early_merge`` - the first merge 3 frames early (the target vanishes and A jumps while
  the source still shows the approach).

Each must be rejected by G1.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o29_answer_control.py \
        [--limit 40] [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o29
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)


def wrong_order(clip: SourceClip) -> SourceClip:
    """The clip with its first two merge steps exchanged."""
    c = copy.deepcopy(clip)
    seq = c.parameters["merge_sequence"]
    seq[0], seq[1] = seq[1], seq[0]
    return c


def _one(args: tuple) -> list[dict]:
    clip, video = args
    out = []
    res = check_clip(adapters.build(wrong_order(clip)), video)
    out.append({"clip": clip.clip_id, "control": "wrong_order", "passed": res.passed})
    merges, _ = o29.merge_frames(clip.clip_id, clip.parameters)
    early = [merges[0] - 3, *merges[1:]]
    with mock.patch.object(o29, "merge_frames", lambda cid, p: (early, True)):
        res = check_clip(adapters.build(clip), video)
    out.append({"clip": clip.clip_id, "control": "early_merge", "passed": res.passed})
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o29.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())
    clips = {c.clip_id: c for c in iter_family(o29.FAMILY, ids=set(ids))}
    multi = [i for i in ids if i in clips and len(clips[i].parameters["merge_sequence"]) >= 2]
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in multi[: a.limit]]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    report = {
        "family": o29.FAMILY,
        "checked": len(jobs),
        "wrongly_passed": {
            k: sum(r["passed"] for r in rows if r["control"] == k)
            for k in ("wrong_order", "early_merge")
        },
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-29_answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
