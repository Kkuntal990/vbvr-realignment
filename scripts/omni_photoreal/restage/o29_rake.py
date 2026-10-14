"""O-29 re-staged (samples 00001, 00003, 00004): a wooden rake pushes the red balls together.

Abstract task: clusters of coloured balls; the red cluster A moves to another cluster, absorbs
it, moves on to the next, until every ball is in one cluster; a label shows A's count. Staging
(kept from the two accepted siblings): a pool table seen from above, small groups of coloured
balls on the cloth, a scoreboard plaque "A n  TOTAL N". A wooden rake with a flat blade, worked
from outside the picture, pushes the red group into the next group, then the merged group into
the next, until all the balls lie together where the sample's last photograph has them.

Owner (2026-10-13): no extra object may appear; no unnatural colour change (an absorbed ball
keeps its own colour); the way the balls finally lie is free, but the count in every frame and
the place where they all end up are exact.

Everything is built on the sample's own first photograph:

* every ball is found in it (colour, centre, radius) and cut out as a disc; the table is the
  photograph with every ball and its shadow painted out (inpainted, the cloth's grain put back
  from a clean patch of the same photograph);
* each group's shadow is the photograph's own (the ratio of photograph to empty table), shifted
  with the group; a ball is only ever shifted, and scaled by the few percent its height in the
  picture asks for; it is never recoloured;
* a push moves the group in a straight line towards the next cluster (order read from the
  abstract clip) until its nearest ball is 2 px from one of that cluster's balls; the two
  then form the next group. A last short push puts the group's centre on the centre of the
  gathered balls of the last photograph;
* the rake is drawn (wood grain, soft gradient, shadow): blade square to the push, handle
  straight back out over the picture edge; no hand is ever in the picture;
* between pushes the picture holds only table and balls for 8 frames, cut in the middle for
  Omni; 0.4 s still at the start, 0.8 s at the end; 24 fps;
* the plaque's "A n" figure changes at each merge (digits drawn in the plaque's own style).

Run from the worktree root::

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o29_rake.py [00001 ...]
"""

from __future__ import annotations

import json
import sys
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

from think_gen.omni_photoreal import restage

ROOT = restage.RUN.parents[3]
OLD = restage.RUN.parent / "eval500-r12" / "O-29"
ABSTRACT = ROOT / "outputs/bench500/vbvr-bench/In-Domain_50/O-29_ballcolor_data-generator"
ASSETS = restage.RUN / "assets"
WIDTH, HEIGHT = restage.SIZE
FPS = restage.FPS
SAMPLES = {
    # "display": (x0, y0, x1, y1) the plaque's lit lettering panel, found by eye on the photograph;
    # "skip": boxes with things that are not balls (the pretzel bowl, the glass and the paper at
    # table, the lamp at its head)
    "00001": {"counts": {"red": 4, "green": 4}, "skip": [], "display": (529, 126, 752, 151)},
    "00003": {"counts": {"red": 4, "green": 3, "blue": 4, "orange": 2}, "skip": [],
              "display": (529, 149, 751, 174)},
    "00004": {"counts": {"red": 3, "yellow": 2, "blue": 3, "orange": 2},
              "skip": [(470, 612, 840, 720), (440, 0, 860, 100)], "display": (547, 125, 734, 145)},
}  # fmt: skip
START_HOLD, END_HOLD, STILL = 10, 19, 8  # frames: 0.4 s, 0.8 s, between two pushes
SPEED = 220.0  # px/s: the rake's steady pace
RAMP = 0.35  # s: the smooth start and stop of each rake move
CONTACT_GAP = 2.0  # px between the nearest balls of the pushed group and the cluster it meets
CONTACT_HOLD = 3  # frames the rake rests against the group after the push
SKIP_FINAL = 6.0  # px: no last push when the group's centre is this close to the target
BLADE_W, BLADE_T = 150.0, 24.0
HANDLE_W = 9.0
FONT = "/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf"
PROMPT = (
    "Make Video1 look like real camera footage of the pool table in Image1, seen from above: a "
    "wooden rake on a long handle, worked from outside the picture, comes in, pushes a group of "
    "balls across the cloth until it touches the next group, and draws back out. Image1 is the "
    "first frame. Keep the rake and every ball exactly where Video1 has them in every frame. "
    "There are exactly {n} balls in every frame, each keeping its own colour and size: no ball "
    "appears, vanishes, splits or changes colour. The balls that are not being pushed stay "
    "perfectly still."
) + restage.LOCK


# ---- the abstract clip: which cluster goes when
def abstract_colours(frame: np.ndarray) -> dict[str, np.ndarray]:
    """Masks of the five ball colours in an abstract frame (flat colours on a pale ground)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h, s, v = (hsv[..., k].astype(int) for k in range(3))
    sat = (s > 120) & (v > 90)
    return {
        "red": sat & ((h < 6) | (h > 170)),
        "orange": sat & (h >= 6) & (h < 19),
        "yellow": sat & (h >= 19) & (h < 35),
        "green": sat & (h >= 35) & (h < 85),
        "blue": sat & (h >= 100) & (h < 135),
    }


def abstract_order(sample: str, counts: dict[str, int]) -> dict[str, Any]:
    """The order in which the red cluster absorbs the others, from the abstract clip.

    A cluster is gone at the first frame where its colour has fewer than 5% of its first-frame
    pixels. The first-frame areas are checked against the ball counts used here.
    """
    capture = cv2.VideoCapture(str(ABSTRACT / sample / "ground_truth.mp4"))
    areas: list[dict[str, int]] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        areas.append({c: int(m.sum()) for c, m in abstract_colours(frame).items()})
    capture.release()
    unit = sum(areas[0][c] for c in counts) / sum(counts.values())
    for colour, n in counts.items():
        if round(areas[0][colour] / unit) != n:
            raise RuntimeError(f"{sample}: {colour} area {areas[0][colour]} is not {n} balls")
    gone = {}
    for colour in counts:
        if colour != "red":
            gone[colour] = next(
                k for k, a in enumerate(areas) if a[colour] < 0.05 * areas[0][colour]
            )
    order = sorted(gone, key=gone.get)
    return {"order": order, "gone_frame": gone, "abstract_frames": len(areas), "unit_area": unit}


# ---- finding the balls in a photograph
def colour_masks(image: np.ndarray) -> dict[str, np.ndarray]:
    """Pixels of each ball colour (hue, saturation, value) in a BGR photograph."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = (hsv[..., k].astype(int) for k in range(3))
    sat = (s > 105) & (v > 30)
    return {
        "red": sat & ((h <= 7) | (h >= 168)),
        "orange": sat & (h > 7) & (h <= 16),
        "yellow": sat & (h > 16) & (h <= 36),
        "green": sat & (h >= 40) & (h <= 84),
        # the navy balls are bluer and brighter than the dark teal shadows
        "blue": (s > 90) & (v >= 58) & (h >= 102) & (h <= 125),
    }


