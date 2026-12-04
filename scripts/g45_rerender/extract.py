"""Recover the G-45 key-door maze state from each abstract ground-truth video.

Everything the Blender scene needs is measured from the bench clip itself: the 13x13
wall grid, every key (filled diamond) and door (hollow square) by colour and cell, the
agent centroid in every frame, the frame at which a key leaves the floor for good, and
the door that contains the agent in the final frame.

Run with the repo venv (needs cv2 + numpy):
    .venv/bin/python scripts/g45_rerender/extract.py
"""

import hashlib
import json
import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
BENCH = REPO / "outputs/bench500/vbvr-bench/In-Domain_50/G-45_key_door_matching_data-generator"
OUT = REPO / "outputs/g45-rerender-20260924/work"
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]
GRID = 13
COLOURS = {"red": (255, 0, 0), "yellow": (255, 255, 0), "blue": (0, 0, 255), "green": (0, 255, 0)}


def hue_masks(frame_bgr: np.ndarray) -> dict[str, np.ndarray]:
    """Return boolean masks of saturated red / yellow / blue / green pixels."""
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1], hsv[..., 2]
    sat = (s > 150) & (v > 150)
    return {
        "red": sat & ((h < 10) | (h > 170)),
        "yellow": sat & (h >= 20) & (h <= 40),
        "green": sat & (h >= 50) & (h <= 75),
        "blue": sat & (h >= 105) & (h <= 135),
    }


def read_frames(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode every frame of a video."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    return frames, fps


def cell_slices(size: int) -> list[tuple[int, int]]:
    """Pixel [start, stop) bounds of each of the GRID cells along one axis."""
    edges = np.round(np.linspace(0, size, GRID + 1)).astype(int)
    return [(int(edges[i]), int(edges[i + 1])) for i in range(GRID)]


def extract(sample: str) -> dict:
    """Measure one sample's maze, items and agent trajectory."""
    src = BENCH / sample / "ground_truth.mp4"
    frames, fps = read_frames(src)
    first = frames[0]
    height, width = first.shape[:2]
    rows, cols = cell_slices(height), cell_slices(width)
    cell = width / GRID
    gray = cv2.cvtColor(first, cv2.COLOR_BGR2GRAY)
    blocked = [
        [bool(gray[r0 + 8 : r1 - 8, c0 + 8 : c1 - 8].mean() < 60) for (c0, c1) in cols]
        for (r0, r1) in rows
    ]
    masks0 = hue_masks(first)
    items = []
    for ri, (r0, r1) in enumerate(rows):
        for ci, (c0, c1) in enumerate(cols):
            for name in ("red", "yellow", "blue"):
                m = masks0[name][r0:r1, c0:c1]
                n = int(m.sum())
                if n < 80:
                    continue
                ys, xs = np.nonzero(m)
                centre_fill = float(
                    m[
                        m.shape[0] // 2 - 6 : m.shape[0] // 2 + 6,
                        m.shape[1] // 2 - 6 : m.shape[1] // 2 + 6,
                    ].mean()
                )
                kind = "key" if centre_fill > 0.5 else "door"
                items.append(
                    {
                        "kind": kind,
                        "colour": name,
                        "cell": [ri, ci],
                        "pixels": n,
                        "center_px": [float(c0 + xs.mean()), float(r0 + ys.mean())],
                        "bbox_px": [
                            int(c0 + xs.min()),
                            int(r0 + ys.min()),
                            int(xs.max() - xs.min() + 1),
                            int(ys.max() - ys.min() + 1),
                        ],
                    }
                )
    # Agent trajectory: centroid of the green disc in every frame.
    path = []
    for fr in frames:
        g = hue_masks(fr)["green"]
        ys, xs = np.nonzero(g)
        path.append([float(xs.mean()), float(ys.mean())] if len(xs) else None)
    assert all(p is not None for p in path), f"{sample}: agent missing in some frame"
    path_cells = [[int(p[1] // cell), int(p[0] // cell)] for p in path]
    for rc in path_cells:
        assert not blocked[rc[0]][rc[1]], f"{sample}: agent inside a wall cell {rc}"
    # Key pickup: first frame after which the key's own colour pixels stay gone.
    for it in items:
        r0, r1 = rows[it["cell"][0]]
        c0, c1 = cols[it["cell"][1]]
        counts = [int(hue_masks(fr)[it["colour"]][r0:r1, c0:c1].sum()) for fr in frames]
        present = [c > 0.4 * it["pixels"] for c in counts]
        it["present"] = present
        last_present = max(i for i, p in enumerate(present) if p)
        it["pickup_frame"] = None if last_present == len(frames) - 1 else last_present + 1
        it["occluded_frames"] = [i for i, p in enumerate(present) if not p and i <= last_present]
    final_cell = path_cells[-1]
    target = [it for it in items if it["kind"] == "door" and it["cell"] == final_cell]
    picked = [it for it in items if it["kind"] == "key" and it["pickup_frame"] is not None]
    prompt = (BENCH / sample / "prompt.txt").read_text().strip()
    prompt_colour = next(
        c for c in ("Red", "Yellow", "Blue", "Green") if f"Find the {c} key" in prompt
    )
    for it in items:
        it.pop("present")
    return {
        "family": "G-45",
        "sample": sample,
        "source": str(src.relative_to(REPO)),
        "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "width": width,
        "height": height,
        "fps": fps,
        "frames": len(frames),
        "grid": GRID,
        "cell_px": cell,
        "blocked": blocked,
        "items": items,
        "agent_path_px": path,
        "agent_path_cells": path_cells,
        "final_cell": final_cell,
        "target_door_colour": target[0]["colour"] if target else None,
        "picked_keys": [
            {"colour": it["colour"], "pickup_frame": it["pickup_frame"]} for it in picked
        ],
        "prompt": prompt,
        "prompt_colour": prompt_colour.lower(),
    }


def main() -> None:
    """Extract all five samples and write work/<sample>/scene.json."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for s in SAMPLES:
        d = extract(s)
        out = OUT / s
        out.mkdir(parents=True, exist_ok=True)
        (out / "scene.json").write_text(json.dumps(d, indent=1))
        keys = [
            (i["colour"], i["cell"], i["pickup_frame"], i["occluded_frames"])
            for i in d["items"]
            if i["kind"] == "key"
        ]
        doors = [(i["colour"], i["cell"]) for i in d["items"] if i["kind"] == "door"]
        logger.info(
            "%s frames=%d fps=%.1f prompt=%s target_door=%s final=%s keys=%s doors=%s",
            s,
            d["frames"],
            d["fps"],
            d["prompt_colour"],
            d["target_door_colour"],
            d["final_cell"],
            keys,
            doors,
        )


if __name__ == "__main__":
    main()
