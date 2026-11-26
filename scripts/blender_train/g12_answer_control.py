"""G-12 wrong-answer controls for gate G1: a robot taking a wrong route must be rejected.

The standard controls drop, move, delay or recolour one entity. The G-12 answer is the route
(the reward order and the horizontal-first legs) and when each reward disappears, so the
matching wrong answers keep the grid, start, end and rewards and change only that:

* ``alt_order``    - another reward order: a tied minimum-length order with a different cell
                     sequence when the clip has one, else the next order in id order;
* ``v_first``      - the clip's order, every leg vertical-first (same length);
* ``skip_reward``  - the clip's order without its last reward (that reward never vanishes);
* ``no_pickup``    - the right route, but no reward ever disappears;
* ``early_pickup`` - the right route, but every reward is gone from frame 0.

Route controls are re-timed onto the source's own frame count (the record's arc length per
frame, scaled to the wrong route's length), so a frame-count mismatch cannot be what rejects
them. Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g12_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g12
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("alt_order", "v_first", "skip_reward", "no_pickup", "early_pickup")


def v_segment(a: tuple, b: tuple) -> list:
    """One leg, all row (vertical) steps first."""
    path = [a]
    r, c = a
    while r != b[0]:
        r += 1 if b[0] > r else -1
        path.append((r, c))
    while c != b[1]:
        c += 1 if b[1] > c else -1
        path.append((r, c))
    return path


def arc(rec: TaskRecord) -> list[float]:
    """Arc length (cells) along the record's route on every frame."""
    hold, k, moves = rec.answer["hold"], rec.answer["frames_per_cell"], rec.answer["moves"]
    return [min(max(0.0, (f - hold + 1) / k), moves) for f in range(rec.frames)]


def point(cells: list, s: float) -> tuple[float, float]:
    """Canvas point at arc length ``s`` along the cell-centre polyline."""
    if len(cells) == 1:
        return g12.centre(cells[0])
    i = min(int(s), len(cells) - 2)
    t = s - i
    (x0, y0), (x1, y1) = g12.centre(cells[i]), g12.centre(cells[i + 1])
    return x0 + t * (x1 - x0), y0 + t * (y1 - y0)


def retimed(rec: TaskRecord, cells: list) -> TaskRecord:
    """``rec`` with the agent on ``cells`` over the same frames; rewards vanish on arrival."""
    r = copy.deepcopy(rec)
    ss = arc(rec)
    scale = (len(cells) - 1) / max(rec.answer["moves"], 1)
    r.entity("agent").track = [state(*point(cells, s * scale)) for s in ss]
    for e in r.entities:
        if e.kind != "reward":
            continue
        cell = tuple(e.attrs["cell"])
        idx = cells.index(cell) if cell in cells[1:] else None
        for f, st in enumerate(e.track):
            st["visible"] = idx is None or ss[f] * scale < idx
    return r


def wrong(clip, kind: str) -> TaskRecord | None:  # noqa: ANN001
    """The record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    p = clip.parameters
    rec = g12.build(clip)
    start, end = tuple(p["start"]), tuple(p["end"])
    rewards = {r["id"]: tuple(r["position"]) for r in p["rewards"]}
    order = list(p["reward_order"])
    right = g12.route(start, [rewards[i] for i in order], end)
    if kind == "alt_order":

        def length(o: tuple) -> int:
            pts = [start, *[rewards[i] for i in o], end]
            return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:]))

        perms = [o for o in itertools.permutations(rewards) if list(o) != order]
        best = length(tuple(order))
        tied = [o for o in perms if length(o) == best
                and g12.route(start, [rewards[i] for i in o], end) != right]  # fmt: skip
        alt = (tied or perms)[0]
        return retimed(rec, g12.route(start, [rewards[i] for i in alt], end))
    if kind == "v_first":
        pts = [start, *[rewards[i] for i in order], end]
        cells = [start]
        for a, b in zip(pts, pts[1:]):
            cells.extend(v_segment(a, b)[1:])
        if cells == right:
            return None
        return retimed(rec, cells)
    if kind == "skip_reward":
        last = max(rewards, key=lambda i: rec.answer["pickup_frames"][str(i)])
        cells = g12.route(start, [rewards[i] for i in order if i != last], end)
        if rewards[last] in cells:
            return None
        return retimed(rec, cells)
    r = copy.deepcopy(rec)
    for e in r.entities:
        if e.kind == "reward":
            for st in e.track:
                st["visible"] = kind == "no_pickup"
    return r


def _one(job: tuple) -> dict:
    clip, video = job
    import cv2

    cv2.setNumThreads(1)
    row = {"true": check_clip(g12.build(clip), video).passed, "checked": {}, "wrong": {}}
    for k in KINDS:
        rec = wrong(clip, k)
        if rec is None:
            continue
        row["checked"][k] = 1
        row["wrong"][k] = int(check_clip(rec, video).passed)
    return row


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    root = a.source / "G-12"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-12", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r["checked"].get(k, 0) for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(r["wrong"].get(k, 0) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
