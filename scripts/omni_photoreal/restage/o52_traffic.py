"""O-52 re-staged: a real city crossroad, two traffic lights that swap, and traffic that obeys them.

The abstract task (a countdown on traffic light A, light B the opposite colour, a swap when the
count reaches 0) is staged at a real junction seen from a high corner: two streets cross at right
angles, a signal pole stands in the foreground on each side (the left one carries light A and
governs street A, the right one light B and street B), each with a three-lamp head and a
countdown display. The photograph (``design/plate.png``, image model, text only) has no vehicles
and every lamp and display dark. Everything the task asks for is then drawn on it by code, so the
answer holds by construction:

* the lamps: A's red and B's green lit at the start, A's green and B's red lit after the swap
  (linear light, with bloom, as in ``o33_lights.py``); unlit lamps stay dark glass;
* the count: red seven-segment digits on each display that has one, one number per equal beat,
  blank from the swap on;
* the traffic: six or seven photographed cars (cut-outs on a green ground) placed on lanes that are
  straight lines of the ground plane. The plane is a pinhole camera fitted to the photograph's
  vanishing points, so a car's size and heading follow its place. Two or three cars wait at A's
  stop line while cars drive through on street B; at the swap a car on B that has not reached
  its stop line brakes to it, a car in the junction clears it, and about half a second later the
  waiting cars on A set off one after another. The builder checks that no car enters the
  junction box against its light and that no two cars overlap.

Writes the composite, its end frames, the polish request and ``design/composite.json`` (lamps,
displays, the count shown in every frame, the swap frame and every car's lane, size and place in
every frame) of each sample.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o52_traffic.py [00000 00003]
"""

from __future__ import annotations

import glob
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-52_*"))[0])
ASSETS = restage.RUN / "assets"
W, H = restage.SIZE
FPS = restage.FPS
RAMP_S = 0.12  # a lamp fades in or out over this long at the swap
LANE_M = 3.5  # lane width, metres
ROAD_HALF_M = 10.5  # half width of a street (the check looks for stray cars on the road)
CAR_ACCEL, CAR_BRAKE, CAR_TOP, CAR_CLEAR = 4.5, 3.5, 9.0, 3.0  # m/s^2 (set off, brake, clear), m/s
GO_DELAY_S = (0.5, 1.2, 1.8)  # waiting cars set off this long after the swap, one after another
SEGMENTS = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg",
            7: "abc", 8: "abcdefg", 9: "abcdfg"}  # fmt: skip
LAMP_COLOURS = {"red": (255, 45, 35), "amber": (255, 170, 40), "green": (40, 255, 130)}  # RGB

