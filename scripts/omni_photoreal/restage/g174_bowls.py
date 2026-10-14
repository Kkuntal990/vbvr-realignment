"""G-174/00004 re-staged as an exact composite: long tongs sort seven bowls into a line.

Abstract G-174 ("sort by size"): circles of different sizes move to a horizontal line, sorted from
the largest circumference to the smallest. The staging (owner-approved on four siblings) is a tiled
kitchen counter seen from above with small bowls scattered on it; in the last photograph they stand
in one line, largest on the left. In the earlier Omni take two moves were in the wrong order, a
bowl vanished as it was put down, a bowl lost its contents on the way and the tongs had no arm.
Here nothing is left to Omni:

* the bare counter comes from the earlier ``plate_empty.png`` (put in register with the first
  photograph by an affine fit on the tile grid), its tone matched to the first photograph near
  every bowl;
* each bowl is cut out of the FIRST photograph (soft edge) and keeps that sprite, its colours,
  rim and contents, from the first frame to the last: it is never replaced by the last
  photograph's pixels (the last photograph draws some bowls with another rim or other contents).
  Its place in the line (and so its final size) comes from matching the two photographs by
  contents, size and rim. Under its start place appears the bare counter (out to where it cast
  its shadow); the bowl is carried by a shift along a straight line (never turned), 4 percent
  larger and with a softer, shifted shadow while off the counter, its size easing over the carry
  to the size the plan gives it at its place in the line; set down, it casts the shadow it cast
  in the first photograph (read off that photograph and moved with it);
* the mover is a pair of long steel tongs worked from below the picture, drawn here (two arms
  about 14 px wide ending in flat tips, always pointing at one fixed point far below the bottom
  edge). They come up from the bottom edge to the bowl, close on its near rim for three frames,
  lift, carry it in a straight line at an eased pace of at most 240 px per second, set it down,
  let go and draw back out of the bottom edge; no hand is ever in the picture;
* one bowl at a time, in the order of the line (largest first); a bowl whose place is still
  occupied by a bowl not yet moved waits for it (the brown bowl stands where the largest one
  goes, the small cream bowl where the pink one goes);
* between two moves nothing moves for eight frames and the clip is cut there (``cuts`` in
  ``polish.json``): ``restage.polish`` sends each move to Omni as its own request and joins them;
  the clip ends after the seventh bowl's still moment.

Two things in the photographs differ from the task and are repaired here, not hidden:

* the first photograph has EIGHT bowls and the last SEVEN. The one with no place in the last
  photograph (the white-cream bowl at the upper right) is taken out of every frame, the first
  included: ``first.png`` is the first photograph with that one bowl erased (bare counter from
  the plate), as the earlier take had done;
* bowl sizes differ between the photographs (the small orange bowl is 38 px wide in the first
  and 48 in the last): the carried bowl grows or shrinks smoothly on its way instead of jumping
  on arrival.

The gantry rails drawn in the first photograph stay as they are, still, in every frame (the last
photograph draws them differently; that is not followed).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g174_bowls.py
"""

from __future__ import annotations

import json
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "G-174/00004"
EARLIER = restage.RUN.parent / "steps-r12" / ITEM / "design"
FIRST = EARLIER / "natural_first.png"
PLATE = EARLIER / "plate_empty.png"
WIDTH, HEIGHT = restage.SIZE
FPS = restage.FPS

