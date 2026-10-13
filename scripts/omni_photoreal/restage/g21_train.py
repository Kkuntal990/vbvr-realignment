"""G-21 re-staged: a train passes in front of the objects on a station platform and hides them.

The abstract task is a row of three or four objects in the middle of the frame and a dark
rectangular mask that moves across in one continuous motion, in front of the objects, hiding them
for a while and leaving the frame; the objects are exactly as they were. The staging (owner,
2026-10-12): the camera is locked off on one platform and looks straight across the tracks at the
opposite platform, where as many real station objects as the abstract sample has stand in a row,
spaced from left to right as the abstract objects are (``design/plate.png``, an image-model
photograph with no train and no people; the objects' boxes are read off it by eye and kept in
``BOXES``). A train of three or four photographed vehicles, in exact side view on a green ground
and cut out, runs on the track nearer that platform at one steady speed: it comes in from one
side 0.6 s into the clip, hides each object completely while it is in front of it, and has left
the picture 1 s before the end. It is drawn with horizontal motion blur (half the distance it
moves in a frame) and a soft shadow on the ballast; the station does not change in any way, so
the last frame is the first. Writes the composite, its end frames, the report (objects, train,
its leading and trailing edge in every frame, the frames in which each object is hidden) and the
polish request of each sample.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g21_train.py jobs JOBS.json
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs JOBS.json
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g21_train.py build
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

from think_gen.omni_photoreal import restage

FAMILY = "G-21"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
W, H = restage.SIZE
FPS = restage.FPS
DURATION_S = 6
ENTER_S, GONE_BEFORE_END_S = (
    0.6,
    1.0,
)  # empty station first; the train has left this long before the end
XS3, XS4 = (0.29, 0.50, 0.71), (0.29, 0.43, 0.57, 0.71)  # the abstract objects' centres, 0-1

# What each sample shows: the station, the objects (left to right), the way the train runs
# (+1 = to the right) and its vehicles, head first.
STAGING = {
    "00000": {
        "station": "a small rural country halt with a low wooden platform fence, a green hedge and "
        "trees behind it, and a plain timber shelter wall; soft early-morning sunlight",
        "objects": ["a wooden bench", "a red telephone booth", "a station name board on two posts"],
        "direction": 1,
        "light": (0.97, 1.0, 1.03),
        "train": ["red_loco", "red_coach", "red_coach"],
    },
    "00001": {
        "station": "a big old brick city station: the platform's back wall is soot-darkened red "
        "brick under a dark iron canopy with a glass roof; flat overcast light",
        "objects": [
            "a timetable board on a post",
            "a platform clock on a tall post",
            "a luggage trolley",
        ],
        "direction": -1,
        "light": (0.9, 0.95, 0.95),
        "despill": True,  # the draws of 00003 (same vehicles) came before this was added
        "train": ["green_loco", "green_coach", "green_coach"],
    },
    "00002": {
        "station": "a modern concrete station: a clean grey concrete platform with a smooth "
        "concrete back wall and a flat steel canopy above; bright midday daylight",
        "objects": [
            "a ticket machine",
            "a litter bin",
            "a platform clock on a post",
            "a potted shrub in a planter",
        ],
        "direction": 1,
        "light": (0.97, 1.0, 1.0),
        "train": ["blue_head", "blue_coach", "blue_coach"],
    },
    "00003": {
        "station": "a seaside station: a pale painted platform with a white picket fence behind "
        "it, a strip of beach and a calm sea far behind; warm golden evening light",
        "objects": [
            "a red telephone booth",
            "a platform clock on a post",
            "a vending machine",
            "a litter bin",
        ],
        "direction": -1,
        "light": (0.92, 0.86, 0.97),
        "train": ["green_loco", "green_coach", "green_coach"],
    },
    "00004": {
        "station": "a mountain station: a stone-faced platform with a timber chalet-style shelter "
        "behind it and steep wooded slopes and snowy peaks above; clear cold light",
        "objects": [
            "a timetable board on a post",
            "a ticket machine",
            "a potted shrub in a planter",
            "a red telephone booth",
        ],
        "direction": 1,
        "light": (0.92, 1.03, 1.0),
        "train": ["yellow_head", "yellow_coach", "yellow_coach"],
    },
}

# Object boxes (x, y, w, h in px of the 1280x720 plate), read off each photograph by eye (on a
# grid), in the order of ``STAGING``'s objects.
BOXES: dict[str, list[list[int]]] = {
    "00000": [[190, 284, 222, 74], [596, 136, 90, 224], [806, 158, 250, 194]],
    "00001": [[248, 268, 170, 150], [606, 214, 68, 206], [810, 338, 206, 84]],
    "00002": [[268, 218, 86, 152], [514, 285, 52, 85], [718, 141, 64, 227], [890, 203, 166, 170]],
    "00003": [[245, 108, 100, 210], [506, 50, 62, 266], [713, 150, 98, 170], [980, 214, 62, 100]],
    "00004": [[316, 203, 134, 152], [536, 230, 64, 130], [670, 248, 82, 112], [825, 195, 78, 164]],
}  # fmt: skip
# y of the running surface of the near rail of the track nearer the far platform: the train's
# wheel line (from the photographs' darkest rows between the platform wall and the near track).
RAIL_Y = {"00000": 507, "00001": 548, "00002": 514, "00003": 490, "00004": 449}
MARGIN_PX = 30  # the train's top stands this far above the tallest object's top

# The polish prompt, in three forms (each sample uses the one that gave its installed draw):
# "first" is the first spec: the composite's first frame as Image1 and the train to keep its place.
# 10 of 10 draws of it began the train about 9 frames (0.37 s) late, bar one. "timed" tells Omni
# when the front comes in and gives no Image1: 4 of 4 draws on three samples were on time, but
# without Image1 the station itself can drift (00004 draw 3: the chalet moved). "timed+first" has
# both and held the station in the one draw it was tried on where "timed" had drifted.
PROMPT_HEAD = (
    "Make Video1 look like real camera footage from a station platform, the camera locked off: "
    "a train passes through the station at speed between the camera and the far platform, "
    "hides it for a few seconds and is gone. "
)
PROMPT_TAIL = (
    "The far platform and everything standing on it are exactly the same after the train has "
    "passed as before it came: nothing there moves, appears, disappears or changes." + restage.LOCK
)
PROMPTS = {
    "first": PROMPT_HEAD + "Image1 is the first frame. The train comes in from the {side} and "
    "leaves on the other side. Keep the train where Video1 has it in every frame, at the same "
    "steady speed, in the same direction, never stopping. " + PROMPT_TAIL,
    "timed": PROMPT_HEAD + "The station is empty for the first 0.6 seconds; then the front of the "
    "train comes into the picture from the {side} exactly when Video1 shows it, and the train "
    "keeps to Video1 in every frame: the same position, the same steady speed, the same "
    "direction, never stopping. " + PROMPT_TAIL,
    "timed+first": PROMPT_HEAD + "Image1 is the first frame: the station as it is before the "
    "train comes. The station is empty for the first 0.6 seconds; then the front of the train "
    "comes into the picture from the {side} exactly when Video1 shows it, and the train keeps to "
    "Video1 in every frame: the same position, the same steady speed, the same direction, never "
    "stopping. " + PROMPT_TAIL,
}  # fmt: skip
POLISH = {"00000": "first", "00001": "timed", "00002": "timed", "00003": "timed",
          "00004": "timed+first"}  # fmt: skip
PLATE_PROMPT = (
    "A real photograph taken from the edge of a railway platform with a level camera, looking "
    "exactly straight across the tracks (the camera axis perpendicular to the tracks, no tilt) at "
    "the opposite platform, in a wide 16:9 picture. The camera and its tripod are not in the "
    "picture. Every platform edge "
    "and rail runs exactly horizontally across the picture. The opposite platform runs level "
    "across the middle of the picture; on it stand exactly {n} separate objects and nothing "
    "else, in one single row, from left to right {listing}. They stand with clear wide gaps of "
    "empty platform between them, the first at about {first} per cent of the picture's width "
    "from the left, the last at about {last} per cent, the others evenly between, all with their "
    "base on the platform, none cropped, none touching, each at its real size. Behind them "
    "{station}. "
    "In front of the platform, below it, are the platform's edge with a painted line, and two "
    "parallel railway tracks on grey ballast, side by side, the nearer track's rails crossing the "
    "picture near the bottom of the picture. No train, no locomotive, no carriage, no people, no "
    "animals, no birds, no vehicles, no signs with text, no other objects on the platform or "
    "the tracks. Realistic photograph, sharp focus, natural colours."
)
VEHICLES = {
    "red_loco": (
        "one real modern electric locomotive: a boxy body with two cab windows, painted dark red "
        "with one white band along the sides, grey roof with no pantograph and no cables, black "
        "bogies with small wheels",
        "green",
    ),
    "red_coach": (
        "one real passenger carriage (coach) with a flat roof and a row of eight tall windows, "
        "closed doors, painted dark red with one white band along the sides to match a red "
        "locomotive, grey roof, black bogies",
        "green",
    ),
    "orange_loco": (
        "one real diesel-electric freight locomotive with a long hood and a cab, painted orange "
        "with a dark grey roof and a grey underframe, black bogies with small wheels",
        "blue",
    ),
    "box_wagon": (
        "one real closed freight box wagon with a flat sliding door in the middle of its side "
        "and plain vertical planks, painted rust brown, no markings, black bogies",
        "blue",
    ),
    "container_wagon": (
        "one real flat container wagon (a low flatbed on two bogies) carrying one long closed "
        "shipping container, painted dark grey, no markings, black bogies",
        "blue",
    ),
    "blue_head": (
        "one real modern regional multiple-unit driving car: a smooth rounded cab end at the "
        "front, a row of large windows, painted white with a bright blue stripe along the sides "
        "and a dark roof, black bogies",
        "green",
    ),
    "blue_coach": (
        "one real modern regional passenger carriage with a row of large windows, painted "
        "white with a bright blue stripe along the sides and a dark roof, closed doors, black "
        "bogies",
        "green",
    ),
    "green_loco": (
        "one real vintage diesel locomotive with a box body and two cab windows, painted "
        "dark green with a thin cream line along its sides, a black roof and black bogies",
        "blue",
    ),
    "green_coach": (
        "one real vintage passenger carriage with a row of windows, painted dark green with a "
        "thin cream line along its sides to match a dark green locomotive, a black roof and "
        "black bogies",
        "blue",
    ),
    "yellow_head": (
        "one real modern mountain-railway driving car: a rounded cab end at the front, large "
        "panoramic windows, painted bright yellow with a grey roof and a grey stripe, black bogies",
        "green",
    ),
    "yellow_coach": (
        "one real modern mountain-railway passenger carriage with large panoramic windows, "
        "painted bright yellow with a grey roof and a grey stripe to match a yellow driving "
        "car, black bogies",
        "green",
    ),
}
VEHICLE_PROMPT = (
    "A product photograph in an exact side view (a flat orthographic elevation: the camera looks "
    "exactly perpendicular to the vehicle's side, level, with no perspective and no three-quarter "
    "view) of {what}. The vehicle's front points to the right. All its wheels sit on one perfectly "
    "level horizontal line. The whole vehicle is in the picture, with a small margin round it, "
    "alone in the centre on a perfectly flat, uniform, pure {ground} (#{hex}) background that "
    "fills the whole picture from edge to edge (not white, not grey, no gradient) with flat even "
    "light, no shadow, no rails, no track, no ground, no text, no numbers, no logos, no people. "
    "Nothing else in the picture."
)
GROUND_HEX = {"green": "00FF00", "blue": "0000FF"}
# A vehicle drawn twice or cropped on its own is drawn again from a vehicle that came out well:
# the first image is the livery, size, framing and ground to copy.
MATCH = {"blue_head": ("blue_coach", "a modern regional multiple-unit driving car with a smooth "
         "rounded cab end at the right, as long as the first image's vehicle"),
         "yellow_coach": ("yellow_head", "a passenger carriage matching it, with no cab end, both "
         "ends square")}  # fmt: skip
MATCH_PROMPT = (
    "The first image shows one real rail vehicle in exact side view on a flat pure {ground} "
    "background. Draw ONE vehicle only, the same way (exact side view, flat orthographic "
    "elevation, front to the right, level wheels, the same pure {ground} background filling the "
    "picture, a small margin all round, one vehicle, not repeated, nothing cropped, no text): "
    "{what}, in the same livery, height and style as the first image."
)


def design_dir(sample: str) -> Path:
    """Folder of one sample's design files."""
    return restage.item_dir(f"{FAMILY}/{sample}") / "design"


