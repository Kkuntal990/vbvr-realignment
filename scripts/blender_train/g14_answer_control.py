"""G-14 wrong-answer controls for gate G1: a wrong route must be rejected.

The standard controls drop, move, delay or recolour the agent. G-14's answer is the ROUTE:
which cells, in which colour order, along which of the tied shortest paths. These keep the
frame count, the holds and the per-cell timing of the true record and change only the path
the agent follows (re-timed into the same motion window):

* ``swap_order``  - the first two colour stops visited in the opposite order;
* ``other_tie``   - tied clips: another shortest route under the same blocking rule (a
                    different BFS neighbour order), so the cell count is identical;
* ``through_end`` - the legs may cross the red end cell (the rule blocks it); clips where
                    that changes the route only;
* ``skip_end``    - the agent stops on the third colour stop and never reaches the end.

Each must be rejected by :func:`gate_g1.check_clip`.

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g14_answer_control.py \
        --source outputs/blender-train-1m/source --limit 60 --workers 8

Run it through ``cluster_run.py``.
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g14, grid
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("swap_order", "other_tie", "through_end", "skip_end")
OTHER_ORDERS = ("RDUL", "DRLU", "URDL", "RULD", "DLUR")


def retimed(rec: TaskRecord, path: list) -> TaskRecord:
    """``rec`` with the agent driven along ``path`` in the true record's motion window."""
    bad = copy.deepcopy(rec)
    move_start = rec.scene["hold"] - 1
    move_end = move_start + rec.scene["per_cell"] * rec.answer["moves"]
    pos = grid.positions([tuple(c) for c in path], rec.frames, move_start, move_end)
    bad.entity("agent").track = [state(x, y) for x, y in pos]
    return bad


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong route, or None when ``kind`` cannot apply."""
    rec = g14.build(clip)
    p = clip.parameters
    start, end = tuple(p["start"]), tuple(p["end"])
    cells = [tuple(s["position"]) for s in g14.stops_of(p)]
    true = [tuple(c) for c in rec.answer["route"]]
    if kind == "swap_order":
        path = g14.route(start, [cells[1], cells[0], cells[2]], end)[0]
    elif kind == "other_tie":
        path = next(
            (r for o in OTHER_ORDERS if (r := g14.route(start, cells, end, o)[0]) != true), None
        )
    elif kind == "through_end":
        path, a = [start], start
        for i, b in enumerate([*cells, end]):
            later = {c for c in cells[i + 1 :] if c not in (a, b)}
            path += g14.astar_path(a, b, later, g14.BFS_ORDER)[1:]
            a = b
    else:
        path = true[: rec.answer["stop_steps"][2] + 1]
    if path is None or [tuple(c) for c in path] == true:
        return None
    return retimed(rec, path)


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(g14.build(clip), video).passed}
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
    root = a.source / "G-14"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-14", ids=set(ids))]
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
