"""Wrong-answer control for G-27 (gate G1 supplement).

The four standard G1 perturbations never move the red border to a different cell. Here each
record is rebuilt with the target moved to every other cell of the searched row or column
(the cells a solver actually chooses between; a column search skips the Total row), plus
the same position one row / column outside the span, and G1 must reject every such record.

Usage (through ``cluster_run.py``)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g27_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 8]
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

logger = logging.getLogger(__name__)


def wrong_cells(p: dict) -> list[tuple[str, str]]:
    """Every searched cell except the target, and one cell just outside the span."""
    rows, cols = p["row_items"], p["col_items"]
    if p["search_direction"] == "row":
        span = [(p["search_item"], c) for c in cols]
        i = rows.index(p["search_item"])
        outside = (rows[(i + 1) % len(rows)], p["target_col"])
    else:
        span = [(r, p["search_item"]) for r in rows if r != "Total"]
        j = cols.index(p["search_item"])
        outside = (p["target_row"], cols[(j + 1) % len(cols)])
    out = [s for s in span if s != (p["target_row"], p["target_col"])]
    return out + [outside]


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rows = []
    for r, c in wrong_cells(clip.parameters):
        wrong = copy.deepcopy(clip)
        wrong.parameters["target_row"], wrong.parameters["target_col"] = r, c
        wrong.parameters["target_value"] = clip.parameters["data"][r][c]
        res = check_clip(adapters.build(wrong), video)
        rows.append({"clip": clip.clip_id, "wrong_cell": [r, c], "wrongly_passed": res.passed,
                     "reasons": res.reasons[:3]})  # fmt: skip
    return rows


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "G-27"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-27", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    blind = [(r["clip"], r["wrong_cell"]) for r in rows if r["wrongly_passed"]]
    report = {"family": "G-27", "clips": len(jobs), "checked": len(rows), "wrongly_passed": blind}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "G-27_answer_control.json").write_text(json.dumps({**report, "rows": rows}, indent=1))
    logger.info(json.dumps(report))


if __name__ == "__main__":
    main()
