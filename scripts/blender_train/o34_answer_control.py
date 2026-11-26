"""O-34 supplementary G1 controls (the standard four never change the connection order).

* ``swap_route`` - dots ``k`` and ``k + 1`` exchanged in the route (1 -> 3 -> 2 -> 4 ...),
  numbers left where they are; tried for every ``k`` in turn;
* ``swap_numbers`` - the printed numbers of dots 1 and 2 exchanged, lines unchanged
  (does G1 read the digits at all?).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o34_answer_control.py \
        [--limit 20] [--workers 4]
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
from think_gen.blender_train.adapters import o34
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)


def swap_route(rec: TaskRecord, k: int) -> TaskRecord:
    """Lines drawn along the order with route positions ``k`` and ``k + 1`` exchanged."""
    r = copy.deepcopy(rec)
    n = rec.scene["n_dots"]
    order = list(range(1, n + 1))
    order[k], order[k + 1] = order[k + 1], order[k]
    c = {e.attrs["number"]: (e.state(0)["x"], e.state(0)["y"])
         for e in rec.entities if e.kind == "numbered_dot"}  # fmt: skip
    lines = [e for e in r.entities if e.kind == "route_line"]
    for i, e in enumerate(lines):
        (x0, y0), (x1, y1) = c[order[i]], c[order[i + 1]]
        e.geom.params["length"] = round(math.hypot(x1 - x0, y1 - y0), 2)
        ang = round(math.degrees(math.atan2(-(y1 - y0), x1 - x0)), 3)
        for s in e.track:
            s["x"], s["y"], s["angle"] = x0, y0, ang
    return r


def swap_numbers(rec: TaskRecord) -> TaskRecord:
    """Numbers 1 and 2 printed on each other's dot."""
    r = copy.deepcopy(rec)
    a, b = r.entity("number_1"), r.entity("number_2")
    da, db = rec.entity("dot_1").state(0), rec.entity("dot_2").state(0)
    xa, ya = o34.digit_anchor(2, da["x"], da["y"])
    xb, yb = o34.digit_anchor(1, db["x"], db["y"])
    for s in a.track:
        s["x"], s["y"] = xb, yb
    for s in b.track:
        s["x"], s["y"] = xa, ya
    return r


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rec = adapters.build(clip)
    out = []
    for k in range(rec.scene["n_dots"] - 1):
        res = check_clip(swap_route(rec, k), video)
        out.append({"clip": clip.clip_id, "control": f"swap_route_{k}", "passed": res.passed})
    res = check_clip(swap_numbers(rec), video)
    agree = {k: v for k, v in res.agreement.items() if k.startswith("number_")}
    out.append({"clip": clip.clip_id, "control": "swap_numbers", "passed": res.passed,
                "reasons": res.reasons[:3], "agreement": agree})  # fmt: skip
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o34.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(o34.FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    summary: dict[str, list[int]] = {}
    for r in rows:
        key = "swap_route" if r["control"].startswith("swap_route") else r["control"]
        s = summary.setdefault(key, [0, 0])
        s[0] += 1
        s[1] += r["passed"]
    report = {
        "checked_and_wrongly_passed": summary,
        "wrongly_passed": [r for r in rows if r["passed"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-34.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
