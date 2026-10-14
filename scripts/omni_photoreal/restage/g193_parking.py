"""G-193 re-staged: the next vehicle of a row drives into the marked bay of a car park, from above.

The abstract task ("draw the next shape of a large-medium-small-large-medium row in the designated
box") becomes a real car park filmed by a drone looking straight down (owner, 2026-10-13). Each
size is a kind of vehicle: large is a big car, medium a small car, small a motorbike. One row of six
perpendicular bays is painted across the upper half of the picture (white lines, worn like road
paint; the sixth bay, the designated one, in yellow) and opens onto a driving aisle that fills the
lower half. Bays one to five hold parked vehicles in the abstract row's order; the vehicle the
pattern asks for (read from the prompt, here always the motorbike) rides in over a side edge along
the aisle at an unhurried pace, slows, turns in one smooth arc into the sixth bay, straightens and
stops in the middle of it, nose to the top like the others.

An image model photographs each empty car park (``design/plate.png``: no vehicles, no people, no
bay lines) and every vehicle on its own, straight from above on a pure green ground
(``assets/g193_v_*.png``); the bays are painted here and the vehicles pasted with contact shadows
at one scale (60 px per metre), so the geometry is exact and nothing has to be registered.
Writes the empty painted lot (``design/empty.png``), the lot with its parked vehicles
(``design/scene_own.png``) and ``design/scene.png``: that scene after one image-model edit that
lights every vehicle by the ground's sun, if the edit kept everything where it was (else the same
scene). Then the composite, its end frames, the report (``design/composite.json``) and the
polish request of each sample.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_parking.py jobs JOBS.json
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs JOBS.json
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_parking.py scene
    # the image-model edit of each scene, up to three tries (N = 1, 2, 3), each accepted or not
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_parking.py edits E.json N
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs E.json
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_check.py scene
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_parking.py build
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

BENCH = (
    Path(__file__).resolve().parents[3]
    / "outputs/bench500/vbvr-bench/Out-of-Domain_50/G-193_draw_next_sized_shape_data-generator"
)
FAMILY = "G-193"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
ASSETS = restage.RUN / "assets"
W, H = restage.SIZE
FPS = restage.FPS

# ---- geometry (px of the 1280x720 frame; 60 px = 1 m)
PX_M = 60.0
BAYS = 6
BAY_W, BAY_D = 150.0, 300.0
ROW_X0, BACK_Y = 190.0, 70.0  # the row spans x 190 to 1090, y 70 to 370
MOUTH_Y = BACK_Y + BAY_D
LINE_PX = 6
LANE_Y = (MOUTH_Y + H) / 2  # the middle of the aisle (y 370 to 720)
PARK_Y = BACK_Y + BAY_D / 2  # a parked vehicle's centre: the middle of its bay
LENGTH = {"large": 290.0, "medium": 215.0, "small": 125.0}  # px, nose to tail
SIZE_OF = {"large": "big car", "medium": "small car", "small": "motorbike"}
TARGET_WIDTH = {"large": (100.0, 130.0), "medium": (85.0, 110.0), "small": (40.0, 60.0)}

# ---- the drive (seconds, px per second)
HOLD_S = 0.5  # the lot is still, then the motorbike's front reaches the edge
END_HOLD_MIN_S = 0.8  # still at the end, at the least
MIN_S, MAX_S = 5.0, 7.0  # clip length
PACE = 230.0  # steady speed along the aisle, never above PACE_MAX
PACE_MAX = 280.0
TURN_RADIUS = 130.0
ENTER_MARGIN = 6.0  # px the motorbike starts beyond the edge (centre at half its length + this)

# the side the motorbike comes from, per sample (alternating)
SIDE = {"00000": "right", "00001": "left", "00002": "right", "00003": "left", "00004": "right"}

# ---- the vehicles (each photographed alone, from above, on a pure green ground)
VEHICLES = {
    "big_suv": (
        "large",
        "a silver large SUV (a Volvo XC90-style seven-seater) with black roof rails",
    ),
    "big_van": (
        "large",
        "a white panel delivery van (a Ford Transit-style van) with a plain flat roof",
    ),
    "big_pickup": (
        "large",
        "a dark blue double-cab pickup truck (a Toyota Hilux-style truck) with an "
        "open load bed behind the cab",
    ),
    "big_estate": (
        "large",
        "a dark red long estate car (a station wagon, Volvo V90-style) with silver roof rails",
    ),
    "small_red": ("medium", "a red city hatchback (a Fiat 500-style small three-door car)"),
    "small_white": ("medium", "a white supermini hatchback (a Ford Fiesta-style five-door car)"),
    "small_blue": ("medium", "a light blue city car (a Renault Twingo-style small hatchback)"),
    "small_yellow": ("medium", "a yellow small hatchback (a Toyota Aygo-style city car)"),
    "bike_naked": (
        "small",
        "a black naked roadster motorbike with a round headlight, parked, nobody on it",
    ),
    "bike_scooter": (
        "small",
        "a red scooter (a Vespa-style step-through scooter), parked, nobody on it",
    ),
    "bike_cruiser": (
        "small",
        "a chrome and black cruiser motorbike (a Harley-Davidson-style "
        "cruiser), parked, nobody on it",
    ),
    "rider_a": (
        "small",
        "a motorcyclist riding a silver naked motorbike: the rider sits on the "
        "seat leaning forward with both hands on the handlebar, in a bright orange jacket, "
        "dark trousers and a white helmet",
    ),
    "rider_b": (
        "small",
        "a motorcyclist riding a blue-grey touring motorbike: the rider sits on the "
        "seat leaning forward with both hands on the handlebar, in a red and black jacket, "
        "dark trousers and a white helmet",
    ),
}
# Which vehicles stand in bays 1 to 5 (big, small, bike, big, small) and which one arrives.
CAST = {
    "00000": ("big_suv", "small_red", "bike_naked", "big_van", "small_white", "rider_a"),
    "00001": ("big_pickup", "small_blue", "bike_cruiser", "big_estate", "small_yellow", "rider_b"),
    "00002": ("big_van", "small_yellow", "bike_scooter", "big_pickup", "small_red", "rider_a"),
    "00003": ("big_estate", "small_white", "bike_naked", "big_suv", "small_blue", "rider_b"),
    "00004": ("big_suv", "small_yellow", "bike_cruiser", "big_estate", "small_white", "rider_a"),
}

# ---- the car parks. The sun side asked of the image model (it often ignores it) is in
# SUN_ASKED; where the light really is in each photograph is ``SUN`` below.
PLACES = {
    "00000": "the dark grey asphalt of a supermarket car park, with faint polished tyre wear, a "
    "few oil stains, a round iron drain cover and one patch of newer tarmac; along the top edge a "
    "concrete kerb and a planting strip with low shrubs",
    "00001": "the pale grey power-floated concrete deck on the roof of a multi-storey car park, "
    "with hairline cracks, rain stains and a rectangular drain grating; along the top edge a low "
    "concrete parapet wall",
    "00002": "the plain grey concrete block paving of a town-centre car park, laid in a "
    "herringbone pattern of one single grey tone with only slight variation between blocks (NO "
    "red or coloured blocks, NO stripes, NO bands, NO lines of different-coloured blocks), with a "
    "few weeds between the blocks and one small dark patch of replaced blocks; along the top "
    "edge a thin granite kerb and a narrow bed of low shrubs",
    "00003": "a worn grey asphalt car park beside a public park, with patched tarmac, a few oil "
    "stains and the shadows of trees falling across it in places; along the top edge a grass verge "
    "with tree trunks and a low fence",
    "00004": "the smooth, dark, newish tarmac of an office-park car park, with a drain grating, "
    "some tyre wear and the long thin shadow of a lamp post crossing it; along the top edge a "
    "clipped hedge behind a concrete kerb",
}
SUN_ASKED = {
    "00000": (0.8, 0.6),
    "00001": (-0.7, 0.7),
    "00002": (0.6, 0.8),
    "00003": (-0.8, 0.6),
    "00004": (0.7, 0.7),
}
SUN_WORDS = {
    (0.8, 0.6): "low on the left of the picture, so shadows are short and fall to the right",
    (-0.7, 0.7): "high on the upper right of the picture, so shadows are short and fall down and "
    "to the left",
    (0.6, 0.8): "high above the top left of the picture, so shadows are short and fall down and "
    "a little to the right",
    (-0.8, 0.6): "low on the right of the picture, so shadows are short and fall to the left",
    (0.7, 0.7): "high on the upper left of the picture, so shadows are short and fall down and "
    "to the right",
}
# Where the light really is in each photograph, read off its shadows (the shrubs' and the lamp
# post's, the tree shadows, the parapet's): the unit vector a shadow falls along, in image axes.
SUN = {
    "00000": (-0.50, 0.87),
    "00001": (0.10, 0.99),
    "00002": (-0.60, 0.80),
    "00003": (0.30, 0.95),
    "00004": (0.84, 0.55),
}
# The image model draws the kerb or wall along the top edge thicker than asked (60 to 125 px
# where the bays' back line is at y = 70), so the top of each photograph is cut off by this many
# rows and the rest is scaled back up to 1280x720 (at most a 1.11 times enlargement).
CROP_TOP = {"00000": 70, "00001": 46, "00002": 50, "00003": 55, "00004": 0}
STRIP_PX = 56  # the kerb and planting strip or wall: the top of the picture down to here
PLATE_PROMPT = (
    "A real drone photograph looking STRAIGHT DOWN (a perfect top view, no horizon, no "
    "perspective, wide 16:9 picture) at {place}. The paved car park surface fills the whole "
    "picture below the strip at the top edge, which is about one fifteenth of the picture's "
    "height. The surface is completely empty: no vehicles, no people, no shopping trolleys, no "
    "cones, no signs and NO PAINTED LINES, NO BAY MARKINGS, NO ARROWS, NO TEXT of any kind, only "
    "the worn texture of the surface and the few features named. The sun is {sun}. Natural "
    "colour, sharp focus, high resolution."
)
VEHICLE_PROMPT = (
    "A product photograph looking straight down from directly above (the camera points exactly at "
    "the ground, a perfect orthographic top view with no perspective and no side of the vehicle "
    "visible) at one real vehicle: {what}. It is seen entirely from above, so only its roof or "
    "top, bonnet and rear show, with the tops of the tyres just visible at its edges. The "
    "vehicle points to the right, its front at the right. It is entirely inside the picture, "
    "whole and uncropped, alone in the centre with a wide margin round it, on a perfectly flat, "
    "uniform, bright pure green (#00FF00) background with flat even light and no shadows. "
    "Exactly ONE vehicle in the picture, never two. Nothing else in the picture, no text."
)


def asset(name: str) -> Path:
    """A vehicle photograph of the run (``assets/g193_v_<name>.png``)."""
    return ASSETS / f"g193_v_{name}.png"


def design_dir(sample: str) -> Path:
    """The design folder of a sample."""
    return restage.item_dir(f"{FAMILY}/{sample}") / "design"


# ---- reading the abstract task
def pattern_of(sample: str) -> list[str]:
    """The size words of the abstract row, read from the sample's prompt."""
    text = (BENCH / sample / "prompt.txt").read_text()
    return re.search(r"'([a-z-]+)' pattern", text).group(1).split("-")