# Per sample. ``camera``: horizon row, the two street vanishing points' columns, the junction
# centre's pixel and the camera height in metres (fitted by eye to the photograph's markings:
# the zebra crossings and the pavement corners then fall where they do in the picture).
# ``lamps``: per head, three (cx, cy, rx, ry) lens ellipses red/amber/green, read off the
# photograph; ``display``: screen corners, clockwise from top left. ``half``: half width of the
# junction box, ``stop``: where a car's centre stands at its stop line (metres from the centre).
# ``foreground``: polygons of what stands in front of the road (heads, display boxes, poles):
# "fill" polygons are taken whole, "dark" ones only where the photograph is dark.
# ``cars``: name, street, cut-out (sheet, index), mirrored, length (m), lane, travel direction
# (-1 toward the camera), start coordinate along the street (m from the centre) and the
# motion programme (see ``trajectory``).
SAMPLES = {
    "00000": {
        "duration": 10, "swap_s": 7.4, "a_count": 9, "b_count": None, "dim": 0.88,
        "camera": {"horizon": 179, "vp": (1281, -1), "centre": (628, 362), "height": 5.0},
        "half": 7.8, "stop": 19.7,
        "lamps": {
            "A": [(314, 128, 18, 22), (321, 216, 17.5, 21), (326, 304, 15.5, 17.5)],
            "B": [(971, 131, 16, 19), (964, 215, 16, 17.5), (957, 298, 13, 16.5)],
        },
        "display": {"A": [(298, 388), (378, 386), (381, 454), (302, 468)],
                    "B": [(913, 372), (982, 376), (984, 448), (913, 440)]},
        "foreground": [
            ("fill", [(238, 52), (360, 56), (378, 330), (372, 350), (268, 358), (250, 345)]),
            ("dark", [(186, 360), (400, 360), (400, 500), (186, 500)], 100),
            ("dark", [(294, 470), (330, 470), (344, 720), (303, 720)]),
            ("fill", [(925, 55), (1035, 50), (1048, 70), (1040, 330), (1015, 350), (930, 350),
                      (907, 335)]),
            ("dark", [(886, 352), (1092, 352), (1092, 484), (886, 484)], 100),
            ("dark", [(942, 462), (978, 462), (968, 720), (932, 720)]),
        ],
        "cars": [
            {"name": "A1", "street": "A", "sheet": "front_left_a2", "index": 1, "length": 4.5,
             "lane": 2, "x0": 17.4, "program": "queue", "go": 0},
            {"name": "A2", "street": "A", "sheet": "front_left_a2", "index": 0, "length": 4.1,
             "lane": 1, "x0": 18.6, "program": "queue", "go": 1},
            {"name": "B1", "street": "B", "sheet": "front_left_b", "index": 0, "length": 4.6,
             "lane": -1, "x0": 11.0, "program": "cruise", "v": 5.5, "mirror": True},
            {"name": "B2", "street": "B", "sheet": "front_left_c", "index": 0, "length": 4.2,
             "lane": -2, "x0": -1.0, "program": "cruise", "v": 5.5, "mirror": True},
            {"name": "B3", "street": "B", "sheet": "front_left_b", "index": 2, "length": 4.6,
             "lane": -1, "x0": 36.0, "program": "cruise", "v": 4.9, "clear": 8.0,
             "mirror": True},
            {"name": "B4", "street": "B", "sheet": "front_left_b", "index": 1, "length": 4.5,
             "lane": -2, "x0": 60.2, "program": "stop", "v": 5.0, "mirror": True},
        ],
    },
    "00003": {
        "duration": 8, "swap_s": 5.4, "a_count": 6, "b_count": 5, "dim": 0.75,
        "camera": {"horizon": 127, "vp": (1210, 70), "centre": (646, 305), "height": 5.0},
        "half": 8.2, "stop": 15.2,
        "lamps": {
            "A": [(384, 361, 14, 17), (395, 412, 13, 15), (402, 458, 11, 15)],
            "B": [(905, 352, 10, 13), (895, 402, 10, 11), (889, 450, 8, 11)],
        },
        "display": {"A": [(386, 522), (448, 504), (451, 549), (397, 574)],
                    "B": [(830, 498), (910, 506), (906, 546), (833, 540)]},
        "foreground": [
            ("dark", [(316, 294), (422, 298), (442, 492), (332, 512)], 95),
            ("dark", [(360, 478), (472, 478), (472, 584), (360, 584)], 100),
            ("dark", [(256, 270), (296, 270), (398, 720), (352, 720)], 90),
            ("dark", [(848, 282), (972, 286), (974, 420), (914, 504), (848, 482)], 95),
            ("dark", [(812, 466), (922, 466), (922, 572), (812, 572)], 100),
            ("dark", [(995, 258), (1032, 258), (940, 720), (898, 720)], 90),
        ],
        "cars": [
            {"name": "A1", "street": "A", "sheet": "front_left_a2", "index": 1, "length": 4.5,
             "lane": 2, "x0": 14.6, "program": "queue", "go": 0},
            {"name": "A2", "street": "A", "sheet": "front_left_b", "index": 0, "length": 4.6,
             "lane": 1, "x0": 15.2, "program": "queue", "go": 1},
            {"name": "A3", "street": "A", "sheet": "front_left_a2", "index": 0, "length": 4.1,
             "lane": 1, "x0": 23.0, "program": "queue", "go": 2},
            {"name": "B1", "street": "B", "sheet": "front_left_a2", "index": 2, "length": 4.9,
             "lane": 1, "x0": 10.0, "program": "cruise", "v": 5.5, "mirror": True},
            {"name": "B2", "street": "B", "sheet": "front_left_c", "index": 1, "length": 4.7,
             "lane": 2, "x0": -2.0, "program": "cruise", "v": 5.0, "mirror": True},
            {"name": "B3", "street": "B", "sheet": "front_left_c", "index": 2, "length": 4.7,
             "lane": 1, "x0": 28.0, "program": "cruise", "v": 5.2, "clear": 8.0, "mirror": True},
            {"name": "B4", "street": "B", "sheet": "front_left_b", "index": 1, "length": 4.5,
             "lane": 1, "x0": 45.7, "program": "stop", "v": 5.0, "mirror": True},
        ],
    },
}  # fmt: skip
PROMPT = (
    "Make Video1 look like real camera footage of the city crossroad in Image1: cars wait at a red "
    "light and other cars drive through on green; the countdown under the red light runs down, "
    "then the two lights swap and the waiting cars drive off. Image1 is the first frame. Keep "
    "every car's exact place, size and speed in every frame the same as in Video1, with exactly "
    "the cars of Video1 and no others; keep each traffic light's lamps exactly as lit as in "
    "Video1 in every frame, and the numbers on the displays exactly as Video1 shows them. The "
    "buildings, the poles and the street never move or change." + restage.LOCK
)


