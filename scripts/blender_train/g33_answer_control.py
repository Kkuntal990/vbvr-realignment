"""G-33 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

G1's standard controls (drop, shift, late, recolor) perturb whole tracks; the G-33 answer is
the ORDER in which the blocks leave and that each one leaves. These controls change only
that, on the record as the source draws it (``adapters.g33.g1_record``):

* ``swap_order``   the second block leaves in the top block's time slot and the top block
                   in the second block's (each on its own path);
* ``bottom_first`` the whole order reversed: the bottom block leaves first;
* ``wrong_exit``   the top block leaves by another side (L <-> R, U -> L, D -> R);
* ``stays``        the top block never leaves.

Usage (on the cluster, see the COMPUTE RULE)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g33_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train.adapters import g33
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, TaskRecord, state

KINDS = ("swap_order", "bottom_first", "wrong_exit", "stays")


def _blocks(rec: TaskRecord) -> list[Entity]:
    return sorted(
        (e for e in rec.entities if e.kind == "block"), key=lambda e: e.attrs["stack_index"]
    )


def _path(e: Entity, rec: TaskRecord, start: int, end: tuple[float, float]) -> list[dict]:
    """Track of a block that leaves its rest pose at ``start`` towards ``end`` (source speed)."""
    t = rec.scene["move_frames"]
    s0 = e.track[0]
    x0, y0 = s0["x"], s0["y"]
    w, h = e.geom.params["w"], e.geom.params["h"]
    out = []
    for f in range(rec.frames):
        u = min(max((f - start) / t, 0.0), 1.0)
        x, y = x0 + (end[0] - x0) * u, y0 + (end[1] - y0) * u
        out.append(state(x, y, visible=g33.on_canvas(x, y, w, h)))
    return out


def _end(e: Entity) -> tuple[float, float]:
    """The block's own end point: the last state of its source track (off the canvas)."""
    return e.track[-1]["x"], e.track[-1]["y"]


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` (a G1 record) with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    blocks = _blocks(r)
    starts = r.scene["move_starts"]
    if kind == "swap_order":
        a, b = blocks[0], blocks[1]
        a.track, b.track = _path(a, r, starts[1], _end(a)), _path(b, r, starts[0], _end(b))
    elif kind == "bottom_first":
        n = len(blocks)
        new = [_path(e, r, starts[n - 1 - k], _end(e)) for k, e in enumerate(blocks)]
        for e, tr in zip(blocks, new):
            e.track = tr
    elif kind == "wrong_exit":
        a = blocks[0]
        w = a.geom.params["w"]
        swap = {"L": (1024 + w, 512), "R": (-w, 512), "U": (-w, 512), "D": (1024 + w, 512)}
        a.track = _path(a, r, starts[0], swap[a.attrs["exit"]])
    elif kind == "stays":
        a = blocks[0]
        a.track = [dict(a.track[0], visible=True) for _ in range(r.frames)]
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> tuple[str, bool, dict[str, bool]]:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = g33.g1_record(clip)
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
    root = a.source / "G-33"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-33", ids=set(ids))]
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
