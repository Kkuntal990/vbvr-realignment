"""Does an element's recovered colour survive to its predicted pixel in the natural render?

Two facts decide whether the stock VBVR evaluators can be pointed at natural renders:

1. Geometry — can a pixel be mapped to the abstract task plane? (`measure_projection.py`
   answers yes: projecting the play rectangle reproduces the renderer's own framing to
   within 1%.)
2. Appearance — 77 of the 100 evaluators key on hard-coded colour values, so the element's
   recovered RGB must still be *there*, at the place geometry says it is.

This measures (2) without relying on any detector: project each element, sample a disc the
size of its own footprint, and report how much of that disc matches its recovered colour.
A matched random location is sampled as a control, so "the colour is present" cannot be
satisfied by a scene that is that colour everywhere.

    uv run python scripts/eval/measure_colour_presence.py --root outputs/pilot-real-20260921/videos
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

from measure_projection import INPUTS, OPEN_ENVS, calibrate, centre_of, footprint, project

ROOT = Path(__file__).resolve().parents[2]
DELTA = 60.0  # RGB euclidean distance counted as "the same colour"


def disc_match(img: np.ndarray, rgb, centre: tuple[float, float], radius: float) -> tuple[float, float]:
    """Fraction of a disc matching `rgb`, and the median colour distance inside it."""
    h, w = img.shape[:2]
    r = max(int(round(radius)), 2)
    x0, x1 = max(int(centre[0]) - r, 0), min(int(centre[0]) + r + 1, w)
    y0, y1 = max(int(centre[1]) - r, 0), min(int(centre[1]) + r + 1, h)
    if x1 <= x0 or y1 <= y0:
        return float("nan"), float("nan")
    patch = img[y0:y1, x0:x1].astype(float)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    inside = (xx - centre[0]) ** 2 + (yy - centre[1]) ** 2 <= r * r
    if inside.sum() < 4:
        return float("nan"), float("nan")
    dist = np.linalg.norm(patch - np.array(rgb[::-1], float), axis=2)
    vals = dist[inside]
    return float((vals < DELTA).mean()), float(np.median(vals))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=ROOT / "outputs/pilot-real-20260921/videos")
    ap.add_argument("--limit", type=int, default=60)
    args = ap.parse_args()
    rng = np.random.default_rng(20260922)
    at_element, at_random, per_design = [], [], []
    for rj in sorted(args.root.glob("*/00000/render.json"))[: args.limit]:
        r = json.loads(rj.read_text())
        if r.get("schema") != "pilot-real/v2":
            continue
        frame = rj.parent / "first.png"
        if not frame.exists():
            continue
        img = cv2.imread(str(frame))
        if img is None:
            continue
        P = json.loads((INPUTS / r["family"] / r["sample"] / "input.json").read_text())
        h_img, w_img = img.shape[:2]
        s, (cx, cy) = calibrate(P, r["environment"] in OPEN_ENVS)
        heights = r.get("object_heights", {})
        hits = []
        for i, o in enumerate(P.get("objects", [])):
            rgb = o.get("rgb")
            if not rgb:
                continue
            p = centre_of(o)
            wx, wy = (p[0] - cx) * s, -(p[1] - cy) * s
            hgt = float(heights.get(str(o.get("id", i)), heights.get(str(i), 0.0)))
            u, v = project(np.array([wx, wy, hgt / 2]), r["camera"], w_img, h_img)
            if math.isnan(u) or not (0 <= u < w_img and 0 <= v < h_img):
                continue
            fw, fh = footprint(o, s)
            # Footprint in pixels, from the same projection: half a footprint to the side.
            edge = project(np.array([wx + fw / 2, wy, hgt / 2]), r["camera"], w_img, h_img)
            rad = max(abs(edge[0] - u) * 0.6, 3.0)
            frac, med = disc_match(img, rgb, (u, v), rad)
            if math.isnan(frac):
                continue
            hits.append(frac)
            at_element.append(frac)
            ru, rv = rng.uniform(rad, w_img - rad), rng.uniform(rad, h_img - rad)
            rfrac, _ = disc_match(img, rgb, (ru, rv), rad)
            if not math.isnan(rfrac):
                at_random.append(rfrac)
        if hits:
            per_design.append((r["design"], len(hits), float(np.median(hits))))
    per_design.sort(key=lambda t: -t[2])
    print(f"{'design':<12}{'n':>3}{'colour at element':>19}")
    for d, n, m in per_design:
        print(f"{d:<12}{n:>3}{m:>18.0%}")
    if at_element:
        a, b = np.array(at_element), np.array(at_random)
        print(f"\nelements sampled {len(a)}")
        print(f"  colour present at predicted location: median {np.median(a):.0%}  "
              f"mean {a.mean():.0%}   >=25% of disc: {(a >= 0.25).mean():.0%} of elements")
        print(f"  control, same colour at random location: median {np.median(b):.0%}  mean {b.mean():.0%}")


if __name__ == "__main__":
    main()
