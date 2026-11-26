"""Calibrate the O-66 animal-face drawings from source first frames.

The parameters name each animal's ``type`` (cat, fox, dog, bear, rabbit, panda), its colour
and its centre, with ``animal_size`` 35 in all 10,000 clips, but not the drawing. Every
animal of a type is drawn identically up to colour, so the drawing is calibrated once per
family (plan 5.4 step 5, the ``calibrate_o12_shapes.py`` pattern), never per clip.

For every type, crops centred on the animals' ``initial_center`` (frame 0: nothing moves
yet and no two animals are closer than 182 px) are stacked, and every pixel offset is
assigned the colour class whose formula explains its colour in most crops (median L1 error
over all crops of that type). Formulas are functions of the animal's colour ``c``:

* ``base`` ``c``; ``light50`` ``min(255, c + 50)`` (bear muzzle); ``light60``
  ``min(255, c + 60)`` (rabbit inner ears); ``dark100`` ``max(0, c - 100)`` (fox inner
  ears); ``dark155`` ``max(0, c - 155)`` (panda ears and eye patches), measured on 2026-11-23
  from crops of 5-6 colours per type;
* constants ``white`` (255, 255, 255), ``ink`` (40, 40, 40) (eyes, noses), ``tongue``
  (250, 140, 140), ``pink`` (250, 170, 170).

Output: per type, the silhouette (outer contour of every non-background pixel) and one
polygon per connected component of every non-base class, in canvas px relative to the
animal's centre. Writes ``src/think_gen/blender_train/adapters/data/o66_faces.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o66_calibrate_faces.py \
        --source outputs/blender-train-1m/source [--limit 200] [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)
OUT = Path("src/think_gen/blender_train/adapters/data/o66_faces.json")
HALF = 70  # crop half size (canvas px); ears reach ~55 px above the centre
BG = np.array([251, 253, 250], float)
CLASSES: dict[str, tuple[str, object]] = {
    "base": ("add", 0),
    "light50": ("add", 50),
    "light60": ("add", 60),
    "dark100": ("add", -100),
    "dark155": ("add", -155),
    "white": ("const", [255, 255, 255]),
    "ink": ("const", [40, 40, 40]),
    "tongue": ("const", [250, 140, 140]),
    "pink": ("const", [250, 170, 170]),
}
MAX_ERR = 45.0  # median L1 (sum over RGB) for a pixel to be assigned a class
MIN_PART_PX = 12
FG_L1 = 45.0


def class_color(name: str, c: np.ndarray) -> np.ndarray:
    """Colour of class ``name`` for an animal of colour ``c`` (RGB array)."""
    kind, v = CLASSES[name]
    if kind == "add":
        return np.clip(c + float(v), 0, 255)
    return np.broadcast_to(np.asarray(v, float), c.shape)


def contour_points(mask: np.ndarray, eps: float = 0.7) -> list[list[float]]:
    """Outer contour of a binary mask (crop px) relative to the crop centre."""
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    c = cv2.approxPolyDP(c, eps, True)[:, 0, :].astype(float)
    return [[round(x - HALF, 1), round(y - HALF, 1)] for x, y in c]


def calibrate(source: Path, limit: int) -> dict:
    """Collect crops per type from staged clips and derive the class polygons."""
    crops: dict[str, list[tuple[np.ndarray, np.ndarray]]] = defaultdict(list)
    ids = sorted(p.name for p in source.iterdir() if (p / "params.json").exists())[:limit]
    for cid in ids:
        p = json.loads((source / cid / "params.json").read_text())["parameters"]
        img = cv2.imread(str(source / cid / "first_frame.png"))
        if img is None:
            continue
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(float)
        for a in p["animals"]:
            x, y = a["initial_center"]
            if not (HALF <= x < 1024 - HALF and HALF <= y < 1024 - HALF):
                continue
            crops[a["type"]].append(
                (np.asarray(a["color_rgb"], float), img[y - HALF : y + HALF, x - HALF : x + HALF])
            )
    out: dict = {"half": HALF, "classes": CLASSES, "types": {}, "samples": {}}
    names = list(CLASSES)
    for t, samples in sorted(crops.items()):
        base = np.stack([c for c, _ in samples])  # n,3
        obs = np.stack([im for _, im in samples])  # n,H,W,3
        errs = []
        for name in names:
            want = np.stack([class_color(name, c) for c in base])[:, None, None, :]
            errs.append(np.median(np.abs(obs - want).sum(-1), axis=0))
        errs = np.stack(errs)  # k,H,W
        # Silhouette: pixels away from the background in most crops, holes filled (the fox
        # muzzle is white, within 11 L1 of the background, but lies inside the outline).
        fg = (np.abs(obs - BG).sum(-1) > FG_L1).mean(axis=0) > 0.5
        fg = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        n, lab = cv2.connectedComponents(fg)
        outer = lab == lab[HALF, HALF]
        cs, _ = cv2.findContours(outer.astype(np.uint8), cv2.RETR_EXTERNAL,
                                 cv2.CHAIN_APPROX_NONE)  # fmt: skip
        sil = np.zeros_like(fg)
        cv2.drawContours(sil, [max(cs, key=cv2.contourArea)], -1, 1, thickness=-1)
        sil = sil.astype(bool)
        label = np.argmin(errs, axis=0)
        ok = errs.min(axis=0) <= MAX_ERR
        parts = []
        for k, name in enumerate(names):
            if name == "base":
                continue
            m = (label == k) & ok & sil
            m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
            nc, labc, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
            for j in range(1, nc):
                if st[j, cv2.CC_STAT_AREA] < MIN_PART_PX:
                    continue
                parts.append(
                    {
                        "class": name,
                        "area": int(st[j, cv2.CC_STAT_AREA]),
                        "points": contour_points(labc == j),
                    }  # fmt: skip
                )
        out["types"][t] = {"silhouette": contour_points(sil), "parts": parts}
        out["samples"][t] = len(samples)
        logger.info("%s: %d crops, silhouette %d px, parts %s", t, len(samples), int(sil.sum()),
                    [(q["class"], q["area"]) for q in parts])  # fmt: skip
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    res = calibrate(a.source / "O-66", a.limit)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    logger.info("wrote %s", a.out)


if __name__ == "__main__":
    main()
