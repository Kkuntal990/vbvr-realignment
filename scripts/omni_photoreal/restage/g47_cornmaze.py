"""G-47 re-staged: a farm utility vehicle drives a real corn maze, collects two things, parks.

The abstract maze (an 11x11 grid inside a black ring: black walls, white corridors, a green
agent, two coloured diamond keys and a red hollow-square door) is read from each first frame, and
the agent's route, cell by cell, from the abstract clip (the green disc, tracked frame by frame).
The grid becomes the middle 680x680 px of a 1280x720 drone photograph straight down on a
cornfield: the walls are maize, the corridors trodden earth and straw, the edges wobbled like a
mower's, the corners rounded, single leaves hanging over, the maize's shadow lying on the path.
The picture is built from two photographs (maize with a farm track, hedge, gateway or pumpkin
patch at its sides; a trodden path) so that the layout is exact, then settled by one image-model
edit that is accepted only if every cell still reads as it did (else the built picture stays).
On it: the two things to collect (photographed farm things, one per key cell), a red tarpaulin on
the door cell, and a photographed side-by-side utility vehicle that is parked on the start cell,
drives cell centre to cell centre along the abstract route, stops 0.5 s over each thing (which is
gone when it drives on, a smaller copy riding in the cargo bed), pauses a moment at a junction
where a leg would make a part longer than Omni takes, turns round on the spot where the route
doubles back, and stops on the tarpaulin. Writes the layout, the scenes, the composite, its end
frames, the route report (``design/composite.json``) and the polish request of each sample.

Run from the worktree root (samples ``00000`` ... ``00004``; none given: all five):

    export PYTHONPATH=src
    B=scripts/omni_photoreal/restage/g47_cornmaze.py
    .venv/bin/python $B jobs assets A.json         # things, vehicles, the path photograph
    .venv/bin/python $B jobs plates P.json         # the five maize photographs with their sides
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs A.json
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs P.json
    .venv/bin/python $B build --scene              # built.png: the maze built from photographs
    .venv/bin/python $B jobs settle S.json         # the image-model edit of each built picture
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs S.json
    .venv/bin/python $B build                      # scene.png, composite, report, polish.json
"""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

BENCH = (
    Path(__file__).resolve().parents[3]
    / "outputs/bench500/vbvr-bench/Out-of-Domain_50/G-47_multiple_keys_for_one_door_data-generator"
)
FAMILY = "G-47"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
CELLS = 11  # corridors and walls inside the black ring of the abstract frame
RING = 1  # cells of that ring (the abstract frame is 13 cells across)
ABSTRACT = 1024.0 / (CELLS + 2 * RING)  # px per cell of the abstract frames
SIDE = 680.0  # the maze is a square this many px across, in the middle of the picture
CELL = SIDE / CELLS
LEFT = (restage.SIZE[0] - SIDE) / 2
TOP = (restage.SIZE[1] - SIDE) / 2

# Seconds and px. The vehicle starts parked, drives at ``SPEED`` px/s (eased in from each stop and
# out to it; ``CORNER_SPEED`` of it in a corner, which makes a corner about a third of a second).
START_HOLD_S, END_HOLD_S = 0.4, 0.8
STOP_S, TURN_S, PAUSE_S = 0.5, 0.6, 0.5  # at a thing; turning round; at a junction (a cut)
SPEED = 240.0
CORNER_SPEED = 0.62
RAMP_PX = 0.55 * CELL  # distance in which the speed rises from rest to its full value
FILLET = 0.5  # corner radius in cells
PART_MAX_S = 8.8  # no part between two cuts may be longer (Omni takes 10 s at most)
VEHICLE_LENGTH = 0.78  # in cells
VEHICLE_WIDTH = 0.44  # the most, in cells (the photographed vehicle is no wider)
THING = 0.6  # a thing to collect, across, in cells
TARP = 0.8  # the red tarpaulin, in cells
LOOK = 6.0  # px either side of the vehicle along the route that give its heading
CARGO = 0.34  # a collected thing riding in the bed, as a share of its size on the ground

# The two things: the abstract keys' colours as real farm things (file, ground of the photograph).
THINGS = {
    "cyan": ("g47_thing_drum", "green", "a turquoise water drum"),
    "orange": ("g47_thing_pumpkins", "blue", "a crate of orange pumpkins"),
    "magenta": ("g47_thing_flowers_b", "blue", "a pink bucket of cut flowers"),
    "blue": ("g47_thing_barrel_b", "green", "a blue plastic barrel"),
}
THING_WHAT = {  # what the image model is asked for (seen from directly above: only the tops)
    "g47_thing_drum": "one round turquoise plastic water drum with a lid",
    "g47_thing_pumpkins": "one open wooden crate full of bright orange pumpkins",
    "g47_thing_flowers_b": "one large round pink plastic bucket filled to the brim with cut pink, "
    "white and yellow flowers: from directly above you see only the bucket's round rim, a perfect "
    "circle, with the flower heads and a few leaves filling it",
    "g47_thing_barrel_b": "one blue plastic 200-litre drum standing upright: from directly above "
    "you see only its round lid, a perfect circle with a ridged rim and two small bungs",
}
THING_PROMPT = (
    "A product photograph looking straight down from directly above (a perfect top view, the "
    "camera pointing exactly at the ground, no side of the object visible) at {what}. It sits "
    "alone in the centre of the picture, entirely inside it, on a perfectly flat, uniform, "
    "bright pure {ground} ({hex}) background with flat even light and no shadows. The background "
    "colour appears nowhere on the thing. Nothing else in the picture, no text."
)
VEHICLE = "g47_utv_orange"  # the one chosen after looking at three photographs
VEHICLE_PROMPT = (
    "A product photograph looking straight down from directly above (a perfect top view, the "
    "camera pointing exactly at the ground, no side of the vehicle visible) at one small real "
    "farm utility vehicle: {colour} work UTV in the style of a John Deere Gator or Kubota RTV, "
    "with a hard roof over its two-seat cab and a rectangular plastic cargo box at the back. It "
    "is seen entirely from above, so only its roof, bonnet, cargo box and the tops of its black "
    "tyres show; the roof hides the driver, so no person is visible. The vehicle points to the "
    "right, its bonnet at the right and its cargo box at the left, and it is entirely inside the "
    "picture. It sits alone in the centre on a perfectly flat, uniform, bright pure blue "
    "(#0000FF) background with flat even light and no shadows and no reflections. Nothing else "
    "in the picture."
)
PATH_PROMPT = (
    "A real photograph looking straight down (the camera pointing exactly at the ground) at the "
    "surface of a trodden farm path in a cornfield: the whole wide picture is bare tan and "
    "light-brown packed earth with scattered straw, a few dry maize leaves, small clods, a little "
    "dust and faint wheel ruts. No maize plants standing, no edges, no grass verge, no objects, "
    "no people, no shadows of anything standing. Even daylight, sharp natural colour, high "
    "resolution, no text."
)
SIDES = {  # what stands at the left and right of the cornfield (the outer fifth of the picture)
    "00000": (
        "a pale dirt farm track running from the top to the bottom of the picture",
        "a tall green hedge with a few small trees",
    ),
    "00001": (
        "a tall green hedge with a few small trees",
        "an open farm gateway: a gravel track entering from the right edge, with two "
        "wooden gateposts",
    ),
    "00002": (
        "a pumpkin patch: bare brown soil with many round orange pumpkins and vines",
        "a pale dirt farm track running from the top to the bottom of the picture",
    ),
    "00003": (
        "a tall green hedge with a few small trees",
        "a pumpkin patch: bare brown soil with many round orange pumpkins and vines",
    ),
    "00004": (
        "a gravel farm track running from the top to the bottom of the picture, with a "
        "wooden fence",
        "a pumpkin patch: bare brown soil with many round orange pumpkins and vines",
    ),
}
PLATE_PROMPT = (
    "A real drone photograph looking STRAIGHT DOWN (a perfect top view, the camera pointing "
    "exactly at the ground, no horizon, no perspective) at a large cornfield in late summer. Wide "
    "16:9 picture. From 20 percent to 80 percent of the picture's width, over its whole height, "
    "the field is one continuous stand of dense tall maize with full ground cover: you see the "
    "tops of the plants, long green leaves and tassels, and no bare ground, no paths, no gaps, no "
    "rows of soil, no machines and no people anywhere in it. In the outer fifth on the left of "
    "the picture: {left}. In the outer fifth on the right: {right}. Sun high, sharp natural "
    "colour, high resolution, no text."
)
SETTLE_PROMPT = (
    "Make this one real aerial drone photograph of a corn maze on a farm: real maize plants with "
    "depth and leaf detail, real trodden paths with wheel marks and straw; keep every path exactly "
    "where it is and exactly as wide; add no path, close no path, add no objects."
)
SETTLED = ("built_settled.png", "built_settled2.png", "built_settled3.png")