def asset(name: str) -> Path:
    """Path of a train vehicle's photograph on its pure ground."""
    return restage.RUN / "assets" / f"g21_{name}.png"


def jobs(path: Path) -> None:
    """Write the jobs file: five platform photographs and the vehicle photographs."""
    todo = []
    for sample, spec in STAGING.items():
        fractions = XS3 if len(spec["objects"]) == 3 else XS4
        listing = ", ".join(f"({i + 1}) {o}" for i, o in enumerate(spec["objects"]))
        prompt = PLATE_PROMPT.format(
            n=len(spec["objects"]), listing=listing, station=spec["station"],
            first=round(fractions[0] * 100), last=round(fractions[-1] * 100),
        )  # fmt: skip
        todo.append({"out": str(design_dir(sample) / "plate.png"), "size": [W, H],
                     "aspect": "16:9", "prompt": prompt})  # fmt: skip
    seen: set[str] = set()
    for spec in STAGING.values():
        for name in spec["train"]:
            name = name.rstrip("~")
            if name in seen:
                continue
            seen.add(name)
            what, ground = VEHICLES[name]
            job = {"out": str(asset(name)), "aspect": "21:9"}
            prompt = VEHICLE_PROMPT.format(what=what, ground=ground, hex=GROUND_HEX[ground])
            if name in MATCH and asset(MATCH[name][0]).exists():
                prompt = MATCH_PROMPT.format(ground=ground, what=MATCH[name][1])
                job["sources"] = [str(asset(MATCH[name][0]))]
            todo.append({**job, "prompt": prompt})
    path.write_text(json.dumps(todo, indent=1))


