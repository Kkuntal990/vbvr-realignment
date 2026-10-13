"""G-15 / G-16 re-staged: an off-road 4x4 drives the abstract route over a real driving ground.

One builder for both grid families (a 10x10 grid, a disc that walks a shortest route to a red
cell): G-15 (blue start, black-X obstacles) and G-16 (green start, blue blocks the route must
visit). The cells are read from each abstract first frame by colour and the route, cell by cell,
from the abstract clip's disc (tracked frame by frame). The grid becomes the middle 680x680 px of
a 1280x720 aerial photograph of a driving ground (never drawn: only what stands on it shows where
the cells are): a boulder, log or tyre stack on every X cell (photographed from above on green and
cut out), ground mats (tarpaulins) for the start, the end and, in G-16, the blue blocks. The empty
scene is settled by one image-model edit (accepted only if nothing moved, else the pasted scene
stays), and a photographed 4x4 drives the route over it: parked on the start mat, cell centre to
cell centre, each corner a tight quarter turn, each reversal (G-16 turns round on a blue block) a
small U-turn, ending on the red mat. Writes the scene, the composite, its end frames, the route
report (``design/composite.json``) and the polish request of each sample.

Run from the worktree root (items are ``G-15/00000``; none given: all ten). ``jobs settle2`` and
``settle3`` are the second and third tries, only for scenes no earlier try was accepted; ``build
--scene --own`` forgets the settled tries and keeps the pasted scene:

    export PYTHONPATH=src
    B=scripts/omni_photoreal/restage/g15_offroad.py
    .venv/bin/python $B jobs assets A.json         # shelf of cut-out sheets and 4x4 photographs
    .venv/bin/python $B jobs scenes S.json         # the ten bare driving grounds
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs A.json
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs S.json
    .venv/bin/python $B build --scene              # pasted scenes (scene_own.png)
    .venv/bin/python $B jobs settle T.json         # the image-model edit of each pasted scene
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs T.json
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

BENCH = Path(__file__).resolve().parents[3] / "outputs/bench500/vbvr-bench/In-Domain_50"
FOLDER = {
    "G-15": "G-15_grid_avoid_obstacles_data-generator",
    "G-16": "G-16_grid_go_through_block_data-generator",
}
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
CELLS = 10
CELL = 68.0  # px; the grid is the middle 680 px square of the 1280x720 frame
SIDE = CELL * CELLS
LEFT = (restage.SIZE[0] - SIDE) / 2
TOP = (restage.SIZE[1] - SIDE) / 2
ABSTRACT = 1024.0 / CELLS  # px per cell of the abstract frames

# Seconds the car stands still at the start and at the end, ramp time of its speed, and the
# drive time the brief gives per cell (the clip is at least 5 s and at most 10 s).
START_HOLD_S, END_HOLD_S, RAMP_S = 0.4, 0.8, 0.35
PER_CELL_S, MIN_S, MAX_S = 0.22, 5.0, 10.0
CAR_LENGTH = 0.9  # in cells
OBSTACLE = 0.85  # boulder, log or tyre stack: longest side in cells
MAT = 0.9  # start and end mats: side in cells
BLOCK = (0.85, 0.55)  # blue checkpoint mat (G-16): width and height in cells
FILLET = 0.5  # corner radius in cells (the most that stays inside the two cells)
CORNER_SPEED = 0.6  # share of the straight speed in a corner and in a U-turn
BUSY = 18.0  # high-pass std of grey levels above which a bare cell is scenery, not open ground
UTURN = 0.2  # radius of the U-turn's half circle in cells
# G-16/00000 turns round next to the red mat, with two blue mats beside it: six draws of the slow
# U-turn each lost the car, doubled it or stopped it a cell short, while the quick one (a half
# circle of 0.12 cell at 0.6 of the straight speed, 0.15 s round) was kept in draw 2.
UTURN_QUICK = ("G-16/00000",)
UTURN_SPEED = 0.25  # share of the straight speed at the middle of a U-turn (about 0.3 s round)
LOOK = 6.0  # px either side of the car along the route that give its heading

# The sun side asked of the image model (it mostly ignored it: nearly every photograph came back
# lit from the right) and where the sun really is in each photograph: the unit vector the shadows
# fall along (image axes), read off the shadows of its trees, fences and stacks.
SUN_ASKED = {
    "G-15/00000": (0.70, 0.71),
    "G-15/00001": (-0.70, 0.71),
    "G-15/00002": (0.80, 0.60),
    "G-15/00003": (-0.60, 0.80),
    "G-15/00004": (0.60, 0.80),
    "G-16/00000": (0.70, 0.71),
    "G-16/00001": (-0.70, 0.71),
    "G-16/00002": (0.80, 0.60),
    "G-16/00003": (-0.60, 0.80),
    "G-16/00004": (0.60, 0.80),
}
SUN = {
    "G-15/00000": (-0.80, 0.60),
    "G-15/00001": (-0.95, 0.30),
    "G-15/00002": (-0.60, 0.80),
    "G-15/00003": (-0.90, 0.40),
    "G-15/00004": (-0.85, 0.50),
    "G-16/00000": (-0.80, 0.60),
    "G-16/00001": (-0.90, 0.40),
    "G-16/00002": (-0.97, 0.20),
    "G-16/00003": (-0.70, 0.70),
    "G-16/00004": (-0.90, 0.40),
}

# The photographs differ in how low the sun is: a long shadow (the quarry's fence posts) is the
# car's shadow times this. Omni lengthened the car's short shadow on G-16/00002 to the photograph's
# own (both draws: the car's changed area 1.4 to 1.6 times the composite's), so the composite
# draws it at that length.
SHADOW_SCALE = {"G-16/00002": 3.0}

PLACES = {
    "desert": "a flat dry desert plain: pale sandy packed earth with fine gravel and faint old "
    "tyre tracks; at the left and right edges low dry scrub, a few bushes and a rusty wire fence",
    "quarry": "a quarry floor: flat compacted grey-brown crushed stone and dust with faint old "
    "tyre tracks; at the left and right edges low gravel banks, a stack of timber pallets and "
    "a steel fence",
    "riverbed": "a dry riverbed: flat pale cracked silt and fine gravel with old tyre tracks; at "
    "the far left and right edges rounded river stones, dry reeds and a few shrubs",
    "forest": "a wide logging landing in a pine forest: a broad flat area of bare packed brown "
    "earth with faint old tyre tracks, 60 percent of the picture's width; pine trees seen from "
    "above only in the outer fifth on the left and on the right",
    "farm": "a farm track yard: flat dry packed dirt and gravel with old tyre tracks; at the left "
    "edge a wooden fence line and round hay bales, at the right edge a corrugated shed roof and "
    "a water tank",
}
PLACE_OF = {
    "G-15/00000": "desert",
    "G-15/00001": "quarry",
    "G-15/00002": "riverbed",
    "G-15/00003": "forest",
    "G-15/00004": "farm",
    "G-16/00000": "farm",
    "G-16/00001": "desert",
    "G-16/00002": "quarry",
    "G-16/00003": "riverbed",
    "G-16/00004": "forest",
}
SUN_WORDS = {
    (0.70, 0.71): "high on the upper left of the picture, so shadows are short and fall down and "
    "to the right",
    (-0.70, 0.71): "high on the upper right of the picture, so shadows are short and fall down "
    "and to the left",
    (0.80, 0.60): "on the left of the picture, so shadows are short and fall to the right",
    (-0.60, 0.80): "high above the top right of the picture, so shadows are short and fall down "
    "and a little to the left",
    (0.60, 0.80): "high above the top left of the picture, so shadows are short and fall down "
    "and a little to the right",
}
SCENE_PROMPT = (
    "A real drone photograph looking STRAIGHT DOWN (a perfect top view, no horizon, no "
    "perspective) at {place}. Wide 16:9 picture. The whole middle of the picture, from its top "
    "edge to its bottom edge and from a quarter to three quarters of its width, is one open, "
    "empty, flat stretch of ground with nothing on it: no rocks, no plants, no vehicles, no "
    "people, no objects, no marks except faint old tyre tracks. It is open from 20 percent to 80 "
    "percent of the picture's width. All scenery is in the outer fifth of the picture on the "
    "left and on the right. The sun is {sun}. Sharp, natural "
    "colour, high resolution, no text."
)
SHEET_PROMPT = (
    "A product photograph looking straight down from directly above at {count} separate {what}, "
    "laid out in two rows with clear space between them: none touching, none cropped. {detail} "
    "Each one is seen from directly above (the top view only), and they are all about the same "
    "size, about a hand's width across. They lie on a perfectly flat, uniform, bright pure green "
    "(#00FF00) background with flat even light and no shadows; no object is green. Nothing else "
    "in the picture, no text."
)
SHEETS = {
    "g15_rocks_a": dict(
        count="ten",
        what="boulders and rock piles",
        detail="Rough grey granite boulders, brown sandstone blocks and one small pile of three "
        "or four stones.",
    ),
    "g15_rocks_b": dict(
        count="ten",
        what="boulders and rock piles",
        detail="Dark basalt boulders, pale limestone rocks, rust-coloured rocks and a small pile "
        "of stones.",
    ),
    "g15_rocks_c": dict(
        count="ten",
        what="obstacles for an off-road driving course",
        detail="Three weathered cut tree trunks lying down, three short stacks of old car tyres "
        "(each seen from above as a round black ring with a hole), and four rocks.",
    ),
}
CAR_PROMPT = (
    "A product photograph looking straight down from directly above (a perfect top view, the "
    "camera pointing exactly at the ground) at one real off-road 4x4 vehicle: {car}. It is seen "
    "entirely from above, so only its roof, bonnet, rear, spare wheel and the tops of its black "
    "tyres show. The vehicle points to the right, its bonnet at the right, and it is entirely "
    "inside the picture. It sits alone in the centre on a perfectly flat, uniform, bright pure "
    "blue (#0000FF) background with flat even light and no shadows. Nothing else in the picture."
)
CARS = {
    "g15_car_yellow_a": "a sand-yellow Jeep Wrangler-style 4x4 with a black roof rack and a "
    "spare wheel on its rear",
    "g15_car_yellow_b": "a sand-yellow Land Rover Defender-style 4x4 with a black roof rack and "
    "a spare wheel on its bonnet",
    "g15_car_orange_a": "an orange Toyota Land Cruiser-style 4x4 with a black roof rack and a "
    "spare wheel on its rear",
    "g15_car_orange_b": "an orange Suzuki Jimny-style 4x4 with a black roof rack and a spare "
    "wheel on its rear",
}
# The car sheet used for each family (chosen after looking at the photographs).
CAR_SHEET = {"G-15": "g15_car_yellow_b", "G-16": "g15_car_orange_a"}
SHEET_FILES = ("g15_rocks_a", "g15_rocks_b", "g15_rocks_c")


def items() -> list[str]:
    """Every item of both families."""
    return [f"{family}/{sample}" for family in FOLDER for sample in SAMPLES]


def design_dir(item: str) -> Path:
    """The design folder of an item."""
    return restage.item_dir(item) / "design"


def asset(name: str) -> Path:
    """A shared asset of the run (cut-out sheets, car photographs)."""
    return restage.RUN / "assets" / f"{name}.png"


# ---- jobs
def jobs(stage: str, path: Path) -> None:
    """Write the photograph jobs of one stage: ``assets``, ``scenes`` or ``settle``."""
    todo: list[dict] = []
    if stage == "assets":
        for name, spec in SHEETS.items():
            todo.append({"out": str(asset(name)), "aspect": "16:9",
                         "prompt": SHEET_PROMPT.format(**spec)})  # fmt: skip
        for name, car in CARS.items():
            todo.append({"out": str(asset(name)), "aspect": "1:1",
                         "prompt": CAR_PROMPT.format(car=car)})  # fmt: skip
    elif stage == "scenes":
        for item in items():
            todo.append({
                "out": str(design_dir(item) / "bare.png"), "size": list(restage.SIZE),
                "aspect": "16:9",
                "prompt": SCENE_PROMPT.format(place=PLACES[PLACE_OF[item]],
                                              sun=SUN_WORDS[SUN_ASKED[item]]),
            })  # fmt: skip
    else:  # settle, settle2, settle3: the n-th try, only for scenes no earlier try was accepted
        number = int(stage[6:] or 1)
        for item in items():
            folder = design_dir(item)
            saved = folder / "scene.json"
            if number > 1 and (
                not saved.exists() or json.loads(saved.read_text())["report"]["scene"] == "settled"
            ):
                continue
            todo.append({
                "out": str(folder / SETTLED[number - 1]),
                "sources": [str(folder / "scene_own.png")],
                "size": list(restage.SIZE), "aspect": "16:9", "prompt": SETTLE_PROMPT,
            })  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


SETTLED = ("scene_settled.png", "scene_settled2.png", "scene_settled3.png")
SETTLE_PROMPT = (
    "Make this one real aerial photograph, looking straight down: settle every rock and mat "
    "into the ground with natural contact shadows and a little dust. Keep every rock and every "
    "mat exactly where it is, at its size and colour; add nothing and remove nothing."
)


# ---- reading the abstract task
def centre_of(cell: tuple[int, int]) -> np.ndarray:
    """Pixel centre (x, y) of a grid cell (row, col) in the 1280x720 frame."""
    return np.array([LEFT + (cell[1] + 0.5) * CELL, TOP + (cell[0] + 0.5) * CELL])


def colour_of(frame: np.ndarray, r: int, c: int) -> str:
    """What fills a cell of an abstract frame: blue, green, red, an X (obstacle) or nothing."""
    y0, x0 = int(r * ABSTRACT), int(c * ABSTRACT)
    b, g, red = frame[y0 + 8 : y0 + 16, x0 + 8 : x0 + 16].reshape(-1, 3).mean(axis=0)
    if b > 200 and red < 60 and g < 140:
        return "blue"
    if g > 150 and b < 70 and red < 70:
        return "green"
    if red > 200 and g < 110 and b < 110:
        return "red"
    inner = frame[y0 + 20 : y0 + 82, x0 + 20 : x0 + 82]
    return "x" if (inner.max(axis=2) < 80).sum() > 150 else ""


def disc_cells(family: str, video: Path) -> list[tuple[int, int]]:
    """The cells the abstract clip's disc visits, in order (tracked frame by frame by colour)."""
    low, high = (20, 30) if family == "G-15" else (14, 22)  # yellow, orange (OpenCV hue)
    capture = cv2.VideoCapture(str(video))
    cells: list[tuple[int, int]] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = (hsv[..., 0] >= low) & (hsv[..., 0] <= high) & (hsv[..., 1] > 200)
        ys, xs = np.nonzero(mask & (hsv[..., 2] > 200))
        if len(xs) > 50:
            cell = (int(ys.mean() // ABSTRACT), int(xs.mean() // ABSTRACT))
            if not cells or cells[-1] != cell:
                cells.append(cell)
    return cells


def shortest(blocked: set, start: tuple, goal: tuple) -> int:
    """Length (moves) of the shortest 4-neighbour route around ``blocked`` cells."""
    seen, queue = {start: 0}, deque([start])
    while queue:
        here = queue.popleft()
        if here == goal:
            return seen[here]
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            there = (here[0] + dr, here[1] + dc)
            if 0 <= there[0] < CELLS and 0 <= there[1] < CELLS and there not in blocked | set(seen):
                seen[there] = seen[here] + 1
                queue.append(there)
    return -1


def read(item: str) -> dict:
    """Start, end, obstacle or checkpoint cells and the route (row, col) of one abstract sample."""
    family, sample = item.split("/")
    folder = BENCH / FOLDER[family] / sample
    frame = cv2.imread(str(folder / "first_frame.png"))
    found: dict[str, list[tuple[int, int]]] = {"blue": [], "green": [], "red": [], "x": []}
    for r in range(CELLS):
        for c in range(CELLS):
            kind = colour_of(frame, r, c)
            if kind:
                found[kind].append((r, c))
    route = disc_cells(family, folder / "ground_truth.mp4")
    start, end = route[0], route[-1]
    if family == "G-15":
        marks = {"start": found["blue"], "end": found["red"]}
        blocks, obstacles = [], found["x"]
    else:
        marks = {"start": found["green"], "end": found["red"]}
        blocks, obstacles = found["blue"], []
    problems = []
    if marks["start"] != [start] or marks["end"] != [end]:
        problems.append(f"start/end cells {marks} differ from the clip's {start} -> {end}")
    if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1 for a, b in zip(route, route[1:])):
        problems.append("a step of the clip is not one cell")
    if set(route) & set(obstacles):
        problems.append("the clip's route enters an obstacle")
    if blocks and not set(blocks) <= set(route):
        problems.append("a blue block is not on the clip's route")
    if family == "G-15" and len(route) - 1 != shortest(set(obstacles), start, end):
        problems.append("the clip's route is not the shortest")
    return {"item": item, "family": family, "start": start, "end": end, "obstacles": obstacles,
            "checkpoints": blocks, "route": route, "problems": problems}  # fmt: skip


# ---- the route as a path
def fillet(points: list[np.ndarray], radius: float) -> list[tuple[float, float, bool, float]]:
    """A polyline with every corner replaced by a circular arc: (x, y, in_a_corner, 1) points.

    The arc touches both segments at the same distance from the corner, at most the radius and
    at most half the shorter segment, so consecutive corners one cell apart meet tangentially
    and the car stays inside the two cells it turns between (radius 0.5 cell, a quarter turn).
    """
    out = [(float(points[0][0]), float(points[0][1]), False, 1.0)]
    for before, corner, after in zip(points, points[1:], points[2:]):
        d_in, d_out = corner - before, after - corner
        short = min(np.linalg.norm(d_in), np.linalg.norm(d_out))
        d_in, d_out = d_in / np.linalg.norm(d_in), d_out / np.linalg.norm(d_out)
        angle = float(np.arccos(np.clip(d_in @ d_out, -1.0, 1.0)))
        if angle < 0.02:
            out.append((float(corner[0]), float(corner[1]), False, 1.0))
            continue
        reach = min(radius * np.tan(angle / 2), short / 2)
        r = reach / np.tan(angle / 2)
        side = 1.0 if d_in[0] * d_out[1] - d_in[1] * d_out[0] > 0 else -1.0
        centre = corner - d_in * reach + side * np.array([-d_in[1], d_in[0]]) * r
        a0 = np.arctan2(*(corner - d_in * reach - centre)[::-1])
        for u in np.linspace(0.0, angle, 24):
            p = centre + r * np.array([np.cos(a0 + side * u), np.sin(a0 + side * u)])
            out.append((float(p[0]), float(p[1]), True, 1.0))
    out.append((float(points[-1][0]), float(points[-1][1]), False, 1.0))
    return out


def hairpin(
    corner: np.ndarray, d: np.ndarray, away: np.ndarray, quick: bool = False
) -> list[tuple[float, float, bool, float]]:
    """A U-turn at ``corner`` (arriving along ``d``): a half circle, then a smooth return lane.

    The car swings round on a half circle of ``UTURN`` cells (heading turns 180 degrees while it
    keeps moving) and ends 2 x ``UTURN`` to one side of the way in, towards ``away``; the offset
    dies out over the next cell in a cosine S-curve, so the heading stays continuous. The fourth
    value of a point is its share of the straight speed: down to ``UTURN_SPEED`` mid-turn. A
    ``quick`` turn is a half circle of 0.12 cell at the corner speed.
    """
    rho = (0.12 if quick else UTURN) * CELL
    n = np.array([-d[1], d[0]])
    if (corner + n * CELL / 2 - away) @ (corner + n * CELL / 2 - away) > (
        corner - n * CELL / 2 - away
    ) @ (corner - n * CELL / 2 - away):
        n = -n
    out = []
    for theta in np.linspace(0.0, np.pi, 40):
        p = corner + rho * n - rho * n * np.cos(theta) + rho * d * np.sin(theta)
        slow = 1 - (1 - UTURN_SPEED) * float(np.sin(theta))
        out.append((float(p[0]), float(p[1]), quick, 1.0 if quick else slow))
    end = corner + 2 * rho * n
    for u in np.linspace(0.0, 1.0, 40)[1:]:
        p = end - d * CELL * u - 2 * rho * n * float(restage.ease(u))
        out.append((float(p[0]), float(p[1]), False, 1.0))
    return out


def path_of(route: list[tuple[int, int]], quick: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Dense path (every half pixel) of a route of cells, and the car's share of straight speed."""
    centres = [centre_of(cell) for cell in route]
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(route, route[1:])]
    cuts = [i + 1 for i, (a, b) in enumerate(zip(steps, steps[1:])) if b == (-a[0], -a[1])]
    middle = np.array([LEFT + SIDE / 2, TOP + SIDE / 2])
    sparse: list[tuple[float, float, bool, float]] = []
    first = 0
    for k, stop in enumerate(cuts + [len(route) - 1]):
        leg = centres[first : stop + 1]
        sparse += fillet(leg, FILLET * CELL) if len(leg) > 2 else [
            (float(p[0]), float(p[1]), False, 1.0) for p in leg
        ]  # fmt: skip
        if stop in cuts:
            d = centres[stop] - centres[stop - 1]
            sparse += hairpin(centres[stop], d / np.linalg.norm(d), middle, quick)
            first = stop + 1  # the hairpin's return lane ends on the next cell's centre
    xy = np.array([(x, y) for x, y, _, _ in sparse])
    flag = np.array([f for _, _, f, _ in sparse], float)
    uturn = np.array([v for _, _, _, v in sparse], float)
    length = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    keep = np.concatenate([[True], np.diff(length) > 1e-6])
    xy, flag, uturn, length = xy[keep], flag[keep], uturn[keep], length[keep]
    marks = np.arange(0.0, length[-1], 0.5)
    path = np.stack([np.interp(marks, length, xy[:, k]) for k in (0, 1)], axis=1)
    corner = np.where(np.interp(marks, length, flag) > 0.5, CORNER_SPEED, 1.0)
    return path, corner * np.interp(marks, length, uturn)


def seconds_for(moves: int) -> float:
    """Clip length: the holds, the ramps and 0.22 s a cell, at least 5 s and at most 10 s."""
    want = START_HOLD_S + END_HOLD_S + 2 * RAMP_S + PER_CELL_S * moves
    return float(min(max(np.ceil(want * 2) / 2, MIN_S), MAX_S))


def drive(count: int, path: np.ndarray, speed_of: np.ndarray) -> dict:
    """Centre and heading of the car in every frame (speed eases in and out, slower in turns).

    Still for ``START_HOLD_S``, up to speed over ``RAMP_S``, steady, down over ``RAMP_S``, still
    for ``END_HOLD_S``. In a corner the car takes ``CORNER_SPEED`` of its straight speed, in a
    U-turn less (``speed_of`` is its share at each point of the path).
    """
    t = np.arange(count) / restage.FPS
    drive_s = count / restage.FPS - START_HOLD_S - END_HOLD_S
    speed = np.clip(np.minimum(t - START_HOLD_S, START_HOLD_S + drive_s - t) / RAMP_S, 0.0, 1.0)
    covered = np.cumsum(speed)
    share = covered / covered[-1]
    virtual = np.concatenate([[0.0], np.cumsum(0.5 / speed_of[1:])])
    at = np.interp(share * virtual[-1], virtual, np.arange(len(path)))  # path index per frame

    def along(index: np.ndarray) -> np.ndarray:
        return np.stack([np.interp(index, np.arange(len(path)), path[:, k]) for k in (0, 1)], 1)

    here = along(at)
    ahead, behind = along(np.clip(at + 2 * LOOK, 0, len(path) - 1)), along(
        np.clip(at - 2 * LOOK, 0, len(path) - 1)
    )  # fmt: skip
    heading = np.degrees(np.arctan2(ahead[:, 1] - behind[:, 1], ahead[:, 0] - behind[:, 0]))
    peak = float(np.max(np.linalg.norm(np.diff(here, axis=0), axis=1)) * restage.FPS)
    return {"centres": here, "heading": heading, "peak": peak}


# ---- sprites: obstacles, mats, the car
def obstacle_pool() -> list[dict]:
    """Every boulder, log and tyre stack cut out of the photographed sheets (sheet, index)."""
    pool = []
    for name in SHEET_FILES:
        for k, sprite in enumerate(restage.cutouts(cv2.imread(str(asset(name))), 12000)):
            h, w = sprite["alpha"].shape
            if min(h, w) >= 110 and max(h, w) <= 700:
                pool.append(dict(sprite, name=f"{name}#{k}"))
    return pool


def fitted(sprite: dict, longest: float) -> dict:
    """A cut-out shrunk (area-averaged) so that its longest side is ``longest`` pixels."""
    h, w = sprite["alpha"].shape
    scale = longest / max(h, w)
    size = (max(int(round(w * scale)), 2), max(int(round(h * scale)), 2))
    return {
        "bgr": cv2.resize(sprite["bgr"], size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(sprite["alpha"], size, interpolation=cv2.INTER_AREA),
    }


def mat_sprite(colour: tuple[int, int, int], width: float, height: float, seed: int) -> dict:
    """A ground mat (a tarpaulin pegged at its corners): cloth shading, creases, hem, pegs."""
    grow, pad = 4, 12
    rng = np.random.default_rng(seed)
    w, h = int(round(width * grow)), int(round(height * grow))
    big_w, big_h = w + 2 * pad, h + 2 * pad
    light = rng.standard_normal((big_h, big_w)).astype(np.float32)
    light = cv2.GaussianBlur(light, (0, 0), 26)
    light /= light.std() + 1e-6
    weave = cv2.GaussianBlur(rng.standard_normal((big_h, big_w)).astype(np.float32), (0, 0), 0.8)
    weave /= weave.std() + 1e-6
    shade = 1.0 + 0.07 * light + 0.035 * weave
    for _ in range(3):  # creases: a dark line with a light line beside it
        a = np.array([rng.uniform(pad, pad + w), rng.uniform(pad, pad + h)])
        angle = rng.uniform(0, np.pi)
        b = a + 0.6 * max(w, h) * np.array([np.cos(angle), np.sin(angle)])
        a2 = a - 0.6 * max(w, h) * np.array([np.cos(angle), np.sin(angle)])
        dark, bright = (np.zeros((big_h, big_w), np.float32) for _ in range(2))
        cv2.line(dark, tuple(int(v) for v in a2), tuple(int(v) for v in b), 1.0, 2, cv2.LINE_AA)
        offset = np.array([-np.sin(angle), np.cos(angle)]) * 5
        cv2.line(bright, tuple(int(v) for v in a2 + offset), tuple(int(v) for v in b + offset),
                 1.0, 2, cv2.LINE_AA)  # fmt: skip
        shade -= 0.16 * cv2.GaussianBlur(dark, (0, 0), 2.5) * rng.uniform(0.6, 1.2)
        shade += 0.10 * cv2.GaussianBlur(bright, (0, 0), 3.0) * rng.uniform(0.6, 1.2)
    edge = np.zeros((big_h, big_w), np.float32)  # irregular outline: a polygon with wavy edges
    corners = np.array([[pad, pad], [pad + w, pad], [pad + w, pad + h], [pad, pad + h]], float)
    outline = []
    for p, q in zip(corners, np.roll(corners, -1, axis=0)):
        along = np.linspace(0, 1, 24, endpoint=False)
        wobble = np.convolve(rng.standard_normal(24), np.ones(5) / 5, "same") * 2.0
        normal = np.array([-(q - p)[1], (q - p)[0]]) / np.linalg.norm(q - p)
        outline += [p + (q - p) * u + normal * wv for u, wv in zip(along, wobble)]
    cv2.fillPoly(edge, [np.round(np.array(outline) * 16).astype(np.int32)], 1.0, cv2.LINE_AA, 4)
    inner = cv2.erode(edge, np.ones((11, 11), np.uint8))
    hem = cv2.GaussianBlur(edge - inner, (0, 0), 1.2)
    shade *= 1.0 - 0.18 * hem
    bgr = np.empty((big_h, big_w, 3), np.float32)
    bgr[:] = colour
    bgr *= shade[..., None]
    for px, py in ((pad + 14, pad + 14), (pad + w - 14, pad + 14), (pad + 14, pad + h - 14),
                   (pad + w - 14, pad + h - 14)):  # fmt: skip
        cv2.circle(bgr, (px, py), 7, (60, 60, 60), -1, cv2.LINE_AA)
        cv2.circle(bgr, (px, py), 5, (170, 172, 175), -1, cv2.LINE_AA)
        cv2.circle(bgr, (px - 1, py - 1), 2, (225, 225, 225), -1, cv2.LINE_AA)
    alpha = cv2.GaussianBlur(edge, (0, 0), 1.0)
    size = (big_w // grow, big_h // grow)
    return {
        "bgr": cv2.resize(
            np.clip(bgr, 0, 255).astype(np.uint8), size, interpolation=cv2.INTER_AREA
        ),
        "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
    }


# BGR colours of the tarpaulins.
TARP = {"blue": (205, 95, 25), "green": (70, 165, 40), "red": (45, 45, 205)}


def car_sprite(family: str) -> dict:
    """The photographed 4x4 of a family, cut out of its blue ground, ``CAR_LENGTH`` cells long."""
    sheet = cv2.imread(str(asset(CAR_SHEET[family])))
    found = max(restage.cutouts(sheet, 20000, ground="blue"), key=lambda f: f["alpha"].size)
    return fitted(found, CAR_LENGTH * CELL)


def cast(canvas: np.ndarray, alpha: np.ndarray, sun: tuple[float, float], reach: float,
         blur: float, strength: float) -> np.ndarray:  # fmt: skip
    """The shadow of a standing object: its silhouette swept ``reach`` px along the sun's shadow."""
    swept = alpha.copy()
    for u in np.linspace(0.0, 1.0, 7)[1:]:
        shift = np.float32([[1, 0, sun[0] * reach * u], [0, 1, sun[1] * reach * u]])
        swept = np.maximum(swept, cv2.warpAffine(alpha, shift, (alpha.shape[1], alpha.shape[0])))
    soft = cv2.GaussianBlur(swept, (0, 0), blur) * strength
    return canvas * (1 - soft[..., None])


def exposure(bare: np.ndarray) -> float:
    """Gain putting a studio-lit sprite on this photograph's exposure (its middle's luminance)."""
    middle = bare[int(TOP) : int(TOP + SIDE), int(LEFT) : int(LEFT + SIDE)]
    luminance = float(cv2.cvtColor(middle, cv2.COLOR_BGR2GRAY).mean())
    return float(np.clip(luminance / 140.0, 0.8, 1.1))


# ---- the scene
def scene_of(item: str, task: dict) -> dict:
    """The photograph with its obstacles and mats (no car): the image, every object and its box."""
    family = item.split("/")[0]
    folder = design_dir(item)
    bare = cv2.imread(str(folder / "bare.png")).astype(np.float32)
    sun = tuple(np.array(SUN[item]) / np.linalg.norm(SUN[item]))
    rng = np.random.default_rng(int(item.split("/")[1]) + (0 if family == "G-15" else 100))
    gain = exposure(bare)
    shape = bare.shape
    canvas = bare.copy()
    objects: list[dict] = []

    def put(kind: str, cell: tuple[int, int], sprite: dict, angle: float, reach: float,
            ambient: float) -> None:  # fmt: skip
        nonlocal canvas
        bgr, alpha = restage.placed(sprite, tuple(centre_of(cell)), angle, 1.0, shape)
        if ambient:
            canvas = cast(canvas, alpha, sun, 0.0, 3.5, ambient)
        canvas = cast(
            canvas, alpha, sun, reach, 2.5 if reach > 6 else 1.0, 0.5 if reach > 6 else 0.4
        )
        canvas = restage.over(canvas, np.clip(bgr.astype(np.float32) * gain, 0, 255), alpha)
        ys, xs = np.nonzero(alpha > 0.5)
        objects.append({"kind": kind, "cell": list(cell), "angle": round(float(angle), 1),
                        "box": [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1),
                                int(ys.max() - ys.min() + 1)],
                        "centre": [round(float(v), 1) for v in centre_of(cell)]})  # fmt: skip

    if family == "G-15":
        marks = [("start", task["start"], "blue"), ("end", task["end"], "red")]
    else:
        marks = [("start", task["start"], "green"), ("end", task["end"], "red")]
    for k, (kind, cell, colour) in enumerate(marks):
        sprite = mat_sprite(TARP[colour], MAT * CELL, MAT * CELL, 11 * k + int(rng.integers(99)))
        put(kind, cell, sprite, float(rng.uniform(-3, 3)), 2.5, 0.0)
    for cell in task["checkpoints"]:
        sprite = mat_sprite(TARP["blue"], BLOCK[0] * CELL, BLOCK[1] * CELL, int(rng.integers(999)))
        put("checkpoint", cell, sprite, float(rng.uniform(-3, 3)), 2.5, 0.0)
    pool = obstacle_pool()
    picks = rng.permutation(len(pool))
    for k, cell in enumerate(task["obstacles"]):
        sprite = fitted(pool[int(picks[k % len(pool)])], OBSTACLE * CELL)
        put("obstacle", cell, sprite, float(rng.uniform(0, 360)), 0.2 * CELL, 0.28)
        objects[-1]["sprite"] = pool[int(picks[k % len(pool)])]["name"]
    return {"image": np.clip(canvas, 0, 255).astype(np.uint8), "objects": objects, "sun": sun}


def tone_matched(image: np.ndarray, reference: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``image`` with its smooth tone put back to ``reference``'s, learnt where ``keep`` is set.

    A re-render may shift exposure and colour across the whole picture; the gain is the ratio of
    the two pictures' blurred colours over the ``keep`` pixels (ground, no object), so a change
    that is local (an object moved, added or lost) is not taken out.
    """
    weight = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 60)[..., None]
    a = cv2.GaussianBlur(image.astype(np.float32) * keep[..., None], (0, 0), 60)
    b = cv2.GaussianBlur(reference.astype(np.float32) * keep[..., None], (0, 0), 60)
    gain = np.clip((a + 1e-3) / (b + 1e-3), 0.6, 1.6)
    return np.clip(image.astype(np.float32) / np.where(weight > 0.02, gain, 1.0), 0, 255)


def object_masks(task_objects: list[dict], shape: tuple) -> list[np.ndarray]:
    """A mask per object: the pixels of its box that differ from nothing yet (box, filled)."""
    masks = []
    for obj in task_objects:
        x, y, w, h = obj["box"]
        mask = np.zeros(shape[:2], bool)
        mask[y : y + h, x : x + w] = True
        masks.append(mask)
    return masks


def settled_report(own: np.ndarray, settled: np.ndarray, bare: np.ndarray, objects: list[dict],
                   cells: set) -> dict:  # fmt: skip
    """Is every object of ``own`` still in its cell in ``settled``, and nothing new anywhere?

    Compared against the bare photograph: the pixels each picture changes. An object is kept when
    its own change (the object's box) is also changed in the settled picture, with the same
    footprint (intersection over union of the two change masks, within a cell of the object), and
    a mat when its colour is also kept. A free cell has a new object when the settled picture
    changes a good share of it that the pasted one does not.
    """
    free = np.ones(own.shape[:2], bool)
    for obj in objects:
        x, y, w, h = obj["box"]
        free[max(y - 10, 0) : y + h + 10, max(x - 10, 0) : x + w + 10] = False
    toned = tone_matched(settled, bare, free)
    mine = cv2.GaussianBlur(
        np.abs(own.astype(np.float32) - bare.astype(np.float32)).sum(2), (0, 0), 2
    )
    theirs = cv2.GaussianBlur(np.abs(toned - bare.astype(np.float32)).sum(2), (0, 0), 2)
    ground = float(np.median(theirs[free]))
    threshold = max(60.0, 3.0 * ground)
    rows, ok = [], True
    for obj in objects:
        cx, cy = obj["centre"]
        r = int(0.62 * CELL)
        window = (slice(max(int(cy) - r, 0), int(cy) + r), slice(max(int(cx) - r, 0), int(cx) + r))
        a, b = mine[window] > threshold, theirs[window] > threshold
        iou = float((a & b).sum() / max((a | b).sum(), 1))
        colour = None
        if obj["kind"] != "obstacle":
            inside = a & b
            if inside.sum() > 20:
                got = toned[window][inside].mean(axis=0)
                want = own[window][inside].astype(np.float32).mean(axis=0)
                colour = float(np.abs(got - want).sum())
        recall = float((a & b).sum() / max(a.sum(), 1))
        good = iou >= 0.4 and recall >= 0.6 and (colour is None or colour < 120)
        ok &= good
        rows.append(
            {
                "cell": obj["cell"],
                "kind": obj["kind"],
                "iou": round(iou, 2),
                "recall": round(recall, 2),
                "colour_miss": None if colour is None else round(colour, 1),
                "kept": good,
            }
        )
    extra = []
    gray = cv2.cvtColor(bare, cv2.COLOR_BGR2GRAY).astype(np.float32)
    texture = gray - cv2.GaussianBlur(gray, (0, 0), 6)
    for r in range(CELLS):
        for c in range(CELLS):
            if (r, c) in cells:
                continue
            x, y = centre_of((r, c))
            window = (
                slice(int(y - 0.4 * CELL), int(y + 0.4 * CELL)),
                slice(int(x - 0.4 * CELL), int(x + 0.4 * CELL)),
            )
            share = float((theirs[window] > threshold).mean())
            # a cell of scenery (shrubs, stones) is re-rendered in part by any edit: only a change
            # that covers most of it counts there
            limit = 0.8 if float(texture[window].std()) > BUSY else 0.15
            if share > limit:
                extra.append({"cell": [r, c], "changed_share": round(share, 2)})
    ok &= not extra
    return {"accepted": bool(ok), "ground_noise": round(ground, 1), "objects": rows,
            "new_in_free_cells": extra}  # fmt: skip


def build_scene(item: str, task: dict, force_own: bool = False) -> dict:
    """``design/scene_own.png`` (pasted), and ``design/scene.png``: the settled one if accepted."""
    folder = design_dir(item)
    made = scene_of(item, task)
    cv2.imwrite(str(folder / "scene_own.png"), made["image"])
    cells = {tuple(o["cell"]) for o in made["objects"]}
    report: dict = {"item": item, "settled": []}
    chosen = made["image"]
    bare = cv2.imread(str(folder / "bare.png"))
    for name in () if force_own else SETTLED:
        if not (folder / name).exists():
            continue
        tried = cv2.imread(str(folder / name))
        report["settled"].append(
            dict(settled_report(made["image"], tried, bare, made["objects"], cells), file=name)
        )
        if report["settled"][-1]["accepted"]:
            chosen = tried
            break
    report["scene"] = "settled" if chosen is not made["image"] else "own"
    cv2.imwrite(str(folder / "scene.png"), chosen)
    saved = {"report": report, "objects": made["objects"], "sun": list(made["sun"])}
    (folder / "scene.json").write_text(json.dumps(saved, indent=1))
    return {"report": report, "objects": made["objects"], "sun": made["sun"]}


# ---- one sample
PROMPT = (
    "Make Video1 look like real drone footage, looking straight down, of the off-road ground in "
    "Image1: a 4x4 drives from the {start} mat {way} the red mat. Image1 is the first frame. "
    "Keep the car exactly where Video1 has it in every frame, at exactly its size in Image1; "
    "{touch}there is only ever one car. The {things} and the ground never move or change."
)
WORDS = {
    "G-15": dict(start="blue", way="between the rocks to", touch="it never touches a rock and ",
                 things="rocks, the mats"),
    "G-16": dict(start="green", way="over every blue mat and then onto", touch="",
                 things="mats"),
}  # fmt: skip


def prompt_of(family: str) -> str:
    """The polish prompt of a family."""
    return PROMPT.format(**WORDS[family]) + restage.LOCK


def render(scene: np.ndarray, car: dict, run: dict, sun: tuple, gain: float,
           reach: float = 1.0) -> list[np.ndarray]:  # fmt: skip
    """Every frame: the scene with the car and its shadow at the planned centre and heading."""
    base = scene.astype(np.float32)
    frames = []
    for k in range(len(run["centres"])):
        x, y = run["centres"][k]
        bgr, alpha = restage.placed(car, (x, y), -float(run["heading"][k]), 1.0, scene.shape)
        frame = cast(base, alpha, sun, 0.0, 3.5, 0.3)
        frame = cast(frame, alpha, sun, 0.26 * CELL * reach, 2.0, 0.45)
        frames.append(np.clip(restage.over(frame, np.clip(bgr * gain, 0, 255), alpha), 0, 255)
                      .astype(np.uint8))  # fmt: skip
    return frames


def clearance(run: dict, car_px: list[int], objects: list[dict]) -> float | None:
    """Smallest distance (px) between the car's footprint and any obstacle's box, over the clip."""
    if not any(obj["kind"] == "obstacle" for obj in objects):
        return None
    blocked = np.zeros((restage.SIZE[1], restage.SIZE[0]), np.uint8)
    for obj in objects:
        if obj["kind"] == "obstacle":
            x, y, w, h = obj["box"]
            blocked[y : y + h, x : x + w] = 1
    distance = cv2.distanceTransform(1 - blocked, cv2.DIST_L2, 3)
    worst = np.inf
    for centre, heading in zip(run["centres"], run["heading"]):
        turn = np.radians(heading)
        a = np.array([np.cos(turn), np.sin(turn)]) * car_px[0] / 2
        b = np.array([-np.sin(turn), np.cos(turn)]) * car_px[1] / 2
        box = np.array([centre + a + b, centre + a - b, centre - a - b, centre - a + b])
        mask = np.zeros_like(blocked)
        cv2.fillPoly(mask, [np.round(box).astype(np.int32)], 1)
        worst = min(worst, float(distance[mask > 0].min()))
    return worst


def build(item: str, cache: dict) -> dict:
    """Scene, composite, end frames, report and polish request of one sample."""
    family = item.split("/")[0]
    folder = design_dir(item)
    task = read(item)
    if task["problems"]:
        raise SystemExit(f"{item}: {task['problems']}")
    made = build_scene(item, task)
    scene = cv2.imread(str(folder / "scene.png"))
    path, speed_of = path_of(task["route"], item in UTURN_QUICK)
    moves = len(task["route"]) - 1
    seconds = seconds_for(moves)
    count = int(round(seconds * restage.FPS))
    run = drive(count, path, speed_of)
    car = cache.setdefault(family, car_sprite(family))
    car_px = [int(car["alpha"].shape[1]), int(car["alpha"].shape[0])]
    gain = exposure(cv2.imread(str(folder / "bare.png")).astype(np.float32))
    frames = render(scene, car, run, made["sun"], gain, SHADOW_SCALE.get(item, 1.0))
    spec = {"prompt": prompt_of(family), "references": ["first.png"], "duration_s": seconds}
    restage.write_design(item, frames, spec)
    near = clearance(run, car_px, made["objects"])
    report = {
        "item": item,
        "family": family,
        "start_cell": list(task["start"]),
        "end_cell": list(task["end"]),
        "obstacle_cells": [list(c) for c in task["obstacles"]],
        "checkpoint_cells": [list(c) for c in task["checkpoints"]],
        "route_cells": [list(c) for c in task["route"]],
        "grid": {"left": LEFT, "top": TOP, "cell": CELL, "side": SIDE, "cells": CELLS},
        "objects": made["objects"],
        "sun": [round(float(v), 3) for v in made["sun"]],
        "shadow_scale": SHADOW_SCALE.get(item, 1.0),
        "scene": made["report"]["scene"],
        "seconds": seconds,
        "frames": count,
        "car_px": car_px,
        "route_px": round(len(path) / 2),
        "peak_speed_px_s": round(run["peak"], 1),
        "clearance_min_px": None if near is None else round(near, 1),
        "centres": run["centres"].round(1).tolist(),
        "headings": run["heading"].round(1).tolist(),
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """``jobs STAGE FILE`` writes photograph jobs; ``build [--scene] [--own] [ITEM ...]`` builds."""
    args = sys.argv[1:]
    if args[:1] == ["jobs"]:
        jobs(args[1], Path(args[2]))
        return
    names = [a for a in args if not a.startswith("-") and a != "build"] or items()
    cache: dict = {}
    for item in names:
        if "--scene" in args:
            task = read(item)
            made = build_scene(item, task, "--own" in args)
            rep = made["report"]
            print(
                item,
                "problems",
                task["problems"],
                "obstacles",
                len(task["obstacles"]),
                "checkpoints",
                len(task["checkpoints"]),
                "route",
                len(task["route"]) - 1,
                "scene",
                rep["scene"],
                [t["accepted"] for t in rep["settled"]],
            )
            continue
        report = build(item, cache)
        print(item, "route", len(report["route_cells"]) - 1, "obstacles",
              len(report["obstacle_cells"]), "checkpoints", len(report["checkpoint_cells"]),
              "seconds", report["seconds"], "peak px/s", report["peak_speed_px_s"],
              "clearance", report["clearance_min_px"], "scene", report["scene"])  # fmt: skip


if __name__ == "__main__":
    main()
