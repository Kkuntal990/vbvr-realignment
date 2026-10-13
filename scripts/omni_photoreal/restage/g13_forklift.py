"""G-13 re-staged: a forklift drives its numbered route across a factory floor, seen from above.

The abstract task is a 10x10 grid with a green start cell, a red end cell and three yellow cells
numbered 1, 2 and 3; an orange disc visits the three in order along shortest paths and ends on the
red cell. Each sample's cells are read from its first frame by colour and its route, cell by cell,
from the disc in its clip (the order in which the route reaches the yellow cells says which is 1,
2 and 3). The staging is an aerial photograph looking straight down on the floor of a factory
(``design/plate.png``: empty sealed concrete in the middle, plant at the sides). The grid is the
central 680 px square, drawn as the floor's own slab joints; the start is a green bay, the end a
red bay and the three stations yellow squares with stencilled numerals, all drawn as worn floor
paint (``design/painted.png``; one optional image-model edit of that, ``design/painted_edit.png``,
is used only if every bay, colour and place survives it). A photographed yellow forklift, cut out
from directly above, is parked on the green bay and drives cell centre to cell centre along the
route, pivots on the spot at each corner, stops 0.4 s on each station and parks on the red bay.
Writes the scene, the composite, its end frames, the route report and the polish request.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_forklift.py jobs JOBS.json
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs JOBS.json
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_forklift.py paint JOBS2.json
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs JOBS2.json
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_forklift.py build
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from think_gen.omni_photoreal import restage

BENCH = (
    Path(__file__).resolve().parents[3]
    / "outputs/bench500/vbvr-bench/In-Domain_50/G-13_grid_number_sequence_data-generator"
)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FAMILY = "G-13"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
CELLS = 10
CELL = 68  # px: the grid is the central 680 px square
SIDE = CELLS * CELL
X0 = (restage.SIZE[0] - SIDE) // 2  # 300
Y0 = (restage.SIZE[1] - SIDE) // 2  # 20
PAINT_FILL = 0.85  # share of a cell the paint covers (side)

DRIVE_S_PER_CELL = 0.2  # driving time per cell, before the 10 s limit squeezes it
START_HOLD_S, END_HOLD_S, STATION_S = 0.4, 0.8, 0.4
TURN_S = 0.25  # per quarter turn: a forklift pivots on the spot
RAMP_S = 0.15  # most time a run spends speeding up (and again slowing down)
MIN_S, MAX_S = 6.0, 10.0  # the clip's length (Omni refuses an edit source longer than 10 s)
VEHICLE = 0.95  # forklift length in cells, forks included
SHADOW = (3, 4)  # px: light from the upper left, shadow to the lower right

# BGR paint (worn: the concrete shows through).
GREEN, RED, YELLOW = (60, 150, 60), (50, 50, 175), (40, 190, 225)

PLANT = {
    "00000": ("rows of blue and orange pallet racking loaded with shrink-wrapped boxes",
              "stacks of wooden pallets and a short roller conveyor"),
    "00001": ("two blue-grey CNC machine tools with yellow guards and a chip bin",
              "steel tool carts, workbenches and yellow safety barrier rails"),
    "00002": ("a belt conveyor line carrying cardboard parcels, with a yellow handrail",
              "grey steel pallet racking with plastic crates"),
    "00003": ("stacked plastic crates and wrapped pallets of boxes",
              "a packing line with steel tables, a pallet wrapper and red fire extinguisher"),
    "00004": ("tall orange pallet racking with cardboard boxes and a green safety barrier",
              "machine tools on a painted base, tool carts and yellow walkway lines"),
}  # fmt: skip
PHOTO_PROMPT = (
    "Turn this plan into a realistic drone photograph looking STRAIGHT DOWN (camera pointing "
    "vertically at the floor, orthographic top-down view, no perspective) at the floor of a real "
    "working factory hall. The light grey rectangle in the middle of the plan, which runs the "
    "whole height of the picture, is a large, completely empty, clean area of plain sealed grey "
    "concrete floor with fine surface texture, a few hairline cracks and gentle wear, with "
    "nothing on it and nothing along its edges: no objects, no vehicles, no people, no paint, no "
    "lines, no tape, no light fixtures and no shadows. The dark band at the left of the plan is "
    "{left}; the dark band at the right is {right}; each seen from above, with a yellow painted "
    "walkway line or safety barrier only inside its own dark band. Keep the proportions of the "
    "plan exactly: the plant stays inside the dark bands and never reaches into the empty "
    "middle. Even overhead industrial lighting. No forklifts, no vehicles, no people, no text. "
    "Realistic photograph, sharp focus."
)
FORKLIFT_PROMPT = (
    "A product photograph looking straight down from directly above (camera pointing vertically "
    "down, no perspective) at one real counterbalance forklift truck with no load: a bright "
    "yellow painted body, a black steel overhead guard cage over the driver's seat, a black "
    "seat, the vertical mast at the front with two steel forks pointing to the right, the "
    "rounded yellow counterweight at the left, black tyres just visible at its sides, nobody "
    "driving it. The forklift points to the right, its forks at the right. The whole truck is in "
    "the picture with a wide margin round it, alone in the centre on a perfectly flat, uniform, "
    "bright pure green (#00FF00) background, with flat even light and no shadows. Nothing else "
    "in the picture."
)
PROMPT = (
    "Make Video1 look like real aerial footage, looking straight down, of the factory floor in "
    "Image1: a yellow forklift truck drives across the floor from the green bay to the yellow "
    "bays 1, 2 and 3 in turn and parks on the red bay. Image1 is the first frame. Keep the "
    "forklift exactly where Video1 has it in every frame, at exactly its size in Image1; it "
    "drives itself along straight lines and turns on the spot, and there is only ever one "
    "forklift. The painted bays, their numbers, the floor and the plant around it never move or "
    "change." + restage.LOCK
)
# 00004 (the longest route, 29 cells, a 9.96 s clip): four whole-clip draws all failed (a bigger
# forklift with a cab and a driver drawn in place of the small one, for 15 to 100 frames, or the
# forklift lost on a yellow bay). Its polish is part by part, cut in the middle of each station's
# stop, so every part starts from a composite frame that fixes the forklift's size again (the
# crane family went from 0 of 10 to 5 of 5 that way); the prompt then names no route.
PART_PROMPT = (
    "Make Video1 look like real aerial footage, looking straight down, of the factory floor in "
    "Image1: one small yellow forklift truck drives across the floor between the painted bays, "
    "stopping on a bay now and then. Image1 is the first frame. Keep the forklift exactly where "
    "Video1 has it in every frame, at exactly its size in Image1 (small: about as long as one "
    "floor square, nobody in it); it drives itself along straight lines and turns on the spot, "
    "and there is only ever one forklift. The painted bays, their numbers, the floor and the "
    "plant around it never move or change." + restage.LOCK
)
BY_PARTS = ("00004",)


# ---- reading the abstract task
def read(sample: str) -> dict:
    """Start, end and station cells (row, col) and the clip's route, cell by cell.

    The cells come from the first frame's colours; the route is the orange disc's cell in every
    frame of the clip with repeats removed (a step of more than one cell is filled in along its
    row or column). Stations are numbered by the order in which the route reaches them: each leg
    (start to 1, 1 to 2, 2 to 3, 3 to end) is a shortest path, so the k-th station sits at the
    route index that the legs' Manhattan lengths give, which is verified.
    """
    folder = BENCH / sample
    frame = cv2.imread(str(folder / "first_frame.png"))
    cell = frame.shape[0] / CELLS

    def masks(image: np.ndarray) -> dict[str, np.ndarray]:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        return {
            "green": (h > 45) & (h < 80) & (s > 150) & (v > 150),
            "red": ((h < 6) | (h > 172)) & (s > 180) & (v > 150),
            "yellow": (h > 24) & (h < 34) & (s > 150) & (v > 150),
            "orange": (h > 10) & (h < 22) & (s > 180) & (v > 180),
        }

    def where(mask: np.ndarray) -> list[tuple[int, int]]:
        found = []
        for r in range(CELLS):
            for c in range(CELLS):
                y0, y1, x0, x1 = (int(k * cell) for k in (r, r + 1, c, c + 1))
                if mask[y0:y1, x0:x1].mean() > 0.2:
                    found.append((r, c))
        return found

    first = masks(frame)
    start, end = where(first["green"])[0], where(first["red"])[0]
    yellow = where(first["yellow"])
    capture = cv2.VideoCapture(str(folder / "ground_truth.mp4"))
    seen: list[tuple[int, int]] = []
    while True:
        ok, image = capture.read()
        if not ok:
            break
        ys, xs = np.nonzero(masks(image)["orange"])
        if len(xs):
            here = (int(round(ys.mean() / cell - 0.5)), int(round(xs.mean() / cell - 0.5)))
            if not seen or here != seen[-1]:
                seen.append(here)
    route = [seen[0]]
    for r, c in seen[1:]:
        pr, pc = route[-1]
        while (pr, pc) != (r, c):  # a jump of several cells goes along the row, then the column
            pc += int(np.sign(c - pc)) if pc != c else 0
            pr += int(np.sign(r - pr)) if pc == c and pr != r else 0
            route.append((pr, pc))
    assert route[0] == start and route[-1] == end, (sample, route[0], start, route[-1], end)
    # the order of the stations: the legs are shortest paths, so try every order and keep the
    # one whose Manhattan legs match the route's own indices exactly
    best = None
    for order in ([a, b, c] for a in yellow for b in yellow for c in yellow):
        if len(set(order)) != 3:
            continue
        stops, index = [], 0
        for a, b in zip([start, *order], [*order, end]):
            index += abs(a[0] - b[0]) + abs(a[1] - b[1])
            stops.append(index)
        if stops[-1] == len(route) - 1 and all(route[i] == t for i, t in zip(stops, [*order, end])):
            best = (order, stops)
            break
    assert best, (sample, "route is not start-1-2-3-end by shortest legs")
    stations, stops = best
    return {"start": start, "end": end, "stations": list(stations), "route": route,
            "stops": stops}  # fmt: skip


def centre(cell: tuple[int, int]) -> tuple[float, float]:
    """Pixel centre (x, y) of a grid cell."""
    return (X0 + (cell[1] + 0.5) * CELL, Y0 + (cell[0] + 0.5) * CELL)


# ---- the photographs
# History of the photographs (2026-10-12): 00001 and 00002 came clean from the text prompt alone
# (no plan). The first draws of 00000, 00003 and 00004 had plant or yellow lines inside the grid
# square; the second (a plan with a 780 px light middle) kept 00004 clean; the third (wider plans
# below) kept 00000 clean, and 00003 still has two walkway lines at the grid's edges, which
# ``clear_lines`` replaces by concrete. The cluttered draws are kept as ``plate.draw*``.
# The image model draws the empty floor narrower than the plan (by 5 to 25%); a sample that came
# back with plant or a painted line inside the grid is redrawn from a plan with a wider middle.
PLAN_WIDTH = {"00000": 900, "00003": 860}


def layout(sample: str) -> np.ndarray:
    """The plan a photograph is drawn from: a light empty floor between two dark plant bands."""
    plan = np.full((restage.SIZE[1], restage.SIZE[0], 3), 55, np.uint8)
    half = PLAN_WIDTH.get(sample, 780) // 2  # 780 px is a 50 px margin each side of the grid
    plan[:, restage.SIZE[0] // 2 - half : restage.SIZE[0] // 2 + half] = 195
    return plan


def jobs(path: Path) -> None:
    """Write the jobs file of the five factory photographs and the forklift cut-out sheet."""
    todo = []
    for sample in SAMPLES:
        folder = restage.item_dir(f"{FAMILY}/{sample}") / "design"
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / "layout.png"), layout(sample))
        left, right = PLANT[sample]
        todo.append({"out": str(folder / "plate.png"), "sources": [str(folder / "layout.png")],
                     "size": list(restage.SIZE), "aspect": "16:9",
                     "prompt": PHOTO_PROMPT.format(left=left, right=right)})  # fmt: skip
    todo.append({"out": str(restage.RUN / "assets/g13_forklift.png"), "aspect": "16:9",
                 "prompt": FORKLIFT_PROMPT})  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- the floor
def noise(shape: tuple, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """Gaussian-smoothed noise of unit standard deviation."""
    n = cv2.GaussianBlur(rng.standard_normal(shape).astype(np.float32), (0, 0), sigma)
    return n / (float(n.std()) + 1e-6)


def smooth_line(length: int, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """A slowly wandering 1-D signal of unit standard deviation."""
    n = cv2.GaussianBlur(rng.standard_normal((1, length)).astype(np.float32), (0, 0), sigma)
    return (n / (float(n.std()) + 1e-6))[0]


def clear_lines(plate: np.ndarray) -> np.ndarray:
    """The photograph without any long vertical yellow walkway line that touches the grid.

    The image model keeps some painted lines at the very edge of the empty floor (00003 has two,
    one through the first column of cells). Each is replaced by concrete of the same rows taken
    from a little further in, over a feathered edge.
    """
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
    yellow = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 110) & (hsv[..., 2] > 120)
    share = yellow[Y0 : Y0 + SIDE].mean(axis=0)
    columns = np.nonzero(share > 0.6)[0]
    out = plate.astype(np.float32)
    runs = np.split(columns, np.nonzero(np.diff(columns) > 1)[0] + 1) if len(columns) else []
    for run in runs:
        a, b = int(run[0]) - 5, int(run[-1]) + 5
        if b < X0 - 8 or a > X0 + SIDE + 14:
            continue
        width = b - a + 1
        shift = width + 26
        inward = shift if (a + b) / 2 < X0 + SIDE / 2 else -shift
        alpha = np.ones(width, np.float32)
        alpha[:3], alpha[-3:] = (0.3, 0.6, 0.85), (0.85, 0.6, 0.3)
        out[:, a : b + 1] = (out[:, a : b + 1] * (1 - alpha[None, :, None])
                             + plate[:, a + inward : b + 1 + inward].astype(np.float32)
                             * alpha[None, :, None])  # fmt: skip
    return np.clip(out, 0, 255).astype(np.uint8)


def clear_joints(plate: np.ndarray) -> np.ndarray:
    """The photograph without long, straight, thin dark lines near the grid (real slab joints).

    A photographed slab's own joints sit at their own spacing and would show as a second, wrong
    grid beside the drawn one. Dark pixels (darker than their neighbourhood) that survive an
    opening with a 51 px line are inpainted.
    """
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
    dark = ((cv2.medianBlur(gray, 9).astype(np.int16) - gray) > 8).astype(np.uint8)
    lines = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((51, 1), np.uint8))
    lines |= cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((1, 51), np.uint8))
    lines[:, : X0 - 24] = 0
    lines[:, X0 + SIDE + 24 :] = 0
    lines = cv2.dilate(lines, np.ones((5, 5), np.uint8))
    return cv2.inpaint(plate, lines, 3, cv2.INPAINT_TELEA) if lines.any() else plate


def draw_joints(canvas: np.ndarray, rng: np.random.Generator) -> None:
    """The slab joints of the grid: thin lines a third darker than the concrete, a little uneven."""
    alpha = np.zeros(canvas.shape[:2], np.float32)
    along = np.arange(SIDE + 1)
    offsets = np.arange(-3, 5)
    for vertical in (True, False):
        for k in range(CELLS + 1):
            wander = 0.8 * smooth_line(SIDE + 1, 70, rng) + 0.35 * smooth_line(SIDE + 1, 14, rng)
            fade = np.clip(0.9 + 0.22 * smooth_line(SIDE + 1, 25, rng), 0.35, 1.2)
            centre_line = (X0 if vertical else Y0) + k * CELL + wander
            base = np.floor(centre_line).astype(int)
            for d in offsets:
                weight = 0.34 * fade * np.exp(-((((base + d) - centre_line) / 0.95) ** 2))
                cols = base + d
                rows = (Y0 if vertical else X0) + along
                if vertical:
                    np.maximum.at(alpha, (rows, cols), weight)
                else:
                    np.maximum.at(alpha, (cols, rows), weight)
    canvas *= (1 - alpha)[..., None]


def rounded_box(shape: tuple, half: float, radius: float = 2.0) -> np.ndarray:
    """Signed distance (px, negative inside) to a rounded square centred in an array."""
    h, w = shape
    py, px = np.mgrid[0:h, 0:w].astype(np.float32)
    px, py = np.abs(px - (w - 1) / 2), np.abs(py - (h - 1) / 2)
    qx, qy = px - half + radius, py - half + radius
    return (
        np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
    )


def stencil(digit: str, height: float) -> np.ndarray:
    """A stencilled numeral as 0-1 coverage on a CELL x CELL tile (bridges cut across it)."""
    grow = 4
    size = CELL * grow
    image = Image.new("L", (size, size), 0)
    font = ImageFont.truetype(FONT, int(height * grow / 0.73))
    ImageDraw.Draw(image).text((size / 2, size / 2), digit, fill=255, font=font, anchor="mm")
    mask = np.asarray(image, np.float32) / 255
    ys = np.nonzero(mask.max(axis=1) > 0.5)[0]
    top, bottom = ys[0], ys[-1]
    for fraction in (0.34, 0.68):  # the bridges of a cut stencil
        row = int(top + fraction * (bottom - top))
        mask[row - 3 : row + 3] = 0
    return cv2.resize(mask, (CELL, CELL), interpolation=cv2.INTER_AREA)


def paint_cell(canvas: np.ndarray, cell: tuple[int, int], colour: tuple, rng: np.random.Generator,
               digit: str | None = None) -> None:  # fmt: skip
    """Worn floor paint filling ``PAINT_FILL`` of a cell (and a numeral on it), in place.

    The edge is rough, the paint thin in places so the concrete shows through, and its brightness
    follows the concrete's own light (sheen and grain), so it reads as paint on this floor.
    """
    pad = 4
    x, y = X0 + cell[1] * CELL - pad, Y0 + cell[0] * CELL - pad
    size = CELL + 2 * pad
    patch = canvas[y : y + size, x : x + size]
    gray = cv2.cvtColor(np.clip(patch, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    gray = gray.astype(np.float32)
    sheen = np.clip(
        cv2.GaussianBlur(gray, (0, 0), 14) / max(float(np.median(gray)), 1.0), 0.7, 1.35
    )
    grain = np.clip(gray / (cv2.GaussianBlur(gray, (0, 0), 3) + 1e-3), 0.8, 1.2)
    light = (sheen**0.85 * grain)[..., None]
    distance = rounded_box((size, size), PAINT_FILL * CELL / 2)
    edge = np.clip(0.5 - (distance + 0.9 * noise((size, size), 1.2, rng)), 0.0, 1.0)
    low, fine = noise((size, size), 5.0, rng), noise((size, size), 0.8, rng)
    wear = 0.93 - 0.09 * np.clip(low, 0, 3) - 0.14 * np.clip(fine - 1.1, 0, 2)
    alpha = (edge * np.clip(wear, 0.45, 0.95))[..., None]
    paint = np.array(colour, np.float32)[None, None, :] * light
    patch[:] = patch * (1 - alpha) + paint * alpha
    if digit is not None:
        tile = np.zeros((size, size), np.float32)
        tile[pad : pad + CELL, pad : pad + CELL] = stencil(digit, 0.5 * CELL)
        ink = np.clip(
            tile
            * np.clip(
                0.97
                - 0.1 * np.clip(noise((size, size), 3.0, rng), 0, 3)
                - 0.1 * np.clip(fine, 0, 3),
                0.5,
                0.97,
            ),
            0,
            1,
        )[..., None]
        patch[:] = patch * (1 - ink) + np.array((24, 24, 26), np.float32) * light * ink


def paint_floor(plate: np.ndarray, task: dict, rng: np.random.Generator) -> np.ndarray:
    """The empty scene: the photograph with the grid's joints and the five painted bays."""
    canvas = clear_joints(clear_lines(plate)).astype(np.float32)
    draw_joints(canvas, rng)
    paint_cell(canvas, task["start"], GREEN, rng)
    paint_cell(canvas, task["end"], RED, rng)
    for number, cell in enumerate(task["stations"], start=1):
        paint_cell(canvas, cell, YELLOW, rng, digit=str(number))
    return np.clip(canvas, 0, 255).astype(np.uint8)


