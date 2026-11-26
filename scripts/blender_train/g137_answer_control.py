"""Wrong-answer controls for G-137 (gate G1 supplement).

The standard G1 perturbations move or recolour whole shapes, but never draw the red line
around a wrong region. These family controls do, and G1 must reject every one of them:

* ``around_a`` / ``around_b``: the line traced around the whole of one shape;
* ``union``: the line traced around the convex hull of both shapes (the region covered by
  either shape, not both).

Usage (through ``cluster_run.py``, see the family brief)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g137_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g137
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
FAMILY = "G-137"


def _hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Convex hull (monotone chain)."""
    pts = sorted(set(pts))

    def cross(o, a, b) -> float:  # noqa: ANN001
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def wrong_outline(rec: TaskRecord, kind: str) -> TaskRecord:
    """The record with the red line around a wrong region."""
    r = copy.deepcopy(rec)
    line = r.entity("outline")
    ix, iy = line.track[0]["x"], line.track[0]["y"]

    def world(eid: str) -> list[tuple[float, float]]:
        e = r.entity(eid)
        s = e.track[0]
        return [(s["x"] + x, s["y"] + y) for x, y in e.geom.params["points"]]

    if kind == "around_a":
        pts = world("shape_a")
    elif kind == "around_b":
        pts = world("shape_b")
    else:
        pts = _hull(world("shape_a") + world("shape_b"))
    line.geom.params["points"] = [[round(x - ix, 3), round(y - iy, 3)] for x, y in pts]
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for kind in ("around_a", "around_b", "union"):
        res = check_clip(wrong_outline(rec, kind), video, g137.calibrate)
        out[kind] = {"passed": res.passed, "reasons": res.reasons[:2]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    kinds = ("around_a", "around_b", "union")
    summary = {
        "family": FAMILY,
        "clips": len(rows),
        "controls": len(rows) * len(kinds),
        "wrongly_passed": {k: [r["clip"] for r in rows if r[k]["passed"]] for k in kinds},
    }
    logger.info(json.dumps(summary))
    if a.out:
        a.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
