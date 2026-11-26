"""Calibrate G-41's printed cost numbers (glyph outlines) from source first frames.

The parameters give each cell's cost (10..50) but not how the source draws it. This script
crops every cell of the staged first frames that the agent does not cover, thresholds the
dark glyph pixels, checks that every occurrence of a value draws the same mask (relative to
its cell centre), and stores one outline set per value: outer contours and holes, in canvas
px relative to the cell centre. Writes ``adapters/data/g41_digits.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g41_calibrate_digits.py [--clips 40]
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)
SOURCE = Path("outputs/omni-train/train-r1/source/G-41")
OUT = Path("src/think_gen/blender_train/adapters/data/g41_digits.json")
CELL = 256
DARK = 200  # channel sum below which a pixel is glyph ink (ink ~0, white ~754, green ~330)


def glyph_mask(im: np.ndarray, r: int, c: int) -> np.ndarray:
    """Dark-pixel mask of one cell (inset 4 px, so grid lines are excluded)."""
    cell = im[r * CELL + 4 : (r + 1) * CELL - 4, c * CELL + 4 : (c + 1) * CELL - 4]
    return cell.astype(int).sum(-1) < DARK


def contours(mask: np.ndarray) -> dict[str, list[list[list[float]]]]:
    """Outer contours and holes of a glyph mask, relative to the cell centre."""
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    outer, holes = [], []
    off = CELL / 2 - 4
    for k, cnt in enumerate(cs):
        ap = cv2.approxPolyDP(cnt, 0.6, True).reshape(-1, 2).astype(float)
        # Vertices on boundary pixel centres, as PIL's polygon fill expects.
        pts = [[round(x - off, 2), round(y - off, 2)] for x, y in ap]
        (holes if hier[0][k][3] >= 0 else outer).append(pts)
    return {"outer": outer, "holes": holes}


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", type=int, default=40)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    masks: dict[int, list[np.ndarray]] = {}
    for d in sorted(SOURCE.iterdir())[: a.clips]:
        p = json.loads((d / "params.json").read_text())["parameters"]
        im = cv2.cvtColor(cv2.imread(str(d / "first_frame.png")), cv2.COLOR_BGR2RGB)
        for r in range(4):
            for c in range(4):
                if (r, c) == (0, 0):
                    continue  # the agent covers the start cell's number on frame 0
                masks.setdefault(p["grid"][r][c], []).append(glyph_mask(im, r, c))
    out = {"cell_px": CELL, "dark_sum": DARK, "values": {}}
    for v, ms in sorted(masks.items()):
        ref = ms[0]
        diffs = [int((m ^ ref).sum()) for m in ms]
        ys, xs = np.nonzero(ref)
        out["values"][str(v)] = contours(ref)
        out["values"][str(v)]["occurrences"] = len(ms)
        out["values"][str(v)]["max_xor_px"] = max(diffs)
        logger.info(
            "%d: %d occurrences, max xor %d px, bbox x %d..%d y %d..%d (cell-centred)",
            v, len(ms), max(diffs), xs.min() - 124, xs.max() - 124, ys.min() - 124, ys.max() - 124,
        )  # fmt: skip
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    logger.info("wrote %s", OUT)


if __name__ == "__main__":
    main()
