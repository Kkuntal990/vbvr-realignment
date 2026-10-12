"""O-64 re-staged: a SCARA robot arm sets storage containers into painted marks on a factory table.

The owner replaced the animal faces and their dark outlines (2026-10-12). Seen from straight
above (``design/plate.png``, an empty factory work table photographed from overhead), four
different photographed storage containers stand apart on the left of the table, in the rough
arrangement of the abstract pile. On the right, a yellow painted outline of each container's own
footprint marks where it belongs, in the grid place the matching animal takes in the abstract
final frame. A white SCARA arm (a planar two-link arm, which is what the photographed arm is)
carries the containers over one at a time, top-left outline first, then top-right, bottom-left,
bottom-right: its head goes to a container, grips it, carries it round the other containers to its
outline and lets go. The answer (which container in which outline) holds by construction.

The arm is the photographed one, cut into link 1 (base axis to elbow axis), link 2 (elbow axis to
the gripper head) and two round caps, and turned by two-link inverse kinematics with ONE elbow side
for the whole clip. It is drawn over the containers (it is higher than them) with its own shadow.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o64_arm.py [sample ...]
"""

from __future__ import annotations

import glob
import heapq
import itertools
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-64_*"))[0])
DURATION_S = 5
FRAMES = DURATION_S * restage.FPS
START_HOLD, GRIP, RELEASE, END_HOLD = 8, 3, 2, 16  # frames; 0.33 s still at the start, 0.67 s end
# Two samples failed all six whole-clip draws (the Omni arm lagged and drifted late in the clip).
# They are polished one pick-and-place at a time instead, with a longer still release to cut in.
IN_PARTS = ("00000", "00002")
PARTS_RELEASE = 6
MIN_MOVE = 6  # frames of the shortest move
OUTLINE_GAP, OUTLINE_LINE = 7, 5  # px the painted line stands off the container, its width
PAINT = np.array([28.0, 196.0, 246.0])  # yellow floor paint (BGR)
BOX, CAN, TIN, HEX, OVAL = range(5)
NAMES = ["box", "can", "tin", "hex", "oval"]
CUTOUT_OF = [3, 4, 5, 6, 7]  # index of each container in ``restage.cutouts(storage, 8000)``
# the photographed arm (sheet pixels): base axis, elbow axis, head cup centre, bar rows
BASE_X, ELBOW_X, HEAD_X, ARM_Y = 333.0, 1392.0, 2486.0, 767.5
BASE_R, ELBOW_R = 198.0, 141.0  # the round caps
HALF1, HALF2 = 138.5, 84.0  # link bars' half widths
REACH_USE = 0.93  # the farthest point the head must reach, as a share of the full stretch
# Per sample: ``area`` the clear table (x0, y0, x1, y1); ``s`` container pixels per photo pixel;
# ``grid`` outline centres (columns, rows); ``cluster`` the box the starting centres spread over;
# ``pieces`` the container standing in for each animal. The arm's base (far or near edge of the
# table, between the two areas), its size and its elbow side are searched in ``base_candidates``.
SAMPLES = {
    "00000": {"area": (300, 190, 1085, 590), "s": 0.21, "tone": 0.85,
              "grid": ([860, 1010], [275, 525]), "cluster": (435, 335, 575, 465),
              "pieces": {"bear": CAN, "bunny": OVAL, "dog": HEX, "cat": BOX}},
    "00001": {"area": (175, 130, 1100, 670), "s": 0.24,
              "grid": ([840, 1010], [330, 585]), "cluster": (381, 373, 529, 541),
              "pieces": {"cat": TIN, "dog": OVAL, "bear": HEX, "bunny": CAN}},
    "00002": {"area": (290, 175, 955, 700), "s": 0.2,
              "grid": ([715, 870], [345, 575]), "cluster": (353, 385, 487, 535),
              "pieces": {"cat": TIN, "dog": BOX, "bunny": HEX, "bear": OVAL}},
    "00003": {"area": (330, 110, 960, 660), "s": 0.22,
              "grid": ([790, 935], [320, 570]), "cluster": (335, 320, 500, 570),
              "pieces": {"bear": CAN, "bunny": TIN, "cat": BOX, "dog": OVAL}},
    "00004": {"area": (190, 75, 1130, 690), "s": 0.25,
              "grid": ([860, 1040], [265, 535]), "cluster": (275, 265, 480, 535),
              "pieces": {"bear": TIN, "cat": HEX, "dog": BOX, "bunny": CAN}},
}  # fmt: skip
QUADRANTS = ("TL", "TR", "BL", "BR")  # the order the arm fills the outlines
PROMPT_PART = (
    "Make Video1 look like real camera footage, filmed from straight above, of a work table in a "
    "factory: a white SCARA robot arm (two flat white bars joined at a round elbow, a round grey "
    "base, a black round gripper tip, exactly as in Video1) picks up a storage container and "
    "sets it down inside the yellow painted outline of its own shape. Image1 is the first frame. "
    "There are exactly four containers and no others: each stands where Image1 shows it unless "
    "the gripper carries it, the place a container left is bare table, and no container ever "
    "appears twice. Keep every container's exact place and size in every frame the same as in "
    "Video1, and keep the arm exactly as in Video1, moving as in Video1; do not turn it into "
    "another kind of robot. Each container keeps the shape, material and colour it has in "
    "Image1. The yellow outlines, the table and the floor never move or change." + restage.LOCK
)
PROMPT = (
    "Make Video1 look like real camera footage, filmed from straight above, of a work table in a "
    "factory: a white SCARA robot arm (two flat white bars joined at a round elbow, a round grey "
    "base, a black round gripper tip, exactly as in Video1) picks up four storage containers one "
    "at a time and sets each down inside the yellow painted outline of its own shape. Image1 is "
    "the first frame and Image2 is the last frame. There are exactly four containers and no "
    "others: each stands where Image1 shows it until the gripper lifts it, is carried by the "
    "gripper to its outline and stays there as in Image2; the place it left is bare table, and no "
    "container ever appears twice. Keep every container's exact place and size in every frame "
    "the same as in Video1, and keep the arm exactly as in Video1, moving as in Video1 and parked "
    "as in Image2 at the end; do not turn it into another kind of robot. Each container keeps the "
    "shape, material and colour it has in Image1. The yellow outlines, the table and the floor "
    "never move or change." + restage.LOCK
)  # v1 (a plain 'SCARA arm' prompt, Image1 only) gave ghost containers and a 6-axis robot arm