def next_in(sizes: list[str]) -> str:
    """The size that comes next: the shortest period that explains the row, repeated."""
    for period in range(1, len(sizes) + 1):
        if all(sizes[i] == sizes[i % period] for i in range(len(sizes))):
            return sizes[len(sizes) % period]
    return sizes[0]


# ---- the photographs
def layout() -> np.ndarray:
    """The plan a car park is drawn from: a dark strip along the top, then open surface."""
    plan = np.full((H, W, 3), 170, np.uint8)
    plan[:STRIP_PX] = 55
    return plan


def jobs(path: Path) -> None:
    """Write the jobs file of the five car-park photographs and the vehicle photographs."""
    todo = []
    for sample in SAMPLES:
        folder = design_dir(sample)
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / "layout.png"), layout())
        todo.append({
            "out": str(folder / "plate.png"),
            "sources": [str(folder / "layout.png")],
            "size": [W, H],
            "aspect": "16:9",
            "prompt": PLATE_PROMPT.format(place=PLACES[sample], sun=SUN_WORDS[SUN_ASKED[sample]])
            + " Keep the plan's proportions: the dark band along the top of the plan is the strip "
            "at the top edge of the picture and the light area below it is the open paved surface.",
        })  # fmt: skip
    for name, (_, what) in VEHICLES.items():
        todo.append({"out": str(asset(name)), "aspect": "16:9",
                     "prompt": VEHICLE_PROMPT.format(what=what)})  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- the lot: the photograph with its bays painted on it
