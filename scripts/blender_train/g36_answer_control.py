"""G-36 wrong-answer controls for gate G1: the scene must be unchanged after the mask passes.

The standard G1 controls perturb whole tracks. The G-36 answer is "every object reappears
unchanged", so the matching wrong answers change an object only from the frame after it was
last hidden (each object has its own): it reappears in another colour (``recolor_after``),
does not reappear (``vanish_after``), reappears 60 px to the side (``moved_after``), or it
and its right-hand neighbour swap colours once both have been passed (``swap_after``). Each
must be rejected by :func:`gate_g1.check_clip`.

The swap uses the neighbouring pair whose colours are farthest apart; a clip whose every
neighbouring pair is closer than ``SWAP_MIN_SEP`` RGB is skipped for the swap and counted:
G1 accepts a pixel within 60 RGB of the entity colour, so a swap of two such colours is
not a visible change at its tolerance.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g36_answer_control.py \
        --source outputs/blender-train-1m/source --limit 40 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("recolor_after", "vanish_after", "moved_after", "swap_after")
SWAP_MIN_SEP = 90.0


def swap_pair(rec: TaskRecord) -> int | None:
    """Index of the left object of the neighbouring pair with the farthest colours."""
    objs = [e for e in rec.entities if e.kind == "object"]
    seps = [math.dist(a.color, b.color) for a, b in zip(objs, objs[1:])]
    i = max(range(len(seps)), key=seps.__getitem__)
    return i if seps[i] >= SWAP_MIN_SEP else None


def after(rec: TaskRecord, eid: str) -> int:
    """First frame after the object was last hidden."""
    return max(rec.scene["occlusion"][eid]) + 1


def wrong(rec: TaskRecord, kind: str, which: int = 0) -> TaskRecord:
    """A copy of ``rec`` whose ``which``-th object changes after it was hidden."""
    r = copy.deepcopy(rec)
    objs = [e for e in r.entities if e.kind == "object"]
    a = objs[which]
    if kind == "swap_after":
        b = objs[which + 1]
        t = max(after(r, a.id), after(r, b.id))
        for sa, sb in zip(a.track[t:], b.track[t:]):
            sa["color"], sb["color"] = list(b.color), list(a.color)
        return r
    for s in a.track[after(r, a.id) :]:
        if kind == "recolor_after":
            s["color"] = [255 - v for v in a.color]
        elif kind == "vanish_after":
            s["visible"] = False
        elif kind == "moved_after":
            s["x"] += 60
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = adapters.build(clip)
    out = {"true": check_clip(rec, video).passed}
    for k in KINDS:
        if k == "swap_after":
            i = swap_pair(rec)
            out["swap_skipped"] = i is None
            out[k] = False if i is None else check_clip(wrong(rec, k, i), video).passed
        else:
            out[k] = check_clip(wrong(rec, k), video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    root = a.source / "G-36"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-36", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    report = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "swap_skipped_close_colours": sum(r["swap_skipped"] for r in rows),
        "wrongly_passed": {k: sum(r[k] for r in rows) for k in KINDS},
    }
    print(json.dumps(report))
    if a.out:
        a.out.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