# ---- the abstract task
def animals(sample: str) -> dict[str, dict]:
    """Each animal of the abstract sample: its outline's quadrant and its start (800 x 500 px).

    The final frame has every animal in its own outline, so its position there names the
    quadrant; the same face is found in the first frame by masked template matching.
    """
    first = cv2.imread(str(BENCH / sample / "first_frame.png"))
    last = cv2.imread(str(BENCH / sample / "final_frame.png"))
    ink = (np.abs(last.astype(int) - last[5, 5].astype(int)).sum(axis=2) > 60).astype(np.uint8)
    ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        cv2.dilate(ink, np.ones((9, 9), np.uint8)), 8
    )
    value = cv2.cvtColor(last, cv2.COLOR_BGR2HSV)[..., 2]
    found = {}
    for k in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[k])
        if area < 500:
            continue
        mask = (labels == k) & (ink > 0)
        if w > h * 1.3:
            name = "dog"
        elif h > w * 1.2:
            name = "bunny"
        else:
            name = "cat" if np.median(value[mask]) > 220 else "bear"
        patch = mask[y : y + h, x : x + w].astype(np.uint8) * 255
        score = cv2.matchTemplate(first, last[y : y + h, x : x + w], cv2.TM_SQDIFF_NORMED,
                                  mask=patch)  # fmt: skip
        score = np.nan_to_num(score, nan=9.0, posinf=9.0)
        loc = cv2.minMaxLoc(score)[2]
        row = "T" if y + h / 2 < last.shape[0] * 0.5 else "B"
        column = "L" if x + w / 2 < last.shape[1] * 0.75 else "R"
        found[name] = {"quadrant": row + column,
                       "start": [loc[0] + w / 2, loc[1] + h / 2]}  # fmt: skip
    if sorted(found) != ["bear", "bunny", "cat", "dog"]:
        raise RuntimeError(f"{sample}: animals found {sorted(found)}")
    return found


# ---- containers
def container_sprites(scale: float) -> list[dict]:
    """The five whole containers, cut from the photograph and shrunk by ``scale``."""
    pieces = restage.cutouts(cv2.imread(str(restage.RUN / "assets/storage.png")), 8000)
    if len(pieces) != 8:
        raise RuntimeError(f"{len(pieces)} pieces cut out of the storage sheet, 8 wanted")
    out = []
    for index in CUTOUT_OF:
        piece = pieces[index]
        solid = (piece["alpha"] > 0.5).astype(np.uint8)
        core = cv2.erode(solid, np.ones((9, 9), np.uint8))
        band = ((piece["alpha"] > 0.01) & (core == 0)).astype(np.uint8)  # the green-spilled rim
        bgr = cv2.inpaint(piece["bgr"], band, 3, cv2.INPAINT_TELEA)
        alpha = cv2.GaussianBlur(cv2.erode(solid, np.ones((5, 5), np.uint8)).astype(np.float32),
                                 (5, 5), 0)  # fmt: skip
        size = (round(bgr.shape[1] * scale), round(bgr.shape[0] * scale))
        out.append({
            "bgr": cv2.resize(bgr, size, interpolation=cv2.INTER_AREA),
            "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
            "size": [size[0], size[1]],
        })  # fmt: skip
    return out


