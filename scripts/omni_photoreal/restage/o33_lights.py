"""O-33 re-staged: round lights in a real setting switch on one at a time and are counted.

The owner replaced the showroom lamps (2026-10-10): a Christmas tree in a living room (samples
00000 and 00003) or a string of lights along a balcony railing (00002 and 00004), with as many
round bulbs as the abstract sample has objects; their arrangement is free. Every bulb is drawn
on the photograph (``design/plate.png``, which has no lights) unlit, then switched on in turn and
left on, while a small LED display counts 0..N. The count therefore holds by construction: N
bulbs, each lit exactly once, the display ending on N.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o33_lights.py
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-33_*"))[0])
START_HOLD_S, END_HOLD_S, RAMP_S = 0.5, 1.3, 0.15
FESTIVE = [(255, 60, 50), (255, 190, 60), (70, 220, 90), (70, 140, 255), (255, 100, 190),
           (255, 222, 170)]  # fmt: skip
# the strings are festive too: warm-white bulbs (the first build) vanished against the lit door
# count: objects in the abstract sample (checked against its first frame); screen: the display's
# screen corners, clockwise from top left; tree: an outline the bulbs stay inside (they must also
# sit on foliage); rail: the line the string hangs from, in ``swags`` hanging by ``sag`` pixels
SAMPLES = {
    "00000": {"count": 6, "duration": 6, "radius": 15, "colours": FESTIVE,
              "tree": [(650, 40), (480, 250), (380, 420), (520, 520), (800, 520), (920, 400),
                       (840, 230)],
              "screen": [(996, 408), (1222, 408), (1222, 484), (996, 484)]},
    "00001": {"count": 6, "duration": 6, "radius": 14, "colours": FESTIVE,
              # the outline starts well below the tip: a bulb on the tip, before the bright gap
              # in the curtains, was hard to see unlit, and both draws then lit a seventh bulb
              "tree": [(653, 120), (575, 230), (480, 380), (520, 460), (790, 460), (830, 370),
                       (735, 230)],
              "screen": [(1002, 291), (1232, 291), (1232, 419), (1002, 419)]},
    "00003": {"count": 9, "duration": 7, "radius": 14, "colours": FESTIVE,
              "tree": [(650, 20), (520, 200), (420, 380), (480, 440), (860, 440), (900, 330),
                       (760, 180)],
              "screen": [(1006, 331), (1219, 331), (1219, 402), (1006, 402)]},
    "00002": {"count": 18, "duration": 10, "radius": 9, "colours": FESTIVE,
              "rail": [(140, 331), (1000, 207)], "swags": 5, "sag": 24,
              "screen": [(583, 349), (678, 337), (683, 381), (584, 391)]},
    "00004": {"count": 19, "duration": 10, "radius": 10, "colours": FESTIVE,
              "rail": [(84, 391), (1206, 391)], "swags": 6, "sag": 24,
              "screen": [(620, 441), (704, 441), (704, 480), (620, 480)]},
}  # fmt: skip
SEGMENTS = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg",
            7: "abc", 8: "abcdefg", 9: "abcdfg"}  # fmt: skip
PROMPTS = {
    "tree": (
        "Make Video1 look like real camera footage of the living room in Image1 in the evening: "
        "the round light bulbs on the Christmas tree switch on one at a time and stay lit, and "
        "the LED display beside the tree shows how many are lit. Image1 is the first "
        "frame, with every bulb off and the display at 0."
    ),
    "string": (
        "Make Video1 look like real camera footage of the balcony in Image1 at dusk: the round "
        "coloured bulbs of the string of lights along the balcony railing switch on one at a "
        "time, from left to right, and stay lit, and the small LED display on the table shows "
        "how many are lit. Image1 is the first frame, with every bulb off and the display at 0."
    ),
}
RULES = (
    " Keep every bulb exactly where Video1 has it and light each bulb at exactly the moment "
    "Video1 lights it: never light a bulb early, never switch a lit bulb off, and never add, "
    "remove or move a bulb. Keep the number on the display exactly as Video1 shows it in every "
    "frame."
)


def abstract_count(sample: str) -> int:
    """Objects in the abstract first frame (coloured shapes)."""
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 1] > 70) & (hsv[..., 2] > 90)).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    return int(sum(1 for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 40))


def tree_places(plate: np.ndarray, spec: dict, seed: int) -> list[tuple[float, float]]:
    """Spread ``count`` bulbs over the tree's foliage, then order them row by row."""
    outline = np.zeros(plate.shape[:2], np.uint8)
    cv2.fillPoly(outline, [np.array(spec["tree"], np.int32)], 1)
    blue, green, red = (cv2.blur(plate[..., k], (11, 11)).astype(int) for k in range(3))
    foliage = (green >= red - 2) & (green >= blue - 6) & (np.maximum(red, blue) < 120)
    ys, xs = np.nonzero((outline > 0) & foliage)
    rng = np.random.default_rng(seed)
    pool = rng.choice(len(xs), size=min(len(xs), 4000), replace=False)
    points = np.stack([xs[pool], ys[pool]], axis=1).astype(float)
    chosen = [points[np.argmin(points[:, 1])]]
    while len(chosen) < spec["count"]:
        distance = np.min([np.linalg.norm(points - c, axis=1) for c in chosen], axis=0)
        chosen.append(points[int(np.argmax(distance))])
    chosen = np.array(chosen)
    band = (chosen[:, 1].max() - chosen[:, 1].min()) / max(1, round(np.sqrt(spec["count"])))
    rows: dict[int, list] = {}
    for point in chosen:
        rows.setdefault(int((point[1] - chosen[:, 1].min()) / (band + 1e-6)), []).append(point)
    ordered = []
    for index, key in enumerate(sorted(rows)):
        ordered += sorted(rows[key], key=lambda p: p[0], reverse=bool(index % 2))
    return [(float(p[0]), float(p[1])) for p in ordered]


