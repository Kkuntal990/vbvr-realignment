"""Measure the G-9 target-outline colour per frame from staged source clips.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g9_measure.py [--n 40]

For every target shape the record's highlight band (``BAND_IN`` inside to ``BAND_OUT``
outside the edge) is rasterised, eroded as gate G1 erodes it, and the median source colour
inside it is taken per frame; the per-frame median over clips is what ``adapters/g9.py``
stores as ``HIGHLIGHT_RGB``, with the share of band pixels within 60 RGB of it.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters import g9
from think_gen.blender_train.gate_g1 import decode
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.raster import entity_mask


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--n", type=int, default=40)
    a = ap.parse_args()
    root = a.source / "G-9"
    ids = sorted(p.name for p in root.iterdir())[: a.n]
    per: dict[int, list[np.ndarray]] = {f: [] for f in range(g9.FRAMES)}
    near: dict[int, list[float]] = {f: [] for f in range(g9.FRAMES)}
    for clip in iter_family("G-9", ids=set(ids)):
        rec = g9.build(clip)
        frames = decode(root / clip.clip_id / "ground_truth.mp4")
        for e in rec.entities:
            if e.kind != "green_outline":
                continue
            m = entity_mask(rec, e, rec.frames - 1)
            if m.sum() > 400:  # gate G1 scores the 3 x 3 eroded mask
                m = cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
            for f, im in enumerate(frames):
                med = np.median(im[m], axis=0)
                per[f].append(med)
                near[f].append(
                    float((np.linalg.norm(im[m].astype(float) - med, axis=-1) <= 60).mean())
                )
    for f in range(g9.FRAMES):
        print(
            f,
            np.median(per[f], axis=0).round().astype(int).tolist(),
            "within-60 share min %.2f median %.2f" % (min(near[f]), np.median(near[f])),
        )


if __name__ == "__main__":
    main()
