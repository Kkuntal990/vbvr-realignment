"""G-240/00004 re-staged as an exact composite: two rubber rings put on two coasters by a hand.

Abstract G-240 ("add borders to the shapes without one"): several shapes, some with a thin black
border and some without; a border is added to those without. The staging (kept; four siblings
are accepted) is a green cutting mat seen from above with a peach triangle and a peach pentagon
that have black edges and a teal and a small yellow round coaster that have none. In the last
photograph each coaster has a thin black rubber ring round it. The earlier takes drew the ring of
the yellow coaster as large as the teal one's and shrank it to fit, and doubled the yellow
coaster for a moment. Here nothing is left to Omni:

* each ring is the last photograph's own ring, cut from the pixels where the two photographs
  differ (a thin dark annulus round the coaster; its middle is empty, so the coaster shows
  through) and used at exactly that size for the whole clip, except that a ring held off the mat is
  ``LIFT`` (4 percent) larger with a softer, shifted shadow, as in the G-3 plates;
* one photographed hand and forearm (``assets/g3_hand_i.png``, the saucer it held removed, as in
  ``g3_plates.py``) comes up over the bottom edge (the nearer long edge: the coasters lie at
  y = 390 of 720) holding the ring by its near side between thumb and fingers, carries it up the
  picture at an eased steady pace of at most ``CARRY_SPEED`` px per second, lowers it round the
  coaster, lets go and goes back out; the forearm points from the thumb at a fixed point below the
  picture. The teal ring first, then the yellow one;
* the coasters, the triangle and the pentagon are the first photograph's own pixels and never
  move; between the two moves nothing moves for eight frames and the clip is cut there
  (``cuts`` in ``polish.json``): ``restage.polish`` sends each move to Omni as its own request;
* the closing frames settle onto the last photograph itself.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g240_rings.py build
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "G-240/00004"
EARLIER = restage.RUN.parent / "eval500-r12" / ITEM / "design"
FIRST, LAST = EARLIER / "natural_first.png", EARLIER / "natural_last.png"
ASSETS = restage.RUN / "assets"
W, H = restage.SIZE

# ---- the scene (pixels of the 1280x720 photographs)
COASTERS = [  # in the order the rings are put on: where it lies and how far to look for its ring
    {"name": "teal", "centre": (590, 388), "radius": 72},
    {"name": "yellow", "centre": (893, 388), "radius": 52},
]
PIECES = [  # every piece on the mat: centre and the half axes of a patch well inside it
    {"name": "triangle", "centre": (409, 368), "rx": 36, "ry": 26},
    {"name": "teal", "centre": (590, 389), "rx": 38, "ry": 32},
    {"name": "pentagon", "centre": (750, 391), "rx": 24, "ry": 20},
    {"name": "yellow", "centre": (893, 389), "rx": 22, "ry": 19},
]
DARK = 92  # V (HSV) below which the last photograph's pixel belongs to a ring
SOFT = (112.0, 78.0)  # V at which a ring pixel is not at all / wholly opaque

# ---- the hand (the G-3 hand, scaled)
HAND_VARIANT = "i"
HAND_WIDTH = 72  # px across the hand and the fingers
BASE = np.array([640.0, H + 500.0])  # the forearm points from the thumb at this fixed point
LIFT = 0.04  # a ring held off the mat is this much larger, with a softer, shifted shadow
CARRY_SPEED = 230.0  # px per second, at most, while the ring is carried (peak of the ease)
EXIT_SPEED = 330.0  # px per second, at most, for the empty hand going out
RAMP_FRAMES = 14  # frames over which the speed rises to (and falls from) its cruise value
START_HOLD, END_HOLD, STILL, LOWER, OPEN = 10, 19, 8, 8, 3  # frames
ARRIVE_FADE = 14  # frames over which the picture settles onto the last photograph at the end

VARIANTS = {  # calibration videos for the check: every one of them must fail it
    "right": {},
    "shrink": {"carry_scale": {"teal": 1.30, "yellow": 1.30}},
    "yellow_big": {"carry_scale": {"yellow": 1.65}},
    "double": {"double": True},
    "wrong_pieces": {"targets": {"teal": (409, 372), "yellow": (750, 394)}},
    "second_missing": {"skip": ("yellow",)},
}


# ---- the rings
def ring_mask(first: np.ndarray, last: np.ndarray, spec: dict) -> np.ndarray:
    """Pixels of the last photograph's ring round one coaster (binary, full frame).

    A pixel belongs to the ring where it is dark (the ring is near black, the mat, the coaster
    and the table are not) or has darkened strongly since the first photograph, near the coaster.
    """
    v_last = cv2.cvtColor(last, cv2.COLOR_BGR2HSV)[..., 2].astype(np.int16)
    v_first = cv2.cvtColor(first, cv2.COLOR_BGR2HSV)[..., 2].astype(np.int16)
    near = np.zeros((H, W), np.uint8)
    cv2.circle(near, spec["centre"], spec["radius"], 1, -1)
    mask = (((v_last < DARK) | ((v_first - v_last > 30) & (v_last < 118))) & (near > 0)).astype(
        np.uint8
    )
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (labels == keep).astype(np.uint8)


def ring_sprite(first: np.ndarray, last: np.ndarray, spec: dict) -> dict:
    """The ring cut out of the last photograph, centred on its own middle.

    ``bgr`` and ``alpha`` are drawn with ``restage.placed`` (about the sprite's centre).
    ``outer`` and ``inner`` are the full axes (px) of the outer and the inner edge, ``thick`` the
    band's thickness and ``mid`` the half axes of the line through the middle of the band (where
    the thumb rests).
    """
    mask = ring_mask(first, last, spec)
    contours, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    (ox, oy), (ow, oh), _ = cv2.fitEllipse(max(contours, key=len))
    x, y, w, h = cv2.boundingRect(mask)
    cx, cy = x + w / 2.0, y + h / 2.0
    # the band's thickness: twice the half-width of its ridge in the distance transform
    ridge = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    thick = float(2 * np.percentile(ridge[ridge > 0.5 * ridge.max()], 50))
    v = cv2.cvtColor(last, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32)
    soft = np.clip((SOFT[0] - v) / (SOFT[0] - SOFT[1]), 0.0, 1.0)
    reach = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    alpha = cv2.GaussianBlur(np.maximum(soft * reach, mask.astype(np.float32)), (0, 0), 0.7)
    alpha *= cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    core = (alpha > 0.95) & (mask > 0)
    colour = last[core].mean(axis=0)
    bgr = np.minimum(last.astype(np.float32), colour * 1.25)  # edge pixels: ring colour only
    pad = 8
    half_w, half_h = int(w / 2) + pad, int(h / 2) + pad
    cx, cy = float(round(cx)), float(round(cy))  # an even-sized window: its middle is a pixel
    x0, y0 = int(cx) - half_w, int(cy) - half_h
    window = (slice(y0, y0 + 2 * half_h), slice(x0, x0 + 2 * half_w))
    sprite = {
        "bgr": bgr[window].astype(np.uint8),
        "alpha": alpha[window].astype(np.float32),
        "centre": (cx, cy),
        "outer": (float(w), float(h)),
        "inner": (float(w - 2 * thick), float(h - 2 * thick)),
        "thick": thick,
        "mid": ((w - thick) / 2.0, (h - thick) / 2.0),
        "fit_outer": (float(ow), float(oh)),
    }
    return sprite


def ring_set(canvas: np.ndarray, sprite: dict, centre: tuple, scale: float, lift: float,
             ) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """A ring drawn at ``centre`` with its shadow (``lift`` 0 on the mat, 1 held off it).

    Returns the canvas and the ring's alpha on the full frame.
    """
    bgr, alpha = restage.placed(sprite, centre, 0.0, scale, canvas.shape)
    canvas = restage.shadow(canvas, alpha, (1, 2), 1.5, 0.22 * (1 - 0.7 * lift))
    canvas = restage.shadow(canvas, alpha, (5 + 10 * lift, 6 + 14 * lift), 4 + 6 * lift,
                            0.05 + 0.15 * lift)  # fmt: skip
    return restage.over(canvas, bgr, alpha), alpha


# ---- the hand (the G-3 hand: thumb over the held thing, fingers under it)
def hand_sprite(variant: str = HAND_VARIANT, width: int = HAND_WIDTH) -> dict:
    """The photographed hand and forearm without the saucer it held, ready to draw.

    Two layers: ``body`` is all the skin (it goes UNDER the held thing, which hides the fingers
    that went beneath it) and ``thumb`` is the skin that lay over the saucer (it goes OVER the held
    thing). ``tip`` is the thumb tip (the grip), ``u`` the unit vector from the tip to the
    saucer's middle, ``inset`` how far inside the saucer's rim the tip lay and ``axis`` the
    forearm's direction. The forearm keeps the photograph's proportions (no lengthening).
    """
    sheet = cv2.imread(str(ASSETS / f"g3_hand_{variant}.png"))
    whole = max(restage.cutouts(sheet, 20000), key=lambda c: c["alpha"].size)
    bgr, cut = whole["bgr"], whole["alpha"]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    skin = (hsv[..., 1] > 45) & ((hsv[..., 0] < 28) | (hsv[..., 0] > 168)) & (cut > 0.5)
    skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(skin, 8)
    skin = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    grey = ((hsv[..., 1] < 40) & (cut > 0.5) & (skin == 0)).astype(np.uint8)
    grey = cv2.morphologyEx(grey, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grey, 8)
    plate = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    contours, _ = cv2.findContours(plate, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (cx, cy), rim = cv2.minEnclosingCircle(max(contours, key=len))
    # the skin's own edge carries the green ground's spill: repaint it from the skin just inside
    core = cv2.erode(skin, np.ones((13, 13), np.uint8)).astype(np.float32)
    weight = cv2.GaussianBlur(core, (0, 0), 6) + 1e-4
    fill = cv2.GaussianBlur(bgr.astype(np.float32) * core[..., None], (0, 0), 6) / weight[..., None]
    edge = (skin > 0) & (core == 0)
    bgr = bgr.copy()
    bgr[edge] = np.clip(fill[edge], 0, 255).astype(np.uint8)
    ys, xs = np.nonzero(skin)
    dist = np.hypot(xs - cx, ys - cy)
    inside = np.nonzero(dist < rim - 2)[0]
    tip_k = inside[int(np.argmin(dist[inside]))]  # the skin nearest the saucer's middle
    tip = np.array([xs[tip_k], ys[tip_k]], np.float32)
    centre = np.array([cx, cy], np.float32)
    toward = (centre - tip) / np.linalg.norm(centre - tip)
    inset = float(rim - np.linalg.norm(centre - tip))
    rows = np.nonzero(skin.any(axis=1))[0]
    widths = skin.sum(axis=1).astype(np.float32)
    top = int(tip[1])
    low, high = top + int(0.2 * (rows[-1] - top)), top + int(0.5 * (rows[-1] - top))
    wrist = low + int(np.argmin(cv2.GaussianBlur(widths[low:high, None], (1, 0), 15)[:, 0]))
    knuckles = float(widths[top : wrist - 100].max())
    disc = np.zeros_like(skin)
    cv2.circle(disc, (int(cx), int(cy)), int(rim - 1), 1, -1)
    soft = cv2.GaussianBlur(cv2.erode(skin, np.ones((3, 3), np.uint8)).astype(np.float32),
                            (0, 0), 1.6) * cut  # fmt: skip
    f = width / knuckles

    def scaled(image: np.ndarray) -> np.ndarray:
        size = (int(image.shape[1] * f), int(image.shape[0] * f))
        return cv2.resize(image.astype(np.float32), size, interpolation=cv2.INTER_AREA)

    colour, body, thumb = scaled(bgr), scaled(soft), scaled(soft * disc)
    xs_b, ys_b = np.nonzero(body[-60:] > 0.5)[1], np.nonzero(body[-60:] > 0.5)[0]
    end = np.array([xs_b.mean(), ys_b.mean() + body.shape[0] - 60])
    rows_w = np.nonzero(body[int(wrist * f) - 2 : int(wrist * f) + 2] > 0.5)
    mid = np.array([rows_w[1].mean(), wrist * f])
    axis = (end - mid) / np.linalg.norm(end - mid)
    points = np.argwhere(body > 0.1)[::3][:, ::-1].astype(np.float32)
    return {"bgr": np.clip(colour, 0, 255).astype(np.uint8), "body": body, "thumb": thumb,
            "tip": tip * f, "u": toward, "inset": inset * f, "axis": axis,
            "hull": cv2.convexHull(points)[:, 0, :], "width": width}  # fmt: skip


def pose(hand: dict, grip: np.ndarray, scale: float, base: np.ndarray = BASE) -> np.ndarray:
    """2x3 matrix drawing the hand: thumb tip on ``grip``, forearm aimed at ``base``."""
    aim = base - grip
    turn = np.arctan2(aim[1], aim[0]) - np.arctan2(hand["axis"][1], hand["axis"][0])
    c, s = np.cos(turn) * scale, np.sin(turn) * scale
    matrix = np.array([[c, -s], [s, c]], np.float32)
    return np.hstack([matrix, (grip - matrix @ hand["tip"])[:, None]]).astype(np.float32)


def warped(hand: dict, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The hand's colour, body alpha and thumb alpha drawn into the frame."""
    size = (W, H)
    bgr = cv2.warpAffine(hand["bgr"], matrix, size, flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    body = cv2.warpAffine(hand["body"], matrix, size, flags=cv2.INTER_LINEAR)
    thumb = cv2.warpAffine(hand["thumb"], matrix, size, flags=cv2.INTER_LINEAR)
    return bgr, body, thumb


def rest_grip(hand: dict, grip: np.ndarray, base: np.ndarray = BASE, extra: float = 0.0,
              ) -> np.ndarray:  # fmt: skip
    """Where the hand waits: along its own arm beyond ``grip``, wholly out of the picture."""
    aim = (base - grip) / np.linalg.norm(base - grip)
    for step in range(0, 2000, 10):
        here = grip + aim * step
        matrix = pose(hand, here, 1.0, base)
        y = (hand["hull"] @ matrix[:, :2].T + matrix[:, 2])[:, 1]
        if y.min() >= H + 6 + extra:
            return here
    raise RuntimeError("the hand never leaves the picture")


def hand_out(hand: dict, grip: np.ndarray, scale: float) -> bool:
    """Whether the whole hand, with its thumb tip on ``grip``, lies below the picture."""
    matrix = pose(hand, grip, scale)
    y = (hand["hull"] @ matrix[:, :2].T + matrix[:, 2])[:, 1]
    return bool(y.min() >= H + 4)


def arm_margin(hand: dict, matrix: np.ndarray) -> float:
    """How far beyond the picture's bottom edge the arm's cut end lies (negative: it would show)."""
    h, w = hand["bgr"].shape[:2]
    ends = np.array([[0, h - 1], [w - 1, h - 1]], np.float32) @ matrix[:, :2].T + matrix[:, 2]
    return float(ends[:, 1].min() - H)


def paced(distance: float, top_speed: float, ramp: int = RAMP_FRAMES) -> np.ndarray:
    """Shares (0-1, last is 1) of ``distance`` covered after each frame: eased steady pace.

    The speed rises over ``ramp`` frames (half cosine), holds ``top_speed`` px per second and falls
    the same way, so it never exceeds ``top_speed`` (a path too short to cruise is a triangle).
    """
    step = top_speed / restage.FPS  # px per frame at the top
    ramp = float(min(ramp, distance / step))  # frames per ramp (a short path is a triangle)
    cruise = distance / step - ramp  # a ramp covers half of ``ramp * step``
    total = 2 * ramp + cruise
    count = int(np.ceil(total))
    time = (np.arange(count) + 0.5) * total / count
    up = 0.5 - 0.5 * np.cos(np.pi * np.clip(time / max(ramp, 1e-6), 0, 1))
    down = 0.5 - 0.5 * np.cos(np.pi * np.clip((total - time) / max(ramp, 1e-6), 0, 1))
    covered = np.cumsum(np.minimum(up, down))
    return covered / covered[-1]


def hold_offset(hand: dict, grip: np.ndarray, scale: float, sprite: dict) -> np.ndarray:
    """From the thumb tip to the ring's middle: the tip lies on the ring band's middle line."""
    toward = pose(hand, grip, 1.0)[:, :2] @ hand["u"]
    a, b = sprite["mid"]
    along = a * b / np.hypot(b * toward[0], a * toward[1])  # the middle line's radius that way
    return toward * scale * along


def grip_for(hand: dict, centre: np.ndarray, scale: float, sprite: dict) -> np.ndarray:
    """The thumb-tip position that holds the ring with its middle at ``centre``."""
    grip = centre + np.array([0.0, sprite["mid"][1] * scale])
    for _ in range(6):
        grip = centre - hold_offset(hand, grip, scale, sprite)
    return grip


# ---- the clip
def piece_boxes() -> list[dict]:
    """The pieces' report: name, centre and the half axes of an interior patch."""
    return [{"name": p["name"], "centre": list(p["centre"]), "rx": p["rx"], "ry": p["ry"]}
            for p in PIECES]  # fmt: skip


def compose(variant: str = "right") -> tuple[list[np.ndarray], dict, np.ndarray, np.ndarray]:
    """The composite frames, the report and two per-frame masks (quarter size).

    The masks are what the hand and the carried ring cover (``layers``) and where the hand's skin
    is (``hands``).

    ``variant`` other than ``"right"`` builds a wrong video for calibrating the check (see
    ``VARIANTS``).
    """
    options = VARIANTS[variant]
    first = cv2.imread(str(FIRST)).astype(np.float32)
    last_image = cv2.imread(str(LAST))
    last = last_image.astype(np.float32)
    hand = hand_sprite()
    sprites = {c["name"]: ring_sprite(first.astype(np.uint8), last_image, c) for c in COASTERS}
    plan = []
    for spec in COASTERS:
        sprite = sprites[spec["name"]]
        target = options.get("targets", {}).get(spec["name"], spec["centre"])
        # the ring's own middle is where the last photograph has it (a pixel or two off the coaster)
        end = np.array(target, np.float64) + (np.array(sprite["centre"]) - spec["centre"])
        plan.append({"name": spec["name"], "sprite": sprite, "end": end,
                     "carry": float(options.get("carry_scale", {}).get(spec["name"], 1 + LIFT)),
                     "skip": spec["name"] in options.get("skip", ())})  # fmt: skip
    frames: list[np.ndarray] = []
    layers: list[np.ndarray] = []
    skin: list[np.ndarray] = []
    record: dict[str, list] = {"centres": [], "scales": [], "states": [], "inside": [], "hands": []}
    state = {p["name"]: {"centre": None, "scale": None, "mode": "absent"} for p in plan}
    twin = {"on": False}

    cache: dict[tuple, np.ndarray] = {}

    def on_mat(names: tuple) -> np.ndarray:
        """The first photograph with the named rings lying on their coasters."""
        if names not in cache:
            canvas = first.copy()
            for p in plan:
                if p["name"] in names:
                    centre = tuple(np.rint(p["end"]))
                    canvas, _ = ring_set(canvas, p["sprite"], centre, 1.0, 0.0)
            cache[names] = canvas
        return cache[names]

    def shoot(hold: np.ndarray | None = None, ring: dict | None = None, lift: float = 0.0,
              count: int = 1) -> None:  # fmt: skip
        """One frame, ``count`` times: the hand's thumb at ``hold``, ``ring`` the one it carries."""
        # the rings already on their coasters (the held one is drawn over the hand)
        every = tuple(p["name"] for p in plan if state[p["name"]]["mode"] == "set"
                      and not p["skip"])  # fmt: skip
        others = tuple(n for n in every if ring is None or n != ring["name"])
        static, canvas = on_mat(every).copy(), on_mat(others).copy()
        if twin["on"]:  # calibration only: the yellow coaster doubled
            canvas = doubled(canvas, first)
        thumb = None
        hand_alpha = None
        if hold is not None:
            scale = 1 + (ring["carry"] - 1) * lift if ring is not None else 1.0
            matrix = pose(hand, hold, scale)
            bgr, body, thumb_alpha = warped(hand, matrix)
            canvas = restage.shadow(canvas, body, (13 + 5 * lift, 18 + 7 * lift), 9.0, 0.24)
            canvas = restage.over(canvas, bgr, body)
            thumb = (bgr, thumb_alpha)
            hand_alpha = body
        if ring is not None and not ring["skip"]:
            st = state[ring["name"]]
            canvas, _ = ring_set(canvas, ring["sprite"], tuple(st["centre"]), st["scale"], lift)
        if thumb is not None:
            canvas = restage.shadow(canvas, thumb[1], (3, 4), 3.0, 0.25)
            canvas = restage.over(canvas, *thumb)
        image = np.clip(canvas + 0.5, 0, 255).astype(np.uint8)
        mask = (np.abs(canvas - static).max(axis=2) > 3).astype(np.uint8)
        small = cv2.resize(mask, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        hand_small = np.zeros((H // 4, W // 4), np.uint8)
        if hand_alpha is not None:
            skin_mask = (hand_alpha > 0.1).astype(np.uint8)
            hand_small = cv2.resize(skin_mask, (W // 4, H // 4), interpolation=cv2.INTER_AREA) > 0
        for _ in range(count):
            frames.append(image)
            layers.append((small > 0).astype(np.uint8))
            skin.append(hand_small.astype(np.uint8))
            record["centres"].append([None if st["centre"] is None else
                                      [round(float(st["centre"][0]), 2),
                                       round(float(st["centre"][1]), 2)]
                                      for st in state.values()])  # fmt: skip
            record["scales"].append([None if st["scale"] is None else round(float(st["scale"]), 4)
                                     for st in state.values()])  # fmt: skip
            record["states"].append([st["mode"] for st in state.values()])
            record["inside"].append([bool(inside(p, state[p["name"]])) for p in plan])
            record["hands"].append(None if hold is None else
                                   [round(float(v), 1) for v in hold])  # fmt: skip

    def inside(p: dict, st: dict) -> bool:
        """The whole ring (with 6 px to spare) lies in the picture."""
        if st["centre"] is None or st["mode"] == "absent":
            return False
        ow, oh = p["sprite"]["outer"]
        s = st["scale"] or 1.0
        x, y = st["centre"]
        return bool(x - ow * s / 2 >= 6 and x + ow * s / 2 <= W - 6 and y - oh * s / 2 >= 6
                    and y + oh * s / 2 <= H - 6)  # fmt: skip

    cuts: list[int] = []
    moves: list[dict] = []
    shoot(count=START_HOLD)
    for number, p in enumerate(plan):
        sprite, end, carry = p["sprite"], p["end"], p["carry"]
        name = p["name"]
        first_frame = len(frames)
        # the ring starts out of the picture, straight below its place (a wrong video, built to
        # calibrate the check, keeps the right video's timeline)
        centre = end.copy()
        for _ in range(400):
            top = centre[1] - sprite["outer"][1] * (1 + LIFT) / 2
            grip = grip_for(hand, centre, 1 + LIFT, sprite)
            if top >= H + 4 and hand_out(hand, grip, 1 + LIFT):
                break
            centre = centre + np.array([0.0, 6.0])
        start = centre
        steps = paced(float(np.linalg.norm(start - end)), CARRY_SPEED)
        state[name].update(mode="carried", scale=carry)
        for share in steps:
            state[name]["centre"] = start + (end - start) * share
            grip = grip_for(hand, state[name]["centre"], carry, sprite)
            if number == 1 and options.get("double"):
                twin["on"] = len(frames) - first_frame >= 20 and len(frames) - first_frame < 28
            shoot(grip, p, 1.0)
        twin["on"] = False
        carried = len(frames)
        state[name]["mode"] = "lowering"
        for u in restage.ease(np.arange(1, LOWER + 1) / LOWER):
            lift = 1.0 - float(u)
            state[name]["scale"] = 1 + (carry - 1) * lift
            grip = grip_for(hand, end, state[name]["scale"], sprite)
            shoot(grip, p, lift)
        state[name]["mode"], state[name]["scale"] = "set", 1.0
        lowered = len(frames)
        g1 = grip_for(hand, end, 1.0, sprite)
        shoot(g1, p, 0.0, count=OPEN)
        gone = rest_grip(hand, g1)
        letting = len(frames)
        for share in paced(float(np.linalg.norm(gone - g1)), EXIT_SPEED, 8):
            shoot(g1 + (gone - g1) * share, p, 0.0)
        reach = float(H - min(h[1] for h in record["hands"][first_frame:] if h is not None))
        moves.append({
            "ring": name, "coaster": list(COASTERS[number]["centre"]),
            "box": [round(float(end[0] - sprite["outer"][0] / 2), 1),
                    round(float(end[1] - sprite["outer"][1] / 2), 1),
                    round(float(end[0] + sprite["outer"][0] / 2), 1),
                    round(float(end[1] + sprite["outer"][1] / 2), 1)],
            "width": round(sprite["outer"][0], 1), "height": round(sprite["outer"][1], 1),
            "inner": [round(v, 1) for v in sprite["inner"]],
            "start": [round(float(start[0]), 1), round(float(start[1]), 1)],
            "end": [round(float(end[0]), 1), round(float(end[1]), 1)],
            "frames": [first_frame, len(frames)], "carry": [first_frame, carried],
            "lower": [carried, lowered], "release": [lowered, letting],
            "exit": [letting, len(frames)], "carry_scale": carry,
            "reach_px": round(reach, 1),
            "peak_speed_px_s": round(float(max(
                np.hypot(*(np.array(record["centres"][k + 1][number])
                           - np.array(record["centres"][k][number]))) * restage.FPS
                for k in range(first_frame, carried - 1))), 1),
        })  # fmt: skip
        if number < len(plan) - 1:
            cuts.append(len(frames) + STILL // 2)
            shoot(count=STILL)
    shoot(count=END_HOLD)
    total = len(frames)
    for index in range(total - ARRIVE_FADE, total):  # the picture settles onto the last photograph
        m = float(restage.ease((index - (total - ARRIVE_FADE) + 1) / ARRIVE_FADE))
        frames[index] = np.clip(frames[index] * (1 - m) + last * m + 0.5, 0, 255).astype(np.uint8)
    frames[0] = cv2.imread(str(FIRST))
    frames[-1] = last_image.copy()
    report = {
        "item": ITEM, "variant": variant, "frames": len(frames), "fps": restage.FPS,
        "cuts": cuts, "hand_px": HAND_WIDTH, "carry_speed_px_s": CARRY_SPEED,
        "lift": LIFT, "pieces": piece_boxes(), "rings": [m["ring"] for m in moves],
        "moves": moves, "order": [p["name"] for p in plan],
        "centres": record["centres"], "scales": record["scales"], "states": record["states"],
        "inside": record["inside"], "hand": record["hands"],
        "ring_outer": {p["name"]: [round(v, 1) for v in p["sprite"]["outer"]] for p in plan},
        "ring_inner": {p["name"]: [round(v, 1) for v in p["sprite"]["inner"]] for p in plan},
        "coasters": {c["name"]: list(c["centre"]) for c in COASTERS},
        "stills": [START_HOLD // 2, *(c for c in cuts), len(frames) - 1],
        "settled": total - ARRIVE_FADE - 1,
    }  # fmt: skip
    return frames, report, np.stack(layers), np.stack(skin)


def doubled(canvas: np.ndarray, first: np.ndarray) -> np.ndarray:
    """Calibration only: a second yellow coaster (a copy of the first photograph's) beside it."""
    cx, cy = COASTERS[1]["centre"]
    mask = np.zeros((H, W), np.float32)
    cv2.ellipse(mask, (cx, cy), (33, 29), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), 1.2)
    matrix = np.float32([[1, 0, -72], [0, 1, 70]])
    moved = cv2.warpAffine(first, matrix, (W, H), borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(mask, matrix, (W, H))
    return restage.over(canvas, moved, alpha)


def build(variant: str = "right", out: Path | None = None) -> dict:
    """Write the composite, its end frames, report and polish request (or a calibration video)."""
    frames, report, layers, skin = compose(variant)
    if variant != "right":
        assert out is not None
        restage.prepare.write_video(frames, out, restage.FPS)
        return report
    seconds = len(frames) / restage.FPS
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(seconds, 3),
            "cuts": report["cuts"]}  # fmt: skip
    folder = restage.write_design(ITEM, frames, spec)
    (folder / "composite.json").write_text(json.dumps(report))
    np.savez_compressed(folder / "g240_layers.npz", layers=layers, hands=skin)
    return report


PROMPT = (
    "Make Video1 look like real camera footage of the cutting mat in Image1, seen from above: one "
    "hand reaches in holding a thin black rubber ring, carries it across the mat, sets it down "
    "round a round coaster and goes back out. Image1 is the first frame. Keep the hand and the "
    "ring exactly where Video1 has them in every frame. The ring is rigid and keeps exactly the "
    "size it has in Video1 the whole time: it never shrinks, stretches or bends. One hand only; "
    "the four pieces on the mat never move, double or change."
    + restage.LOCK.replace(", and show no people or hands", "")
)


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="build the composite")
    args = parser.parse_args()
    if args.command == "build":
        r = build()
        print(r["item"], "frames", r["frames"], "(%.1f s)" % (r["frames"] / restage.FPS),
              "cuts", r["cuts"])  # fmt: skip
        for m in r["moves"]:
            print(
                " ",
                m["ring"],
                "width",
                m["width"],
                "start",
                m["start"],
                "end",
                m["end"],
                "frames",
                m["frames"],
                "reach",
                m["reach_px"],
                "peak px/s",
                m["peak_speed_px_s"],
            )


if __name__ == "__main__":
    main()
