"""G-158 re-staged: a tyre garage's display wall whose ring lamps mark the bare tyres.

The abstract task: eight to thirteen circles on a canvas, some solid (filled black), some hollow
(white with a black outline); a red ring is drawn round every hollow one, one after another. The
owner asked for a garage with real tyres in place of toy tyres and rubber bands (2026-10-13): the
"transparent" tyres, the ones you can see through, are the ones to highlight.

Here the wall of a tyre garage is photographed straight on, with nothing on it
(``design/plate.png``, one wall per sample, nothing but real garage things at its edges). One real
tyre or wheel hangs on it for every abstract circle, at the abstract circle's place (the 512 px
square mapped onto the bare wall, its layout kept) and all of one size: a HOLLOW circle is a bare
tyre without a rim, face-on, so that the wall shows through its middle; a SOLID circle is a
complete wheel, the tyre on its rim, which fills the middle. They are photographed face-on on a
pure green (or blue) ground, each alone, cut out (the bare tyres' middles are keyed out with the
rest of the ground) and hung on a short steel peg that is drawn, with a soft shadow on the wall.
Round every one of them a thin ring lamp is fixed to the wall (1.14 times the tyre's radius, a
dull grey tube when off). In the order of the abstract clip the ring round each bare tyre comes on
red, one at a time, rising over four frames, and stays on; the rings round the wheels never light.
The light is added in linear light, so the wall and the tyre's sidewall are lit, not painted.
Nothing moves, so the answer (which are bare, in what order) holds by construction.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g158_tyres.py jobs --out F
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs F
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g158_tyres.py build [00000 ...]
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g158_tyres.py sheet \\
        G-158/00000 draw1
"""

from __future__ import annotations

import argparse
import glob
import itertools
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/G-158_*"))[0])
ASSETS = restage.RUN / "assets"
FAMILY = "G-158"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
W, H = restage.SIZE
FPS = restage.FPS

# ---- the staging, in pixels of the 1280 x 720 frame
# per sample: the bare part of the wall (a lamp must lie wholly inside it: x0, y0, x1, y1), read
# off the photographs; real garage things take the rest (a compressor, crates, a jack)
CLEAR = {"00000": (140, 40, 1105, 640), "00001": (110, 45, 1080, 650),
         "00002": (380, 70, 1140, 660), "00003": (110, 50, 1130, 590),
         "00004": (110, 40, 1155, 620)}  # fmt: skip
TYRE_D = 120  # the tyre's outer diameter (reduced only for a crowded sample)
RING_RATIO = 1.14  # the lamp's radius over the tyre's
TUBE_RATIO = 0.034  # the lamp tube's radius over the tyre's diameter
GAP_PX = 8  # least clear distance between two lamps
MOVE_PX = 60  # most a lamp is moved from its mapped place to make room
PEG_R = 6.5  # radius of a peg seen end-on
SHADOW = (0.07, 0.09)  # the tyre's shadow offset over its diameter: light from the upper left
# ---- the timing
START_HOLD_S, GAP_S, GAP_MANY_S, END_HOLD_S, RAMP_FRAMES = 0.5, 0.8, 0.6, 1.0, 4
MANY = 8  # more than this many lamps and they come on every GAP_MANY_S
RED = np.array([1.0, 0.035, 0.02], np.float32)  # the lit lamp's colour, linear RGB