def spread(points: np.ndarray, halves: list, box: tuple, gap: float) -> np.ndarray | None:
    """Move centres apart until no two boxes (half sizes ``halves``) are nearer than ``gap``."""
    p = points.astype(float).copy()
    x0, y0, x1, y1 = box
    for _ in range(600):
        moved = False
        for i in range(len(p)):
            for j in range(i + 1, len(p)):
                dx, dy = p[j] - p[i]
                over_x = halves[i][0] + halves[j][0] + gap - abs(dx)
                over_y = halves[i][1] + halves[j][1] + gap - abs(dy)
                if over_x > 0 and over_y > 0:
                    axis = 0 if over_x < over_y else 1
                    push = (over_x if axis == 0 else over_y) / 2 + 0.5
                    sign = 1.0 if (dx, dy)[axis] >= 0 else -1.0
                    p[i, axis] -= sign * push
                    p[j, axis] += sign * push
                    moved = True
        p[:, 0] = np.clip(p[:, 0], x0, x1)
        p[:, 1] = np.clip(p[:, 1], y0, y1)
        if not moved:
            return p
    return None


def arrangements(points: np.ndarray, halves: list, box: tuple, gap: float):
    """Candidate starting centres, nearest the abstract pile first: the pile spread out, then
    every way of standing the four containers on the corners of ``box``."""
    spread_out = spread(points, halves, box, gap)
    if spread_out is not None:
        yield spread_out
    x0, y0, x1, y1 = box
    corners = np.array([(x0, y0), (x1, y0), (x0, y1), (x1, y1)], float)
    options = []
    for perm in itertools.permutations(range(4)):
        centres = corners[list(perm)]
        apart = all(
            abs(centres[i, 0] - centres[j, 0]) >= halves[i][0] + halves[j][0] + gap
            or abs(centres[i, 1] - centres[j, 1]) >= halves[i][1] + halves[j][1] + gap
            for i in range(4) for j in range(i + 1, 4)
        )  # fmt: skip
        if apart:
            options.append((float(((centres - points) ** 2).sum()), centres))
    for _, centres in sorted(options, key=lambda option: option[0]):
        yield centres


