"""O-83 wrong-answer controls for gate G1: a grid warped to the wrong place must be rejected.

The standard controls drop, move, delay or recolour the grid border. The O-83 answer is
where the warp takes the grid, so these keep the scene, the colours and the timing and
change only the answer:

* ``no_warp``   - the grid never leaves the source square;
* ``half_way``  - the corners stop half-way to the target;
* ``bbox``      - the grid is warped onto the target's bounding rectangle, not the quad;
* ``bilinear``  - corners right, interior lines bilinear (the source's faint "target mesh"
                  rule) instead of the perspective image; checked only where the two rules
                  put an interior line more than 12 px apart on the last frame.

Each must be rejected by :func:`gate_g1.check_clip` (with the adapter's ``calibrate``).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o83_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 --workers 8
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import o83
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("no_warp", "half_way", "bbox", "bilinear")
MIN_BILINEAR_GAP = 12.0


def _bilinear_lines(quad, rows: int, cols: int) -> dict:
    def bil(u, v):
        top = (
            quad[0][0] + (quad[1][0] - quad[0][0]) * u,
            quad[0][1] + (quad[1][1] - quad[0][1]) * u,
        )
        bot = (
            quad[3][0] + (quad[2][0] - quad[3][0]) * u,
            quad[3][1] + (quad[2][1] - quad[3][1]) * u,
        )
        return (top[0] + (bot[0] - top[0]) * v, top[1] + (bot[1] - top[1]) * v)

    inner = [[bil(0, k / rows), bil(1, k / rows)] for k in range(1, rows)]
    inner += [[bil(k / cols, 0), bil(k / cols, 1)] for k in range(1, cols)]
    return {"inner": inner, "centre": [[bil(0, 0.5), bil(1, 0.5)], [bil(0.5, 0), bil(0.5, 1)]]}


def _retarget(rec: TaskRecord, target: list) -> None:
    """Rebuild the grid entities so the warp ends at ``target`` (same timing)."""
    new = {e.id: e for e in o83.grid_entities(target, rec.scene["rows"], rec.scene["cols"])}
    for e in rec.entities:
        if e.id in new:
            e.track = new[e.id].track


def wrong(clip: SourceClip, kind: str, first_frame: np.ndarray) -> tuple[TaskRecord, bool] | None:
    """(record of ``clip`` with a wrong answer, whether G1 should still calibrate it), or None
    when ``kind`` cannot apply. Grid moves are made on the uncalibrated record so that
    ``calibrate`` redraws the clip's own divisions inside the wrong quad; the bilinear control
    replaces the calibrated lines and is checked without recalibration."""
    target = o83.target_corners(clip.parameters)
    if kind == "bilinear":
        rec = o83.calibrate(o83.build(clip), first_frame)
        rows, cols = rec.scene.get("drawn_rows"), rec.scene.get("drawn_cols")
        if rows is None:
            return None
        proj = o83.grid_lines(target, rows, cols)
        bil = _bilinear_lines(target, rows, cols)
        gap = max(
            max(float(np.hypot(*np.subtract(a[i], b[i]))) for i in (0, 1))
            for a, b in zip(proj["inner"] + proj["centre"], bil["inner"] + bil["centre"])
        )
        if gap < MIN_BILINEAR_GAP:
            return None
        for kind_ in ("inner", "centre"):
            e = rec.entity(f"grid_{kind_}")
            for f, s in enumerate(e.track):
                lines = _bilinear_lines(o83.quad_at(target, f), rows, cols)[kind_]
                s["loops"] = [[[round(x - s["x"], 2), round(y - s["y"], 2)] for x, y in lp]
                              for lp in lines]  # fmt: skip
        return rec, False
    rec = o83.build(clip)
    if kind == "no_warp":
        _retarget(rec, list(o83.SQUARE))
    elif kind == "half_way":
        _retarget(rec, o83.quad_at(target, o83.HOLD + o83.MOVE // 2))
    else:
        xs, ys = [p[0] for p in target], [p[1] for p in target]
        box = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
        if max(float(np.hypot(a[0] - b[0], a[1] - b[1])) for a, b in zip(box, target)) < 40:
            return None
        _retarget(rec, box)
    return rec, True


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    from think_gen.blender_train.gate_g1 import decode

    cv2.setNumThreads(1)
    clip, video = job
    first = decode(video)[0]
    out = {"true": check_clip(o83.build(clip), video, o83.calibrate).passed}
    for k in KINDS:
        w = wrong(clip, k, first)
        if w is None:
            out[k] = None
            continue
        rec, cal = w
        out[k] = check_clip(rec, video, o83.calibrate if cal else None).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    root = a.source / "O-83"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("O-83", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