def vehicle(name: str, despill: bool = False) -> dict:
    """A vehicle's cut-out: pixels, alpha (windows closed, no ground line) and its wheel line.

    ``despill`` takes the blue ground's light out of a vehicle photographed on it (the green
    coaches' windows and skirts came out teal, and Omni kept the teal): where blue stands above
    red by more than 0.4 of what green does, it is brought down to that, and the teal itself is
    shaded to dark glass.

    The vehicle is the largest piece on its ground. Window panes that took the ground's colour
    are holes in it, closed with dark glass: a train that hid the objects only in its body and
    showed them through its windows would not hide them. A thin full-width line the vehicle may
    stand on in the photograph is cut away, and the sprite's bottom edge is the wheel line.
    """
    ground = VEHICLES[name][1]
    pieces = restage.cutouts(cv2.imread(str(asset(name))), min_area=20000, ground=ground)
    sprite = max(pieces, key=lambda p: float((p["alpha"] > 0.5).sum()))
    alpha, bgr = sprite["alpha"].copy(), sprite["bgr"].copy()
    width = alpha.shape[1]
    while (alpha[-1] > 0.5).sum() > 0.8 * width:  # a rail line under the wheels
        alpha, bgr = alpha[:-1], bgr[:-1]
    solid = alpha > 0.5
    closed = ndimage.binary_fill_holes(solid)
    holes = closed & ~solid
    bgr[holes] = np.maximum(bgr[holes], (46, 44, 42))
    alpha[holes] = 1.0
    if despill:
        blue, green, red = (bgr[..., k].astype(np.float32) for k in range(3))
        limit = red + 0.4 * np.maximum(green - red, 0)
        teal = (blue > limit + 12) & (green > red + 25)  # window panes and skirts lit by the ground
        bgr[..., 0] = np.minimum(blue, limit).astype(np.uint8)
        bgr[teal] = (bgr[teal] * 0.45).astype(np.uint8)  # ... are dark glass and shade instead
    rows = np.flatnonzero((alpha > 0.5).any(axis=1))
    columns = np.flatnonzero((alpha > 0.5).any(axis=0))
    keep = (slice(rows[0], rows[-1] + 1), slice(columns[0], columns[-1] + 1))
    return {"bgr": bgr[keep], "alpha": alpha[keep], "name": name, "holes_px": int(holes.sum())}


