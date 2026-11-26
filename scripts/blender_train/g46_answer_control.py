"""G-46 wrong-answer controls for gate G1: a robot taking a wrong route must be rejected.

The G-46 answer is the route (the unique path to the key, then the unique path on to the
door) and the key pickup. Wrong answers keep the maze, key and door and change only that:

* ``door_first``   - start -> door -> key (the visits in the wrong order; key picked up
                     when reached);
* ``skip_key``     - start -> door directly, the key left on the floor (not applicable when
                     the key lies on the unique start -> door path: that is the right route);
* ``no_pickup``    - the right route, but the key never disappears;
* ``early_pickup`` - the right route, but the key is gone from frame 0.

Route controls are re-timed onto the source's frame count (the record's arc length per
frame, scaled to the wrong route's length). Each must be rejected by
:func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g46_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train.adapters import g46
from think_gen.blender_train.adapters.g45 import point_at, tree_path
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("door_first", "skip_key", "no_pickup", "early_pickup")


def retimed(rec: TaskRecord, route: list, key_index: int | None) -> TaskRecord:
    """``rec`` with the agent on ``route`` over the same frames; key gone at ``key_index``."""
    r = copy.deepcopy(rec)
    ss, _ = g46.schedule(rec.answer["moves_to_key"], rec.answer["moves_to_door"])
    scale = (len(route) - 1) / max(rec.answer["moves"], 1)
    r.entity("agent").track = [state(*point_at(route, s * scale)) for s in ss]
    for f, st in enumerate(r.entity("key").track):
        st["visible"] = key_index is None or ss[f] * scale < key_index
    return r


def wrong(clip, kind: str) -> TaskRecord | None:  # noqa: ANN001
    """The record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    p = clip.parameters
    rec = g46.build(clip)
    grid, start = p["grid"], tuple(p["agent_start_position"])
    kpos, dpos = tuple(p["key"]["pos"]), tuple(p["door"]["pos"])
    if kind == "door_first":
        to_door = tree_path(grid, start, dpos)
        route = to_door + tree_path(grid, dpos, kpos)[1:]
        return retimed(rec, route, route.index(kpos))
    if kind == "skip_key":
        route = tree_path(grid, start, dpos)
        if kpos in route:
            return None  # the key lies on the way to the door: skipping it is not a route
        return retimed(rec, route, None)
    r = copy.deepcopy(rec)
    for st in r.entity("key").track:
        st["visible"] = kind == "no_pickup"
    return r


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "G-46"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "checked": dict.fromkeys(KINDS, 0),
           "wrongly_passed": dict.fromkeys(KINDS, 0)}  # fmt: skip
    for clip in iter_family("G-46", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(g46.build(clip), video).passed
        for k in KINDS:
            rec = wrong(clip, k)
            if rec is None:
                continue
            out["checked"][k] += 1
            out["wrongly_passed"][k] += check_clip(rec, video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
