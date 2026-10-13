"""O-38/00002 re-staged: a steel scoop takes the seven minority sweets off the table one by one.

Staging kept from the earlier rounds (wrapped sweets on a wooden table seen from above; the
eight blue ones are the majority and stay; two pink, two teal and three yellow ones go). In
every Omni take of the old clip a sweet teleported into the scoop, vanished untouched or floated,
and the hand that held the scoop smeared. Here the tool is rigid and no hand is in the picture:
a small flat steel scoop on a long dark handle, worked from outside the frame, slides in along
a straight line from the nearest clear edge until its blade lies under the sweet, waits three
frames, and draws back along the same line with the sweet riding on it at its photographed
size, out of the picture. Between two sweets nothing moves and nothing but the table is in the
frame (twelve still frames, in the middle of which the clip is cut for Omni).

Everything is cut from the sample's own two photographs (the natural first and last frames,
which are the same table, camera and blue sweets): the seven sweets that differ are cut out of
the first photograph, and under each is the last photograph's bare table; the rest of the frame
is a slow cross-fade of the two, which differ only by noise. Frame 0 is the first photograph and
the last frame is the last photograph, pixel for pixel.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o38_scoop.py
"""

from __future__ import annotations

import json
from typing import Any

import cv2
import numpy as np
from scipy import ndimage as ndi

from think_gen.omni_photoreal import restage

ITEM = "O-38/00002"
PHOTOS = restage.RUN.parent / "eval500-r12" / "O-38" / "00002" / "design"
WIDTH, HEIGHT = restage.SIZE
START_HOLD, END_HOLD, STILL, PAUSE = 10, 20, 12, 4  # frames
# px per frame the scoop moves at (a first try at 45 and 50 was re-timed by Omni, about 1.8 times
# slower, so its parts ran behind the cuts: the composite now moves at Omni's own pace)
SPEED_IN, SPEED_OUT = 30, 34
OUT_T = -20.0  # the blade's tip this far outside the frame: nothing of the tool is in the picture
MARGIN = 10  # px of clear table either side of the blade's path
# Fixed things on the table (x0, y0, x1, y1): the tool never passes over them.
OBJECTS = {
    "slab": (330, 92, 474, 144),
    "rolling pin": (680, 94, 866, 128),
    "jar": (882, 84, 952, 158),
    "scraper": (334, 570, 428, 644),
    "card": (784, 592, 908, 686),
}
STEEL_HI, STEEL_MID, STEEL_LO = 212.0, 164.0, 104.0
PROMPT = (
    "Make Video1 look like real camera footage of the table in Image1, seen from above: a small "
    "flat silver steel scoop on a long thin dark handle, worked from outside the picture, slides "
    "in along a straight line from the edge where Video1 shows it, takes one wrapped sweet onto "
    "its blade, pauses, and draws back along the same line out of the picture with the sweet on "
    "it, at the same unhurried speed as Video1. Image1 is the first frame. Keep the scoop and "
    "every sweet exactly where Video1 has them in every frame, and the scoop silver, flat and "
    "the same size. A sweet moves only while it lies on the scoop; every other sweet stays "
    "exactly where it is, with the same size, shape and colour, and no sweet appears, vanishes, "
    "jumps or changes. The blue sweets are never touched."
) + restage.LOCK.replace(", and show no people or hands", "")


# ---- the photographs: sweets, masks, patches
def blue_mask(image: np.ndarray) -> np.ndarray:
    """Pixels of the blue sweets (hue, saturation) in a BGR photograph."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = (hsv[..., 0] > 92) & (hsv[..., 0] < 125) & (hsv[..., 1] > 110) & (hsv[..., 2] > 60)
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))


def components(mask: np.ndarray, min_area: int) -> list[np.ndarray]:
    """The connected parts of a mask (8-connected) of at least ``min_area`` px, as masks."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    return [(labels == k).astype(np.uint8) for k in range(1, count) if stats[k, 4] >= min_area]