def string_places(spec: dict) -> tuple[list[tuple[float, float]], np.ndarray]:
    """Bulbs evenly along a string of swags under the rail, and the wire's polyline."""
    (ax, ay), (bx, by) = spec["rail"]
    u = np.linspace(0.0, 1.0, 600)
    phase = (u * spec["swags"]) % 1.0
    wire = np.stack(
        [ax + (bx - ax) * u, ay + (by - ay) * u + spec["sag"] * 4 * phase * (1 - phase)], 1
    )
    lengths = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(wire, axis=0), axis=1))])
    marks = (np.arange(spec["count"]) + 0.5) / spec["count"] * lengths[-1]
    drop = spec["radius"] + 3
    places = [(float(np.interp(m, lengths, wire[:, 0])),
               float(np.interp(m, lengths, wire[:, 1]) + drop)) for m in marks]  # fmt: skip
    return places, wire


def digits_layer(shape: tuple[int, int], screen: list, number: int, places: int) -> np.ndarray:
    """Lit seven-segment digits (0-1) warped onto the display's screen."""
    corners = np.float32(screen)
    across = np.linalg.norm(corners[1] - corners[0]) / np.linalg.norm(corners[3] - corners[0])
    tall = 150
    wide = max(100 * places, int(tall * across))  # the canvas has the screen's own proportions
    left = (wide - 100 * places) // 2
    canvas = np.zeros((tall, wide), np.float32)
    text = str(number).rjust(places)
    for index, char in enumerate(text):
        if char == " ":
            continue
        x0, t = left + index * 100 + 22, 13  # segment thickness
        bars = {"a": (x0, 14, 56, t), "g": (x0, 68, 56, t), "d": (x0, 122, 56, t),
                "f": (x0 - t + 2, 22, t, 50), "b": (x0 + 54, 22, t, 50),
                "e": (x0 - t + 2, 78, t, 50), "c": (x0 + 54, 78, t, 50)}  # fmt: skip
        for name in SEGMENTS[int(char)]:
            x, y, w, h = bars[name]
            cv2.rectangle(canvas, (x, y), (x + w, y + h), 1.0, -1)
    source = np.float32([[0, 0], [wide, 0], [wide, tall], [0, tall]])
    inset = corners + (corners.mean(axis=0) - corners) * 0.12
    matrix = cv2.getPerspectiveTransform(source, inset)
    return cv2.warpPerspective(canvas, matrix, (shape[1], shape[0]), flags=cv2.INTER_AREA)