# the optional image-model edit of the drawn scene (see ``accepted_edit``). 2026-10-12: all five
# edits were rejected (numerals smeared past reading, tyre marks and scratches invented, the
# paint worn to patches), so every scene is the drawn floor; ``painted_edit.png`` stays beside it.
EDIT_PROMPT = (
    "Make the painted floor markings in this photograph look like real worn industrial floor "
    "paint, on a real concrete floor. Keep every marking, its colour, its numeral and its "
    "place exactly the same, and change nothing else in the photograph."
)


def bay_cells(task: dict) -> list[tuple[str, tuple[int, int], str]]:
    """(name, cell, colour) of the five bays: start, end and the stations in order 1, 2, 3."""
    return [("start", task["start"], "green"), ("end", task["end"], "red")] + [
        (f"station{k}", cell, "yellow") for k, cell in enumerate(task["stations"], start=1)
    ]


def paint_mask(image: np.ndarray, colour: str) -> np.ndarray:
    """Pixels of an image that have a bay paint colour (bool mask)."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    if colour == "green":
        return (h >= 40) & (h <= 85) & (s >= 70) & (v >= 70)
    if colour == "red":
        return ((h <= 8) | (h >= 170)) & (s >= 90) & (v >= 70)
    return (h >= 15) & (h <= 36) & (s >= 100) & (v >= 110)


def accepted_edit(task: dict, painted: np.ndarray, edited: np.ndarray) -> dict:
    """Whether the image model's edit of the drawn scene kept every bay, colour, numeral and place.

    Each bay's paint (colour mask over the cell) must keep at least 70% of its area and its
    centroid within 4 px; each numeral (dark pixels inside its cell) must keep at least 55%
    overlap with the drawn one; the rest of the picture must not have moved (mean difference
    away from the grid under 8 grey levels).
    """
    report: dict = {"bays": {}, "ok": True}
    for name, (r, c), colour in bay_cells(task):
        y0, x0 = Y0 + r * CELL, X0 + c * CELL
        window = (slice(y0, y0 + CELL), slice(x0, x0 + CELL))
        a, b = paint_mask(painted, colour)[window], paint_mask(edited, colour)[window]
        entry = {"area_kept": round(float(b.sum() / max(a.sum(), 1)), 3)}
        if a.any() and b.any():
            ya, xa = np.nonzero(a)
            yb, xb = np.nonzero(b)
            shift = np.hypot(xa.mean() - xb.mean(), ya.mean() - yb.mean())
            entry["centroid_shift_px"] = round(float(shift), 2)
        else:
            entry["centroid_shift_px"] = 99.0
        ok = entry["area_kept"] >= 0.7 and entry["centroid_shift_px"] <= 4.0
        if colour == "yellow":
            da = (cv2.cvtColor(painted, cv2.COLOR_BGR2GRAY)[window] < 70) & ~a
            db = (cv2.cvtColor(edited, cv2.COLOR_BGR2GRAY)[window] < 70) & ~b
            inner = np.zeros((CELL, CELL), bool)
            inner[10:-10, 14:-14] = True
            da, db = da & inner, db & inner
            entry["numeral_overlap"] = round(float((da & db).sum() / max(da.sum(), 1)), 3)
            ok &= entry["numeral_overlap"] >= 0.55
        entry["ok"] = bool(ok)
        report["bays"][name] = entry
        report["ok"] &= bool(ok)
    away = np.ones(painted.shape[:2], bool)
    away[Y0 - 10 : Y0 + SIDE + 10, X0 - 10 : X0 + SIDE + 10] = False
    change = np.abs(painted.astype(np.float32) - edited.astype(np.float32)).mean(axis=2)[away]
    report["away_mean_diff"] = round(float(change.mean()), 2)
    report["ok"] &= report["away_mean_diff"] <= 8.0
    return report


def scene_of(sample: str) -> tuple[np.ndarray, str]:
    """The empty scene of a sample (the accepted edit if there is one, else the drawn floor)."""
    folder = restage.item_dir(f"{FAMILY}/{sample}") / "design"
    painted = cv2.imread(str(folder / "painted.png"))
    edited = folder / "painted_edit.png"
    if edited.exists():
        report = accepted_edit(read(sample), painted, cv2.imread(str(edited)))
        (folder / "painted_edit.accept.json").write_text(json.dumps(report, indent=1))
        if report["ok"]:
            return cv2.imread(str(edited)), "edited"
    return painted, "drawn"


def paint(path: Path | None) -> None:
    """Draw every sample's floor (``design/painted.png``) and write the optional edit jobs."""
    todo = []
    for sample in SAMPLES:
        folder = restage.item_dir(f"{FAMILY}/{sample}") / "design"
        plate = cv2.imread(str(folder / "plate.png"))
        rng = np.random.default_rng(1300 + int(sample))
        cv2.imwrite(str(folder / "painted.png"), paint_floor(plate, read(sample), rng))
        todo.append({
            "out": str(folder / "painted_edit.png"),
            "sources": [str(folder / "painted.png")],
            "size": list(restage.SIZE),
            "aspect": "16:9",
            "prompt": EDIT_PROMPT,
        })  # fmt: skip
    if path is not None:
        path.write_text(json.dumps(todo, indent=1))