def cloth(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The playing surface: the filled hull of the teal cloth, and the teal pixels themselves."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = (hsv[..., k].astype(int) for k in range(3))
    teal = ((h >= 86) & (h <= 108) & (s > 70) & (v > 35)).astype(np.uint8)
    teal = cv2.morphologyEx(teal, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(teal, 8)
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    part = (labels == biggest).astype(np.uint8)
    contours, _ = cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    filled = np.zeros(part.shape, np.uint8)
    cv2.fillConvexPoly(filled, hull, 1)
    return filled, part


def find_plaque(image: np.ndarray, display: tuple[int, int, int, int]) -> dict[str, Any]:
    """The scoreboard plaque: mask, four corners, and the lettering's rows and word columns."""
    hull, teal = cloth(image)
    other = ((hull > 0) & (teal == 0)).astype(np.uint8)
    other = cv2.morphologyEx(other, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(other, 8)
    best = None
    for k in range(1, count):
        x, y, w, h, area = stats[k]
        if 3000 < area < 30000 and w > 3 * h and y > 5 and x < display[0] < x + w:
            if display[1] > y and display[3] < y + h:
                best = k
    if best is None:
        raise RuntimeError("no plaque found")
    mask = (labels == best).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    box = cv2.boxPoints(cv2.minAreaRect(max(contours, key=cv2.contourArea)))
    order = np.argsort(box[:, 1])
    top = sorted(box[order[:2]].tolist())
    bottom = sorted(box[order[2:]].tolist(), reverse=True)
    corners = [[round(p[0], 1), round(p[1], 1)] for p in top + bottom]  # tl, tr, br, bl
    # the lettering: pixels much brighter than their surroundings, inside the lit panel
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    lit = grey.astype(int) - cv2.medianBlur(grey, 21).astype(int) > 45
    x0, y0, x1, y1 = display
    text = lit[y0:y1, x0:x1]
    ys, xs = np.nonzero(text)
    columns = np.nonzero(text.any(axis=0))[0] + x0
    words, start, prev = [], int(columns[0]), int(columns[0])
    for c in columns[1:]:
        if c - prev > 5:  # a space (letters inside a word are 1 to 3 px apart)
            words.append((start, prev + 1))
            start = int(c)
        prev = int(c)
    words.append((start, prev + 1))
    text_rows = (int(ys.min()) + y0, int(ys.max()) + y0 + 1)
    return {"mask": mask, "corners": corners, "text_rows": text_rows, "words": words}


def detect_balls(image: np.ndarray, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Every ball of a photograph: colour, centre, radius (k-means of each colour's pixels)."""
    hull, _ = cloth(image)
    hull = cv2.erode(hull, np.ones((9, 9), np.uint8))
    plaque = cv2.dilate(find_plaque(image, cfg["display"])["mask"], np.ones((9, 9), np.uint8))
    allowed = (hull > 0) & (plaque == 0)
    counts = cfg["counts"]
    for x0, y0, x1, y1 in cfg["skip"]:
        allowed[y0:y1, x0:x1] = False
    cv2.setRNGSeed(29)
    found = []
    for colour, k in counts.items():
        mask = (colour_masks(image)[colour] & allowed).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        mask = ndi.binary_fill_holes(mask).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        keep = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= 250]
        ys, xs = np.nonzero(np.isin(labels, keep))
        points = np.float32(np.c_[xs, ys])
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.05)
        _, assigned, centres = cv2.kmeans(points, k, None, criteria, 12, cv2.KMEANS_PP_CENTERS)
        for j in range(k):
            share = points[assigned[:, 0] == j]
            found.append({"colour": colour, "centre": [float(centres[j, 0]), float(centres[j, 1])],
                          "r": float(np.sqrt(len(share) / np.pi)) + 0.8,
                          "area": int(len(share))})  # fmt: skip
    found.sort(key=lambda b: (list(counts).index(b["colour"]), b["centre"][1], b["centre"][0]))
    for i, ball in enumerate(found):
        ball["id"] = i
    refine_discs(image, found)
    return found


def refine_discs(image: np.ndarray, balls: list[dict]) -> None:
    """Move each ball's disc (centre, radius) to where it best covers the ball's own pixels.

    A ball's pixels are those whose chroma is far from the cloth's (a shadow keeps the cloth's
    hue, a ball does not), taken from the ball's own cell between its neighbours, highlights
    and dark rims included. The disc is searched on a 0.25 px grid for the best overlap.
    """
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)
    hull, teal = cloth(image)
    reference = np.median(lab[..., 1:][teal > 0], axis=0)
    ball = np.hypot(lab[..., 1] - reference[0], lab[..., 2] - reference[1]) > 40.0
    ball = cv2.morphologyEx(ball.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    ball = ndi.binary_fill_holes(ball).astype(np.float32)
    for b in balls:
        cx, cy, r = b["centre"][0], b["centre"][1], b["r"]
        half = int(r) + 8
        x0, y0 = int(cx) - half, int(cy) - half
        x1, y1 = int(cx) + half + 1, int(cy) + half + 1
        window = ball[y0:y1, x0:x1].copy()
        ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        for other in balls:  # only pixels nearer to this ball than to a neighbour (by radius)
            if other is not b:
                mine = np.hypot(xs - cx, ys - cy) / r
                theirs = np.hypot(xs - other["centre"][0], ys - other["centre"][1]) / other["r"]
                window[theirs < mine] = 0.0
        best = (-1.0, cx, cy, r)
        for step, span in ((0.5, 2.5), (0.25, 0.75)):
            _, bx, by, br = best if best[0] >= 0 else (0, cx, cy, r)
            for dr in np.arange(-span, span + 1e-6, step):
                for dy in np.arange(-span, span + 1e-6, step):
                    for dx in np.arange(-span, span + 1e-6, step):
                        a = np.clip(br + dr - np.hypot(xs - bx - dx, ys - by - dy) + 0.5, 0, 1)
                        score = float(np.minimum(a, window).sum() / np.maximum(a, window).sum())
                        if score > best[0]:
                            best = (score, bx + dx, by + dy, br + dr)
        b["centre"], b["r"], b["fit"] = [best[1], best[2]], best[3], round(best[0], 3)


# ---- the empty table, the groups' own shadows, the ball cut-outs
def disc_alpha(shape: tuple[int, int], centre: tuple[float, float], r: float) -> np.ndarray:
    """Antialiased coverage (0-1) of a disc on an ``(h, w)`` canvas."""
    ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    return np.clip(r - np.hypot(xs - centre[0], ys - centre[1]) + 0.5, 0.0, 1.0)


def smooth_reference(photo: np.ndarray, hole: np.ndarray, sigma: float = 25.0) -> np.ndarray:
    """The cloth's slow brightness with ``hole`` left out (normalised convolution), float BGR."""
    weight = (1 - hole).astype(np.float32)
    top = cv2.GaussianBlur(photo.astype(np.float32) * weight[..., None], (0, 0), sigma)
    return top / np.maximum(cv2.GaussianBlur(weight, (0, 0), sigma), 1e-3)[..., None]


def cloth_surface(photo: np.ndarray, hole: np.ndarray, plaque_mask: np.ndarray,
                  hull: np.ndarray) -> np.ndarray:  # fmt: skip
    """The cloth's smooth brightness over each hole: a cubic surface fitted to the cloth around it.

    (Inpainting from the hole's edge drags the darker cloth of one side across the whole hole;
    a surface fitted to a ring of bare cloth keeps the cloth's real gradient.) What the surface
    misses along the ring is added back smoothly. Returns a float BGR image, equal to a blurred
    photograph outside the holes.
    """
    smooth = cv2.GaussianBlur(photo, (0, 0), 2.0).astype(np.float32)
    out = smooth.copy()
    count, labels, stats, _ = cv2.connectedComponentsWithStats(hole, 8)
    blocked = cv2.dilate(hole, np.ones((5, 5), np.uint8)) | cv2.dilate(
        plaque_mask, np.ones((31, 31), np.uint8)
    )
    inside = cv2.erode(hull, np.ones((9, 9), np.uint8)) > 0
    for k in range(1, count):
        part = (labels == k).astype(np.uint8)
        wide = cv2.dilate(part, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (89, 89)))
        ring = (wide > 0) & (blocked == 0) & inside
        ys, xs = np.nonzero(ring)
        x0, y0, w, h = (int(v) for v in stats[k, :4])
        cx, cy, scale = x0 + w / 2, y0 + h / 2, max(w, h) / 2 + 40.0

        def basis(px: np.ndarray, py: np.ndarray) -> np.ndarray:
            u, v = (px - cx) / scale, (py - cy) / scale
            return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v,
                             u**3, u * u * v, u * v * v, v**3], axis=1)  # fmt: skip

        design = basis(xs.astype(np.float32), ys.astype(np.float32))
        pix = smooth[ys, xs]
        coefficients, *_ = np.linalg.lstsq(design, pix, rcond=None)
        py, px = np.nonzero(part)
        fit_in = basis(px.astype(np.float32), py.astype(np.float32)) @ coefficients
        fit_ring = design @ coefficients
        surface = np.zeros_like(smooth)
        surface[py, px] = fit_in
        residual = np.zeros(photo.shape[:2] + (3,), np.float32)
        residual[ys, xs] = pix - fit_ring
        known = np.zeros(photo.shape[:2], np.uint8)
        known[ys, xs] = 1
        # spread the ring's misfit smoothly into the hole (normalised blur of the known pixels)
        weight = cv2.GaussianBlur(known.astype(np.float32), (0, 0), 14)
        spread = cv2.GaussianBlur(residual, (0, 0), 14) / np.maximum(weight, 1e-3)[..., None]
        out[part > 0] = (surface + spread)[part > 0]
    return out