# ---- the ground plane
class Camera:
    """A pinhole camera fitted to a photograph: ground (X right, Z forward, metres) <-> pixels.

    The horizon row and the columns of the two street vanishing points fix the focal length (the
    streets are at right angles) and the pitch; the junction centre's pixel places the ground
    origin; the height sets the scale.
    """

    def __init__(self, horizon: float, vp: tuple[float, float], centre: tuple[float, float],
                 height: float, cx: float = W / 2, cy: float = H / 2) -> None:  # fmt: skip
        self.cx, self.cy, self.height = cx, cy, height
        u1, u2 = vp
        self.horizon = horizon
        self.f = math.sqrt(-((u1 - cx) * (u2 - cx) + (horizon - cy) ** 2))
        self.pitch = math.atan((cy - horizon) / self.f)

        def along(u: float) -> np.ndarray:
            v = np.array([(u - cx) / self.f, 1 / math.cos(self.pitch)])
            return v / np.linalg.norm(v)

        self.axis = {"A": along(u1), "B": along(u2)}  # unit (X, Z) of each street, away from us
        self.origin = np.array(self.ground(*centre))

    def ground(self, u: float, v: float) -> tuple[float, float]:
        """The ground point (X, Z) seen at a pixel."""
        x, up = (u - self.cx) / self.f, -(v - self.cy) / self.f
        t = self.height / (math.sin(self.pitch) - up * math.cos(self.pitch))
        return t * x, t * (up * math.sin(self.pitch) + math.cos(self.pitch))

    def project(self, ground: np.ndarray | tuple, up: float = 0.0) -> tuple[float, float]:
        """The pixel of a ground point (``up`` metres above the ground)."""
        x, z = float(ground[0]), float(ground[1])
        below = up - self.height
        v_up = below * math.cos(self.pitch) + z * math.sin(self.pitch)
        depth = -below * math.sin(self.pitch) + z * math.cos(self.pitch)
        return self.cx + self.f * x / depth, self.cy - self.f * v_up / depth

    def place(self, street: str, along: float, across: float, toward: int) -> np.ndarray:
        """Ground point ``along`` metres down a street from the centre and ``across`` metres to
        the right of a car travelling in direction ``toward`` (-1: to the camera's side)."""
        axis = self.axis[street]
        heading = axis * toward
        right = np.array([heading[1], -heading[0]])
        return self.origin + axis * along + right * across

    def heading(self, street: str, toward: int) -> np.ndarray:
        """Unit (X, Z) travel direction."""
        return self.axis[street] * toward


