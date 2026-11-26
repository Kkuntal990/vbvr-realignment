"""G-49 wrong-answer controls for gate G1 (with the adapter's ``g1_check``).

The G-49 answer is the closing edge of every outline: the straight stroke from vertex ``i``
to vertex ``i + 1``, growing on the measured schedule. The standard controls drop, shift,
delay or recolour whole entities; the matching wrong answers keep the scene and change only
the closing edge of the first shape:

* ``wrong_vertex``  - drawn from vertex ``i`` to vertex ``i + 2`` (a chord through the
  shape, or an existing edge redrawn for a triangle);
* ``reversed``      - drawn from vertex ``i + 1`` back to vertex ``i``;
* ``short``         - stops at 80 % of the edge;
* ``other_shape``   - joins this shape's free end to the second shape's other free end
  (clips with two or more shapes).

Each must be rejected by :func:`gate_g1.check_clip`; the true record must pass.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g49_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g49
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("wrong_vertex", "reversed", "short", "other_shape")


def _restroke(rec: TaskRecord, sid: str, a: list, b: list, share: float = 1.0) -> TaskRecord:
    """``rec`` with stroke ``sid`` drawn from a towards b, reaching ``share`` of it at the end."""
    r = copy.deepcopy(rec)
    e = r.entity(sid)
    e.geom.params["length"] = round(math.dist(a, b), 3)
    ang = g49.angle_deg(a, b)
    for f, s in enumerate(e.track):
        s["x"], s["y"], s["angle"] = round(a[0], 2), round(a[1], 2), round(ang, 4)
        s["scale"] = round(g49.drawn_fraction(f) * share, 5)
    e.attrs["from"], e.attrs["to"] = list(a), list(b)
    return r


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """A wrong-answer copy of ``rec`` (None when the kind does not apply)."""
    c0 = rec.entity("contour_0")
    path = c0.attrs["path"]  # vertex i+1 ... vertex i
    a, b = path[-1], path[0]  # the true closing edge: vertex i -> vertex i+1
    if kind == "wrong_vertex":
        return _restroke(rec, "stroke_0", a, path[1])
    if kind == "reversed":
        return _restroke(rec, "stroke_0", b, a)
    if kind == "short":
        return _restroke(rec, "stroke_0", a, b, 0.8)
    if kind == "other_shape":
        if rec.scene["shape_count"] < 2:
            return None
        return _restroke(rec, "stroke_0", a, rec.entity("contour_1").attrs["path"][0])
    raise ValueError(kind)


def _one(job: tuple) -> dict:
    clip, video = job
    import cv2

    cv2.setNumThreads(1)
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "true": check_clip(rec, video, None, g49.g1_check).passed}
    for k in KINDS:
        w = wrong(rec, k)
        if w is not None:
            out[k] = check_clip(w, video, None, g49.g1_check).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    root = a.source / "G-49"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-49", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    report = {
        "family": "G-49",
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "controls_checked": {k: sum(k in r for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r.get(k)) for r in rows) for k in KINDS},
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "G-49.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