def design_dir(item: str) -> Path:
    """The design folder of an item."""
    return restage.item_dir(item) / "design"


def asset(name: str) -> Path:
    """A shared asset of the run (the photographed things, vehicles and path)."""
    return restage.RUN / "assets" / f"{name}.png"


# ---- jobs
def jobs(stage: str, path: Path) -> None:
    """Write the photograph jobs of one stage: ``assets``, ``plates``, ``settle``, ``settle2``..."""
    todo: list[dict] = []
    if stage == "assets":
        for name, ground, _ in THINGS.values():
            hexcode = "#00FF00" if ground == "green" else "#0000FF"
            todo.append({"out": str(asset(name)), "aspect": "1:1", "prompt": THING_PROMPT.format(
                what=THING_WHAT[name], ground=ground, hex=hexcode)})  # fmt: skip
        todo.append({"out": str(asset(VEHICLE)), "aspect": "1:1",
                     "prompt": VEHICLE_PROMPT.format(colour="an orange and black")})  # fmt: skip
        for k in range(2):
            todo.append({"out": str(asset(f"g47_path_{k}")), "aspect": "16:9",
                         "size": list(restage.SIZE), "prompt": PATH_PROMPT})  # fmt: skip
    elif stage == "plates":
        for sample in SAMPLES:
            left, right = SIDES[sample]
            todo.append({"out": str(design_dir(f"{FAMILY}/{sample}") / "plate.png"),
                         "aspect": "16:9", "size": list(restage.SIZE),
                         "prompt": PLATE_PROMPT.format(left=left, right=right)})  # fmt: skip
    else:  # settle, settle2, settle3: the n-th try, only for samples no earlier try was accepted
        number = int(stage[6:] or 1)
        for sample in SAMPLES:
            folder = design_dir(f"{FAMILY}/{sample}")
            saved = folder / "scene.json"
            if number > 1 and (
                not saved.exists() or json.loads(saved.read_text())["report"]["scene"] == "settled"
            ):
                continue
            todo.append({"out": str(folder / SETTLED[number - 1]),
                         "sources": [str(folder / "built.png")], "aspect": "16:9",
                         "size": list(restage.SIZE), "prompt": SETTLE_PROMPT})  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- reading the abstract task
def cell_at(x: float, y: float) -> tuple[int, int]:
    """Grid cell (row, col) of a point of an abstract frame (the ring is not counted)."""
    return int(y // ABSTRACT) - RING, int(x // ABSTRACT) - RING


def read(sample: str) -> dict:
    """Walls, agent, keys (colour, cell), door and the clip's route (row, col) of one sample."""
    folder = BENCH / sample
    frame = cv2.imread(str(folder / "first_frame.png"))
    walls = np.zeros((CELLS, CELLS), bool)
    for r in range(CELLS):
        for c in range(CELLS):
            y0, y1, x0, x1 = (
                int((k + f) * ABSTRACT)
                for k, f in ((r + RING, 0.3), (r + RING, 0.7), (c + RING, 0.3), (c + RING, 0.7))
            )
            walls[r, c] = frame[y0:y1, x0:x1].max(axis=2).mean() < 80
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue, strong = hsv[..., 0], (hsv[..., 1] > 150) & (hsv[..., 2] > 120)
    paints = {
        "cyan": strong & (hue > 85) & (hue < 100),
        "blue": strong & (hue > 110) & (hue < 130),
        "magenta": strong & (hue > 135) & (hue < 165),
        "orange": strong & (hue > 8) & (hue < 25) & (hsv[..., 1] > 200),
    }
    keys: dict[str, tuple[int, int]] = {}
    for name, mask in paints.items():
        count, _, stats, centres = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
        for k in range(1, count):
            if stats[k, cv2.CC_STAT_AREA] > 600:  # a filled diamond
                keys[name] = cell_at(*centres[k])
    red = strong & ((hue < 6) | (hue > 172))
    count, _, stats, centres = cv2.connectedComponentsWithStats(red.astype(np.uint8), 8)
    doors = [cell_at(*centres[k]) for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 300]
    route = clip_cells(sample)
    order = sorted(keys, key=lambda n: route.index(keys[n]))  # the order the clip collects them
    problems = []
    if len(keys) != 2 or len(doors) != 1:
        problems.append(f"{len(keys)} keys and {len(doors)} doors read")
    if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1 for a, b in zip(route, route[1:])):
        problems.append("a step of the clip is not one cell")
    if any(walls[c] for c in route):
        problems.append("the clip's route enters a wall")
    if doors and route[-1] != doors[0]:
        problems.append("the clip does not end on the door")
    return {"walls": walls, "agent": route[0], "keys": [(n, keys[n]) for n in order],
            "door": doors[0] if doors else None, "route": route, "problems": problems}  # fmt: skip


def clip_cells(sample: str) -> list[tuple[int, int]]:
    """The cells the abstract clip's green disc visits, in order (tracked frame by frame)."""
    capture = cv2.VideoCapture(str(BENCH / sample / "ground_truth.mp4"))
    cells: list[tuple[int, int]] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = (hsv[..., 1] > 150) & (hsv[..., 2] > 120) & (hsv[..., 0] > 45) & (hsv[..., 0] < 80)
        ys, xs = np.nonzero(mask)
        if len(xs) > 300:
            cell = cell_at(xs.mean(), ys.mean())
            if not cells or cells[-1] != cell:
                cells.append(cell)
    return cells


def shortest(walls: np.ndarray, start: tuple, goal: tuple) -> int:
    """Length (moves) of the shortest corridor route from ``start`` to ``goal``."""
    seen = {start: 0}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        if here == goal:
            return seen[here]
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            there = (here[0] + dr, here[1] + dc)
            if 0 <= there[0] < CELLS and 0 <= there[1] < CELLS and not walls[there]:
                if there not in seen:
                    seen[there] = seen[here] + 1
                    queue.append(there)
    return -1


