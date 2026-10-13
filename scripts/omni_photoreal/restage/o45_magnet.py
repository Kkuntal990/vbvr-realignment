"""O-45/00004 fixed: the lifted disc is cut from the sample's own photographs, a stick carries it.

The owner kept this family's staging (a table seen from above, a white tray with seven shallow
round pans in a row reading 13, 11, 9, 7, 5, 3 and a pale disc with a question mark in the last
one; a stick with a magnet tip lifts the disc off and the pan floor underneath reads 1) and asked
for the one open sample's error to go (2026-10-13): in every Omni take the lifted disc grew
(about 60 px wide against a 44 px pan) or melted back. Here Omni does not make the disc. The disc
is the last pan's floor as the FIRST photograph shows it (cut out as a round sprite); under it
is the LAST photograph's floor, which reads 1 (tone-matched to the first until the clip's
cross-fade has carried the whole frame over). A thin wooden dowel with a small steel magnet at
its tip, drawn here, comes in from the bottom edge along one fixed line (from a point far below
the frame towards the last pan, tilted so that it passes beside the pen pot and never over a
number), reaches the middle of the disc, and withdraws along the same line with the disc held on
the magnet at its photographed size (at most 4% larger and with a slightly stronger shadow while
it is off the pan). Frame 0 is the first photograph and the last frame the last photograph,
pixel for pixel; the two are cross-faded for the small differences elsewhere.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o45_magnet.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
SAMPLE = "00004"
ITEM = f"O-45/{SAMPLE}"
OLD = restage.RUN.parent / "eval500-r12" / "O-45" / SAMPLE / "design"
DURATION_S = 5
T_STILL, T_TOUCH, T_TAKE, T_GONE = 0.4, 1.5, 1.8, 3.4  # s: stick starts, touches, lifts, is out
THETA = 8.8  # degrees the line leans from the vertical (tip towards the last pan, foot right)
FAR = 2600.0  # px from the disc to the line's fixed far point, below the frame
START, EXIT = 380.0, 392.0  # px along the line at which the tip is below the frame
WIDTH, MAGNET = 9.0, 8.0  # stick width and magnet radius (px)
LIFT_PX = 28.0  # px of travel over which the disc counts as fully lifted
GROW = 0.04  # a lifted disc is at most this much larger
WOOD = np.float32([112, 154, 192])  # dowel colour (BGR)
GRAIN = (
    cv2.GaussianBlur(
        np.random.default_rng(7).normal(0, 1, (1, 120)).astype(np.float32), (0, 0), 1.2
    )[0]
    * 2.2
)  # grain across the dowel, in half pixels
PROMPT = (
    "Make Video1 look like real camera footage of the table in Image1, seen from above: a thin "
    "wooden stick with a small magnet at its tip slides in from the bottom edge, touches the pale "
    "disc with the question mark in the last pan of the tray, and draws back the way it came with "
    "the disc held on the magnet, leaving the pan's floor, which reads 1. Image1 is the first "
    "frame. Keep the stick and the disc exactly where Video1 has them in every frame. The disc "
    "keeps exactly the size it has in Image1 the whole time: it never grows, shrinks, blurs or "
    "changes, and there is only ever one disc. The other six pans, their numbers and everything "
    "else on the table never move or change." + restage.LOCK
)


def pans(first: np.ndarray) -> list[list[float]]:
    """The seven pans (x, y, outer radius) along the tray, left to right."""
    gray = cv2.GaussianBlur(cv2.cvtColor(first, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    found = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, 1, 40, param1=80, param2=22,
                             minRadius=14, maxRadius=26)[0]  # fmt: skip
    row = sorted([[float(x), float(y), float(r)] for x, y, r in found if 330 < y < 430])
    if len(row) != 7:
        raise RuntimeError(f"{len(row)} pans found, expected 7")
    return row


def floor_mask(first: np.ndarray, pan: list[float]) -> np.ndarray:
    """The last pan's floor in the first photograph (the disc), a full-frame 0/255 mask.

    The floor is the beige, neutral-free part inside the rim (the white tray and the grey steel
    have no yellow in them, the dark wall of the rim is darker); the question mark's holes are
    filled and the edge smoothed.
    """
    lab = cv2.cvtColor(first, cv2.COLOR_BGR2LAB)
    yy, xx = np.mgrid[: first.shape[0], : first.shape[1]]
    near = np.hypot(xx - pan[0], yy - pan[1]) < pan[2] + 4
    beige = near & ((lab[..., 2].astype(int) - 128) >= 5) & (lab[..., 0] > 170)
    beige = cv2.morphologyEx(beige.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(beige)
    biggest = 1 + int(np.argmax(stats[1:, 4]))
    contours, _ = cv2.findContours((labels == biggest).astype(np.uint8), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_NONE)  # fmt: skip
    mask = np.zeros(first.shape[:2], np.uint8)
    cv2.drawContours(mask, [max(contours, key=cv2.contourArea)], -1, 255, -1)
    return cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )


def grow(mask: np.ndarray, pixels: int, soft: float) -> np.ndarray:
    """A 0/255 mask grown by ``pixels`` and softened into a 0-1 alpha."""
    if pixels:
        size = 2 * pixels + 1
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    return cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), soft)


def smooth(u: float) -> float:
    """Smoothstep on 0-1."""
    u = float(np.clip(u, 0.0, 1.0))
    return u * u * (3 - 2 * u)


def travel(t: float) -> tuple[float, bool]:
    """Distance of the tip from the disc's middle along the line at time ``t``, and whether the
    disc is on the magnet (from the take-off on)."""
    if t < T_STILL:
        return START, False
    if t < T_TOUCH:
        return START * (1 - float(restage.ease((t - T_STILL) / (T_TOUCH - T_STILL)))), False
    if t < T_TAKE:
        return 0.0, False
    return EXIT * float(restage.ease((t - T_TAKE) / (T_GONE - T_TAKE))), True


def stick_layers(
    shape: tuple, tip: np.ndarray, axis: np.ndarray, sideways: np.ndarray, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The dowel and its magnet at ``tip``: colour (BGR float), alpha, and the shadow's alpha.

    The dowel is a rounded bar a little wider far from the tip (perspective), lit from the upper
    left (light to dark across its width, a soft highlight, darker edges); the magnet is a grey
    steel disc with a dark outline, a bevel and a highlight.
    """
    yy, xx = np.mgrid[: shape[0], : shape[1]].astype(np.float32)
    along = (xx - tip[0]) * axis[0] + (yy - tip[1]) * axis[1]
    across = (xx - tip[0]) * sideways[0] + (yy - tip[1]) * sideways[1]
    half = (WIDTH + 0.004 * np.maximum(along, 0)) / 2
    gap = np.hypot(across, np.maximum(-along, 0))
    alpha = np.clip(half - gap + 0.5, 0, 1) * (along < 2000)
    side = np.clip(across / half, -1, 1)
    shade = 1.08 - 0.30 * (side * 0.5 + 0.5) ** 1.15 - 0.18 * np.abs(side) ** 6
    shade = shade + 0.12 * np.exp(-(((side + 0.38) / 0.22) ** 2))
    # wood grain: fine streaks along the dowel (fixed to it), a few darker ones
    streak = np.interp(across * 2 + 40, np.arange(GRAIN.size), GRAIN)
    drift = 1 + 0.025 * np.sin(along * 0.045 + across * 0.3)
    colour = WOOD[None, None, :] * (shade * (1 + 0.07 * streak) * drift)[..., None]
    colour = np.clip(colour + rng.normal(0, 1.2, colour.shape[:2])[..., None], 0, 255)
    # the magnet: a flat steel face, lit from the upper left, a bevelled rim, a thin dark edge
    dx, dy = xx - tip[0], yy - tip[1]
    radius = np.hypot(dx, dy)
    ring = np.clip(MAGNET + 0.5 - radius, 0, 1)
    lit = -(dx + dy) / (2 * MAGNET)  # +1 at the upper left, -1 at the lower right
    body = 142 + 20 * lit
    bevel = np.clip((radius - 5.4) / 1.6, 0, 1) * (1 - np.clip((radius - 7.4) / 0.8, 0, 1))
    body = body + bevel * (34 * lit - 6)
    body = body - 78 * np.clip((radius - 7.3) / 0.9, 0, 1)  # the dark edge
    body = body + 26 * np.exp(-(((dx + 2.2) ** 2 + (dy + 2.4) ** 2) / 7.0))
    body = body + rng.normal(0, 1.5, body.shape)
    steel = np.clip(body, 30, 230)[..., None] * np.float32([1.03, 1.0, 0.97])[None, None, :]
    colour = colour * (1 - ring[..., None]) + steel * ring[..., None]
    alpha = np.maximum(alpha, ring)
    # a photograph is a little soft: so are the layers
    colour = cv2.GaussianBlur(colour.astype(np.float32), (0, 0), 0.55)
    alpha = cv2.GaussianBlur(alpha.astype(np.float32), (0, 0), 0.55)
    return colour, alpha, alpha


