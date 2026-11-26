"""Fit each G-194 ring's position along its start -> centre line on every source frame.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g194_track.py [--limit 20]

For every frame and ring, searches t in [0, 1] (201 steps) for the circle of the recorded
radius centred at ``start + t * (centre - start)`` whose outline pixels best match the ring
colour, and compares t with the adapter's timing model (:func:`adapters.g194.progress`).
Prints the per-clip worst |t - model| and the frames where it occurs.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters.g194 import CENTRE, FRAMES, progress

logger = logging.getLogger(__name__)


def fit(frame: np.ndarray, r: float, start: np.ndarray, color: np.ndarray) -> float:
    """Best t for one ring on one frame (outline sampled 3.5 px inside the radius)."""
    th = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    best = (-1.0, 0.0)
    for t in np.linspace(0, 1, 201):
        c = start + t * (np.asarray(CENTRE) - start)
        xs = (c[0] + (r - 3.5) * np.cos(th)).round().astype(int)
        ys = (c[1] + (r - 3.5) * np.sin(th)).round().astype(int)
        ok = (xs >= 0) & (xs < 1024) & (ys >= 0) & (ys < 1024)
        score = float((np.linalg.norm(frame[ys[ok], xs[ok]] - color, axis=1) < 60).mean())
        if score > best[0]:
            best = (score, float(t))
    return best[1]


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cv2.setNumThreads(1)
    root = a.source / "G-194"
    for cid in sorted(p.name for p in root.iterdir())[: a.limit]:
        p = json.loads((root / cid / "params.json").read_text())["parameters"]
        cap = cv2.VideoCapture(str(root / cid / "ground_truth.mp4"))
        frames = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32))
        worst = (0.0, -1, "")
        for name in ("outer", "inner"):
            r = float(p[f"{name}_radius"])
            s = np.asarray(p[f"{name}_start_position"], float)
            col = np.asarray(p[f"{name}_color"], float)
            for f, fr in enumerate(frames):
                err = abs(fit(fr, r, s, col) - progress(f))
                if err > worst[0]:
                    worst = (err, f, name)
        logger.info("%s frames=%d (model %d) worst |t-model|=%.3f at frame %d (%s)",
                    cid, len(frames), FRAMES, *worst)  # fmt: skip


if __name__ == "__main__":
    main()