# ---- cut-outs
def load_sprites() -> dict[str, dict]:
    """Every car cut-out: ``bgr``, ``alpha`` (holes filled) and the image heading of its length.

    Heading in degrees, image axes (0 = to the right, 90 = down); the front-left sheets point
    down-left, the rear-left sheets point up-right (their cars drive away: mirror them to go left).
    """
    out: dict[str, dict] = {}
    for sheet in ("front_left_a2", "front_left_b", "front_left_c"):
        image = cv2.imread(str(ASSETS / f"o52_{sheet}.png"))
        cars = [f for f in restage.cutouts(image, min_area=20000) if f["box"][3] >= 300]
        for index, found in enumerate(cars):
            bgr, alpha = found["bgr"], found["alpha"]
            scale = 520 / alpha.shape[1]
            bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            alpha = cv2.resize(alpha, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            solid = (alpha > 0.5).astype(np.uint8)
            contours, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            filled = np.zeros_like(solid)
            cv2.drawContours(filled, contours, -1, 1, -1)
            alpha = np.maximum(alpha, cv2.GaussianBlur(filled.astype(np.float32), (3, 3), 0) * 0.98)
            out[f"{sheet}:{index}"] = {"bgr": bgr, "alpha": np.clip(alpha, 0, 1)}
    return out


def heading_of(alpha: np.ndarray, pointing_right: bool) -> float:
    """Image heading (degrees) of a cut-out's length: its principal axis, signed by the pose."""
    m = cv2.moments((alpha > 0.5).astype(np.uint8), True)
    angle = 0.5 * math.atan2(2 * m["mu11"], m["mu20"] - m["mu02"])
    if (math.cos(angle) > 0) != pointing_right:
        angle += math.pi
    return math.degrees(angle)


def sprite_of(sprites: dict, car: dict) -> dict:
    """The car's cut-out, mirrored if asked, with its image heading."""
    base = sprites[f"{car['sheet']}:{car['index']}"]
    bgr, alpha = base["bgr"], base["alpha"]
    pointing_right = car["sheet"].startswith("rear")
    heading = heading_of(alpha, pointing_right)
    if car.get("mirror"):
        bgr, alpha, heading = bgr[:, ::-1].copy(), alpha[:, ::-1].copy(), 180.0 - heading
    return {"bgr": bgr, "alpha": alpha, "heading": heading}


# ---- lamps and digits
def ellipse_weight(lamp: tuple, grow: float = 0.0) -> np.ndarray:
    """Soft 0-1 mask of a lens ellipse over the frame."""
    cx, cy, rx, ry = lamp
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / (rx + grow)) ** 2 + ((yy - cy) / (ry + grow)) ** 2)
    return np.clip((1.0 - d) * min(rx, ry) / 1.5 + 0.5, 0.0, 1.0)


def lamp_deltas(base: np.ndarray, spec: dict) -> list[dict]:
    """Per lamp: window and the linear-light change from dark glass to lit (full lamp = 1.0).

    The photograph's own lens is kept as faint dark glass (a seventy per cent cut in linear
    light); lit, the lens becomes the lamp colour with a hot core and a halo that blooms over
    the hood.
    """
    out = []
    for head, lamps in spec["lamps"].items():
        for colour, lamp in zip(("red", "amber", "green"), lamps):
            cx, cy, rx, ry = lamp
            r = (rx + ry) / 2
            reach = int(r * 7)
            y0, y1, x0, x1 = (
                max(cy - reach, 0),
                min(cy + reach, H),
                max(cx - reach, 0),
                min(cx + reach, W),
            )
            y0, y1, x0, x1 = int(y0), int(y1), int(x0), int(x1)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
            lens = np.clip((1.0 - d) * min(rx, ry) / 1.5 + 0.5, 0.0, 1.0)[..., None]
            rgb = restage.to_linear(np.array(LAMP_COLOURS[colour], np.float32))
            core = rgb * 1.15 + 0.45 * np.exp(-((d / 0.45) ** 2))[..., None]
            dist = np.hypot(xx - cx, yy - cy)
            halo = (
                rgb
                * (
                    0.55 * np.exp(-((dist / (2.0 * r)) ** 2))
                    + 0.12 * np.exp(-((dist / (5.0 * r)) ** 2))
                )[..., None]
            )
            original = base[y0:y1, x0:x1]
            delta = lens * (core - (1 - spec["dim"]) * original) + (1 - lens) * halo
            dark = -spec["dim"] * lens * original
            out.append({"head": head, "colour": colour, "win": (y0, y1, x0, x1),
                        "delta": delta.astype(np.float32), "dark": dark.astype(np.float32),
                        "centre": [cx, cy], "ellipse": [rx, ry]})  # fmt: skip
    return out


