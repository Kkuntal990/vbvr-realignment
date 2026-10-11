"""O-85 re-staged: machine parts on rotary tables in a factory turn by the sample's angle.

The owner replaced the dishes on a dining table (2026-10-10). Each abstract shape becomes a
photographed steel part of like outline, lying on a round rotary table on a factory work table
(``design/plate.png``, photographed from straight above, so a turn in the plane is exact). Every
part turns about its own centroid, at a uniform speed, by the sample's angle and in its
direction; a painted arc arrow round each rotary table spans that angle and an instruction card
states it, as the abstract diagram's arrows and title do.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o85_factory.py
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-85_*"))[0])
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
DURATION_S = 5
TURN_FROM_S, TURN_TO_S = 0.6, 3.8
TABLE = 1.25  # rotary table radius in part radii
GEAR, CAM, FLANGE, GUSSET, PENTAGON, SPROCKET, DIAMOND, BLACK_PLATE, CLIPPED, ROTARY = range(10)
# angle (degrees, counter-clockwise positive, as the abstract title states it), the clear part of
# the work table (x0, y0, x1, y1), photographed part radius per abstract pixel of radius, and the
# part standing in for each abstract shape, in the order the shapes are found (see ``shapes``)
SAMPLES = {
    "00000": {"angle": 77, "area": (275, 138, 1038, 688), "size": 2.5, "parts": [GEAR, CAM]},
    "00001": {"angle": 113, "area": (200, 150, 1112, 650), "size": 1.8,
              "parts": [SPROCKET, FLANGE, CAM]},
    # clockwise; the card lies above the parts (no room beside them on this table)
    "00002": {"angle": -171, "area": (240, 250, 1060, 690), "size": 1.2, "card": (404, 205),
              "parts": [CLIPPED, GUSSET, GEAR, CAM]},
    "00003": {"angle": 121, "area": (280, 125, 1062, 600), "size": 1.4,
              "parts": [PENTAGON, CLIPPED, DIAMOND, BLACK_PLATE, FLANGE]},
    "00004": {"angle": 179, "area": (295, 130, 1040, 645), "size": 1.5,
              "parts": [GUSSET, GUSSET, GEAR, BLACK_PLATE, SPROCKET]},
}  # fmt: skip
CARD = (300, 84)  # the instruction card's size (px)
PROMPT = (
    "Make Video1 look like real camera footage, filmed from straight above, of a work table in "
    "a factory: the steel machine parts of Video1 each lie on a round rotary table that turns "
    "slowly about its own centre and then stops. Keep every part's exact place, size, turning "
    "direction, speed and angle in every frame the same as in Video1; no part slides, and no "
    "part turns further than in Video1. Image1 shows the table and every part at the start: "
    "each part keeps exactly the shape, material and colour it has in Image1, and no part is "
    "swapped for another. The painted yellow arrows, the instruction card, the work table and "
    "the floor never move or change." + restage.LOCK
)  # draw 1 (no Image1, no identity sentence) swapped a part for a copy of another in 2 of 4


def shapes(sample: str) -> list[dict]:
    """Centre and radius (abstract pixels) of each coloured shape in the abstract first frame."""
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 1] > 90) & (hsv[..., 2] > 90)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        if stats[k, cv2.CC_STAT_AREA] < 150:
            continue
        contours, _ = cv2.findContours((labels == k).astype(np.uint8), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)  # fmt: skip
        contour = max(contours, key=cv2.contourArea)
        m = cv2.moments(contour)
        centre = np.array([m["m10"] / m["m00"], m["m01"] / m["m00"]])
        radius = float(np.linalg.norm(contour.reshape(-1, 2) - centre, axis=1).max())
        found.append({"centre": centre / frame.shape[0], "radius": radius})
    return found


def centred(sprite: dict) -> dict:
    """A cut-out padded so that its centroid is the middle of its image, with its radius."""
    alpha = sprite["alpha"]
    ys, xs = np.nonzero(alpha > 0.5)
    cx, cy = xs.mean(), ys.mean()
    radius = float(np.hypot(xs - cx, ys - cy).max())
    half = int(radius + 6)
    out = {"bgr": np.zeros((2 * half, 2 * half, 3), np.uint8),
           "alpha": np.zeros((2 * half, 2 * half), np.float32), "radius": radius}  # fmt: skip
    matrix = np.float32([[1, 0, half - cx], [0, 1, half - cy]])
    size = (2 * half, 2 * half)
    out["bgr"] = cv2.warpAffine(sprite["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
    out["alpha"] = cv2.warpAffine(alpha, matrix, size)
    return out


def sized(sprite: dict, radius: float) -> dict:
    """A centred cut-out shrunk to ``radius`` pixels."""
    factor = radius / sprite["radius"]
    return {
        "bgr": cv2.resize(sprite["bgr"], None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(
            sprite["alpha"], None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA
        ),  # fmt: skip
    }


def arrow(canvas: np.ndarray, centre: tuple[float, float], radius: float, angle: float) -> None:
    """Paint an arc arrow spanning ``angle`` degrees (counter-clockwise positive) on the table."""
    start = -60.0
    turns = np.radians(np.linspace(start, start + angle, 90))
    points = np.stack([centre[0] + radius * np.cos(turns), centre[1] - radius * np.sin(turns)], 1)
    layer = np.zeros(canvas.shape[:2], np.float32)
    cv2.polylines(layer, [np.round(points[:-6] * 16).astype(np.int32)], False, 1.0, 6,
                  cv2.LINE_AA, 4)  # fmt: skip
    tip, back = points[-1], points[-10]
    along = (tip - back) / np.linalg.norm(tip - back)
    across = np.array([-along[1], along[0]])
    head = np.array([tip + along * 6, back + across * 11, back - across * 11])
    cv2.fillConvexPoly(layer, np.round(head * 16).astype(np.int32), 1.0, cv2.LINE_AA, 4)
    grey = canvas.mean(axis=2)
    worn = np.clip(grey / (cv2.GaussianBlur(grey, (0, 0), 6) + 1e-3), 0.75, 1.15)  # table's grain
    paint = np.array([28.0, 196.0, 246.0])[None, None] * worn[..., None]
    canvas[:] = restage.over(canvas, paint, layer * 0.88)


def card(canvas: np.ndarray, centre: tuple[float, float], angle: int) -> list[int]:
    """Lay the instruction card on the table; returns its box (x, y, w, h)."""
    way = "COUNTER-CLOCKWISE" if angle > 0 else "CLOCKWISE"
    lines = ["ROTATE EACH PART", f"{abs(angle)}° {way}"]
    wide, tall = CARD
    paper = Image.new("RGB", CARD, (244, 242, 234))
    draw = ImageDraw.Draw(paper)
    draw.rectangle([3, 3, wide - 4, tall - 4], outline=(40, 40, 40), width=2)
    size = 22
    while max(draw.textlength(t, font=ImageFont.truetype(FONT, size)) for t in lines) > wide - 26:
        size -= 1
    font = ImageFont.truetype(FONT, size)
    for row, text in enumerate(lines):
        width = draw.textlength(text, font=font)
        draw.text(((wide - width) / 2, 14 + row * 31), text, font=font, fill=(20, 20, 20))
    sprite = {"bgr": np.array(paper)[..., ::-1].copy(),
              "alpha": np.ones((tall, wide), np.float32)}  # fmt: skip
    sprite["alpha"][[0, -1], :] = 0
    sprite["alpha"][:, [0, -1]] = 0
    bgr, alpha = restage.placed(sprite, centre, 2.5, 1.0, canvas.shape)
    canvas[:] = restage.shadow(canvas, alpha, (3, 4), 4.0, 0.35)
    canvas[:] = restage.over(canvas, bgr, alpha)
    return [int(centre[0] - 150), int(centre[1] - 50), 300, 100]


def build(sample: str, sprites: list[dict]) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-85/{sample}"
    spec = SAMPLES[sample]
    folder = restage.item_dir(item) / "design"
    base = cv2.imread(str(folder / "plate.png")).astype(np.float32)
    x0, y0, x1, y1 = spec["area"]
    found = shapes(sample)
    if len(found) != len(spec["parts"]):
        raise RuntimeError(f"{item}: {len(found)} shapes for {len(spec['parts'])} parts")
    objects = []
    for shape, part in zip(found, spec["parts"]):
        centre = (x0 + shape["centre"][0] * (x1 - x0), y0 + shape["centre"][1] * (y1 - y0))
        radius = shape["radius"] * spec["size"]
        table = sized(sprites[ROTARY], radius * TABLE)
        objects.append({"centre": centre, "radius": radius, "part": sized(sprites[part], radius),
                        "table": table, "sprite": part})  # fmt: skip
    gaps = [np.hypot(a["centre"][0] - b["centre"][0], a["centre"][1] - b["centre"][1])
            - (a["radius"] + b["radius"]) * TABLE
            for i, a in enumerate(objects) for b in objects[i + 1 :]]  # fmt: skip
    for one in objects:
        arrow(base, one["centre"], one["radius"] * TABLE + 13, spec["angle"])
    place = spec.get("card", (x1 - CARD[0] / 2 - 14, y1 - CARD[1] / 2 - 12))
    card_box = card(base, place, spec["angle"])
    count = DURATION_S * restage.FPS
    t = np.arange(count) / restage.FPS
    turned = np.clip((t - TURN_FROM_S) / (TURN_TO_S - TURN_FROM_S), 0.0, 1.0) * spec["angle"]
    frames = []
    for k in range(count):
        frame = base.copy()
        for one in objects:
            bgr, alpha = restage.placed(one["table"], one["centre"], turned[k], 1.0, frame.shape)
            frame = restage.shadow(frame, alpha, (4, 6), 6.0, 0.45)
            frame = restage.over(frame, bgr, alpha)
            bgr, alpha = restage.placed(one["part"], one["centre"], turned[k], 1.0, frame.shape)
            frame = restage.shadow(frame, alpha, (2, 3), 2.5, 0.4)
            frame = restage.over(frame, bgr, alpha)
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    report = {
        "item": item,
        "angle": spec["angle"],
        "objects": [
            {
                "centre": [round(float(v), 1) for v in one["centre"]],
                "radius": round(one["radius"], 1),
                "table_radius": round(one["radius"] * TABLE, 1),
                "sprite": one["sprite"],
            }
            for one in objects
        ],  # fmt: skip
        "smallest_gap_px": round(float(min(gaps)), 1) if gaps else None,
        "card_box": card_box,
        "turned": turned.round(2).tolist(),
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    sheet = cv2.imread(str(restage.RUN / "assets/parts.png"))
    sprites = [centred(found) for found in restage.cutouts(sheet, min_area=20000)]
    if len(sprites) != 10:
        raise RuntimeError(f"{len(sprites)} parts cut out of the sheet, 10 wanted")
    for sample in sys.argv[1:] or sorted(SAMPLES):
        r = build(sample, sprites)
        print(
            r["item"],
            "angle",
            r["angle"],
            "parts",
            [o["sprite"] for o in r["objects"]],
            "radii",
            [o["radius"] for o in r["objects"]],
            "smallest gap",
            r["smallest_gap_px"],
        )


if __name__ == "__main__":
    main()