# The bowls of the first photograph: name, outer ellipse (cx, cy, rx, ry), index of its place in
# the last photograph's line (None: no place there, the bowl is taken out of every frame). Fitted
# on the rim edge against the bare plate (outer edge, shadow left out) and checked by overlay.
FIRST_BOWLS: list[tuple[str, tuple[float, float, float, float], int | None]] = [
    ("batter", (560.0, 258.0, 41.0, 37.0), 0),
    ("green", (710.0, 272.0, 28.0, 24.0), 2),
    ("extra", (796.0, 313.0, 27.0, 24.0), None),
    ("orange", (587.0, 341.0, 19.0, 19.0), 4),
    ("brown", (505.0, 422.0, 38.0, 34.0), 1),
    ("small cream", (677.0, 419.0, 23.0, 20.0), 6),
    ("pink", (406.0, 500.0, 27.0, 27.0), 3),
    ("tiny", (464.0, 549.0, 24.0, 20.0), 5),
]
# The seven places of the line (measured on the last photograph), left to right (largest to
# smallest). Only the centre and the width are used: a bowl keeps its own sprite.
LAST_PLACES: list[tuple[float, float, float, float]] = [
    (448.0, 428.0, 47.0, 43.0),
    (542.0, 427.0, 38.0, 34.0),
    (618.0, 431.0, 29.5, 26.0),
    (687.0, 428.0, 29.0, 26.0),
    (747.0, 430.0, 24.0, 22.0),
    (803.0, 431.0, 24.0, 22.0),
    (856.0, 430.0, 24.0, 22.0),
]
SINK = np.array([640.0, 1500.0])  # every pair of tongs points at this point, far below the picture
OUT_Y = 790.0  # the tips are this far down when the tongs are out of the picture
START_HOLD, STILL = 10, 8  # frames
CLOSE, LIFT, LOWER, RELEASE = 3, 3, 3, 3  # frames
APPROACH_PX, CARRY_PX = 13.0, 7.7  # average px per frame (the carry's peak is below 10: 240 px/s)
RAMP = 0.2  # share of a move over which it speeds up (and down)
LIFTED_SCALE = 1.04
SHADOW_REACH = 14  # px beyond a bowl over which its shadow lies in its photograph
STEEL_MID = 165.0
PROMPT = (
    "Make Video1 look like real camera footage of the kitchen counter in Image1, seen from above: "
    "long steel tongs, worked from below the picture, take one small bowl by its rim, carry it "
    "across the counter, set it down in the row and draw back out. Image1 is the first frame. "
    "Keep the tongs and every bowl exactly where Video1 has them in every frame, each bowl with "
    "exactly its size and its contents; a bowl moves only while the tongs hold it; no bowl "
    "appears, vanishes, empties or changes."
) + restage.LOCK.replace(", and show no people or hands", "")


