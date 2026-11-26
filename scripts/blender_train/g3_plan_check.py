"""Run the G-3 natural pick-and-place planner offline on every clip of the family.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g3_plan_check.py [--limit N] \
        [--workers 4]

Counts plans that place every dish directly (the eval planner's case), plans that need one
or two parking moves, refusals, prop relocations and prop conflicts, and the smallest swept
clearance. Writes ``outputs/blender-train-1m/g3_plan_check.json``.
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g3
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)


def one(clip) -> dict:
    """Plan one clip; returns its outcome."""
    rec = adapters.build(clip)
    objs = g3.eval_objects(rec)
    lay = g3.counter_layout(objs)
    out = {
        "clip": clip.clip_id,
        "linen_moved": lay["linen_moved"],
        "pin_moved": lay["pin_moved"],
        "conflicts": lay["conflicts"],
    }
    try:
        plan = g3.pick_and_place_plan(objs, rec.frames, lay["obstacles"])
        out.update(moves=len(plan["moves"]), parked=len(plan["parked"]),
                   clearance=plan["minimum_clearance"])  # fmt: skip
    except ValueError as e:
        out["refused"] = str(e)
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g3_plan_check.json"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    clips = [c for _, c in zip(range(a.limit), iter_family("G-3"))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, clips, chunksize=20))
    summary = {
        "clips": len(rows),
        "parked": dict(Counter(r.get("parked", "refused") for r in rows)),
        "refused": [r["clip"] for r in rows if "refused" in r],
        "linen_moved": sum(r["linen_moved"] for r in rows),
        "pin_moved": sum(r["pin_moved"] for r in rows),
        "conflicts": dict(Counter(c for r in rows for c in r["conflicts"])),
        "conflict_clips": [r["clip"] for r in rows if r["conflicts"]],
        "min_clearance": min((r["clearance"] for r in rows if "clearance" in r), default=None),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary)[:2000])


if __name__ == "__main__":
    main()
