"""G-24/00003 re-staged as an exact composite: four tools dragged right by a photographed hand.

Abstract G-24 ("separate objects, no spin"): objects on the left, dashed outlines on the right,
each object moves horizontally to the right until it fits its outline, without turning. The
staging (owner-approved on the four sibling samples) is a dark workbench mat seen from directly
above, four small tools on the left and four yellow silhouettes of them on the right. In the best
Omni take (``attempts/a3``) the cream hammer was dragged through the place where the screwdriver
still lay and knocked it aside, and the screwdriver was dragged on its side and stood itself up
after the hand let go. Here nothing is left to Omni:

* each tool is the region where the sample's first and last photographs differ on the left (the
  tool in the first, bare mat in the last); its silhouette place is the region where they differ on
  the right;
* a tool is cut out of the FIRST photograph, with a soft edge and a small shadow, and slid by a
  pure horizontal shift (never turned, never resized; the cream hammer instead along one smooth
  curve that dips below the screwdriver lying on its silhouette); under its start place appears
  the LAST photograph's bare mat; on arrival it cross-fades over four frames into the LAST
  photograph's own pixels at that place (the tool lying on its silhouette);
* the order of the moves is fixed so that no tool's path ever passes over a tool still lying at
  its start (in a row the tool further right goes first);
* one photographed right hand and forearm (``assets/g24_hand.png``, the grey block it pressed on
  removed) comes up from the bottom edge, presses two fingertips on the middle of a tool (the
  cream hammer: 18 px right of it), drags it and hovers just below the place; its forearm always
  points at one fixed point below the bottom edge, so the arm swings.

Between two moves nothing moves for eight frames and the clip is cut there (``cuts`` in
``polish.json``): ``restage.polish`` sends each move to Omni as its own request and joins them.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g24_tools.py jobs --out F
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs F
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g24_tools.py build
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
ITEM = "G-24/00003"
EARLIER = restage.RUN.parent / "eval500-r12" / ITEM / "design"
FIRST, LAST = EARLIER / "natural_first.png", EARLIER / "natural_last.png"
ASSETS = restage.RUN / "assets"
HAND_PHOTO, HAND_CUT = ASSETS / "g24_hand_adult_a.png", ASSETS / "g24_hand.png"

# The order of the moves (and the rough boxes, x0 y0 x1 y1, that hold each tool at its start and
# at its silhouette place). A tool's straight path to the right never passes over a tool still
# lying at its start: in each row the tool further right goes first. The cream hammer's end lies
# beyond the screwdriver's, so a straight slide would cross the screwdriver wherever it lies:
# its drag ("dip") is one smooth curve that goes down far enough to pass below the screwdriver
# with a clear gap, across, and back up onto its own silhouette. Its fingertips rest 18 px right
# of its middle (on the head), so that the hand's thumb side stays clear of the screwdriver when
# the hammer comes up onto its silhouette.
TOOLS = [
    {"name": "wrench", "start": (515, 235, 590, 365), "end": (840, 235, 905, 365)},
    {"name": "purple hammer", "start": (340, 225, 480, 385), "end": (690, 225, 820, 372)},
    {"name": "screwdriver", "start": (515, 368, 568, 485), "end": (728, 373, 775, 485)},
    {
        "name": "cream hammer",
        "start": (405, 380, 485, 475),
        "end": (795, 382, 875, 475),
        "dip": True,
        "grip": (18.0, 0.0),
    },
]
STRONG, WEAK = 30.0, 14.0  # grey levels between the two photographs
HAND_WIDTH = 124  # px across the palm
HAND_TONE = 0.9  # the hand photograph is lit more brightly than the bench
SINK = np.array([640.0, 1220.0])  # the forearm points from the fingertips at this fixed point
BELOW = 820.0  # fingertips this far down: the hand is out of the picture
START_HOLD, END_HOLD = 10, 19  # frames
REST, LIFT, STILL, OUT, FADE = 3, 3, 8, 8, 4  # frames: resting, lift-off, hover, down, x-fade
ARRIVE_FADE = 14  # frames over which the whole picture settles onto the last photograph
SHADOW = 17  # px beyond a tool over which its shadow lies in its photograph
GAP = 16  # px of clear mat between a tool being dragged and any tool or silhouette it passes


# ---- the photographs of the hand
def jobs(out: Path) -> None:
    """Write the photograph jobs of the hand (three variants; the first one, ``a``, is used).

    A first, younger-looking hand (``g24_hand_a``..``c`` in the assets) was refused by Omni's
    input filter ("photorealistic children") on one part in all three draws, so the hand is a
    grown man's: hair, knuckles, veins.
    """
    base = (
        "A photograph on a perfectly flat, uniform, bright pure green (#00FF00) background, with "
        "flat even light and no shadows, taken from directly above: the right hand and bare "
        "forearm of a grown man in his forties, seen from directly above, reaching up from the "
        "bottom edge of the picture, palm down, index and middle fingertips pressed on a small "
        "plain grey block, the forearm running straight down out of the bottom of the picture. We "
        "look straight down on the back of the hand: a broad, strong adult hand with prominent "
        "knuckles, visible tendons and veins, fine dark hair on the hand and the forearm, "
        "slightly weathered skin and short clean nails. The hand is small in the picture, about "
        "a seventh of its height, and the forearm is very long, bare skin all the way. The block "
        "is a small plain matte grey rectangle about the width of two fingers, with no marks. "
        "Only the hand, the forearm and the one block; nothing else."
    )
    extra = [
        "",
        " The skin is tanned from outdoor work.",
        " The hand is broad and sinewy, the hair on the forearm dark and quite thick.",
    ]
    work = [
        {"out": str(ASSETS / f"g24_hand_adult_{k}.png"), "prompt": base + e, "aspect": "9:16"}
        for k, e in zip("abc", extra)
    ]
    out.write_text(json.dumps(work, indent=1))


def hand_sprite() -> dict:
    """The hand and forearm without the block, saved as ``assets/g24_hand.png`` (RGBA).

    Returns the cut-out scaled to ``HAND_WIDTH``, the point between the two fingertip pads (where
    it presses) and the direction of its forearm from there.
    """
    sheet = cv2.imread(str(HAND_PHOTO))
    whole = max(restage.cutouts(sheet, 50000), key=lambda c: c["alpha"].size)
    hsv = cv2.cvtColor(whole["bgr"], cv2.COLOR_BGR2HSV)
    skin = ((hsv[..., 1] > 45) & ((hsv[..., 0] < 28) | (hsv[..., 0] > 168))).astype(np.uint8)
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(skin, 8)
    skin = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.float32)
    rows = np.nonzero(skin.any(axis=1))[0]
    widest = skin[rows[0] : rows[0] + (rows[-1] - rows[0]) // 3].sum(axis=1).max()
    factor = HAND_WIDTH / float(widest)
    skin = cv2.erode(skin, np.ones((3, 3), np.uint8), iterations=2)  # off the green fringe
    alpha = cv2.GaussianBlur(skin, (0, 0), 1.6) * whole["alpha"]
    colour = whole["bgr"].astype(np.float32)
    colour[..., 1] = np.minimum(colour[..., 1], 0.88 * colour[..., 2])  # skin is never greener
    bgr = np.clip(colour * HAND_TONE, 0, 255).astype(np.uint8)
    cut = np.dstack([bgr, (alpha * 255).astype(np.uint8)])
    cv2.imwrite(str(HAND_CUT), cut)
    tip = rows[0]
    near = skin[tip : tip + 60]
    pad_y = tip + 60  # the pads lie a little below the very tips
    pad_x = float(np.nonzero(near.any(axis=0))[0].mean())
    base_x = float(np.nonzero(skin[rows[-1] - 100 : rows[-1]].any(axis=0))[0].mean())
    axis = np.array([base_x - pad_x, rows[-1] - pad_y], float)
    # the photographed forearm is shorter than the reach to the top row: lengthen it with the
    # mirrored lower part of itself (that part is below the picture's edge or nearly so)
    keep = alpha.shape[0] // 4
    tail = [bgr[-keep:][::-1], bgr[-keep:]]
    tail_alpha = [alpha[-keep:][::-1], alpha[-keep:]]
    bgr = np.concatenate([bgr, *(tail * 2)])
    alpha = np.concatenate([alpha, *(tail_alpha * 2)])
    size = (int(alpha.shape[1] * factor), int(alpha.shape[0] * factor))
    return {
        "bgr": cv2.resize(bgr, size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
        "pad": np.array([pad_x, pad_y]) * factor,
        "axis": float(np.arctan2(axis[1], axis[0])),
        "factor": factor,
    }


def hand_matrix(sprite: dict, at: np.ndarray) -> np.ndarray:
    """Affine matrix that puts the fingertip pads at ``at`` with the forearm aimed at ``SINK``."""
    toward = SINK - at
    turn = float(np.arctan2(toward[1], toward[0])) - sprite["axis"]
    c, s = np.cos(turn), np.sin(turn)
    rot = np.array([[c, -s], [s, c]])
    return np.hstack([rot, (at - rot @ sprite["pad"])[:, None]]).astype(np.float32)


def hand_alpha(sprite: dict, at: np.ndarray, shape: tuple) -> tuple[np.ndarray, np.ndarray]:
    """The hand's colour and alpha on a full frame with its pads at ``at``."""
    matrix = hand_matrix(sprite, at)
    size = (shape[1], shape[0])
    bgr = cv2.warpAffine(sprite["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(sprite["alpha"], matrix, size)
    return bgr, alpha


# ---- the tools
def hysteresis(
    diff: np.ndarray, box: tuple, strong: float = STRONG, weak: float = WEAK
) -> np.ndarray:
    """Pixels of one tool (the largest blob) inside ``box`` where the photographs differ."""
    x0, y0, x1, y1 = box
    window = diff[y0:y1, x0:x1]
    sure = cv2.morphologyEx((window > strong).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
    near = cv2.dilate(sure, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    mask = (((window > weak) & (near > 0)) | (sure > 0)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    mask = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    found, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, found, -1, 1, -1)
    full = np.zeros(diff.shape, np.uint8)
    full[y0:y1, x0:x1] = filled
    return full


def centroid(mask: np.ndarray) -> np.ndarray:
    """Centre of a binary mask (x, y)."""
    ys, xs = np.nonzero(mask)
    return np.array([xs.mean(), ys.mean()])


def shifted(mask: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """A binary mask moved by whole pixels."""
    matrix = np.float32([[1, 0, round(dx)], [0, 1, round(dy)]])
    return cv2.warpAffine(mask, matrix, (mask.shape[1], mask.shape[0]), flags=cv2.INTER_NEAREST)


def find_tools(first: np.ndarray, last: np.ndarray) -> list[dict]:
    """Every tool's masks, centres and shift, from the two photographs."""
    diff = np.abs(cv2.GaussianBlur(first, (0, 0), 1.0) - cv2.GaussianBlur(last, (0, 0), 1.0))
    diff = diff.max(axis=2)
    found = []
    for spec in TOOLS:
        start = hysteresis(diff, spec["start"])
        end = hysteresis(diff, spec["end"])
        best = None  # the whole-pixel shift at which the start mask best covers the end mask
        guess = centroid(end) - centroid(start)
        for dx in range(int(guess[0]) - 8, int(guess[0]) + 9):
            for dy in range(-8, 9):
                moved = shifted(start, dx, dy)
                score = (moved & end).sum() / max((moved | end).sum(), 1)
                if best is None or score > best[0]:
                    best = (score, dx, dy)
        score, dx, dy = best
        found.append(
            {
                "name": spec["name"],
                "start": start,
                "end": end,
                "dx": dx,
                "dy_photo": dy,
                "iou": round(float(score), 3),
                "c0": centroid(start),
            }
        )
    # a tool whose start and end places disagree in height by more than a few px goes straight
    # to the last photograph's place; otherwise it slides on a horizontal line
    for tool in found:
        tool["dy"] = tool["dy_photo"] if abs(tool["dy_photo"]) > 6 else 0
        tool["c1"] = tool["c0"] + (tool["dx"], tool["dy"])
    return found


def sprite_of(first: np.ndarray, mask: np.ndarray) -> dict:
    """A tool cut out of the first photograph with a soft edge."""
    ys, xs = np.nonzero(mask)
    pad = 9
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad + 1, mask.shape[1])
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad + 1, mask.shape[0])
    solid = cv2.dilate(mask[y0:y1, x0:x1], np.ones((3, 3), np.uint8)).astype(np.float32)
    return {
        "bgr": first[y0:y1, x0:x1].copy(),
        "alpha": cv2.GaussianBlur(solid, (0, 0), 1.3),
        "x": int(x0),
        "y": int(y0),
    }


def region(mask: np.ndarray, grow: int, blur: float) -> np.ndarray:
    """A mask grown by ``grow`` px with a soft edge (0-1 float)."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1))
    return cv2.GaussianBlur(cv2.dilate(mask, kernel).astype(np.float32), (0, 0), blur)


def bare_mat(first: np.ndarray, last: np.ndarray, places: np.ndarray) -> np.ndarray:
    """The last photograph in the first one's tone, near every place a tool lies in either.

    The two photographs are not lit alike near a tool (a lighter patch where it stood showed as
    a ghost of its shape): the difference between them is filled in from around each place,
    smoothly, and added to the last photograph's own pixels.
    """
    unknown = cv2.dilate(places, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (57, 57)))
    coded = np.clip(first - last + 128, 0, 255).astype(np.uint8)
    filled = cv2.inpaint(coded, unknown * 255, 9, cv2.INPAINT_TELEA).astype(np.float32) - 128
    filled = cv2.GaussianBlur(filled, (0, 0), 5)
    return np.where(unknown[..., None] > 0, last + filled, first)


def window(canvas: np.ndarray, sprite: dict, x: int, y: int) -> tuple:
    """Slices that cut a sprite at ``(x, y)`` out of a frame and the sprite part that lands."""
    h, w = sprite["alpha"].shape
    fx0, fy0 = max(x, 0), max(y, 0)
    fx1, fy1 = min(x + w, canvas.shape[1]), min(y + h, canvas.shape[0])
    if fx1 <= fx0 or fy1 <= fy0:
        return None
    return (slice(fy0, fy1), slice(fx0, fx1)), (slice(fy0 - y, fy1 - y), slice(fx0 - x, fx1 - x))


def draw_tool(canvas: np.ndarray, sprite: dict, x: int, y: int, solid: float) -> np.ndarray:
    """A tool at ``(x, y)`` with its small shadow."""
    margin = 24
    frame = {"alpha": np.pad(sprite["alpha"], margin)}
    spot = window(canvas, frame, x - margin, y - margin)
    if spot is None:
        return canvas
    into, source = spot
    shade = frame["alpha"] * solid
    matrix = np.float32([[1, 0, 4], [0, 1, 3.2]])
    moved = cv2.warpAffine(shade, matrix, shade.shape[::-1])
    soft = cv2.GaussianBlur(moved, (0, 0), 2.5) * 0.34
    canvas[into] = canvas[into] * (1 - soft[source][..., None])
    body = np.pad(sprite["bgr"], ((margin, margin), (margin, margin), (0, 0)), mode="edge")
    canvas[into] = restage.over(canvas[into], body[source], shade[source])
    return canvas


def boxes_overlap(a: tuple, b: tuple, grow: int = 0) -> bool:
    """Whether two ``(x0, y0, x1, y1)`` boxes overlap, the first grown by ``grow``."""
    return not (a[2] + grow <= b[0] or b[2] <= a[0] - grow or a[3] <= b[1] or b[3] <= a[1])


def mask_box(mask: np.ndarray) -> tuple[int, int, int, int]:
    """Tight ``(x0, y0, x1, y1)`` box of a binary mask."""
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


# ---- the route of a tool that has to go round another
def silhouettes(first: np.ndarray) -> np.ndarray:
    """The yellow printed silhouettes in the first photograph (binary mask)."""
    hsv = cv2.cvtColor(first.astype(np.uint8), cv2.COLOR_BGR2HSV)
    yellow = (hsv[..., 0] >= 18) & (hsv[..., 0] <= 38) & (hsv[..., 1] > 100) & (hsv[..., 2] > 130)
    return cv2.morphologyEx(yellow.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))


def bezier(points: np.ndarray, count: int) -> np.ndarray:
    """``count`` points along a cubic Bezier curve through four control points."""
    t = np.linspace(0.0, 1.0, count)[:, None]
    return (
        (1 - t) ** 3 * points[0]
        + 3 * (1 - t) ** 2 * t * points[1]
        + 3 * (1 - t) * t**2 * points[2]
        + t**3 * points[3]
    )


def clearance(dist: np.ndarray, edge: np.ndarray, path: np.ndarray) -> np.ndarray:
    """Per path point, the least distance from the tool's outline (at that point) to an obstacle."""
    at = np.rint(path[:, None, :] + edge[None, :, :]).astype(int)
    xs = np.clip(at[..., 0], 0, dist.shape[1] - 1)
    ys = np.clip(at[..., 1], 0, dist.shape[0] - 1)
    return dist[ys, xs].min(axis=1)


def dip_route(tool: dict, obstacle: np.ndarray) -> dict:
    """The least deep smooth curve from the tool's start to its end that clears ``obstacle``.

    One cubic Bezier curve (x never goes back) whose lowest point is as high as it can be while
    the tool's outline stays ``GAP`` px from every obstacle pixel all along it.
    """
    dist = cv2.distanceTransform((obstacle == 0).astype(np.uint8), cv2.DIST_L2, 5)
    found, _ = cv2.findContours(tool["start"], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    edge = max(found, key=len).reshape(-1, 2).astype(float) - tool["c0"]
    p0, p3 = tool["c0"], tool["c1"]
    best = None
    for reach in (60, 100, 140, 180, 220, 260):
        for lead in (10, 20, 30, 45, 60, 80, 100):
            for down1 in range(40, 261, 20):
                for down2 in range(40, 321, 20):
                    ctrl = np.array([p0, p0 + (reach, down1), p3 + (-lead, down2), p3])
                    if ctrl[1, 0] > ctrl[2, 0]:
                        continue
                    path = bezier(ctrl, 160)
                    if clearance(dist, edge, path).min() < GAP:
                        continue
                    depth = float(path[:, 1].max() - p0[1])
                    # the least deep, then the gentlest, curve
                    cost = (
                        depth + 0.02 * (down1 + down2) + 0.05 * (260 - reach) + 0.1 * (100 - lead)
                    )
                    if best is None or cost < best[0]:
                        best = (cost, ctrl, depth)
    if best is None:
        raise RuntimeError("no curve clears the obstacles")
    dense = bezier(best[1], 4000)
    along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))])
    return {"ctrl": best[1], "points": dense, "along": along, "length": float(along[-1]),
            "dist": dist, "edge": edge}  # fmt: skip