def digits_layer(shape: tuple[int, int], screen: list, number: int) -> np.ndarray:
    """Lit seven-segment digits (0-1) warped onto the display's screen (as in o33_lights)."""
    corners = np.float32(screen)
    across = np.linalg.norm(corners[1] - corners[0]) / np.linalg.norm(corners[3] - corners[0])
    tall = 150
    places = len(str(number))
    wide = max(100 * places, int(tall * across))
    left = (wide - 100 * places) // 2
    canvas = np.zeros((tall, wide), np.float32)
    for index, char in enumerate(str(number)):
        x0, t = left + index * 100 + 22, 13
        bars = {"a": (x0, 14, 56, t), "g": (x0, 68, 56, t), "d": (x0, 122, 56, t),
                "f": (x0 - t + 2, 22, t, 50), "b": (x0 + 54, 22, t, 50),
                "e": (x0 - t + 2, 78, t, 50), "c": (x0 + 54, 78, t, 50)}  # fmt: skip
        for name in SEGMENTS[int(char)]:
            x, y, w, h = bars[name]
            cv2.rectangle(canvas, (x, y), (x + w, y + h), 1.0, -1)
    source = np.float32([[0, 0], [wide, 0], [wide, tall], [0, tall]])
    inset = corners + (corners.mean(axis=0) - corners) * 0.14
    matrix = cv2.getPerspectiveTransform(source, inset)
    return cv2.warpPerspective(canvas, matrix, (shape[1], shape[0]), flags=cv2.INTER_AREA)


class Lights:
    """The photograph with lamps and displays in any state, rendered once per distinct state."""

    def __init__(self, plate: np.ndarray, spec: dict) -> None:
        self.spec = spec
        self.base = restage.to_linear(plate[..., ::-1])
        self.lamps = lamp_deltas(self.base, spec)
        self.dark = self.base.copy()
        for lamp in self.lamps:
            y0, y1, x0, x1 = lamp["win"]
            self.dark[y0:y1, x0:x1] += lamp["dark"]
        self.cache: dict[tuple, np.ndarray] = {}
        self.digits: dict[tuple, np.ndarray] = {}

    def render(self, levels: dict[str, float], numbers: dict[str, int | None]) -> np.ndarray:
        """BGR frame; ``levels`` maps "A_red" ... to 0-1, ``numbers`` maps head to a digit/None."""
        key = (tuple(round(v, 2) for _, v in sorted(levels.items())),
               tuple(sorted((k, -1 if v is None else v) for k, v in numbers.items())))  # fmt: skip
        if key in self.cache:
            return self.cache[key]
        frame = self.dark.copy()
        for lamp in self.lamps:
            level = levels.get(f"{lamp['head']}_{lamp['colour']}", 0.0)
            if level > 0:
                y0, y1, x0, x1 = lamp["win"]
                frame[y0:y1, x0:x1] += lamp["delta"] * level
        led = np.array([1.0, 0.012, 0.008], np.float32)
        for head, number in numbers.items():
            if number is None:
                continue
            digits = digits_layer((H, W), self.spec["display"][head], number)
            glow = cv2.GaussianBlur(digits, (0, 0), 2.5) * 0.35
            frame += led * (digits * 1.4 + glow)[..., None]
        out = restage.to_srgb(frame)[..., ::-1].copy()
        self.cache[key] = out
        return out


def foreground_mask(plate: np.ndarray, spec: dict) -> np.ndarray:
    """What stands in front of the road (heads, display boxes, poles), as a soft 0-1 mask.

    A "fill" polygon is taken whole; a "dark" one only where the photograph is darker than the
    asphalt (the polygon's third item is the level, default 82), closed and with its holes filled.
    """
    value = plate.max(axis=2)
    mask = np.zeros((H, W), np.float32)
    for mode, points, *level in spec["foreground"]:
        region = np.zeros((H, W), np.uint8)
        cv2.fillPoly(region, [np.array(points, np.int32)], 1)
        if mode == "dark":
            dark = (value < (level[0] if level else 82)).astype(np.uint8) & region
            dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
            contours, _ = cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            region = np.zeros_like(dark)
            cv2.drawContours(region, [c for c in contours if cv2.contourArea(c) > 40], -1, 1, -1)
        mask = np.maximum(mask, region.astype(np.float32))
    return cv2.GaussianBlur(mask, (0, 0), 0.9)


