"""Read O-29 merge frames from source videos into ``adapters/data/o29_merges.json``.

The generator's per-leg timing is not in the parameters on about a quarter of the clips
(see ``adapters/o29.py``), so each clip's merge frames are read from its video: red cluster
A (255, 50, 50) is segmented per frame and a merge is a frame where A's red-pixel centroid
jumps by more than ``JUMP_PX`` while its red area grows by more than ``GROW_PX`` (the
target turns red and A is re-laid out at the target's centre) or changes by more than
``CLIP_PX`` (a merged grid laid out at a target near the canvas edge is clipped by it). A
clip is accepted only when the number of jumps equals the number of merge steps and the
clip ends ``HOLD_END`` frames after the last one; otherwise it is reported and left to the
rule.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o29_track.py \
        [--source outputs/omni-train/train-r1/source] [--workers 4] [--merge]

``--source`` is a folder of ``<clip id>/ground_truth.mp4`` (+ ``params.json``); ``--merge``
adds to an existing table instead of replacing it.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters import o29

logger = logging.getLogger(__name__)
JUMP_PX = 40.0
GROW_PX = 300
CLIP_PX = 1500
RED_TOL = 45.0


def track(video: Path) -> tuple[int, list[tuple[float, float, int]]]:
    """(frame count, per-frame (x, y, area) of the red pixels)."""
    cap = cv2.VideoCapture(str(video))
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32)
        m = np.linalg.norm(rgb - np.asarray(o29.RED, np.float32), axis=-1) < RED_TOL
        ys, xs = np.nonzero(m)
        out.append(
            (
                float(xs.mean()) if len(xs) else -1.0,
                float(ys.mean()) if len(xs) else -1.0,
                int(m.sum()),
            )
        )
    cap.release()
    return len(out), out


def merges(tr: list[tuple[float, float, int]]) -> list[int]:
    """Frames where A's centroid jumps and its area grows."""
    return [
        i
        for i in range(1, len(tr))
        if math.hypot(tr[i][0] - tr[i - 1][0], tr[i][1] - tr[i - 1][1]) > JUMP_PX
        and (tr[i][2] - tr[i - 1][2] > GROW_PX or abs(tr[i][2] - tr[i - 1][2]) > CLIP_PX)
    ]


def one(d: Path) -> dict:
    """Track one staged clip directory."""
    cv2.setNumThreads(1)
    p = json.loads((d / "params.json").read_text())["parameters"]
    n, tr = track(d / "ground_truth.mp4")
    m = merges(tr)
    ok = len(m) == len(p["merge_sequence"]) and m and n == m[-1] + o29.HOLD_END
    return {"clip": d.name, "frames": n, "merges": m, "ok": bool(ok),
            "rule": o29.merges_from_legs(o29.rule_legs(p))}  # fmt: skip


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "O-29" if (a.source / "O-29").is_dir() else a.source
    dirs = sorted(d for d in root.iterdir() if (d / "ground_truth.mp4").exists())
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, dirs))
    table = {}
    if a.merge and o29.DATA.exists():
        table = json.loads(o29.DATA.read_text())["merges"]
    bad = [r for r in rows if not r["ok"]]
    for r in rows:
        if r["ok"]:
            table[r["clip"]] = r["merges"]
    same = sum(r["ok"] and r["merges"] == r["rule"] for r in rows)
    o29.DATA.parent.mkdir(parents=True, exist_ok=True)
    o29.DATA.write_text(
        json.dumps(
            {
                "source": "red-centroid jumps in the ground-truth video "
                "(scripts/blender_train/o29_track.py)",
                "merges": dict(sorted(table.items())),
            },
            indent=0,
        )
        + "\n"
    )
    logger.info(
        "%d clips: %d tracked, %d equal the rule, %d rejected %s",
        len(rows), len(rows) - len(bad), same, len(bad),
        [(r["clip"], r["frames"], r["merges"]) for r in bad][:10],
    )  # fmt: skip


if __name__ == "__main__":
    main()
