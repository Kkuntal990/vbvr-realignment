"""G-45 wrong-answer controls for gate G1: a courier taking a wrong route must be rejected.

The standard controls drop, move, delay or recolour the target key. The G-45 answer is the
route (fetch the target-colour key, then go to the same-colour door) and the key pickup, so
the matching wrong answers keep the maze, keys and doors and change only that:

* ``wrong_pair``   - the route of another colour (its key, then its door; that key is
                     picked up instead);
* ``wrong_door``   - the right key, then a door of another colour;
* ``skip_key``     - straight from the start to the target door, the key left on the floor;
* ``no_pickup``    - the right route, but the target key never leaves the floor;
* ``early_pickup`` - the right route, but the target key is gone from frame 0.

The route controls are re-timed onto the source's own frame count (uniform arc-length
scaling), so a frame-count mismatch cannot be what rejects them. Each must be rejected by
:func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g45_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train.adapters import g45
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("wrong_pair", "wrong_door", "skip_key", "no_pickup", "early_pickup")


def drawn_params(clip) -> dict:  # noqa: ANN001
    """Parameters of the instance the source video draws (register clips: the sibling)."""
    other = g45.register().get(clip.clip_id)
    if other is None:
        return clip.parameters
    return next(iter(iter_family("G-45", ids={other}))).parameters


def retimed(rec: TaskRecord, route: list, key_index: int | None) -> TaskRecord:
    """``rec`` with the agent on ``route`` over the same frames; pickup at ``key_index``."""
    r = copy.deepcopy(rec)
    ss = g45.arc_lengths(rec.answer["moves"])
    scale = (len(route) - 1) / max(rec.answer["moves"], 1)
    agent = r.entity("agent")
    agent.track = [state(*g45.point_at(route, s * scale)) for s in ss]
    for e in r.entities:
        if e.kind != "key":
            continue
        cell = tuple(e.attrs["cell"])
        gone = key_index is not None and cell == tuple(route[key_index])
        for f, st in enumerate(e.track):
            st["visible"] = not (gone and ss[f] * scale >= key_index)
    return r


def wrong(clip, kind: str) -> TaskRecord | None:  # noqa: ANN001
    """The G1 record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    p = drawn_params(clip)
    rec = g45.g1_record(clip)
    grid, start = p["grid"], tuple(p["agent_start_position"])
    tgt = tuple(p["target_color"])
    key = {tuple(k["color"]): tuple(k["pos"]) for k in p["keys"]}
    door = {tuple(d["color"]): tuple(d["pos"]) for d in p["doors"]}
    others = [c for c in key if c != tgt and c in door]
    if kind in ("wrong_pair", "wrong_door"):
        if not others:
            return None
        o = others[0]
        k_cell = key[o] if kind == "wrong_pair" else key[tgt]
        to_key = g45.tree_path(grid, start, k_cell)
        route = to_key + g45.tree_path(grid, k_cell, door[o])[1:]
        return retimed(rec, route, len(to_key) - 1)
    if kind == "skip_key":
        return retimed(rec, g45.tree_path(grid, start, door[tgt]), None)
    r = copy.deepcopy(rec)
    for e in r.entities:
        if e.kind == "key" and e.attrs.get("target"):
            for st in e.track:
                st["visible"] = kind == "no_pickup"
    return r


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "G-45"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "checked": dict.fromkeys(KINDS, 0),
           "wrongly_passed": dict.fromkeys(KINDS, 0)}  # fmt: skip
    for clip in iter_family("G-45", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(g45.g1_record(clip), video).passed
        for k in KINDS:
            rec = wrong(clip, k)
            if rec is None:
                continue
            out["checked"][k] += 1
            out["wrongly_passed"][k] += check_clip(rec, video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
