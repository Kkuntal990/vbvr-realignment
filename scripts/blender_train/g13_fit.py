"""Check the G-13 / G-16 route and timing rules against tracked source clips.

Tracks the orange agent in every ``ground_truth.mp4`` under ``--source/<family>`` (the
staged clips) or ``--videos`` (any directory, e.g. the balanced-100k clips copied from
``/outputs/vbvr``), maps its centroid to the cell it passes through (within 6 px of a cell
centre), and compares the cell sequence and the frame count with the adapter's record.
This is the evidence for the route rules in ``adapters/g13.py`` and ``adapters/g16.py``.

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g13_fit.py --family G-16 \
        [--videos DIR] [--workers 3]
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.params import clip_id_from_video, iter_family

logger = logging.getLogger(__name__)
CELL = 102


def track(path: Path) -> tuple[int, list[list[int]]]:
    """(frame count, agent cell sequence) of one source clip."""
    cap = cv2.VideoCapture(str(path))
    n, seq = 0, []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        n += 1
        im = f[::2, ::2].astype(np.int16)  # BGR at 512^2
        m = (im[..., 2] > 220) & (im[..., 1] > 130) & (im[..., 1] < 195) & (im[..., 0] < 60)
        ys, xs = np.nonzero(m)
        if len(xs) < 20:
            continue
        x, y = xs.mean() * 2 + 0.5, ys.mean() * 2 + 0.5
        c = [round((x - CELL / 2) / CELL), round((y - CELL / 2) / CELL)]
        near = abs(x - CELL / 2 - CELL * c[0]) < 6 and abs(y - CELL / 2 - CELL * c[1]) < 6
        if near and (not seq or seq[-1] != c):
            seq.append(c)
    cap.release()
    return n, seq


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True)
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--videos", type=Path)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.videos or a.source / a.family
    vids = {clip_id_from_video(str(p)): p for p in sorted(root.rglob("ground_truth.mp4"))}
    with ProcessPoolExecutor(a.workers) as ex:
        tracked = dict(zip(vids, ex.map(track, vids.values(), chunksize=8)))
    stats: Counter = Counter()
    bad: dict[str, dict] = {}
    for clip in iter_family(a.family, ids=set(vids)):
        rec = adapters.build(clip)
        n, seq = tracked[clip.clip_id]
        ok_route = rec.answer["route"] == seq
        ok_frames = rec.frames == n
        stats["route"] += ok_route
        stats["frames"] += ok_frames
        stats["clips"] += 1
        if not (ok_route and ok_frames):
            bad[clip.clip_id] = {"frames": [rec.frames, n], "route_ok": ok_route}
    print(json.dumps({"family": a.family, **stats, "mismatch": bad}, indent=1))


if __name__ == "__main__":
    main()
