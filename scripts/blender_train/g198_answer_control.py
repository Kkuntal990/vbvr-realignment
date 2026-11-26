"""Wrong-answer controls for G-198 (gate G1 supplement).

The four standard G1 perturbations never change *which* triangles are circled. This script
makes wrong-answer records and requires G1 with the adapter's ``g1_check`` (triangle
inventory and circled set) to reject every one:

* ``circle_missing`` the last right triangle is left uncircled;
* ``circle_extra``   a non-right triangle is circled as well (its own source-rule circle);
* ``circle_moved``   the last circle goes round a non-right triangle instead;
* ``all_at_once``    timing: the circles are drawn at full strength from frame 11 (no fade).

Clips whose triangles are all right-angled have no non-right triangle; ``circle_extra`` and
``circle_moved`` are skipped there and counted.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g198_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out JSON]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g198
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("circle_missing", "circle_extra", "circle_moved", "all_at_once")


def ring_for(rec: TaskRecord, tri: Entity, template: Entity, eid: str) -> Entity:
    """A circle round ``tri`` by the source rule, with ``template``'s timing."""
    cx, cy, r = g198.circle_of(tri.attrs["vertices"])
    return Entity(
        eid, "answer_ring", "task", Geom("ring", {"r": float(r), "width": g198.RING_W}),
        g198.RED, [dict(s, x=cx, y=cy) for s in template.track], answer_dependent=True,
        attrs={"target": tri.id},
    )  # fmt: skip


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """A copy of ``rec`` with a wrong answer of ``kind`` (None if the clip cannot have one)."""
    r = copy.deepcopy(rec)
    rings = [e for e in r.entities if e.kind == "answer_ring"]
    others = [e for e in r.entities if e.kind == "triangle" and not e.attrs["right"]]
    others.sort(key=lambda e: -e.attrs["area"])  # the most visible non-right triangle
    if kind == "circle_missing":
        r.entities.remove(rings[-1])
    elif kind in ("circle_extra", "circle_moved"):
        if not others:
            return None
        new = ring_for(r, others[0], rings[-1], "circle_x")
        if kind == "circle_moved":
            r.entities.remove(rings[-1])
        r.entities.append(new)
    elif kind == "all_at_once":
        for e in rings:
            for s in e.track:
                if s.get("visible"):
                    s["alpha"] = 1.0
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
        bad = wrong(rec, kind)
        if bad is None:
            out[kind] = {"skipped": True}
            continue
        res = check_clip(bad, video, None, g198.g1_check)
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
    root = a.source / "G-198"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-198", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k].get("wrongly_passed")] for k in KINDS}
    skipped = {k: sum(1 for r in rows if r[k].get("skipped")) for k in KINDS}
    summary = {"family": "G-198", "checked": len(rows), "wrongly_passed": blind,
               "skipped": skipped}  # fmt: skip
    if a.out:
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