def empty_table(photo: np.ndarray, balls: list[dict], plaque_mask: np.ndarray) -> dict[str, Any]:
    """The photograph with every ball and shadow painted out, the cloth's grain put back.

    The hole is each ball grown by a ball radius or so, plus whatever else is darker than the
    cloth's smooth brightness next to it (the soft shadows). It is filled with a smooth surface
    fitted to the cloth around it (``cloth_surface``); the cloth's fine grain comes from a clean
    patch of the same photograph (the nearest place the hole's box fits on pure cloth), so the
    filled places keep the cloth's texture.
    """
    shape = photo.shape[:2]
    r_med = float(np.median([b["r"] for b in balls]))
    discs = np.zeros(shape, np.uint8)
    for b in balls:
        discs |= (disc_alpha(shape, b["centre"], b["r"] + 2.5) > 0.5).astype(np.uint8)
    grow = int(round(r_med * 0.8)) + 3
    first = cv2.dilate(discs, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1,) * 2))
    reference = smooth_reference(photo, first)
    grey = cv2.GaussianBlur(cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32)
    ref_grey = cv2.cvtColor(np.clip(reference, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    dark = ((ref_grey.astype(np.float32) - grey) > 4).astype(np.uint8)
    near = cv2.dilate(first, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 33,) * 2))
    hull_in = cv2.erode(cloth(photo)[0], np.ones((25, 25), np.uint8))
    other = hull_in & (1 - cv2.dilate(plaque_mask, np.ones((33, 33), np.uint8)))
    dark = cv2.morphologyEx(dark & near & other, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels = cv2.connectedComponents(np.maximum(dark, first), connectivity=8)
    joined = np.isin(labels, np.unique(labels[first > 0])).astype(np.uint8)  # touching the hole
    hole = cv2.morphologyEx(joined, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    hole = cv2.dilate(hole, np.ones((9, 9), np.uint8))
    hole = ndi.binary_fill_holes(hole).astype(np.uint8)
    # the plaque and its shadow are never touched (a ball's own disc always is)
    hole &= 1 - cv2.dilate(plaque_mask, np.ones((29, 29), np.uint8))
    hole |= cv2.dilate(discs, np.ones((5, 5), np.uint8))
    hull, teal = cloth(photo)
    bare = (cv2.erode(hull, np.ones((31, 31), np.uint8)) > 0) & (
        cv2.dilate(hole, np.ones((31, 31), np.uint8)) == 0
    )
    bare &= cv2.dilate(plaque_mask, np.ones((31, 31), np.uint8)) == 0
    low = cloth_surface(photo, hole, plaque_mask, hull)
    # where the cloth is bare: the donor of the grain
    grain_all = photo.astype(np.float32) - cv2.GaussianBlur(photo, (0, 0), 2.0).astype(np.float32)
    grain = np.zeros_like(grain_all)
    count, comp_labels, stats, _ = cv2.connectedComponentsWithStats(hole, 8)
    donors = []
    for k in range(1, count):
        x, y, w, h = (int(v) for v in stats[k, :4])
        x0, y0, x1, y1 = (
            max(x - 4, 0),
            max(y - 4, 0),
            min(x + w + 4, shape[1]),
            min(y + h + 4, shape[0]),
        )
        found = None
        for radius in range(40, 700, 20):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                ox, oy = int(dx * radius), int(dy * radius)
                sx0, sy0, sx1, sy1 = x0 + ox, y0 + oy, x1 + ox, y1 + oy
                if sx0 < 0 or sy0 < 0 or sx1 > shape[1] or sy1 > shape[0]:
                    continue
                if bare[sy0:sy1, sx0:sx1].all():
                    found = (ox, oy)
                    break
            if found:
                break
        if found is None:
            raise RuntimeError("no bare cloth to take the grain from")
        grain[y0:y1, x0:x1] = grain_all[
            y0 + found[1] : y1 + found[1], x0 + found[0] : x1 + found[0]
        ]
        donors.append({"hole_box": [x0, y0, x1, y1], "donor_offset": list(found)})
    alpha = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 2.0)[..., None]
    smooth = photo.astype(np.float32) * (1 - alpha) + low * alpha  # no grain yet
    clean = smooth + grain * alpha
    return {"clean": np.clip(clean, 0, 255), "smooth": smooth, "hole": hole, "alpha": alpha,
            "discs": discs, "donors": donors, "labels": comp_labels}  # fmt: skip


def group_shadows(photo: np.ndarray, empty: dict[str, Any], balls: list[dict]) -> dict[str, dict]:
    """Each colour group's own shadow: the ratio of the photograph to the empty table.

    A multiplicative map (1 = no shadow, per colour channel) cut to the group's hole, with the
    knee of the cloth's grain taken out and the ground under the balls themselves filled from
    their surroundings. Drawn on the empty table it gives back the photograph's soft shadow, and
    it moves and scales with the group.
    """
    smooth = cv2.GaussianBlur(photo, (0, 0), 1.0).astype(np.float32)
    ratio = np.clip(smooth / np.maximum(empty["smooth"], 1.0), 0.05, 1.1)
    labels = empty["labels"]
    out: dict[str, dict] = {}
    for colour in dict.fromkeys(b["colour"] for b in balls):
        mine = [b for b in balls if b["colour"] == colour]
        wanted = {int(labels[int(round(b["centre"][1])), int(round(b["centre"][0]))]) for b in mine}
        wanted.discard(0)
        region = np.isin(labels, list(wanted)).astype(np.uint8)
        ys, xs = np.nonzero(region)
        x0, y0, x1, y1 = xs.min() - 6, ys.min() - 6, xs.max() + 7, ys.max() + 7
        x0, y0 = max(int(x0), 0), max(int(y0), 0)
        x1, y1 = min(int(x1), photo.shape[1]), min(int(y1), photo.shape[0])
        under = np.zeros(photo.shape[:2], np.uint8)
        for b in mine:
            under |= (disc_alpha(photo.shape[:2], b["centre"], b["r"] + 3.5) > 0.5).astype(np.uint8)
        box_ratio = (ratio[y0:y1, x0:x1] * 230).astype(np.uint8)
        filled = cv2.inpaint(box_ratio, under[y0:y1, x0:x1] * 255, 5, cv2.INPAINT_TELEA)
        value = filled.astype(np.float32) / 230.0
        dark = np.clip((1.0 - value - 0.03) / 0.97, 0, 1)  # the grain's own wobble is not shadow
        edge = cv2.GaussianBlur(region[y0:y1, x0:x1].astype(np.float32), (0, 0), 2.0)
        dark = cv2.GaussianBlur(dark, (0, 0), 0.9) * edge[..., None]
        out[colour] = {"map": (1.0 - dark).astype(np.float32), "box": (x0, y0, x1, y1),
                       "ids": [b["id"] for b in mine]}  # fmt: skip
    return out


def ball_sprites(photo: np.ndarray, balls: list[dict]) -> dict[int, dict]:
    """Each ball cut from the photograph as a disc (premultiplied pixels and coverage)."""
    sprites = {}
    for b in balls:
        cx, cy = b["centre"]
        half = int(np.ceil(b["r"])) + 4
        x0, y0 = int(np.floor(cx)) - half, int(np.floor(cy)) - half
        size = 2 * half + 1
        crop = photo[y0 : y0 + size, x0 : x0 + size].astype(np.float32)
        alpha = disc_alpha((size, size), (cx - x0, cy - y0), b["r"])
        sprites[b["id"]] = {"premult": crop * alpha[..., None], "alpha": alpha,
                            "origin": (x0, y0), "centre": (cx - x0, cy - y0)}  # fmt: skip
    return sprites


# ---- the plaque's count
def glyph_alpha(text: str, size: float, blur: float, shape: tuple[int, int],
                left: float, base: float, stroke: float = 0.0) -> np.ndarray:  # fmt: skip
    """Coverage (0-1) of ``text`` set in the plaque's face, left edge ``left``, baseline ``base``.

    ``stroke`` (px) thickens the strokes, for a plaque whose lettering is bolder than the face.
    """
    scale = 8
    canvas = Image.new("L", (shape[1] * scale, shape[0] * scale), 0)
    font = ImageFont.truetype(FONT, int(round(size * scale)))
    ImageDraw.Draw(canvas).text((left * scale, base * scale), text, font=font, fill=255,
                                anchor="ls", stroke_width=int(round(stroke * scale)),
                                stroke_fill=255)  # fmt: skip
    small = cv2.resize(np.asarray(canvas, np.float32) / 255.0, (shape[1], shape[0]),
                       interpolation=cv2.INTER_AREA)  # fmt: skip
    return cv2.GaussianBlur(small, (0, 0), blur) if blur > 0 else small


def plaque_style(photo: np.ndarray, plaque: dict[str, Any], display: tuple, count: int) -> dict:
    """The plaque's lettering matched: size, softness, colour and ink of its own figures.

    The plaque's first figure (the starting count of A) is fitted by the same face set at a few
    sizes, blurs and sub-pixel positions (best normalised correlation); that fixes how a new
    figure has to be drawn to look like the photographed ones.
    """
    x0, x1 = plaque["words"][1]
    y0, y1 = plaque["text_rows"]
    grey = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY).astype(np.float32)
    box = (slice(y0 - 4, y1 + 4), slice(x0 - 4, x1 + 4))
    local = grey[box]
    panel = grey[display[1] : display[3], display[0] : display[2]]
    background, peak = float(np.median(panel)), float(np.percentile(local, 99.5))
    wanted = np.clip((local - background) / max(peak - background, 1.0), 0, 1)
    shape = local.shape
    best: tuple = (-2.0, None)
    height = y1 - y0
    for size in np.arange(height / 0.74 - 1.2, height / 0.70 + 1.4, 0.25):
        for blur in (0.0, 0.3, 0.5, 0.7):
            for stroke in (0.0, 0.25, 0.5):
                for dx in np.arange(-1.5, 1.51, 0.25):
                    for dy in np.arange(-1.25, 1.26, 0.25):
                        made = glyph_alpha(str(count), float(size), blur, shape,
                                           4.0 + dx, 4.0 + height + dy, stroke)  # fmt: skip
                        a, b = made - made.mean(), wanted - wanted.mean()
                        score = float(
                            (a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6)
                        )
                        if score > best[0]:
                            gain = float(wanted.sum() / max(made.sum(), 1e-3))
                            best = (score, (float(size), blur, dx, dy, gain, stroke))
    size, blur, dx, dy, gain, stroke = best[1]
    made = glyph_alpha(str(count), size, blur, shape, 4.0 + dx, 4.0 + height + dy, stroke)
    gain = min(
        np.arange(0.6, 2.51, 0.05),
        key=lambda g: float(((np.clip(made * g, 0, 1) - wanted) ** 2).sum()),
    )
    letters = grey[y0:y1, plaque["words"][0][0] : plaque["words"][0][1]]
    word_a = photo[y0:y1, plaque["words"][0][0] : plaque["words"][0][1]]
    inked = word_a[letters > np.percentile(letters, 85)]
    return {"size": size, "blur": blur, "stroke": stroke, "left": x0 + dx,
            "base": y0 + height + dy, "gain": gain,
            "colour": inked.mean(axis=0).tolist(), "fit": round(best[0], 3),
            "x0": x0, "x1": x1, "y0": y0, "y1": y1}  # fmt: skip