def outline(canvas: np.ndarray, sprite: dict, centre: tuple[float, float], seed: int) -> None:
    """Paint the container's own footprint, grown a few pixels, as a worn yellow outline."""
    _, alpha = restage.placed(sprite, centre, 0.0, 1.0, canvas.shape)
    ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * OUTLINE_GAP + 1,) * 2)
    grown = cv2.dilate((alpha > 0.5).astype(np.uint8), ring)
    contours, _ = cv2.findContours(grown, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    layer = np.zeros(canvas.shape[:2], np.float32)
    shifted = [np.round(c.astype(np.float32) * 16).astype(np.int32) for c in contours]
    cv2.polylines(layer, shifted, True, 1.0, OUTLINE_LINE, cv2.LINE_AA, 4)
    noise = cv2.GaussianBlur(np.random.RandomState(seed).rand(*layer.shape).astype(np.float32),
                             (0, 0), 5)  # fmt: skip
    noise = (noise - noise.min()) / (noise.max() - noise.min() + 1e-6)
    layer *= np.clip(0.55 + 0.9 * noise, 0.55, 1.0)  # paint wears thin in places
    grey = canvas.mean(axis=2)
    worn = np.clip(grey / (cv2.GaussianBlur(grey, (0, 0), 6) + 1e-3), 0.75, 1.15)  # table's grain
    paint = PAINT[None, None] * worn[..., None]
    canvas[:] = restage.over(canvas, paint, layer * 0.9)


# ---- the arm
def arm_sprites(scale: float) -> dict:
    """Link 1, link 2 (each pivoting at its sprite's centre) and the two caps, at ``scale``."""
    sheet = cv2.imread(str(restage.RUN / "assets/scara.png"))
    piece = restage.cutouts(sheet, 100000)[0]
    x0, y0 = piece["box"][:2]
    bgr = np.zeros(sheet.shape, np.uint8)
    alpha = np.zeros(sheet.shape[:2], np.float32)
    bgr[y0 : y0 + piece["bgr"].shape[0], x0 : x0 + piece["bgr"].shape[1]] = piece["bgr"]
    alpha[y0 : y0 + piece["alpha"].shape[0], x0 : x0 + piece["alpha"].shape[1]] = piece["alpha"]
    yc = int(round(ARM_Y))

    def bar(half: float, x_profile: tuple[int, int], x_from: int, x_to: int, tail: int) -> tuple:
        """A straight bar ``x_from`` to ``x_to``: the row profile, then the photo's ``tail``."""
        rows = slice(yc - int(half) - 3, yc + int(half) + 4)
        profile = np.median(bgr[rows, x_profile[0] : x_profile[1]], axis=1)  # (rows, 3)
        edge = np.median(alpha[rows, x_profile[0] : x_profile[1]], axis=1)
        length = x_to - x_from
        out_bgr = np.repeat(profile[:, None, :], length, axis=1).astype(np.uint8)
        out_alpha = np.repeat(edge[:, None], length, axis=1).astype(np.float32)
        if tail:
            out_bgr[:, length - tail :] = bgr[rows, x_to - tail : x_to]
            out_alpha[:, length - tail :] = alpha[rows, x_to - tail : x_to]
        return out_bgr, out_alpha

    def pivoted(pair: tuple, length: int) -> dict:
        """Put a bar that starts at the pivot into a sprite whose centre is that pivot."""
        b, a = pair
        h, w = a.shape
        big_b = np.zeros((h, 2 * length + 2, 3), np.uint8)
        big_a = np.zeros((h, 2 * length + 2), np.float32)
        big_b[:, length + 1 : length + 1 + w] = b
        big_a[:, length + 1 : length + 1 + w] = a
        size = (round(big_a.shape[1] * scale) // 2 * 2, round(h * scale) // 2 * 2)
        return {
            "bgr": cv2.resize(big_b, size, interpolation=cv2.INTER_AREA),
            "alpha": cv2.resize(big_a, size, interpolation=cv2.INTER_AREA),
        }  # fmt: skip

    elbow, head, base = int(ELBOW_X), int(HEAD_X) + 90, int(BASE_X)
    link1 = pivoted(bar(HALF1, (760, 1100), base, elbow, 0), elbow - base + 2)
    link2 = pivoted(bar(HALF2, (1800, 2150), elbow, head, head - 2150), head - elbow + 2)

    def cap(centre_x: float, radius: float, margin: float) -> dict:
        """A round cap cut from the photograph: a disc of its own radius."""
        half = int(radius + 4)
        patch = bgr[yc - half : yc + half, int(centre_x) - half : int(centre_x) + half].copy()
        yy, xx = np.mgrid[-half:half, -half:half]
        disc = np.clip(radius - margin - np.hypot(xx + 0.5, yy + 0.5), 0.0, 1.0)
        size = (round(2 * half * scale) // 2 * 2,) * 2
        return {
            "bgr": cv2.resize(patch, size, interpolation=cv2.INTER_AREA),
            "alpha": cv2.resize(disc.astype(np.float32), size, interpolation=cv2.INTER_AREA),
        }  # fmt: skip

    return {
        "link1": link1,
        "link2": link2,
        "base": cap(BASE_X, BASE_R, 1.0),
        "elbow": cap(ELBOW_X, ELBOW_R, 1.0),
        "plate": plate(BASE_R * 1.18 * scale),
    }


def plate(radius: float) -> dict:
    """The round steel mounting plate the arm's base stands on (made, not photographed)."""
    half = int(radius + 3)
    yy, xx = np.mgrid[-half:half, -half:half].astype(np.float32) + 0.5
    r = np.hypot(xx, yy)
    light = 1.0 - 0.12 * (xx + yy) / (2 * radius)  # lit from the top left
    grey = np.clip(150.0 * light, 0, 255)
    grey = np.where(r > radius - 3, grey * 0.62, grey)  # a dark rim
    bgr = np.repeat(grey[..., None], 3, axis=2).astype(np.uint8)
    alpha = np.clip(radius - r, 0.0, 1.0).astype(np.float32)
    return {"bgr": bgr, "alpha": alpha}


def inverse_kinematics(base: np.ndarray, head: np.ndarray, lengths: tuple, side: int) -> np.ndarray:
    """The elbow position that puts the head on ``head`` for a fixed elbow ``side`` (+1 / -1)."""
    l1, l2 = lengths
    offset = head - base
    d = float(np.clip(np.hypot(*offset), abs(l1 - l2) + 1.0, l1 + l2 - 1.0))
    phi = np.arctan2(offset[1], offset[0])
    alpha = np.arccos(np.clip((d * d + l1 * l1 - l2 * l2) / (2 * d * l1), -1.0, 1.0))
    angle = phi + side * alpha
    return base + l1 * np.array([np.cos(angle), np.sin(angle)])


def arm_mask(shape: tuple, base, elbow, head, geometry: dict, grow: float = 0.0) -> np.ndarray:
    """Pixels the arm covers (capsules over both links, round caps, the base plate)."""
    mask = np.zeros(shape[:2], np.uint8)
    for a, b, width in ((base, elbow, geometry["w1"]), (elbow, head, geometry["w2"])):
        cv2.line(mask, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), 1,
                 int(round(width + 2 * grow)), cv2.LINE_8)  # fmt: skip
        for end in (a, b):
            cv2.circle(mask, tuple(np.round(end).astype(int)), int(round(width / 2 + grow)), 1, -1)
    cv2.circle(
        mask, tuple(np.round(base).astype(int)), int(round(geometry["plate_r"] + grow)), 1, -1
    )
    cv2.circle(
        mask, tuple(np.round(elbow).astype(int)), int(round(geometry["elbow_r"] + grow)), 1, -1
    )
    return mask > 0


# ---- motion
def route(start, goal, obstacles: list, half: tuple, margin: float, area: tuple) -> np.ndarray:
    """Shortest straight-edged way round the inflated obstacle boxes; ``(n, 2)`` corners.

    Corners that would put the carried box off the clear table ``area`` are not used.
    """
    boxes = [(cx - ow - half[0] - margin, cy - oh - half[1] - margin,
              cx + ow + half[0] + margin, cy + oh + half[1] + margin)
             for cx, cy, ow, oh in obstacles]  # fmt: skip

    def clear(a, b) -> bool:
        for t in np.linspace(0.0, 1.0, max(int(np.hypot(*(b - a)) / 3), 2)):
            x, y = a + (b - a) * t
            if any(x0 + 0.5 < x < x1 - 0.5 and y0 + 0.5 < y < y1 - 0.5 for x0, y0, x1, y1 in boxes):
                return False
        return True

    nodes = [np.asarray(start, float), np.asarray(goal, float)]
    ax0, ay0, ax1, ay1 = area
    for x0, y0, x1, y1 in boxes:
        for corner in ((x0 - 1, y0 - 1), (x1 + 1, y0 - 1), (x0 - 1, y1 + 1), (x1 + 1, y1 + 1)):
            if (
                ax0 + half[0] <= corner[0] <= ax1 - half[0]
                and ay0 + half[1] <= corner[1] <= ay1 - half[1]
            ):
                nodes.append(np.array(corner))
    best = {0: 0.0}
    came: dict[int, int] = {}
    queue = [(0.0, 0)]
    while queue:
        cost, i = heapq.heappop(queue)
        if i == 1:
            break
        if cost > best.get(i, np.inf):
            continue
        for j in range(len(nodes)):
            if j == i or not clear(nodes[i], nodes[j]):
                continue
            new = cost + float(np.hypot(*(nodes[i] - nodes[j])))
            if new < best.get(j, np.inf):
                best[j], came[j] = new, i
                heapq.heappush(queue, (new, j))
    if 1 not in best:
        raise RuntimeError("no way round the other containers")
    chain, i = [1], 1
    while i != 0:
        i = came[i]
        chain.append(i)
    return np.array([nodes[k] for k in reversed(chain)])


def smoothed(corners: np.ndarray, cut: float = 26.0) -> np.ndarray:
    """Round each corner of a polyline with a short quadratic curve, keeping its two ends."""
    if len(corners) < 3:
        return corners.copy()
    out = [corners[0]]
    for a, b, c in zip(corners[:-2], corners[1:-1], corners[2:]):
        t = min(cut, np.hypot(*(a - b)) / 2, np.hypot(*(c - b)) / 2)
        p0 = b + (a - b) / np.hypot(*(a - b)) * t
        p2 = b + (c - b) / np.hypot(*(c - b)) * t
        for u in np.linspace(0.0, 1.0, 13):
            out.append((1 - u) ** 2 * p0 + 2 * u * (1 - u) * b + u * u * p2)
    out.append(corners[-1])
    return np.array(out)


def along(path: np.ndarray, fraction: np.ndarray) -> np.ndarray:
    """Points at ``fraction`` (0-1) of the arc length of a polyline."""
    steps = np.hypot(*np.diff(path, axis=0).T)
    arc = np.concatenate([[0.0], np.cumsum(steps)])
    wanted = np.asarray(fraction) * arc[-1]
    return np.stack([np.interp(wanted, arc, path[:, 0]), np.interp(wanted, arc, path[:, 1])], 1)


def clearance(path: np.ndarray, obstacles: list, half: tuple) -> float:
    """How far (px) a carried box stays clear of the obstacle boxes along ``path`` (<0: overlap)."""
    worst = np.inf
    for cx, cy, ow, oh in obstacles:
        gap_x = np.abs(path[:, 0] - cx) - ow - half[0]
        gap_y = np.abs(path[:, 1] - cy) - oh - half[1]
        worst = min(worst, float(np.maximum(gap_x, gap_y).min()))
    return worst


def carry_path(start, goal, obstacles: list, half: tuple, area: tuple) -> np.ndarray:
    """A smooth way for the carried container that keeps 4 px clear of every other container."""
    for margin in (10.0, 14.0, 20.0, 28.0, 38.0):
        path = smoothed(route(start, goal, obstacles, half, margin, area))
        dense = along(path, np.linspace(0, 1, 400))
        if not obstacles or clearance(dense, obstacles, half) >= 4.0:
            return path
    raise RuntimeError("cannot carry a container clear of the others")


def carries_feasible(starts, ends, halves, area: tuple, fixed: list) -> bool:
    """Whether every container can be carried to its outline clear of the others, in order."""
    position = {i: np.asarray(starts[i], float) for i in range(len(starts))}
    for i in range(len(starts)):
        others = [(*position[j], *halves[j]) for j in position if j != i] + fixed
        try:
            carry_path(starts[i], ends[i], others, halves[i], area)
        except RuntimeError:
            return False
        position[i] = np.asarray(ends[i], float)
    return True


def timeline(order: list, starts, ends, halves, park, area: tuple, fixed: list,
             release: int = RELEASE) -> dict:  # fmt: skip
    """Head, held container and every container's centre, frame by frame."""
    position = {i: np.asarray(starts[i], float) for i in order}
    segments, current = (
        [("hold", np.asarray(park, float), START_HOLD, None)],
        np.asarray(park, float),
    )
    for i in order:
        segments.append(("move", np.array([current, starts[i]], float), None, None))
        segments.append(("hold", np.asarray(starts[i], float), GRIP, None))
        others = [(*position[j], *halves[j]) for j in order if j != i] + fixed
        path = carry_path(starts[i], ends[i], others, halves[i], area)
        segments.append(("carry", path, None, i))
        segments.append(("hold", np.asarray(ends[i], float), release, None))
        position[i] = np.asarray(ends[i], float)
        current = np.asarray(ends[i], float)
    segments.append(("move", np.array([current, park], float), None, None))
    moving = [k for k, s in enumerate(segments) if s[0] != "hold"]
    lengths = [float(np.hypot(*np.diff(segments[k][1], axis=0).T).sum()) for k in moving]
    budget = FRAMES - END_HOLD - sum(s[2] for s in segments if s[0] == "hold")
    frames = [max(MIN_MOVE, int(round(budget * v / sum(lengths)))) for v in lengths]
    while sum(frames) != budget:  # shave or pad the longest move
        k = int(np.argmax(frames)) if sum(frames) > budget else int(np.argmax(lengths))
        frames[k] += -1 if sum(frames) > budget else 1
    count = dict(zip(moving, frames))
    heads, held, lift = [], [], []
    for k, (kind, path, hold, who) in enumerate(segments):
        if kind == "hold":
            heads += [path] * hold
            held += [-1] * hold
            lift += [0.0] * hold
            continue
        n = count[k]
        u = (np.arange(1, n + 1)) / n
        heads += list(along(path, restage.ease(u)))
        held += [-1 if who is None else who] * n
        lift += [0.0 if who is None else float(min(1.0, u_ / 0.25, (1 - u_) / 0.25 + 1e-9))
                 for u_ in restage.ease(u)]  # fmt: skip
    while len(heads) < FRAMES:
        heads.append(np.asarray(park, float))
        held.append(-1)
        lift.append(0.0)
    heads = np.array(heads[:FRAMES])
    centres = np.zeros((FRAMES, len(order), 2))
    for f in range(FRAMES):
        for slot, i in enumerate(order):
            if held[f] == i:
                centres[f, slot] = heads[f]
            else:  # not yet carried: at its start; already carried: at its outline
                done = any(held[g] == i for g in range(f)) and held[f] != i
                centres[f, slot] = ends[i] if done else starts[i]
    return {"heads": heads, "held": held, "lift": lift, "centres": centres,
            "moves": {str(k): int(v) for k, v in count.items()}}  # fmt: skip


def find_park(base, geometry: dict, side: int, avoid: np.ndarray, area, shape) -> np.ndarray:
    """A head position where the whole arm clears ``avoid`` and stays on the table."""
    x0, y0, x1, y1 = area
    best, best_cost = None, np.inf
    l1, l2 = geometry["l1"], geometry["l2"]
    for y in range(int(y0), int(y1), 10):
        for x in range(int(x0), int(x1), 10):
            head = np.array([x, y], float)
            d = float(np.hypot(*(head - base)))
            if not (60.0 <= d <= l1 + l2 - 20):
                continue
            elbow = inverse_kinematics(base, head, (l1, l2), side)
            mask = arm_mask(shape, base, elbow, head, geometry, grow=8.0)
            if (mask & avoid).any() or not inside(mask, area, 18):
                continue
            cost = d  # shortest head reach: the arm stays folded
            if cost < best_cost:
                best, best_cost = head, cost
    if best is None:
        raise RuntimeError("no parking place clears the containers and outlines")
    return best


def inside(mask: np.ndarray, area, tolerance: float) -> bool:
    """Whether every pixel of ``mask`` lies in the table's clear area (give or take)."""
    x0, y0, x1, y1 = area
    ys, xs = np.nonzero(mask)
    return bool(
        xs.min() >= x0 - tolerance and xs.max() <= x1 + tolerance
        and ys.min() >= y0 - tolerance and ys.max() <= y1 + tolerance
    )  # fmt: skip


def arm_geometry(base: np.ndarray, points: list) -> tuple[float, dict]:
    """Scale of the photographed arm that just reaches the farthest of ``points``, and sizes."""
    reach = max(float(np.hypot(*(np.array(p) - base))) for p in points)
    k = reach / REACH_USE / (HEAD_X - BASE_X)  # arm pixels per photographed pixel
    return k, {
        "l1": (ELBOW_X - BASE_X) * k, "l2": (HEAD_X - ELBOW_X) * k,
        "w1": 2 * HALF1 * k, "w2": 2 * HALF2 * k, "plate_r": BASE_R * 1.18 * k,
        "elbow_r": ELBOW_R * k, "cup_r": 70.0 * k,
    }  # fmt: skip


def excursion(point, radius: float, area: tuple) -> float:
    """How far (px) a disc of ``radius`` at ``point`` lies off the clear table ``area``."""
    ax0, ay0, ax1, ay1 = area
    return (max(0.0, ax0 - (point[0] - radius), (point[0] + radius) - ax1)
            + max(0.0, ay0 - (point[1] - radius), (point[1] + radius) - ay1))  # fmt: skip


def base_candidates(starts, ends, halves, area: tuple) -> list:
    """Base places between the two areas (the far or near edge of the table if all else is equal).

    Each is ``(cost, base, side)``: the cost is how far the elbow cap and head stray off the clear
    table (and a little for the arm's size) along straight runs between the containers, for the
    elbow ``side`` that does best; the plate must lie on the table clear of every container.
    """
    ax0, ay0, ax1, ay1 = area
    left = max(s[0] + h[0] for s, h in zip(starts, halves))  # the cluster's right edge
    right = min(e[0] - h[0] for e, h in zip(ends, halves))  # the outlines' left edge
    runs = []
    for i in range(len(starts)):
        if i:
            runs += [np.asarray(ends[i - 1]) * (1 - u) + np.asarray(starts[i]) * u
                     for u in np.linspace(0.0, 1.0, 6)]  # fmt: skip
        runs += [np.asarray(starts[i]) * (1 - u) + np.asarray(ends[i]) * u
                 for u in np.linspace(0.0, 1.0, 8)]  # fmt: skip
    rows = list(range(int(ay0), int(ay1), 12))
    found = []
    for by in rows:
        for bx in range(int(left), int(right) + 1, 12):
            base = np.array([bx, by], float)
            k, g = arm_geometry(base, [*starts, *ends])
            pr = g["plate_r"]
            if not (ax0 + pr <= bx <= ax1 - pr and ay0 + pr - 8 <= by <= ay1 - pr + 8):
                continue
            gaps = [np.hypot(max(abs(bx - c[0]) - h[0], 0.0), max(abs(by - c[1]) - h[1], 0.0))
                    for c, h in zip([*starts, *ends], [*halves, *halves])]  # fmt: skip
            if min(gaps) < pr + 14:  # the plate stands clear of containers and outlines
                continue
            for side in (1, -1):
                cost = 0.2 * (g["l1"] + g["l2"]) + 0.1 * min(by - ay0, ay1 - by)  # near an edge
                ok = True
                for head in runs:
                    d = float(np.hypot(*(head - base)))
                    if d < abs(g["l1"] - g["l2"]) + 30 or d > g["l1"] + g["l2"] - 8:
                        ok = False
                        break
                    elbow = inverse_kinematics(base, head, (g["l1"], g["l2"]), side)
                    cost += excursion(elbow, g["elbow_r"], area) + excursion(head, g["cup_r"], area)
                    cost += 4 * excursion(
                        elbow, g["elbow_r"], (0, 0, restage.SIZE[0], restage.SIZE[1])
                    )
                if ok:
                    found.append((cost, base, side))
    return sorted(found, key=lambda c: c[0])


# ---- the build
def build(sample: str, sprites: dict[float, list], arm_cache: dict) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-64/{sample}"
    spec = SAMPLES[sample]
    folder = restage.item_dir(item) / "design"
    plate_photo = cv2.imread(str(folder / "plate.png"))
    shape = plate_photo.shape
    base_img = plate_photo.astype(np.float32)
    boxes = sprites[spec["s"]]
    found = animals(sample)
    by_quadrant = {v["quadrant"]: name for name, v in found.items()}
    order = list(range(4))  # outline order TL, TR, BL, BR; slot i is the container of that outline
    names = [by_quadrant[q] for q in QUADRANTS]
    kinds = [spec["pieces"][n] for n in names]
    tone = spec.get("tone", 1.0)  # the photographs are lit brighter than a dark table
    sprite = [dict(boxes[k], bgr=(boxes[k]["bgr"] * tone).astype(np.uint8)) for k in kinds]
    halves = [(s_["size"][0] / 2, s_["size"][1] / 2) for s_ in sprite]
    columns, rows = spec["grid"]
    ends = [(columns[q % 2], rows[q // 2]) for q in range(4)]
    abstract = np.array([found[n]["start"] for n in names], float)
    x0, y0, x1, y1 = spec["cluster"]
    unit = (abstract - abstract.min(axis=0)) / np.maximum(np.ptp(abstract, axis=0), 1.0)
    mapped = np.array([x0, y0]) + unit * np.array([x1 - x0, y1 - y0])
    chosen = None
    for starts in arrangements(mapped, halves, (x0, y0, x1, y1), 26.0):
        avoid = np.zeros(shape[:2], bool)
        for slot in order:
            for centre in (starts[slot], ends[slot]):
                w, h = sprite[slot]["size"]
                cx, cy = int(centre[0]), int(centre[1])
                avoid[max(cy - h // 2 - 10, 0) : cy + h // 2 + 10, max(cx - w // 2 - 10, 0) :
                      cx + w // 2 + 10] = True  # fmt: skip
        for cost, base, side in base_candidates(starts, ends, halves, spec["area"])[:14]:
            k, geometry = arm_geometry(base, [*starts, *ends])
            fixed = [(*base, geometry["plate_r"], geometry["plate_r"])]  # the base: no way through
            if not carries_feasible(starts, ends, halves, spec["area"], fixed):
                continue
            try:
                park = find_park(base, geometry, side, avoid, spec["area"], shape)
            except RuntimeError:
                continue
            chosen = (starts, base, side, k, geometry, fixed, park, cost)
            break
        if chosen:
            break
    if not chosen:
        raise RuntimeError(f"{item}: no arrangement, base and elbow side let the arm do it")
    starts, base, side, k, geometry, fixed, park, cost = chosen
    key = round(k, 4)
    if key not in arm_cache:
        arm_cache[key] = arm_sprites(k)
    arm = arm_cache[key]
    lengths = (geometry["l1"], geometry["l2"])
    # painted outlines, one per container, under everything
    for slot in order:
        outline(base_img, sprite[slot], ends[slot], seed=int(sample) * 10 + slot)
    release = PARTS_RELEASE if sample in IN_PARTS else RELEASE
    run = timeline(order, starts, ends, halves, park, spec["area"], fixed, release)
    elbows = np.array([inverse_kinematics(base, h, lengths, side) for h in run["heads"]])
    outside = 0.0  # how far (px, summed over frames) the elbow cap and head stray off the table
    for e, h in zip(elbows, run["heads"]):
        outside += excursion(e, geometry["elbow_r"], spec["area"])
        outside += excursion(h, geometry["cup_r"], spec["area"])
    tried = {"elbow_side": side, "straying_px_per_frame": round(outside / FRAMES, 1)}
    heads = run["heads"]
    frames = []
    for f in range(FRAMES):
        frame = base_img.copy()
        for slot in order:
            lifted = run["lift"][f] if run["held"][f] == slot else 0.0
            bgr, alpha = restage.placed(sprite[slot], run["centres"][f, slot], 0.0, 1.0, shape)
            frame = restage.shadow(frame, alpha, (4 + int(round(5 * lifted)),
                                                  6 + int(round(8 * lifted))),
                                   3.5 + 3.0 * lifted, 0.45)  # fmt: skip
            frame = restage.over(frame, bgr, alpha)
        base_xy, elbow, head = base, elbows[f], heads[f]
        a1 = -np.degrees(np.arctan2(*(elbow - base_xy)[::-1]))
        a2 = -np.degrees(np.arctan2(*(head - elbow)[::-1]))
        layers = [
            (arm["plate"], base_xy, 0.0), (arm["link1"], base_xy, a1),
            (arm["link2"], elbow, a2), (arm["elbow"], elbow, 0.0), (arm["base"], base_xy, 0.0),
        ]  # fmt: skip
        placed_layers = [restage.placed(s_, c, a, 1.0, shape) for s_, c, a in layers]
        union = np.maximum.reduce([a for _, a in placed_layers])
        frame = restage.shadow(frame, union, (10, 15), 8.0, 0.42)
        for bgr, alpha in placed_layers:
            frame = restage.over(frame, bgr, alpha)
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    request = {"prompt": PROMPT, "references": ["first.png", "last.png"], "duration_s": DURATION_S}
    if sample in IN_PARTS:
        # polished one pick-and-place at a time (restage.polish): cut in the middle of each
        # release pause, where nothing moves
        held = run["held"]
        drops = [k for k in range(1, len(held)) if held[k - 1] != -1 and held[k] == -1]
        request.update(prompt=PROMPT_PART, cuts=[k + release // 2 for k in drops])
    restage.write_design(item, frames, request)
    report = {
        "item": item,
        "fps": restage.FPS,
        "frames": FRAMES,
        "base": [round(float(v), 1) for v in base],
        "link_lengths": [round(v, 1) for v in lengths],
        "arm": {key_: round(float(v), 1) for key_, v in geometry.items()},
        "elbow_side": side,
        "park": [round(float(v), 1) for v in park],
        "area": list(spec["area"]),
        "heads": np.round(heads, 1).tolist(),
        "elbows": np.round(elbows, 1).tolist(),
        "held": run["held"],
        "move_frames": run["moves"],
        "containers": [],
    }
    for slot in order:
        footprint = f"footprint{slot}.png"
        cv2.imwrite(str(folder / footprint), np.round(sprite[slot]["alpha"] * 255).astype(np.uint8))
        report["containers"].append({
            "order": slot,
            "animal": names[slot],
            "container": NAMES[kinds[slot]],
            "cutout_index": CUTOUT_OF[kinds[slot]],
            "outline": QUADRANTS[slot],
            "start": [round(float(v), 1) for v in starts[slot]],
            "end": [round(float(v), 1) for v in ends[slot]],
            "size": sprite[slot]["size"],
            "footprint": footprint,
            "centres": np.round(run["centres"][:, slot], 1).tolist(),
        })  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    report["_outside"] = tried
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    samples = sys.argv[1:] or sorted(SAMPLES)
    sprites = {s: container_sprites(s) for s in {SAMPLES[n]["s"] for n in samples}}
    arm_cache: dict = {}
    for sample in samples:
        r = build(sample, sprites, arm_cache)
        print(
            r["item"],
            "containers",
            [(c["outline"], c["animal"], c["container"]) for c in r["containers"]],
            "side",
            r["elbow_side"],
            "park",
            r["park"],
            "links",
            r["link_lengths"],
            "moves",
            r["move_frames"],
            "base",
            r["base"],
            "strays",
            r["_outside"],
        )


if __name__ == "__main__":
    main()
