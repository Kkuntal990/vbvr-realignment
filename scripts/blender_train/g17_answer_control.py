"""G-17 wrong-answer controls for gate G1: a wrong route must be rejected.

The standard controls drop, move, delay or recolour the agent. G-17's answer is the ROUTE
(which of the shortest paths around the red blocks). These keep the frame count, holds and
per-cell timing of the true record and change only the path (re-timed into the same motion
window):

* ``other_tie``        - tied clips: another shortest path (a different BFS neighbour order);
* ``through_obstacle`` - the shortest path that ignores the red blocks, where it differs;
* ``short``            - the agent stops one cell before the green end.

Each must be rejected by :func:`gate_g1.check_clip`.

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g17_answer_control.py \
        --source outputs/blender-train-1m/source --limit 60 --workers 8

Run it through ``cluster_run.py``.
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g17, grid
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("other_tie", "through_obstacle", "short")
OTHER_ORDERS = ("RDUL", "DRLU", "URDL", "RULD", "DLUR")


def retimed(rec: TaskRecord, path: list) -> TaskRecord:
    """``rec`` with the agent driven along ``path`` in the true record's motion window."""
    bad = copy.deepcopy(rec)
    move_end = g17.HOLD + g17.PER_CELL * rec.answer["moves"]
    pos = grid.positions([tuple(c) for c in path], rec.frames, g17.HOLD, move_end)
    bad.entity("agent").track = [state(x, y) for x, y in pos]
    return bad


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong route, or None when ``kind`` cannot apply."""
    rec = g17.build(clip)
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    obst = [tuple(o) for o in p["obstacles"]]
    true = [tuple(c) for c in rec.answer["route"]]
    if kind == "other_tie":
        path = next(
            (r for o in OTHER_ORDERS if (r := grid.bfs_path(start, end, obst, o)) != true), None
        )
    elif kind == "through_obstacle":
        path = grid.bfs_path(start, end, [], g17.BFS_ORDER)
        if not set(path) & set(obst):
            return None
    else:
        path = true[:-1]
        if len(path) < 2:
            return None
    if path is None or [tuple(c) for c in path] == true:
        return None
    return retimed(rec, path)


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(g17.build(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    root = a.source / "G-17"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-17", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    text = json.dumps(out)
    print(text)
    if a.out:
        a.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