def centre_of(cell: tuple[int, int]) -> np.ndarray:
    """Pixel centre (x, y) of a grid cell (row, col) in the 1280x720 frame."""
    return np.array([LEFT + (cell[1] + 0.5) * CELL, TOP + (cell[0] + 0.5) * CELL])


# ---- the picture built from photographs
SS = 2  # the corridor mask is made at this many times the frame's size, then area-averaged
# The way the sun's shadows fall (unit vector, image axes) and the length of the maize's shadow on
# the path in px (maize stands about 2.5 m tall; a path cell is about 3 m, 62 px).
SUN = {
    "00000": ((0.60, 0.80), 14.0),
    "00001": ((-0.55, 0.83), 16.0),
    "00002": ((0.80, 0.60), 12.0),
    "00003": ((-0.70, 0.71), 15.0),
    "00004": ((0.35, 0.94), 18.0),
}
WOBBLE_PX = 3.0  # the most a path edge is moved by the mower's wobble (a cell is 62 px)


def smooth_noise(shape: tuple, sigma: float, seed: int) -> np.ndarray:
    """Gaussian-smoothed white noise of unit standard deviation."""
    rng = np.random.default_rng(seed)
    noise = cv2.GaussianBlur(rng.standard_normal(shape).astype(np.float32), (0, 0), sigma)
    return noise / (float(noise.std()) + 1e-6)