# ---- the train
def joined(scaled: list[tuple[np.ndarray, np.ndarray]], height: int) -> list[int]:
    """Left edge (px) of each vehicle when coupled, tail first: closely, never with a gap.

    The next vehicle's end goes as far into the last one as it must for the two to meet in
    every row between the roof and the underframe (where the objects stand): the sloped end of a
    cab and a square end close without a slit, and nothing behind shows through.
    """
    rows = slice(int(0.12 * height), int(0.78 * height))
    left = [0]
    for (_, last), (_, nxt) in zip(scaled, scaled[1:]):
        wide, solid = last[rows] > 0.5, nxt[rows] > 0.5
        right_end = np.where(wide.any(axis=1), wide.shape[1] - 1 - np.argmax(wide[:, ::-1], axis=1),
                             -(10**6))  # fmt: skip
        left_end = np.where(solid.any(axis=1), np.argmax(solid, axis=1), 10**6)
        both = wide.any(axis=1) & solid.any(axis=1)
        left.append(left[-1] + int(np.min((right_end - left_end)[both] + 1)))
    return left


def train_sprite(
    names: list[str],
    height: int,
    direction: int,
    blur: int,
    light: tuple[float, ...],
    despill: bool = False,
) -> dict:
    """The whole train as one premultiplied strip, head first on the side it runs towards.

    Every vehicle is scaled to ``height`` and coupled to the next as closely as ``joined`` allows
    (buffers touch, nothing shows through); a dark soft seam marks each coupling. The strip gets
    the horizontal motion blur (box of ``blur`` px), the scene's ``light`` (a gain per BGR channel)
    and a soft shadow strip for the ballast under and between the wheels. Row ``height`` of the
    strip is the wheel line.
    """
    scaled = []
    for name in reversed(names):  # tail first, the head at the right
        v = vehicle(name.rstrip("~"), despill)
        colour, alpha = v["bgr"], v["alpha"]
        if name.endswith("~"):  # turned round: it faces the other way
            colour, alpha = cv2.flip(colour, 1), cv2.flip(alpha, 1)
        f = height / alpha.shape[0]
        size = (int(round(alpha.shape[1] * f)), height)
        scaled.append((cv2.resize(colour, size, interpolation=cv2.INTER_AREA).astype(np.float32),
                       cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)))  # fmt: skip
    lefts = joined(scaled, height)
    length = lefts[-1] + scaled[-1][1].shape[1]
    pad = blur + 6
    canvas_h = height + 30
    bgr = np.zeros((canvas_h, length + 2 * pad, 3), np.float32)
    alpha = np.zeros((canvas_h, length + 2 * pad), np.float32)
    seams = []
    for k, ((colour, a), x) in enumerate(zip(scaled, lefts)):
        region = (slice(0, height), slice(pad + x, pad + x + a.shape[1]))
        bgr[region] = colour * a[..., None] + bgr[region] * (1 - a[..., None])
        alpha[region] = a + alpha[region] * (1 - a)
        if k:
            seams.append(pad + x)
    for j in seams:  # the gap between two vehicles is dark
        seam = np.exp(-(((np.arange(bgr.shape[1]) - j) / 3.5) ** 2))
        bgr *= (1 - 0.45 * seam)[None, :, None]
    bgr *= np.float32(light)[None, None, :]
    if blur > 1:
        kernel = np.ones((1, blur), np.float32) / blur
        bgr, alpha = cv2.filter2D(bgr, -1, kernel), cv2.filter2D(alpha, -1, kernel)
    support = cv2.GaussianBlur(alpha[:height].max(axis=0)[None, :], (0, 0), 4)[0]
    rows = np.interp(np.arange(canvas_h), [height * 0.78, height * 0.88, height + 6, height + 24],
                     [0, 1, 1, 0])  # fmt: skip
    dark = cv2.GaussianBlur(support[None, :] * rows[:, None], (0, 0), 3) * 0.55
    if direction < 0:
        bgr, alpha, dark = cv2.flip(bgr, 1), cv2.flip(alpha, 1), cv2.flip(dark, 1)
    return {"bgr": bgr, "alpha": alpha, "shadow": dark.astype(np.float32), "pad": pad,
            "length": length, "height": height, "vehicles": names}  # fmt: skip


