"""G-6 wrong-answer controls for gate G1: the shape must end at the reference size.

The standard G1 controls drop, shift, delay or recolour whole tracks; none of them is a
wrong RESIZE. The G-6 answer is the final size of the resizing shape, so the matching wrong
answers keep everything else and change only that: no resize at all (``unchanged``), a
resize that overshoots by 20 % (``over``) or stops 20 % short of the target size (``under``;
the closest pair of sizes in the family differs by 20 %). Each must be rejected by
:func:`gate_g1.check_clip`. The script also prints the worst glyph mismatch (px) of the TRUE
records, the margin under the shapes' ``g1_glyph_max_px``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g6_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters.g6 import fill_state, size_at
from think_gen.blender_train.gate_g1 import check_frames, check_clip, decode, glyph_mismatch
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("unchanged", "over", "under")


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` whose resizing shape ends at a wrong size."""
    r = copy.deepcopy(rec)
    e = r.entity("resizable")
    s0, s1 = e.attrs["size_from"], e.attrs["size_to"]
    if kind == "unchanged":
        end = s0
    elif kind == "over":  # past the target, in the direction of the resize
        end = s1 * 1.2 if s1 > s0 else s1 / 1.2
    else:  # short of the target
        end = s1 / 1.2 if s1 > s0 else s1 * 1.2
    e.track = [fill_state(s["x"], s["y"], e.attrs["shape"], size_at(s0, end, f))
               for f, s in enumerate(e.track)]  # fmt: skip
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = adapters.build(clip)
    frames = decode(video)
    worst = 0
    for f in check_frames(rec, len(frames)):
        for e in rec.entities:
            if e.role == "task":
                worst = max(worst, glyph_mismatch(rec, e, f, frames[f]))
    out = {"clip": clip.clip_id, "true_passed": check_clip(rec, video).passed, "glyph": worst}
    out["wrongly_passed"] = {k: check_clip(wrong(rec, k), video).passed for k in KINDS}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    root = a.source / "G-6"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-6", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {
        "clips": len(rows),
        "true_passed": sum(r["true_passed"] for r in rows),
        "true_glyph_max_px": max(r["glyph"] for r in rows),
        "wrongly_passed": {k: sum(r["wrongly_passed"][k] for r in rows) for k in KINDS},
        "passing_wrong": [(r["clip"], k) for r in rows for k in KINDS if r["wrongly_passed"][k]],
    }
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
