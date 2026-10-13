"""G-13: the forklift's turns on the spot are taken from the build, the rest stays Omni's.

The raw Omni passes of the forklift videos keep the route to a few pixels, but while the truck
pivots on the spot Omni warps it for a few frames (worst on the yellow bays, whose paint its
yellow body merges with). The build's own forklift is the same photographed cut-out turning
rigidly, so in the frames of a pivot (the centre stands still and the build's picture of the
truck changes) a round patch about the truck is the build's, toned to the Omni frame around it,
fading in and out over two frames. Everything else is the Omni pass.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_turns.py G-13/00000:draw2 ...
"""

from __future__ import annotations

import json
import sys

import numpy as np

from think_gen.omni_photoreal import prepare, restage

RADIUS = 50  # px about the forklift's centre that the build supplies during a pivot
FEATHER = 9
RAMP = (1.0, 0.7, 0.35)  # weight on a pivot frame, and one and two frames away from one


def crisp(item: str, name: str) -> dict:
    """Write ``draws/<name>.turns.mp4`` from ``draws/<name>.mp4`` and the composite."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    mine = restage.read_frames(folder / "draws" / f"{name}.mp4")
    built = restage.read_frames(folder / "design" / "composite.mp4")
    count = min(len(mine), len(built), len(report["centres"]))
    centres = np.array(report["centres"][:count], float)
    yy, xx = np.mgrid[0 : built[0].shape[0], 0 : built[0].shape[1]].astype(np.float32)
    pivot = np.zeros(count, bool)
    for k in range(1, count - 1):
        if np.hypot(*(centres[k + 1] - centres[k - 1])) > 1.0:
            continue
        x, y = centres[k].astype(int)
        box = (slice(max(y - RADIUS, 0), y + RADIUS), slice(max(x - RADIUS, 0), x + RADIUS))
        change = np.abs(built[k + 1][box].astype(np.float32) - built[k - 1][box]).mean()
        pivot[k] = change > 1.2
    weight = np.zeros(count, np.float32)
    for k in np.flatnonzero(pivot):
        for step, value in enumerate(RAMP):
            for j in (k - step, k + step):
                if 0 <= j < count:
                    weight[j] = max(weight[j], value)
    frames = []
    for k in range(count):
        if weight[k] == 0:
            frames.append(mine[k])
            continue
        distance = np.hypot(xx - centres[k][0], yy - centres[k][1])
        disc = np.clip((RADIUS - distance) / FEATHER, 0, 1)[..., None] * weight[k]
        ring = (distance > RADIUS) & (distance < RADIUS + 14)
        a, b = mine[k].astype(np.float32), built[k].astype(np.float32)
        tone = a[ring].mean(axis=0) - b[ring].mean(axis=0)
        frames.append(np.clip(a * (1 - disc) + (b + tone) * disc, 0, 255).astype(np.uint8))
    prepare.write_video(frames, folder / "draws" / f"{name}.turns.mp4", restage.FPS)
    return {"item": item, "source": f"{name}.mp4", "pivot_frames": int(pivot.sum()),
            "frames_touched": int((weight > 0).sum()), "frames": count}  # fmt: skip


if __name__ == "__main__":
    for spec in sys.argv[1:]:
        which, draw = spec.split(":")
        print(crisp(which, draw))