def place(sprite: dict, left: float, wheel_y: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The strip on a frame (premultiplied pixels, alpha, shadow); its train starts at ``left``."""
    matrix = np.float32([[1, 0, left - sprite["pad"]], [0, 1, wheel_y + 1 - sprite["height"]]])
    shape = (W, H)
    kinds = dict(flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return tuple(cv2.warpAffine(sprite[key], matrix, shape, **kinds)
                 for key in ("bgr", "alpha", "shadow"))  # fmt: skip


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    spec, boxes = STAGING[sample], BOXES[sample]
    item = f"{FAMILY}/{sample}"
    plate = cv2.imread(str(design_dir(sample) / "plate.png"))
    wheel_y = RAIL_Y[sample]
    height = wheel_y - min(b[1] for b in boxes) + MARGIN_PX
    direction = spec["direction"]
    count = DURATION_S * FPS
    # the strip's length decides the speed: the train is in from 0 to W + L in ENTER..gone
    probe = train_sprite(
        spec["train"], height, direction, 1, (1.0,) * 3, spec.get("despill", False)
    )
    length = probe["length"]
    speed = (W + length) / (DURATION_S - GONE_BEFORE_END_S - ENTER_S)  # px/s
    blur = max(int(round(speed / FPS / 2)), 1)
    sprite = train_sprite(
        spec["train"], height, direction, blur, spec["light"], spec.get("despill", False)
    )
    lead, trail, frames, hidden = [], [], [], {n: [] for n in spec["objects"]}
    base = plate.astype(np.float32)
    for k in range(count):
        t = k / FPS - ENTER_S
        front = speed * t if direction > 0 else W - speed * t  # the leading edge, in px
        back = front - length if direction > 0 else front + length
        lead.append(round(float(front), 1))
        trail.append(round(float(back), 1))
        left = back if direction > 0 else front
        if max(front, back) <= 0 or min(front, back) >= W:
            frames.append(plate.copy())
            continue
        pixels, alpha, shade = place(sprite, left, wheel_y)
        frame = base * (1 - shade[..., None])
        frame = frame * (1 - alpha[..., None]) + pixels
        frames.append(np.clip(frame + 0.5, 0, 255).astype(np.uint8))
        for name, (x, y, w, h) in zip(spec["objects"], boxes):
            if float((alpha[y : y + h, x : x + w] > 0.5).mean()) >= 0.995:
                hidden[name].append(k)
    frames[0] = plate.copy()
    style = POLISH[sample]
    note = PROMPTS[style].format(side="left" if direction > 0 else "right")
    references = ["first.png"] if "first" in style else []
    folder = restage.write_design(item, frames, {"prompt": note, "references": references,
                                                 "duration_s": DURATION_S})  # fmt: skip
    gone = next(k for k in range(count) if (trail[k] >= W if direction > 0 else trail[k] <= 0))
    report = {
        "item": item,
        "frames": count,
        "fps": FPS,
        "objects": [{"name": n, "box": b} for n, b in zip(spec["objects"], boxes)],
        "train": {
            "vehicles": spec["train"],
            "height_px": height,
            "length_px": length,
            "direction": direction,
            "speed_px_s": round(speed, 1),
            "wheel_y": wheel_y,
            "blur_px": blur,
            "enters_s": ENTER_S,
            "gone_frame": gone,
            "enters_frame": int(np.ceil(ENTER_S * FPS)),
        },  # fmt: skip
        "lead_x": lead,
        "trail_x": trail,
        "hidden_frames": hidden,
        "hidden_s": {n: round(len(v) / FPS, 2) for n, v in hidden.items()},
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """``jobs FILE`` writes the photograph jobs; ``build [SAMPLE...]`` makes the composites."""
    if sys.argv[1:2] == ["jobs"]:
        jobs(Path(sys.argv[2]))
        return
    for sample in sys.argv[2:] or SAMPLES:
        r = build(sample)
        print(r["item"], "train", r["train"]["vehicles"], "H", r["train"]["height_px"],
              "L", r["train"]["length_px"], "speed", r["train"]["speed_px_s"], "px/s",
              "gone", r["train"]["gone_frame"], "hidden s", r["hidden_s"])  # fmt: skip


if __name__ == "__main__":
    main()