def cell_box(cell: tuple[int, int]) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) in frame px of a grid cell."""
    return (LEFT + cell[1] * CELL, TOP + cell[0] * CELL,
            LEFT + (cell[1] + 1) * CELL, TOP + (cell[0] + 1) * CELL)  # fmt: skip


def corridor_alpha(walls: np.ndarray, seed: int) -> np.ndarray:
    """0-1 coverage (frame size) of the path: the corridor cells, cut like a mower cut them.

    The cells are joined, their corners rounded (a blur and a threshold), and the edge is moved by
    smooth noise (a slow swell, a faster one and a fine ragged one) by at most ``WOBBLE_PX``, so a
    corridor keeps at least 90% of its cell's width. Drawn at ``SS`` times the size.
    """
    height, width = restage.SIZE[1] * SS, restage.SIZE[0] * SS
    mask = np.zeros((height, width), np.float32)
    for r in range(CELLS):
        for c in range(CELLS):
            if not walls[r, c]:
                x0, y0, x1, y1 = (int(round(v * SS)) for v in cell_box((r, c)))
                mask[y0:y1, x0:x1] = 1.0
    inside = cv2.GaussianBlur(mask, (0, 0), 9 * SS) > 0.5
    signed = cv2.distanceTransform(inside.astype(np.uint8), cv2.DIST_L2, 5) - cv2.distanceTransform(
        (~inside).astype(np.uint8), cv2.DIST_L2, 5
    )
    wobble = (2.1 * smooth_noise((height, width), 15 * SS, seed)
              + 0.9 * smooth_noise((height, width), 4 * SS, seed + 1)
              + 0.45 * smooth_noise((height, width), 1.2 * SS, seed + 2))  # fmt: skip
    signed = signed / SS + np.clip(wobble, -WOBBLE_PX, WOBBLE_PX)
    fine = np.clip(0.5 + signed * SS / 1.4, 0.0, 1.0).astype(np.float32)
    return cv2.resize(fine, restage.SIZE, interpolation=cv2.INTER_AREA)


def leaf_polygon(base: np.ndarray, direction: float, length: float, width: float,
                 bend: float) -> np.ndarray:  # fmt: skip
    """A maize leaf seen from above: a tapered lens from ``base`` along ``direction`` (radians)."""
    u = np.linspace(0.0, 1.0, 9)
    turn = direction + bend * u**1.5
    steps = np.stack([np.cos(turn), np.sin(turn)], axis=1) * (length / 8)
    centre = base + np.vstack([[0.0, 0.0], np.cumsum(steps[:-1] * 1.0, axis=0)])
    side = np.stack([-np.sin(turn), np.cos(turn)], axis=1)
    half = (width / 2) * np.sin(np.pi * np.clip(u * 0.92 + 0.04, 0, 1)) ** 0.7
    return np.vstack([centre + side * half[:, None], (centre - side * half[:, None])[::-1]])


def add_leaves(picture: np.ndarray, alpha: np.ndarray, maize: np.ndarray, sun: tuple, seed: int
               ) -> np.ndarray:  # fmt: skip
    """Single leaves and small tufts of stalks hanging over the path edge, with their shadows."""
    rng = np.random.default_rng(seed)
    binary = (alpha > 0.5).astype(np.uint8)
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    smooth = cv2.GaussianBlur(alpha, (0, 0), 3.0)
    gy, gx = np.gradient(smooth)  # points into the path
    leaves: list[tuple[np.ndarray, tuple]] = []
    for contour in contours:
        points = contour[:, 0, :].astype(np.float64)
        if len(points) < 60 or not (LEFT - 4 <= points[:, 0].min() <= LEFT + SIDE):
            continue
        spot = 0
        while spot < len(points):
            spot += int(rng.integers(12, 34))
            if spot >= len(points):
                break
            x, y = points[spot]
            if not (LEFT - 6 < x < LEFT + SIDE + 6 and TOP - 6 < y < TOP + SIDE + 6):
                continue
            normal = np.array([gx[int(y), int(x)], gy[int(y), int(x)]])
            if np.linalg.norm(normal) < 1e-4:
                continue
            normal /= np.linalg.norm(normal)
            tuft = rng.random() < 0.12
            count = int(rng.integers(4, 7)) if tuft else int(rng.integers(1, 3))
            # a tuft stands 1 to 3 px out of the edge; a single leaf grows from the maize edge
            root = points[spot] + normal * (rng.uniform(1.0, 3.0) if tuft else -1.5)
            for k in range(count):
                spread = (rng.uniform(-1.1, 1.1) if tuft else rng.uniform(-0.6, 0.6)) * (
                    1.0 if tuft else 0.8
                )
                direction = np.arctan2(normal[1], normal[0]) + spread
                length = rng.uniform(5.0, 8.0) if not tuft else rng.uniform(4.5, 8.0)
                bgr = maize[int(y), int(x)].astype(np.float64) * rng.uniform(1.0, 1.3)
                bgr = np.clip(bgr + np.array([2.0, 12.0, 0.0]) * rng.uniform(0, 1), 0, 255)
                polygon = leaf_polygon(root, direction, length, rng.uniform(1.2, 1.9),
                                       rng.uniform(-0.5, 0.5))  # fmt: skip
                leaves.append((polygon, tuple(float(v) for v in bgr)))
    shade = np.zeros(alpha.shape, np.float32)
    offset = np.array(sun) * 2.6
    for polygon, _ in leaves:
        cv2.fillConvexPoly(shade, np.round((polygon + offset) * 16).astype(np.int32), 1.0,
                           cv2.LINE_AA, shift=4)  # fmt: skip
    shade = cv2.GaussianBlur(shade, (0, 0), 1.1)
    out = picture.astype(np.float32) * (1 - 0.34 * shade[..., None] * alpha[..., None])
    layer = np.zeros(alpha.shape + (3,), np.float32)
    cover = np.zeros(alpha.shape, np.float32)
    for polygon, bgr in leaves:
        stamp = np.zeros(alpha.shape, np.float32)
        cv2.fillConvexPoly(stamp, np.round(polygon * 16).astype(np.int32), 1.0, cv2.LINE_AA,
                           shift=4)  # fmt: skip
        mid = polygon[:9].mean(axis=0) * 0 + (polygon[:9] + polygon[9:][::-1]).mean(axis=0) / 2
        rib = np.zeros(alpha.shape, np.float32)
        cv2.polylines(rib, [np.round(mid * 16).astype(np.int32)], False, 1.0, 1, cv2.LINE_AA,
                      shift=4)  # fmt: skip
        paint = np.array(bgr, np.float32)
        layer = layer * (1 - stamp[..., None]) + stamp[..., None] * (
            paint * (1 - 0.35 * rib[..., None]) + 28.0 * rib[..., None]
        )
        cover = np.maximum(cover, stamp)
    return np.clip(out * (1 - cover[..., None]) + layer * cover[..., None], 0, 255).astype(np.uint8)


def brightness(image: np.ndarray) -> float:
    """Mean grey level (0-255) of a float BGR image."""
    return float(cv2.cvtColor(np.clip(image, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).mean())


def built_picture(sample: str, walls: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The corn maze made from a maize photograph and a path photograph, and its path alpha."""
    folder = design_dir(f"{FAMILY}/{sample}")
    maize = cv2.imread(str(folder / "plate.png"))
    index = SAMPLES.index(sample)
    path = cv2.imread(str(asset(f"g47_path_{index % 2}")))
    path = cv2.resize(path, restage.SIZE, interpolation=cv2.INTER_AREA)
    path = cv2.flip(path, (-1, 0, 1, 1, 0)[index])  # a different crop of the earth for each
    sun, reach = SUN[sample]
    alpha = corridor_alpha(walls, 100 + index)
    maize_f, path_f = maize.astype(np.float32), path.astype(np.float32)
    # the path is lit like the maize round it: its mean luminance is brought to the plate's open
    # ground level (a trodden path is brighter than the canopy, about 1.35 times)
    path_f *= np.clip(1.35 * brightness(maize_f) / brightness(path_f), 0.75, 1.15)
    # the maize's shadow on the path: the maize swept along the sun's shadow, 12 to 18 px
    standing = 1.0 - alpha
    swept = standing.copy()
    for u in np.linspace(0.0, 1.0, 9)[1:]:
        move = np.float32([[1, 0, sun[0] * reach * u], [0, 1, sun[1] * reach * u]])
        swept = np.maximum(swept, cv2.warpAffine(standing, move, restage.SIZE))
    cast = cv2.GaussianBlur(swept, (0, 0), 2.4)
    # and the path darkens a little at every maize edge (the canopy over it, leaves, dust)
    to_maize = cv2.distanceTransform((alpha > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    occlusion = np.exp(-to_maize / 8.0)
    shade = np.clip(1.0 - 0.42 * cast - 0.14 * occlusion, 0.3, 1.0)
    path_f = path_f * shade[..., None] * np.array([1.0, 0.99, 0.97], np.float32)
    # the cut maize wall: its first few pixels are the plants' sides, a little darker
    into_maize = cv2.distanceTransform((alpha <= 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    maize_f = maize_f * (1.0 - 0.16 * np.exp(-into_maize / 3.0))[..., None]
    picture = maize_f * (1 - alpha[..., None]) + path_f * alpha[..., None]
    picture = add_leaves(np.clip(picture, 0, 255).astype(np.uint8), alpha, maize, sun, 7 + index)
    return picture, alpha


def jobs_built(sample: str, task: dict) -> np.ndarray:
    """``design/built.png`` (and ``corridor.png``): the maze built from photographs."""
    folder = design_dir(f"{FAMILY}/{sample}")
    picture, alpha = built_picture(sample, task["walls"])
    cv2.imwrite(str(folder / "built.png"), picture)
    cv2.imwrite(str(folder / "corridor.png"), np.round(alpha * 255).astype(np.uint8))
    return picture


# ---- is the settled picture still the plan?
class Reader:
    """Path against maize, read by colour: learnt on the built picture, applied to another.

    Fitted on the built picture, where the two are known exactly (the corridor mask): the two
    classes' mean and shared covariance in Lab give a direction ``w`` along which path scores high
    and maize low. Applied to an edited picture, the threshold moves with the picture's mean tone
    over the maze square (an edit may be a little warmer or brighter all over, which is not a
    layout change), and nothing is learnt from the edited picture's own cells.
    """

    def __init__(self, built: np.ndarray, alpha: np.ndarray) -> None:
        inside = self.square()
        core = cv2.erode((alpha > 0.97).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        wall = cv2.erode((alpha < 0.03).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        lab = self.lab(built)
        path_px, maize_px = lab[core & inside], lab[wall & inside]
        self.path_mean, self.maize_mean = path_px.mean(axis=0), maize_px.mean(axis=0)
        pooled = (np.cov(path_px.T) + np.cov(maize_px.T)) / 2 + np.eye(3) * 2.0
        self.w = np.linalg.solve(pooled, self.path_mean - self.maize_mean)
        self.t = float(self.w @ (self.path_mean + self.maize_mean) / 2)
        self.tone = lab[inside].mean(axis=0)
        self.path_cov = np.linalg.inv(np.cov(path_px.T) * 2.0 + np.eye(3) * 4.0)

    @staticmethod
    def square() -> np.ndarray:
        """Mask of the maze square."""
        mask = np.zeros((restage.SIZE[1], restage.SIZE[0]), bool)
        mask[int(TOP) : int(TOP + SIDE), int(LEFT) : int(LEFT + SIDE)] = True
        return mask

    @staticmethod
    def lab(picture: np.ndarray) -> np.ndarray:
        """Lab (float) of a lightly blurred picture."""
        blurred = cv2.GaussianBlur(picture, (0, 0), 1.5)
        return cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB).astype(np.float32)

    def score(self, picture: np.ndarray) -> np.ndarray:
        """Positive where a pixel reads as path, negative as maize (tone-corrected)."""
        lab = self.lab(picture)
        shift = lab[self.square()].mean(axis=0) - self.tone
        return (lab - shift) @ self.w - self.t

    def odd(self, picture: np.ndarray) -> np.ndarray:
        """Mahalanobis distance of every pixel from the path's colour (tone-corrected)."""
        lab = self.lab(picture)
        shift = lab[self.square()].mean(axis=0) - self.tone
        offset = lab - shift - self.path_mean
        return np.sqrt(np.einsum("...i,ij,...j->...", offset, self.path_cov, offset))


def read_cells(score: np.ndarray, walls: np.ndarray) -> dict:
    """For every cell the share of its middle (half a cell either way) that reads as path."""
    share = np.zeros((CELLS, CELLS))
    for r in range(CELLS):
        for c in range(CELLS):
            x0, y0, x1, y1 = cell_box((r, c))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            window = score[int(my - 0.28 * CELL) : int(my + 0.28 * CELL),
                           int(mx - 0.28 * CELL) : int(mx + 0.28 * CELL)]  # fmt: skip
            share[r, c] = float((window > 0).mean())
    agree = (share > 0.5) == ~walls
    return {"share": share, "agree": agree}


def things_in_corridors(odd: np.ndarray, alpha: np.ndarray) -> dict:
    """The largest patch, well inside a corridor, whose colour is far from the path's."""
    core = cv2.erode((alpha > 0.97).astype(np.uint8), np.ones((17, 17), np.uint8))
    strange = cv2.GaussianBlur((odd > 4.5).astype(np.float32), (0, 0), 1.5) > 0.5
    mask = (strange & (core > 0)).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    areas = sorted((int(stats[k, cv2.CC_STAT_AREA]) for k in range(1, count)), reverse=True)
    return {
        "largest_px": areas[0] if areas else 0,
        "patches_over_150px": sum(a > 150 for a in areas),
    }


def settled_report(built: np.ndarray, alpha: np.ndarray, tried: np.ndarray, task: dict) -> dict:
    """Does ``tried`` (an edit of the built picture) still agree with the plan, cell for cell?

    Accepted when at least 0.97 of the 121 cells read as the plan has them (path where a corridor,
    maize where a wall), every cell of the route reads as path, and no more large patches of a
    colour foreign to the path stand in the corridors than the built picture has.
    """
    reader = Reader(built, alpha)
    own, theirs = (
        read_cells(reader.score(built), task["walls"]),
        read_cells(reader.score(tried), task["walls"]),
    )
    on_route = all(theirs["share"][c] > 0.5 for c in task["route"])
    odd_built = things_in_corridors(reader.odd(built), alpha)
    odd_tried = things_in_corridors(reader.odd(tried), alpha)
    pixel = float(((reader.score(tried) > 0) == (alpha > 0.5))[Reader.square()].mean())
    agreement = float(theirs["agree"].mean())
    new = odd_tried["patches_over_150px"] > odd_built["patches_over_150px"] + 1
    return {
        "accepted": bool(agreement >= 0.97 and on_route and not new),
        "cells_agree": round(agreement, 3),
        "built_cells_agree": round(float(own["agree"].mean()), 3),
        "route_cells_path": bool(on_route),
        "pixels_agree": round(pixel, 3),
        "corridor_patches_built": odd_built,
        "corridor_patches_tried": odd_tried,
        "cells_wrong": [[int(r), int(c)] for r, c in zip(*np.nonzero(~theirs["agree"]))],
    }


def build_scene(sample: str, task: dict, force_own: bool = False) -> dict:
    """``design/scene_base.png``: the first settled try that is accepted, else the built picture."""
    folder = design_dir(f"{FAMILY}/{sample}")
    built = cv2.imread(str(folder / "built.png"))
    alpha = cv2.imread(str(folder / "corridor.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    report: dict = {"sample": sample, "settled": []}
    chosen, name = built, "own"
    for file in () if force_own else SETTLED:
        if not (folder / file).exists():
            continue
        tried = cv2.imread(str(folder / file))
        report["settled"].append(dict(settled_report(built, alpha, tried, task), file=file))
        if report["settled"][-1]["accepted"]:
            chosen, name = tried, "settled"
            break
    report["scene"] = name
    cv2.imwrite(str(folder / "scene_base.png"), chosen)
    (folder / "scene.json").write_text(json.dumps({"report": report}, indent=1))
    return report


# ---- sprites: the things, the tarpaulin, the vehicle
def resized(sprite: dict, size: tuple[int, int]) -> dict:
    """A cut-out area-averaged to ``size`` (width, height)."""
    return {
        "bgr": cv2.resize(sprite["bgr"], size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(sprite["alpha"], size, interpolation=cv2.INTER_AREA),
    }


def thing_sprite(colour: str, longest: float) -> dict:
    """The photographed thing of a key colour, cut out and ``longest`` px across at most."""
    name, ground, _ = THINGS[colour]
    sheet = cv2.imread(str(asset(name)))
    found = max(restage.cutouts(sheet, 6000, ground), key=lambda f: float(f["alpha"].sum()))
    h, w = found["alpha"].shape
    scale = longest / max(h, w)
    return resized(found, (max(int(round(w * scale)), 2), max(int(round(h * scale)), 2)))


def vehicle_sprite() -> dict:
    """The photographed vehicle, cut out, ``VEHICLE_LENGTH`` cells long, no wider than allowed."""
    sheet = cv2.imread(str(asset(VEHICLE)))
    found = max(restage.cutouts(sheet, 6000, "blue"), key=lambda f: float(f["alpha"].sum()))
    h, w = found["alpha"].shape
    length = VEHICLE_LENGTH * CELL
    across = min(h * length / w, VEHICLE_WIDTH * CELL)
    return resized(found, (int(round(length)), int(round(across))))


def loaded(vehicle: dict, riders: list[dict]) -> dict:
    """The vehicle with a smaller copy of each thing it has collected riding in its cargo bed.

    The bed is the back third of the sprite (the vehicle points right). The first thing sits to
    one side of it, the second to the other and a little further forward, so both show.
    """
    bgr, alpha = vehicle["bgr"].astype(np.float32), vehicle["alpha"].copy()
    h, w = alpha.shape
    spots = [(0.15 * w, 0.30 * h), (0.24 * w, 0.70 * h)]
    for rider, (x, y) in zip(riders, spots):
        small = resized(rider, (max(int(round(rider["alpha"].shape[1] * CARGO)), 2),
                                max(int(round(rider["alpha"].shape[0] * CARGO)), 2)))  # fmt: skip
        sh, sw = small["alpha"].shape
        x0, y0 = int(round(x - sw / 2)), int(round(y - sh / 2))
        a = small["alpha"]
        window = (slice(y0, y0 + sh), slice(x0, x0 + sw))
        bgr[window] = bgr[window] * (1 - a[..., None]) + small["bgr"] * a[..., None] * 0.95
    return {"bgr": np.clip(bgr, 0, 255).astype(np.uint8), "alpha": alpha}


def tarpaulin(side: float, seed: int) -> dict:
    """A red tarpaulin pegged to the ground (cloth shading, creases, hem, pegs)."""
    from g15_offroad import mat_sprite  # noqa: PLC0415 (the shared tarpaulin drawing)

    return mat_sprite((45, 45, 205), side, side, seed)


# ---- the vehicle's drive
def fillet(points: np.ndarray, radius: float) -> np.ndarray:
    """A polyline with every corner replaced by a circular arc, sampled every half pixel.

    The arc touches both segments at the same distance from the corner, at most the radius and at
    most half the shorter segment, so consecutive corners one cell apart meet tangentially and the
    vehicle stays inside the two cells it turns between.
    """
    out = [points[0]]
    for before, corner, after in zip(points, points[1:], points[2:]):
        d_in, d_out = corner - before, after - corner
        short = min(np.linalg.norm(d_in), np.linalg.norm(d_out))
        d_in, d_out = d_in / np.linalg.norm(d_in), d_out / np.linalg.norm(d_out)
        angle = np.arccos(np.clip(d_in @ d_out, -1.0, 1.0))
        if angle < 0.02:
            out.append(corner)
            continue
        reach = min(radius * np.tan(angle / 2), short / 2)
        r = reach / np.tan(angle / 2)
        side = 1.0 if d_in[0] * d_out[1] - d_in[1] * d_out[0] > 0 else -1.0
        normal = side * np.array([-d_in[1], d_in[0]])
        start = corner - d_in * reach
        centre = start + normal * r
        a0 = np.arctan2(*(start - centre)[::-1])
        for u in np.linspace(0.0, angle, 24):
            turn = a0 + side * u
            out.append(centre + r * np.array([np.cos(turn), np.sin(turn)]))
    out.append(points[-1])
    path = np.array(out)
    lengths = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    marks = np.arange(0.0, lengths[-1] + 1e-6, 0.5)
    return np.stack([np.interp(marks, lengths, path[:, k]) for k in (0, 1)], axis=1)


def chord_heading(path: np.ndarray, index: np.ndarray) -> np.ndarray:
    """Degrees (image axes, clockwise positive) of a half-pixel-sampled path at ``index``."""
    last, reach = len(path) - 1, int(2 * LOOK)
    ahead = path[np.clip(index + reach, 0, last)]
    behind = path[np.clip(index - reach, 0, last)]
    return np.degrees(np.arctan2(ahead[:, 1] - behind[:, 1], ahead[:, 0] - behind[:, 0]))


def wrap(angle: float) -> float:
    """An angle in degrees brought to (-180, 180]."""
    turn = float((angle + 180.0) % 360.0 - 180.0)
    return 180.0 if turn == -180.0 else turn


def leg(path: np.ndarray) -> dict:
    """One drive between two rests: time at every half pixel of the path, and the heading there.

    The speed is ``SPEED`` px/s, eased in from the rest at the start and out to the one at the end
    (its square root over ``RAMP_PX``), and ``CORNER_SPEED`` of that where the path turns, so a
    corner of a cell's radius takes about a third of a second.
    """
    n = len(path)
    index = np.arange(n)
    heading = chord_heading(path, index)
    turning = np.abs((heading[np.minimum(index + 6, n - 1)] - heading[np.maximum(index - 6, 0)]
                      + 180.0) % 360.0 - 180.0)  # fmt: skip
    flag = np.convolve((turning > 1.5).astype(float), np.ones(30) / 30, "same")
    along = index * 0.5
    ramp = np.clip(np.sqrt(np.minimum(along, along[-1] - along) / RAMP_PX), 0.08, 1.0)
    speed = SPEED * (1 - (1 - CORNER_SPEED) * np.clip(flag * 1.6, 0, 1)) * ramp
    clock = np.concatenate([[0.0], np.cumsum(0.5 / np.maximum(speed[1:], 1.0))])
    return {"path": path, "clock": clock, "heading": heading, "seconds": float(clock[-1]),
            "peak": float(speed.max())}  # fmt: skip


def step_heading(a: tuple, b: tuple) -> float:
    """Degrees (clockwise positive in image axes) of a move from cell ``a`` to the next cell."""
    return float(np.degrees(np.arctan2(b[0] - a[0], b[1] - a[1])))


def plan(task: dict, pauses: list[int]) -> dict:
    """The vehicle's timeline: rests, pivots and drives, as phases from t = 0.

    The route is cut into legs at every rest: the start, each thing collected (0.5 s), each pause
    (0.5 s, where a part would be longer than Omni takes), each place where the route doubles
    back (a turn on the spot, 0.6 s for a half turn), and the end (0.8 s). A rest that changes the
    heading pivots the vehicle on the spot.
    """
    route = task["route"]
    last = len(route) - 1
    things = [route.index(cell) for _, cell in task["keys"]]
    back = [i for i in range(1, last) if route[i - 1] == route[i + 1]]
    rests: dict[int, tuple[str, float]] = {0: ("start", START_HOLD_S), last: ("end", END_HOLD_S)}
    for i in back:
        rests[i] = ("turn", 0.0)
    for i in pauses:
        rests[i] = ("pause", PAUSE_S)
    for i in things:
        rests[i] = ("thing", STOP_S)
    bounds = sorted(rests)
    centres = [centre_of(cell) for cell in route]
    phases: list[dict] = []
    clock = 0.0
    heading = step_heading(route[0], route[1])
    for k, here in enumerate(bounds):
        kind, wait = rests[here]
        leave = step_heading(route[here], route[here + 1]) if here < last else heading
        arrive = heading
        turn = wrap(leave - arrive)
        if (
            abs(abs(turn) - 180.0) < 1.0 and here + 2 <= last
        ):  # a half turn: towards the side the next bend
            ahead = step_heading(route[here + 1], route[here + 2])
            turn = 180.0 if wrap(ahead - leave) >= 0 else -180.0
        pivot = 0.0 if abs(turn) < 1.0 else max(TURN_S * abs(turn) / 180.0, 0.3)
        phases.append({"kind": kind, "index": here, "t0": clock, "t1": clock + wait,
                       "pos": centres[here], "heading": arrive})  # fmt: skip
        clock += wait
        if pivot:
            phases.append({"kind": "pivot", "index": here, "t0": clock, "t1": clock + pivot,
                           "pos": centres[here], "heading": arrive, "turn": turn})  # fmt: skip
            clock += pivot
        heading = arrive + turn
        if k + 1 < len(bounds):
            there = bounds[k + 1]
            path = fillet(np.array(centres[here : there + 1]), FILLET * CELL)
            drive = leg(path)
            phases.append({"kind": "drive", "index": here, "to": there, "t0": clock,
                           "t1": clock + drive["seconds"], "leg": drive})  # fmt: skip
            clock += drive["seconds"]
            heading = float(drive["heading"][-1])
    return {"phases": phases, "seconds": clock, "rests": rests, "bounds": bounds}


def timeline(planned: dict) -> dict:
    """Centre and heading in every frame, the stops (with their cut frames) and the parts."""
    frames = int(np.ceil(planned["seconds"] * restage.FPS - 1e-9))
    t = np.arange(frames) / restage.FPS
    centres, headings = np.zeros((frames, 2)), np.zeros(frames)
    for phase in planned["phases"]:
        inside = (t >= phase["t0"]) & (t < phase["t1"])
        if phase is planned["phases"][-1]:
            inside = t >= phase["t0"]
        if not inside.any():
            continue
        tau = t[inside] - phase["t0"]
        if phase["kind"] == "drive":
            drive = phase["leg"]
            at = np.interp(tau, drive["clock"], np.arange(len(drive["clock"])))
            for k in (0, 1):
                centres[inside, k] = np.interp(at, np.arange(len(drive["path"])),
                                               drive["path"][:, k])  # fmt: skip
            low = np.floor(at).astype(int)
            frac = at - low
            head = drive["heading"]
            delta = (head[np.minimum(low + 1, len(head) - 1)] - head[low] + 180.0) % 360.0 - 180.0
            headings[inside] = head[low] + frac * delta
        elif phase["kind"] == "pivot":
            centres[inside] = phase["pos"]
            headings[inside] = phase["heading"] + phase["turn"] * restage.ease(tau / (
                phase["t1"] - phase["t0"]))  # fmt: skip
        else:
            centres[inside] = phase["pos"]
            headings[inside] = phase["heading"]
    # the stops: the frames over which the vehicle waits, and the cut in the middle of each
    stops = []
    for phase in planned["phases"]:
        if phase["kind"] in ("thing", "pause") and phase["t1"] > phase["t0"]:
            first = int(np.ceil(phase["t0"] * restage.FPS - 1e-9))
            end = int(np.ceil(phase["t1"] * restage.FPS - 1e-9))
            stops.append({"kind": phase["kind"], "index": phase["index"], "frames": [first, end],
                          "cut": (first + end) // 2})  # fmt: skip
    cuts = [s["cut"] for s in stops]
    edges = [0, *cuts, frames]
    parts = [(edges[k + 1] - edges[k]) / restage.FPS for k in range(len(edges) - 1)]
    return {"centres": centres, "heading": headings, "frames": frames, "stops": stops,
            "cuts": cuts, "parts_s": parts}  # fmt: skip


def drive_all(task: dict) -> tuple[dict, dict, list[int]]:
    """Plan and time the drive, adding pauses (cuts) until no part is longer than ``PART_MAX_S``."""
    pauses: list[int] = []
    while True:
        planned = plan(task, pauses)
        run = timeline(planned)
        longest = int(np.argmax(run["parts_s"]))
        if run["parts_s"][longest] <= PART_MAX_S:
            return planned, run, pauses
        edges = [0, *run["cuts"], run["frames"]]
        middle = (edges[longest] + edges[longest + 1]) / 2 / restage.FPS
        route = task["route"]
        arrival = {}
        for phase in planned["phases"]:
            if phase["kind"] == "drive":
                span = phase["leg"]
                for index in range(phase["index"] + 1, phase["to"]):
                    arrival[index] = phase["t0"] + float(np.interp(
                        (index - phase["index"]) * CELL, np.arange(len(span["path"])) * 0.5,
                        span["clock"]))  # fmt: skip
        straight = [
            i
            for i in arrival
            if i not in planned["rests"]
            and i - 1 >= 0
            and i + 1 < len(route)
            and np.dot(np.subtract(route[i], route[i - 1]), np.subtract(route[i + 1], route[i])) > 0
        ]
        choice = min(straight, key=lambda i: abs(arrival[i] - middle))
        pauses.append(choice)


# ---- the scenes and the frames
def put(scene: np.ndarray, sprite: dict, centre: np.ndarray, angle: float, sun: tuple,
        reach: float) -> np.ndarray:  # fmt: skip
    """A cut-out standing on the ground at ``centre``, turned ``angle`` degrees, with its shadow."""
    bgr, alpha = restage.placed(sprite, (centre[0], centre[1]), angle, 1.0, scene.shape)
    out = restage.shadow(scene, alpha, (0, 0), 3.0, 0.30)
    out = restage.shadow(out, alpha, (round(sun[0] * reach), round(sun[1] * reach)), 1.8, 0.42)
    return restage.over(out, bgr, alpha)


def exposure(picture: np.ndarray, alpha: np.ndarray) -> float:
    """Gain putting a studio-lit cut-out on this picture's light (its path's luminance)."""
    grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return float(np.clip(grey[alpha > 0.97].mean() / 150.0, 0.7, 1.05))


def scenes(sample: str, task: dict, base: np.ndarray, alpha: np.ndarray) -> dict:
    """The picture with the tarpaulin and every thing, and with the things taken one by one."""
    sun, reach = SUN[sample]
    rng = np.random.default_rng(300 + SAMPLES.index(sample))
    gain = exposure(base, alpha)
    tarp = tarpaulin(TARP * CELL, 5 + SAMPLES.index(sample))
    with_tarp = put(base.astype(np.float32), tarp, centre_of(task["door"]),
                    float(rng.uniform(-4, 4)), sun, 0.05 * CELL)  # fmt: skip
    sprites, objects = {}, []
    for colour, cell in task["keys"]:
        sprite = thing_sprite(colour, THING * CELL)
        sprite = dict(sprite, bgr=np.clip(sprite["bgr"].astype(np.float32) * gain, 0, 255))
        angle = float(rng.uniform(-25, 25)) if colour == "orange" else float(rng.uniform(0, 360))
        sprites[colour] = (sprite, angle)
    stages = []
    for taken in range(len(task["keys"]) + 1):
        scene = with_tarp.copy()
        for colour, cell in task["keys"][taken:]:
            sprite, angle = sprites[colour]
            scene = put(scene, sprite, centre_of(cell), angle, sun, 0.07 * CELL)
        stages.append(np.clip(scene, 0, 255).astype(np.uint8))
    for colour, cell in task["keys"]:
        sprite, angle = sprites[colour]
        bgr, alpha_t = restage.placed(sprite, (0.0, 0.0), 0.0, 1.0, (200, 200, 3))
        h, w = sprite["alpha"].shape
        objects.append({"colour": colour, "thing": THINGS[colour][2], "cell": list(cell),
                        "centre": [round(float(v), 1) for v in centre_of(cell)],
                        "box": [round(float(centre_of(cell)[0] - w / 2), 1),
                                round(float(centre_of(cell)[1] - h / 2), 1), w, h],
                        "angle": round(angle, 1)})  # fmt: skip
    return {"stages": stages, "sprites": sprites, "gain": gain, "objects": objects,
            "tarpaulin_px": list(tarp["alpha"].shape[::-1])}  # fmt: skip


def vehicle_states(sprites: dict, task: dict, gain: float) -> list[dict]:
    """The vehicle with none, one, two things in its bed (lit like the scene)."""
    base = vehicle_sprite()
    base = dict(base, bgr=np.clip(base["bgr"].astype(np.float32) * min(gain * 1.05, 1.0), 0, 255))
    riders = [sprites[colour][0] for colour, _ in task["keys"]]
    return [loaded(base, riders[:n]) for n in range(len(riders) + 1)]


def render(stages: list[np.ndarray], states: list[dict], run: dict, picks: list[int], sun: tuple,
           ) -> list[np.ndarray]:  # fmt: skip
    """Every frame: the scene as the things left, the vehicle (with what it carries) and shadow.

    Only a window about the vehicle is composited (the rest of the frame is the scene as it is),
    which is exact and a hundred times faster than the whole frame.
    """
    half = 56
    frames = []
    for k in range(run["frames"]):
        taken = sum(k >= pick for pick in picks)
        x, y = run["centres"][k]
        x0 = int(np.clip(round(x) - half, 0, restage.SIZE[0] - 2 * half))
        y0 = int(np.clip(round(y) - half, 0, restage.SIZE[1] - 2 * half))
        window = stages[taken][y0 : y0 + 2 * half, x0 : x0 + 2 * half].astype(np.float32)
        bgr, alpha = restage.placed(states[taken], (x - x0, y - y0), -float(run["heading"][k]),
                                    1.0, window.shape)  # fmt: skip
        window = restage.shadow(window, alpha, (0, 0), 3.0, 0.28)
        window = restage.shadow(window, alpha, (round(sun[0] * 5), round(sun[1] * 5)), 2.0, 0.42)
        frame = stages[taken].copy()
        frame[y0 : y0 + 2 * half, x0 : x0 + 2 * half] = np.clip(
            restage.over(window, bgr, alpha), 0, 255
        ).astype(np.uint8)
        frames.append(frame)
    return frames


def clearance(run: dict, size: list[int], alpha: np.ndarray) -> dict:
    """How far the vehicle's footprint stays from the maize: the smallest distance (px) from any
    of its corners and side midpoints to the path's edge, over the clip (negative: over maize)."""
    inside = (alpha > 0.5).astype(np.uint8)
    signed = cv2.distanceTransform(inside, cv2.DIST_L2, 5) - cv2.distanceTransform(
        1 - inside, cv2.DIST_L2, 5
    )
    worst, over = np.inf, 0
    for centre, heading in zip(run["centres"], run["heading"]):
        turn = np.radians(heading)
        a = np.array([np.cos(turn), np.sin(turn)]) * size[0] / 2
        b = np.array([-np.sin(turn), np.cos(turn)]) * size[1] / 2
        points = [centre + sa * a + sb * b for sa in (-1, -0.5, 0, 0.5, 1) for sb in (-1, 0, 1)]
        low = min(float(signed[int(round(p[1])), int(round(p[0]))]) for p in points)
        worst = min(worst, low)
        over += low < 0
    return {"clearance_min_px": round(float(worst), 1), "frames_over_maize": int(over)}


def door_entry(cell: tuple[int, int], tarpaulin_px: list[int]) -> dict:
    """The door cell, its centre and the red tarpaulin's box (x, y, w, h) on it."""
    centre = centre_of(cell)
    w, h = tarpaulin_px
    corner = [round(float(centre[0] - w / 2), 1), round(float(centre[1] - h / 2), 1)]
    return {
        "cell": list(cell),
        "centre": [round(float(v), 1) for v in centre],
        "tarpaulin_px": tarpaulin_px,
        "box": [*corner, w, h],
    }


def build(sample: str, cache: dict) -> dict:
    """Scene, composite, end frames, report and polish request of one sample."""
    item = f"{FAMILY}/{sample}"
    folder = design_dir(item)
    task = read(sample)
    if task["problems"]:
        raise SystemExit(f"{item}: {task['problems']}")
    chosen = build_scene(sample, task)
    base = cv2.imread(str(folder / "scene_base.png"))
    alpha = cv2.imread(str(folder / "corridor.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    made = scenes(sample, task, base, alpha)
    planned, run, pauses = drive_all(task)
    states = vehicle_states(made["sprites"], task, made["gain"])
    size = [int(states[0]["alpha"].shape[1]), int(states[0]["alpha"].shape[0])]
    picks = [s["cut"] for s in run["stops"] if s["kind"] == "thing"]
    for thing, pick in zip(made["objects"], picks):
        thing["pickup_frame"] = pick  # the frame the thing is gone from the ground
    frames = render(made["stages"], states, run, picks, SUN[sample][0])
    names = ("scene.png", "scene_after1.png", "scene_after2.png")
    for stage, name in zip(made["stages"], names):
        cv2.imwrite(str(folder / name), stage)
    seconds = run["frames"] / restage.FPS
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(seconds, 2),
            "cuts": run["cuts"]}  # fmt: skip
    restage.write_design(item, frames, spec)
    route = task["route"]
    near = clearance(run, size, alpha)
    peaks = [p["leg"]["peak"] for p in planned["phases"] if p["kind"] == "drive"]
    speed = np.linalg.norm(np.diff(run["centres"], axis=0), axis=1) * restage.FPS
    abstract = {
        "start_to_things_cells": [route.index(cell) for _, cell in task["keys"]],
        "shortest_start_to_each": [
            shortest(task["walls"], task["agent"], c) for _, c in task["keys"]
        ],
    }  # fmt: skip
    report = {
        "item": item,
        "maze_cells": task["walls"].astype(int).tolist(),
        "start_cell": list(task["agent"]),
        "keys_in_order": [[colour, list(cell)] for colour, cell in task["keys"]],
        "door_cell": list(task["door"]),
        "route_cells": [list(map(int, c)) for c in route],
        "route_length_cells": len(route) - 1,
        "grid": {"left": LEFT, "top": TOP, "cell": round(CELL, 3), "side": SIDE, "cells": CELLS},
        "scene": chosen["scene"],
        "plan_against_picture": {k: v for k, v in chosen["settled"][-1].items() if k != "file"}
        if chosen["settled"] else None,
        "settle_tries": [{k: t[k] for k in ("file", "accepted", "cells_agree", "pixels_agree")}
                         for t in chosen["settled"]],
        "things": made["objects"],
        "door": door_entry(task["door"], made["tarpaulin_px"]),
        "vehicle_px": size,
        "sun": [list(SUN[sample][0]), SUN[sample][1]],
        "pause_cells": [list(route[i]) for i in pauses],
        "stops": run["stops"],
        "pickup_frames": picks,
        "cuts": run["cuts"],
        "parts_s": [round(v, 2) for v in run["parts_s"]],
        "fps": restage.FPS,
        "frames": run["frames"],
        "seconds": round(seconds, 2),
        "peak_speed_px_s": round(float(max(peaks)), 1),
        "frame_speed_max_px_s": round(float(speed.max()), 1),
        "route_px": round(float(np.linalg.norm(np.diff(run["centres"], axis=0), axis=1).sum())),
        "footprint": near,
        "abstract": abstract,
        "centres": run["centres"].round(1).tolist(),
        "headings": run["heading"].round(1).tolist(),
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    overlay(folder, task, base, run)
    return report


def overlay(folder: Path, task: dict, picture: np.ndarray, run: dict) -> None:
    """``overlay.jpg``: the picture with the plan's wall cells outlined and the route drawn."""
    drawn = picture.copy()
    for r in range(CELLS):
        for c in range(CELLS):
            if task["walls"][r, c]:
                x0, y0, x1, y1 = cell_box((r, c))
                cv2.rectangle(drawn, (int(x0), int(y0)), (int(x1), int(y1)), (255, 0, 255), 1)
    points = np.round(run["centres"]).astype(np.int32)
    cv2.polylines(drawn, [points], False, (0, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(folder / "overlay.jpg"), drawn, [cv2.IMWRITE_JPEG_QUALITY, 85])


# Image1 is the first frame (of each part: every part is its own request), which shows the maze,
# the things and the tarpaulin as they are then. Measured on the draws of the five samples:
# wording 1 ("a thing the vehicle has stopped over is gone when it drives on"): the red
# tarpaulin vanished at the end of 6 of 10 draws, the vehicle stopping over it as over a thing;
# wording 2 (named the tarpaulin and added "a smaller copy of it riding in the cargo bed"):
# 00000 draw 3 drew a dump truck with a crate of pumpkins from its first frame. So wording 3
# names the tarpaulin and says nothing about the bed (the composite carries the small copies).
PROMPT = (
    "Make Video1 look like real drone footage, looking straight down, of the corn maze in "
    "Image1: a small farm utility vehicle drives itself along the paths of the maze, exactly as "
    "in Video1. Image1 is the first frame. Keep the vehicle exactly where Video1 has it in every "
    "frame, at exactly its size in Image1; it stays on the paths and never touches the maize, "
    "and there is only ever one vehicle. The maize, the paths, the red tarpaulin pegged to the "
    "ground and the things standing on the paths never move or change, except that a thing the "
    "vehicle has stopped over to collect is gone when it drives on. The vehicle ends parked on "
    "the red tarpaulin, which stays on the ground under it, never disappearing." + restage.LOCK
)


def main() -> None:
    """``jobs STAGE FILE`` writes photograph jobs; ``build [--built] [SAMPLE ...]`` builds."""
    args = sys.argv[1:]
    if args[:1] == ["jobs"]:
        jobs(args[1], Path(args[2]))
        return
    names = [a for a in args if not a.startswith("-") and a != "build"] or list(SAMPLES)
    cache: dict = {}
    for sample in names:
        if "--built" in args:
            print(sample, read(sample)["problems"])
            jobs_built(sample, read(sample))
            continue
        report = build(sample, cache)
        print(
            report["item"], "route", report["route_length_cells"], "keys",
            [k[0] for k in report["keys_in_order"]], "scene", report["scene"],
            "agree", report["plan_against_picture"]["cells_agree"] if report[
                "plan_against_picture"] else None,
            "frames", report["frames"], "pauses", len(report["pause_cells"]),
            "parts", report["parts_s"], "peak", report["peak_speed_px_s"],
            "vehicle", report["vehicle_px"], "clear", report["footprint"],
        )  # fmt: skip


if __name__ == "__main__":
    main()