def noise(shape: tuple, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """Gaussian-smoothed noise of unit standard deviation."""
    n = cv2.GaussianBlur(rng.standard_normal(shape).astype(np.float32), (0, 0), sigma)
    return n / (float(n.std()) + 1e-6)


def plate_of(sample: str) -> np.ndarray:
    """The car-park photograph with its top cut off (``CROP_TOP``) and scaled back to 1280x720."""
    plate = cv2.imread(str(design_dir(sample) / "plate.png"))
    if plate.shape[:2] != (H, W):
        plate = cv2.resize(plate, (W, H), interpolation=cv2.INTER_AREA)
    crop = CROP_TOP[sample]
    if crop:
        plate = cv2.resize(plate[crop:], (W, H), interpolation=cv2.INTER_CUBIC)
    return plate


def bay_box(k: int) -> list[float]:
    """x, y, w, h of bay ``k`` (0 to 5, left to right), between the lines' centres."""
    return [ROW_X0 + k * BAY_W, BACK_Y, BAY_W, BAY_D]


def bay_centre(k: int) -> tuple[float, float]:
    """Where a vehicle parked in bay ``k`` has its centre: the middle of the bay."""
    return (ROW_X0 + (k + 0.5) * BAY_W, PARK_Y)


WHITE, YELLOW = (238, 241, 243), (40, 186, 235)  # BGR paint


def rect_distance(xs: np.ndarray, ys: np.ndarray, x0: float, x1: float, y0: float, y1: float
                  ) -> np.ndarray:  # fmt: skip
    """Signed distance (px, negative inside) to an axis-aligned rectangle."""
    qx = np.abs(xs - (x0 + x1) / 2) - (x1 - x0) / 2
    qy = np.abs(ys - (y0 + y1) / 2) - (y1 - y0) / 2
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)


