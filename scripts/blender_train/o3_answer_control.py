"""O-3 supplementary G1 controls: wrong answers the four standard perturbations never make.

The standard controls drop, shift, delay or recolour; none of them puts a symbol in the
wrong slot or changes what a symbol or its label says. Each of these must be rejected:

* ``swap_targets``  - symbols 0 and 1 go to each other's slots (their labels go with them);
* ``swap_labels``   - symbols 0 and 1 carry each other's position labels (motion unchanged);
* ``swap_symbols``  - symbols 0 and 1 exchange identity (character, or shape and colour);
* ``wrong_symbol``  - symbol 0 shows the next character of its alphabet, or for a shape the
  next shape in ``SHAPE_NAMES`` (same colour), or for a colour square the next square colour.

Runs on the G1 record (``o3.g1_record``: rest-frame twins compared glyph for glyph). Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o3_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 2]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import o3
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Geom, TaskRecord

logger = logging.getLogger(__name__)
CONTROLS = ("swap_targets", "swap_labels", "swap_symbols", "wrong_symbol")
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
# The colour squares' palette (name order of the parameters' vocabulary).
SQUARE_COLORS = [(50, 120, 220), (50, 180, 50), (50, 200, 200), (160, 50, 200),
                 (220, 50, 50), (240, 200, 50), (255, 120, 180), (255, 140, 50)]  # fmt: skip


def group(rec: TaskRecord, i: int) -> list:
    """Symbol ``i`` and everything drawn with it (glyph, label, their twins)."""
    sid = f"sym_{i}"
    return [e for e in rec.entities if e.id == sid or e.attrs.get("part_of") == sid]


def set_char(rec: TaskRecord, i: int, char: str) -> None:
    """Symbol ``i`` prints ``char`` (glyph and twin re-centred as the generator would)."""
    for e in group(rec, i):
        if e.kind in ("glyph", "glyph_check"):
            old = e.geom.params["text"]
            w0, h0 = o3.text_box(old, o3.GLYPH_SIZE)
            w1, h1 = o3.text_box(char, o3.GLYPH_SIZE)
            e.geom.params["text"] = char
            for s in e.track:
                s["x"] += (w0 - w1) / 2
                s["y"] += (h0 - h1) / 2


def set_body(rec: TaskRecord, i: int, shape: str, color: tuple) -> None:
    """Symbol ``i`` (no character) becomes ``shape`` in ``color`` (and so does its twin)."""
    for e in group(rec, i):
        if e.kind in ("symbol", "symbol_check"):
            e.geom = Geom(**o3.shape_geom(shape).__dict__)
            e.color = tuple(color)


def retarget(rec: TaskRecord, i: int, target: tuple[float, float]) -> None:
    """Symbol ``i`` (with glyph, label and twins) moves to ``target`` instead."""
    x0, y0 = rec.entity(f"sym_{i}").track[0]["x"], rec.entity(f"sym_{i}").track[0]["y"]
    x1, y1 = target
    for e in group(rec, i):
        dx, dy = e.track[0]["x"] - x0, e.track[0]["y"] - y0
        for f, s in enumerate(e.track):
            u = o3.progress(f)
            s["x"] = round(x0 + (x1 - x0) * u + dx, 2)
            s["y"] = round(y0 + (y1 - y0) * u + dy, 2)


def mutate(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    a, b = r.entity("sym_0"), r.entity("sym_1")
    if kind == "swap_targets":
        ta = (a.track[-1]["x"], a.track[-1]["y"])
        tb = (b.track[-1]["x"], b.track[-1]["y"])
        retarget(r, 0, tb)
        retarget(r, 1, ta)
    elif kind == "swap_labels":
        la, lb = str(a.attrs["label"]), str(b.attrs["label"])
        for i, (old, new) in ((0, (la, lb)), (1, (lb, la))):
            for e in group(r, i):
                if e.kind in ("position_label", "position_label_check"):
                    w0, h0 = o3.text_box(old, o3.LABEL_SIZE)
                    w1, h1 = o3.text_box(new, o3.LABEL_SIZE)
                    e.geom.params["text"] = new
                    for s in e.track:
                        s["x"] += (w0 - w1) / 2
                        s["y"] += (h0 - h1) / 2
    elif kind == "swap_symbols":
        ca, cb = a.attrs.get("char"), b.attrs.get("char")
        if ca and cb:
            set_char(r, 0, cb)
            set_char(r, 1, ca)
        elif not ca and not cb:
            ba, bb = a.attrs["body"], b.attrs["body"]
            cola, colb = a.color, b.color
            set_body(r, 0, bb, colb)
            set_body(r, 1, ba, cola)
        else:
            return mutate(rec, "wrong_symbol")  # mixed: a character next to a shape
    elif kind == "wrong_symbol":
        ch = a.attrs.get("char")
        if ch:
            alpha = DIGITS if ch.isdigit() else LETTERS
            set_char(r, 0, alpha[(alpha.index(ch) + 1) % len(alpha)])
        elif rec.scene["symbol_type"] == "colors":
            k = SQUARE_COLORS.index(tuple(a.color))
            set_body(r, 0, "square", SQUARE_COLORS[(k + 1) % len(SQUARE_COLORS)])
        else:
            names = o3.SHAPE_NAMES
            set_body(r, 0, names[(names.index(a.attrs["body"]) + 1) % len(names)], a.color)
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> list[dict]:
    clip, video = args
    rec = o3.g1_record(clip)
    out = []
    for kind in CONTROLS:
        res = check_clip(mutate(rec, kind), video)
        out.append({"clip": clip.clip_id, "control": kind, "passed": res.passed,
                    "type": rec.scene["symbol_type"], "reasons": res.reasons[:3]})  # fmt: skip
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / o3.FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())
    clips = {c.clip_id: c for c in iter_family(o3.FAMILY, ids=set(ids))}
    # Every symbol type at least twice, then the first ``limit`` clips.
    pick, seen = [], {}
    for i in ids:
        st = clips[i].parameters["symbol_type"]
        if seen.get(st, 0) < 2 or len(pick) < a.limit:
            pick.append(i)
            seen[st] = seen.get(st, 0) + 1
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
    (a.out / "O-3.answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
