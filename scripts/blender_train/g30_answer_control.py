"""Wrong-answer control for G-30 (gate G1 supplement).

The four standard G1 perturbations never move the red border onto a different bar, point
or pie segment. Here each clip's source-drawn record (``g30.g1_record``) is rebuilt with
the mark on every other item (the mark's geometry follows, nothing else changes) and G1
must reject every such record.

Usage (through ``cluster_run.py``)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g30_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g30
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rows = []
    for k in range(len(clip.parameters["values"])):
        if k == int(clip.parameters["target_index"]):
            continue
        wrong = copy.deepcopy(clip)
        wrong.parameters["target_index"] = k
        wrong.parameters["target_value"] = clip.parameters["values"][k]
        rec = g30.g1_record(wrong)
        rec.validate()
        res = check_clip(rec, video)
        rows.append({"clip": clip.clip_id, "chart": clip.parameters["chart_type"],
                     "wrong_index": k, "wrongly_passed": res.passed,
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
    root = a.source / "G-30"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-30", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    blind = [(r["clip"], r["wrong_index"]) for r in rows if r["wrongly_passed"]]
    by_chart: dict[str, int] = {}
    for r in rows:
        by_chart[r["chart"]] = by_chart.get(r["chart"], 0) + 1
    report = {"family": "G-30", "clips": len(jobs), "checked": len(rows), "by_chart": by_chart,
              "wrongly_passed": blind}  # fmt: skip
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "G-30_answer_control.json").write_text(json.dumps({**report, "rows": rows}, indent=1))
    logger.info(json.dumps(report))


if __name__ == "__main__":
    main()
