"""Calibrate the O-12 shape library from source first frames.

The parameters name a symbol (``L_shape``, ``heart``, ...) and a scale (0.7-1.8) but not
its outline. For every symbol this extracts the outer contour of the top-left analogy cell
(always visible from frame 0) in staged source clips, normalises it by the clip's scale,
and keeps the median-area outline after checking that every observation agrees with it
(IoU >= 0.9 after normalisation). Writes
``src/think_gen/blender_train/adapters/data/o12_shapes.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/calibrate_o12_shapes.py
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)
OUT = Path("src/think_gen/blender_train/adapters/data/o12_shapes.json")
BY_FILL = {"crescent"}  # G1 2026-11-16: 8/10 crescent clips failed with outer contours


def contour(
    img: np.ndarray, cx: int, cy: int, color: list[int], by_fill: bool, half: int = 160
) -> np.ndarray | None:
    """Outer contour (canvas px, relative to centre) of the shape at (cx, cy).

    Default: everything that is not background (consistent for thin-armed symbols, whose
    anti-aliased arms a colour threshold loses). ``by_fill``: the shape's own fill colour,
    dilated 1 px, for symbols the source draws by over-painting (crescent: a disc covered by
    a background disc whose outline would otherwise close the contour into a full circle).
    """
    x0, y0 = max(0, cx - half), max(0, cy - half)
    win = img[y0 : cy + half, x0 : cx + half].astype(int)
    if by_fill:
        m = (np.linalg.norm(win - np.asarray(color), axis=-1) < 50).astype(np.uint8)
        m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    else:
        bg = img[5, 5].astype(int)
        m = (np.abs(win - bg).sum(-1) > 60).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None
    k = 1 + int(np.argmin([np.hypot(*(cen[i] - (cx - x0, cy - y0))) for i in range(1, n)]))
    cs, _ = cv2.findContours((lab == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    c = cv2.approxPolyDP(c, 1.0, True)[:, 0, :].astype(float)
    return c + [x0 - cx, y0 - cy]


def iou(a: np.ndarray, b: np.ndarray, size: int = 400) -> float:
    """IoU of two polygons drawn on a common canvas centred at the origin."""
    ma = np.zeros((size, size), np.uint8)
    mb = np.zeros((size, size), np.uint8)
    cv2.fillPoly(ma, [np.round(a + size / 2).astype(np.int32)], 1)
    cv2.fillPoly(mb, [np.round(b + size / 2).astype(np.int32)], 1)
    return float((ma & mb).sum() / max((ma | mb).sum(), 1))


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source/O-12"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    obs: dict[str, list[np.ndarray]] = {}
    for d in sorted(a.source.iterdir()):
        p = json.loads((d / "params.json").read_text())["parameters"]
        img = np.asarray(Image.open(d / "first_frame.png").convert("RGB"))
        for k in (0, 3):  # both rows' first cells are visible from frame 0
            o = p["objects"][k]
            c = contour(img, *o["center"], o["color"], o["symbol"] in BY_FILL)
            if c is not None:
                obs.setdefault(o["symbol"], []).append((o["scale"], c / o["scale"]))
    lib, report = {}, {}
    for sym, scaled in sorted(obs.items()):
        cs = [c for _, c in scaled]
        # The source outline is a fixed ~2 px at every scale, so dividing by scale inflates
        # small observations. Take the reference from the largest scale seen, where the
        # outline is relatively smallest (G1 2026-11-16: scale-1.8 outlines fell outside).
        top = max(sc for sc, _ in scaled)
        big = [c for sc, c in scaled if sc == top]
        areas = [cv2.contourArea(c.astype(np.float32)) for c in big]
        ref = big[int(np.argsort(areas)[len(areas) // 2])]
        ious = [iou(ref * 1.0, c) for c in cs]
        lib[sym] = [[round(float(x), 2), round(float(y), 2)] for x, y in ref]
        report[sym] = {
            "n": len(cs),
            "ref_scale": top,
            "min_iou": round(min(ious), 3),
            "points": len(ref),
        }
        logger.info("%-10s n=%3d min IoU %.3f points %d", sym, len(cs), min(ious), len(ref))
    bad = {s: r for s, r in report.items() if r["min_iou"] < 0.9}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"scale_1_polygons_px": lib, "calibration": report}, indent=1))
    if bad:
        logger.warning("inconsistent symbols (IoU < 0.9): %s", bad)


if __name__ == "__main__":
    main()