# ---- the cars
def trajectory(car: dict, count: int, swap_s: float) -> np.ndarray:
    """Coordinate along the street (m from the junction centre) of a car in every frame.

    ``queue``: stands until the swap plus its delay, then accelerates; ``cruise``: constant
    speed (a car with ``clear`` speeds up to that after the swap, to leave the junction);
    ``stop``: constant speed, then brakes to stand with its centre at the stop line once the
    light has turned red (braking starts when the distance left needs the comfortable
    deceleration, or at the swap if it needs more).
    """
    kind = car["program"]
    speed = car["v"] if kind in ("cruise", "stop") else 0.0
    go = swap_s + GO_DELAY_S[car["go"]] if kind == "queue" else None
    out = np.zeros(count)
    step, distance, braking = 1.0 / (FPS * 20), 0.0, False
    for k in range(count):
        out[k] = car["x0"] + car["toward"] * distance
        for sub in range(20):
            now = k / FPS + sub * step
            if kind == "queue" and now >= go:
                speed = min(speed + CAR_ACCEL * step, CAR_TOP)
            elif kind == "cruise" and "clear" in car and now >= swap_s:
                speed = min(speed + CAR_CLEAR * step, car["clear"])
            elif kind == "stop" and now >= swap_s:
                remaining = max(abs(car["x0"] + car["toward"] * distance - car["line"]), 1e-3)
                needed = speed**2 / (2 * remaining)
                braking = braking or needed >= CAR_BRAKE
                if braking:
                    speed = max(speed - needed * step, 0.0)
                    speed = 0.0 if speed < 0.03 else speed
            distance += speed * step
    return out


def lane_across(car: dict) -> float:
    """Metres right (left for a negative lane) of the street's centre line, for the car's travel
    direction. Street B's cars keep to the far side (negative lanes): the near side is hidden
    behind the left signal head."""
    return math.copysign(LANE_M * (abs(car["lane"]) - 0.5), car["lane"])


def build(sample: str, sprites: dict) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-52/{sample}"
    spec = SAMPLES[sample]
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png"))
    camera = Camera(**spec["camera"])
    count = int(spec["duration"] * FPS)
    swap_frame = int(round(spec["swap_s"] * FPS))
    beats = spec["b_count"] or spec["a_count"]  # the swap comes when the smaller count runs out
    beat_s = spec["swap_s"] / beats
    lights = Lights(plate, spec)
    foreground = foreground_mask(plate, spec)[..., None]

    # lamps and counts, frame by frame
    levels, numbers = [], []
    for k in range(count):
        t = k / FPS
        on = float(restage.ease((t - spec["swap_s"]) / RAMP_S))  # 0 before the swap, 1 after
        levels.append({"A_red": 1 - on, "A_green": on, "B_green": 1 - on, "B_red": on})
        beat = int(t / beat_s)
        before = k < swap_frame
        a = spec["a_count"] - beat if before else None
        b = (spec["b_count"] - beat if spec["b_count"] else None) if before else None
        numbers.append({"A": a, "B": b})

    # cars
    cars = []
    for car in spec["cars"]:
        car = dict(car)
        car["toward"] = -1 if car["sheet"].startswith("front") else 1
        car["line"] = spec["stop"] if car["program"] == "stop" else None
        car["coordinate"] = trajectory(car, count, spec["swap_s"])
        car["sprite"] = sprite_of(sprites, car)
        cars.append(car)
    frames, records, overlaps = [], {c["name"]: [] for c in cars}, []
    for k in range(count):
        base = lights.render(levels[k], numbers[k])
        frame = base.astype(np.float32)
        drawn = []
        for car in cars:
            ground = camera.place(
                car["street"], car["coordinate"][k], lane_across(car), car["toward"]
            )
            drawn.append((ground[1], car, ground))
        masks = []
        for _, car, ground in sorted(drawn, key=lambda item_: -item_[0]):
            frame, record = paste_car(frame, car, ground, camera, foreground[..., 0], spec, k)
            masks.append((car["name"], record.pop("seen")))
            records[car["name"]].append(record)
        overlaps.append(pair_overlaps(masks))
        frame = frame * (1 - foreground) + base.astype(np.float32) * foreground
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": spec["duration"]})  # fmt: skip
    timeline = {"levels": levels, "numbers": numbers, "swap_frame": swap_frame}
    report = describe(item, sample, spec, camera, lights, timeline, cars, records)
    report["overlap"] = overlaps
    (folder / "composite.json").write_text(json.dumps(report))
    return report