def bars_before(plate: np.ndarray, screen: list) -> np.ndarray:
    """Railing bars that stand in front of the display (dark columns seen just above it)."""
    xs = [p[0] for p in screen]
    top = min(p[1] for p in screen)
    band = plate[top - 16 : top - 5, min(xs) : max(xs)].max(axis=2)
    dark = (band < 70).mean(axis=0) > 0.8
    mask = np.zeros(plate.shape[:2], np.float32)
    for offset in np.flatnonzero(dark):
        mask[top - 6 : max(p[1] for p in screen) + 6, min(xs) + offset] = 1.0
    return cv2.dilate(mask, np.ones((1, 3), np.uint8))


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-33/{sample}"
    spec = SAMPLES[sample]
    if abstract_count(sample) != spec["count"]:
        raise RuntimeError(f"{item}: abstract frame has {abstract_count(sample)} objects")
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png"))
    scene = "tree" if "tree" in spec else "string"
    if scene == "tree":
        places = tree_places(plate, spec, int(sample))
    else:
        places, wire = string_places(spec)
        cv2.polylines(plate, [np.round(wire * 16).astype(np.int32)], False, (22, 22, 24), 2,
                      cv2.LINE_AA, 4)  # fmt: skip
    r = spec["radius"]
    if scene == "string":  # a socket between the wire and each bulb
        for cx, cy in places:
            cv2.rectangle(plate, (int(cx) - 2, int(cy - r - 4)), (int(cx) + 2, int(cy - r)),
                          (20, 20, 22), -1)  # fmt: skip
    yy, xx = np.mgrid[0 : plate.shape[0], 0 : plate.shape[1]].astype(np.float32)
    base = restage.to_linear(plate[..., ::-1])
    emissions, colours = [], []
    for index, (cx, cy) in enumerate(places):
        colour = restage.to_linear(np.array(spec["colours"][index % len(spec["colours"])], float))
        distance = np.hypot(xx - cx, yy - cy)
        d = distance / r
        glass = np.clip((1.0 - d) * r / 1.2, 0.0, 1.0)  # the bulb's disc, one soft pixel of edge
        # unlit: a frosted glass globe faintly tinted with its colour, readable at dusk
        tint = (0.24 + 0.14 * colour) * (0.7 + 0.3 * np.clip(1 - d**2, 0, 1))[..., None]
        spot = 0.30 * np.exp(
            -(((xx - cx + 0.35 * r) ** 2 + (yy - cy + 0.35 * r) ** 2) / (0.2 * r) ** 2)
        )
        unlit = tint + spot[..., None]
        base = base * (1 - 0.85 * glass[..., None]) + unlit * 0.85 * glass[..., None]
        core = (colour * 1.1 + 0.9 * np.exp(-((d / 0.55) ** 2))[..., None]) * glass[..., None]
        halo = colour * (0.55 * np.exp(-((distance / (2.2 * r)) ** 2)) * (1 - glass))[..., None]
        around = np.exp(-((distance / (6.0 * r)) ** 2))[..., None]
        spill = colour * around * (restage.to_linear(plate[..., ::-1]) * 1.6 + 0.01)
        emissions.append((core + halo + spill).astype(np.float32))
        colours.append(spec["colours"][index % len(spec["colours"])])
    count = spec["duration"] * restage.FPS
    step = (spec["duration"] - START_HOLD_S - END_HOLD_S) / spec["count"]
    on_at = [START_HOLD_S + (k + 0.5) * step for k in range(spec["count"])]
    places_shown = 2 if spec["count"] >= 10 else 1
    hidden = bars_before(plate, spec["screen"]) if scene == "string" else 0.0
    led = np.array([1.0, 0.16, 0.05], np.float32)  # red LED, linear RGB
    frames, shown = [], []
    for k in range(count):
        t = k / restage.FPS
        light = np.zeros_like(base)
        for emission, moment in zip(emissions, on_at):
            level = float(restage.ease((t - moment) / RAMP_S))
            if level > 0:
                light += emission * level
        number = int(sum(t >= moment for moment in on_at))
        digits = digits_layer(plate.shape[:2], spec["screen"], number, places_shown) * (1 - hidden)
        glow = cv2.GaussianBlur(digits, (0, 0), 2.5) * 0.35
        light += led * (digits * 1.4 + glow)[..., None]
        frames.append(restage.to_srgb(base + light)[..., ::-1].copy())
        shown.append(number)
    prompt = PROMPTS[scene] + RULES + restage.LOCK
    restage.write_design(item, frames, {"prompt": prompt, "references": ["first.png"],
                                        "duration_s": spec["duration"]})  # fmt: skip
    report = {"item": item, "scene": scene, "count": spec["count"], "radius": r,
              "bulbs": [[round(x, 1), round(y, 1)] for x, y in places], "colours": colours,
              "on_at_s": [round(v, 3) for v in on_at], "screen": spec["screen"],
              "shown": shown}  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: the four open ones)."""
    for sample in sys.argv[1:] or sorted(SAMPLES):
        r = build(sample)
        gaps = [np.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(r["bulbs"])
                for b in r["bulbs"][i + 1 :]]  # fmt: skip
        print(
            r["item"],
            r["scene"],
            "bulbs",
            r["count"],
            "closest pair %.0f px" % min(gaps),
            "last lit at %.2f s" % r["on_at_s"][-1],
            "display ends on",
            r["shown"][-1],
        )


if __name__ == "__main__":
    main()
