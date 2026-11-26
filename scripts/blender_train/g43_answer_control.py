"""G-43 supplementary G1 controls (the standard four never move the box to another room).

* ``wrong_room`` - the green box drawn around a different room (every other room is tried
  in turn; each must be rejected);
* ``late_centre`` - the standard ``late`` perturbation, run on every staged clip whose target
  is the centre room of a 3 x 3 plan: the only rooms with no outside wall, where the box
  band lies over neighbouring walls on all four sides and the fade is hardest to time.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g43_answer_control.py \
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
from think_gen.blender_train.adapters import g43
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)


def move_box(rec: TaskRecord, k: int) -> TaskRecord:
    """The record with the box around room ``k`` instead of the target."""
    r = copy.deepcopy(rec)
    box = r.entity("box")
    x0, y0, x1, y1 = r.scene["room_rects"][k]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    outer = [x0 - g43.BOX_OUT, y0 - g43.BOX_OUT, x1 + g43.BOX_OUT, y1 + g43.BOX_OUT]
    inner = [x0 - g43.BOX_IN, y0 - g43.BOX_IN, x1 + g43.BOX_IN, y1 + g43.BOX_IN]
    box.geom.params["points"] = g43._local(g43._band(outer, inner), cx, cy)
    for s in box.track:
        s["x"], s["y"] = round(cx, 2), round(cy, 2)
    box.attrs["target"] = f"room_{k}"
    return r


def _one(args: tuple) -> list[dict]:
    clip, video, centre = args
    rec = adapters.build(clip)
    out = []
    ti = rec.answer["target_index"]
    for k in range(len(rec.scene["room_rects"])):
        if k == ti:
            continue
        res = check_clip(move_box(rec, k), video, g43.calibrate)
        out.append({"clip": clip.clip_id, "control": f"wrong_room_{k}", "passed": res.passed})
    if centre:
        res = check_clip(perturb(rec, "late"), video, g43.calibrate)
        out.append({"clip": clip.clip_id, "control": "late_centre", "passed": res.passed,
                    "reasons": res.reasons[:3]})  # fmt: skip
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / g43.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())
    clips = {c.clip_id: c for c in iter_family(g43.FAMILY, ids=set(ids))}
    jobs = []
    for n, i in enumerate(ids):
        p = clips[i].parameters
        centre = len(p["rooms"]) == 9 and int(p["target_index"]) == 4
        if n < a.limit or centre:
            jobs.append((clips[i], root / i / "ground_truth.mp4", centre))
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    summary: dict[str, list[int]] = {}
    for r in rows:
        key = "late_centre" if r["control"] == "late_centre" else "wrong_room"
        s = summary.setdefault(key, [0, 0])
        s[0] += 1
        s[1] += r["passed"]
    report = {
        "checked_and_wrongly_passed": summary,
        "wrongly_passed": [r for r in rows if r["passed"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "G-43.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps(report["checked_and_wrongly_passed"]))


if __name__ == "__main__":
    main()