# ---- the forklift and its schedule
HEADING = {
    (0, 1): 0.0,
    (1, 0): 90.0,
    (0, -1): 180.0,
    (-1, 0): 270.0,
}  # degrees, clockwise on screen


def vehicle() -> dict:
    """The photographed forklift cut out and scaled to ``VEHICLE`` cells long (forks included)."""
    sheet = cv2.imread(str(restage.RUN / "assets/g13_forklift.png"))
    found = max(restage.cutouts(sheet, min_area=2000), key=lambda f: f["alpha"].size)
    length = VEHICLE * CELL
    factor = length / found["alpha"].shape[1]
    size = (int(round(length)), int(round(found["alpha"].shape[0] * factor)))
    return {
        "bgr": cv2.resize(found["bgr"], size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(found["alpha"], size, interpolation=cv2.INTER_AREA),
    }


def events(route: list, stops: list[int]) -> list[dict]:
    """The forklift's schedule as holds, straight drives and pivots, in order.

    A drive is a maximal straight run that ends at a corner or at a stop (a numbered station or
    the end); a stop holds ``STATION_S`` (``END_HOLD_S`` at the end) and a change of heading is a
    pivot on the spot of ``TURN_S`` per quarter turn (a reversal is two). ``from``, ``to`` and
    ``at`` are indexes into ``route``; ``heading`` is degrees, clockwise on screen.
    """
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(route, route[1:])]
    heading = HEADING[steps[0]]  # parked facing its first move
    out: list[dict] = [{"kind": "hold", "seconds": START_HOLD_S, "at": 0, "heading": heading}]
    i = 0
    while i < len(steps):
        j = i + 1
        while j < len(steps) and steps[j] == steps[i] and j not in stops:
            j += 1
        out.append({"kind": "drive", "from": i, "to": j, "cells": j - i, "heading": heading})
        if j == len(route) - 1:
            out.append({"kind": "hold", "seconds": END_HOLD_S, "at": j, "heading": heading})
            break
        if j in stops:
            out.append({"kind": "hold", "seconds": STATION_S, "at": j, "heading": heading})
        new = HEADING[steps[j]]
        turn = (new - heading) % 360
        if turn == 270:
            turn = -90  # a quarter turn the short way; a reversal (180) goes clockwise
        out.append({"kind": "turn", "from": heading, "by": turn, "at": j,
                    "seconds": TURN_S * abs(turn) / 90})  # fmt: skip
        heading, i = new, j
    return out


