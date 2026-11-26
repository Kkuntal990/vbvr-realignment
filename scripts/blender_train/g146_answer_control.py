"""Wrong-answer controls for G-146 (gate G1 supplement).

The four standard G1 perturbations never change *which* shapes are circled, how many, or
whether a shape is a square. This script makes those wrong records from the source-as-drawn
record (``adapters.g146.g1_record``) and requires G1 (with the adapter's ``g1_check``
pixel-size supplement) to reject every one:

* ``ring_dropped``  the first square's circle is missing (one square too few);
* ``ring_added``    a circle grows round the most nearly square rectangle (one too many);
* ``ring_moved``    the first square's circle is drawn round that rectangle instead
                    (right count, wrong choice);
* ``made_square``   that rectangle is recorded with equal sides (its shorter side), i.e. the
                    record would call it a square: the label must be tied to the pixels.

Clips with no rectangle get ``None`` for the last three (nothing to mislabel).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g146_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g146
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

logger = logging.getLogger(__name__)
FAMILY = "G-146"
KINDS = ("ring_dropped", "ring_added", "ring_moved", "made_square")


def _ring_round(rec: TaskRecord, shape: Entity, side: float) -> Entity:
    s = shape.track[0]
    return Entity(
        f"ring_x_{shape.id}",
        "answer_ring",
        "task",
        Geom("ring", {"r": round(g146.ring_radius(side), 3), "width": g146.RING_W}),
        g146.RED,
        [
            state(
                s["x"],
                s["y"],
                visible=f >= g146.RING_START,
                scale=round(max(g146.ring_scale(f), 1e-3), 4),
            )
            for f in range(rec.frames)
        ],
        answer_dependent=True,
        attrs={"target": shape.id},
    )


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """A copy of ``rec`` with a wrong answer of ``kind`` (None if the clip cannot hold it)."""
    r = copy.deepcopy(rec)
    rings = [e for e in r.entities if e.kind == "answer_ring"]
    rects = [e for e in r.entities if e.kind == "rectangle"]
    rival = min(rects, key=lambda e: abs(e.attrs["w"] - e.attrs["h"])) if rects else None
    if kind == "ring_dropped":
        r.entities.remove(rings[0])
    elif rival is None:
        return None
    elif kind == "ring_added":
        r.entities.append(_ring_round(r, rival, min(rival.attrs["w"], rival.attrs["h"])))
    elif kind == "ring_moved":
        r.entities.remove(rings[0])
        r.entities.append(_ring_round(r, rival, min(rival.attrs["w"], rival.attrs["h"])))
    elif kind == "made_square":
        side = min(rival.attrs["w"], rival.attrs["h"])
        rival.geom.params["w"] = rival.geom.params["h"] = side
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = g146.g1_record(clip)
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        bad = wrong(rec, kind)
        if bad is None:
            out[kind] = None
            continue
        res = check_clip(bad, video, None, g146.g1_check)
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
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    checked = {k: sum(r[k] is not None for r in rows) for k in KINDS}
    blind = {k: [r["clip"] for r in rows if r[k] and r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": FAMILY, "clips": len(rows), "checked": checked, "wrongly_passed": blind}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
