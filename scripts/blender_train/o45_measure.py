"""O-45 number-row layout fit (2026-11-22): token advance + GAP[n], ink extent centred.

Run from ``outputs/omni-train/train-r1/source/O-45``:
``../../../../../.venv/bin/python ../../../../../scripts/blender_train/o45_measure.py``.
Prints (max ink-edge error px, GAP) per length; backs ``adapters/o45.number_layout``.
"""

import json
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def groups(m):
    cols = np.nonzero(m.any(0))[0]
    g = [[cols[0], cols[0]]]
    for x in cols[1:]:
        if x - g[-1][1] > 16:
            g.append([x, x])
        else:
            g[-1][1] = x
    return g


@lru_cache(None)
def ink(t, size):
    f = ImageFont.truetype(F, size)
    im = Image.new("L", (600, 300), 0)
    ImageDraw.Draw(im).text((300, 200), t, font=f, fill=255, anchor="ms")
    ys, xs = np.nonzero(np.asarray(im) > 128)
    return xs.min() - 300, xs.max() - 300, f.getlength(t)


data = []
for d in sorted(os.listdir(".")):
    p = json.load(open(f"{d}/params.json"))["parameters"]
    if p["objects"][0]["type"] != "number":
        continue
    vals = [str(o["value"]) for o in p["objects"]]
    for w in ["first", "final"]:
        toks = vals[:-1] + ["?"] if w == "first" else vals
        m = np.asarray(Image.open(f"{d}/{w}_frame.png").convert("L")) < 128
        g = groups(m)
        data.append((d, w, p["sequence_length"], toks, g))
for n, size in [(5, 72), (7, 72), (6, 54)]:
    best = None
    for gap in np.arange(30, 110, 0.25):
        errs = []
        mids = []
        for d, w, nn, toks, g in data:
            if nn != n:
                continue
            c = 0
            pos = []
            for i, t in enumerate(toks):
                a, b, adv = ink(t, size)
                if i:
                    c += adv + gap
                pos.append((c + a, c + b))
            mid = (pos[0][0] + pos[-1][1]) / 2
            gm = (g[0][0] + g[-1][1]) / 2
            mids.append(gm)
            errs.append(
                max(
                    max(abs(a - mid + gm - ga), abs(b - mid + gm - gb))
                    for (a, b), (ga, gb) in zip(pos, g)
                )
            )
        e = max(errs)
        if best is None or e < best[0]:
            best = (e, gap, mids)
    print(n, size, best)