# ---- the photographs
WALLS = {
    "00000": (
        "a painted cinder-block wall (breeze-block, light grey-white paint, faint horizontal "
        "mortar lines)",
        "a pegboard tool board with hung hand tools at the far left edge, metal shelves of oil "
        "cans and bottles at the far right edge, and the top of a steel workbench along the "
        "very bottom edge",
    ),
    "00001": (
        "a galvanised corrugated steel sheet wall with vertical ribs",
        "a red air compressor in the bottom-right corner, a pegboard tool board at the far left "
        "edge and the handle of a trolley jack in the bottom-left corner",
    ),
    "00002": (
        "an old red-brick wall painted cream-white, with a few worn patches showing the red brick",
        "a hydraulic bottle jack and a stack of plastic crates in the bottom-left corner, shelves "
        "of oil cans at the far right edge and a red fire extinguisher at the far left edge",
    ),
    "00003": (
        "a grey slat-wall panelling (shop-fitting panels with horizontal grooves every ten "
        "centimetres)",
        "a steel drawer cabinet at the far left edge, the top of a workbench with a bench vice "
        "along the very bottom edge and a shelf of brake-fluid bottles at the far right edge",
    ),
    "00004": (
        "a wall clad in large sheets of pale plywood, with visible grain, screw heads and panel "
        "joints",
        "a tool board at the far right edge, the grey concrete floor along the very bottom edge "
        "with a floor jack in the bottom-left corner and a coiled air hose at the far left edge",
    ),
}  # fmt: skip
BARE = {  # bare tyres: asset letter -> description
    "a": "new black passenger-car tyre with a sporty tread and a tall plain sidewall with "
         "raised lettering",
    "b": "low-profile performance tyre with a thin sidewall and a fine tread",
    "c": "tall-sidewall off-road all-terrain tyre with chunky tread blocks and a thick sidewall",
    "d": "light-truck tyre with white lettering on the sidewall",
    "e": "slightly worn old black tyre with a faded dark-grey sidewall and light scuffs",
    "f": "winter snow tyre with a deep tread and a plain sidewall",
}  # fmt: skip
WHEELS = {  # complete wheels: asset letter -> (description, ground colour)
    "a": ("silver five-spoke alloy wheel fitted with a black tyre", "blue"),
    "b": ("black steel wheel with a round-holed hubcap fitted with a black tyre", "green"),
    "c": ("polished chrome-finish multi-spoke alloy wheel with a low-profile black tyre", "blue"),
    "d": ("dark graphite twin-spoke alloy wheel fitted with a black tyre", "green"),
    "e": ("white-painted steel wheel with a chrome centre cap and a tall black tyre", "green"),
    "f": ("bronze-coloured mesh alloy wheel fitted with a black tyre", "green"),
}  # fmt: skip


def wall_path(sample: str) -> Path:
    """The bare-wall photograph of a sample."""
    return restage.item_dir(f"{FAMILY}/{sample}") / "design" / "plate.png"


def jobs() -> list[dict[str, Any]]:
    """Every photograph this family needs, as a jobs list for ``restage photos``."""
    out: list[dict[str, Any]] = []
    for sample, (wall, edges) in WALLS.items():
        prompt = (
            "A real photograph, taken straight on with the camera square to the wall and no "
            "perspective, of part of the display wall inside a tyre garage. The wall is "
            f"{wall}, and it fills the picture edge to edge, evenly lit by fluorescent workshop "
            "strip lights: soft, even light, no strong shadows, no vignette. The large middle of "
            "the wall, at least four fifths of the picture's width and three quarters of its "
            "height, is completely bare: only the plain wall surface, with no tyres, no wheels, "
            "no rims, no hooks, no pegs, no brackets, no shelves, no posters, no signs and no "
            f"marks on it. Real garage things appear only along the edges: {edges}. No tyres or "
            "wheels anywhere in the picture, no people, no text or logos. Sharp detail, natural "
            "colours, a candid true-to-life photograph."
        )
        out.append({"out": str(wall_path(sample)), "prompt": prompt, "size": [W, H]})
    for letter, words in BARE.items():
        ground = "bright pure green (#00FF00)"
        prompt = (
            "A product photograph taken exactly face-on, the camera pointing straight at the "
            f"tyre's side with no perspective, of one {words}, standing upright and seen as a "
            "perfect circle, centred and completely in the picture with clear space all around "
            f"it, on a perfectly flat, uniform {ground} background with flat even light and no "
            "cast shadows. It is a bare tyre only: no wheel, no rim, no hub, no valve; the big "
            "hole in the middle is empty and shows only the green background. Nothing else in "
            "the picture."
        )
        out.append({"out": str(ASSETS / f"g158_tyre_{letter}.png"), "prompt": prompt,
                    "aspect": "1:1"})  # fmt: skip
    for letter, (words, ground) in WHEELS.items():
        colour = "bright pure green (#00FF00)" if ground == "green" else "pure blue (#0000FF)"
        prompt = (
            "A product photograph taken exactly face-on, the camera pointing straight at the "
            f"wheel's face with no perspective, of one complete {words}, standing upright and "
            "seen as a perfect circle, centred and completely in the picture with clear space "
            f"all around it, on a perfectly flat, uniform {colour} background with flat even "
            "light and no cast shadows. The rim fills the whole middle of the tyre. Nothing else "
            "in the picture, and nothing on the wheel is the colour of the background."
        )
        out.append({"out": str(ASSETS / f"g158_wheel_{letter}.png"), "prompt": prompt,
                    "aspect": "1:1"})  # fmt: skip
    return out


