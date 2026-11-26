"""Wrong-answer controls and answer readout for O-13 and O-14 (gate G1 supplement).

The O-13 answer is the style of E/F and the vertical shift of F; the O-14 answer is the
scale and style of F. G1's boundary band explains every pixel within 3 px of an entity
edge, so a record whose answer stroke is 2 px off (thin vs outline vs thick) may pass the
standard checks: the known gap for answers inside an entity's edge band (O-10). This script

1. runs G1 on wrong-answer records (the nearest visibly different styles and the
   fill/outline swap; O-13 the neighbouring shifts, O-14 the neighbouring scales) and counts
   how many G1 wrongly passes; and
2. reads the answer from the source's last frame directly and requires it to equal the
   record's, and every wrong answer to differ from it:
   * style: the answer cell's integrated ink against the ink of every candidate style drawn
     the way the generator draws it (PIL, inside outlines of the class width);
   * O-13 shift: F's ink-weighted centroid minus E's (same symbol, same style);
   * O-14 scale: the side of the answer's ink box against the candidate scales' boxes.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o13_answer_control.py \
        --family O-13 --limit 200 [--g1-limit 20] [--workers 4]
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
from PIL import Image

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o13, o14
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
WINDOW = 150
STYLES = ("filled", "thin_outline", "outline", "thick_outline")
SHIFTS = sorted(set(o13.OFFSETS.values()))
SCALES = ("tiny", "small", "medium", "large", "extra_large", "huge")


def wrong_styles(style: str) -> list[str]:
    """Visibly different styles next to ``style``: the nearest weights, and fill <-> outline."""
    w = o13.WIDTH.get(style)
    if w is None:
        return ["thick_outline", "outline"]
    return [s for s, v in o13.WIDTH.items() if abs(v - w) == 2] + ["filled"]


def neighbours(seq: list | tuple, value) -> list:
    """The entries next to ``value`` in ``seq``."""
    i = list(seq).index(value)
    return [seq[j] for j in (i - 1, i + 1) if 0 <= j < len(seq)]


def with_answer(rec: TaskRecord, style: str | None = None, other: object = None) -> TaskRecord:
    """``rec`` with a different answer: ``style``, or the O-13 shift / O-14 scale ``other``."""
    r = copy.deepcopy(rec)
    keep = [e for e in r.entities if not (e.id.startswith(("cell_E", "cell_F")))]
    fixed = [e for e in r.entities if e.id == "cell_E_fill"]
    d = r.entity("cell_D")
    sym, color = d.attrs["symbol"], list(d.color)
    if r.family == "O-13":
        st = style or r.scene["style_to"]
        dy = r.scene["dy"] if other is None else int(other)
        e_xy = [(o13.COL_X[1], o13.ROW_Y[1])] * r.frames
        new = fixed + o13.answer_cells(sym, st, color, e_xy, dy)
        r.answer = {**r.answer, "style": st, "dy": dy}
    else:
        st = style or r.scene["style_to"]
        sc = r.scene["scale_to"] if other is None else str(other)
        new = o14.answer_cells(sym, r.scene["style_from"], st, r.scene["scale_from"], sc, color)
        r.answer = {**r.answer, "style": st, "scale": sc}
    at = next(i for i, e in enumerate(r.entities) if e.id.startswith(("cell_E", "cell_F")))
    head = [e for e in keep if r.entities.index(e) < at]
    tail = [e for e in keep if r.entities.index(e) > at]
    r.entities = head + new + tail
    return r


@lru_cache(maxsize=1024)
def emulated(symbol: str, s: float, style: str) -> tuple[float, int]:
    """(ink pixels, box side) of ``symbol`` at half-size ``s`` as the generator draws it.

    Filled: the symbol's fill (crescent: outer disc minus inner disc). Outline styles: the
    union over the drawn primitives of an inside stroke of the class width (each primitive
    minus its erosion), so compound symbols carry their internal seams. (PIL's own
    ``polygon(width=...)`` misreads 15 of 200 polygon answers by one class: its joins add
    ink unevenly on diagonal edges.)
    """
    fill = o13.fill_region(symbol, s)
    if style == "filled":
        ink = fill
    else:
        ink = np.zeros_like(fill)
        for p in o13.primitives(symbol, s):
            m = o13._prim_mask(*p, o13.win_for(s))
            ink |= m & (1 - o13._erode(m, o13.WIDTH[style]))
        if symbol not in o13.NESTED:
            ink &= fill
    ys, xs = np.nonzero(fill)
    side = int(round((max(xs.max() - xs.min(), ys.max() - ys.min()) + 1) / o13.SS))
    return float(ink.sum()) / o13.SS**2, side


def coverage(img: np.ndarray, rec: TaskRecord) -> np.ndarray:
    """Per-pixel ink (0-1) along background -> the clip colour; the black arrows excluded."""
    bg = np.asarray(rec.background, np.float32)
    col = np.asarray(rec.entity("cell_D").color, np.float32)
    v = col - bg
    x = img.astype(np.float32)
    cov = np.clip((x - bg) @ v / float(v @ v), 0.0, 1.0)
    black = np.linalg.norm(x, axis=-1) < np.linalg.norm(x - col, axis=-1)
    if np.linalg.norm(col) > 120:  # a dark clip colour cannot be told from the arrows
        cov[black] = 0.0
    return cov


def window(cov: np.ndarray, x0: int, x1: int, y0: int, y1: int) -> np.ndarray:
    out = np.zeros_like(cov)
    out[max(y0, 0) : y1, max(x0, 0) : x1] = cov[max(y0, 0) : y1, max(x0, 0) : x1]
    return out


def cells(rec: TaskRecord, frame: int) -> list[dict]:
    """Every shape cell drawn on ``frame``: symbol, half-size, style, centre, box half-extent."""
    out = []
    for e in rec.entities:
        if e.kind != "analogy_shape" or not e.track[frame].get("visible", True):
            continue
        s = e.attrs.get("half", o13.HALF)
        if e.id == "cell_E" and rec.family == "O-14":
            s = o14.e_half(e.attrs["scale_from"], e.attrs["scale"], frame)
        st = e.track[frame]
        out.append(
            {"id": e.id, "symbol": e.attrs["symbol"], "half": s, "style": e.attrs["style"],
             "x": st["x"], "y": st["y"], "ext": 1.4 * s + 6}
        )  # fmt: skip
    return out


def cell_ink(cov: np.ndarray, c: dict) -> float:
    x, y, h = int(c["x"]), int(c["y"]), int(c["ext"])
    return float(window(cov, x - h, x + h + 1, y - h, y + h + 1).sum())


def calibrate(rows: list[tuple[TaskRecord, np.ndarray]]) -> dict[tuple[str, str], float]:
    """Source / model ink per (symbol, style), from the example and query cells (A, B, C, D)
    on first frames, never from an answer cell. The generator's polygon strokes are thinner
    than its rectangle and ellipse strokes (a 4 px diamond outline is a 3 px horizontal run,
    about 2 px across), so one stroke model cannot serve every symbol."""
    obs: dict[tuple[str, str], list[float]] = {}
    for rec, first in rows:
        cov = coverage(first, rec)
        for c in cells(rec, 0):
            if c["id"] not in ("cell_A", "cell_B", "cell_C", "cell_D"):
                continue
            model = emulated(c["symbol"], round(c["half"], 2), c["style"])[0]
            obs.setdefault((c["symbol"], c["style"]), []).append(cell_ink(cov, c) / model)
    return {k: float(np.median(v)) for k, v in obs.items()}


def read_style(cal: dict, sym: str, s: float, ink: float) -> str:
    """The style whose calibrated model ink is nearest (log ratio) to ``ink``."""

    def cost(style: str) -> float:
        model = emulated(sym, round(s, 2), style)[0] * cal.get((sym, style), 1.0)
        return abs(np.log(max(ink, 1.0) / model))

    return min(STYLES, key=cost)


def readout(rec: TaskRecord, last: np.ndarray, cal: dict) -> dict:
    """The answer read from the source's last frame."""
    cov = coverage(last, rec)
    sym = rec.entity("cell_D").attrs["symbol"]
    if rec.family == "O-13":
        # C and F are B and E shifted by the same dy, so the ink centroid of the right
        # column minus that of the middle column is dy, whichever way the rows move.
        mid = window(cov, 360, 595, 150, 900)
        right = window(cov, 650, 900, 120, 920)
        ys = np.arange(cov.shape[0])[:, None]
        dy = float((right * ys).sum() / right.sum() - (mid * ys).sum() / mid.sum())
        e = {"x": o13.COL_X[1], "y": o13.ROW_Y[1], "ext": 1.4 * o13.HALF + 6}
        style = read_style(cal, sym, o13.HALF, cell_ink(cov, e))
        return {"style": style, "dy": min(SHIFTS, key=lambda v: abs(v - dy)), "dy_px": dy}
    cx, cy = int(o14.COL_X[2]), int(o14.ROW_Y[1])
    f = window(cov, cx - 145, cx + 145, cy - 125, cy + 125)
    ys, xs = np.nonzero(f > 0.5)
    side = int(max(xs.max() - xs.min(), ys.max() - ys.min()) + 1)
    scale = min(SCALES, key=lambda s: abs(emulated(sym, o14.half(s), "filled")[1] - side))
    style = read_style(cal, sym, o14.half(scale), float(f.sum()))
    return {"style": style, "scale": scale, "side_px": side}