def plaque_patch(photo: np.ndarray, plaque: dict[str, Any], display: tuple, style: dict) -> dict:
    """The lettering strip with the count's figures taken out: the blank beside them, tiled.

    Every row of the strip becomes the median of that row in the blank stretch between the
    count and the word TOTAL (so the panel's slow gradient holds), plus that stretch's own fine
    texture repeated (a dot-matrix panel keeps its dots).
    """
    x0, y0 = plaque["words"][1][0] - 4, plaque["text_rows"][0] - 4
    x1, y1 = plaque["words"][2][0] - 4, plaque["text_rows"][1] + 4
    gap0, gap1 = plaque["words"][1][1] + 3, plaque["words"][2][0] - 5
    gap = photo[y0:y1, gap0:gap1].astype(np.float32)
    rows = np.median(gap, axis=1, keepdims=True)  # (h, 1, 3)
    texture = gap - rows
    reps = int(np.ceil((x1 - x0) / max(gap1 - gap0, 1)))
    tiled = np.concatenate([texture[:, :: (1 if k % 2 == 0 else -1)] for k in range(reps)], axis=1)
    return {"box": (x0, y0, x1, y1), "blank": rows + tiled[:, : x1 - x0]}


def plaque_with(photo: np.ndarray, patch: dict, style: dict, count: int) -> tuple:
    """``(box, strip)``: the plaque's pixels where the count lives, showing ``count``."""
    x0, y0, x1, y1 = patch["box"]
    shape = (y1 - y0, x1 - x0)
    alpha = glyph_alpha(str(count), style["size"], style["blur"], shape,
                        style["left"] - x0, style["base"] - y0, style["stroke"])  # fmt: skip
    alpha = np.clip(alpha * style["gain"], 0, 1)[..., None]
    edge = np.ones(shape, np.float32)
    edge[:, :3] = np.linspace(0.0, 1.0, 5)[1:4]  # the patch blends into the plaque at its ends
    edge[:, -3:] = np.linspace(1.0, 0.0, 5)[1:4]
    edge = cv2.GaussianBlur(edge, (0, 0), 0.7)[..., None]
    original = photo[y0:y1, x0:x1].astype(np.float32)
    strip = patch["blank"] * (1 - alpha) + np.float32(style["colour"]) * alpha
    return (x0, y0, x1, y1), original * (1 - edge) + strip * edge