def paste_car(frame: np.ndarray, car: dict, ground: np.ndarray, camera: Camera,
              foreground: np.ndarray, spec: dict, k: int) -> tuple[np.ndarray, dict]:  # fmt: skip
    """Paste one car with its shadow; returns the frame and the car's record for this frame.

    The record's ``seen`` is the car's solid pixels not hidden by a pole (a mask, not stored).
    """
    u, v = camera.project(ground)
    metre = abs(
        camera.project(ground + np.array([0.5, 0.0]))[0]
        - camera.project(ground - np.array([0.5, 0.0]))[0]
    )  # px per metre across
    heading = camera.heading(car["street"], car["toward"])
    ahead = np.array(camera.project(ground + heading * 1.5))
    behind = np.array(camera.project(ground - heading * 1.5))
    lane_angle = math.degrees(math.atan2(ahead[1] - behind[1], ahead[0] - behind[0]))
    sprite = car["sprite"]
    height, width = sprite["alpha"].shape
    scale = car["length"] * metre * 0.95 / width
    if not (0.02 < scale < 3.0) or not (-400 < u < W + 400) or v > H + 400 or v < 0:
        return frame, {"ground": [round(u, 1), round(v, 1)], "box": None, "hidden": 0.0,
                       "inside": False, "along": round(float(car["coordinate"][k]), 2),
                       "seen": None}  # fmt: skip
    turn = -(lane_angle - sprite["heading"])  # counter-clockwise degrees for restage.placed
    anchor = (
        0.0,
        0.20 * height * scale,
    )  # the ground centre sits a fifth below the cut-out's middle
    a = math.radians(turn)
    shift = (scale * math.sin(a) * anchor[1], scale * math.cos(a) * anchor[1])
    centre = (u - shift[0], v - shift[1])
    bgr, alpha = restage.placed(sprite, centre, turn, scale, frame.shape)
    # soft shadow: contact ellipse under the car and a faint offset one of the body
    ground_mask = np.zeros((H, W), np.float32)
    cv2.ellipse(
        ground_mask,
        (int(u), int(v)),
        (max(int(car["length"] * metre * 0.5), 2), max(int(car["length"] * metre * 0.12), 1)),
        lane_angle,
        0,
        360,
        1.0,
        -1,
    )
    ground_mask = cv2.GaussianBlur(ground_mask, (0, 0), max(car["length"] * metre * 0.03, 1.0))
    frame = frame * (1 - 0.42 * ground_mask[..., None])
    frame = restage.shadow(frame, alpha, (int(scale * width * 0.03), int(scale * width * 0.02)),
                           max(scale * width * 0.02, 1.0), 0.18)  # fmt: skip
    frame = restage.over(frame, bgr, alpha)
    seen = alpha > 0.5
    if seen.any():
        ys, xs = np.nonzero(seen)
        box = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        hidden = float((foreground[seen] > 0.5).mean())
    else:
        box, hidden = None, 0.0
    along = float(car["coordinate"][k])
    inside = bool(
        abs(float(np.dot(ground - camera.origin, camera.axis["A"]))) < spec["half"]
        and abs(float(np.dot(ground - camera.origin, camera.axis["B"]))) < spec["half"]
    )
    return frame, {"ground": [round(u, 1), round(v, 1)], "box": box, "hidden": round(hidden, 3),
                   "inside": inside, "along": round(along, 2), "px_per_m": round(metre, 2),
                   "seen": seen & (foreground <= 0.5)}  # fmt: skip


def pair_overlaps(masks: list[tuple[str, np.ndarray | None]]) -> dict[str, float]:
    """Share of the smaller car's solid pixels that another car covers, per overlapping pair."""
    out = {}
    for i, (one, a) in enumerate(masks):
        for other, b in masks[i + 1 :]:
            if a is None or b is None:
                continue
            both = int(np.count_nonzero(a & b))
            if both:
                out[f"{one}/{other}"] = round(
                    both / min(np.count_nonzero(a), np.count_nonzero(b)), 3
                )
    return out


