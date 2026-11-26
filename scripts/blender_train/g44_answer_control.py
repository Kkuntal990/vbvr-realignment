"""G-44 wrong-answer controls for gate G1: a wrong visiting order must be rejected.

The standard controls drop, move, delay or recolour the agent. The answer of G-44 is WHICH
nodes the agent visits, in which order, so these keep the timing and the drawing and change
only the route:

* ``other_leaf``  - the tree path to another leaf on the target's level (a wrong choice);
* ``skip``        - the true route with one intermediate node skipped (the agent jumps two
                    levels in one step; the last node is held one step longer);
* ``short``       - the route stops one node early (on the target's parent).

Each must be rejected by :func:`gate_g1.check_clip`.

Usage (cluster, see ``cluster_run.py``)::

    .venv/bin/python scripts/blender_train/g44_answer_control.py \
        --source outputs/blender-train-1m/source --limit 60 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g44
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("other_leaf", "skip", "short")


def with_route(rec: TaskRecord, route: list[int]) -> TaskRecord:
    """``rec`` with its agent (and face parts) replayed along ``route`` on the same frames."""
    bad = copy.deepcopy(rec)
    pos = bad.scene["nodes"]
    moves = rec.answer["moves"]
    for e in bad.entities:
        if e.id != "agent" and e.attrs.get("part_of") != "agent":
            continue
        dx = e.track[0]["x"] - pos[str(rec.answer["route"][0])][0]
        dy = e.track[0]["y"] - pos[str(rec.answer["route"][0])][1]
        for f in range(bad.frames):
            k = route[min(f // g44.HOLD, len(route) - 1, moves)]
            e.track[f] = state(pos[str(k)][0] + dx, pos[str(k)][1] + dy)
    return bad


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong route, or None when ``kind`` cannot apply."""
    rec = g44.build(clip)
    route = rec.answer["route"]
    sc = rec.scene
    if kind == "other_leaf":
        level = sc["levels"][str(sc["end_node"])]
        kids = {a for a, _ in sc["edges"]}
        leaves = [int(k) for k, lv in sc["levels"].items()
                  if lv == level and int(k) != sc["end_node"] and int(k) not in kids]  # fmt: skip
        if not leaves:
            return None
        return with_route(rec, g44.tree_path(sc["edges"], sc["start_node"], leaves[0]))
    if kind == "skip":
        return with_route(rec, route[:1] + route[2:] + route[-1:])
    return with_route(rec, route[:-1])


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(g44.build(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    root = a.source / "G-44"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-44", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