def route_gap(
    tool: dict, route: dict, pos: np.ndarray, grip: np.ndarray, sprite: dict, shape: tuple
) -> tuple:
    """Gap (px) from the tool as drawn at ``pos``, and from the hand on it, to the obstacles."""
    drawn = tool["c0"] + np.rint(pos - tool["c0"])
    own = float(clearance(route["dist"], route["edge"], drawn[None, :])[0])
    alpha = hand_alpha(sprite, pos + grip, shape)[1]
    return own, float(route["dist"][alpha > 0.2].min())


def on_route(route: dict, share: float) -> np.ndarray:
    """The point a ``share`` (0-1) of the way along the route's length."""
    s = share * route["length"]
    return np.array(
        [np.interp(s, route["along"], route["points"][:, 0]),
         np.interp(s, route["along"], route["points"][:, 1])]
    )  # fmt: skip


# ---- the clip
def build() -> dict:
    """Composite, end frames, report and polish request."""
    first = cv2.imread(str(FIRST)).astype(np.float32)
    last = cv2.imread(str(LAST)).astype(np.float32)
    shape = first.shape
    tools = find_tools(first, last)
    everything = np.zeros(shape[:2], np.uint8)
    for tool in tools:
        everything |= tool["start"] | tool["end"] | shifted(tool["start"], tool["dx"], tool["dy"])
    mat = bare_mat(first, last, everything)
    for k, tool in enumerate(tools):
        others = np.zeros(shape[:2], np.uint8)
        for j, other in enumerate(tools):
            if j != k:
                others |= other["start"] | other["end"]
        shut = 1 - cv2.dilate(others, np.ones((3, 3), np.uint8)).astype(np.float32)
        tool["sprite"] = sprite_of(first, tool["start"])
        # under the start place: bare mat (out to where it cast its shadow)
        tool["gone"] = region(tool["start"], SHADOW, 4.0) * shut
        # at the end place: the last photograph's pixels (the tool on its silhouette)
        landed = tool["end"] | shifted(tool["start"], tool["dx"], tool["dy"])
        tool["landed"] = region(landed, SHADOW, 4.0) * shut
        tool["box_start"], tool["box_end"] = mask_box(tool["start"]), mask_box(tool["end"])
    sprite = hand_sprite()
    printed = silhouettes(first)
    for k, tool in enumerate(tools):
        if not TOOLS[k].get("dip"):
            continue
        obstacle = np.zeros(shape[:2], np.uint8)
        for j, other in enumerate(tools):
            if j != k:  # a tool already moved lies at its end place, one not yet moved at its start
                obstacle |= other["end"] if j < k else other["start"]
        x0, y0, x1, y1 = TOOLS[k]["end"]  # every printed silhouette but its own
        own = np.zeros(shape[:2], np.uint8)
        own[y0:y1, x0:x1] = 1
        obstacle |= printed * (1 - cv2.dilate(own, np.ones((13, 13), np.uint8)))
        tool["route"] = dip_route(tool, obstacle)

    frames: list[np.ndarray] = []
    centres: list[list[list[int]]] = []
    states: list[list[str]] = []
    covers: list[list[float]] = []
    hands: list[list[int] | None] = []
    cuts: list[int] = []
    moves: list[dict] = []
    gone = [0.0] * len(tools)  # 0 at its start place ... 1 gone from it
    landed = [0.0] * len(tools)  # 0 not arrived ... 1 the last photograph's pixels

    def shoot(at: np.ndarray | None, carry: tuple | None = None, count: int = 1) -> None:
        """One frame (made ``count`` times): hand pads at ``at``, ``carry`` = (tool, centre)."""
        canvas = first.copy()
        for k, tool in enumerate(tools):
            if gone[k]:
                canvas = (
                    canvas * (1 - (tool["gone"] * gone[k])[..., None])
                    + mat * ((tool["gone"] * gone[k])[..., None])
                )
            if landed[k]:
                wt = (tool["landed"] * landed[k])[..., None]
                canvas = canvas * (1 - wt) + mat * wt
        if carry is not None:
            k, pos = carry
            tool = tools[k]
            moving = (pos[0] - tool["c0"][0], pos[1] - tool["c0"][1])
            canvas = draw_tool(
                canvas,
                tool["sprite"],
                tool["sprite"]["x"] + round(moving[0]),
                tool["sprite"]["y"] + round(moving[1]),
                1 - landed[k],
            )
        under = np.zeros(shape[:2], np.float32)
        if at is not None:
            bgr, alpha = hand_alpha(sprite, at, shape)
            canvas = restage.shadow(canvas, alpha, (9, 7), 7.0, 0.30)
            canvas = restage.over(canvas, bgr, alpha)
            under = alpha
        if carry is not None:
            body = np.zeros(shape[:2], np.float32)
            tool = tools[carry[0]]
            moving = (carry[1][0] - tool["c0"][0], carry[1][1] - tool["c0"][1])
            sp = tool["sprite"]
            spot = window(body, sp, sp["x"] + round(moving[0]), sp["y"] + round(moving[1]))
            if spot:
                body[spot[0]] = sp["alpha"][spot[1]]
            under = np.maximum(under, body)
        frame = np.clip(canvas + 0.5, 0, 255).astype(np.uint8)
        share = []
        for k, tool in enumerate(tools):
            for key in ("box_start", "box_end"):
                x0, y0, x1, y1 = tool[key]
                share.append(round(float((under[y0:y1, x0:x1] > 0.2).mean()), 2))
        here = []
        for k, tool in enumerate(tools):
            if carry is not None and carry[0] == k:
                here.append([round(float(carry[1][0])), round(float(carry[1][1]))])
            else:
                c = tool["c1"] if landed[k] else tool["c0"]
                here.append([round(float(c[0])), round(float(c[1]))])
        label = []
        for k in range(len(tools)):
            if carry is not None and carry[0] == k and landed[k] < 1:
                label.append("arriving" if landed[k] > 0 else "moving")
            elif landed[k] >= 1:
                label.append("end")
            else:
                label.append("start")
        for _ in range(count):
            frames.append(frame)
            centres.append(here)
            states.append(label)
            covers.append(share)
            hands.append(None if at is None else [round(float(at[0])), round(float(at[1]))])

    def travel(a: np.ndarray, b: np.ndarray, count: int) -> None:
        """The hand glides from ``a`` to ``b`` over ``count`` frames (smooth start and stop)."""
        for u in restage.ease(np.arange(1, count + 1) / count):
            shoot(a + (b - a) * u)

    outside = lambda x: np.array([float(x), BELOW])  # noqa: E731
    shoot(None, None, START_HOLD)
    here = None
    for k, tool in enumerate(tools):
        press = tool["c0"].copy()
        arrive = tool["c1"].copy()
        grip = np.array(TOOLS[k].get("grip", (0.0, 0.0)))  # where the pads rest on the tool
        began = len(frames)
        a = outside(press[0] + grip[0]) if here is None else here
        count = int(np.clip(np.linalg.norm(press + grip - a) / 30, 7, 13))
        travel(a, press + grip, count)
        shoot(press + grip, None, REST)
        route = tool.get("route")
        length = route["length"] if route else float(np.linalg.norm(arrive - press))
        drag = int(np.clip(round(length / 22), 14, 28))
        grab = len(frames)
        gaps = []
        for u in 0.4 * np.arange(1, drag + 1) / drag + 0.6 * restage.ease(
            np.arange(1, drag + 1) / drag
        ):
            gone[k] = 1.0
            pos = on_route(route, u) if route else press + (arrive - press) * u
            if route:
                gaps.append(route_gap(tool, route, pos, grip, sprite, shape))
            shoot(pos + grip, (k, pos))
        # the hand lifts off and hovers just below the place; the tool settles onto its silhouette
        hover = hover_spot(tools, k, landed, sprite, shape)
        for step, u in enumerate(restage.ease(np.arange(1, LIFT + 2) / (LIFT + 2)), start=1):
            landed[k] = min(1.0, step / FADE)
            pos = arrive + grip + (hover - arrive - grip) * u
            if route:
                gaps.append(route_gap(tool, route, arrive, pos - arrive, sprite, shape))
            shoot(pos, (k, arrive))
        if route:
            tool["route_report"] = {
                "control_points": [[round(float(v), 1) for v in c] for c in route["ctrl"]],
                "length_px": round(route["length"], 1),
                "drag_frames": drag,
                "fingertip_offset_px": [float(v) for v in grip],
                "lowest_centre": [
                    round(float(v)) for v in route["points"][np.argmax(route["points"][:, 1])]
                ],
                "lowest_bottom_edge_y": round(
                    float(route["points"][:, 1].max() + route["edge"][:, 1].max())
                ),
                "smallest_gap_tool_px": round(min(g[0] for g in gaps), 1),
                "smallest_gap_hand_px": round(min(g[1] for g in gaps), 1),
                "smallest_gap_frame": grab + int(np.argmin([min(g) for g in gaps])),
            }
        landed[k] = 1.0
        if k < len(tools) - 1:
            cuts.append(len(frames) + STILL // 2)
        shoot(hover, None, STILL)
        moves.append(
            {
                "tool": tool["name"],
                "approach_from": began,
                "rest": [began + count, grab],
                "drag": [grab, grab + drag],
                "settled": len(frames) - STILL,
                "hover": [round(float(hover[0])), round(float(hover[1]))],
            }
        )
        here = hover
    travel(here, outside(here[0]), OUT)
    shoot(None, None, END_HOLD)
    # the whole picture settles onto the last photograph in the closing still frames
    total = len(frames)
    for index in range(total - ARRIVE_FADE, total):
        m = float(restage.ease((index - (total - ARRIVE_FADE) + 1) / ARRIVE_FADE))
        frames[index] = np.clip(frames[index] * (1 - m) + last * m + 0.5, 0, 255).astype(np.uint8)
    frames[0] = cv2.imread(str(FIRST))
    frames[-1] = cv2.imread(str(LAST))

    seconds = len(frames) / restage.FPS
    restage.write_design(
        ITEM,
        frames,
        {
            "prompt": PROMPT,
            "references": ["first.png"],
            "duration_s": round(seconds, 3),
            "cuts": cuts,
        },
    )
    report = {
        "item": ITEM,
        "frames": len(frames),
        "fps": restage.FPS,
        "cuts": cuts,
        "hand_px": HAND_WIDTH,
        "order": [t["name"] for t in tools],
        "tools": [
            {
                "name": t["name"],
                "box_start": list(t["box_start"]),
                "box_end": list(t["box_end"]),
                "start_centre": [round(float(v), 1) for v in t["c0"]],
                "end_centre": [round(float(v), 1) for v in t["c1"]],
                "dx": int(t["dx"]),
                "dy_used": int(t["dy"]),
                "dy_between_photographs": int(t["dy_photo"]),
                "mask_overlap_iou": t["iou"],
                "route": t.get("route_report"),
            }
            for t in tools
        ],
        "moves": moves,
        "centres": centres,
        "states": states,
        "covered": covers,
        "covered_order": [f"{t['name']}:{w}" for t in tools for w in ("start", "end")],
        "hand": hands,
    }
    folder = restage.item_dir(ITEM) / "design"
    (folder / "composite.json").write_text(json.dumps(report))
    np.savez_compressed(
        folder / "g24_masks.npz",
        **{f"{k}_{w}": t[w] for k, t in enumerate(tools) for w in ("start", "end")},
    )
    return report


def hover_spot(
    tools: list[dict], k: int, landed: list[float], sprite: dict, shape: tuple
) -> np.ndarray:
    """Where the hand waits after tool ``k`` arrived: just below the place, clear of every tool."""
    x0, y0, x1, y1 = tools[k]["box_end"]
    boxes = []
    for j, tool in enumerate(tools):
        boxes.append(tool["box_end"] if (landed[j] > 0 or j == k) else tool["box_start"])
    best = None
    for down in range(46, 260, 12):
        for sideways in (0, 30, -30, 60, -60, 90, -90, 120, -120, 160, -160):
            at = np.array([(x0 + x1) / 2 + sideways, y1 + down], float)
            if not 70 < at[0] < shape[1] - 70:
                continue
            alpha = hand_alpha(sprite, at, shape)[1]
            if any((alpha[b[1] - 6 : b[3] + 6, b[0] - 6 : b[2] + 6] > 0.1).any() for b in boxes):
                continue
            cost = down + 0.6 * abs(sideways)
            if best is None or cost < best[0]:
                best = (cost, at)
    return best[1] if best else np.array([(x0 + x1) / 2, y1 + 120.0])


PROMPT = (
    "Make Video1 look like real camera footage, looking straight down, of the workbench mat in "
    "Image1: one hand reaches in from the bottom edge and, with two fingertips pressed on it, "
    "slides one small tool onto its yellow silhouette, along exactly the path Video1 shows. "
    "Image1 is the first frame. Keep the hand and every tool exactly where Video1 has them in "
    "every frame. A tool moves only while the fingertips are on it, along that path, and it "
    "never turns, tilts, grows or changes; the other tools stay perfectly still. One hand only; "
    "no tool appears, vanishes or is duplicated."
    + restage.LOCK.replace(", and show no people or hands", "")
)


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("jobs", help="write the photograph jobs of the hand")
    make.add_argument("--out", type=Path, required=True)
    commands.add_parser("build", help="build the composite")
    args = parser.parse_args()
    if args.command == "jobs":
        jobs(args.out)
        return
    r = build()
    print(
        r["item"],
        "order",
        r["order"],
        "frames",
        r["frames"],
        "(%.1f s)" % (r["frames"] / restage.FPS),
        "cuts",
        r["cuts"],
    )
    for t in r["tools"]:
        print(
            " ",
            t["name"],
            "dx",
            t["dx"],
            "dy photos",
            t["dy_between_photographs"],
            "iou",
            t["mask_overlap_iou"],
            "start",
            t["start_centre"],
            "end",
            t["end_centre"],
        )


if __name__ == "__main__":
    main()
