"""Wrong-answer control and answer readout for O-10 (gate G1 supplement).

The O-10 answer is the stroke weight (or fill) of cell D. G1's boundary band explains every
pixel within 3 px of an entity edge, so a record whose D stroke is 2 px too wide or too
narrow (thin vs outline, thick vs very thick) is not rejected by the standard checks; this
is the known gap for answers that live inside an entity's edge band. This script

1. runs G1 on wrong-answer records (D given the nearest visibly different style, and the
   filled/outline swap) and counts how many G1 wrongly passes, for the record; and
2. reads the answer from the source's last frame directly: the D cell's integrated ink is
   compared with the ink of every candidate style drawn the way the generator draws it
   (PIL ``polygon`` / ``rectangle`` / ``ellipse`` with an inside outline of the class
   width, from ``o10.PRIMITIVES``), and the closest class must be the record's. Every
   wrong-answer record must then disagree with the readout. (The record raster's centred
   lines are not used here: PIL's inside outlines of even width are up to a third heavier
   on 45-degree edges, so a raster count reads a thick diamond as very thick.)

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o10_answer_control.py \
        --limit 200 [--g1-limit 20] [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o10
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
CLASSES = {"filled": "filled", "thin_outline": 2, "outline": 4, "thick_outline": 6,
           "very_thick_outline": 8}  # fmt: skip
WINDOW = 150


def wrong_styles(style: str) -> list[str]:
    """Visibly different styles next to ``style``: the nearest weights, and fill <-> outline."""
    w = o10.WIDTH.get(style)
    if w is None:
        return ["very_thick_outline", "outline"]
    out = [s for s, v in CLASSES.items() if v != "filled" and abs(v - w) == 2]
    return [*out, "filled"]


def with_answer(rec: TaskRecord, style: str) -> TaskRecord:
    """``rec`` with cell D drawn in ``style``."""
    r = copy.deepcopy(rec)
    d = r.entity("cell_D")
    d.geom = o10.geom(d.attrs["symbol"], style)
    d.attrs.update(
        style=style, width=o10.WIDTH.get(style), g1_explain_only=o10.WIDTH.get(style) == 2
    )
    r.answer = {**r.answer, "style": style, "width": o10.WIDTH.get(style)}
    return r


@lru_cache(maxsize=256)
def emulated_ink(symbol: str, style: str) -> int:
    """Pixels the generator inks for ``symbol`` in ``style`` (PIL, no anti-aliasing)."""
    im = Image.new("L", (2 * WINDOW, 2 * WINDOW), 0)
    d = ImageDraw.Draw(im)
    o = WINDOW
    for k, (kind, g) in enumerate(o10.PRIMITIVES[symbol]):
        if kind == "poly":
            pts = [(o + x, o + y) for x, y in g]
        else:
            box = (o + g[0], o + g[1], o + g[2], o + g[3])
        if style == "filled":
            if symbol == "crescent" and k == 1:
                d.ellipse(box, fill=0, outline=1)  # the background disc over the first
            elif kind == "poly":
                d.polygon(pts, fill=1)
            else:
                (d.rectangle if kind == "rect" else d.ellipse)(box, fill=1)
        else:
            w = o10.WIDTH[style]
            if kind == "poly":
                d.polygon(pts, outline=1, width=w)
            else:
                (d.rectangle if kind == "rect" else d.ellipse)(box, outline=1, width=w)
    return int(np.asarray(im).sum())


def readout(rec: TaskRecord, last: np.ndarray) -> str:
    """The style class whose emulated D ink is closest to the source's integrated ink."""
    d = rec.entity("cell_D")
    cx, cy = int(d.track[-1]["x"]), int(d.track[-1]["y"])
    sl = (slice(cy - WINDOW, cy + WINDOW), slice(max(cx - WINDOW, 0), cx + WINDOW))
    bg = np.asarray(rec.background, np.float32)
    v = np.asarray(d.color, np.float32) - bg
    # Integrated ink (coverage along background -> colour), not a thresholded count: a
    # threshold counts anti-aliased edge pixels as whole ink and over-reads bright colours.
    t = np.clip((last.astype(np.float32)[sl] - bg) @ v / float(v @ v), 0.0, 1.0)
    src = float(t.sum())
    return min(CLASSES, key=lambda s: abs(emulated_ink(d.attrs["symbol"], s) - src))


def same_class(a: str, b: str) -> bool:
    """Whether two styles draw the same (the 4 px outline family is one class)."""
    return o10.WIDTH.get(a, "filled") == o10.WIDTH.get(b, "filled")


def _one(args: tuple) -> dict:
    clip, video, final, run_g1 = args
    rec = adapters.build(clip)
    last = np.asarray(Image.open(final).convert("RGB"))
    got = readout(rec, last)
    out = {
        "clip": clip.clip_id,
        "answer": rec.answer["style"],
        "readout": got,
        "readout_ok": same_class(got, rec.answer["style"]),
        "wrong_rejected_by_readout": all(
            not same_class(got, s) for s in wrong_styles(rec.answer["style"])
        ),
    }
    if run_g1:
        out["g1_wrongly_passed"] = {
            s: check_clip(with_answer(rec, s), video).passed
            for s in wrong_styles(rec.answer["style"])
        }
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--g1-limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cv2.setNumThreads(1)
    root = a.source / "O-10"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("O-10", ids=set(ids))}
    jobs = [
        (clips[i], root / i / "ground_truth.mp4", root / i / "final_frame.png", n < a.g1_limit)
        for n, i in enumerate(ids)
        if i in clips
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    g1 = [r["g1_wrongly_passed"] for r in rows if "g1_wrongly_passed" in r]
    report = {
        "clips": len(rows),
        "readout_correct": sum(r["readout_ok"] for r in rows),
        "wrong_answers_rejected_by_readout": sum(r["wrong_rejected_by_readout"] for r in rows),
        "g1_wrong_answer_records": sum(len(x) for x in g1),
        "g1_wrongly_passed": sum(sum(x.values()) for x in g1),
        "readout_misses": [r for r in rows if not r["readout_ok"]],
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "O-10-answer-control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "readout_misses"}))


if __name__ == "__main__":
    main()
