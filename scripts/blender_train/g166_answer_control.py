"""Wrong-answer controls for G-166 (gate G1 supplement).

The four standard G1 perturbations never change *which* lines are circled. This script makes
records with a wrong answer and requires G1 to reject every one:

* ``ring_to_vertical`` the last ellipse is drawn round a vertical line instead (the
                       ellipse turned with it: long axis along the line);
* ``ring_dropped``     the last ellipse is missing (one horizontal line left unmarked);
* ``ring_added``       an extra ellipse round a vertical line (a vertical line marked);
* ``line_turned``      the first horizontal line is recorded vertical (turned about its
                       start) and loses its ellipse.

Clips with no vertical line (110 of 10,000 are all horizontal) skip the two vertical-line
controls and are counted.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g166_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g166
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

logger = logging.getLogger(__name__)
KINDS = ("ring_to_vertical", "ring_dropped", "ring_added", "line_turned")


def _vertical_ring(rec: TaskRecord, line: Entity, rid: str) -> Entity:
    """An ellipse round a vertical line, growing on the source's schedule."""
    length, t = line.attrs["length"], line.attrs["thickness"]
    px, py, w = g166.pads(t)
    s0 = line.track[0]
    cx, cy = s0["x"], s0["y"] + length / 2
    track = []
    for f in range(rec.frames):
        rx, ry = g166.ellipse_axes(length, t, f)  # (along, across) the line
        track.append(state(cx, cy, visible=f >= g166.RING_VISIBLE, rx=ry, ry=rx))
    rx1, ry1 = g166.ellipse_axes(length, t, g166.RING_FULL)
    return Entity(rid, "answer_ellipse", "task", Geom("ellipse", {"rx": ry1, "ry": rx1,
                  "width": w}), g166.RED, track, True, {"target": line.id})  # fmt: skip


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """A copy of ``rec`` with a wrong answer of ``kind`` (None if not applicable)."""
    r = copy.deepcopy(rec)
    lines = [e for e in r.entities if e.kind == "line"]
    rings = [e for e in r.entities if e.kind == "answer_ellipse"]
    verticals = [e for e in lines if not e.attrs["horizontal"]]
    if kind in ("ring_to_vertical", "ring_added") and not verticals:
        return None
    if kind == "ring_to_vertical":
        i = r.entities.index(rings[-1])
        r.entities[i] = _vertical_ring(r, verticals[0], rings[-1].id)
    elif kind == "ring_dropped":
        r.entities.remove(rings[-1])
    elif kind == "ring_added":
        r.entities.append(_vertical_ring(r, verticals[0], "ring_extra"))
    elif kind == "line_turned":
        ln = next(e for e in lines if e.attrs["horizontal"])
        for s in ln.track:
            s["angle"] = -90.0
        r.entities = [e for e in r.entities if e.attrs.get("target") != ln.id]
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
        res = check_clip(bad, video)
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
    root = a.source / "G-166"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-166", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k].get("wrongly_passed")] for k in KINDS}
    skipped = {k: sum(1 for r in rows if r[k].get("skipped")) for k in KINDS}
    summary = {"family": "G-166", "checked": len(rows), "wrongly_passed": blind,
               "skipped": skipped}  # fmt: skip
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