def drive_fraction(tau: float, total: float) -> float:
    """Share of a run covered ``tau`` s in: a cosine ramp up, a steady speed, a ramp down."""
    ramp = min(RAMP_S, 0.35 * total)

    def covered(u: float) -> float:  # integral of the speed profile over [0, u] (ramp up, cruise)
        if u < ramp:
            return 0.5 * u - 0.5 * ramp / np.pi * np.sin(np.pi * u / ramp)
        return ramp / 2 + (u - ramp)

    tau = float(np.clip(tau, 0.0, total))
    done = covered(tau) if tau <= total - ramp else (total - ramp) - covered(total - tau)
    return done / (total - ramp)


def timeline(route: list, stops: list[int]) -> dict:
    """Frame-by-frame centre (px) and heading of the forklift, and how the time was spent.

    Driving takes ``DRIVE_S_PER_CELL`` per cell, stretched or squeezed (never the pauses and
    pivots) so the clip lasts at least ``MIN_S`` and at most ``MAX_S``.
    """
    plan = events(route, stops)
    cells = sum(e["cells"] for e in plan if e["kind"] == "drive")
    fixed = sum(e["seconds"] for e in plan if e["kind"] != "drive")
    per_cell = DRIVE_S_PER_CELL
    if fixed + cells * per_cell > MAX_S:
        per_cell = (MAX_S - fixed) / cells
    if fixed + cells * per_cell < MIN_S:
        per_cell = (MIN_S - fixed) / cells
    clock, spans = 0.0, []
    for e in plan:
        seconds = e["seconds"] if e["kind"] != "drive" else e["cells"] * per_cell
        spans.append((clock, clock + seconds, e))
        clock += seconds
    count = int(round(clock * restage.FPS))
    centres, headings = np.zeros((count, 2)), np.zeros(count)
    for k in range(count):
        t = k / restage.FPS
        t0, t1, e = next((s for s in spans if s[0] <= t < s[1]), spans[-1])
        if e["kind"] == "drive":
            a, b = np.array(centre(route[e["from"]])), np.array(centre(route[e["to"]]))
            centres[k] = a + (b - a) * drive_fraction(t - t0, t1 - t0)
            headings[k] = e["heading"]
        elif e["kind"] == "turn":
            centres[k] = centre(route[e["at"]])
            headings[k] = (e["from"] + e["by"] * float(restage.ease((t - t0) / (t1 - t0)))) % 360
        else:
            centres[k], headings[k] = centre(route[e["at"]]), e["heading"]
    return {"centres": centres, "headings": headings, "per_cell_s": per_cell,
            "seconds": count / restage.FPS, "events": plan, "spans": spans}  # fmt: skip


