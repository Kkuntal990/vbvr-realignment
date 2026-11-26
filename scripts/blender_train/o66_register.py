"""O-66 register over all 10,000 clips: crossing paths and the collision-free schedule.

For every clip: whether two animals' simultaneous source paths come within ``CLEAR`` px
(``paths_cross``: solid toys would collide), whether :func:`adapters.o66.plan` finds a
schedule for the source's slots, or only after swapping a bin's two slots
(``slots_swapped``), or not at all (``refused_no_schedule``), with the schedule's clearance
and how far its progress departs from the source's ease-in-out (share of the path).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o66_register.py [--workers 8] \
        [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import o66
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)


def _one(args: tuple) -> dict:
    cid, starts, targets, bins = args
    s, g = np.asarray(starts, float), np.asarray(targets, float)
    ts = np.linspace(0, 1, 201)
    cross = False
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            d = np.linalg.norm((s[i] - s[j])[None] + ts[:, None] * ((g[i] - g[j]) - (s[i] - s[j])),
                               axis=1)  # fmt: skip
            if d.min() < o66.CLEAR:
                cross = True
    sched, swapped = None, False
    for k, option in enumerate(o66.slot_options(targets, bins)):
        sched = o66.plan(starts, option)
        if sched is not None:
            swapped = k > 0
            break
    out = {"clip": cid, "cross": cross, "ok": sched is not None, "swapped": swapped}
    if sched:
        prog = np.asarray(sched["progress"])  # movers x samples
        src = o66._source_track(prog.shape[1])[None, :]
        moving = np.diff(prog, axis=1) > 1e-6
        # a pause: a mover stands still between two of its moving samples
        pauses = 0
        for row in moving:
            idx = np.flatnonzero(row)
            pauses += int(len(idx) and (~row[idx[0] : idx[-1] + 1]).any())
        out.update(
            clearance=sched["clearance"],
            max_dev=round(float(np.abs(prog - src).max()), 3),
            mean_dev=round(float(np.abs(prog - src).mean()), 4),
            pauses=pauses,
            unchanged=int((np.abs(prog - src).max(axis=1) < 0.02).sum()),
        )
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=10000)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/register/O-66.json"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    jobs = []
    for c in iter_family(o66.FAMILY):
        an = c.parameters["animals"]
        jobs.append(
            (
                c.clip_id,
                [x["initial_center"] for x in an],
                [x["target_center"] for x in an],
                [x["color_name"] for x in an],
            )
        )
        if len(jobs) >= a.limit:
            break
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs, chunksize=20))
    ok = [r for r in rows if r["ok"]]
    summary = {
        "family": o66.FAMILY,
        "clips": len(rows),
        "paths_cross": sum(r["cross"] for r in rows),
        "refused_no_schedule": len(rows) - len(ok),
        "refused_ids": [r["clip"] for r in rows if not r["ok"]][:200],
        "slots_swapped": sum(r["swapped"] for r in rows),
        "clearance_min": min((r["clearance"] for r in ok), default=None),
        "max_dev_hist": np.histogram([r["max_dev"] for r in ok], bins=10, range=(0, 1))[0].tolist(),
        "mean_dev_mean": round(float(np.mean([r["mean_dev"] for r in ok])), 4),
        "clips_with_pause": sum(r["pauses"] > 0 for r in ok),
        "movers_unchanged_mean": round(float(np.mean([r["unchanged"] for r in ok])), 3),
        "params": {
            "robot_r": o66.ROBOT_R,
            "clear": o66.CLEAR,
            "vmax": o66.VMAX,
            "ds": o66.DS,
            "step": o66.STEP,
        },  # fmt: skip
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(summary, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in summary.items() if k != "refused_ids"}))


if __name__ == "__main__":
    main()
