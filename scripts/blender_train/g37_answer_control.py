"""Family wrong-answer controls for the symmetry families G-37 and G-38 (gate G1 supplement).

The standard G1 perturbations touch the first task entity (a left cell) or every task entity
at once; none of them is a wrong *mirror*. These controls keep the left pattern and the
timing and change only the answer - which right-half cells fade in - and must all be
rejected by G1:

* ``translate``    - the left pattern copied to the right half without mirroring (shifted
                     by ceil(N/2) columns): the classic wrong reading of "expand";
* ``flip_rows``    - mirrored across the vertical axis *and* the horizontal one (a point
                     reflection), i.e. the right rows upside down;
* ``drop_one``     - one mirrored cell missing (the right half incomplete);
* ``extra_one``    - one cell too many (a blank right-half cell next to the answer fades in);
* ``no_fill``      - nothing fades in.

A control that equals the true answer for a clip (a pattern symmetric under the
perturbation) is skipped for that clip. Clips whose colour lies within the gate's colour
tolerance of the background (``low_contrast_source``) cannot show any answer in the source
and are reported separately.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g37_answer_control.py \
        --family G-37 --source outputs/blender-train-1m/source --limit 200 [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)


def _with_answer(rec: TaskRecord, cells: list[tuple[int, int]]) -> TaskRecord | None:
    """``rec`` with the mirrored cells replaced by ``cells`` (same fade), or None if equal."""
    n = int(rec.scene["grid_size"])
    true = {(e.attrs["row"], e.attrs["col"]) for e in rec.entities if e.answer_dependent}
    want = {(r, c) for r, c in cells if 0 <= r < n and 0 <= c < n}
    if want == true:
        return None
    r2 = copy.deepcopy(rec)
    mirrors = [e for e in r2.entities if e.answer_dependent]
    template = mirrors[0] if mirrors else None
    keep = [e for e in r2.entities if not e.answer_dependent]
    if template is None:
        return None
    cell = 1024 / n
    new = []
    for k, (r, c) in enumerate(sorted(want)):
        e = copy.deepcopy(template)
        e.id = f"control_{k}"
        e.attrs = {**e.attrs, "row": r, "col": c}
        for s in e.track:
            s["x"], s["y"] = round((c + 0.5) * cell, 2), round((r + 0.5) * cell, 2)
        new.append(e)
    r2.entities = new + keep  # mirrored cells are drawn first, under the grid (adapter)
    return r2


def _true(rec: TaskRecord) -> list[tuple[int, int]]:
    return [(e.attrs["row"], e.attrs["col"]) for e in rec.entities if e.answer_dependent]


def translate(rec: TaskRecord) -> TaskRecord | None:
    """Left pattern copied, not mirrored."""
    n = int(rec.scene["grid_size"])
    left = [tuple(c) for c in rec.scene["cells"]]
    return _with_answer(rec, [(r, c + (n + 1) // 2) for r, c in left])


def flip_rows(rec: TaskRecord) -> TaskRecord | None:
    """Mirror image turned upside down (point reflection)."""
    n = int(rec.scene["grid_size"])
    return _with_answer(rec, [(n - 1 - r, c) for r, c in _true(rec)])


def drop_one(rec: TaskRecord) -> TaskRecord | None:
    """First mirrored cell missing."""
    return _with_answer(rec, _true(rec)[1:])


def extra_one(rec: TaskRecord) -> TaskRecord | None:
    """One blank right-half cell next to the answer fades in as well."""
    n = int(rec.scene["grid_size"])
    true = _true(rec)
    for r, c in true:
        for q in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if q not in true and 0 <= q[0] < n and (n + 1) // 2 <= q[1] < n:
                return _with_answer(rec, true + [q])
    return None


def no_fill(rec: TaskRecord) -> TaskRecord | None:
    """Nothing fades in: every mirrored cell removed."""
    r2 = copy.deepcopy(rec)
    r2.entities = [e for e in r2.entities if not e.answer_dependent]
    return r2


CONTROLS = {
    "translate": translate,
    "flip_rows": flip_rows,
    "drop_one": drop_one,
    "extra_one": extra_one,
    "no_fill": no_fill,
}


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id, "low_contrast": "low_contrast_source" in rec.flags}
    for name, fn in CONTROLS.items():
        bad = fn(rec)
        if bad is None:
            continue
        res = check_clip(bad, video)
        out[name] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", default="G-37", choices=("G-37", "G-38"))
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary: dict = {"family": a.family, "clips": len(rows)}
    for name in CONTROLS:
        checked = [r for r in rows if name in r]
        summary[name] = {
            "checked": len(checked),
            "wrongly_passed": [r["clip"] for r in checked if r[name]["wrongly_passed"]],
        }
    summary["low_contrast_clips"] = [r["clip"] for r in rows if r["low_contrast"]]
    logger.info(json.dumps(summary))
    if a.out is not None:
        a.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    for r in rows:
        if any(r.get(n, {}).get("wrongly_passed") for n in CONTROLS):
            logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