def render(scene: np.ndarray, sprite: dict, centres: np.ndarray, headings: np.ndarray) -> list:
    """The frames: the empty scene with the forklift (and its soft shadow) at every step."""
    base = scene.astype(np.float32)
    frames = []
    for (x, y), turn in zip(centres, headings):
        bgr, alpha = restage.placed(sprite, (float(x), float(y)), -float(turn), 1.0, scene.shape)
        frame = restage.shadow(base, alpha, SHADOW, 2.5, 0.45)
        frames.append(np.clip(restage.over(frame, bgr, alpha), 0, 255).astype(np.uint8))
    return frames


# ---- one sample
def build(sample: str, sprite: dict) -> dict:
    """Scene, composite, end frames, report and polish request of one sample."""
    item = f"{FAMILY}/{sample}"
    folder = restage.item_dir(item) / "design"
    task = read(sample)
    scene, source = scene_of(sample)
    cv2.imwrite(str(folder / "scene.png"), scene)
    run = timeline(task["route"], task["stops"])
    frames = render(scene, sprite, run["centres"], run["headings"])
    seconds = len(frames) / restage.FPS
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(seconds, 3)}
    if sample in BY_PARTS:
        spec["prompt"] = PART_PROMPT
        spec["cuts"] = [  # the middle of each station's stop (the end's stop is not a cut)
            int(round((t0 + t1) / 2 * restage.FPS))
            for t0, t1, e in run["spans"]
            if e["kind"] == "hold" and e["at"] in task["stops"][:3]
        ]
    restage.write_design(item, frames, spec)
    report = {
        "item": item,
        "scene": source,
        "start": list(task["start"]),
        "end": list(task["end"]),
        "stations": [list(c) for c in task["stations"]],  # in numerical order 1, 2, 3
        "route_cells": [list(map(int, c)) for c in task["route"]],
        "stop_route_index": task["stops"],
        "grid": {"x0": X0, "y0": Y0, "cell_px": CELL, "side_px": SIDE, "cells": CELLS},
        "bays": [{"name": name, "cell": list(cell), "colour": colour,
                  "centre": list(centre(cell)), "side_px": round(PAINT_FILL * CELL, 1)}
                 for name, cell, colour in bay_cells(task)],  # fmt: skip
        "vehicle_px": [int(sprite["alpha"].shape[1]), int(sprite["alpha"].shape[0])],
        "fps": restage.FPS,
        "frames": len(frames),
        "duration_s": round(seconds, 3),
        "driving_s_per_cell": round(run["per_cell_s"], 3),
        "peak_speed_px_s": round(float(np.max(np.linalg.norm(np.diff(run["centres"], axis=0),
                                                             axis=1)) * restage.FPS), 1),
        "centres": run["centres"].round(1).tolist(),
        "headings": run["headings"].round(1).tolist(),
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """``jobs FILE`` / ``paint [FILE]`` prepare the photographs; else build the samples named."""
    if sys.argv[1:2] == ["jobs"]:
        jobs(Path(sys.argv[2]))
        return
    if sys.argv[1:2] == ["paint"]:
        paint(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
        return
    sprite = vehicle()
    names = [a for a in sys.argv[1:] if a != "build"]
    for sample in names or SAMPLES:
        report = build(sample, sprite)
        print(
            report["item"],
            "scene",
            report["scene"],
            "route %d cells" % (len(report["route_cells"]) - 1),
            "%.2f s" % report["duration_s"],
            "%.3f s/cell" % report["driving_s_per_cell"],
            "peak %.0f px/s" % report["peak_speed_px_s"],
            "vehicle",
            report["vehicle_px"],
        )


if __name__ == "__main__":
    main()