def describe(item: str, sample: str, spec: dict, camera: Camera, lights: Lights, timeline: dict,
             cars: list, records: dict) -> dict:  # fmt: skip
    """The composite's report: everything the check needs to compare a draw with it."""
    half, levels, numbers = spec["half"], timeline["levels"], timeline["numbers"]
    box = [
        camera.origin + camera.axis["A"] * a + camera.axis["B"] * b
        for a, b in ((-half, -half), (half, -half), (half, half), (-half, half))
    ]
    report = {
        "item": item, "sample": sample, "fps": FPS, "frames": len(levels),
        "duration_s": spec["duration"], "swap_s": spec["swap_s"],
        "swap_frame": timeline["swap_frame"],
        "lamps": [{"head": lamp["head"], "colour": lamp["colour"], "centre": lamp["centre"],
                   "radius": round(float(np.mean(lamp["ellipse"])), 1),
                   "ellipse": lamp["ellipse"]} for lamp in lights.lamps],
        "lit": {key: [round(float(lv[key]), 3) for lv in levels] for key in levels[0]},
        "display": spec["display"],
        "count_shown": {"A": [n["A"] for n in numbers], "B": [n["B"] for n in numbers]},
        "junction_box": [[round(c, 1) for c in camera.project(p)] for p in box],
        "junction_half_m": half,
        "road_half_m": ROAD_HALF_M,
        "horizon": spec["camera"]["horizon"],
        "camera": {"f": camera.f, "pitch": camera.pitch, "height": camera.height,
                   "origin": camera.origin.tolist(),
                   "axis": {k: v.tolist() for k, v in camera.axis.items()}},
        "cars": [],
    }  # fmt: skip
    for car in cars:
        steps = records[car["name"]]
        report["cars"].append({
            "name": car["name"], "street": car["street"], "light": car["street"],
            "lane": car["lane"], "lane_across_m": lane_across(car), "length_m": car["length"],
            "program": car["program"], "toward": car["toward"],
            "centre": [None if s["box"] is None else [round((s["box"][0] + s["box"][2]) / 2, 1),
                                                       round((s["box"][1] + s["box"][3]) / 2, 1)]
                       for s in steps],
            "size": [None if s["box"] is None
                     else [s["box"][2] - s["box"][0], s["box"][3] - s["box"][1]] for s in steps],
            "box": [s["box"] for s in steps], "ground": [s["ground"] for s in steps],
            "hidden": [s["hidden"] for s in steps], "inside_box": [s["inside"] for s in steps],
            "along_m": [s["along"] for s in steps],
        })  # fmt: skip
    return report


def audit(report: dict) -> dict:
    """The rules the composite must obey: entries against a red light, overlaps, speeds."""
    fps, swap = report["fps"], report["swap_frame"]
    problems = []
    for car in report["cars"]:
        inside = car["inside_box"]
        for k in range(1, len(inside)):
            entered = inside[k] and not inside[k - 1]
            red = (k < swap) if car["light"] == "A" else (k >= swap)
            if entered and red:
                problems.append(f"{car['name']} enters the junction on red at frame {k}")
            if inside[k] and car["light"] == "A" and k < swap:
                problems.append(f"{car['name']} inside the junction on A's red at frame {k}")
        if car["light"] == "B" and any(
            inside[k] and not inside[swap] for k in range(swap, len(inside))
        ):
            problems.append(f"{car['name']} is in the junction after the swap and was not at it")
    worst = 0.0
    for k, pairs in enumerate(report["overlap"]):
        for pair, share in pairs.items():
            worst = max(worst, share)
            if share > 0.2:
                problems.append(f"{pair} overlap {share:.2f} at frame {k}")
    speeds = {}
    for car in report["cars"]:
        along = np.array(car["along_m"])
        speeds[car["name"]] = round(float(np.abs(np.diff(along)).max() * fps), 2)
    return {"problems": sorted(set(problems))[:12], "worst_overlap": round(worst, 3),
            "peak_speed_m_s": speeds}  # fmt: skip


def main() -> None:
    """Build every sample named on the command line (default: all)."""
    sprites = load_sprites()
    for sample in sys.argv[1:] or sorted(SAMPLES):
        report = build(sample, sprites)
        result = audit(report)
        print(
            report["item"],
            "frames",
            report["frames"],
            "swap frame",
            report["swap_frame"],
            "cars",
            len(report["cars"]),
            "worst overlap",
            result["worst_overlap"],
            "peak m/s",
            result["peak_speed_m_s"],
            "problems",
            result["problems"],
        )


if __name__ == "__main__":
    main()
