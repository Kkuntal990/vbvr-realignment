"""Wrong-answer controls for G-143 (gate G1 supplement).

The record's dot positions are a design rule, not the source scatter, so G1 cannot see a
wrong dot count by pixels alone; the adapter's ``g1_check`` counts the dots of every box on
the source first frame. This script makes wrong records and requires G1 (with that
supplement) to reject every one:

* ``ring_moved``   the circle is drawn round the next box instead of the target;
* ``target_minus`` the target box is recorded with one dot fewer;
* ``rival_plus``   the box with the most dots after the target is recorded with as many
                   dots as the target plus one (the record's own answer would be wrong);
* ``swap_counts``  the target's and that rival's dot counts are exchanged.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g143_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g143
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track

logger = logging.getLogger(__name__)
KINDS = ("ring_moved", "target_minus", "rival_plus", "swap_counts")


def set_count(r: TaskRecord, box: Entity, n: int) -> None:
    """Give ``box`` exactly ``n`` record dots (rule cells, deterministic)."""
    r.entities = [e for e in r.entities if e.attrs.get("g1_count_in") != box.id]
    w, h = box.attrs["size"]
    grid = g143.cells(w, h)
    x, y = box.track[0]["x"], box.track[0]["y"]
    for k, c in enumerate(range(min(n, len(grid)))):
        dx, dy = grid[c]
        r.entities.insert(
            -1,
            Entity(
                f"dot_{box.id}_{k}",
                "dot",
                "static",
                Geom("circle", {"r": g143.DOT_R}),
                g143.INK,
                constant_track(r.frames, x=x + dx, y=y + dy),
                attrs={"g1_explain_only": True, "g1_count_in": box.id},
            ),  # fmt: skip
        )


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    boxes = [e for e in r.entities if e.kind == "box"]
    ring = r.entity("ring")
    t = next(i for i, e in enumerate(boxes) if e.id == ring.attrs["target"])
    rival = max((e for e in boxes if e.id != boxes[t].id), key=lambda e: e.attrs["dot_count"])
    nt, nr = boxes[t].attrs["dot_count"], rival.attrs["dot_count"]
    if kind == "ring_moved":
        other = boxes[(t + 1) % len(boxes)]
        w, h = other.attrs["size"]
        pts = g143.arc_points(max(w, h) / 2 + g143.RING_GAP, g143.RING_W, 360.0)
        for f, s in enumerate(ring.track):
            s["x"], s["y"] = other.track[0]["x"], other.track[0]["y"]
            if "points" in s:
                s["points"] = g143.arc_points(
                    max(w, h) / 2 + g143.RING_GAP, g143.RING_W, g143.arc_end(f)
                )
        ring.geom.params["points"] = pts
    elif kind == "target_minus":
        set_count(r, boxes[t], nt - 1)
    elif kind == "rival_plus":
        set_count(r, rival, nt + 1)
    elif kind == "swap_counts":
        set_count(r, boxes[t], nr)
        set_count(r, rival, nt)
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        res = check_clip(wrong(rec, kind), video, None, g143.g1_check)
        out[kind] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "G-143"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-143", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-143", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