# ---- the rake
def rounded(
    shape: tuple[int, int], x0: float, x1: float, y0: float, y1: float, r: float
) -> np.ndarray:
    """Antialiased coverage (0-1) of a rounded rectangle on an ``(h, w)`` canvas."""
    ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    qx = np.abs(xs + 0.5 - (x0 + x1) / 2) - ((x1 - x0) / 2 - r)
    qy = np.abs(ys + 0.5 - (y0 + y1) / 2) - ((y1 - y0) / 2 - r)
    sdf = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return np.clip(0.5 - sdf, 0, 1)


def make_rake(width: float) -> dict[str, Any]:
    """The rake in its own frame: travelling to the right, blade's front face at the right end.

    A flat honey-coloured board (grain along its length, a lit bevel on the front edge, a darker
    back, darker end grain), a small dark collar and a long thin darker handle that runs off the
    left end of the sprite. Returns premultiplied pixels, coverage and the front-centre point.
    """
    rng = np.random.default_rng(29)
    h, w = int(width + 34), 2300
    yc, fx = h / 2.0, w - 6.0
    ys = np.arange(h, dtype=np.float32)[:, None] - yc
    xs = np.arange(w, dtype=np.float32)[None, :]
    bgr = np.zeros((h, w, 3), np.float32)

    def noise(sx: float, sy: float) -> np.ndarray:
        n = cv2.GaussianBlur(
            rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy
        )
        return n / max(float(n.std()), 1e-3)

    # handle: a round pole, lit from the upper left, with grain along it
    handle = rounded((h, w), 0, fx - BLADE_T + 6, yc - HANDLE_W / 2, yc + HANDLE_W / 2, 3.5)
    cyl = 0.60 + 0.40 * np.cos((ys / (HANDLE_W / 2) + 0.35) * 1.15)
    tone = (74 + 40 * cyl) * (1 + 0.05 * noise(45, 0.5)) * np.ones((1, w), np.float32)
    bgr = np.where(handle[..., None] > 0.01, tone[..., None] * np.float32([0.70, 0.86, 1.0]), bgr)
    alpha = handle.copy()
    # collar where the handle meets the blade
    collar = rounded((h, w), fx - BLADE_T - 15, fx - BLADE_T + 3, yc - HANDLE_W / 2 - 2.5,
                     yc + HANDLE_W / 2 + 2.5, 2.0)  # fmt: skip
    metal = (80 + 46 * (0.5 + 0.5 * np.cos((ys / 7.0 + 0.4) * 1.3))) * np.ones((1, w), np.float32)
    bgr = np.where(collar[..., None] > 0.01, metal[..., None] * np.float32([1.0, 1.0, 1.02]), bgr)
    alpha = np.maximum(alpha, collar)
    # blade
    plate = rounded((h, w), fx - BLADE_T, fx, yc - width / 2, yc + width / 2, 5.5)
    u = np.clip((xs - (fx - BLADE_T)) / BLADE_T, 0, 1)
    ends = 1 - 0.20 * np.clip((np.abs(ys) - (width / 2 - 9)) / 9, 0, 1)
    tone = (128 + 26 * u) * ends * (1 + 0.075 * noise(1.6, 38) + 0.03 * noise(0.8, 12))
    tone = tone + 30 * np.exp(-(((xs - (fx - 2.0)) / 1.7) ** 2))  # lit bevel
    tone = tone - 24 * np.exp(-(((xs - (fx - BLADE_T + 1.5)) / 2.0) ** 2))  # shaded back edge
    tone = tone + 7 * np.cos(ys / (width / 2) * 1.4)  # a soft gradient along the board
    bgr = np.where(plate[..., None] > 0.01, tone[..., None] * np.float32([0.76, 0.90, 1.04]), bgr)
    alpha = np.maximum(alpha, plate)
    bgr = np.clip(bgr, 0, 255)
    return {"premult": bgr * alpha[..., None], "alpha": alpha, "front": (fx, yc), "width": width}


def paste_rake(canvas: np.ndarray, rake: dict[str, Any], front: np.ndarray, d: np.ndarray) -> None:
    """The rake (and its shadow) onto ``canvas`` in place, blade's front-centre at ``front``."""
    n = np.array([-d[1], d[0]])
    fx, yc = rake["front"]
    matrix = np.array([[d[0], n[0], front[0] - d[0] * fx - n[0] * yc],
                       [d[1], n[1], front[1] - d[1] * fx - n[1] * yc]], np.float32)  # fmt: skip
    h, w = rake["alpha"].shape
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    moved = corners @ matrix[:, :2].T + matrix[:, 2]
    x0, y0 = np.floor(moved.min(axis=0)).astype(int) - 30
    x1, y1 = np.ceil(moved.max(axis=0)).astype(int) + 30
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, WIDTH), min(y1, HEIGHT)
    if x1 <= x0 or y1 <= y0:
        return
    shift = matrix.copy()
    shift[:, 2] -= (x0, y0)
    size = (x1 - x0, y1 - y0)
    premult = cv2.warpAffine(rake["premult"], shift, size, flags=cv2.INTER_LINEAR)
    alpha = cv2.warpAffine(rake["alpha"], shift, size, flags=cv2.INTER_LINEAR)
    premult, alpha = cv2.GaussianBlur(premult, (0, 0), 0.6), cv2.GaussianBlur(alpha, (0, 0), 0.6)
    window = canvas[y0:y1, x0:x1]
    move = np.float32([[1, 0, 3], [0, 1, 11]])  # the shadow falls a little below and right
    cast = cv2.GaussianBlur(cv2.warpAffine(alpha, move, size), (0, 0), 5.0) * 0.36
    window *= (1 - cast)[..., None]
    window[:] = window * (1 - alpha[..., None]) + premult


def blade_polygon(front: np.ndarray, d: np.ndarray, width: float) -> np.ndarray:
    """The blade's four corners (front-left, front-right, back-right, back-left)."""
    n = np.array([-d[1], d[0]])
    back = front - d * BLADE_T
    return np.array([front - n * width / 2, front + n * width / 2,
                     back + n * width / 2, back - n * width / 2])  # fmt: skip


def blade_inside(front: np.ndarray, d: np.ndarray, width: float, margin: float = 6.0) -> bool:
    """True when any part of the blade is within ``margin`` px of the picture."""
    poly = blade_polygon(front, d, width)
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    cv2.fillConvexPoly(mask, np.round(poly * 4).astype(np.int32), 1, cv2.LINE_8, 2)
    if margin > 0:
        mask = cv2.dilate(mask, np.ones((int(2 * margin) + 1,) * 2, np.uint8))
    return bool(mask.any())


def eased(length: float, vmax: float = SPEED, ramp: float = RAMP) -> np.ndarray:
    """Positions (0 to ``length``) of a move at a steady ``vmax`` with smooth start and stop."""
    seconds = length / vmax + ramp
    frames = max(int(np.ceil(seconds * FPS)), 2)
    grid = np.linspace(0, seconds, 4001)
    up = np.sin(np.pi / 2 * np.clip(grid / (ramp / 2 * 2), 0, 1)) ** 2
    down = np.sin(np.pi / 2 * np.clip((seconds - grid) / (ramp / 2 * 2), 0, 1)) ** 2
    speed = up * down
    done = np.concatenate([[0.0], np.cumsum((speed[1:] + speed[:-1]) / 2)])
    done /= done[-1]
    return np.interp(np.arange(frames + 1) * seconds / frames, grid, done) * length


