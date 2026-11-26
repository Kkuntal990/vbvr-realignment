"""Run gate G1 for one family against locally staged source clips.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/gate_g1.py --family O-53 \
        [--source outputs/omni-train/train-r1/source] [--limit 200] [--controls 20]

Writes ``outputs/blender-train-1m/g1/<family>.json``. Controls run the four perturbations
of :func:`think_gen.blender_train.gate_g1.perturb` on the first ``--controls`` clips; each
must be rejected, otherwise the gate is blind for that family and the report says so.
"""

from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
PERTURBATIONS = ("drop", "shift", "late", "recolor")
PASS_RATE = 0.99


def _one(args: tuple) -> dict:
    family, clip, video, controls = args
    # Opt-in (O-21): an adapter whose shipped record re-solves some source clips under D6
    # may define ``g1_record(clip)``, the record as the source draws it, so G1 tests the
    # drawing and timing model against the video on every clip. Default: the shipped record.
    g1_record = getattr(adapters.adapter(family), "g1_record", None)
    if g1_record is not None:
        rec = g1_record(clip)
        rec.validate()
    else:
        rec = adapters.build(clip)
    cal = getattr(adapters.adapter(family), "calibrate", None)
    # Opt-in (G-141, G-143): ``g1_check(rec, frames)``, a family check of a task fact the
    # pixel comparison cannot resolve (see ``gate_g1.check_clip``). Default: none.
    extra = getattr(adapters.adapter(family), "g1_check", None)
    out = {"result": check_clip(rec, video, cal, extra).to_dict(), "flags": rec.flags}
    if controls:
        out["controls"] = {
            k: check_clip(perturb(rec, k), video, cal, extra).passed for k in PERTURBATIONS
        }
    return out


def _one_thread() -> None:
    """One OpenCV thread per worker: by default every worker starts one per core, which put
    the shared machine at load 400+ on 32 cores (2026-11-21)."""
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True)
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--controls", type=int, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [
        (a.family, clips[i], root / i / "ground_truth.mp4", n < a.controls)
        for n, i in enumerate(ids)
        if i in clips
    ]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    results = [r["result"] for r in rows]
    passed = sum(r["passed"] for r in results)
    reasons: dict[str, int] = {}
    for r in results:
        for why in r["reasons"]:
            key = why.split(":")[0] if ":" in why else why.split(" ")[0]
            reasons[key] = reasons.get(key, 0) + 1
    ctrl = [r["controls"] for r in rows if "controls" in r]
    blind = {k: sum(c[k] for c in ctrl) for k in PERTURBATIONS}
    flags: dict[str, int] = {}
    for r in rows:
        for f in r["flags"]:
            flags[f] = flags.get(f, 0) + 1
    report = {
        "family": a.family,
        "clips": len(results),
        "passed": passed,
        "pass_rate": round(passed / max(len(results), 1), 4),
        "gate": passed / max(len(results), 1) >= PASS_RATE and not any(blind.values()),
        "failure_reasons": reasons,
        "controls_checked": len(ctrl),
        "controls_wrongly_passed": blind,
        "record_flags": flags,
        "failures": [r for r in results if not r["passed"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.family}.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "failures"}))


if __name__ == "__main__":
    main()