# ---- the abstract task
def read_task(sample: str) -> dict[str, Any]:
    """Circles of the abstract first frame and the order in which the red rings appear.

    A circle is a dark blob of the first frame: solid when it fills its disc, hollow when it is a
    thin outline. The order is read from the ground-truth video: each jump in the number of red
    pixels is a new ring, whose centroid names the circle it goes round.
    """
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    count, _, stats, _ = cv2.connectedComponentsWithStats(
        (frame.mean(axis=2) < 140).astype(np.uint8), 8
    )
    circles = []
    for k in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[k])
        if area < 20:
            continue
        r = (w + h) / 4
        circles.append({"centre": [x + w / 2, y + h / 2], "radius": r,
                        "kind": "solid" if area / (np.pi * r * r) > 0.6 else "hollow"})  # fmt: skip
    circles.sort(key=lambda c: (c["centre"][1], c["centre"][0]))
    capture = cv2.VideoCapture(str(BENCH / sample / "ground_truth.mp4"))
    previous, order = None, []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        b, g, r = (frame[..., k].astype(int) for k in range(3))
        red = ((r > 150) & (r - g > 80) & (r - b > 80)).astype(np.uint8)
        if previous is not None:
            new = (red > 0) & (cv2.dilate(previous, np.ones((5, 5), np.uint8)) == 0)
            if new.sum() > 150:
                ys, xs = np.nonzero(new)
                where = np.array([xs.mean(), ys.mean()])
                order.append(int(np.argmin([np.linalg.norm(where - c["centre"]) for c in circles])))
        previous = red
    hollow = [i for i, c in enumerate(circles) if c["kind"] == "hollow"]
    if sorted(order) != hollow:
        raise RuntimeError(f"{sample}: rings {order} do not go round the hollow circles {hollow}")
    return {"circles": circles, "order": order}


# ---- the wall
def ring_outer(diameter: float) -> float:
    """Outer radius of a lamp round a tyre of ``diameter``."""
    return RING_RATIO * diameter / 2 + max(3.0, TUBE_RATIO * diameter)


def layout(sample: str, circles: list[dict[str, Any]]) -> tuple[np.ndarray, float]:
    """Wall places of the circles' centres and the tyre diameter that fits them.

    The centres' bounding box is stretched over the bare wall (the layout is kept, only scaled);
    if two lamps would then be closer than ``GAP_PX`` they are pushed apart a little (no lamp
    more than ``MOVE_PX``), and when that does not suffice the tyres are made smaller, 4 px at a
    time.
    """
    x0, y0, x1, y1 = CLEAR[sample]
    points = np.array([c["centre"] for c in circles], float)
    low, high = points.min(axis=0), points.max(axis=0)
    diameter = float(TYRE_D)
    while diameter > 40:
        reach = ring_outer(diameter) + 4
        lo, hi = np.array([x0 + reach, y0 + reach]), np.array([x1 - reach, y1 - reach])
        mapped = (points - low) / (high - low) * (hi - lo) + lo
        start = mapped.copy()
        need = 2 * ring_outer(diameter) + GAP_PX
        for _ in range(600):
            moved = False
            for a, b in itertools.combinations(range(len(mapped)), 2):
                delta = mapped[b] - mapped[a]
                gap = float(np.linalg.norm(delta))
                if gap < need - 0.2:
                    push = delta / (gap + 1e-6) * (need - gap) / 2 * 1.02
                    mapped[a] -= push
                    mapped[b] += push
                    moved = True
            mapped = np.clip(mapped, lo, hi)
            if not moved:
                break
        gaps = [np.linalg.norm(mapped[a] - mapped[b])
                for a, b in itertools.combinations(range(len(mapped)), 2)]  # fmt: skip
        if min(gaps) >= need - 0.5 and np.linalg.norm(mapped - start, axis=1).max() <= MOVE_PX:
            return mapped, diameter
        diameter -= 4
    raise RuntimeError(f"{sample}: the lamps do not fit the wall")


