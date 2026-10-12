"""G-54 re-staged: pairs of glass vessels on a lab wall, joined by tubes that fill with colour.

The owner replaced the abstract "connecting colour" diagram with a chemistry lab (2026-10-12).
Each abstract shape becomes one glass vessel at the shape's place (a square a beaker, a triangle a
conical flask, a circle a round-bottom flask), standing on a small steel wall shelf drawn under
it. The two vessels of a pair share the pair's colour and are joined by one clear tube from the
mouth of the higher vessel to the mouth of the lower one. In the first frame the higher vessel is
three-quarters full and the lower holds a little of the same colour; every tube is empty. Then,
all pairs at once, the colour runs down each tube from its upper end (the abstract curve being
drawn), and once it has arrived the upper level sinks and the lower one rises. The end: every
tube full, the upper vessel a quarter full and the lower two-thirds.

The vessels are one photograph of three empty glass vessels on pure green
(``assets/g54_glass.png``) keyed as glass: where a pixel still shows the green it is see-through
(alpha from how green it is), and the rims, edges and highlights stay on top. The water is drawn
INSIDE each vessel's inner outline, under that glass layer. Every answer (which vessels are
paired, which is higher, how far each colour has run, each level) is drawn by this script, so it
holds by construction and ``design/composite.json`` records it for ``g54_check.py``.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g54_flasks.py
"""

from __future__ import annotations

import glob
import itertools
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/G-54_*"))[0])
ASSETS = restage.RUN / "assets"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
DURATION_S = 5
FPS = restage.FPS
STILL_S, ARRIVE_S, LEVELS_END_S = 0.4, 2.4, 4.0  # colour leaves at 0.4 s, arrives at 2.4 s
RAISE_PX, SAME_HEIGHT_PX = 45, 25  # a pair this level is made unequal by raising one vessel
UPPER_LEVELS, LOWER_LEVELS = (0.75, 0.25), (0.22, 0.667)  # of the vessel's body, first -> last
KINDS = {"square": 0, "triangle": 1, "circle": 2}  # beaker, conical flask, round-bottom flask
KIND_NAMES = ("beaker", "conical flask", "round-bottom flask")
ASPECT = 0.6  # vessel width over height (the photograph's vessels are 0.55 to 0.58)
SHELF_BELOW, SHELF_OVER = 26, 1.3  # px under a vessel's base the shelf takes; shelf width / vessel
HEADROOM = 34  # px above a vessel that no other vessel may take (a tube leaves upward)
ARCH = 50  # px above the highest mouth that a tube's arch may take
TUBE_W, WATER_W = 8.0, 5.0
WATER_ALPHA = 0.85
BAND = (14, 616)  # rows the vessels, their shelves and the tubes' arches may use (bench below)
MIN_HEIGHT = 76  # the smallest vessel (px) worth building
PROMPT = (
    "Make Video1 look like real camera footage of a chemistry lab: glass vessels on small wall "
    "shelves, joined in pairs by clear tubes, and in each pair coloured water runs through the "
    "tube from the higher vessel down into the lower one. Image1 is the first frame. Keep every "
    "vessel and tube exactly where Video1 has it, keep each water's colour exactly as in Video1, "
    "and move the water exactly as Video1 does: the colour advances along each tube at the same "
    "moments, and the levels sink and rise as in Video1. No water changes colour or appears "
    "anywhere else." + restage.LOCK
)


# ---- the abstract sample
def shapes(sample: str) -> list[dict[str, Any]]:
    """Kind, centre, size (abstract pixels) and RGB colour of each shape in the first frame."""
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = (hsv[..., 1] > 60).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        x, y, w, h, area = stats[k]
        if area < 150:
            continue
        fill = area / (w * h)
        kind = "square" if fill > 0.9 else "circle" if fill > 0.7 else "triangle"
        rgb = np.median(frame[labels == k], axis=0)[::-1].astype(int)
        found.append({"kind": kind, "centre": [float(c) for c in centres[k]],
                      "size": float(w + h) / 2, "rgb": rgb.tolist(),
                      "mask": labels == k})  # fmt: skip
    return found


