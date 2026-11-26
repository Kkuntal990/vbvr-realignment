"""O-33 supplementary G1 controls (the standard four never change the count or the order).

* ``count_minus`` / ``count_plus`` - the caption reads N - 1 / N + 1 (box re-centred as the
  source would draw it);
* ``swap_order`` - the highlight windows of objects 0 and 1 exchanged (wrong counting order);
* ``miss_highlight`` - the last object is never highlighted (an object left uncounted).

Each must be rejected on every clip. Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o33_answer_control.py \
        [--limit 20] [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o33
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
CONTROLS = ("count_minus", "count_plus", "swap_order", "miss_highlight")


def mutate(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    n = rec.answer["count"]
    if kind in ("count_minus", "count_plus"):
        cap = o33.caption(n - 1 if kind == "count_minus" else n + 1)
        x0, y0, x1, y1 = cap["box"]
        box, text = r.entity("caption_box"), r.entity("caption")
        box.geom.params.update(w=x1 - x0 + 1, h=y1 - y0 + 1)
        text.geom.params["text"] = cap["text"]
        for s in box.track:
            s["x"], s["y"] = (x0 + x1) / 2, (y0 + y1) / 2
        for s in text.track:
            s["x"], s["y"] = cap["x"], cap["y"]
    elif kind == "swap_order":
        # Objects 0 and 1 exchange highlight windows (their PIL inner fills go with them).
        wa = [s["visible"] for s in rec.entity("highlight_0").track]
        wb = [s["visible"] for s in rec.entity("highlight_1").track]
        ids = {e.id for e in r.entities}
        for prefix in ("highlight_", "highlight_inner_"):
            for k, w in ((0, wb), (1, wa)):
                if f"{prefix}{k}" in ids:
                    for s, v in zip(r.entity(f"{prefix}{k}").track, w):
                        s["visible"] = v
    elif kind == "miss_highlight":
        for e in r.entities:
            if e.id in (f"highlight_{n - 1}", f"highlight_inner_{n - 1}"):
                for s in e.track:
                    s["visible"] = False
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rec = adapters.build(clip)
    out = []
    for kind in CONTROLS:
        res = check_clip(mutate(rec, kind), video)
        out.append({"clip": clip.clip_id, "control": kind, "passed": res.passed,
                    "count": rec.answer["count"], "reasons": res.reasons[:3]})  # fmt: skip
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o33.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())
    clips = {c.clip_id: c for c in iter_family(o33.FAMILY, ids=set(ids))}
    # Every count 2..10 at least once, then the first ``limit`` clips.
    pick, seen = [], set()
    for i in ids:
        n = len(clips[i].parameters["objects"])
        if n not in seen or len(pick) < a.limit:
            pick.append(i)
            seen.add(n)
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in pick]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = [r for rs in ex.map(_one, jobs) for r in rs]
    summary = {
        k: [
            sum(r["control"] == k for r in rows),
            sum(r["control"] == k and r["passed"] for r in rows),
        ]
        for k in CONTROLS
    }
    report = {
        "checked_and_wrongly_passed": summary,
        "wrongly_passed": [r for r in rows if r["passed"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-33.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