# ---- register the photographs
def register(target: np.ndarray, source: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``source`` warped onto ``target`` (affine fit on the tile grid) and the 2x3 warp."""

    def grey(image: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)

    mask = np.ones(target.shape[:2], np.uint8)
    mask[200:720, 200:960] = 0  # the bowls, the rails and the gantry's end are not the grid
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-7)
    _, warp = cv2.findTransformECC(
        grey(target), grey(source), warp, cv2.MOTION_AFFINE, criteria, mask, 5
    )
    flags = cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP
    return cv2.warpAffine(source, warp, (WIDTH, HEIGHT), flags=flags), warp


def ellipse_mask(ell: tuple, grow: float = 0.0, blur: float = 0.0) -> np.ndarray:
    """A float 0-1 mask of an ellipse grown by ``grow`` px, with a soft edge of ``blur`` px."""
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    cx, cy, rx, ry = ell
    centre = (round(cx * 8), round(cy * 8))
    axes = (round((rx + grow) * 8), round((ry + grow) * 8))
    cv2.ellipse(mask, centre, axes, 0, 0, 360, 1, -1, cv2.LINE_AA, 3)
    out = mask.astype(np.float32)
    return cv2.GaussianBlur(out, (0, 0), blur) if blur else out


def smooth_offset(target: np.ndarray, source: np.ndarray, unknown: np.ndarray) -> np.ndarray:
    """The smooth difference ``target - source``, filled in over ``unknown`` from around it."""
    coded = np.clip(target - source + 128, 0, 255).astype(np.uint8)
    size = (WIDTH // 4, HEIGHT // 4)
    small = cv2.resize(coded, size, interpolation=cv2.INTER_AREA)
    hole = cv2.resize((unknown > 0).astype(np.uint8) * 255, size, interpolation=cv2.INTER_AREA)
    filled = cv2.inpaint(small, (hole > 20).astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
    full = cv2.resize(
        filled.astype(np.float32) - 128, (WIDTH, HEIGHT), interpolation=cv2.INTER_CUBIC
    )
    return cv2.GaussianBlur(full, (0, 0), 6)


def placed(
    array: np.ndarray, box: tuple, home: tuple, centre: np.ndarray, scale: float, border: float
) -> tuple[tuple, tuple, np.ndarray]:
    """A crop of the first photograph's frame moved to ``centre`` and scaled about its centre.

    ``array`` is the crop at ``box`` (x0, y0, x1, y1) of a bowl whose centre is ``home``. Returns
    the slices of the frame it lands in, the slices of the warped crop that are on the frame, and
    the warped crop (``border`` outside the crop).
    """
    x0, y0, x1, y1 = box
    out_x0 = int(centre[0] - scale * (home[0] - x0)) - 2
    out_y0 = int(centre[1] - scale * (home[1] - y0)) - 2
    w, h = int((x1 - x0) * scale) + 6, int((y1 - y0) * scale) + 6
    shift = np.float32(
        [
            [scale, 0, centre[0] - scale * (home[0] - x0) - out_x0],
            [0, scale, centre[1] - scale * (home[1] - y0) - out_y0],
        ]
    )
    warped = cv2.warpAffine(
        array, shift, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
        borderValue=border,
    )  # fmt: skip
    ys = slice(max(out_y0, 0), min(out_y0 + h, HEIGHT))
    xs = slice(max(out_x0, 0), min(out_x0 + w, WIDTH))
    sy = slice(ys.start - out_y0, ys.stop - out_y0)
    sx = slice(xs.start - out_x0, xs.stop - out_x0)
    return (ys, xs), (sy, sx), warped


# ---- the scene
class Scene:
    """Everything cut from the first photograph and the plate."""

    def __init__(self) -> None:
        self.first = cv2.imread(str(FIRST))
        plate = cv2.imread(str(PLATE))
        plate_aligned, _ = register(self.first, plate)
        first_f = self.first.astype(np.float32)
        self.first_f = first_f
        ells = [e for _, e, _ in FIRST_BOWLS] + LAST_PLACES
        union = np.zeros((HEIGHT, WIDTH), np.float32)
        for e in ells:
            union = np.maximum(union, ellipse_mask(e, SHADOW_REACH + 8))
        # the gantry's rails, beam and rod as drawn in the first photograph (not under any bowl)
        plate_f = plate_aligned.astype(np.float32)
        rails = (np.abs(first_f - plate_f).max(axis=2) > 35).astype(np.float32)
        rails *= 1 - np.minimum(1, sum(ellipse_mask(e, 6) for e in ells))
        rails[:200] = 0
        rails = cv2.morphologyEx(rails, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        # the beam runs under the largest bowl's top edge: take its rows from either side of it
        rows = np.nonzero(rails[200:260, 420:500].any(axis=1))[0] + 200
        self.rails = cv2.dilate(rails, np.ones((5, 5), np.uint8))
        self.beam = np.zeros((HEIGHT, WIDTH), np.float32)
        self.beam[rows.min() : rows.max() + 1, 340:712] = 1  # exactly the beam's rows
        self.rod = self.rod_pixels()  # the gantry's rod hangs into the green bowl
        self.protect = np.maximum(
            np.maximum(self.rails * (1 - ellipse_mask(FIRST_BOWLS[0][1], 6)), self.beam),
            self.rod,
        )
        window = np.zeros((HEIGHT, WIDTH), np.float32)
        window[180:430, 690:915] = 1  # the gantry's end
        unknown = np.maximum(union, np.maximum(self.rails, window))
        self.plate = plate_f + smooth_offset(first_f, plate_f, unknown)  # bare, first's tone
        self.sprites = [self.make_sprite(i) for i in range(len(FIRST_BOWLS))]
        self.build_regions()
        self.shades = [self.make_shade(i) for i in range(len(FIRST_BOWLS))]

    def rod_pixels(self) -> np.ndarray:
        """The gantry's rod and its dark pad where they lie inside the green bowl (0-1).

        Grey or dark, colourless pixels (CIE Lab) inside the bowl's outline in a band round the
        rod's axis; the bowl's white wall, its green contents and the counter are not.
        """
        _, ell, _ = next(b for b in FIRST_BOWLS if b[0] == "green")
        lab = cv2.cvtColor(self.first.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
        light, chroma = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
        rod = (((light < 78) & (chroma < 14)) | (light < 55)) & (ellipse_mask(ell, -1) > 0.5)
        rod[:, : round(ell[0])] = False
        rod[:, round(ell[0]) + 13 :] = False
        rod[round(ell[1]) + 5 :] = False  # the rod ends in its dark pad, in the middle of the bowl
        return rod.astype(np.float32)

    def make_sprite(self, index: int) -> dict[str, Any]:
        """A bowl cut out of the first photograph: pixels and a soft alpha, in its own box."""
        name, ell, _ = FIRST_BOWLS[index]
        cx, cy, rx, ry = ell
        alpha_full = ellipse_mask((cx, cy, rx, ry), 0.8, 0.7)
        bgr = self.first.copy()
        hidden = (self.beam * (ellipse_mask(ell, 1) > 0.5)).astype(np.uint8)
        if hidden.any():  # the beam crosses the rim's top: paint the rim it hides from around it
            grown = cv2.dilate(hidden, np.ones((3, 3), np.uint8))
            bgr = cv2.inpaint(bgr, grown, 4, cv2.INPAINT_TELEA)
        if name == "green":  # the gantry's rod ends inside this bowl: paint it over from around
            grown = cv2.dilate((self.rod > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
            bgr = cv2.inpaint(bgr, grown, 5, cv2.INPAINT_TELEA)
        pad = 4
        x0, y0 = int(cx - rx) - pad, int(cy - ry) - pad
        x1, y1 = int(cx + rx) + pad + 1, int(cy + ry) + pad + 1
        return {
            "name": name,
            "ell": ell,
            "box": (x0, y0, x1, y1),
            "bgr": bgr[y0:y1, x0:x1].astype(np.float32),
            "orig": self.first[y0:y1, x0:x1].astype(np.float32),
            "alpha": alpha_full[y0:y1, x0:x1],
        }

    def build_regions(self) -> None:
        """The patch that shows the bare counter under a start place (where the bowl cast shade)."""
        first_bodies = [ellipse_mask(e, 3.0, 0.6) for _, e, _ in FIRST_BOWLS]
        protect = 1 - np.minimum(1, self.protect)
        self.gone: list[np.ndarray] = []
        for i, (_, e, _) in enumerate(FIRST_BOWLS):
            others = np.minimum(1, sum(b for j, b in enumerate(first_bodies) if j != i))
            soft = cv2.GaussianBlur(ellipse_mask(e, SHADOW_REACH), (0, 0), 4)
            self.gone.append((soft * protect * (1 - others)).astype(np.float32))

    def make_shade(self, index: int) -> dict[str, Any]:
        """The shade a bowl casts on the counter in the first photograph, as a multiplier.

        The first photograph over the bare counter (grey levels), outside the bowl and only where
        it is darker, within the reach of the shadow and clear of the rails and the other bowls.
        It is moved with the bowl when the bowl is set down.
        """
        _, ell, _ = FIRST_BOWLS[index]
        grey = lambda im: cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.0)  # noqa: E731
        ratio = grey(self.first_f.astype(np.uint8)).astype(np.float32) / np.maximum(
            grey(np.clip(self.plate + 0.5, 0, 255).astype(np.uint8)).astype(np.float32), 1.0
        )
        weight = self.gone[index] * (1 - ellipse_mask(ell, 0.0))
        if FIRST_BOWLS[index][0] == "green":  # the gantry's rod hangs in above this bowl: no shade
            cx, cy, _, ry = ell
            weight[: round(cy - ry) + 3, round(cx) - 4 : round(cx) + 16] = 0
        shade = 1.0 + (np.minimum(ratio, 1.0) - 1.0) * weight
        x0, y0, x1, y1 = self.sprites[index]["box"]
        pad = SHADOW_REACH + 10
        box = (max(x0 - pad, 0), max(y0 - pad, 0), min(x1 + pad, WIDTH), min(y1 + pad, HEIGHT))
        return {"box": box, "shade": shade[box[1] : box[3], box[0] : box[2]].astype(np.float32)}


# ---- tongs
def steel(across: np.ndarray) -> np.ndarray:
    """Grey level of brushed steel across a bar (-1..1): a bright streak a little off centre."""
    tone = STEEL_MID + 42 * np.exp(-((across - 0.18) ** 2) / 0.07) - 34 * np.abs(across) ** 3
    return tone - 28 * np.clip((np.abs(across) - 0.78) / 0.22, 0, 1)


def tongs_layers(tip: np.ndarray, opening: float) -> tuple[np.ndarray, np.ndarray, tuple] | None:
    """The pair of tongs as colour, alpha and the window (slices) they fill, or None when out.

    ``tip`` is the point on the bowl's near rim they hold; ``opening`` 0 (closed on the rim) to 1
    (open). Two arms about 14 px wide run from just by the rim down to ``SINK`` far below the
    picture (they converge toward it); each ends in a flat pad. The outer arm ends at the rim's
    outside, the inner one over it.
    """
    tip = np.asarray(tip, np.float64)
    if tip[1] - 22 >= HEIGHT:
        return None
    towards = SINK - tip
    distance = float(np.hypot(*towards))
    d = towards / distance  # along the arms, away from the bowl
    n = np.array([d[1], -d[0]])  # across them
    sep = 16.0 + 16.0 * opening
    s_tip = (-1.0 + 8.0 * opening, -8.0 + 8.0 * opening)  # outer, inner arm's tip along d
    length = (HEIGHT + 60 - tip[1]) / max(float(d[1]), 0.2)
    far = tip + d * length
    x0 = int(max(min(tip[0], far[0]) - 60, 0))
    x1 = int(min(max(tip[0], far[0]) + 60, WIDTH))
    y0 = int(max(tip[1] - 22, 0))
    ys, xs = np.mgrid[y0:HEIGHT, x0:x1].astype(np.float32)
    px, py = xs - np.float32(tip[0]), ys - np.float32(tip[1])
    along = px * np.float32(d[0]) + py * np.float32(d[1])
    side = px * np.float32(n[0]) + py * np.float32(n[1])
    alpha = np.zeros(xs.shape, np.float32)
    grey = np.zeros(xs.shape, np.float32)
    for lateral, start in zip((-sep / 2, sep / 2), s_tip):
        centre = np.float32(lateral) * (1 - along / np.float32(distance))
        width = 13.0 + 5.0 * np.clip((along - start) / max(length, 1.0), 0, 1)
        across = (side - centre) / (width / 2)
        reach = np.clip(along - start + 0.5, 0, 1)
        body = np.clip((1 - np.abs(across)) * (width / 2) + 0.5, 0, 1) * reach
        pad_across = (side - centre) / ((13.0 + 4.0) / 2)
        pad = (
            np.clip((1 - np.abs(pad_across)) * 8.5 + 0.5, 0, 1)
            * reach
            * np.clip(start + 8.0 - along + 0.5, 0, 1)
        )
        part = np.maximum(body, pad)
        tone = np.where(pad > body, steel(pad_across) * 1.06, steel(across))
        grey = np.where(part > alpha, tone, grey)
        alpha = np.maximum(alpha, part)
    bgr = np.stack([grey * 1.03, grey, grey * 0.97], axis=-1)
    return bgr, alpha, (slice(y0, HEIGHT), slice(x0, x1))


# ---- easing
def trapezoid(u: np.ndarray | float) -> np.ndarray | float:
    """0-1 position for 0-1 time: speeds up over ``RAMP``, steady, slows down over ``RAMP``."""
    u = np.clip(u, 0.0, 1.0)
    r = RAMP
    k = 2 * r * (1 - r)
    return np.where(
        u < r, u * u / k, np.where(u > 1 - r, 1 - (1 - u) ** 2 / k, (r / 2 + (u - r)) / (1 - r))
    )


def frames_for(distance: float, per_frame: float, least: int = 6) -> int:
    """Frames to cover ``distance`` px at an average of ``per_frame`` px per frame."""
    return max(least, int(np.ceil(distance / per_frame)))


# ---- the plan
def plan_order() -> list[int]:
    """Indices of the first photograph's bowls in the order they move.

    The order of the line (largest first). A bowl whose place overlaps a bowl not yet moved waits
    for it: that bowl goes first.
    """
    in_line = sorted(
        (i for i, b in enumerate(FIRST_BOWLS) if b[2] is not None), key=lambda i: FIRST_BOWLS[i][2]
    )
    moved: list[int] = []

    def blocker(i: int) -> int | None:
        cx, cy, rx, ry = LAST_PLACES[FIRST_BOWLS[i][2]]
        for j in in_line:
            if j == i or j in moved:
                continue
            x, y, a, b = FIRST_BOWLS[j][1]
            if np.hypot(cx - x, cy - y) < (rx + a) * 0.5 + (ry + b) * 0.5 + 6:
                return j
        return None

    def take(i: int) -> None:
        if i in moved:
            return
        while (j := blocker(i)) is not None:
            take(j)
        moved.append(i)

    for i in in_line:
        take(i)
    return moved


def render() -> tuple[list[np.ndarray], dict, Scene]:
    """The composite's frames, its report and the scene they were cut from."""
    scene = Scene()
    order = plan_order()
    count_bowls = len(FIRST_BOWLS)
    extra = next(i for i, b in enumerate(FIRST_BOWLS) if b[2] is None)
    erased = scene.gone[extra][..., None]
    base = scene.first_f * (1 - erased) + scene.plate * erased
    state = {"gone": [0.0] * count_bowls, "landed": [0] * count_bowls}
    end_scale = [
        LAST_PLACES[b[2]][2] / b[1][2] if b[2] is not None else 1.0 for b in FIRST_BOWLS
    ]  # the size the plan gives each bowl at its place in the line
    frames: list[np.ndarray] = []
    rec: dict[str, list] = {"centres": [], "scales": [], "states": [], "covered": [], "tongs": []}
    place_masks = {}
    for i in range(count_bowls):
        place_masks[(i, 0)] = ellipse_mask(FIRST_BOWLS[i][1]) > 0.5
        if FIRST_BOWLS[i][2] is not None:
            place_masks[(i, 1)] = ellipse_mask(LAST_PLACES[FIRST_BOWLS[i][2]]) > 0.5

    def starts_centre(i: int) -> np.ndarray:
        return np.array(FIRST_BOWLS[i][1][:2])

    def ends_centre(i: int) -> np.ndarray:
        return np.array(LAST_PLACES[FIRST_BOWLS[i][2]][:2])

    def sprite_over(
        canvas: np.ndarray, i: int, centre: np.ndarray, scale: float, key: str = "bgr"
    ) -> np.ndarray:
        """The bowl sprite drawn at ``centre`` with ``scale``."""
        sp = scene.sprites[i]
        home = FIRST_BOWLS[i][1][:2]
        premult = sp[key] * sp["alpha"][..., None]
        (ys, xs), (sy, sx), colour = placed(premult, sp["box"], home, centre, scale, 0.0)
        _, _, alpha = placed(sp["alpha"], sp["box"], home, centre, scale, 0.0)
        canvas[ys, xs] = canvas[ys, xs] * (1 - alpha[sy, sx][..., None]) + colour[sy, sx]
        return canvas

    def contact_shade(
        canvas: np.ndarray, i: int, centre: np.ndarray, scale: float, weight: float
    ) -> np.ndarray:
        """The bowl's own shade from the first photograph, moved and scaled with the bowl."""
        sh = scene.shades[i]
        home = FIRST_BOWLS[i][1][:2]
        (ys, xs), (sy, sx), warped = placed(sh["shade"], sh["box"], home, centre, scale, 1.0)
        mult = 1.0 + (warped[sy, sx] - 1.0) * weight
        canvas[ys, xs] = canvas[ys, xs] * mult[..., None]
        return canvas

    def local(centre: tuple, rx: float, ry: float, margin: int) -> tuple[tuple, np.ndarray]:
        """An ellipse drawn in a small window: the window's slices and the 0-1 mask."""
        x0, y0 = max(int(centre[0] - rx) - margin, 0), max(int(centre[1] - ry) - margin, 0)
        x1 = min(int(centre[0] + rx) + margin + 1, WIDTH)
        y1 = min(int(centre[1] + ry) + margin + 1, HEIGHT)
        mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
        at = (round((centre[0] - x0) * 8), round((centre[1] - y0) * 8))
        cv2.ellipse(mask, at, (round(rx * 8), round(ry * 8)), 0, 0, 360, 1, -1, cv2.LINE_AA, 3)
        return (slice(y0, y1), slice(x0, x1)), mask.astype(np.float32)

    def lifted_shadow(
        canvas: np.ndarray, i: int, centre: np.ndarray, scale: float, lift: float
    ) -> np.ndarray:
        """A softer, shifted shadow of a bowl that is off the counter (weight ``lift``)."""
        _, _, rx, ry = FIRST_BOWLS[i][1]
        at = (centre[0] + 3 + 9 * lift, centre[1] + 2 + 12 * lift)
        window, mask = local(at, rx * scale, ry * scale, 24)
        soft = cv2.GaussianBlur(mask, (0, 0), 2.5 + 4 * lift) * (0.30 - 0.10 * lift) * lift
        canvas[window] = canvas[window] * (1 - soft[..., None])
        return canvas

    def crops(weights: list[np.ndarray]) -> list[tuple]:
        """Each full-frame weight as (slices, cropped weight) over the box where it is not zero."""
        out = []
        for w in weights:
            ys, xs = np.nonzero(w > 1e-4)
            sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
            out.append((sl, w[sl][..., None].copy()))
        return out

    gone_crops = crops(scene.gone)
    place_boxes = {}
    for key, m in place_masks.items():
        ys, xs = np.nonzero(m)
        place_boxes[key] = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)

    def paint(carry: tuple | None, tongs: tuple | None) -> None:
        """One frame: ``carry`` = (bowl, centre, scale, lift), ``tongs`` = (tip, opening)."""
        canvas = base.copy()
        for i in range(count_bowls):
            g = state["gone"][i]
            if g:
                sl, w = gone_crops[i]
                canvas[sl] = canvas[sl] * (1 - w * g) + scene.plate[sl] * (w * g)
        for i in range(count_bowls):  # bowls set down keep their own sprite and shade
            if state["landed"][i]:
                canvas = contact_shade(canvas, i, ends_centre(i), end_scale[i], 1.0)
        for i in range(count_bowls):
            if state["landed"][i]:
                canvas = sprite_over(canvas, i, ends_centre(i), end_scale[i])
        for i in range(count_bowls):  # bowls not yet moved stand untouched
            if not state["gone"][i] and FIRST_BOWLS[i][2] is not None:
                canvas = sprite_over(canvas, i, starts_centre(i), 1.0, "orig")
        under = np.zeros((HEIGHT, WIDTH), np.float32)
        if carry is not None:
            i, centre, scale, lift = carry
            canvas = contact_shade(canvas, i, centre, scale, 1.0 - lift)
            canvas = lifted_shadow(canvas, i, centre, scale, lift)
            canvas = sprite_over(canvas, i, centre, scale * (1 + (LIFTED_SCALE - 1) * lift))
            _, _, rx, ry = FIRST_BOWLS[i][1]
            window, mask = local(centre, rx * scale, ry * scale, 2)
            under[window] = np.maximum(under[window], mask)
        if tongs is not None:
            layers = tongs_layers(*tongs)
            if layers is not None:
                bgr, tong_alpha, (wy, wx) = layers
                moved = cv2.warpAffine(
                    tong_alpha, np.float32([[1, 0, 9], [0, 1, 8]]), tong_alpha.shape[::-1]
                )
                soft = cv2.GaussianBlur(moved, (0, 0), 6.0) * 0.28
                canvas[wy, wx] = canvas[wy, wx] * (1 - soft[..., None])
                canvas[wy, wx] = restage.over(canvas[wy, wx], bgr, tong_alpha)
                under[wy, wx] = np.maximum(under[wy, wx], tong_alpha)
        frames.append(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
        # records: every bowl's centre, size scale, state and how much of its places is covered
        centres, scales, states, covered = [], [], [], []
        for i in range(count_bowls):
            if carry is not None and carry[0] == i:
                centres.append([round(float(carry[1][0]), 1), round(float(carry[1][1]), 1)])
                scales.append(round(float(carry[2] * (1 + (LIFTED_SCALE - 1) * carry[3])), 3))
                states.append("moving")
            else:
                at_end = bool(state["landed"][i])
                c = ends_centre(i) if at_end else starts_centre(i)
                centres.append([round(float(c[0]), 1), round(float(c[1]), 1)])
                scales.append(round(end_scale[i], 3) if at_end else 1.0)
                gone = "gone" if FIRST_BOWLS[i][2] is None else "start"
                states.append("end" if at_end else gone)
            for which in (0, 1):
                m = place_masks.get((i, which))
                if m is None:
                    covered.append(0.0)
                    continue
                y0, y1, x0, x1 = place_boxes[(i, which)]
                share = (under[y0:y1, x0:x1][m[y0:y1, x0:x1]] > 0.2).mean()
                covered.append(round(float(share), 3))
        rec["centres"].append(centres)
        rec["scales"].append(scales)
        rec["states"].append(states)
        rec["covered"].append(covered)
        tip = None
        if tongs is not None:
            tip = [round(float(tongs[0][0]), 1), round(float(tongs[0][1]), 1)]
            tip.append(round(float(tongs[1]), 2))
        rec["tongs"].append(tip)

    def hold(count: int) -> None:
        paint(None, None)
        for _ in range(count - 1):
            frames.append(frames[-1])
            for key in rec:
                rec[key].append(rec[key][-1])

    def move_tongs(a: np.ndarray, b: np.ndarray, count: int, opening: float) -> None:
        for u in trapezoid(np.arange(1, count + 1) / count):
            paint(None, (a + (b - a) * u, opening))

    def out_point(grip: np.ndarray) -> np.ndarray:
        """Where the tips are, below the picture, when the tongs are out (on the ray to SINK)."""
        direction = (SINK - grip) / np.hypot(*(SINK - grip))
        return grip + direction * ((OUT_Y - grip[1]) / direction[1])

    cuts: list[int] = []
    moves: list[dict[str, Any]] = []
    hold(START_HOLD)
    for i in order:
        name, (_, _, rx, ry), j = FIRST_BOWLS[i]
        start, end = starts_centre(i), ends_centre(i)
        s_end = end_scale[i]
        began = len(frames)
        grip_start = start + np.array([0.0, ry])
        out_tip = out_point(grip_start)
        n_in = frames_for(float(np.hypot(*(out_tip - grip_start))), APPROACH_PX, 12)
        move_tongs(out_tip, grip_start, n_in, 1.0)
        grab = len(frames)
        for u in restage.ease(np.arange(1, CLOSE + 1) / CLOSE):
            paint(None, (grip_start, 1.0 - float(u)))
        lift_at = len(frames)
        for u in restage.ease(np.arange(1, LIFT + 1) / LIFT):
            state["gone"][i] = 1.0
            held = start + np.array([0.0, ry * (1 + (LIFTED_SCALE - 1) * u)])
            paint((i, start, 1.0, float(u)), (held, 0.0))
        carry_at = len(frames)
        n_carry = frames_for(float(np.hypot(*(end - start))), CARRY_PX, 12)
        for u in trapezoid(np.arange(1, n_carry + 1) / n_carry):
            c = start + (end - start) * u
            scale = 1.0 + (s_end - 1.0) * u
            paint((i, c, scale, 1.0), (c + np.array([0.0, ry * scale * LIFTED_SCALE]), 0.0))
        lower_at = len(frames)
        for u in restage.ease(np.arange(1, LOWER + 1) / LOWER):
            rim = ry * s_end * (1 + (LIFTED_SCALE - 1) * (1 - u))
            paint((i, end, s_end, 1.0 - float(u)), (end + np.array([0.0, rim]), 0.0))
        state["landed"][i] = 1
        release_at = len(frames)
        grip_end = end + np.array([0.0, ry * s_end])
        for u in restage.ease(np.arange(1, RELEASE + 1) / RELEASE):
            paint(None, (grip_end, float(u)))
        out_tip = out_point(grip_end)
        n_out = frames_for(float(np.hypot(*(out_tip - grip_end))), APPROACH_PX, 12)
        move_tongs(grip_end, out_tip, n_out, 1.0)
        still_at = len(frames)
        hold(STILL)
        cuts.append(still_at + STILL // 2)
        moves.append(
            {
                "bowl": name,
                "index": i,
                "place": j,
                "from": [float(v) for v in start],
                "to": [float(v) for v in end],
                "size_scale_end": round(s_end, 3),
                "frames": {
                    "approach": began,
                    "grab": grab,
                    "lift": lift_at,
                    "carry": carry_at,
                    "lower": lower_at,
                    "release": release_at,
                    "retreat": release_at + RELEASE,
                    "still": [still_at, still_at + STILL - 1],
                },
            }
        )
    frames[0] = np.clip(base + 0.5, 0, 255).astype(np.uint8)
    bowls = []
    for name, ell, place in FIRST_BOWLS:
        last_ell = list(LAST_PLACES[place]) if place is not None else None
        bowls.append(
            {
                "name": name,
                "first_ellipse": list(ell),
                "place": place,
                "last_ellipse": last_ell,
                "size_px_first": round(2 * ell[2], 1),
                "size_px_last": round(2 * LAST_PLACES[place][2], 1) if place is not None else None,
            }
        )
    report = {
        "item": ITEM,
        "frames": len(frames),
        "fps": FPS,
        "seconds": round(len(frames) / FPS, 2),
        "cuts": cuts,
        "order": [FIRST_BOWLS[i][0] for i in order],
        "order_index": order,
        "bowls": bowls,
        "moves": moves,
        "end_still": moves[-1]["frames"]["still"],
        "bowls_keep_first_photograph_sprite": True,
        **rec,
    }
    return frames, report, scene


def build() -> dict:
    """Write the composite, its report and the polish request."""
    frames, report, scene = render()
    spec = {
        "prompt": PROMPT,
        "references": ["first.png"],
        "duration_s": round(len(frames) / FPS, 3),
        "cuts": report["cuts"],
    }
    folder = restage.write_design(ITEM, frames, spec)
    cv2.imwrite(str(folder / "bare.png"), np.clip(scene.plate + 0.5, 0, 255).astype(np.uint8))
    (folder / "composite.json").write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    r = build()
    print(r["item"], "frames", r["frames"], "(%.1f s)" % r["seconds"], "cuts", r["cuts"])
    print("order", r["order"])
    for m in r["moves"]:
        print(" ", m["bowl"], "->", m["place"], "size end x%.3f" % m["size_scale_end"], m["frames"])