# ---- the scene: everything measured on one sample's photographs
class Scene:
    """A sample's photographs, balls, empty table, shadows, plaque and radius model."""

    def __init__(self, sample: str) -> None:
        self.sample = sample
        self.cfg = SAMPLES[sample]
        design = OLD / sample / "design"
        self.photo = cv2.imread(str(design / "natural_first.png"))
        self.last = cv2.imread(str(design / "natural_last.png"))
        self.balls = detect_balls(self.photo, self.cfg)
        last_balls = detect_balls(self.last, self.cfg)
        self.target = np.mean([b["centre"] for b in last_balls], axis=0)
        self.abstract = abstract_order(sample, self.cfg["counts"])
        self.plaque = find_plaque(self.photo, self.cfg["display"])
        if len(self.plaque["words"]) != 4:
            raise RuntimeError(f"{sample}: expected four words on the plaque")
        self.total = len(self.balls)
        self.start_count = self.cfg["counts"]["red"]
        # the cloth's ball radius against height in the picture (a line), from both photographs
        everyone = self.balls + last_balls
        self.fit = np.polyfit([b["centre"][1] for b in everyone], [b["r"] for b in everyone], 1)
        self.empty = empty_table(self.photo, self.balls, self.plaque["mask"])
        self.shadows = group_shadows(self.photo, self.empty, self.balls)
        self.sprites = ball_sprites(self.photo, self.balls)
        self.pos0 = np.array([b["centre"] for b in self.balls], np.float64)
        self.rad0 = np.array([b["r"] for b in self.balls], np.float64)
        self.clusters = {
            c: [b["id"] for b in self.balls if b["colour"] == c] for c in self.cfg["counts"]
        }
        self.style = plaque_style(self.photo, self.plaque, self.cfg["display"], self.start_count)
        self.patch = plaque_patch(self.photo, self.plaque, self.cfg["display"], self.style)
        # each cluster's piece of the empty table (a feathered hole), for when it first moves
        self.holes: dict[str, tuple] = {}
        labels = self.empty["labels"]
        for colour, ids in self.clusters.items():
            wanted = {
                int(labels[int(round(self.pos0[i, 1])), int(round(self.pos0[i, 0]))]) for i in ids
            }
            wanted.discard(0)
            ys, xs = np.nonzero(np.isin(labels, list(wanted)))
            x0, y0 = max(int(xs.min()) - 8, 0), max(int(ys.min()) - 8, 0)
            x1, y1 = min(int(xs.max()) + 9, WIDTH), min(int(ys.max()) + 9, HEIGHT)
            keep = np.isin(labels[y0:y1, x0:x1], list(wanted)).astype(np.float32)
            feather = cv2.GaussianBlur(keep, (0, 0), 2.0)
            self.holes[colour] = ((x0, y0, x1, y1), feather[..., None])

    def scale(self, y_from: float, y_to: float) -> float:
        """How much a ball grows or shrinks moving from height ``y_from`` to ``y_to``."""
        return float(np.polyval(self.fit, y_to) / np.polyval(self.fit, y_from))

    def render(self, pos: np.ndarray, rad: np.ndarray, touched: set[str],
               rake: dict[str, Any] | None, count: int) -> np.ndarray:  # fmt: skip
        """One frame: the photograph, with every group that has moved redrawn where it is now."""
        canvas = self.photo.astype(np.float32).copy()
        if count != self.start_count:
            (x0, y0, x1, y1), strip = plaque_with(self.photo, self.patch, self.style, count)
            canvas[y0:y1, x0:x1] = strip
        clean = self.empty["clean"]
        for colour in touched:
            (x0, y0, x1, y1), alpha = self.holes[colour]
            canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - alpha) + clean[y0:y1, x0:x1] * alpha
        for colour in touched:  # the group's own soft shadow, moved and scaled with it
            shadow, ids = self.shadows[colour], self.clusters[colour]
            c0, now = self.pos0[ids].mean(axis=0), pos[ids].mean(axis=0)
            s = float(np.mean(rad[ids] / self.rad0[ids]))
            bx0, by0, bx1, by1 = shadow["box"]
            full = np.float32([[s, 0, now[0] - s * c0[0]], [0, s, now[1] - s * c0[1]]])
            corners = np.float32([[bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1]])
            moved = corners @ full[:, :2].T + full[:, 2]
            wx0, wy0 = np.floor(moved.min(axis=0)).astype(int) - 2
            wx1, wy1 = np.ceil(moved.max(axis=0)).astype(int) + 2
            wx0, wy0, wx1, wy1 = max(wx0, 0), max(wy0, 0), min(wx1, WIDTH), min(wy1, HEIGHT)
            if wx1 <= wx0 or wy1 <= wy0:
                continue
            window = self._warp(shadow["map"], full, (bx0, by0), (wx0, wy0, wx1, wy1), 1.0)
            canvas[wy0:wy1, wx0:wx1] *= window
        order = sorted((i for c in touched for i in self.clusters[c]), key=lambda i: pos[i][1])
        for i in order:
            sprite = self.sprites[i]
            s = float(rad[i] / self.rad0[i])
            full = np.float32([[s, 0, pos[i][0] - s * self.pos0[i][0]],
                               [0, s, pos[i][1] - s * self.pos0[i][1]]])  # fmt: skip
            sx0, sy0 = sprite["origin"]
            h, w = sprite["alpha"].shape
            corners = np.float32([[sx0, sy0], [sx0 + w, sy0], [sx0 + w, sy0 + h], [sx0, sy0 + h]])
            moved = corners @ full[:, :2].T + full[:, 2]
            wx0, wy0 = np.floor(moved.min(axis=0)).astype(int) - 1
            wx1, wy1 = np.ceil(moved.max(axis=0)).astype(int) + 1
            wx0, wy0, wx1, wy1 = max(wx0, 0), max(wy0, 0), min(wx1, WIDTH), min(wy1, HEIGHT)
            if wx1 <= wx0 or wy1 <= wy0:
                continue
            premult = self._warp(sprite["premult"], full, (sx0, sy0), (wx0, wy0, wx1, wy1), 0.0)
            alpha = self._warp(sprite["alpha"], full, (sx0, sy0), (wx0, wy0, wx1, wy1), 0.0)
            window = canvas[wy0:wy1, wx0:wx1]
            a = alpha[..., None] if alpha.ndim == 2 else alpha
            window[:] = window * (1 - a) + premult
        if rake is not None:
            paste_rake(canvas, rake["sprite"], rake["front"], rake["d"])
        return np.clip(canvas + 0.5, 0, 255).astype(np.uint8)

    @staticmethod
    def _warp(
        layer: np.ndarray, full: np.ndarray, origin: tuple, window: tuple, border: float
    ) -> np.ndarray:
        """``layer`` (its top-left corner at ``origin`` in the frame) moved by the frame-to-frame
        similarity ``full`` and cut to ``window``; outside the layer is ``border``."""
        ox, oy = origin
        wx0, wy0, wx1, wy1 = window
        # layer pixel (u, v) sits at frame (ox + u, oy + v) and goes to full @ (x, y, 1)
        move_x = full[0, 0] * ox + full[0, 1] * oy + full[0, 2] - wx0
        move_y = full[1, 0] * ox + full[1, 1] * oy + full[1, 2] - wy0
        forward = np.float32([[full[0, 0], full[0, 1], move_x], [full[1, 0], full[1, 1], move_y]])
        value = (border,) * 3 if layer.ndim == 3 else border
        return cv2.warpAffine(layer, forward, (wx1 - wx0, wy1 - wy0), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=value)  # fmt: skip