# ---- the tyres and wheels
def prepare_sprite(kind: str, letter: str) -> dict[str, Any]:
    """One cut-out, made square at 1.5 times the tyre size; a bare tyre keeps its open middle.

    A wheel is a whole disc: the ground that shows between its spokes is replaced by the dark
    brake disc behind them, so that nothing of the wall shows through a wheel. ``inner`` is the
    hole's radius over the outer radius (0 for a wheel).
    """
    ground = "green" if kind == "tyre" else WHEELS[letter][1]
    sheet = cv2.imread(str(ASSETS / f"g158_{kind}_{letter}.png"))
    found = restage.cutouts(sheet, 30000, ground)
    whole = max(found, key=lambda f: f["box"][2] * f["box"][3])
    size = int(1.5 * TYRE_D)
    bgr = cv2.resize(whole["bgr"], (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)
    alpha = cv2.resize(whole["alpha"], (size, size), interpolation=cv2.INTER_AREA)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    radius = np.hypot(xx - size / 2, yy - size / 2) / (size / 2)
    inner = 0.0
    if kind == "wheel":
        solid = (alpha > 0.5).astype(np.uint8)
        outline, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        filled = np.zeros_like(solid)
        cv2.drawContours(filled, [max(outline, key=cv2.contourArea)], -1, 1, -1)
        gap = (filled > 0) & (alpha < 0.5)
        brake = 34.0 + 22.0 * np.clip(radius, 0, 1)  # dark, a little lighter towards the tyre
        bgr[gap] = np.stack([brake, brake, brake + 4], axis=-1)[gap]
        alpha = np.where(cv2.erode(filled, np.ones((3, 3), np.uint8)) > 0, 1.0, alpha)
    else:
        angles = np.deg2rad(np.arange(0, 360, 5))
        found_radii = []
        for angle in angles:
            for step in range(int(size / 2)):
                x, y = size / 2 + step * np.cos(angle), size / 2 + step * np.sin(angle)
                if alpha[int(round(y)), int(round(x))] > 0.5:
                    found_radii.append(step / (size / 2))
                    break
        inner = float(np.median(found_radii))
        if not 0.4 < inner < 0.85 or alpha[radius < 0.8 * inner].max() > 0.05:
            raise RuntimeError(f"g158_tyre_{letter}: its middle is not clear ({inner:.2f})")
    grade = 1.06 - 0.14 * ((xx + yy) / (2 * size))  # the light comes from the upper left
    bgr = np.clip(bgr * grade[..., None] * 0.95, 0, 255).astype(np.float32)
    return {"bgr": bgr, "alpha": alpha.astype(np.float32), "inner": inner,
            "name": f"g158_{kind}_{letter}"}  # fmt: skip


def choose(sample: str, circles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Which cut-out and what turn each circle gets: all different until the library runs out."""
    rng = np.random.default_rng(int(sample))
    pools = {"hollow": list("abcdef"), "solid": list("abcdef")}
    for kind in pools:
        rng.shuffle(pools[kind])
    taken = {"hollow": 0, "solid": 0}
    chosen = []
    for index, circle in enumerate(circles):
        kind = circle["kind"]
        letter = pools[kind][taken[kind] % 6]
        taken[kind] += 1
        chosen.append({"kind": "bare" if kind == "hollow" else "wheel", "letter": letter,
                       "angle": float(rng.uniform(0, 360))})  # fmt: skip
    return chosen


# ---- drawing
def disc(shape: tuple[int, int], centre: tuple[float, float], radius: float) -> np.ndarray:
    """A disc's 0-1 coverage, one soft pixel of edge."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    return np.clip(radius - np.hypot(xx - centre[0], yy - centre[1]) + 0.5, 0.0, 1.0)


def steel(shape: tuple[int, int], centre: tuple[float, float], radius: float,
          base: float) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """A steel disc seen end-on: colour (BGR) and coverage; dark rim, lit from the upper left."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    dx, dy = (xx - centre[0]) / radius, (yy - centre[1]) / radius
    d = np.hypot(dx, dy)
    shade = 0.78 + 0.30 * np.clip(-0.6 * dx - 0.7 * dy, -1, 1) - 0.25 * np.clip(d, 0, 1) ** 3
    shade = np.where(d > 0.8, shade * (1 - 1.6 * (d - 0.8)), shade)  # the dark rim
    spot = 0.5 * np.exp(-(((dx + 0.35) ** 2 + (dy + 0.4) ** 2) / 0.05))
    grey = np.clip(base * (shade + spot), 0, 255)
    colour = np.stack([grey * 1.0, grey * 1.0, grey * 1.02], axis=-1)
    return colour.astype(np.float32), disc(shape, centre, radius)


def draw_wall(sample: str, plan: dict[str, Any]) -> dict[str, Any]:
    """The wall with every lamp (off), peg, tyre and wheel on it, and what the lamps need."""
    plate = cv2.imread(str(wall_path(sample))).astype(np.float32)
    diameter = plan["diameter"]
    ring = RING_RATIO * diameter / 2
    tube = max(3.0, TUBE_RATIO * diameter)
    reach = int(ring + tube + 0.9 * diameter + 8)  # as far as a lamp's glow is kept
    sprites = {(t["kind"], t["letter"]): prepare_sprite("tyre" if t["kind"] == "bare" else "wheel",
                                                       t["letter"])
               for t in plan["tyres"]}  # fmt: skip
    offset = (int(round(SHADOW[0] * diameter)), int(round(SHADOW[1] * diameter)))
    light = np.array([-0.5, -0.6, 0.62])
    light /= np.linalg.norm(light)
    lamps = []
    for tyre in plan["tyres"]:
        cx, cy = tyre["centre"]
        x0, y0 = max(int(cx) - reach, 0), max(int(cy) - reach, 0)
        x1, y1 = min(int(cx) + reach, W), min(int(cy) + reach, H)
        view = plate[y0:y1, x0:x1]
        shape = view.shape[:2]
        local = (cx - x0, cy - y0)
        yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
        d = np.hypot(xx - local[0], yy - local[1])
        # the lamp (off): a dull grey diffuser tube, held to the wall by four brackets
        t = d - ring
        alpha = np.clip(tube - np.abs(t) + 0.5, 0.0, 1.0)
        u = np.clip(t / tube, -1, 1)
        height = np.sqrt(np.clip(1 - u * u, 0, 1))
        phi = np.arctan2(yy - local[1], xx - local[0])
        facing = np.clip(u * np.cos(phi) * light[0] + u * np.sin(phi) * light[1]
                         + height * light[2], 0, 1)  # fmt: skip
        shade = (0.45 + 0.55 * facing + 0.35 * height**20) * (0.55 + 0.45 * height**0.6)
        grey = np.array([168.0, 169.0, 170.0], np.float32)
        view[:] = restage.shadow(view, alpha, (3, 4), 1.8, 0.45)
        view[:] = restage.over(view, grey[None, None] * shade[..., None], alpha)
        marks = np.zeros(shape, np.uint8)
        for k in range(4):
            angle = np.deg2rad(45 + 90 * k)
            er = np.array([np.cos(angle), np.sin(angle)])
            et = np.array([-er[1], er[0]])
            mid = np.array(local) + er * ring
            corners = [mid + er * s1 * (tube + 2.5) + et * s2 * 3.2
                       for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))]  # fmt: skip
            cv2.fillConvexPoly(marks, np.round(np.array(corners) * 16).astype(np.int32),
                               255, cv2.LINE_AA, 4)  # fmt: skip
        marks_a = marks.astype(np.float32) / 255
        view[:] = restage.over(
            view, np.full_like(view, 74.0) * (0.85 + 0.3 * facing)[..., None], marks_a
        )
        # the peg: a steel flange on the wall and the peg's end, which stands out of it
        if tyre["kind"] == "bare":
            sprite = sprites[("bare", tyre["letter"])]
            peg = (local[0], local[1] - sprite["inner"] * diameter / 2 + PEG_R + 1.0)
        else:
            peg = local
        colour, cover = steel(shape, peg, 1.9 * PEG_R, 150.0)
        view[:] = restage.shadow(view, cover, (2, 3), 1.2, 0.5)
        view[:] = restage.over(view, colour, cover)
        # the tyre or wheel, its shadow on the wall first
        sprite = sprites[(tyre["kind"], tyre["letter"])]
        scale = diameter / sprite["alpha"].shape[0]
        bgr, cover_t = restage.placed(sprite, local, tyre["angle"], scale, shape)
        view[:] = restage.shadow(view, cover_t, offset, 0.05 * diameter, 0.55)
        view[:] = restage.over(view, bgr, cover_t)
        colour, cover = steel(shape, peg, PEG_R, 175.0)
        view[:] = restage.shadow(view, cover, (2, 3), 1.2, 0.5)
        view[:] = restage.over(view, colour, cover)
        lamps.append({"box": (x0, y0, x1, y1), "tube": alpha, "height": height, "tyre": cover_t})
    return {"srgb": plate, "lamps": lamps, "ring": ring, "tube": tube}


def prepare_light(wall: dict[str, Any], diameter: float) -> dict[str, Any]:
    """Linear base of the wall and, for every lamp, the light it adds when it is on."""
    base = restage.to_linear(wall["srgb"][..., ::-1])
    wall["base"] = base
    for lamp in wall["lamps"]:
        x0, y0, x1, y1 = lamp["box"]
        around = base[y0:y1, x0:x1]
        ta, th = lamp["tube"], lamp["height"]
        core = ta[..., None] * (
            np.array([1.0, 0.004, 0.003], np.float32) * (3.2 * th**0.5)[..., None]
            + np.array([0.30, 0.05, 0.04], np.float32) * (th**8)[..., None]
        )
        near = cv2.GaussianBlur(ta, (0, 0), 0.085 * diameter)
        far = cv2.GaussianBlur(ta, (0, 0), 0.30 * diameter)
        glow = (0.95 * near + 0.65 * far)[..., None] * np.array([1.0, 0.05, 0.03], np.float32)
        spill = glow * (around * 1.3 + 0.01)  # the wall is lit, not painted
        rim = cv2.GaussianBlur(ta, (0, 0), 0.045 * diameter) * lamp["tyre"]  # the sidewall's edge
        side = rim[..., None] * np.array([0.5, 0.02, 0.012], np.float32)
        lamp["emission"] = (core + spill + side).astype(np.float32)
    return wall


def render(wall: dict[str, Any], on_frames: list[int | None], total: int) -> list[np.ndarray]:
    """Every frame of a clip: lamp ``i`` rises over ``RAMP_FRAMES`` from frame ``on_frames[i]``."""
    cache: dict[tuple, np.ndarray] = {}
    frames = []
    for f in range(total):
        levels = tuple(0.0 if on is None
                       else round(float(restage.ease((f - on + 1) / RAMP_FRAMES)), 4)
                       for on in on_frames)  # fmt: skip
        if levels not in cache:
            lin = wall["base"].copy()
            for lamp, level in zip(wall["lamps"], levels):
                if level > 0:
                    x0, y0, x1, y1 = lamp["box"]
                    here = lin[y0:y1, x0:x1]
                    here[:] = (
                        here * (1 - 0.95 * level * lamp["tube"][..., None])
                        + level * lamp["emission"]
                    )
            cache[levels] = restage.to_srgb(lin)[..., ::-1].copy()
        frames.append(cache[levels])
    return frames


def timeline(lit: int) -> tuple[list[int], int]:
    """Frame at which each ring (in order) starts to rise, and the clip's frame count."""
    gap = (GAP_S if lit <= MANY else GAP_MANY_S) * FPS
    start = [int(round(START_HOLD_S * FPS + k * gap)) for k in range(lit)]
    return start, start[-1] + RAMP_FRAMES + int(round(END_HOLD_S * FPS))


def plan_sample(sample: str) -> dict[str, Any]:
    """Everything that fixes one sample: the circles, their wall places, cut-outs and timing."""
    task = read_task(sample)
    centres, diameter = layout(sample, task["circles"])
    tyres = choose(sample, task["circles"])
    for tyre, circle, centre in zip(tyres, task["circles"], centres):
        tyre.update(centre=[float(centre[0]), float(centre[1])], abstract=circle)
    start, total = timeline(len(task["order"]))
    return {"sample": sample, "tyres": tyres, "diameter": diameter, "order": task["order"],
            "start": start, "frames": total}  # fmt: skip


def on_frames(plan: dict[str, Any]) -> list[int | None]:
    """Per tyre, the frame its ring starts to rise (None: never)."""
    out: list[int | None] = [None] * len(plan["tyres"])
    for index, frame in zip(plan["order"], plan["start"]):
        out[index] = frame
    return out


def clip(sample: str, plan: dict[str, Any] | None = None, **change: Any) -> tuple[list, dict]:
    """The sample's composite frames and plan; ``change`` replaces plan entries (calibration)."""
    plan = dict(plan or plan_sample(sample), **change)
    wall = prepare_light(draw_wall(sample, plan), plan["diameter"])
    return render(wall, plan.get("on", on_frames(plan)), plan["frames"]), plan


def build(sample: str) -> dict[str, Any]:
    """Composite, end frames, report and polish request of one sample."""
    item = f"{FAMILY}/{sample}"
    frames, plan = clip(sample)
    diameter = plan["diameter"]
    seconds = plan["frames"] / FPS
    wall = draw_wall(sample, plan)  # for the geometry the report names
    inner = {}
    for tyre in plan["tyres"]:
        if tyre["kind"] == "bare":
            inner[tyre["letter"]] = prepare_sprite("tyre", tyre["letter"])["inner"]
    on = on_frames(plan)
    lit_by_frame = [[i for i, f in enumerate(on)
                     if f is not None and (k - f + 1) / RAMP_FRAMES >= 0.5]
                    for k in range(plan["frames"])]  # fmt: skip
    restage.write_design(item, frames, {"prompt": prompt(plan) + restage.LOCK,
                                        "references": ["first.png"],
                                        "duration_s": round(seconds, 3)})  # fmt: skip
    report = {
        "item": item, "size": [W, H], "fps": FPS, "frames": plan["frames"],
        "duration_s": round(seconds, 3), "start_hold_s": START_HOLD_S,
        "gap_s": GAP_S if len(plan["order"]) <= MANY else GAP_MANY_S,
        "end_hold_s": END_HOLD_S, "ramp_frames": RAMP_FRAMES,
        "tyre_diameter": diameter,
        "ring": {"ratio": RING_RATIO, "radius": round(wall["ring"], 2),
                 "tube_radius": round(wall["tube"], 2)},
        "tyres": [{"index": i, "centre": [round(t["centre"][0], 1), round(t["centre"][1], 1)],
                   "radius": diameter / 2, "kind": t["kind"],
                   "cutout": f"g158_{'tyre' if t['kind'] == 'bare' else 'wheel'}_{t['letter']}",
                   "angle": round(t["angle"], 1),
                   "inner_radius": round(inner[t["letter"]] * diameter / 2, 1)
                   if t["kind"] == "bare" else 0.0,
                   "abstract": {"centre": [round(v, 1) for v in t["abstract"]["centre"]],
                                "kind": t["abstract"]["kind"]}}
                  for i, t in enumerate(plan["tyres"])],
        "order": plan["order"], "on_frame": plan["start"],
        "lit_by_frame": lit_by_frame,
        "lit_at_end": sorted(plan["order"]),
    }  # fmt: skip
    (restage.item_dir(item) / "design" / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def where(centre: list[float]) -> str:
    """Words for a place in the picture: ``bottom far left``, ``middle right``, ``centre``."""
    column = ["far left", "left", "centre", "right", "far right"][min(int(centre[0] / W * 5), 4)]
    row = ["top", "middle", "bottom"][min(int(centre[1] / H * 3), 2)]
    return "centre" if (row, column) == ("middle", "centre") else f"{row} {column}"


def prompt(plan: dict[str, Any]) -> str:
    """The polish request: the lamps' number, order and moments are stated (Omni lags otherwise).

    A lamp is named by its place in the picture; when two of a sample's bare tyres would get the
    same words (Omni lit the wrong one of two "centre" tyres), every place also gets percentages.
    """
    places = [plan["tyres"][i]["centre"] for i in plan["order"]]
    words = [where(c) for c in places]
    if len(set(words)) < len(words):
        words = [f"{w} ({c[0] / W * 100:.0f}% across, {c[1] / H * 100:.0f}% down)"
                 for w, c in zip(words, places)]  # fmt: skip
    steps = ", then ".join(
        f"the one at the {w} at {frame / FPS:.1f} s" for w, frame in zip(words, plan["start"])
    )
    return (
        "Make Video1 look like real camera footage of the tyre garage wall in Image1, the camera "
        "locked off. Round each tyre a thin ring lamp is fixed to the wall. In Video1 exactly "
        f"{len(plan['order'])} of the ring lamps come on red, one at a time, each at exactly the "
        "moment Video1 lights it and never later, and each stays on to the end of the clip. They "
        "are the lamps round the bare tyres (the ones you can see the wall through), in this "
        f"order: {steps}. Before the first moment every lamp is off. The ring lamps round the "
        "complete wheels stay off all the time. Image1 is the first frame. Keep every tyre, wheel "
        "and ring exactly where it is: nothing moves, appears, disappears or changes; only the "
        "lamps that Video1 lights are lit, at the moments Video1 lights them."
    )


# ---- looking
def sheet(item: str, name: str) -> Path:
    """Contact sheet of ``draws/<name>.mp4``: six frames, a lit bare tyre and an unlit wheel."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    home = folder / ("design" if name == "composite" else "draws")  # the composite or a draw
    frames = restage.read_frames(home / f"{name}.mp4")
    on = report["on_frame"]
    picks = [0, on[0] + 2, on[0] + 8, on[len(on) // 2] + 6, on[-1] + 6, len(frames) - 1]
    moments = sorted({min(m, len(frames) - 1) for m in picks})
    for extra in np.linspace(0, len(frames) - 1, 12).round().astype(int):  # fill up to six
        if len(moments) < 6 and int(extra) not in moments:
            moments.append(int(extra))
    moments = sorted(moments)[:6]
    wide = [cv2.resize(frames[min(m, len(frames) - 1)], (420, 236), interpolation=cv2.INTER_AREA)
            for m in moments]  # fmt: skip
    for tile, m in zip(wide, moments):
        cv2.putText(tile, f"f{m} {m / FPS:.1f}s", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)  # fmt: skip
    bare = next(t for t in report["tyres"] if t["kind"] == "bare")
    wheels = [t for t in report["tyres"] if t["kind"] == "wheel"]
    crops = []
    for tyre, frame in ((bare, 0), (bare, -1), (wheels[0] if wheels else bare, 0),
                        (wheels[0] if wheels else bare, -1)):  # fmt: skip
        cx, cy = tyre["centre"]
        half = int(report["ring"]["radius"] * 1.45)
        pad = np.pad(frames[frame], ((half, half), (half, half), (0, 0)), mode="edge")
        crop = pad[int(cy) : int(cy) + 2 * half, int(cx) : int(cx) + 2 * half]
        crops.append(cv2.resize(crop, (315, 315), interpolation=cv2.INTER_AREA))
    labels = [
        "bare tyre, ring off",
        "bare tyre, ring on",
        "wheel, ring off",
        "wheel, ring off (end)",
    ]
    for tile, label in zip(crops, labels):
        cv2.putText(tile, label, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
                    cv2.LINE_AA)  # fmt: skip
    top = np.vstack([np.hstack(wide[:3]), np.hstack(wide[3:])])
    out = home / f"{name}.sheet.jpg"
    cv2.imwrite(str(out), np.vstack([top, np.hstack(crops)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    return out


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("jobs", help="write the photograph jobs file")
    make.add_argument("--out", type=Path, required=True)
    built = commands.add_parser("build", help="composite, end frames and report of the samples")
    built.add_argument("samples", nargs="*", default=list(SAMPLES))
    look = commands.add_parser("sheet", help="contact sheet of a video in draws/")
    look.add_argument("item")
    look.add_argument("name")
    args = parser.parse_args()
    if args.command == "jobs":
        args.out.write_text(json.dumps(jobs(), indent=1))
        print(args.out, len(jobs()), "photographs")
    elif args.command == "build":
        for sample in args.samples:
            r = build(sample)
            kinds = [t["kind"] for t in r["tyres"]]
            print(r["item"], "bare", kinds.count("bare"), "wheels", kinds.count("wheel"),
                  "tyre %.0f px" % r["tyre_diameter"], "order", r["order"],
                  "%.2f s" % r["duration_s"])  # fmt: skip
    else:
        print(sheet(args.item, args.name))


if __name__ == "__main__":
    main()