def paint_lines(plate: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """The photograph with the six bays painted on it, and a label of where (1 white, 2 yellow).

    White lines, the sixth bay's in yellow.

    The lines are the two sides and the back of each bay (open to the aisle). They are worn like
    road paint: the edge is rough, the paint thin in places so the surface shows through and
    thinner still towards the aisle where wheels run over it, and its brightness follows the
    surface's own light (shadow, sheen and grain), so it reads as paint on this ground.
    """
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY).astype(np.float32)
    sheen = np.clip(cv2.GaussianBlur(gray, (0, 0), 14) / max(float(np.median(gray)), 1.0), 0.6, 1.4)
    grain = np.clip(gray / (cv2.GaussianBlur(gray, (0, 0), 3) + 1e-3), 0.8, 1.2)
    light = (sheen**0.85 * grain)[..., None]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    half = LINE_PX / 2
    white = np.full((H, W), 1e4, np.float32)
    yellow = white.copy()
    for k in range(BAYS + 1):  # the side lines
        sd = rect_distance(xs, ys, ROW_X0 + k * BAY_W - half, ROW_X0 + k * BAY_W + half,
                           BACK_Y - half, MOUTH_Y)  # fmt: skip
        (yellow if k >= BAYS - 1 else white)[:] = np.minimum(yellow if k >= BAYS - 1 else white, sd)
    for k in range(BAYS):  # the back lines
        sd = rect_distance(xs, ys, ROW_X0 + k * BAY_W, ROW_X0 + (k + 1) * BAY_W,
                           BACK_Y - half, BACK_Y + half)  # fmt: skip
        (yellow if k == BAYS - 1 else white)[:] = np.minimum(yellow if k == BAYS - 1 else white, sd)
    wobble, fine, low, chip = (noise((H, W), s, rng) for s in (1.3, 0.8, 5.0, 7.0))
    near_mouth = np.clip((ys - (MOUTH_Y - 130)) / 130, 0, 1) ** 1.5
    wear = (0.94 - 0.09 * np.clip(low, 0, 3) - 0.10 * np.clip(fine - 1.2, 0, 2)
            - 0.34 * near_mouth * np.clip(0.45 + 0.6 * chip, 0, 1.4))  # fmt: skip
    wear = np.clip(wear, 0.35, 0.95)
    canvas = plate.astype(np.float32)
    label = np.zeros((H, W), np.uint8)
    for number, (sd, colour) in enumerate(((white, WHITE), (yellow, YELLOW)), start=1):
        edge = np.clip(0.5 - (sd + 0.35 * wobble), 0.0, 1.0)
        label[edge > 0.5] = number
        alpha = (edge * wear)[..., None]
        canvas = canvas * (1 - alpha) + np.array(colour, np.float32) * light * alpha
    return np.clip(canvas, 0, 255).astype(np.uint8), label


def exposure(plate: np.ndarray) -> float:
    """Gain that puts a studio-lit vehicle photograph on this car park's exposure."""
    return float(np.clip(cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY).mean() / 115.0, 0.95, 1.12))


# ---- the vehicles
LENGTH_PX = {  # px nose to tail at 60 px per metre (metres in the comments)
    "big_suv": 288.0,  # 4.8
    "big_van": 290.0,  # 4.8
    "big_pickup": 290.0,  # 4.8
    "big_estate": 288.0,  # 4.8
    "small_red": 205.0,  # 3.4
    "small_white": 222.0,  # 3.7
    "small_blue": 212.0,  # 3.5
    "small_yellow": 208.0,  # 3.5
    "bike_naked": 126.0,  # 2.1
    "bike_scooter": 118.0,  # 2.0
    "bike_cruiser": 134.0,  # 2.2
    "rider_a": 125.0,  # 2.1
    "rider_b": 130.0,  # 2.2
}
# The image model drew these two facing left, though asked for right: mirrored about the
# vertical axis (a top view mirrored is still a top view) so that every sprite faces right.
FLIP = ("big_suv", "small_red")
REDDEN = {"small_red": 0.4, "big_estate": 0.5}  # cap on green, as a share of red
REACH = {"large": 26.0, "medium": 20.0, "small": 16.0}  # px a vehicle's cast shadow reaches