# ---- the pushes
def displaced(scene: Scene, pos: np.ndarray, rad: np.ndarray, ids: list[int], d: np.ndarray,
              t: float) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The group ``ids`` pushed ``t`` px along ``d``: positions and radii of its balls.

    The group keeps its shape; as it moves up or down the picture its balls change size by what
    the cloth's perspective asks (the offsets from its centre change with them).
    """
    points, radii = pos[ids], rad[ids]
    start = points.mean(axis=0)
    now = start + t * d
    sigma = scene.scale(start[1], now[1])
    return now + sigma * (points - start), sigma * radii


def solve_push(scene: Scene, pos: np.ndarray, rad: np.ndarray, group: list[int],
               target: list[int], others: list[int], d: np.ndarray) -> dict[str, Any]:  # fmt: skip
    """How far the group goes along ``d`` before its nearest ball is 2 px from the target's."""

    def gaps(t: float) -> tuple[float, float, int | None]:
        points, radii = displaced(scene, pos, rad, group, d, t)
        edge = np.hypot(*(points[:, None, :] - pos[target][None, :, :]).transpose(2, 0, 1))
        edge = edge - radii[:, None] - rad[target][None, :]
        near_other, hit = np.inf, None
        if others:
            far = np.hypot(*(points[:, None, :] - pos[others][None, :, :]).transpose(2, 0, 1))
            far = far - radii[:, None] - rad[others][None, :]
            near_other = float(far.min())
            hit = others[int(np.unravel_index(far.argmin(), far.shape)[1])]
        return float(edge.min()), near_other, hit

    if gaps(0.0)[0] <= CONTACT_GAP:
        raise RuntimeError("the group already touches its target")
    t, step, collided = 0.0, 0.5, []
    while t < 4000:
        t += step
        gap, other, hit = gaps(t)
        if other <= 1.0 and hit not in collided:
            collided.append(hit)
        if gap <= CONTACT_GAP:
            lo, hi = t - step, t  # bisect to a gap of exactly CONTACT_GAP
            for _ in range(30):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if gaps(mid)[0] > CONTACT_GAP else (lo, mid)
            return {"length": (lo + hi) / 2, "collided_with": collided}
    raise RuntimeError("the group never reaches its target")


def final_push(scene: Scene, pos: np.ndarray, group: list[int]) -> tuple[np.ndarray, float]:
    """Direction and length of the last push: the group's centre onto the target centre."""
    here = pos[group].mean(axis=0)
    move = scene.target - here
    length = float(np.hypot(*move))
    return (move / length if length > 0 else np.array([1.0, 0.0])), length


def plan(scene: Scene) -> list[dict[str, Any]]:
    """Every push of the clip: who moves, which way, how far, and the state it ends in."""
    pos, rad = scene.pos0.copy(), scene.rad0.copy()
    group = list(scene.clusters["red"])
    waiting = {c: list(ids) for c, ids in scene.clusters.items() if c != "red"}
    pushes: list[dict[str, Any]] = []
    for colour in scene.abstract["order"]:
        target = waiting.pop(colour)
        others = [i for ids in waiting.values() for i in ids]
        d = pos[target].mean(axis=0) - pos[group].mean(axis=0)
        d = d / np.hypot(*d)
        solved = solve_push(scene, pos, rad, group, target, others, d)
        entry = {"kind": "merge", "target": colour, "group": list(group), "d": d,
                 "length": solved["length"], "collided_with": solved["collided_with"],
                 "pos": pos.copy(), "rad": rad.copy(), "joins": target}  # fmt: skip
        points, radii = displaced(scene, pos, rad, group, d, solved["length"])
        pos[group], rad[group] = points, radii
        group = group + target
        pushes.append(entry)
    d, length = final_push(scene, pos, group)
    if length >= SKIP_FINAL:
        pushes.append({"kind": "final", "target": "centre", "group": list(group), "d": d,
                       "length": length, "collided_with": [], "pos": pos.copy(),
                       "rad": rad.copy(), "joins": []})  # fmt: skip
        points, radii = displaced(scene, pos, rad, group, d, length)
        pos[group], rad[group] = points, radii
    scene.end_pos, scene.end_rad = pos, rad
    return pushes


def blade_for(scene: Scene, push: dict[str, Any]) -> dict[str, Any]:
    """The rake's blade for a push: width, travel in and out, and swath conflicts."""
    d = push["d"]
    n = np.array([-d[1], d[0]])
    ids = push["group"]
    start = displaced(scene, push["pos"], push["rad"], ids, d, 0.0)
    end = displaced(scene, push["pos"], push["rad"], ids, d, push["length"])
    spans = []
    for points, radii in (start, end):
        side = points @ n
        spans.append(float((side + radii).max() - (side - radii).min()))
    mid = 0.5 * ((start[0] @ n - start[1]).min() + (start[0] @ n + start[1]).max())
    rear_end = float((end[0] @ d - end[1]).min())
    narrowest = max(spans) + 16.0
    width = max(BLADE_W, max(spans) + 30.0)
    while True:
        # stationary balls the blade would sweep over (ahead of the rake's start, up to the end
        # pose of the group, within the blade's width)
        swept = []
        for i in range(len(scene.balls)):
            if i in ids or i in push["joins"]:
                continue
            p = push["pos"][i]
            if (abs(float(p @ n) - mid) < width / 2 + push["rad"][i] + 3
                    and float(p @ d) < rear_end):  # fmt: skip
                swept.append(i)
        if not swept or width <= narrowest + 1e-6:
            break
        width = max(width - 5.0, narrowest)
    return {"width": width, "swept_over": swept}


def blade_front(scene: Scene, push: dict[str, Any], t: float, slack: float) -> np.ndarray:
    """The blade's front-centre point: group pushed ``t`` px, blade ``slack`` px behind it."""
    d = push["d"]
    n = np.array([-d[1], d[0]])
    points, radii = displaced(scene, push["pos"], push["rad"], push["group"], d, t)
    along = float((points @ d - radii).min())  # the group's rearmost edge
    side = points @ n
    mid = 0.5 * float((side - radii).min() + (side + radii).max())
    return d * (along - 1.0 - slack) + n * mid


def way_out(scene: Scene, push: dict[str, Any], t: float) -> float:
    """How far back the blade has to go from its pose at ``t`` to be wholly out of the picture."""
    slack = 0.0
    while blade_inside(blade_front(scene, push, t, slack), push["d"], push["blade"]["width"]):
        slack += 5.0
        if slack > 4000:
            raise RuntimeError("the blade never leaves the picture")
    return slack + 5.0


PART_MAX = 226  # frames: Omni takes at most 10 s (240 frames) of a part, and two are held spare


