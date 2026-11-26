"""Track O-47's blank path from source videos for clips whose route the parameters leave open.

The O-47 parameters give the start and target layouts and the move count N, not the moves.
When only one N-move walk (no immediate undo) solves the board the route follows from the
parameters (``adapters.o47.walks``); otherwise the generator picked one at random and the
route is read from the video. The board is read only at the modelled rest frames (0 and
``10 + 6 k``): a cell is empty when < 5 % of its central 80 % is tile-coloured (saturation
> 60), occupied when > 60 %; every rest frame must show exactly one empty cell. A tracked
path is kept only if it is one of the clip's N-move walks.

Usage (local staged clips, or any root of ``<clip_id>/ground_truth.mp4``)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o47_track_routes.py \
        [--source outputs/omni-train/train-r1/source/O-47] [--all] [--workers 4]

Merges into ``src/think_gen/blender_train/adapters/data/o47_routes.json`` (tied clips only
unless ``--all``) and prints a summary (tracked, unique-route agreement, rejections).
"""

from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters import o47
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)
OUT = o47.ROUTES


def track(video: Path, n: int, moves: int) -> list[list[int]] | None:
    """Blank cell at every rest frame, or None if a rest frame is not a clean board."""
    cell = o47.cell_px(n)
    want = {0} | {o47.REST + o47.PER_MOVE * k + o47.SLIDE for k in range(moves)}
    cap = cv2.VideoCapture(str(video))
    path: list[list[int]] = []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i in want:
            g = frame[::2, ::2].astype(np.int16)
            sat = (g.max(-1) - g.min(-1)) > 60
            empty, full = [], 0
            for r in range(n):
                for c in range(n):
                    y0 = int((o47.B0 + (r + 0.1) * cell) / 2)
                    y1 = int((o47.B0 + (r + 0.9) * cell) / 2)
                    x0 = int((o47.B0 + (c + 0.1) * cell) / 2)
                    x1 = int((o47.B0 + (c + 0.9) * cell) / 2)
                    share = float(sat[y0:y1, x0:x1].mean())
                    if share < 0.05:
                        empty.append([r, c])
                    elif share > 0.6:
                        full += 1
            if len(empty) != 1 or full != n * n - 1:
                cap.release()
                return None
            path.append(empty[0])
        i += 1
    cap.release()
    return path if len(path) == moves + 1 else None


def _one(job: tuple[SourceClip, Path, bool]) -> dict:
    clip, video, every = job
    cv2.setNumThreads(1)
    p = clip.parameters
    n, moves = int(p["size"]), int(p["solution_length"])
    start, goal = o47.layouts(p)
    ws = o47.walks(start, goal, n, moves)
    out = {"clip_id": clip.clip_id, "walks": len(ws)}
    if len(ws) <= 1 and not every:
        return out
    path = track(video, n, moves)
    if path is None:
        out["status"] = "unreadable"
    elif [tuple(c) for c in path] not in ws:
        out["status"] = "not_a_walk"
    else:
        out["status"] = "ok"
        out["path"] = path
        out["agrees_with_unique"] = len(ws) == 1 and [tuple(c) for c in path] == ws[0]
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source/O-47"))
    ap.add_argument("--all", action="store_true", help="also track clips with a unique route")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ids = {p.name for p in a.source.iterdir() if (p / "ground_truth.mp4").exists()}
    jobs = [
        (c, a.source / c.clip_id / "ground_truth.mp4", a.all) for c in iter_family("O-47", ids=ids)
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    table = json.loads(OUT.read_text()) if OUT.exists() else {}
    for r in rows:
        if r.get("status") == "ok" and r["walks"] > 1:
            table[r["clip_id"]] = r["path"]
    OUT.write_text(json.dumps(dict(sorted(table.items())), separators=(",", ":")) + "\n")
    summary = {
        "clips": len(rows),
        "tied": sum(r["walks"] > 1 for r in rows),
        "tracked_ok": sum(r.get("status") == "ok" for r in rows),
        "unreadable": sum(r.get("status") == "unreadable" for r in rows),
        "not_a_walk": sum(r.get("status") == "not_a_walk" for r in rows),
        "unique_checked": sum(r["walks"] == 1 and "status" in r for r in rows),
        "unique_agree": sum(bool(r.get("agrees_with_unique")) for r in rows),
        "table_size": len(table),
    }
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