def build() -> dict:
    """Composite, end frames, report and polish request."""
    first = cv2.imread(str(OLD / "natural_first.png"))
    last = cv2.imread(str(OLD / "natural_last.png"))
    if first.shape != last.shape or first.shape[:2] != (restage.SIZE[1], restage.SIZE[0]):
        raise RuntimeError(f"unexpected photograph size {first.shape} {last.shape}")
    row = pans(first)
    pan = row[-1]
    mask = floor_mask(first, pan)
    ys, xs = np.nonzero(mask)
    centre = np.array([float(xs.mean()), float(ys.mean())])
    area = int((mask > 0).sum())
    # the sprite: the dilated disc, a box of first-photograph pixels with a soft alpha
    alpha_disc = grow(mask, 1, 0.7)
    x0, x1 = int(xs.min()) - 4, int(xs.max()) + 5
    y0, y1 = int(ys.min()) - 4, int(ys.max()) + 5
    sprite = {"bgr": first[y0:y1, x0:x1].copy(), "alpha": alpha_disc[y0:y1, x0:x1].copy()}
    home = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)  # the sprite's middle (placed() turns about it)
    # the last photograph's floor, in the first photograph's tone (an offset on the bright floor,
    # so that the question mark / the 1 do not pull it), shrinking as the cross-fade proceeds
    inside = cv2.erode(mask, np.ones((9, 9), np.uint8)) > 0
    tone = np.percentile(first[inside].astype(np.float32), 75, axis=0)
    tone -= np.percentile(last[inside].astype(np.float32), 75, axis=0)
    footprint = grow(mask, 2, 0.8)[..., None]
    axis = np.array([np.sin(np.radians(THETA)), np.cos(np.radians(THETA))])  # tip -> far point
    sideways = np.array([axis[1], -axis[0]])
    rng = np.random.default_rng(45)
    count = DURATION_S * restage.FPS
    shape = first.shape
    first_f, last_f = first.astype(np.float32), last.astype(np.float32)
    frames, record = [], []
    for k in range(count):
        t = k / restage.FPS
        s, carried = travel(t)
        mix = float(restage.ease((t - T_TAKE) / (T_GONE - T_TAKE)))
        canvas = first_f * (1 - mix) + last_f * mix
        shift = s * axis if carried else np.zeros(2)
        lift = smooth(np.hypot(*shift) / LIFT_PX)
        # what lies under the disc once it has moved: the last photograph's floor
        under = last_f + tone[None, None, :] * (1 - mix)
        weight = footprint * smooth(np.hypot(*shift) / 2.0)
        canvas = canvas * (1 - weight) + under * weight
        # the disc, drawn at its photographed size (a little more, lifted), with its shadow
        scale = 1 + GROW * lift
        now = (centre[0] + shift[0], centre[1] + shift[1])
        place = (home[0] + shift[0], home[1] + shift[1])
        bgr, alpha = restage.placed(sprite, place, 0.0, scale, shape)
        offset = (2 + 4 * lift, 2.5 + 4.5 * lift)
        canvas = restage.shadow(canvas, alpha, (round(offset[0]), round(offset[1])),
                                1.8 + 2.0 * lift, 0.30 * lift)  # fmt: skip
        canvas = restage.over(canvas, bgr, alpha)
        # the stick and its magnet
        tip = centre + s * axis
        colour, solid, cast = stick_layers(shape, tip, axis, sideways, rng)
        if solid.max() > 0:
            canvas = restage.shadow(canvas, cast, (4, 5), 2.2, 0.34)
            canvas = restage.over(canvas, colour, solid)
        frames.append(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
        record.append({"t": round(t, 3), "tip": [round(float(v), 2) for v in tip],
                       "disc": [round(float(v), 2) for v in now], "carried": carried,
                       "scale": round(scale, 4), "lift": round(lift, 3),
                       "mix": round(mix, 3)})  # fmt: skip
    frames[0], frames[-1] = first, last
    restage.write_design(ITEM, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    report = {
        "item": ITEM,
        "pans": row,
        "disc": {"centre": [round(float(v), 2) for v in centre], "area_px": area,
                 "box": [x0, y0, x1, y1], "radius_eq": round(float(np.sqrt(area / np.pi)), 2)},
        "stick": {"axis": [round(float(v), 5) for v in axis], "theta_deg": THETA,
                  "through": [round(float(v), 2) for v in centre],
                  "far_point": [round(float(v), 1) for v in centre + FAR * axis],
                  "width": WIDTH, "magnet_radius": MAGNET},
        "timeline_s": {"still": T_STILL, "touch": T_TOUCH, "take": T_TAKE, "gone": T_GONE},
        "tone_offset_bgr": [round(float(v), 2) for v in tone],
        "frames": record,
    }  # fmt: skip
    (restage.item_dir(ITEM) / "design" / "composite.json").write_text(json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    r = build()
    print(
        r["item"],
        "disc",
        r["disc"]["centre"],
        "area",
        r["disc"]["area_px"],
        "r_eq",
        r["disc"]["radius_eq"],
        "tone",
        r["tone_offset_bgr"],
        "far",
        r["stick"]["far_point"],
    )