def _one(args: tuple) -> dict:
    clip, video, final, run_g1, cal = args
    rec = adapters.build(clip)
    last = np.asarray(Image.open(final).convert("RGB"))
    got = readout(rec, last, cal)
    truth = {"style": rec.answer["style"]}
    wrong: list[tuple[str | None, object]] = [(s, None) for s in wrong_styles(truth["style"])]
    if rec.family == "O-13":
        truth["dy"] = rec.answer["dy"]
        wrong += [(None, v) for v in neighbours(SHIFTS, truth["dy"])]
    else:
        truth["scale"] = rec.answer["scale"]
        wrong += [(None, v) for v in neighbours(SCALES, truth["scale"])]
    alike = "diamond_answer_weight_drawn_alike" in rec.flags

    def same(a: str, b: str) -> bool:
        # The source draws a diamond's thin and 4 px outlines alike (adapter flag).
        return a == b or (alike and {a, b} == {"thin_outline", "outline"})

    wrong = [(s, v) for s, v in wrong if s is None or not same(s, truth["style"])]
    ok = all(same(got[k], v) if k == "style" else got[k] == v for k, v in truth.items())
    rejected = all(
        not same(got["style"], s)
        if s is not None
        else got["dy" if rec.family == "O-13" else "scale"] != v
        for s, v in wrong
    )
    out = {
        "clip": clip.clip_id,
        "answer": truth,
        "readout": got,
        "readout_ok": ok,
        "wrong_rejected_by_readout": rejected,
    }
    if run_g1:
        out["g1_wrongly_passed"] = {
            f"{s or v}": check_clip(with_answer(rec, s, v), video).passed for s, v in wrong
        }
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["O-13", "O-14"])
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--g1-limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cv2.setNumThreads(1)
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    cal = calibrate(
        [
            (
                adapters.build(clips[i]),
                np.asarray(Image.open(root / i / "first_frame.png").convert("RGB")),
            )
            for i in ids
            if i in clips
        ]
    )
    jobs = [
        (clips[i], root / i / "ground_truth.mp4", root / i / "final_frame.png", n < a.g1_limit, cal)
        for n, i in enumerate(ids)
        if i in clips
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    g1 = [r["g1_wrongly_passed"] for r in rows if "g1_wrongly_passed" in r]
    passed: dict[str, int] = {}
    for x in g1:
        for k, v in x.items():
            passed[k] = passed.get(k, 0) + int(v)
    report = {
        "family": a.family,
        "clips": len(rows),
        "readout_correct": sum(r["readout_ok"] for r in rows),
        "wrong_answers_rejected_by_readout": sum(r["wrong_rejected_by_readout"] for r in rows),
        "g1_wrong_answer_records": sum(len(x) for x in g1),
        "g1_wrongly_passed": sum(sum(x.values()) for x in g1),
        "g1_wrongly_passed_by_answer": {k: v for k, v in passed.items() if v},
        "readout_misses": [r for r in rows if not r["readout_ok"]],
        "calibration": {f"{k[0]}/{k[1]}": round(v, 3) for k, v in sorted(cal.items())},
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.family}-answer-control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "readout_misses"}))


if __name__ == "__main__":
    main()
