"""G-34 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

The G-34 answer is the ORDER in which the parts go into the container (the prompt's colour
order) and the slot each one ends in. These controls change only that, on the record as the
source draws it (``adapters.g34.g1_record``):

* ``swap_order``  the first and second parts of the order swap time slots (each on its own
                  path): a wrong colour order;
* ``reverse``     the whole order reversed;
* ``swap_slots``  the first two parts of the order land in each other's slots (same timing);
* ``stays``       the first part of the order never moves.

Usage (on the cluster, see the COMPUTE RULE)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g34_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train.adapters import g34
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, TaskRecord, state

KINDS = ("swap_order", "reverse", "swap_slots", "stays")


def _path(e: Entity, rec: TaskRecord, window: tuple[int, int], end: tuple) -> list[dict]:
    """Track from the part's start to ``end`` over ``window`` (inclusive frames)."""
    d0, d1 = window
    x0, y0 = e.track[0]["x"], e.track[0]["y"]
    out = []
    for f in range(rec.frames):
        u = min(max((f - d0) / (d1 - d0), 0.0), 1.0)
        out.append(state(x0 + (end[0] - x0) * u, y0 + (end[1] - y0) * u))
    return out


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` (a G1 record) with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    parts = sorted((e for e in r.entities if e.role == "task"), key=lambda e: e.attrs["rank"])
    win = [tuple(w) for w in r.scene["windows"]]

    def end(e: Entity) -> tuple[float, float]:
        return e.track[-1]["x"], e.track[-1]["y"]

    a, b = parts[0], parts[1]
    if kind == "swap_order":
        a.track, b.track = _path(a, r, win[1], end(a)), _path(b, r, win[0], end(b))
    elif kind == "reverse":
        n = len(parts)
        new = [_path(e, r, win[n - 1 - k], end(e)) for k, e in enumerate(parts)]
        for e, tr in zip(parts, new):
            e.track = tr
    elif kind == "swap_slots":
        ea, eb = end(a), end(b)
        a.track, b.track = _path(a, r, win[0], eb), _path(b, r, win[1], ea)
    elif kind == "stays":
        a.track = [dict(a.track[0]) for _ in range(r.frames)]
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> tuple[str, bool, dict[str, bool]]:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = g34.g1_record(clip)
    ok = check_clip(rec, video).passed
    return clip.clip_id, ok, {k: check_clip(wrong(rec, k), video).passed for k in KINDS}


def main() -> None:
    """CLI entry point."""
    from concurrent.futures import ProcessPoolExecutor

    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    root = a.source / "G-34"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-34", ids=set(ids))]
    out = {"clips": 0, "true_passed": 0, "checked": dict.fromkeys(KINDS, 0),
           "wrongly_passed": dict.fromkeys(KINDS, 0), "wrongly_passed_ids": []}  # fmt: skip
    with ProcessPoolExecutor(a.workers) as ex:
        for cid, ok, bad in ex.map(_one, jobs):
            out["clips"] += 1
            out["true_passed"] += ok
            for k, v in bad.items():
                out["checked"][k] += 1
                if v:
                    out["wrongly_passed"][k] += 1
                    out["wrongly_passed_ids"].append([cid, k])
    text = json.dumps(out)
    print(text)
    if a.out:
        a.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
