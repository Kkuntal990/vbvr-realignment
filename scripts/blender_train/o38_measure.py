"""O-38 drawing measurement (2026-11-22): foreground boxes of isolated objects vs ``size``.

Run from the worktree root: ``.venv/bin/python scripts/blender_train/o38_measure.py``.
Printed fits back the constants in ``adapters/o38.py`` (fade timing: see its docstring).
"""

import collections
import json
from pathlib import Path

import numpy as np
from PIL import Image

root = Path("outputs/omni-train/train-r1/source/O-38")
geo = collections.defaultdict(list)
bgs = collections.Counter()
for d in sorted(root.iterdir())[:80]:
    p = json.load(open(d / "params.json"))["parameters"]
    f0 = np.asarray(Image.open(d / "first_frame.png").convert("RGB")).astype(int)
    bgs[tuple(f0[0, 0])] += 1
    for o in p["objects"]:
        cx, cy = o["center"]
        s = o["size"]
        others = [
            q
            for q in p["objects"]
            if q is not o
            and abs(q["center"][0] - cx) < (q["size"] + s) + 10
            and abs(q["center"][1] - cy) < (q["size"] + s) + 10
        ]
        if others:
            continue
        R = s + 8
        x0, y0 = max(0, cx - R), max(0, cy - R)
        x1, y1 = min(1024, cx + R + 1), min(1024, cy + R + 1)
        if x0 == 0 or y0 == 0 or x1 == 1024 or y1 == 1024:
            continue
        w = f0[y0:y1, x0:x1]
        fg = np.linalg.norm(w - np.array([251, 254, 251]), axis=-1) > 60
        ys, xs = np.nonzero(fg)
        dark = w.sum(-1) < 150
        geo[o["type"]].append(
            (
                s,
                xs.max() - xs.min() + 1,
                ys.max() - ys.min() + 1,
                (xs.max() + xs.min()) / 2 + x0 - cx,
                (ys.max() + ys.min()) / 2 + y0 - cy,
                fg.sum(),
                (ys.min() + y0 - cy),
                ys.max() + y0 - cy,
            )
        )
print(bgs)
for t, v in geo.items():
    v = np.array(v, float)
    s = v[:, 0]
    print(t, len(v))
    for i, n in [(1, "W"), (2, "H")]:
        A = np.vstack([s, np.ones_like(s)]).T
        k, b = np.linalg.lstsq(A, v[:, i], rcond=None)[0]
        print(
            "  ",
            n,
            "= %.3f s + %.2f" % (k, b),
            "resid max",
            np.abs(A @ [k, b] - v[:, i]).max().round(2),
        )
    print(
        "   cx off",
        np.median(v[:, 3]),
        "cy off",
        np.median(v[:, 4]),
        "area/s^2",
        np.median(v[:, 5] / s**2).round(3),
        "top/s",
        np.median(v[:, 6] / s).round(3),
        "bot/s",
        np.median(v[:, 7] / s).round(3),
    )