def colour_name(image: np.ndarray, mask: np.ndarray) -> str:
    """Pink, teal or yellow, from the median hue of a sweet's saturated pixels."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue = float(np.median(hsv[..., 0][(mask > 0) & (hsv[..., 1] > 100)]))
    if 140 < hue < 178:
        return "pink"
    if 75 < hue < 105:
        return "teal"
    if 15 < hue < 42:
        return "yellow"
    raise RuntimeError(f"unclassified sweet, hue {hue}")


def box_of(mask: np.ndarray) -> tuple[int, int, int, int]:
    """``(x0, y0, x1, y1)`` (x1, y1 exclusive) of a mask's pixels."""
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def find_sweets(first: np.ndarray, last: np.ndarray) -> tuple[list[dict], list[dict]]:
    """The seven sweets that differ between the photographs, and the eight blue ones.

    A removed sweet is where the photographs differ (the blue sweet it lies under is the same
    in both, so it is left out). Its ``mask`` is the sweet itself (grown back by nothing), its
    ``core`` the region the bare table of the last photograph replaces it in.
    """
    lab_a = cv2.cvtColor(first, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_b = cv2.cvtColor(last, cv2.COLOR_BGR2LAB).astype(np.float32)
    # CIE76 distance between the photographs, per pixel
    apart = np.sqrt((((lab_a - lab_b) * np.float32([100 / 255, 1, 1])) ** 2).sum(axis=2))
    blue = blue_mask(first)
    near_blue = cv2.dilate(blue, np.ones((7, 7), np.uint8))
    # the sweet itself: far from the bare table in colour (its soft shadow is not)
    solid = ((apart > 22) & (near_blue == 0)).astype(np.uint8)
    solid = cv2.morphologyEx(solid, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    solid = cv2.morphologyEx(solid, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # the sweet with its shadow: whatever else changed beside it (a few levels of tone)
    faint = ((apart > 14) & (near_blue == 0)).astype(np.uint8)
    faint = cv2.morphologyEx(faint, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels = cv2.connectedComponents(faint, connectivity=8)
    removed = []
    for part in components(solid, 250):
        part = ndi.binary_fill_holes(part).astype(np.uint8)
        tight = cv2.erode(part, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        reach = cv2.dilate(part, np.ones((41, 41), np.uint8))
        touching = np.unique(labels[(part > 0) & (labels > 0)])
        core = (np.isin(labels, touching) & (reach > 0)).astype(np.uint8)
        core = cv2.dilate(core, np.ones((5, 5), np.uint8)) | part
        core = ndi.binary_fill_holes(core).astype(np.uint8)
        x0, y0, x1, y1 = box_of(tight)
        removed.append({"mask": tight, "core": core, "box": (x0, y0, x1, y1),
                        "centre": ((x0 + x1) / 2, (y0 + y1) / 2),
                        "colour": colour_name(first, tight)})  # fmt: skip
    removed.sort(key=lambda s: (round(s["centre"][1] / 60), s["centre"][0]))
    blues = []
    for part in components(blue, 250):
        x0, y0, x1, y1 = box_of(part)
        blues.append(
            {"mask": part, "box": (x0, y0, x1, y1), "centre": ((x0 + x1) / 2, (y0 + y1) / 2)}
        )
    blues.sort(key=lambda s: (round(s["centre"][1] / 60), s["centre"][0]))
    return removed, blues


def prepare_sweets(
    first: np.ndarray, last: np.ndarray, removed: list[dict], blues: list[dict]
) -> None:
    """Cut-outs, patch masks and tone offsets of every removed sweet (in place)."""
    union = np.zeros((HEIGHT, WIDTH), np.uint8)
    for s in removed + blues:
        union |= s["mask"]
    objects = np.zeros((HEIGHT, WIDTH), np.uint8)
    for x0, y0, x1, y1 in OBJECTS.values():
        objects[y0:y1, x0:x1] = 1
    keep_out = cv2.dilate(union | objects, np.ones((9, 9), np.uint8))
    delta = last.astype(np.float32) - first.astype(np.float32)
    for k, s in enumerate(removed):
        grown = cv2.dilate(s["core"], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        s["patch"] = cv2.GaussianBlur(grown.astype(np.float32), (0, 0), 2.5)
        ring = (
            (cv2.dilate(s["core"], np.ones((33, 33), np.uint8)) > 0)
            & (grown == 0)
            & (keep_out == 0)
        )
        s["offset"] = delta[ring].mean(axis=0)  # the last photograph's table less the first's
        alpha = cv2.GaussianBlur(s["mask"].astype(np.float32), (0, 0), 0.8)
        s["alpha"], s["bgr"] = alpha, first.astype(np.float32)
        s["alpha_b"] = alpha.copy()  # with the part a blue sweet hides, when there is one
        s["id"] = k
        # a yellow sweet half under a blue one: its hidden wing is the visible one mirrored
        near = cv2.dilate(blue_mask(first), np.ones((7, 7), np.uint8))
        if (s["core"] & near).any() or (
            cv2.dilate(s["mask"], np.ones((9, 9), np.uint8)) & near
        ).any():
            s["alpha_b"], s["bgr_b"] = mirrored(first, s)
    for k, s in enumerate(blues):
        grown = cv2.dilate(s["mask"], np.ones((3, 3), np.uint8)).astype(np.float32)
        s["alpha"] = cv2.GaussianBlur(grown, (0, 0), 0.8)
        s["id"] = 100 + k


def mirrored(first: np.ndarray, sweet: dict) -> tuple[np.ndarray, np.ndarray]:
    """A sweet's alpha and pixels with its right wing added as the left wing mirrored."""
    mask = sweet["mask"]
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    cx = float(np.unravel_index(distance.argmax(), distance.shape)[1])
    flip = np.float32([[-1, 0, 2 * cx], [0, 1, 0]])
    size = (WIDTH, HEIGHT)
    other = cv2.warpAffine(mask, flip, size, flags=cv2.INTER_NEAREST)
    pixels = cv2.warpAffine(first.astype(np.float32), flip, size, flags=cv2.INTER_LINEAR)
    columns = np.arange(WIDTH)[None, :] > cx
    add = ((other > 0) & (mask == 0) & columns).astype(np.uint8)
    add = cv2.morphologyEx(add, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    union = (mask | add).astype(np.float32)
    bgr = np.where(add[..., None] > 0, pixels, first.astype(np.float32))
    return cv2.GaussianBlur(union, (0, 0), 0.8), bgr


# ---- the plan: which sweet, from which edge, in what order
def inward(edge: str, x: float, y: float) -> float:
    """A point's distance from ``edge`` (L, R, T, B) of the frame."""
    return {"L": x, "R": WIDTH - x, "T": y, "B": HEIGHT - y}[edge]


def corridor(sweet: dict, edge: str, free: np.ndarray, hard: np.ndarray) -> dict | None:
    """The path of a blade under ``sweet`` from ``edge``, or None when something is in the way.

    ``free`` marks what the blade must keep clear of on its way in (obstacles grown by a margin),
    ``hard`` what it must not touch beside the sweet (a blue sweet it lies against stops the
    blade's tip short; the sweet's own pixels are not obstacles).
    """
    x0, y0, x1, y1 = sweet["box"]
    horizontal = edge in "LR"
    near, far = (
        (inward(edge, x0, 0), inward(edge, x1, 0)) if edge == "L" else
        (inward(edge, x1, 0), inward(edge, x0, 0)) if edge == "R" else
        (inward(edge, 0, y0), inward(edge, 0, y1)) if edge == "T" else
        (inward(edge, 0, y1), inward(edge, 0, y0))
    )  # fmt: skip
    lo, hi = (y0, y1) if horizontal else (x0, x1)
    centre = (lo + hi) / 2
    width = (hi - lo) + 16
    length = (far - near) + 22

    def rect(t0: float, t1: float, half: float) -> tuple[int, int, int, int]:
        a, b = max(int(round(centre - half)), 0), int(round(centre + half))
        if edge == "L":
            box = (int(t0), a, int(t1), b)
        elif edge == "R":
            box = (int(WIDTH - t1), a, int(WIDTH - t0), b)
        elif edge == "T":
            box = (a, int(t0), b, int(t1))
        else:
            box = (a, int(HEIGHT - t1), b, int(HEIGHT - t0))
        return max(box[0], 0), max(box[1], 0), box[2], box[3]

    tip = far + 5.0
    # something beside the sweet (a blue sweet it lies against): stop the blade short of it
    bx0, by0, bx1, by1 = rect(near, tip + 4, width / 2 + 2)
    block = hard[by0:by1, bx0:bx1].copy()
    own = sweet["mask"][by0:by1, bx0:bx1]
    block[own > 0] = 0
    if block.any():
        ys, xs = np.nonzero(block)
        coord = (xs + bx0) if horizontal else (ys + by0)
        if edge in "LT":
            reach = float(coord.min()) - 2
        else:
            reach = float(((WIDTH if horizontal else HEIGHT) - coord).min()) - 2
        if reach < (near + far) / 2:
            return None
        tip = reach
    x0r, y0r, x1r, y1r = rect(0, near, width / 2 + MARGIN)
    if x1r > x0r and y1r > y0r and free[y0r:y1r, x0r:x1r].any():
        return None
    return {"id": sweet["id"], "edge": edge, "centre": centre, "width": width,
            "length": length, "tip": tip, "travel": tip - OUT_T}  # fmt: skip


def plan(removed: list[dict], blues: list[dict]) -> list[dict]:
    """The order: always the sweet nearest an edge that has a clear straight path to it."""
    fixed = np.zeros((HEIGHT, WIDTH), np.uint8)
    for x0, y0, x1, y1 in OBJECTS.values():
        fixed[y0:y1, x0:x1] = 1
    hard_fixed = fixed.copy()
    for b in blues:
        fixed |= cv2.dilate(b["mask"], np.ones((11, 11), np.uint8))
        hard_fixed |= b["mask"]
    left = list(removed)
    steps: list[dict] = []
    while left:
        options = []
        for s in left:
            free, hard = fixed.copy(), hard_fixed.copy()
            for other in left:
                if other["id"] != s["id"]:
                    free |= cv2.dilate(other["mask"], np.ones((11, 11), np.uint8))
                    hard |= other["mask"]
            for edge in "LRTB":
                found = corridor(s, edge, free, hard)
                if found:
                    options.append(found)
        if not options:
            raise RuntimeError(f"no clear path for any of {[s['id'] for s in left]}")
        best = min(options, key=lambda o: o["travel"])
        steps.append(best)
        left = [s for s in left if s["id"] != best["id"]]
    return steps


# ---- the tool
def rounded(
    shape: tuple[int, int], x0: float, x1: float, y0: float, y1: float, r: float
) -> np.ndarray:
    """Antialiased coverage (0-1) of a rounded rectangle on an ``(h, w)`` canvas."""
    ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    qx = np.abs(xs + 0.5 - (x0 + x1) / 2) - ((x1 - x0) / 2 - r)
    qy = np.abs(ys + 0.5 - (y0 + y1) / 2) - ((y1 - y0) / 2 - r)
    sdf = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return np.clip(0.5 - sdf, 0, 1)


def tool_sprite(length: float, width: float, tip_x: int = 1500) -> dict[str, Any]:
    """The scoop in its own frame (tip to the right, axis along +x): pixels and coverage.

    A flat brushed-steel blade with rounded front corners and a low back wall, a tapering neck,
    a steel ferrule and a long dark handle that runs off the sprite's left edge.
    """
    rng = np.random.default_rng(38)
    h, w = int(width + 48), tip_x + 24
    yc = h / 2.0
    ys = np.arange(h, dtype=np.float32)[:, None] - yc
    xs = np.arange(w, dtype=np.float32)[None, :]
    bgr = np.zeros((h, w, 3), np.float32)
    alpha = np.zeros((h, w), np.float32)
    x1, x0 = float(tip_x), tip_x - length
    # handle (cylinder: highlight a little off centre) and ferrule, neck, blade, back to front
    neck0, neck1 = x0 - 30, x0
    ferrule = (neck0 - 34, neck0)
    handle = rounded((h, w), -50, ferrule[0] + 2, yc - 6, yc + 6, 4)
    shade = 0.5 + 0.5 * np.cos((ys / 6.0 + 0.35) * 1.2)
    tone = 26 + 42 * shade * np.ones((1, w), np.float32)
    handle_bgr = np.stack([tone * 0.62, tone * 0.82, tone * 1.0], axis=2)
    alpha = np.maximum(alpha, handle)
    bgr = np.where(handle[..., None] > 0.01, handle_bgr, bgr)
    # ferrule
    fer = rounded((h, w), ferrule[0], ferrule[1] + 2, yc - 7.5, yc + 7.5, 3)
    streak = 0.55 + 0.45 * np.cos((ys / 7.5 + 0.25) * 1.35)
    band = 1 - 0.10 * np.exp(-((((xs - ferrule[0] - 6) % 11 - 5.5) / 1.4) ** 2))
    fer_tone = (STEEL_LO + (STEEL_HI - STEEL_LO) * streak) * band
    bgr = np.where(fer[..., None] > 0.01, np.repeat(fer_tone[..., None], 3, axis=2), bgr)
    alpha = np.maximum(alpha, fer)
    # neck: a trapezoid from the ferrule's width out to the blade's back
    neck = np.zeros((h, w), np.float32)
    reach = min(0.3 * width, 20)
    poly = np.array(
        [[neck0, yc - 7], [neck1 + 1, yc - reach], [neck1 + 1, yc + reach], [neck0, yc + 7]],
        np.float32,
    )
    cv2.fillConvexPoly(neck, np.round(poly * 8).astype(np.int32), 1.0, cv2.LINE_AA, 3)
    neck_tone = STEEL_LO + (STEEL_HI - STEEL_LO) * (0.5 + 0.4 * np.cos(ys / 14.0 + 0.3)) * 0.9
    bgr = np.where(
        neck[..., None] > 0.01, np.repeat(neck_tone * np.ones((1, w)), 3).reshape(h, w, 3), bgr
    )
    alpha = np.maximum(alpha, neck)
    # blade: brushed along its length, a bright streak off centre, darker toward the edges
    plate = rounded((h, w), x0, x1, yc - width / 2, yc + width / 2, 7)
    across = ys / (width / 2)
    base = STEEL_MID + 40 * np.exp(-((across - 0.18) ** 2) / 0.07) - 34 * np.abs(across) ** 3
    brush = cv2.GaussianBlur(
        rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), sigmaX=30, sigmaY=0.6
    )
    brush *= 8.5 / max(float(brush.std()), 1e-3)
    blade_tone = base * np.ones((1, w), np.float32) + brush
    inner = rounded((h, w), x0 + 1.6, x1 - 1.6, yc - width / 2 + 1.6, yc + width / 2 - 1.6, 5.5)
    rim = np.clip(plate - inner, 0, 1)  # a bright bevel on the rim, darker on the lower edge
    blade_tone = blade_tone + rim * (34 - 70 * (ys > 0))
    wall = np.clip((x0 + 13 - xs) / 13, 0, 1) * plate  # the low back wall: darker, a lit lip
    blade_tone = blade_tone - 52 * wall + 22 * np.exp(-(((xs - (x0 + 13)) / 1.4) ** 2)) * plate
    bgr = np.where(plate[..., None] > 0.01, np.repeat(blade_tone[..., None], 3, axis=2), bgr)
    bgr[..., 0] *= np.where(plate > 0.01, 1.03, 1.0)  # steel is a little cold
    bgr[..., 2] *= np.where(plate > 0.01, 0.98, 1.0)
    alpha = np.maximum(alpha, plate)
    return {"bgr": np.clip(bgr, 0, 255), "alpha": alpha, "tip": (tip_x, yc)}


def pose(sprite: dict[str, Any], tip: tuple[float, float], direction: tuple[float, float]) -> tuple:
    """The sprite's pixels and coverage on a full frame, tip at ``tip``, heading ``direction``."""
    dx, dy = direction
    tx, ty = sprite["tip"]
    matrix = np.float32([[dx, -dy, tip[0] - (dx * tx - dy * ty)],
                         [dy, dx, tip[1] - (dy * tx + dx * ty)]])  # fmt: skip
    size = (WIDTH, HEIGHT)
    # premultiplied, so the edge does not darken; a touch of blur matches the photographs
    premult = sprite["bgr"] * sprite["alpha"][..., None]
    bgr = cv2.warpAffine(premult, matrix, size, flags=cv2.INTER_LINEAR)
    alpha = cv2.warpAffine(sprite["alpha"], matrix, size, flags=cv2.INTER_LINEAR)
    bgr, alpha = cv2.GaussianBlur(bgr, (0, 0), 0.6), cv2.GaussianBlur(alpha, (0, 0), 0.6)
    return bgr / np.maximum(alpha, 1e-3)[..., None], alpha


# ---- the clip
DIRECTION = {"L": (1.0, 0.0), "R": (-1.0, 0.0), "T": (0.0, 1.0), "B": (0.0, -1.0)}


def tip_point(step: dict, t: float) -> tuple[float, float]:
    """The blade's tip on the frame when it is ``t`` px in from the step's edge."""
    c = step["centre"]
    return {"L": (t, c), "R": (WIDTH - t, c), "T": (c, t), "B": (c, HEIGHT - t)}[step["edge"]]


def schedule(steps: list[dict]) -> tuple[list[dict], list[int], list[list[int]]]:
    """One record per frame: ``{"step", "t", "phase"}`` (step None when the table is bare)."""
    track: list[dict] = [{"step": None, "t": None, "phase": "hold"}] * START_HOLD
    cuts: list[int] = []
    stills: list[list[int]] = []
    for k, step in enumerate(steps):
        n_in = int(np.clip(round(step["travel"] / SPEED_IN), 12, 24))
        n_out = int(np.clip(round(step["travel"] / SPEED_OUT), 10, 20))
        step["frames"] = {"enter": len(track)}
        for i in range(1, n_in + 1):
            t = OUT_T + (step["tip"] - OUT_T) * float(np.sin(np.pi / 2 * i / n_in))
            track.append({"step": k, "t": t, "phase": "in"})
        step["frames"]["pick"] = len(track)
        track += [{"step": k, "t": step["tip"], "phase": "pause"}] * PAUSE
        step["frames"]["carry"] = len(track)
        for i in range(1, n_out + 1):
            t = step["tip"] + (OUT_T - step["tip"]) * float(1 - np.cos(np.pi / 2 * i / n_out))
            track.append({"step": k, "t": t, "phase": "out"})
        step["frames"]["out"] = len(track) - 1
        if k < len(steps) - 1:
            stills.append([len(track), len(track) + STILL - 1])
            cuts.append(len(track) + STILL // 2)
            track += [{"step": None, "t": None, "phase": "still"}] * STILL
        else:
            stills.append([len(track), len(track) + END_HOLD - 1])
            track += [{"step": None, "t": None, "phase": "end"}] * END_HOLD
        step["frames"]["still"] = stills[-1]
    return track, cuts, stills


def shifted(layer: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """A full-frame layer moved by ``(dx, dy)`` px."""
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(layer, matrix, (WIDTH, HEIGHT), flags=cv2.INTER_LINEAR)


def build() -> dict:
    """Composite, end frames, report and polish request."""
    first = cv2.imread(str(PHOTOS / "natural_first.png"))
    last = cv2.imread(str(PHOTOS / "natural_last.png"))
    removed, blues = find_sweets(first, last)
    if len(removed) != 7 or len(blues) != 8:
        raise RuntimeError(f"{len(removed)} sweets to remove, {len(blues)} blue ones (want 7, 8)")
    if any(s["colour"] == "blue" for s in removed):
        raise RuntimeError("a blue sweet among those to remove")
    prepare_sweets(first, last, removed, blues)
    steps = plan(removed, blues)
    track, cuts, stills = schedule(steps)
    count = len(track)
    sprites = [tool_sprite(s["length"], s["width"]) for s in steps]
    blue_alpha = np.zeros((HEIGHT, WIDTH), np.float32)
    for b in blues:
        blue_alpha = np.maximum(blue_alpha, b["alpha"])
    first_f, last_f = first.astype(np.float32), last.astype(np.float32)
    frames, on_table, carried, in_frame = [], [], [], []
    for k, rec in enumerate(track):
        u = k / (count - 1)
        canvas = first_f * (1 - u) + last_f * u
        step = steps[rec["step"]] if rec["step"] is not None else None
        # a sweet leaves the table at its pause: from then on its place is the bare table
        away = {s["id"] for s in steps if s["frames"]["pick"] <= k}
        for s in removed:
            home = first_f + u * s["offset"]
            bare = last_f - (1 - u) * s["offset"]
            patch = (bare if s["id"] in away else home) * s["patch"][..., None]
            canvas = canvas * (1 - s["patch"][..., None]) + patch
        base = canvas.copy()
        lifted = step is not None and step["id"] in away
        if step is not None:
            sweet = removed[step["id"]]
            direction = DIRECTION[step["edge"]]
            bgr, cover = pose(sprites[rec["step"]], tip_point(step, rec["t"]), direction)
            canvas = restage.shadow(canvas, cover, (6, 9), 5.0, 0.34)
            canvas = restage.over(canvas, bgr, cover)
            move = rec["t"] - step["tip"] if lifted else 0.0
            dx, dy = direction[0] * move, direction[1] * move
            key = "_b" if lifted and "bgr_b" in sweet else ""
            alpha = shifted(sweet["alpha" + key], dx, dy)
            pixels = shifted(sweet["bgr" + key], dx, dy)
            # the sweet's shadow falls on the blade (everywhere once it is lifted)
            weight = np.ones_like(cover) if lifted else cv2.GaussianBlur(cover, (0, 0), 2.0)
            soft = cv2.GaussianBlur(shifted(alpha, 3, 4), (0, 0), 3.5) * 0.22 * weight
            canvas = canvas * (1 - soft[..., None])
            canvas = restage.over(canvas, pixels, alpha)
            # a blue sweet lies over a yellow one beside it: put the blue back on top
            canvas = canvas * (1 - blue_alpha[..., None]) + base * blue_alpha[..., None]
        frames.append(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
        on_table.append([s["id"] for s in removed if s["id"] not in away])
        carried.append(step["id"] if lifted and rec["phase"] == "out" else None)
        in_frame.append(step is not None)
    frames[0], frames[-1] = first, last
    seconds = count / restage.FPS
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(seconds, 3),
            "cuts": cuts}  # fmt: skip
    folder = restage.write_design(ITEM, frames, spec)
    regions = np.zeros((HEIGHT, WIDTH), np.uint8)
    for s in removed:
        regions[s["mask"] > 0] = 1 + s["id"]
    for b in blues:
        regions[b["mask"] > 0] = 100 + (b["id"] - 100)
    cv2.imwrite(str(folder / "regions.png"), regions)
    sweets = []
    for j, step in enumerate(steps):
        s = removed[step["id"]]
        x0, y0, x1, y1 = s["box"]
        line = {"axis": "y" if step["edge"] in "LR" else "x", "value": round(step["centre"], 1)}
        sweets.append({
            "id": s["id"], "order": j, "colour": s["colour"], "box": [x0, y0, x1 - x0, y1 - y0],
            "centre": [round(s["centre"][0], 1), round(s["centre"][1], 1)],
            "region_label": 1 + s["id"], "edge": step["edge"], "line": line,
            "blade": {"length": round(step["length"], 1), "width": round(step["width"], 1),
                      "tip_in": round(step["tip"], 1)},
            "frames": step["frames"], "removed_from_frame": step["frames"]["carry"],
            "offset_bgr": [round(float(v), 2) for v in s["offset"]],
        })  # fmt: skip
    report = {
        "item": ITEM, "fps": restage.FPS, "frames": count, "seconds": round(seconds, 2),
        "cuts": cuts, "stills": stills, "start_hold": START_HOLD, "end_hold": END_HOLD,
        "sweets": sweets,
        "blue": [{"id": b["id"], "region_label": b["id"], "box": [b["box"][0], b["box"][1],
                  b["box"][2] - b["box"][0], b["box"][3] - b["box"][1]]} for b in blues],
        "regions": "regions.png", "on_table": on_table, "carried": carried,
        "tool_in_frame": in_frame,
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report))
    return report


def main() -> None:
    """Build the composite and print the plan."""
    r = build()
    print(r["item"], "frames", r["frames"], "(%.1f s)" % r["seconds"], "cuts", r["cuts"])
    for s in r["sweets"]:
        print(
            s["order"],
            s["colour"],
            "id",
            s["id"],
            "from",
            s["edge"],
            "line",
            s["line"],
            "blade",
            s["blade"],
            "frames",
            s["frames"],
        )


if __name__ == "__main__":
    main()
