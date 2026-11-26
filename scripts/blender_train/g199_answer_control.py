"""Wrong-answer controls for G-199 (gate G1 supplement).

The four standard G1 perturbations never change *where* or *how many* circles are drawn, and
G1's unexplained-blob test alone cannot see a missing circle (it sits on a crossing whose
line edge bands cut it into short arcs). This script makes wrong-answer records and requires
G1 with the adapter's ``g1_check`` (red circles per frame) to reject every one:

* ``circle_missing`` the last circle is never drawn (an intersection left unmarked);
* ``circle_extra``   one more circle on a line, at the point farthest from every crossing
                     (a non-intersection marked);
* ``circle_moved``   the last circle drawn there instead of on its intersection;
* ``order_swap``     the first two circles appear in the other order.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g199_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out JSON]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g199
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

logger = logging.getLogger(__name__)
KINDS = ("circle_missing", "circle_extra", "circle_moved", "order_swap")


def far_point(rec: TaskRecord) -> tuple[float, float]:
    """The point on any line farthest from every recorded intersection (canvas px)."""
    pts = rec.answer["intersections"]
    best = None
    for e in rec.entities:
        if e.kind != "segment":
            continue
        (x0, y0), (x1, y1) = e.attrs["start"], e.attrs["end"]
        for k in range(5, 96):
            t = k / 100
            x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
            d = min(math.hypot(x - px, y - py) for px, py in pts)
            if best is None or d > best[0]:
                best = (d, x, y)
    return best[1], best[2]


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    rings = [e for e in r.entities if e.kind == "answer_ring"]
    if kind == "circle_missing":
        r.entities.remove(rings[-1])
    elif kind == "circle_extra":
        x, y = far_point(rec)
        on = rings[-1].attrs["appears"]
        r.entities.append(
            Entity(
                "circle_x",
                "answer_ring",
                "task",
                Geom("ring", dict(rings[-1].geom.params)),
                g199.RED,
                [state(x, y, visible=f >= on) for f in range(r.frames)],
                answer_dependent=True,
                attrs={"appears": on},
            )  # fmt: skip
        )
    elif kind == "circle_moved":
        x, y = far_point(rec)
        for s in rings[-1].track:
            s["x"], s["y"] = round(x, 2), round(y, 2)
    elif kind == "order_swap":
        a, b = rings[0], rings[1]
        a.track, b.track = (
            [dict(s, x=a.track[0]["x"], y=a.track[0]["y"]) for s in b.track],
            [dict(s, x=b.track[0]["x"], y=b.track[0]["y"]) for s in a.track],
        )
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
        res = check_clip(wrong(rec, kind), video, None, g199.g1_check)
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
    root = a.source / "G-199"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-199", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-199", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