def timeline(scene: Scene, pushes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The clip frame by frame: ``{"push", "phase", "t", "slack", "count"}`` per frame."""
    frames: list[dict[str, Any]] = []
    count = scene.start_count
    hold = {"push": None, "phase": "hold", "t": 0.0, "slack": None}
    frames += [dict(hold, count=count) for _ in range(START_HOLD)]
    for p, push in enumerate(pushes):
        blade = push["blade"]
        forward = eased(blade["d_out"] + push["length"])
        base = len(frames)
        head = START_HOLD if p == 0 else STILL // 2
        for position in forward:
            s = position - blade["d_out"]
            frames.append({"push": p, "phase": "forward", "t": max(s, 0.0), "slack": max(-s, 0.0),
                           "count": count})  # fmt: skip
        contact = len(frames) - 1
        if push["kind"] == "merge":
            count += len(push["joins"])
        frames += [{"push": p, "phase": "hold", "t": push["length"], "slack": 0.0, "count": count}
                   for _ in range(CONTACT_HOLD)]  # fmt: skip
        tail = STILL // 2 if p < len(pushes) - 1 else END_HOLD
        room = PART_MAX - head - tail - (contact - base + 1) - CONTACT_HOLD
        speed = SPEED
        while len(eased(blade["d_ret"], speed)) - 1 > room and speed < 340:
            speed += 10.0
        for u in eased(blade["d_ret"], speed)[1:]:
            frames.append({"push": p, "phase": "retreat", "t": push["length"], "slack": float(u),
                           "count": count})  # fmt: skip
        push["frames"] = {"enter": base, "contact": contact, "hold_to": contact + CONTACT_HOLD,
                          "out": len(frames) - 1, "retreat_speed": speed}  # fmt: skip
        if p < len(pushes) - 1:
            push["still"] = [len(frames), len(frames) + STILL - 1]
            frames += [{"push": p, "phase": "still", "t": push["length"], "slack": None,
                        "count": count} for _ in range(STILL)]  # fmt: skip
        else:
            push["still"] = [len(frames), len(frames) + END_HOLD - 1]
            frames += [{"push": p, "phase": "end", "t": push["length"], "slack": None,
                        "count": count} for _ in range(END_HOLD)]  # fmt: skip
    return frames


def frame_state(scene: Scene, pushes: list[dict[str, Any]], spec: dict[str, Any]) -> tuple:
    """Ball positions and radii in a frame of the timeline."""
    p = spec["push"]
    if p is None:
        return scene.pos0.copy(), scene.rad0.copy()
    push = pushes[p]
    pos, rad = push["pos"].copy(), push["rad"].copy()
    points, radii = displaced(scene, pos, rad, push["group"], push["d"], spec["t"])
    pos[push["group"]], rad[push["group"]] = points, radii
    return pos, rad


def build(sample: str, scene: Scene | None = None) -> dict[str, Any]:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-29/{sample}"
    scene = scene or Scene(sample)
    pushes = plan(scene)
    rakes: dict[int, dict[str, Any]] = {}
    for push in pushes:
        push["blade"] = blade_for(scene, push)
        push["blade"]["d_out"] = way_out(scene, push, 0.0)
        push["blade"]["d_ret"] = way_out(scene, push, push["length"])
        width = int(round(push["blade"]["width"]))
        push["blade"]["width"] = float(width)
        rakes.setdefault(width, make_rake(float(width)))
    specs = timeline(scene, pushes)
    frames: list[np.ndarray] = []
    centres, radii, touched_log, rake_log = [], [], [], []
    touched: set[str] = set()
    for k, spec in enumerate(specs):
        pos, rad = frame_state(scene, pushes, spec)
        rake = None
        if spec["push"] is not None and spec["slack"] is not None:
            push = pushes[spec["push"]]
            if spec["t"] > 1e-6:
                touched |= {scene.balls[i]["colour"] for i in push["group"]}
            limit = push["blade"]["d_out"] if spec["phase"] == "forward" else push["blade"]["d_ret"]
            if spec["slack"] < limit - 1.0:
                front = blade_front(scene, push, spec["t"], spec["slack"])
                sprite = rakes[int(push["blade"]["width"])]
                rake = {"sprite": sprite, "front": front, "d": push["d"]}
        elif spec["push"] is not None:
            touched |= {scene.balls[i]["colour"] for i in pushes[spec["push"]]["group"]}
        frames.append(scene.render(pos, rad, set(touched), rake, spec["count"]))
        centres.append([[round(float(x), 2), round(float(y), 2)] for x, y in pos])
        radii.append([round(float(r), 2) for r in rad])
        touched_log.append(sorted(touched))
        rake_log.append(
            None
            if rake is None
            else {
                "front": [round(float(v), 1) for v in rake["front"]],
                "d": [round(float(v), 4) for v in rake["d"]],
            }
        )
    frames[0] = scene.photo.copy()  # the first frame is the photograph, pixel for pixel
    cuts = [p["still"][0] + STILL // 2 for p in pushes[:-1]]
    seconds = len(frames) / FPS
    spec_out = {"prompt": PROMPT.format(n=scene.total), "references": ["first.png"],
                "duration_s": round(seconds, 3), "cuts": cuts}  # fmt: skip
    folder = restage.write_design(item, frames, spec_out)
    final = np.mean(centres[-1], axis=0)
    balls = [
        {
            "id": b["id"],
            "colour": b["colour"],
            "radius": round(b["r"], 2),
            "start": [round(b["centre"][0], 2), round(b["centre"][1], 2)],
        }
        for b in scene.balls
    ]
    push_records = []
    for i, p in enumerate(pushes):
        push_records.append(
            {
                "index": i,
                "kind": p["kind"],
                "target": p["target"],
                "moves": p["group"],
                "joins": p["joins"],
                "direction": [round(float(v), 4) for v in p["d"]],
                "length_px": round(p["length"], 1),
                "blade_width": p["blade"]["width"],
                "blade_in_px": round(p["blade"]["d_out"], 1),
                "blade_out_px": round(p["blade"]["d_ret"], 1),
                "frames": p["frames"],
                "still": p["still"],
                "collided_with": p["collided_with"],
                "blade_sweeps_over": p["blade"]["swept_over"],
            }
        )
    style = {k: (float(v) if isinstance(v, np.floating) else v) for k, v in scene.style.items()}
    plaque = {
        "corners": scene.plaque["corners"],
        "text_rows": list(scene.plaque["text_rows"]),
        "words": [list(w) for w in scene.plaque["words"]],
        "count_box": list(scene.patch["box"]),
        "style": style,
    }
    report = {
        "item": item,
        "sample": sample,
        "fps": FPS,
        "frames": len(frames),
        "seconds": round(seconds, 2),
        "balls": balls,
        "total": scene.total,
        "start_count": scene.start_count,
        "merge_order": scene.abstract["order"],
        "abstract": scene.abstract,
        "radius_fit": [float(v) for v in scene.fit],
        "pushes": push_records,
        "cuts": cuts,
        "stills": [p["still"] for p in pushes],
        "start_hold": START_HOLD,
        "end_hold": END_HOLD,
        "final_centre": [round(float(v), 2) for v in final],
        "target_centre": [round(float(v), 2) for v in scene.target],
        "final_distance_px": round(float(np.hypot(*(final - scene.target))), 2),
        "plaque": plaque,
        "count": [s["count"] for s in specs],
        "phase": [s["phase"] for s in specs],
        "push_of_frame": [s["push"] for s in specs],
        "centres": centres,
        "radii": radii,
        "touched": touched_log,
        "rake": rake_log,
    }
    (folder / "composite.json").write_text(json.dumps(report))
    return report


def main() -> None:
    """Build the named samples (default: all three) and print their plans."""
    for sample in sys.argv[1:] or list(SAMPLES):
        r = build(sample)
        print(f"{r['item']}: {r['total']} balls, order {r['merge_order']}, {r['frames']} frames "
              f"({r['seconds']} s), cuts {r['cuts']}, final {r['final_centre']} vs target "
              f"{r['target_centre']} ({r['final_distance_px']} px)")  # fmt: skip
        for p in r["pushes"]:
            print("  push", p["index"], p["kind"], "->", p["target"], "length", p["length_px"],
                  "dir", p["direction"], "blade", p["blade_width"], "in/out", p["blade_in_px"],
                  p["blade_out_px"], "frames", p["frames"], "collided", p["collided_with"],
                  "sweeps", p["blade_sweeps_over"])  # fmt: skip


if __name__ == "__main__":
    main()