def pair_up(found: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Index pairs of the shapes that share a colour."""
    by_colour: dict[tuple, list[int]] = {}
    for k, one in enumerate(found):
        by_colour.setdefault(tuple(one["rgb"]), []).append(k)
    pairs = [tuple(v) for v in by_colour.values()]
    if any(len(p) != 2 for p in pairs):
        raise RuntimeError(f"colours not in pairs: {pairs}")
    return sorted(pairs)  # type: ignore[arg-type]


def abstract_curve(sample: str, found: list[dict], pair: tuple[int, int]) -> list[list[float]]:
    """The curve the abstract clip draws for a pair, from the final frame, as (x, y) in 512 px."""
    final = cv2.imread(str(BENCH / sample / "final_frame.png")).astype(np.int16)
    rgb = np.array(found[pair[0]]["rgb"][::-1], np.int16)  # BGR
    near = (np.abs(final - rgb).max(axis=2) < 22).astype(np.uint8)
    for one in found:
        near[cv2.dilate(one["mask"].astype(np.uint8), np.ones((9, 9), np.uint8)) > 0] = 0
    ys, xs = np.nonzero(near)
    if len(xs) < 5:
        return []
    a, b = (np.array(found[k]["centre"]) for k in pair)
    chord = (b - a) / np.linalg.norm(b - a)
    t = (xs - a[0]) * chord[0] + (ys - a[1]) * chord[1]
    order = np.argsort(t)
    points = np.stack([xs, ys], 1)[order].astype(float)
    bins = np.array_split(points, min(24, len(points) // 3))
    return [[round(float(v), 1) for v in b.mean(axis=0)] for b in bins if len(b)]


# ---- glass
def key_glass(sheet: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Keyed glass: BGR (despilled) and alpha of a photograph of glass on pure green.

    A pixel's alpha is 1 minus how green it still is, against the green around it: where the
    ground shows through the glass it stays see-through, and rims, edges and highlights (which
    are not green) stay on top.
    """
    im = sheet.astype(np.float32)
    greenness = im[..., 1] - np.maximum(im[..., 0], im[..., 2])
    ground = (greenness > 0.93 * np.percentile(greenness, 90)).astype(np.float32)
    weight = cv2.GaussianBlur(ground, (0, 0), 60)
    around = cv2.GaussianBlur(greenness * ground, (0, 0), 60) / np.maximum(weight, 1e-3)
    alpha = np.clip(1 - greenness / np.maximum(around, 1.0), 0, 1)
    colour = np.stack(
        [cv2.GaussianBlur(im[..., k] * ground, (0, 0), 60) / np.maximum(weight, 1e-3)
         for k in range(3)], -1)  # fmt: skip
    a = np.clip((alpha - 0.03) / 0.97, 0, 1)[..., None]
    front = np.clip((im - (1 - a) * colour) / np.maximum(a, 0.05), 0, 255)
    spill = np.maximum(front[..., 1] - np.maximum(front[..., 0], front[..., 2]), 0)
    front[..., 1] -= spill
    return front, a[..., 0]


def silhouettes(alpha: np.ndarray) -> list[tuple[np.ndarray, tuple[int, int, int, int]]]:
    """Filled silhouette mask and box (x, y, w, h) of each vessel, left to right."""
    edges = (alpha > 0.25).astype(np.uint8)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    found = []
    for contour in contours:
        if cv2.contourArea(contour) < 20000:
            continue
        filled = np.zeros(alpha.shape, np.uint8)
        cv2.drawContours(filled, [contour], -1, 255, -1)
        found.append((filled, cv2.boundingRect(contour)))
    found.sort(key=lambda f: f[1][0])
    if len(found) != 3:
        raise RuntimeError(f"{len(found)} vessels found in the glass photograph, 3 wanted")
    return found


def load_glass() -> list[dict[str, Any]]:
    """The three keyed vessels (beaker, conical flask, round-bottom flask), full size."""
    sheet = cv2.imread(str(ASSETS / "g54_glass.png"))
    front, alpha = key_glass(sheet)
    out = []
    for filled, (x, y, w, h) in silhouettes(alpha):
        pad = 4
        box = (slice(y - pad, y + h + pad), slice(x - pad, x + w + pad))
        out.append({"bgr": front[box], "alpha": alpha[box], "sil": (filled[box] > 0)
                    .astype(np.float32)})  # fmt: skip
    return out


def rows_of(mask: np.ndarray) -> np.ndarray:
    """Width of a binary mask on each row."""
    return (mask > 0.5).sum(axis=1)


def vessel_sprite(raw: dict[str, np.ndarray], height: int, kind: int) -> dict[str, Any]:
    """A keyed vessel scaled to ``height`` px, with its inner outline, body rows and mouth."""
    factor = height / raw["alpha"].shape[0]
    size = (max(int(round(raw["alpha"].shape[1] * factor)), 8), height)
    pre = cv2.resize(raw["bgr"] * raw["alpha"][..., None], size, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(raw["alpha"], size, interpolation=cv2.INTER_AREA)
    bgr = pre / np.maximum(alpha[..., None], 0.02)
    sil = cv2.resize(raw["sil"], size, interpolation=cv2.INTER_AREA) > 0.5
    ys = np.flatnonzero(sil.any(axis=1))
    top, bottom = int(ys[0]), int(ys[-1])
    wall = max(2, int(round(0.026 * sil.shape[1])))  # the glass wall, to keep water inside it
    interior = cv2.erode(sil.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                         (2 * wall + 1, 2 * wall + 1)))  # fmt: skip
    base = int(round(bottom - 0.035 * height))  # thick glass floor
    interior[base + 1 :] = 0
    widths = rows_of(interior)
    if kind == 0:  # beaker: full to just under the rim
        cap = top + int(0.13 * height)
    else:  # flask: full to the base of the neck, where the width first grows past the neck's
        band = widths[top + int(0.2 * height) : top + int(0.3 * height)]
        neck = float(np.median(band[band > 0]))
        grown = np.flatnonzero(widths[top + 6 :] > 1.35 * neck)
        cap = top + 6 + int(grown[0])
    inside = np.flatnonzero(sil[top + int(0.06 * height)])
    mouth_x = float(inside.mean()) if len(inside) else sil.shape[1] / 2
    return {"bgr": bgr.astype(np.float32), "alpha": np.clip(alpha, 0, 1) ** 1.35,
            "sil": sil.astype(np.float32), "interior": interior.astype(np.float32),
            "top": top, "bottom": bottom, "base": base, "cap": cap, "mouth_x": mouth_x,
            "width": sil.shape[1], "height": height}  # fmt: skip


# ---- layout
def layout(found: list[dict], pairs: list[tuple[int, int]]) -> dict[str, Any]:
    """Vessel centres (frame px), common height and the choice of vessel to raise.

    The abstract cluster is scaled uniformly (as large as will fit) and centred on the frame;
    a pair within ``SAME_HEIGHT_PX`` of one height gets one vessel raised by ``RAISE_PX``.
    """
    abstract = np.array([f["centre"] for f in found])
    middle = (abstract.min(axis=0) + abstract.max(axis=0)) / 2
    size = float(np.mean([f["size"] for f in found]))
    best: dict[str, Any] | None = None
    for scale in np.arange(2.2, 0.99, -0.05):
        base = (abstract - middle) * scale
        level = [p for p in pairs if abs(base[p[0], 1] - base[p[1], 1]) < SAME_HEIGHT_PX]
        for combo in itertools.product((0, 1), repeat=len(level)):
            at = base.copy()
            for p, choice in zip(level, combo):  # up by 45 px, and clear of the partner by 45
                at[p[choice], 1] = min(at[p[choice], 1], at[p[1 - choice], 1]) - RAISE_PX
            for height in range(int(min(150, 1.3 * size * scale)), MIN_HEIGHT - 1, -2):
                width = ASPECT * height
                ok = True
                for i, j in itertools.combinations(range(len(at)), 2):
                    near = abs(at[i, 0] - at[j, 0]) < SHELF_OVER * width + 20
                    top_i, top_j = (
                        at[i, 1] - height / 2 - HEADROOM,
                        at[j, 1] - height / 2 - HEADROOM,
                    )
                    low_i, low_j = (
                        at[i, 1] + height / 2 + SHELF_BELOW,
                        at[j, 1] + height / 2 + SHELF_BELOW,
                    )
                    if near and top_i < low_j and top_j < low_i:
                        ok = False
                        break
                if not ok:
                    continue
                top = at[:, 1].min() - height / 2 - ARCH  # room for the arch of a tube above
                bottom = at[:, 1].max() + height / 2 + SHELF_BELOW
                span_x = at[:, 0].max() - at[:, 0].min() + SHELF_OVER * width
                if bottom - top > BAND[1] - BAND[0] or span_x > 1160:
                    continue
                if best is None or height > best["height"]:
                    best = {"scale": float(scale), "height": height, "at": at, "raise": combo,
                            "level": level, "top": top, "bottom": bottom}  # fmt: skip
                break
    if best is None:
        raise RuntimeError("no layout fits")
    at = best["at"].copy()
    at[:, 0] += 640 - (at[:, 0].min() + at[:, 0].max()) / 2
    at[:, 1] += (BAND[0] + BAND[1]) / 2 - (best["top"] + best["bottom"]) / 2
    best["at"] = at
    return best


# ---- tubes
def keep_out(vessel: dict[str, Any], shape: tuple[int, int]) -> np.ndarray:
    """Mask of a vessel and its shelf (a tube may not cross it), a few pixels wider."""
    mask = np.zeros(shape, np.uint8)
    x0, y0 = vessel["x0"], vessel["y0"]
    sprite = vessel["sprite"]
    mask[y0 : y0 + sprite["height"], x0 : x0 + sprite["width"]] = sprite["sil"] > 0.5
    half = SHELF_OVER * vessel["W"] / 2
    base = vessel["base_y"]
    cv2.rectangle(mask, (int(vessel["cx"] - half), base), (int(vessel["cx"] + half),
                  base + SHELF_BELOW), 1, -1)  # fmt: skip
    return cv2.dilate(mask, np.ones((9, 9), np.uint8))


def bezier(p: np.ndarray, count: int = 400) -> np.ndarray:
    """Points of a cubic Bezier through four control points."""
    t = np.linspace(0, 1, count)[:, None]
    return (
        (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t**2 * p[2] + t**3 * p[3]
    )


def plan_tubes(vessels: list[dict], pairs: list[tuple[int, int]], shape: tuple) -> list[dict]:
    """One tube per pair: from the higher vessel's mouth to the lower one's, over the top.

    A tube leaves each mouth straight up and arches over. Of the candidate arches, the shortest
    one that crosses no vessel or shelf (other than entering its own two mouths) and keeps clear
    of the tubes already placed is taken; the longest pairs are planned first.
    """
    blocks = [keep_out(v, shape[:2]) for v in vessels]
    order = sorted(pairs, key=lambda p: -abs(vessels[p[0]]["cx"] - vessels[p[1]]["cx"]))
    lifts = (30, 50, 75, 105, 140, 185, 240, 300)
    tilts = (-30, 0, 30)
    placed: list[np.ndarray] = []
    out = {}
    for pair in order:
        up, down = sorted(pair, key=lambda k: vessels[k]["my"])  # the higher vessel first
        a, b = vessels[up], vessels[down]
        p0 = np.array([a["mx"], a["my"] + a["dip"]])
        p3 = np.array([b["mx"], b["my"] + b["dip"]])
        best, best_cost = None, 1e18
        for l0, l1, t0, t1 in itertools.product(lifts, lifts, tilts, tilts):
            ctrl = np.array([p0, p0 + [t0, -l0], p3 + [t1, -l1], p3])
            line = bezier(ctrl)
            xs, ys = np.round(line[:, 0]).astype(int), np.round(line[:, 1]).astype(int)
            if ys.min() < 14 or xs.min() < 14 or xs.max() > shape[1] - 14:
                continue
            bad = 0
            for k, block in enumerate(blocks):
                hit = block[np.clip(ys, 0, shape[0] - 1), xs] > 0
                if k in pair:  # entering its own mouth is allowed, only down in the neck
                    v = vessels[k]
                    mouth = (np.abs(line[:, 0] - v["mx"]) < 24) & (
                        line[:, 1] < v["my"] + v["dip"] + 6
                    )
                    hit &= ~mouth
                bad += int(hit.sum())
            if bad:
                continue
            near = min((np.linalg.norm(line[::8, None] - o[None, ::8], axis=2).min()
                        for o in placed), default=99.0)  # fmt: skip
            if near < 18:
                continue
            length = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
            cost = length + 0.4 * (abs(t0) + abs(t1))
            if cost < best_cost:
                best, best_cost = line, cost
        if best is None:
            raise RuntimeError(f"no tube for pair {pair}")
        placed.append(best)
        out[pair] = {"up": up, "down": down, "line": best}
    return [out[p] for p in pairs]


def resampled(line: np.ndarray, step: float = 1.0) -> np.ndarray:
    """A polyline cut into points ``step`` px apart along its length."""
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    s = np.arange(0, d[-1], step)
    return np.stack([np.interp(s, d, line[:, 0]), np.interp(s, d, line[:, 1])], 1)


# ---- drawing
def steel(width: int, height: int, seed: int) -> np.ndarray:
    """A brushed steel strip (BGR float): bright top edge, lighter middle, dark lower edge."""
    rng = np.random.default_rng(seed)
    column = np.linspace(0, 1, height)
    ramp = 205 - 50 * np.abs(column - 0.35) * 1.4
    ramp[0], ramp[-1] = 238, 120
    streak = rng.normal(0, 4.0, (1, width))
    strip = ramp[:, None] + cv2.GaussianBlur(streak, (0, 0), 6)[0][None, :] * 2.0
    return np.repeat(strip[..., None], 3, axis=2).astype(np.float32) * [1.0, 1.0, 0.98]


def put(canvas: np.ndarray, layer: np.ndarray, alpha: np.ndarray, x: int, y: int) -> None:
    """Blend a layer onto the canvas with its top-left corner at (x, y)."""
    h, w = alpha.shape
    roi = canvas[y : y + h, x : x + w]
    roi[:] = roi * (1 - alpha[..., None]) + layer * alpha[..., None]


def draw_base(plate: np.ndarray, vessels: list[dict]) -> np.ndarray:
    """The wall with every vessel's shadow, shelf (and cork ring) painted on it."""
    canvas = plate.astype(np.float32).copy()
    shadow = np.zeros(canvas.shape[:2], np.float32)
    for v in vessels:
        s = v["sprite"]
        hold = np.zeros_like(shadow)
        hold[v["y0"] : v["y0"] + s["height"], v["x0"] : v["x0"] + s["width"]] = s["sil"] * 0.55
        shadow = np.maximum(shadow, hold)
    canvas = restage.shadow(canvas, shadow, (9, 10), 7.0, 0.30)  # glass: a faint, soft shadow
    for k, v in enumerate(vessels):
        width = int(SHELF_OVER * v["W"])
        x0, y0 = int(v["cx"] - width / 2), v["base_y"]
        slab = steel(width, 9, k)
        hold = np.zeros(canvas.shape[:2], np.float32)
        hold[y0 : y0 + 9 + 14, x0 : x0 + width] = 1.0
        canvas = restage.shadow(canvas, hold, (5, 9), 5.0, 0.33)
        for g in (0.22, 0.78):  # two gussets under the slab, seen edge on
            gx = int(x0 + g * width)
            tri = np.array(
                [[gx - 3, y0 + 9], [gx + 3, y0 + 9], [gx + 3, y0 + 22], [gx - 3, y0 + 18]]
            )
            layer = np.zeros(canvas.shape[:2], np.float32)
            cv2.fillConvexPoly(layer, tri.astype(np.int32), 1.0, cv2.LINE_AA)
            canvas = restage.over(canvas, np.full(canvas.shape, 150.0, np.float32), layer * 0.95)
        put(canvas, slab, np.ones((9, width), np.float32), x0, y0)
        canvas[y0 + 1, x0 + 2 : x0 + width - 2] += 18.0  # the top edge catches the light
        if v["kind"] == 2:  # a round-bottom flask stands in a cork ring on the shelf
            ring_w, ring_h = int(0.62 * v["W"]), max(6, int(0.075 * v["H"]))
            rx, ry = int(v["cx"] - ring_w / 2), y0 - ring_h
            cork = np.zeros((ring_h, ring_w, 3), np.float32) + [78.0, 120.0, 168.0]
            cork *= (0.8 + 0.3 * np.linspace(1, 0, ring_h))[:, None, None]
            round_ = np.ones((ring_h, ring_w), np.float32)
            round_[:, :2] = round_[:, -2:] = 0.5
            put(canvas, cork, round_, rx, ry)
    return canvas


def draw_tube_layers(line: np.ndarray, shape: tuple) -> dict[str, np.ndarray]:
    """The clear tube along ``line``: body, edge and highlight layers as (colour, alpha)."""

    def stroke(points: np.ndarray, width: float) -> np.ndarray:
        layer = np.zeros(shape[:2], np.float32)
        cv2.polylines(layer, [np.round(points * 16).astype(np.int32)], False, 1.0,
                      max(1, int(round(width))), cv2.LINE_AA, 4)  # fmt: skip
        return layer

    body = stroke(line, TUBE_W)
    inner = stroke(line, TUBE_W - 3)
    edge = np.clip(body - inner, 0, 1)
    along = np.gradient(line, axis=0)
    side = np.stack([along[:, 1], -along[:, 0]], 1) / (
        np.linalg.norm(along, axis=1)[:, None] + 1e-6
    )
    side *= np.where(side[:, 1:2] > 0, -1.0, 1.0)  # the normal that points up the picture
    light = stroke(line + side * 2.4, 1.0) * body  # a glint on the upper wall of the glass
    return {"body": body, "edge": edge, "light": light}


def draw_water(canvas: np.ndarray, v: dict, level: float) -> None:
    """Water inside a vessel's inner outline up to ``level`` (0-1 of its body), under the glass."""
    s = v["sprite"]
    row = s["base"] - level * (s["base"] - s["cap"])
    rows = np.arange(s["height"], dtype=np.float32)[:, None]
    below = np.clip(rows - row + 0.5, 0, 1)  # one pixel of soft surface
    inner = s["interior"] * below
    depth = cv2.distanceTransform((s["interior"] > 0.5).astype(np.uint8), cv2.DIST_L2, 3)
    shade = 0.80 + 0.20 * np.clip(depth / 6.0, 0, 1)
    shade *= 1.0 - 0.10 * np.clip((rows - row) / max(s["base"] - row, 1), 0, 1)
    colour = np.array(v["bgr"], np.float32)[None, None] * shade[..., None]
    surface = np.exp(-(((rows - row - 0.5) / 1.1) ** 2))  # a darker line at the surface
    colour = colour * (1 - 0.30 * surface[..., None])
    put(canvas, colour, inner * WATER_ALPHA, v["x0"], v["y0"])


def build(sample: str, plate: np.ndarray, glass: list[dict]) -> dict[str, Any]:
    """Composite, end frames, report and polish request of one sample."""
    item = f"G-54/{sample}"
    found = shapes(sample)
    pairs = pair_up(found)
    plan = layout(found, pairs)
    height = int(plan["height"])
    pair_of = {k: n for n, p in enumerate(pairs) for k in p}
    vessels: list[dict[str, Any]] = []
    for k, one in enumerate(found):
        kind = KINDS[one["kind"]]
        sprite = vessel_sprite(glass[kind], height, kind)
        cx, cy = float(plan["at"][k, 0]), float(plan["at"][k, 1])
        x0, y0 = int(round(cx - sprite["width"] / 2)), int(round(cy - height / 2))
        vessels.append({
            "id": k, "kind": kind, "kind_name": KIND_NAMES[kind], "pair": pair_of[k],
            "rgb": one["rgb"], "bgr": one["rgb"][::-1], "cx": cx, "cy": cy, "W": sprite["width"],
            "H": height, "x0": x0, "y0": y0, "sprite": sprite, "base_y": y0 + sprite["bottom"],
            "mx": x0 + sprite["mouth_x"], "my": float(y0 + sprite["top"] + 3),
            "dip": 0.07 * height,
        })  # fmt: skip
    tubes = plan_tubes(vessels, pairs, plate.shape)
    for t in tubes:
        t["points"] = resampled(t["line"])
        t["length"] = float(len(t["points"]))
        t["layers"] = draw_tube_layers(t["points"], plate.shape)
        vessels[t["up"]]["higher"], vessels[t["down"]]["higher"] = True, False
    base = draw_base(plate, vessels)
    count = DURATION_S * FPS
    t_s = np.arange(count) / FPS
    reach = restage.ease((t_s - STILL_S) / (ARRIVE_S - STILL_S))
    drop = restage.ease((t_s - ARRIVE_S) / (LEVELS_END_S - ARRIVE_S))
    for v in vessels:
        a, b = UPPER_LEVELS if v["higher"] else LOWER_LEVELS
        v["levels"] = a + (b - a) * drop
    frames = []
    for k in range(count):
        frame = base.copy()
        for v in vessels:
            draw_water(frame, v, float(v["levels"][k]))
            s = v["sprite"]
            put(frame, s["bgr"], s["alpha"], v["x0"], v["y0"])
        for t in tubes:
            lay = t["layers"]
            colour = np.array(vessels[t["up"]]["bgr"], np.float32)
            frame = restage.over(frame, np.full(frame.shape, [226.0, 230.0, 232.0], np.float32),
                                 lay["body"] * 0.34)  # fmt: skip
            frame = restage.over(frame, np.full(frame.shape, [120.0, 124.0, 126.0], np.float32),
                                 lay["edge"] * 0.55)  # fmt: skip
            if reach[k] > 0.0:
                n = max(2, int(round(reach[k] * (len(t["points"]) - 1))) + 1)
                water = np.zeros(frame.shape[:2], np.float32)
                cv2.polylines(water, [np.round(t["points"][:n] * 16).astype(np.int32)], False,
                              1.0, int(round(WATER_W)), cv2.LINE_AA, 4)  # fmt: skip
                frame = restage.over(frame, np.full(frame.shape, colour * 0.97, np.float32),
                                     water * 0.95)  # fmt: skip
            frame = restage.over(frame, np.full(frame.shape, 255.0, np.float32),
                                 lay["light"] * 0.75)  # fmt: skip
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    folder = restage.item_dir(item) / "design"
    report = report_of(item, sample, found, pairs, vessels, tubes, reach, plan, frames)
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def report_of(
    item: str,
    sample: str,
    found: list[dict],
    pairs: list,
    vessels: list[dict],
    tubes: list[dict],
    reach: np.ndarray,
    plan: dict,
    frames: list,
) -> dict[str, Any]:
    """What ``g54_check.py`` needs: vessels (kind, colour, place, levels), tubes and timing."""
    out_vessels = []
    for v in vessels:
        s = v["sprite"]
        contours, _ = cv2.findContours((s["interior"] > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)  # fmt: skip
        outline = cv2.approxPolyDP(max(contours, key=cv2.contourArea), 1.0, True)[:, 0, :]
        rows = lambda f: v["y0"] + s["base"] - f * (s["base"] - s["cap"])  # noqa: E731
        out_vessels.append({
            "id": v["id"], "kind": v["kind_name"], "pair": v["pair"], "rgb": v["rgb"],
            "centre": [round(v["cx"], 1), round(v["cy"], 1)], "higher": bool(v["higher"]),
            "box": [v["x0"], v["y0"], v["x0"] + s["width"], v["y0"] + v["H"]],
            "mouth": [round(v["mx"], 1), round(v["my"], 1)],
            "base_row": round(v["y0"] + s["base"], 1), "cap_row": round(v["y0"] + s["cap"], 1),
            "interior_outline": [[int(p[0] + v["x0"]), int(p[1] + v["y0"])] for p in outline],
            "level": [round(float(x), 4) for x in v["levels"]],
            "level_row": [round(float(rows(x)), 1) for x in v["levels"]],
        })  # fmt: skip
    out_tubes = []
    for t in tubes:
        out_tubes.append({
            "pair": vessels[t["up"]]["pair"], "from_vessel": t["up"], "to_vessel": t["down"],
            "rgb": vessels[t["up"]]["rgb"], "width": TUBE_W, "water_width": WATER_W,
            "length_px": round(t["length"], 1),
            "polyline": [[round(float(x), 1), round(float(y), 1)] for x, y in t["points"][::6]],
            "reached": [round(float(r), 4) for r in reach],
        })  # fmt: skip
    scale = plan["scale"]
    return {
        "item": item,
        "fps": FPS,
        "frames": len(frames),
        "timeline_s": {"still": STILL_S, "arrive": ARRIVE_S, "levels_end": LEVELS_END_S},
        "scale": round(scale, 3),
        "raised_vessels": [p[c] for p, c in zip(plan["level"], plan["raise"])],
        "vessels": out_vessels,
        "tubes": out_tubes,
        "abstract_curves": [abstract_curve(sample, found, p) for p in pairs],
        "abstract_shapes": [
            {"kind": f["kind"], "centre": f["centre"], "rgb": f["rgb"]} for f in found
        ],  # fmt: skip
    }


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    plate = cv2.imread(str(ASSETS / "g54_plate.png"))
    glass = load_glass()
    for sample in sys.argv[1:] or SAMPLES:
        r = build(sample, plate, glass)
        print(r["item"], "scale", r["scale"], "vessels",
              [(v["kind"], v["rgb"], v["higher"]) for v in r["vessels"]],
              "tubes px", [t["length_px"] for t in r["tubes"]])  # fmt: skip


if __name__ == "__main__":
    main()