def sprite_of(name: str) -> dict:
    """A vehicle cut out of its photograph (its biggest piece, holes filled), ``LENGTH_PX`` long.

    The photographs show every vehicle pointing right. A vehicle is scaled by its length only, so
    its width is the photographed vehicle's own (never stretched to a bigger class's).
    """
    sheet = cv2.imread(str(asset(name)))
    if name in REDDEN:  # the ground's green lights the flanks of a red body: pull it back
        b, g, r = (sheet[..., k].astype(np.float32) for k in range(3))
        red = ((r - b) > 40) & ((g - np.maximum(r, b)) <= 40)  # the body, not glass or the ground
        sheet[..., 1] = np.where(red, np.minimum(g, REDDEN[name] * r), g).astype(np.uint8)
    if name in FLIP:
        sheet = cv2.flip(sheet, 1)
    found = max(restage.cutouts(sheet, min_area=20000), key=lambda f: float(f["alpha"].sum()))
    solid = (found["alpha"] > 0.5).astype(np.uint8)
    outside = np.pad(1 - solid, 1, constant_values=1)
    cv2.floodFill(outside, None, (0, 0), 2)
    holes = outside[1:-1, 1:-1] == 1
    alpha = np.maximum(found["alpha"], holes.astype(np.float32))
    h, w = alpha.shape
    scale = LENGTH_PX[name] / w
    size = (int(round(LENGTH_PX[name])), max(int(round(h * scale)), 2))
    return {
        "bgr": cv2.resize(found["bgr"], size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
        "name": name,
        "holes_px": int(holes.sum()),
    }


def cast(canvas: np.ndarray, alpha: np.ndarray, sun: tuple[float, float], reach: float,
         blur: float, strength: float) -> np.ndarray:  # fmt: skip
    """The shadow of a standing object: its silhouette swept ``reach`` px along the sun's shadow."""
    swept = alpha.copy()
    if reach > 0:
        for u in np.linspace(0.0, 1.0, 7)[1:]:
            shift = np.float32([[1, 0, sun[0] * reach * u], [0, 1, sun[1] * reach * u]])
            swept = np.maximum(
                swept, cv2.warpAffine(alpha, shift, (alpha.shape[1], alpha.shape[0]))
            )
    soft = cv2.GaussianBlur(swept, (0, 0), blur) * strength
    return canvas * (1 - soft[..., None])


SHADE = 0.14  # how much brighter the sun side of a vehicle is, and darker the far side
_GRID: dict[tuple, np.ndarray] = {}


def sun_shade(shape: tuple, centre: tuple[float, float], sun: tuple[float, float],
              radius: float) -> np.ndarray:  # fmt: skip
    """Per-pixel factor across a vehicle: brighter towards the sun, darker away from it."""
    if shape[:2] not in _GRID:
        _GRID[shape[:2]] = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    ys, xs = _GRID[shape[:2]]
    along = ((xs - centre[0]) * sun[0] + (ys - centre[1]) * sun[1]) / radius
    return (1.0 - SHADE * np.clip(along, -1.0, 1.0))[..., None]


def put(
    canvas: np.ndarray,
    sprite: dict,
    centre: tuple[float, float],
    heading: float,
    sun: tuple[float, float],
    reach: float,
    gain: float,
    scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """``sprite`` on ``canvas`` at ``centre``, nose along ``heading`` (0 = right, 90 = down, deg).

    A contact shadow goes all round it, a cast shadow falls away from the sun and the sun side is
    a little brighter than the far side. ``scale`` is for the check's deliberately wrong videos.
    """
    bgr, alpha = restage.placed(sprite, centre, -heading, scale, canvas.shape)
    canvas = cast(canvas, alpha, sun, 0.0, 3.5, 0.30)
    canvas = cast(canvas, alpha, sun, reach, 2.5, 0.42)
    radius = scale * max(sprite["alpha"].shape) / 2
    lit = bgr.astype(np.float32) * gain * sun_shade(canvas.shape, centre, sun, radius)
    canvas = restage.over(canvas, np.clip(lit, 0, 255), alpha)
    return canvas, alpha


def box_of(alpha: np.ndarray) -> list[int]:
    """x, y, w, h of where an alpha is above one half."""
    ys, xs = np.nonzero(alpha > 0.5)
    return [
        int(xs.min()),
        int(ys.min()),
        int(xs.max() - xs.min() + 1),
        int(ys.max() - ys.min() + 1),
    ]


def scene_of(sample: str) -> dict:
    """The empty painted lot and the lot with its five parked vehicles (no motorbike yet)."""
    plate = plate_of(sample)
    rng = np.random.default_rng(193000 + int(sample))
    empty, lines = paint_lines(plate, rng)
    gain, sun = exposure(plate), tuple(np.array(SUN[sample]) / np.linalg.norm(SUN[sample]))
    canvas = empty.astype(np.float32)
    parked = []
    label = np.zeros((H, W), np.uint8)  # which parked vehicle covers each pixel (1 to 5)
    for k, name in enumerate(CAST[sample][:5]):
        sprite = sprite_of(name)
        size = VEHICLES[name][0]
        cx, cy = bay_centre(k)
        cx, cy = cx + float(rng.uniform(-2, 2)), cy + float(rng.uniform(-3, 3))
        heading = -90.0 + float(rng.uniform(-1.2, 1.2))  # nose to the top, near enough straight
        canvas, alpha = put(canvas, sprite, (cx, cy), heading, sun, REACH[size], gain)
        label[alpha > 0.5] = k + 1
        parked.append({
            "bay": k + 1, "kind": SIZE_OF[size], "size": size, "model": name,
            "box": box_of(alpha), "centre": [round(cx, 1), round(cy, 1)],
            "heading": round(heading, 2), "sprite_px": [int(sprite["alpha"].shape[1]),
                                                        int(sprite["alpha"].shape[0])],
        })  # fmt: skip
    return {"empty": empty, "scene": np.clip(canvas, 0, 255).astype(np.uint8), "parked": parked,
            "gain": gain, "sun": sun, "label": label, "lines": lines}  # fmt: skip


# ---- the drive
def drive_path(side: str, length: float) -> dict:
    """The motorbike's centre line, every 0.5 px, and its heading: aisle, one arc, straight in.

    It comes in over the ``side`` edge along the middle of the aisle, turns through a quarter
    circle of ``TURN_RADIUS`` into the line of the sixth bay and runs straight to the middle of
    the bay. Heading is degrees (0 = right, 90 = down); it always follows the path.
    """
    x6, radius = bay_centre(BAYS - 1)[0], TURN_RADIUS
    if side == "right":
        start, lane_end, sign = W + length / 2 + ENTER_MARGIN, x6 + radius, -1.0
    else:
        start, lane_end, sign = -length / 2 - ENTER_MARGIN, x6 - radius, 1.0
    lane = abs(lane_end - start)
    arc = np.pi / 2 * radius
    straight = LANE_Y - radius - PARK_Y
    total = lane + arc + straight
    s = np.arange(0.0, total + 0.25, 0.5)
    xy = np.zeros((len(s), 2))
    heading = np.zeros(len(s))
    for i, v in enumerate(s):
        if v <= lane:
            xy[i] = (start + sign * v, LANE_Y)
            heading[i] = 180.0 if side == "right" else 0.0
        elif v <= lane + arc:
            u = (v - lane) / radius  # radians turned
            centre = (lane_end, LANE_Y - radius)
            # from the bottom of the circle (pi/2 in image axes) round to its side, then up
            theta = np.pi / 2 + u if side == "right" else np.pi / 2 - u
            heading[i] = np.degrees(theta) + (90.0 if side == "right" else -90.0)
            xy[i] = (centre[0] + radius * np.cos(theta), centre[1] + radius * np.sin(theta))
        else:
            xy[i] = (x6, LANE_Y - radius - (v - lane - arc))
            heading[i] = -90.0
    return {"s": s, "xy": xy, "heading": heading, "total": float(total), "lane": float(lane),
            "arc": float(arc)}  # fmt: skip


BRAKE = 250.0  # px/s^2: the steady braking that ends the drive
TURN_SHARE = 0.85  # share of the aisle speed through the turn and the straight into the bay


def speed_profile(path: dict, lane_speed: float) -> np.ndarray:
    """Speed (px/s) along the path: steady on the aisle, easing into the turn, braking to a stop."""
    s, total, lane = path["s"], path["total"], path["lane"]
    slow = lane_speed * TURN_SHARE
    ease_from = lane - 130.0
    v = np.full(len(s), lane_speed)
    ramp = np.clip((s - ease_from) / 130.0, 0, 1)
    v = lane_speed + (slow - lane_speed) * ramp
    brake = np.sqrt(2 * BRAKE * np.maximum(total - s, 0.25))
    return np.minimum(v, brake)


def timing(path: dict, lane_speed: float) -> dict:
    """Seconds the drive takes at ``lane_speed`` and the (time, distance) table to invert."""
    v = speed_profile(path, lane_speed)
    mid = (v[:-1] + v[1:]) / 2
    dt = 0.5 / np.maximum(mid, 1.0)
    t = np.concatenate([[0.0], np.cumsum(dt)])
    return {"t": t, "speed": v, "move_s": float(t[-1])}


def plan_drive(path: dict) -> dict:
    """Pick the aisle speed and the clip length: pace ``PACE``, quicker (up to ``PACE_MAX``) only
    when the clip would run past ``MAX_S`` or the motorbike would be still for less than
    ``END_HOLD_MIN_S`` at the end (counted in frames), and at least ``MIN_S`` long."""
    lane_speed = PACE
    while True:
        fit = timing(path, lane_speed)
        need = HOLD_S + fit["move_s"] + END_HOLD_MIN_S
        seconds = float(min(max(np.ceil(need * 2) / 2, MIN_S), MAX_S))
        count = int(round(seconds * FPS))
        _, _, covered = positions(path, {"t": fit["t"]}, count)
        stop = int(np.argmax(covered >= path["total"] - 0.5))
        if (need <= MAX_S and (count - stop) / FPS >= END_HOLD_MIN_S - 1e-6) or (
            lane_speed >= PACE_MAX
        ):
            break
        lane_speed += 2.0
    return {"lane_speed": lane_speed, "seconds": seconds, "need_s": need, **fit}


def positions(
    path: dict, plan: dict, count: int, limit: float | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centre, heading and distance covered of the motorbike in each of ``count`` frames.

    ``limit`` stops it that far along its path (for the check's deliberately wrong videos).
    """
    t = np.arange(count) / FPS
    covered = np.interp(t - HOLD_S, plan["t"], path["s"], left=0.0)
    covered = np.where(t - HOLD_S >= plan["t"][-1], path["s"][-1], covered)
    if limit is not None:
        covered = np.minimum(covered, limit)
    centre = np.stack([np.interp(covered, path["s"], path["xy"][:, k]) for k in (0, 1)], axis=1)
    heading = np.interp(covered, path["s"], path["heading"])
    return centre, heading, covered


def render(
    scene: np.ndarray,
    sprite: dict,
    centres: np.ndarray,
    headings: np.ndarray,
    sun: tuple[float, float],
    gain: float,
    reach: float | None = None,
    scales: np.ndarray | None = None,
) -> tuple[list[np.ndarray], list[int]]:
    """Every frame: the scene with the motorbike (and its shadows) at the planned centre and
    heading, and the area (px) of its alpha inside the picture. ``scales`` is per-frame, for the
    check's deliberately wrong videos."""
    base = scene.astype(np.float32)
    frames, areas = [], []
    for k in range(len(centres)):
        frame, alpha = put(
            base, sprite, tuple(centres[k]), float(headings[k]), sun,
            REACH["small"] if reach is None else reach, gain,
            1.0 if scales is None else float(scales[k]),
        )  # fmt: skip
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        areas.append(int((alpha > 0.5).sum()))
    return frames, areas


# ---- the scene (lot, bays, parked vehicles) and its image-model edit
EDIT_PROMPT = (
    "Make this one real aerial drone photograph of a car park: light every vehicle by the same "
    "sun as the ground, with real reflections on glass and paint and natural contact shadows; "
    "keep every vehicle exactly where it is, at its size, colour and model; keep every painted "
    "line exactly where it is; add nothing and remove nothing."
)
TRIES = 3  # image-model edits of a scene (scene_edit1.png to scene_edit3.png) before keeping ours


def stage_scene(sample: str) -> dict:
    """Build the scene without the motorbike and save it (``scene_own.png``) with its labels.

    Writes ``empty.png`` (painted lot, no vehicles), ``scene_own.png`` (the lot with its five
    parked vehicles: the source of the image-model edit), ``parked_label.png`` and
    ``lines_label.png`` (where each parked vehicle and each painted line is), and ``scene.json``.
    ``scene.png`` is the scene the composite is built on: ``scene_own.png`` until an edit has been
    accepted (``g193_check.py scene``).
    """
    folder = design_dir(sample)
    made = scene_of(sample)
    cv2.imwrite(str(folder / "empty.png"), made["empty"])
    cv2.imwrite(str(folder / "scene_own.png"), made["scene"])
    cv2.imwrite(str(folder / "parked_label.png"), made["label"])
    cv2.imwrite(str(folder / "lines_label.png"), made["lines"])
    cv2.imwrite(str(folder / "scene.png"), made["scene"])
    saved = {"parked": made["parked"], "gain": made["gain"], "sun": list(made["sun"]),
             "scene": "own", "edit": None}  # fmt: skip
    (folder / "scene.json").write_text(json.dumps(saved, indent=1))
    return saved


def edit_jobs(path: Path, number: int) -> None:
    """Photograph jobs of the ``number``-th image-model edit, for scenes not yet accepted."""
    todo = []
    for sample in SAMPLES:
        folder = design_dir(sample)
        saved = json.loads((folder / "scene.json").read_text())
        if saved["scene"] == "edited" or saved.get("edit_done"):
            continue
        todo.append({
            "out": str(folder / f"scene_edit{number}.png"),
            "sources": [str(folder / "scene_own.png")],
            "size": [W, H],
            "aspect": "16:9",
            "prompt": EDIT_PROMPT,
        })  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- one sample
PROMPT = (
    "Make Video1 look like real drone footage, looking straight down, of the car park in Image1. "
    "From about half a second in, a motorbike with a rider rides in over the {side} edge along "
    "the aisle, turns into the empty bay with the yellow lines and stops in the middle of it by "
    "{stop} s. Image1 is the first frame. Keep the motorbike exactly where Video1 has it in every "
    "frame, at exactly its size in Video1: it never grows, and there is only ever one moving "
    "vehicle. The five parked vehicles, the painted lines and the ground never move or change."
)


# Samples whose image-model edit was accepted but kept out of the film: Omni polish redrew the
# motorbike (a different, bigger bike and rider with a long shadow, area 2 to 6 times the
# composite's) in every one of the draws made on the edited scene, with the blue-grey and the
# orange rider, a size-anchoring sentence added to the prompt, and a slower or quicker drive.
PASTED_AFTER_ALL = {
    "00003": "Omni redrew a bigger, different motorbike on the edited scene in 10 of 10 draws",
}


def build(sample: str) -> dict:
    """Lot, scene, composite, end frames, report and polish request of one sample."""
    item = f"{FAMILY}/{sample}"
    folder = design_dir(sample)
    pattern = pattern_of(sample)
    wanted = next_in(pattern)
    assert wanted == "small" and pattern[:5] == ["large", "medium", "small", "large", "medium"], (
        sample, pattern)  # fmt: skip
    if not (folder / "scene.json").exists():
        stage_scene(sample)
    saved = json.loads((folder / "scene.json").read_text())
    scene = cv2.imread(str(folder / "scene.png"))
    sun, gain = tuple(saved["sun"]), saved["gain"]
    rider = CAST[sample][5]
    sprite = sprite_of(rider)
    length = float(sprite["alpha"].shape[1])
    path = drive_path(SIDE[sample], length)
    plan = plan_drive(path)
    count = int(round(plan["seconds"] * FPS))
    centres, headings, covered = positions(path, plan, count)
    reach = saved.get("reach", REACH)["small"]
    frames, areas = render(scene, sprite, centres, headings, sun, gain, reach)
    full = max(areas)
    enter = next(k for k, a in enumerate(areas) if a > 0)
    stop = next(k for k in range(count) if covered[k] >= path["total"] - 0.5)
    seconds = count / FPS
    spec = {
        "prompt": PROMPT.format(side=SIDE[sample], stop=f"{np.ceil((stop / FPS) * 10) / 10:.1f}")
        + restage.LOCK.replace(", and show no people or hands", ""),
        "references": ["first.png"],
        "duration_s": round(seconds, 3),
    }
    restage.write_design(item, frames, spec)
    speed = np.linalg.norm(np.diff(centres, axis=0), axis=1) * FPS
    report = {
        "item": item,
        "pattern": pattern,
        "next_size": wanted,
        "arriving_kind": SIZE_OF[wanted],
        "light_unit": [round(float(v), 4) for v in sun],
        "gain": round(gain, 4),
        "crop_top": CROP_TOP[sample],
        "scale_px_per_m": PX_M,
        "bays": {
            "count": BAYS, "x0": ROW_X0, "y0": BACK_Y, "width": BAY_W, "depth": BAY_D,
            "mouth_y": MOUTH_Y, "line_px": LINE_PX, "designated": BAYS,
            "boxes": [[round(v, 1) for v in bay_box(k)] for k in range(BAYS)],
            "designated_box": [round(v, 1) for v in bay_box(BAYS - 1)],
            "lane_y": LANE_Y, "park_y": PARK_Y,
        },  # fmt: skip
        "scene": saved["scene"],
        "scene_edit": saved["edit"],
        "parked": saved["parked"],
        "arriving": {
            "size": wanted, "kind": SIZE_OF[wanted], "model": rider, "side": SIDE[sample],
            "sprite_px": [int(sprite["alpha"].shape[1]), int(sprite["alpha"].shape[0])],
            "full_area_px": full, "target_bay": BAYS,
        },  # fmt: skip
        "fps": FPS,
        "frames": count,
        "duration_s": round(seconds, 3),
        "enter_frame": enter,
        "stop_frame": stop,
        "hold_start_s": HOLD_S,
        "hold_end_s": round((count - stop) / FPS, 3),
        "lane_speed_px_s": plan["lane_speed"],
        "peak_speed_px_s": round(float(speed.max()), 1),
        "path_px": round(path["total"], 1),
        "visible_area_px": areas,
        "centres": centres.round(1).tolist(),
        "headings": headings.round(1).tolist(),
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """``jobs FILE`` / ``edits FILE N`` write photograph jobs, ``scene`` builds the scenes
    (before the edit), otherwise build the samples named (on ``design/scene.png``)."""
    args = sys.argv[1:]
    if args[:1] == ["jobs"]:
        jobs(Path(args[1]))
        return
    if args[:1] == ["edits"]:
        edit_jobs(Path(args[1]), int(args[2]))
        return
    if args[:1] == ["scene"]:
        for sample in args[1:] or SAMPLES:
            stage_scene(sample)
            print(sample, "scene built")
        return
    names = [a for a in args if a != "build"]
    for sample in names or SAMPLES:
        r = build(sample)
        print(
            r["item"], "pattern", "-".join(r["pattern"]), "next", r["next_size"],
            "| side", r["arriving"]["side"], "%.2f s" % r["duration_s"],
            "enter f%d stop f%d" % (r["enter_frame"], r["stop_frame"]),
            "still at end %.2f s" % r["hold_end_s"],
            "lane %.0f peak %.0f px/s" % (r["lane_speed_px_s"], r["peak_speed_px_s"]),
            "path %.0f px" % r["path_px"],
            "bike", r["arriving"]["model"], r["arriving"]["sprite_px"],
            "scene", r["scene"],
            "parked", [(p["model"], p["sprite_px"]) for p in r["parked"]],
        )  # fmt: skip


if __name__ == "__main__":
    main()
