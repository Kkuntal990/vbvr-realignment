"""G-50 wrong-answer controls for gate G1 (with the adapter's ``g1_check``).

The G-50 answer is "the irregular curve over one straight edge of each shape fades out
completely, on the measured schedule, and every straight edge stays". The standard controls
drop, shift, delay or recolour whole entities; the matching wrong answers keep the scene
and change only the first shape's curve or edge:

* ``curve_kept``  - the curve never fades;
* ``edge_faded``  - the straight edge under the curve is gone once the curve has faded
  (the record's border loses that edge from the fade's end);
* ``half_fade``   - the curve fades only to half opacity;
* ``early``       - the fade runs nine frames early (the mirror of the standard late control).

Each must be rejected by :func:`gate_g1.check_clip`; the true record must pass.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g50_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g50
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("curve_kept", "edge_faded", "half_fade", "early")
SHIFT = 9


def _alpha(e, fn) -> None:  # noqa: ANN001
    for f, s in enumerate(e.track):
        a = fn(f)
        s["alpha"] = round(a, 4)
        s["visible"] = a > 0


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A wrong-answer copy of ``rec``."""
    r = copy.deepcopy(rec)
    curve = r.entity("streak_0")
    if kind == "curve_kept":
        _alpha(curve, lambda f: 1.0)
    elif kind == "half_fade":
        _alpha(curve, lambda f: max(g50.curve_alpha(f), 0.5))
    elif kind == "early":
        _alpha(curve, lambda f: g50.curve_alpha(f + SHIFT))
    elif kind == "edge_faded":
        border = r.entity("border_0")
        pts = border.geom.params["points"]
        i = int(curve.attrs["edge_index"])
        n = len(pts)
        kept = [[pts[j], pts[(j + 1) % n]] for j in range(n) if j != i]
        for f, s in enumerate(border.track):
            if f >= g50.FADE_END:
                s["loops"] = kept
    else:
        raise ValueError(kind)
    return r


def _one(job: tuple) -> dict:
    clip, video = job
    import cv2

    cv2.setNumThreads(1)
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "true": check_clip(rec, video, None, g50.g1_check).passed}
    for k in KINDS:
        out[k] = check_clip(wrong(rec, k), video, None, g50.g1_check).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    root = a.source / "G-50"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-50", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    report = {
        "family": "G-50",
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "wrongly_passed": {k: sum(bool(r.get(k)) for r in rows) for k in KINDS},
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "G-50.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
