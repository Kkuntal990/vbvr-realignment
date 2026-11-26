"""Measure O-30 drawing and timing constants on the staged source clips.

Prints, per number of new books N, the median continuous move-start / move-end frame of
every book (fitted from the frames where its x lies strictly between start and end), the
frame of the final row re-layout and the clip length, plus the drawn-height factor. These
are the constants tabulated in ``adapters/o30.py``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o30_measure.py [--limit 200]
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.gate_g1 import decode


def components(frame: np.ndarray, color: list[int]) -> list[list[int]]:
    """Bounding boxes (x, y, w, h) of pixels within 50 RGB of ``color``."""
    m = np.linalg.norm(frame.astype(np.float32) - np.asarray(color, np.float32), axis=-1) < 50
    n, _, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4)
    return [[int(v) for v in st[i, :4]] for i in range(1, n) if st[i, 4] > 30]


def measure(d: Path) -> dict:
    """Per-book move phases, re-layout frame and frame count of one staged clip."""
    p = json.loads((d / "params.json").read_text())["parameters"]
    frames = decode(d / "ground_truth.mp4")
    new = [o for o in p["objects"] if o["type"] == "new"]
    ex = [o for o in p["objects"] if o["type"] == "existing"]
    e0 = [sorted(components(f, ex[0]["color"]))[0][0] for f in frames]
    relayout = [i for i in range(1, len(e0)) if e0[i] != e0[i - 1]]
    out = {"n": len(new), "frames": len(frames), "relayout": relayout, "books": []}
    boxes = [components(f, new[0]["color"]) for f in frames]
    for o in new:
        x0, x1, h = o["initial_center"][0], o["final_center"][0], 1.5 * o["height"]
        last, pts = x0, []
        for f, bs in enumerate(boxes):
            m = [b for b in bs if abs(b[3] - h) <= 7]
            if not m:
                continue
            b = min(m, key=lambda b: abs(b[0] + b[2] / 2 - last))
            last = b[0] + b[2] / 2
            if min(x0, x1) + 3 < last < max(x0, x1) - 3 and b[1] + b[3] <= 500:
                pts.append((f, last))
        if len(pts) >= 2:
            a, c = np.polyfit([q[0] for q in pts], [q[1] for q in pts], 1)
            out["books"].append([(x0 - c) / a, (x1 - c) / a])
        else:
            out["books"].append(None)
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source/O-30"))
    ap.add_argument("--limit", type=int, default=200)
    a = ap.parse_args()
    rows = [measure(d) for d in sorted(a.source.iterdir())[: a.limit]]
    by: dict = collections.defaultdict(list)
    for r in rows:
        for k, b in enumerate(r["books"]):
            if b is not None:
                by[(r["n"], k)].append(b)
    for (n, k), v in sorted(by.items()):
        v = np.asarray(v)
        print(f"N={n} book {k}: move start {np.median(v[:, 0]):.2f} end {np.median(v[:, 1]):.2f}"
              f" (n={len(v)})")  # fmt: skip
    for n in sorted({r["n"] for r in rows}):
        rs = [r for r in rows if r["n"] == n]
        print(f"N={n}: frames {collections.Counter(r['frames'] for r in rs)}, "
              f"relayout {collections.Counter(tuple(r['relayout']) for r in rs)}")  # fmt: skip


if __name__ == "__main__":
    main()
