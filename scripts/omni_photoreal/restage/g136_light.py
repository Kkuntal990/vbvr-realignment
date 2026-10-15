"""G-136 re-staged: sunlight through two coloured glass panes, objects on the floor, digital rings.

Abstract task ("locate points in the overlapping area"): two coloured semi-transparent shapes
overlap on a white canvas among 100-280 black dots, and a red ring appears round every dot that
lies inside the overlap. Owner's direction (2026-10-15): the toy-brick and hand staging is rejected;
"we need some realistic intersection of two areas and we select the objects in the intersection".
Here:

* a glass-roofed pavilion, atrium or conservatory: sunlight falls through two coloured panes in the
  roof (out of view) and lands on the floor as two coloured light patches with exactly the abstract
  shapes and roughly the abstract colours (the transmittance of each pane is the abstract colour
  over the abstract white, in linear light). Where they overlap the light has passed through both
  panes, so that patch is the product of the two tints; the rest of the roof is clear glass, so the
  rest of the floor is in plain sunlight. The camera looks straight down, locked off;
* one small, dark, roundish natural object (grapes, conkers, black olives, basalt pebbles,
  blackberries)
  lies on the floor at every abstract dot, cut out of an image-model photograph and pasted with a
  contact shadow (one sun, from the upper left); an object lying in a patch is tinted by its light.
  The 1280x720 picture holds the abstract square (``SCALE``) in its middle; the floor continues into
  the side bands (and the margins above and below) with extra objects scattered at the same
  density, outside both patches by construction (recorded as ``extra`` in ``composite.json``);
* the answer is derived from the first frame (the two shapes are convex, so each is the convex
  hull of its visible pixels; every dot centre is detected) and VERIFIED against the ring centres in
  ``final_frame.png``: the set of dots inside both shapes must be exactly the ringed dots;
* the selection is digital: thin red rings with a white edge are drawn one after another round the
  objects in the overlap (from 1.0 s, 0.5 s apart, 0.4 s each), on the still scene or on an Omni
  polish of it, so they are exact by construction.

Run from the worktree root (items are ``G-136/00000``; none given: all five):

    export PYTHONPATH=src
    B=scripts/omni_photoreal/restage/g136_light.py
    .venv/bin/python $B read                       # derive + verify the answer of each sample
    .venv/bin/python $B jobs assets A.json         # bare floors and object sheets
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs A.json
    .venv/bin/python $B build --own                # pasted scenes (scene_own.png), composite
    .venv/bin/python $B jobs settle T.json         # the image-model edit of each pasted scene
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs T.json   # then settle2, 3
    .venv/bin/python $B build                      # scene.png (settled if accepted), composite
    .venv/bin/python $B ring still                 # draws/still.ring.mp4: the composite + rings
    .venv/bin/python -m think_gen.omni_photoreal.restage polish --items G-136/00000 --draws 1
    .venv/bin/python $B ring draw1                 # draws/draw1.ring.mp4 on an Omni draw
    .venv/bin/python scripts/omni_photoreal/restage/g136_check.py check G-136/00000 draw1.ring

The image-model edit (``accepted_edit``) is accepted only if every object kept its place (within
``PLACE_ACCEPT`` px, on the same side of the overlap's edge, none touching), nothing dark and new
appeared, and both patches kept their geometry (IoU 0.97); an accepted edit's measured object
centres become the centres the rings are drawn on. Otherwise the pasted scene stays.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

BENCH = (
    Path(__file__).resolve().parents[3]
    / "outputs/bench500/vbvr-bench/Out-of-Domain_50"
    / "G-136_locate_point_in_overlapping_area_data-generator"
)
FAMILY = "G-136"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
EXPECTED = {"00000": 3, "00001": 2, "00002": 2, "00003": 2, "00004": 2}  # by eye, ringed dots
W, H = restage.SIZE
FPS = restage.FPS
SECONDS = 5

SCALE = 0.66  # abstract px -> picture px: the 1024 square becomes a 676 px square at the middle
LEFT = (W - 1024 * SCALE) / 2
TOP = (H - 1024 * SCALE) / 2

# objects: area-equivalent diameter range (px) per kind; the nearest two never touch
DIAMETER = {"grapes": (13.5, 17.0), "conkers": (14.0, 17.5), "olives": (12.5, 15.5),
            "pebbles": (12.0, 16.5), "blackberries": (12.5, 16.0)}  # fmt: skip
GAP = 3.0  # px of floor kept between two object bodies
PALE_SHARE = 0.15  # most of a cut-out's pixels that may be pale (grey above 120)
MIN_R = 5.5  # an object is never drawn smaller than 11 px across
MAX_MOVE = 14.0  # the most a dot outside the overlap is moved from its mapped place (px)
EDGE_MARGIN = 10.0  # extra objects keep this far from the frame's edge

# The ring: a thin red stroke with a fine white edge, a faint drop shadow, drawn once round.
RING_R, RING_THICK, RING_EDGE = 16.0, 3.0, 1.2  # px
RING_START_S, RING_GAP_S, RING_DRAW_S, RING_END_S = 1.0, 0.5, 0.4, 3.5
RING_RED = (38, 38, 226)  # BGR
RING_SS = 4  # supersampling of the stroke
RING_CLEAR = RING_R + RING_THICK / 2 + RING_EDGE + 1.5  # other objects stay this far from a ring
PLACE_ACCEPT = 5.0  # an object of an accepted image-model edit lies at most this far from its place
IOU_PANE = 0.97  # a pane's patch of an accepted edit against the pasted scene's
IOU_BOTH = 0.90  # the overlap (a product of two reads, so it moves most when the tone shifts)
PENUMBRA = 1.4  # sigma (px) of the sunlight edge of a patch
SUN = (0.22, 0.30)  # a shadow falls to the lower right: offset in object diameters

# ---- what each sample is made of
PLACES = {
    "00000": {
        "key": "limestone",
        "floor_short": "pale limestone flagstone",
        "floor": "large pale cream-grey limestone flagstones laid in a regular pattern with narrow "
        "mortar joints, fine natural pitting and faint veining, swept clean",
        "where": "a garden pavilion with a glass roof under a grapevine pergola",
        "kind": "grapes",
        "what": "single detached black grapes (round, glossy blue-black with a faint dusty bloom, "
        "no stems)",
        "ground": "green",
        "sheets": ("b",),  # sheet a came out blue-grey like blueberries; b is blue-black
    },
    "00001": {
        "key": "concrete",
        "floor_short": "polished light-grey concrete",
        "floor": "smooth polished light-grey concrete with very fine hairline expansion joints "
        "forming large squares and faint trowel marks, swept clean",
        "where": "the glass-roofed atrium of a park visitor centre in autumn",
        "kind": "conkers",
        "what": "freshly fallen horse-chestnut conkers, glossy dark mahogany brown with a small "
        "pale scar, out of their husks",
        "ground": "green",
    },
    "00002": {
        "key": "travertine",
        "floor_short": "pale travertine tile",
        "floor": "pale cream travertine tiles in a regular grid with thin joints and small natural "
        "pits, swept clean",
        "where": "a Mediterranean courtyard conservatory with an olive tree in a pot",
        "kind": "olives",
        "what": "whole ripe black olives, glossy dark purple-black, some with a short stub of stem",
        "ground": "blue",
    },
    "00003": {
        "key": "marble",
        "floor_short": "white marble slab",
        "floor": "polished white marble in large square slabs with soft grey veining and fine "
        "joints, spotless",
        "where": "a spa atrium with a glass roof and a pebble water feature",
        "kind": "pebbles",
        "what": "small smooth dark basalt river pebbles, charcoal black to dark grey, round to "
        "slightly oval, with a slight sheen",
        "ground": "green",
    },
    "00004": {
        "key": "decking",
        "floor_short": "pale oak decking",
        "floor": "pale weathered oak decking boards running left to right, perfectly parallel to "
        "each other and to the picture's top and bottom edges, with visible grain and narrow "
        "dark gaps between the boards, swept clean",
        "where": "a conservatory beside a hedgerow garden with a bramble hedge",
        "kind": "blackberries",
        "what": "ripe blackberries, glossy black-purple, each a compact cluster of small "
        "drupelets, round to slightly oval, with a tiny dark calyx at one end",
        "ground": "green",
    },
}
GROUND_HEX = {"green": "bright pure green (#00FF00)", "blue": "bright pure blue (#0000FF)"}

FLOOR_PROMPT = (
    "A real photograph looking STRAIGHT DOWN (a perfect top view, the camera pointing exactly at "
    "the floor, no horizon, no perspective, no vanishing point: every joint and board runs "
    "perfectly straight and parallel to the picture's edges) at a bare floor: {floor}. Wide 16:9 "
    "picture filled edge to edge by the floor alone: no walls, no skirting, no plant pots, no "
    "plants, no water features, no inset beds, no furniture, no drains, no objects, no people, no "
    "hands, no text. Bright, even, direct midday sunlight on the whole floor, no coloured light, "
    "no patches of light and shade, no cast shadows. Natural colour, sharp, high resolution, "
    "evenly exposed."
)
SHEET_PROMPT = (
    "A product photograph looking straight down from directly above at {count} separate {what}. "
    "Each lies alone, well apart from all the others (a clear gap of at least one object's width "
    "between any two), turned a different way, a little different in size and markings. They lie "
    "on a perfectly flat, uniform, {ground} background with flat even light and no shadows. "
    "Wide 16:9 picture. Nothing in the picture is the colour of the background. Nothing else, no "
    "text."
)
SHEETS = ("a", "b")  # two sheets per kind (about 28 sprites)
SETTLE_PROMPTS = (
    "Make this one real photograph taken straight down in {where}. Sunlight falls through two "
    "coloured panes of glass in the roof and lands on the floor as two coloured patches of light "
    "that overlap: keep both patches exactly where they are, with the same shapes, sizes, sharp "
    "edges and colours, and the darker mixed colour where they cross. Settle every one of the "
    "{kind} into the floor with natural contact shadows falling toward the lower right, tinted by "
    "the light they lie in; keep every one exactly where it is, at its size, shape and colour; "
    "add none and remove none. Keep the floor as it is (the same surface and colours). Add "
    "nothing else: no people, no hands, no text, no rings, no marks.",
    "Retouch this photograph taken straight down in {where} as lightly as you can. Change only the "
    "feel of the light: a little more realistic sunlight and soft contact shadows under the "
    "{kind}. Every {kind} stays exactly where it is, with the same size, shape and colour, none "
    "added, none removed. The two coloured patches of light (and the darker mixed colour where "
    "they cross) keep exactly their shapes, positions, edges and colours. Keep the floor, its "
    "joints and its brightness exactly as they are, with no new shadows or bands of light. Add "
    "nothing: no people, no hands, no text, no rings, no marks.",
    "Give this photograph, taken straight down in {where}, a very slightly more photographic "
    "finish: natural micro-contrast and sharpness, gentle contact shadows under the {kind}. Do not "
    "move, resize, recolour, add or remove anything: every one of the {kind} and both coloured "
    "patches of light must stay pixel for pixel where they are, and the floor must keep its "
    "brightness evenly across the picture. No people, no hands, no text, no rings, no marks.",
)
SETTLED = ("scene_settled.png", "scene_settled2.png", "scene_settled3.png")


def items() -> list[str]:
    """Every item of the family."""
    return [f"{FAMILY}/{sample}" for sample in SAMPLES]


def design_dir(item: str) -> Path:
    """The design folder of an item."""
    return restage.item_dir(item) / "design"


def asset(name: str) -> Path:
    """A shared asset of the run (photographs, sheets)."""
    return restage.RUN / "assets" / f"g136_{name}.png"


def jobs(stage: str, path: Path) -> None:
    """Write the photograph jobs of one stage: ``assets`` or ``settle[2|3]``."""
    todo: list[dict] = []
    if stage == "assets":
        for item in items():
            place = PLACES[item.split("/")[1]]
            todo.append({"out": str(design_dir(item) / "bare.png"), "size": [W, H],
                         "aspect": "16:9",
                         "prompt": FLOOR_PROMPT.format(floor=place["floor"])})  # fmt: skip
            for letter in SHEETS:
                prompt = SHEET_PROMPT.format(count="sixteen", what=place["what"],
                                             ground=GROUND_HEX[place["ground"]])  # fmt: skip
                todo.append({"out": str(asset(f"{place['kind']}_{letter}")), "aspect": "16:9",
                             "prompt": prompt})  # fmt: skip
    else:  # settle, settle2, settle3: the n-th try, only for scenes no earlier try was accepted
        number = int(stage[6:] or 1)
        for item in items():
            place = PLACES[item.split("/")[1]]
            folder = design_dir(item)
            saved = folder / "scene.json"
            if number > 1 and (
                not saved.exists() or json.loads(saved.read_text())["report"]["scene"] == "settled"
            ):
                continue
            prompt = SETTLE_PROMPTS[number - 1].format(where=place["where"], kind=place["kind"])
            todo.append({"out": str(folder / SETTLED[number - 1]),
                         "sources": [str(folder / "scene_own.png")], "size": [W, H],
                         "aspect": "16:9", "prompt": prompt})  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- reading the abstract task
def kmeans_dots(points: np.ndarray, count: int) -> np.ndarray:
    """``count`` dot centres of one merged dark blob (k-means on its pixel coordinates)."""
    data = points.astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.05)
    _, _, centres = cv2.kmeans(data, count, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
    return centres


def hull_mask(region: np.ndarray) -> np.ndarray:
    """Convex hull (filled) of a boolean region: the shapes are convex, dots only hide parts."""
    opened = cv2.morphologyEx(region.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(opened)
    hull = cv2.convexHull(np.c_[xs, ys].astype(np.int32))
    mask = np.zeros(region.shape, np.uint8)
    cv2.fillConvexPoly(mask, hull, 1)
    return mask.astype(bool)


def shape_name(mask: np.ndarray) -> str:
    """circle, triangle, rectangle, hexagon (or n-gon) from the outline of a convex mask."""
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(contours, key=cv2.contourArea)
    corners = len(cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True))
    return {3: "triangle", 4: "rectangle", 6: "hexagon"}.get(corners, "circle")


def read(item: str) -> dict:
    """The two shapes and every dot of one abstract sample, and the answer, VERIFIED.

    From ``first_frame.png``: every dark blob is a dot (a blob of several touching dots is split by
    k-means into its count, from its area over a single dot's), the three non-white colours are
    the two single regions and the overlap (the one that touches the white canvas least), and each
    shape is the convex hull of its visible pixels (its own colour plus the overlap's). A dot is in
    the overlap if its centre is inside both hulls. The answer is then checked against the red
    rings of ``final_frame.png``: the set of ringed dots must equal the set of overlap dots.
    """
    folder = BENCH / item.split("/")[1]
    first = cv2.imread(str(folder / "first_frame.png"))
    final = cv2.imread(str(folder / "final_frame.png"))
    size = first.shape[0]
    dark = (first.max(2) < 90).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    single = float(np.median(stats[1:, 4]))
    extent = float(np.median(np.maximum(stats[1:, 2], stats[1:, 3])))
    dots, merged = [], []
    for k in range(1, count):
        area, width, height = stats[k, 4], stats[k, 2], stats[k, 3]
        many = max(1, int(round(area / single)))
        if many == 1 and max(width, height) > extent + 2.5:
            many = 2
        ys, xs = np.nonzero(labels == k)
        if many == 1:
            dots.append((float(xs.mean()), float(ys.mean())))
            continue
        centres = kmeans_dots(np.c_[xs, ys], many)
        merged.append({"blob_centre": [round(float(xs.mean()), 1), round(float(ys.mean()), 1)],
                       "dots": many, "area": int(area)})  # fmt: skip
        dots.extend((float(x), float(y)) for x, y in centres)
    # colours
    rgb = first[..., ::-1].astype(np.int32)
    light = first.max(2) >= 90
    values, counts = np.unique(rgb[light], axis=0, return_counts=True)
    canvas = values[counts.argmax()]
    far = np.abs(values - canvas).sum(1) > 40
    values, counts = values[far], counts[far]
    palette = values[np.argsort(-counts)[:3]]
    table = np.vstack([canvas, palette])
    distance = np.abs(rgb[:, :, None, :] - table[None, None]).sum(3)
    klass = np.where((distance.min(2) < 30) & light, distance.argmin(2), -1)  # 0 canvas, 1..3
    ratio = []
    for c in (1, 2, 3):
        region = (klass == c).astype(np.uint8)
        edge = region - cv2.erode(region, np.ones((3, 3), np.uint8))
        near_canvas = cv2.dilate((klass == 0).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        ratio.append(float((edge.astype(bool) & near_canvas).sum() / max(edge.sum(), 1)))
    both = 1 + int(np.argmin(ratio))
    singles = sorted([c for c in (1, 2, 3) if c != both],
                     key=lambda c: float(np.nonzero(klass == c)[1].mean()))  # fmt: skip
    a_class, b_class = singles
    mask_a = hull_mask((klass == a_class) | (klass == both))
    mask_b = hull_mask((klass == b_class) | (klass == both))
    overlap = mask_a & mask_b
    predicted = np.where(overlap, both, np.where(mask_a, a_class, np.where(mask_b, b_class, 0)))
    known = klass >= 0
    agree = float((predicted[known] == klass[known]).mean())
    inside = cv2.distanceTransform(overlap.astype(np.uint8), cv2.DIST_L2, 5)
    outside = cv2.distanceTransform((~overlap).astype(np.uint8), cv2.DIST_L2, 5)
    rows = []
    for k, (x, y) in enumerate(dots):
        ix, iy = int(round(x)), int(round(y))
        signed = float(inside[iy, ix] if overlap[iy, ix] else -outside[iy, ix])
        rows.append({"index": k, "x": round(x, 2), "y": round(y, 2),
                     "in_a": bool(mask_a[iy, ix]), "in_b": bool(mask_b[iy, ix]),
                     "overlap": bool(overlap[iy, ix]), "edge_px": round(signed, 1)})  # fmt: skip
    # rings of the final frame
    changed = np.abs(first.astype(np.int32) - final.astype(np.int32)).sum(2) > 120
    red = (final[..., 2] > 200) & (final[..., 1] < 70) & (final[..., 0] < 70) & changed
    linked = cv2.dilate(red.astype(np.uint8), np.ones((5, 5), np.uint8))
    pieces, piece_labels, piece_stats, _ = cv2.connectedComponentsWithStats(linked, 8)
    rings = []
    for k in range(1, pieces):
        if piece_stats[k, 4] < 150:
            continue
        ys, xs = np.nonzero((piece_labels == k) & red)
        cx, cy = (xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0
        near = min(range(len(dots)), key=lambda d: np.hypot(dots[d][0] - cx, dots[d][1] - cy))
        rings.append({"x": round(float(cx), 1), "y": round(float(cy), 1),
                      "radius": round(float((xs.max() - xs.min()) / 2.0), 1),
                      "dot": near, "dot_off_px": round(float(np.hypot(
                          dots[near][0] - cx, dots[near][1] - cy)), 1)})  # fmt: skip
    ringed = sorted(r["dot"] for r in rings)
    wanted = sorted(r["index"] for r in rows if r["overlap"])
    problems = []
    if ringed != wanted:
        problems.append(f"ringed dots {ringed} != overlap dots {wanted}")
    if len(set(ringed)) != len(ringed):
        problems.append("two rings on one dot")
    if any(r["dot_off_px"] > 4.0 for r in rings):
        problems.append("a ring is not centred on its dot")
    if agree < 0.995:
        problems.append(f"hulls reproduce only {agree:.4f} of the coloured pixels")
    if len(wanted) != EXPECTED[item.split("/")[1]]:
        problems.append(
            f"{len(wanted)} overlap dots, expected by eye {EXPECTED[item.split('/')[1]]}"
        )
    return {"item": item, "size": size, "dots": rows, "merged_blobs": merged,
            "single_area": single, "palette": [[int(v) for v in c] for c in table],
            "canvas_rgb": [int(v) for v in canvas],
            "classes": {"a": int(a_class), "b": int(b_class), "overlap": int(both)},
            "a_rgb": [int(v) for v in table[a_class]], "b_rgb": [int(v) for v in table[b_class]],
            "overlap_rgb": [int(v) for v in table[both]],
            "shapes": {"a": shape_name(mask_a), "b": shape_name(mask_b)},
            "hull_agreement": round(agree, 5), "rings": rings,
            "overlap_dots": wanted, "ringed_dots": ringed, "verified": not problems,
            "problems": problems,
            "masks": {"a": mask_a, "b": mask_b}}  # fmt: skip


# ---- the picture's geometry
def to_picture(x: float, y: float) -> np.ndarray:
    """An abstract point (px of the 1024 square) in the 1280x720 picture."""
    return np.array([LEFT + x * SCALE, TOP + y * SCALE])


def patch_polygon(mask: np.ndarray) -> np.ndarray:
    """The outline of an abstract hull mask, in picture px (float)."""
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(contours, key=cv2.contourArea)[:, 0, :].astype(np.float64)
    return np.array([to_picture(x, y) for x, y in contour])


def soft_mask(polygon: np.ndarray, sigma: float = PENUMBRA) -> np.ndarray:
    """A patch of light: the polygon filled at 4x, area-averaged, then the sunlight's penumbra."""
    big = np.zeros((H * 4, W * 4), np.uint8)
    cv2.fillPoly(big, [np.round(polygon * 4).astype(np.int32)], 255)
    flat = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    return cv2.GaussianBlur(flat, (0, 0), sigma) if sigma > 0 else flat


def tints(task: dict) -> dict:
    """The panes' transmittance (BGR, linear light): the abstract colour over the abstract white."""
    white = restage.to_linear(np.array(task["canvas_rgb"][::-1], np.float32))
    ta = restage.to_linear(np.array(task["a_rgb"][::-1], np.float32)) / white
    tb = restage.to_linear(np.array(task["b_rgb"][::-1], np.float32)) / white
    return {"a": ta.astype(np.float32), "b": tb.astype(np.float32)}


def transmittance(mask_a: np.ndarray, mask_b: np.ndarray, tint: dict) -> np.ndarray:
    """Light reaching the floor (BGR, linear): clear glass 1, pane A's tint, B's, both's product."""
    one_a = 1.0 + (tint["a"] - 1.0) * mask_a[..., None]
    one_b = 1.0 + (tint["b"] - 1.0) * mask_b[..., None]
    return (one_a * one_b).astype(np.float32)


# ---- cut-outs
def pool_of(place: dict) -> list[dict]:
    """The cut-outs of an object kind (both sheets), whole ones only."""
    found: list[dict] = []
    for letter in place.get("sheets", SHEETS):
        sheet = cv2.imread(str(asset(f"{place['kind']}_{letter}")))
        height, width = sheet.shape[:2]
        for cut in restage.cutouts(sheet, 2500, place["ground"]):
            x, y, w, h = cut["box"]
            if x <= 1 or y <= 1 or x + w >= width - 1 or y + h >= height - 1:
                continue  # cropped by the sheet's edge
            found.append(cut)
    areas = np.array([c["alpha"].sum() for c in found])
    middle = float(np.median(areas))
    whole = [c for c, a in zip(found, areas) if 0.5 * middle <= a <= 1.7 * middle]
    # the objects must read as dark points: a conker lying scar up is mostly pale, so it is left out
    dark = []
    for cut in whole:
        grey = cv2.cvtColor(cut["bgr"], cv2.COLOR_BGR2GRAY)
        core = cut["alpha"] > 0.9
        if float((grey[core] > 120).mean()) <= PALE_SHARE:
            dark.append(cut)
    return dark


def sprite_of(cut: dict, diameter: float) -> dict:
    """A cut-out scaled to an area-equivalent ``diameter``, on a square canvas at its centroid."""
    alpha = cut["alpha"]
    scale = diameter / (2 * np.sqrt(float(alpha.sum()) / np.pi))
    size = (max(int(round(alpha.shape[1] * scale)), 3), max(int(round(alpha.shape[0] * scale)), 3))
    bgr = cv2.resize(cut["bgr"], size, interpolation=cv2.INTER_AREA)
    soft = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)
    ys, xs = np.nonzero(soft > 0.5)
    cx, cy = float(xs.mean()), float(ys.mean())
    half = int(np.ceil(np.hypot(xs - cx, ys - cy).max())) + 3
    square = 2 * half + 1
    pad_bgr = np.zeros((square, square, 3), np.uint8)
    pad_alpha = np.zeros((square, square), np.float32)
    x0, y0 = int(round(half - cx)), int(round(half - cy))
    h, w = soft.shape
    xa, ya = max(x0, 0), max(y0, 0)
    xb, yb = min(x0 + w, square), min(y0 + h, square)
    pad_bgr[ya:yb, xa:xb] = bgr[ya - y0 : yb - y0, xa - x0 : xb - x0]
    pad_alpha[ya:yb, xa:xb] = soft[ya - y0 : yb - y0, xa - x0 : xb - x0]
    return {"bgr": pad_bgr, "alpha": pad_alpha}


def stamp(piece: dict, centre: np.ndarray, angle: float, flip: bool) -> tuple:
    """A sprite turned ``angle`` degrees about its centre and put at ``centre`` (sub-pixel).

    Returns ``(y0, y1, x0, x1, bgr, alpha)``: the window of the frame it covers and its pixels.
    """
    bgr, alpha = piece["bgr"], piece["alpha"]
    if flip:
        bgr, alpha = bgr[:, ::-1], alpha[:, ::-1]
    side = alpha.shape[0]
    cx, cy = float(centre[0]), float(centre[1])
    x0, y0 = int(np.floor(cx)) - side // 2, int(np.floor(cy)) - side // 2
    matrix = cv2.getRotationMatrix2D(((side - 1) / 2, (side - 1) / 2), angle, 1.0)
    matrix[:, 2] += (cx - x0 - (side - 1) / 2, cy - y0 - (side - 1) / 2)
    out_bgr = cv2.warpAffine(np.ascontiguousarray(bgr), matrix, (side, side),
                             flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    out_alpha = np.clip(cv2.warpAffine(np.ascontiguousarray(alpha), matrix, (side, side),
                                       flags=cv2.INTER_LINEAR), 0.0, 1.0)  # fmt: skip
    ya, yb, xa, xb = max(y0, 0), min(y0 + side, H), max(x0, 0), min(x0 + side, W)
    return (ya, yb, xa, xb, out_bgr[ya - y0 : yb - y0, xa - x0 : xb - x0],
            out_alpha[ya - y0 : yb - y0, xa - x0 : xb - x0])  # fmt: skip


# ---- the layout: where every object lies
def sunlit_edges(overlap: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Signed distance to the overlap's edge (px, positive inside) and the unit step outward."""
    inside = cv2.distanceTransform(overlap.astype(np.uint8), cv2.DIST_L2, 5)
    outside = cv2.distanceTransform((~overlap).astype(np.uint8), cv2.DIST_L2, 5)
    signed = (inside - outside).astype(np.float32)
    smooth = cv2.GaussianBlur(signed, (0, 0), 2.0)
    gy, gx = np.gradient(smooth)
    norm = np.maximum(np.hypot(gx, gy), 1e-6)
    return signed, np.stack([-gx / norm, -gy / norm], axis=-1)  # points out of the overlap


def sample_at(field: np.ndarray, point: np.ndarray) -> np.ndarray:
    """A map at a point (nearest pixel, clamped to the picture)."""
    x = int(np.clip(round(float(point[0])), 0, W - 1))
    y = int(np.clip(round(float(point[1])), 0, H - 1))
    return field[y, x]


def layout(item: str) -> dict:
    """Object centres, sizes, cut-outs and turns of one sample, dots first, then the extras.

    Each abstract dot is mapped into the picture; dots outside the overlap that crowd a neighbour,
    stand in a ring's way or straddle the overlap's edge are moved (at most ``MAX_MOVE`` px) and
    shrunk if they still do not fit; dots inside the overlap stay where they are (the ring's
    centre is the abstract dot) and shrink to clear a neighbour or the overlap's edge. Extras
    continue the scatter at the abstract's density outside the abstract square.
    """
    from scipy.spatial import cKDTree

    task = read(item)
    if not task["verified"]:
        raise SystemExit(f"{item}: {task['problems']}")
    sample = item.split("/")[1]
    place = PLACES[sample]
    rng = np.random.default_rng(int(sample) + 136)
    polygons = {k: patch_polygon(task["masks"][k]) for k in ("a", "b")}
    hard = {k: soft_mask(v, 0.0) > 0.5 for k, v in polygons.items()}
    overlap = hard["a"] & hard["b"]
    signed, outward = sunlit_edges(overlap)
    lo, hi = DIAMETER[place["kind"]]
    dots = task["dots"]
    count = len(dots)
    origin = np.array([to_picture(d["x"], d["y"]) for d in dots])
    pos = origin.copy()
    radius = rng.uniform(lo, hi, count) / 2
    fixed = np.array([d["overlap"] for d in dots])
    # a fixed object inside the overlap must clear the overlap's edge (else it is reported)
    for k in np.nonzero(fixed)[0]:
        radius[k] = max(MIN_R, min(radius[k], float(sample_at(signed, pos[k])) - 0.8))
    rings = [k for k in range(count) if fixed[k]]
    for turn in range(900):
        changed = False
        pairs = cKDTree(pos).query_pairs(float(radius.max()) * 2 + GAP)
        for i, j in sorted(pairs):
            vec = pos[j] - pos[i]
            dist = float(np.hypot(*vec))
            need = radius[i] + radius[j] + GAP
            if dist >= need - 1e-3:
                continue
            u = vec / dist if dist > 1e-6 else np.array([1.0, 0.0])
            deficit = need - dist
            changed = True
            if fixed[i] and fixed[j]:
                give = (need - dist) / 2
                radius[i] = max(MIN_R, radius[i] - give)
                radius[j] = max(MIN_R, radius[j] - give)
            elif fixed[i]:
                pos[j] += u * deficit
            elif fixed[j]:
                pos[i] -= u * deficit
            else:
                pos[i] -= u * deficit / 2
                pos[j] += u * deficit / 2
        for j in range(count):
            if fixed[j]:
                continue
            for i in rings:  # clear of every ring
                vec = pos[j] - pos[i]
                dist = float(np.hypot(*vec))
                need = RING_CLEAR + radius[j]
                if dist < need:
                    pos[j] += (vec / max(dist, 1e-6)) * (need - dist)
                    changed = True
            side = float(sample_at(signed, pos[j]))  # not into the overlap, body clear of its edge
            if side > -(radius[j] + 1.0):
                pos[j] += sample_at(outward, pos[j]) * (side + radius[j] + 1.0)
                changed = True
            away = pos[j] - origin[j]
            if np.hypot(*away) > MAX_MOVE:  # budget: back to the circle round the mapped place
                pos[j] = origin[j] + away / np.hypot(*away) * MAX_MOVE
                radius[j] = max(MIN_R, radius[j] - 0.15)
            pos[j] = np.clip(pos[j], [EDGE_MARGIN, EDGE_MARGIN], [W - EDGE_MARGIN, H - EDGE_MARGIN])
        if not changed:
            break
    # extras: the same density outside the abstract square, dart-thrown, never touching anything
    square = (LEFT, TOP, LEFT + 1024 * SCALE, TOP + 1024 * SCALE)
    outside_area = W * H - (1024 * SCALE) ** 2
    wanted = int(round(count / (1024 * SCALE) ** 2 * outside_area))
    positions, radii = list(pos), list(radius)
    tree_points = np.array(positions)
    extras: list[tuple[np.ndarray, float]] = []
    tries = 0
    while len(extras) < wanted and tries < 200000:
        tries += 1
        point = np.array([rng.uniform(EDGE_MARGIN, W - EDGE_MARGIN),
                          rng.uniform(EDGE_MARGIN, H - EDGE_MARGIN)])  # fmt: skip
        if square[0] <= point[0] <= square[2] and square[1] <= point[1] <= square[3]:
            continue
        r = float(rng.uniform(lo, hi)) / 2
        near = np.hypot(*(tree_points - point).T) < (np.array(radii) + r + GAP)
        if near.any():
            continue
        extras.append((point, r))
        positions.append(point)
        radii.append(r)
        tree_points = np.array(positions)
    pool = pool_of(place)
    objects = []
    for k in range(len(positions)):
        extra = k >= count
        cut = pool[int(rng.integers(len(pool)))]
        objects.append({
            "index": k, "dot": None if extra else k, "extra": extra,
            "centre": positions[k], "radius": float(radii[k]),
            "planned": positions[k] if extra else origin[k],
            "overlap": bool(fixed[k]) if not extra else False,
            "angle": float(rng.uniform(0, 360)), "flip": bool(rng.random() < 0.5),
            "sprite": sprite_of(cut, 2 * float(radii[k])),
        })  # fmt: skip
    # the order the rings are drawn: from the topmost, always to the nearest one not yet ringed
    left = list(rings)
    order = [min(left, key=lambda k: (pos[k][1], pos[k][0]))]
    left.remove(order[0])
    while left:
        last = pos[order[-1]]
        order.append(min(left, key=lambda k: float(np.hypot(*(pos[k] - last)))))
        left.remove(order[-1])
    return {"task": task, "polygons": polygons, "signed": signed, "objects": objects,
            "ring_order": order, "dots": count, "extras_wanted": wanted, "pool": len(pool),
            "dart_tries": tries}  # fmt: skip


def audit(lay: dict) -> dict:
    """What the layout did to the abstract: displacement, gaps, straddlers, ring intrusions."""
    objects = lay["objects"]
    centres = np.array([o["centre"] for o in objects])
    radii = np.array([o["radius"] for o in objects])
    from scipy.spatial import cKDTree

    pairs = cKDTree(centres).query_pairs(float(radii.max()) * 2 + 8.0)
    gaps = [float(np.hypot(*(centres[i] - centres[j])) - radii[i] - radii[j]) for i, j in pairs]
    moved = [float(np.hypot(*(o["centre"] - o["planned"]))) for o in objects if not o["extra"]]
    straddle, intrusions = [], []
    rings = lay["ring_order"]
    for o in objects:
        side = float(sample_at(lay["signed"], o["centre"]))
        if abs(side) < o["radius"]:
            straddle.append({"object": o["index"], "dot": o["dot"], "overlap": o["overlap"],
                             "edge_px": round(side, 1), "radius_px": round(o["radius"], 1),
                             "extra": o["extra"]})  # fmt: skip
        for i in rings:
            if i != o["index"]:
                reach = float(np.hypot(*(o["centre"] - objects[i]["centre"])))
                if reach < RING_R + RING_THICK / 2 + RING_EDGE + o["radius"]:
                    intrusions.append({"ring_on": i, "object": o["index"],
                                       "overlap": o["overlap"],
                                       "distance_px": round(reach, 1)})  # fmt: skip
    return {"objects": len(objects), "dots": lay["dots"],
            "extras": len(objects) - lay["dots"], "extras_wanted": lay["extras_wanted"],
            "min_gap_px": round(min(gaps), 2) if gaps else None,
            "moved_px_max": round(max(moved), 1), "moved_px_mean": round(float(np.mean(moved)), 1),
            "moved_over_6px": int(sum(m > 6 for m in moved)),
            "radius_min_px": round(float(radii.min()), 1),
            "radius_max_px": round(float(radii.max()), 1),
            "straddling_edge": straddle, "ring_intrusions": intrusions}  # fmt: skip


# ---- the scene
def render(item: str, lay: dict) -> tuple[np.ndarray, dict]:
    """The pasted scene (no image-model edit): sunlit floor, two tinted patches, objects."""
    place = PLACES[item.split("/")[1]]
    bare = cv2.imread(str(design_dir(item) / "bare.png"))
    rng = np.random.default_rng(int(item.split("/")[1]) + 7)
    tint = tints(lay["task"])
    masks = {k: soft_mask(v) for k, v in lay["polygons"].items()}
    light = transmittance(masks["a"], masks["b"], tint)
    floor = restage.to_linear(bare) * light
    objects = lay["objects"]
    # shadows on the floor first: a tight dark rim and a short cast shadow toward the lower right
    for o in objects:
        d = 2 * o["radius"]
        ya, yb, xa, xb, _, alpha = stamp(o["sprite"], o["centre"], o["angle"], o["flip"])
        pad = int(2.0 * d) + 6
        y0, y1, x0, x1 = max(ya - pad, 0), min(yb + pad, H), max(xa - pad, 0), min(xb + pad, W)
        local = np.zeros((y1 - y0, x1 - x0), np.float32)
        local[ya - y0 : yb - y0, xa - x0 : xb - x0] = alpha
        rim = cv2.GaussianBlur(cv2.dilate(local, np.ones((3, 3), np.uint8)), (0, 0), 1.1) * 0.42
        shift = np.float32([[1, 0, SUN[0] * d], [0, 1, SUN[1] * d]])
        cast = cv2.GaussianBlur(cv2.warpAffine(local, shift, local.shape[::-1]), (0, 0),
                                max(0.09 * d, 0.9)) * 0.50  # fmt: skip
        dark = 1 - (1 - np.clip(rim, 0, 1)) * (1 - np.clip(cast, 0, 1))
        floor[y0:y1, x0:x1] *= (1 - dark)[..., None]
    for o in objects:
        ya, yb, xa, xb, bgr, alpha = stamp(o["sprite"], o["centre"], o["angle"], o["flip"])
        body = restage.to_linear(bgr) * light[ya:yb, xa:xb]  # lit by the light it lies in
        # a little shading: the sunward (upper left) side of a round body is brighter
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
        lean = ((xx - o["centre"][0]) * 0.7 + (yy - o["centre"][1]) * 0.7) / max(o["radius"], 1.0)
        body *= (1.0 - 0.10 * np.clip(lean, -1.0, 1.0))[..., None]
        floor[ya:yb, xa:xb] = floor[ya:yb, xa:xb] * (1 - alpha[..., None]) + body * alpha[..., None]
    picture = restage.to_srgb(floor).astype(np.float32)
    picture += rng.normal(0, 0.9, picture.shape).astype(np.float32)  # one grain over the whole
    return np.clip(picture, 0, 255).astype(np.uint8), {
        "tint_bgr_linear": {k: [round(float(v), 4) for v in t] for k, t in tint.items()},
        "kind": place["kind"],
    }


# ---- finding the objects again (the build's accept test and the check use the same eyes)
def darkness(frame: np.ndarray, skip: np.ndarray | None = None) -> np.ndarray:
    """Share of the local floor's light an object leaves: low where something dark lies on it.

    Linear luminance over its closing (a 33-px ellipse removes everything darker and narrower
    than that: objects, not joints or grain; the picture is mirrored 20 px at its edges first);
    ring pixels (``skip``) are left out.
    """
    lin = restage.to_linear(cv2.GaussianBlur(frame, (0, 0), 0.8))
    luminance = lin[..., 0] * 0.0722 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.2126
    padded = cv2.copyMakeBorder(luminance, 20, 20, 20, 20, cv2.BORDER_REFLECT)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (33, 33))
    background = cv2.morphologyEx(padded, cv2.MORPH_CLOSE, kernel)[20:-20, 20:-20]
    share = luminance / np.maximum(background, 1e-3)
    if skip is not None:
        share = np.where(skip, 1.0, share)
    return share


OBJECT_SHARE = 0.30  # an object leaves less than this share of the local light (shadows >0.5)
OBJECT_MIN_AREA = 40  # px of dark that is not an object before it counts as something new


def dark_mask(frame: np.ndarray, skip: np.ndarray | None = None) -> np.ndarray:
    """Pixels that are much darker than the floor round them (objects, not joints or shadows)."""
    mask = (darkness(frame, skip) < OBJECT_SHARE).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))  # thin dark lines are not objects
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)


def locate_objects(
    frame: np.ndarray, centres: np.ndarray, radii: np.ndarray, skip: np.ndarray | None = None
) -> dict:
    """Where each planned object is in a frame: dark pixels go to the nearest planned centre.

    A dark pixel belongs to the nearest planned object if it lies within 1.7 radii (+1 px) of it.
    Returns per-object pixel counts and centroids, the share of the planned disc that is dark
    (``present``: at least 20% of it) and the mask of dark pixels that belong to no object.
    """
    from scipy.spatial import cKDTree

    mask = dark_mask(frame, skip)
    ys, xs = np.nonzero(mask)
    points = np.c_[xs, ys].astype(np.float64)
    distance, owner = cKDTree(centres).query(points)
    mine = distance <= 1.7 * radii[owner] + 1.0
    count = np.bincount(owner[mine], minlength=len(centres))
    sum_x = np.bincount(owner[mine], weights=points[mine, 0], minlength=len(centres))
    sum_y = np.bincount(owner[mine], weights=points[mine, 1], minlength=len(centres))
    safe = np.maximum(count, 1)
    found = np.c_[sum_x / safe, sum_y / safe]
    found[count == 0] = np.nan
    foreign = np.zeros(mask.shape, np.uint8)
    foreign[ys[~mine], xs[~mine]] = 1
    return {"count": count, "centre": found, "present": count >= 0.2 * np.pi * radii**2,
            "foreign": foreign, "dark": mask}  # fmt: skip


SCORE_MIN = 0.45  # an object's texture correlates at least this well with the composite's own
REACH = 10  # px: how far from its place an object is looked for


def highpass(frame: np.ndarray) -> np.ndarray:
    """Grey minus its 6-px blur: texture without tone (the same object under another light)."""
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return grey - cv2.GaussianBlur(grey, (0, 0), 6.0)


def register_objects(
    frame: np.ndarray,
    reference: np.ndarray,
    centres: np.ndarray,
    radii: np.ndarray,
    skip: np.ndarray | None = None,
) -> dict:
    """How far each object of ``reference`` moved in ``frame``: (dx, dy, correlation), sub-pixel.

    Template matching of each object's tone-free texture (a disc of its radius +2 px, taken from
    the reference) in a window of ``REACH`` px about its place. A removed object, a moved one, a
    different one all give a low correlation or a shift. ``skip`` pixels (a drawn ring) are taken
    from the reference instead of the frame, so a ring beside an object does not matter.
    """
    if skip is not None:
        frame = np.where(skip[..., None], reference, frame)
    mine, theirs = highpass(reference), highpass(frame)
    shift = np.zeros((len(centres), 2))
    score = np.zeros(len(centres))
    for k, (c, r) in enumerate(zip(centres, radii)):
        half = int(np.ceil(r)) + 3
        x, y = int(round(float(c[0]))), int(round(float(c[1])))
        x0, x1, y0, y1 = (
            max(x - half, 0),
            min(x + half + 1, W),
            max(y - half, 0),
            min(y + half + 1, H),
        )
        template = mine[y0:y1, x0:x1]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        mask = (np.hypot(xx - c[0], yy - c[1]) <= r + 2.0).astype(np.float32)
        wx0, wy0 = max(x0 - REACH, 0), max(y0 - REACH, 0)
        wx1, wy1 = min(x1 + REACH, W), min(y1 + REACH, H)
        result = cv2.matchTemplate(
            theirs[wy0:wy1, wx0:wx1], template, cv2.TM_CCORR_NORMED, mask=mask
        )
        py, px = np.unravel_index(int(result.argmax()), result.shape)
        dx = dy = 0.0
        if 0 < px < result.shape[1] - 1:
            a, b, d = result[py, px - 1], result[py, px], result[py, px + 1]
            dx = 0.5 * (a - d) / (a - 2 * b + d - 1e-9)
        if 0 < py < result.shape[0] - 1:
            a, b, d = result[py - 1, px], result[py, px], result[py + 1, px]
            dy = 0.5 * (a - d) / (a - 2 * b + d - 1e-9)
        shift[k] = (wx0 + px + dx - x0, wy0 + py + dy - y0)
        score[k] = float(result.max())
    return {"shift": shift, "score": score}


def new_dark(foreign: np.ndarray, reference: np.ndarray) -> list[dict]:
    """Dark blobs in ``foreign`` that the reference has nothing like within 4 px: something new."""
    grown = cv2.dilate(reference, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    fresh = cv2.morphologyEx((foreign & (1 - grown)).astype(np.uint8), cv2.MORPH_OPEN,
                             np.ones((3, 3), np.uint8))  # fmt: skip
    count, _, stats, centroids = cv2.connectedComponentsWithStats(fresh, 8)
    return [{"x": round(float(centroids[k][0]), 1), "y": round(float(centroids[k][1]), 1),
             "area": int(stats[k, 4])}
            for k in range(1, count) if stats[k, 4] >= OBJECT_MIN_AREA]  # fmt: skip


# ---- the patches of light, read back from a picture (the build's accept test and the check)
def patch_regions(composite: dict) -> dict:
    """The planned patches of ``composite.json`` as hard boolean masks (the picture's size)."""
    out = {}
    for key in ("a", "b"):
        out[key] = soft_mask(np.array(composite["patches"][key]["polygon"]), 0.0) > 0.5
    out["ab"] = out["a"] & out["b"]
    out["a_only"] = out["a"] & ~out["b"]
    out["b_only"] = out["b"] & ~out["a"]
    out["sun"] = ~(out["a"] | out["b"])
    return out


def keep_out(composite: dict, frame_ring: np.ndarray | None = None) -> np.ndarray:
    """Pixels left out of every patch and tone measurement: the objects (grown), then the rings."""
    mask = np.zeros((H, W), np.uint8)
    for o in composite["objects"]:
        cv2.circle(mask, (int(round(o["centre"][0])), int(round(o["centre"][1]))),
                   int(np.ceil(o["radius_px"])) + 5, 1, -1)  # fmt: skip
    return (mask > 0) if frame_ring is None else (mask > 0) | frame_ring


def lab_of(frame: np.ndarray) -> np.ndarray:
    """A picture in Lab (OpenCV scale), blurred 2 px: the plain floor's drift is read here."""
    blurred = cv2.GaussianBlur(frame, (0, 0), 2.0)
    return cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB).astype(np.float32)


def tint_features(frame: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    """Per pixel, blurred ``sigma`` px: log(R/G), log(B/G), half the log luminance (linear).

    A pane's tint multiplies the channels, so it moves the two log ratios by a constant whatever
    the floor's own brightness or grain does; the luminance tells one pane from two.
    """
    lin = restage.to_linear(cv2.GaussianBlur(frame, (0, 0), sigma)) + 1e-3
    blue, green, red = lin[..., 0], lin[..., 1], lin[..., 2]
    luminance = 0.0722 * blue + 0.7152 * green + 0.2126 * red
    return np.stack([np.log(red / green), np.log(blue / green), 0.5 * np.log(luminance)],
                    axis=-1).astype(np.float32)  # fmt: skip


def class_centres(frame: np.ndarray, regions: dict, skip: np.ndarray) -> dict:
    """A Gaussian per kind of floor (plain sun, pane A, pane B, both), learnt far from any edge."""
    features = tint_features(frame)
    mean, inverse, logdet = [], [], []
    for name in ("sun", "a_only", "b_only", "ab"):
        core = cv2.erode(regions[name].astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
        samples = features[core & ~skip]
        covariance = np.cov(samples.T) + np.eye(3) * 1e-3
        mean.append(samples.mean(axis=0))
        inverse.append(np.linalg.inv(covariance))
        logdet.append(float(np.log(np.linalg.det(covariance))))
    return {"mean": mean, "inverse": inverse, "logdet": logdet}


def patch_labels(frame: np.ndarray, model: dict) -> np.ndarray:
    """Each pixel's most likely kind of floor (0 sun, 1 A only, 2 B only, 3 both), 7-px median."""
    features = tint_features(frame)
    cost = np.stack([
        np.einsum("hwi,ij,hwj->hw", features - m, inv, features - m) + ld
        for m, inv, ld in zip(model["mean"], model["inverse"], model["logdet"])
    ], axis=-1)  # fmt: skip
    return cv2.medianBlur(cost.argmin(-1).astype(np.uint8), 7)  # speckle at an edge is no change


def patch_iou(labels: np.ndarray, reference: np.ndarray, skip: np.ndarray) -> dict:
    """IoU of pane A's patch, pane B's and their overlap between two label maps (minus ``skip``)."""
    keep = ~skip
    out = {}
    for name, members in (("a", (1, 3)), ("b", (2, 3)), ("ab", (3,))):
        mine = np.isin(labels, members) & keep
        theirs = np.isin(reference, members) & keep
        union = (mine | theirs).sum()
        out[name] = float((mine & theirs).sum() / union) if union else 1.0
    return out


def aligned(own: np.ndarray, edit: np.ndarray, composite: dict) -> tuple[np.ndarray, dict]:
    """``edit`` moved (a similarity fitted to the objects both pictures show) back onto ``own``.

    The image model returns the picture a pixel or two off (resampled, re-cropped); the objects
    themselves are the fiducials, so the whole edit is moved by the transform that carries the
    centroid of each object in the edit onto the same object in the pasted scene.
    """
    centres = np.array([o["centre"] for o in composite["objects"]])
    radii = np.array([o["radius_px"] for o in composite["objects"]])
    here = locate_objects(own, centres, radii)
    there = locate_objects(edit, centres, radii)
    both = here["present"] & there["present"]
    if both.sum() < 12:
        return edit, {"fitted": False, "pairs": int(both.sum())}
    matrix, inliers = cv2.estimateAffinePartial2D(
        there["centre"][both].astype(np.float32), here["centre"][both].astype(np.float32),
        method=cv2.RANSAC, ransacReprojThreshold=2.0,
    )  # fmt: skip
    if matrix is None:
        return edit, {"fitted": False, "pairs": int(both.sum())}
    moved = cv2.warpAffine(edit, matrix, (W, H), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    return moved, {"fitted": True, "pairs": int(both.sum()), "inliers": int(inliers.sum()),
                   "scale": round(float(np.hypot(matrix[0, 0], matrix[1, 0])), 4),
                   "rotation_deg": round(
                       float(np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0]))), 3),
                   "shift_px": [round(float(v), 2) for v in matrix[:, 2]]}  # fmt: skip


def accepted_edit(own: np.ndarray, edit: np.ndarray, composite: dict) -> dict:
    """Did the image-model edit keep every object in place and both patches in shape?

    The edit is first moved onto the pasted scene by the objects (``aligned``). Accepted only if
    (1) the fit is a plain shift (scale within 3%, shift within 8 px), (2) every object has dark
    pixels at its place and its centroid is within ``PLACE_ACCEPT`` px of where the pasted scene
    has it, on the same side of the overlap's edge, (3) no two objects touch (measured centres and
    radii), (4) no new dark blob of 40 px or more appears (the dark area an object keeps is
    reported, not judged: a change of light changes it), (5) pane A's patch and pane B's keep IoU
    ``IOU_PANE`` with the pasted scene's (``IOU_BOTH`` for the overlap), read the same way (tint
    classes in Lab), and (6) the plain floor's colour has drifted at most 10 (Lab).
    """
    from scipy.spatial import cKDTree

    centres = np.array([o["centre"] for o in composite["objects"]])
    radii = np.array([o["radius_px"] for o in composite["objects"]])
    moved, fit = aligned(own, edit, composite)
    here = locate_objects(own, centres, radii)
    there = locate_objects(moved, centres, radii)
    error = np.hypot(*(there["centre"] - here["centre"]).T)
    missing = ~there["present"]
    off = ~missing & (error > PLACE_ACCEPT)
    ratio = there["count"] / np.maximum(here["count"], 1)
    fresh = new_dark(there["foreign"], here["foreign"])
    regions = patch_regions(composite)
    skip = keep_out(composite)
    base = class_centres(own, regions, skip)
    iou = patch_iou(patch_labels(moved, base), patch_labels(own, base), skip)
    drift_map = np.sqrt(((lab_of(own) - lab_of(moved)) ** 2).sum(2))
    drift = float(drift_map[regions["sun"] & ~skip].mean())
    measured = np.where(np.isnan(there["centre"]), centres, there["centre"])
    flipped = 0
    for k, o in enumerate(composite["objects"]):
        x = int(np.clip(round(float(measured[k][0])), 0, W - 1))
        y = int(np.clip(round(float(measured[k][1])), 0, H - 1))
        flipped += int(bool(regions["ab"][y, x]) != bool(o["in_overlap"]))
    pairs = cKDTree(measured).query_pairs(float(radii.max()) * 2 + 2.0)
    touching = sum(1 for i, j in pairs
                   if float(np.hypot(*(measured[i] - measured[j]))) - radii[i] - radii[j]
                   < 0.5)  # fmt: skip
    plain = fit["fitted"] and abs(fit["scale"] - 1) <= 0.03 and np.hypot(*fit["shift_px"]) <= 8
    ok = (plain and not missing.any() and not off.any() and not fresh and flipped == 0
          and touching == 0 and min(iou["a"], iou["b"]) >= IOU_PANE and iou["ab"] >= IOU_BOTH
          and drift <= 10.0)  # fmt: skip
    return {"accepted": bool(ok), "fit": fit, "objects": len(centres),
            "missing": int(missing.sum()), "off_place": int(off.sum()),
            "side_of_overlap_changed": flipped, "touching_pairs": int(touching),
            "dark_area_changed_over_40pct": int((~missing & (np.abs(ratio - 1.0) > 0.4)).sum()),
            "new_dark_blobs": len(fresh),
            "place_error_px_median": round(float(np.nanmedian(error)), 2),
            "place_error_px_max": round(float(np.nanmax(error)), 2),
            "patch_iou": {k: round(v, 4) for k, v in iou.items()},
            "floor_drift_lab": round(drift, 2),
            "measured_centres": [[round(float(x), 2), round(float(y), 2)]
                                 for x, y in measured]}  # fmt: skip


def build_scene(item: str, lay: dict, composite: dict, force_own: bool = False) -> dict:
    """``design/scene_own.png`` (pasted) and ``design/scene.png``: the settled one if accepted."""
    folder = design_dir(item)
    own, info = render(item, lay)
    cv2.imwrite(str(folder / "scene_own.png"), own)
    report: dict = {"item": item, "settled": []}
    chosen, accepted = own, None
    for name in () if force_own else SETTLED:
        if not (folder / name).exists():
            continue
        tried = cv2.imread(str(folder / name))
        row = dict(accepted_edit(own, tried, composite), file=name)
        measured = row.pop("measured_centres")
        report["settled"].append(row)
        if row["accepted"]:
            chosen, accepted = aligned(own, tried, composite)[0], dict(row, measured=measured)
            break
    report["scene"] = "settled" if accepted else "own"
    cv2.imwrite(str(folder / "scene.png"), chosen)
    return {"report": report, "info": info, "image": chosen, "accepted": accepted}


# ---- the rings
def ring_plan(count: int) -> list[dict]:
    """When each ring is drawn: from 1.0 s, 0.5 s apart, 0.4 s each, all done by 3.5 s."""
    gap = RING_GAP_S
    if count > 1:
        gap = min(RING_GAP_S, (RING_END_S - RING_DRAW_S - RING_START_S) / (count - 1))
    plan = []
    for k in range(count):
        start = RING_START_S + k * gap
        plan.append({"start_s": round(start, 3), "end_s": round(start + RING_DRAW_S, 3),
                     "start_frame": int(round(start * FPS)),
                     "end_frame": int(round((start + RING_DRAW_S) * FPS))})  # fmt: skip
    return plan


def ring_geometry() -> dict:
    """The ring's look, as written into ``composite.json``."""
    return {"radius_px": RING_R, "thickness_px": RING_THICK, "edge_px": RING_EDGE,
            "colour_bgr": list(RING_RED), "draw_s": RING_DRAW_S, "gap_s": RING_GAP_S,
            "start_angle_deg": -90.0, "direction": "clockwise", "fps": FPS}  # fmt: skip


def stroke(progress: float, scale: int = RING_SS) -> np.ndarray | None:
    """The ring after ``progress`` (0-1) of one turn from the top: premultiplied BGRA patch.

    Drop shadow, white edge, red body; a round cap at the stroke's end. None before it starts.
    """
    if progress <= 0:
        return None
    half = int(RING_R + RING_THICK + 8)
    size = (2 * half + 1) * scale
    middle = (half * scale + scale // 2, half * scale + scale // 2)
    axes = (int(round(RING_R * scale)), int(round(RING_R * scale)))
    sweep = 360.0 * min(progress, 1.0)

    def arc(thickness: float, colour: float, plane: np.ndarray) -> None:
        cv2.ellipse(plane, middle, axes, 0, -90, -90 + sweep, colour, int(round(thickness * scale)),
                    cv2.LINE_AA)  # fmt: skip
        end = np.radians(-90 + sweep)
        tip = (int(round(middle[0] + axes[0] * np.cos(end))),
               int(round(middle[1] + axes[1] * np.sin(end))))  # fmt: skip
        cv2.circle(plane, tip, int(round(thickness * scale / 2)), colour, -1, cv2.LINE_AA)
        top = (middle[0], middle[1] - axes[1])
        cv2.circle(plane, top, int(round(thickness * scale / 2)), colour, -1, cv2.LINE_AA)

    shade = np.zeros((size, size), np.float32)
    arc(RING_THICK + 2 * RING_EDGE, 1.0, shade)
    shade = cv2.GaussianBlur(np.roll(shade, (int(1.2 * scale), int(1.0 * scale)), (0, 1)),
                             (0, 0), 1.2 * scale) * 0.30  # fmt: skip
    white = np.zeros((size, size), np.float32)
    arc(RING_THICK + 2 * RING_EDGE, 1.0, white)
    red = np.zeros((size, size), np.float32)
    arc(RING_THICK, 1.0, red)
    small = (2 * half + 1, 2 * half + 1)
    shade, white, red = (
        cv2.resize(v, small, interpolation=cv2.INTER_AREA) for v in (shade, white, red)
    )
    out = np.zeros((*small, 4), np.float32)  # premultiplied: the shadow is black
    out[..., 3] = shade
    for colour, alpha in (((255, 255, 255), white), (RING_RED, red)):  # white edge, red over it
        out[..., :3] = (
            out[..., :3] * (1 - alpha[..., None]) + np.array(colour, np.float32) * alpha[..., None]
        )
        out[..., 3] = out[..., 3] * (1 - alpha) + alpha
    return out


def ring_progress(frame: int, start_frame_s: float) -> float:
    """Share of the turn drawn at video frame ``frame`` (eased, 0.4 s from ``start_frame_s``)."""
    u = (frame / FPS - start_frame_s) / RING_DRAW_S
    return float(restage.ease(u)) if u > 0 else 0.0


def draw_ring(frame: np.ndarray, centre: tuple[float, float], progress: float) -> np.ndarray:
    """``frame`` with the ring at ``progress`` drawn round ``centre`` (sub-pixel placed)."""
    layer = stroke(round(progress, 4))
    if layer is None:
        return frame
    half = (layer.shape[0] - 1) // 2
    cx, cy = centre
    matrix = np.float32([[1, 0, cx - np.floor(cx)], [0, 1, cy - np.floor(cy)]])
    shifted = cv2.warpAffine(layer, matrix, (layer.shape[1], layer.shape[0]),
                             flags=cv2.INTER_LINEAR)  # fmt: skip
    x0, y0 = int(np.floor(cx)) - half, int(np.floor(cy)) - half
    out = frame.copy()
    ys = slice(max(y0, 0), min(y0 + layer.shape[0], H))
    xs = slice(max(x0, 0), min(x0 + layer.shape[1], W))
    sub = shifted[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0]
    base = out[ys, xs].astype(np.float32)
    out[ys, xs] = np.clip(base * (1 - sub[..., 3:4]) + sub[..., :3], 0, 255).astype(np.uint8)
    return out


def ringed(frames: list[np.ndarray], composite: dict) -> list[np.ndarray]:
    """Every frame with the planned rings drawn on it (each from its own start)."""
    out = []
    for k, frame in enumerate(frames):
        for ring in composite["rings"]:
            frame = draw_ring(frame, tuple(ring["centre"]), ring_progress(k, ring["start_s"]))
        out.append(frame)
    return out


# ---- the clip
def polygon_list(polygon: np.ndarray) -> list[list[float]]:
    """A polygon (picture px) simplified a little, as a JSON list."""
    simple = cv2.approxPolyDP(polygon.astype(np.float32).reshape(-1, 1, 2), 0.15, True)
    return [[round(float(x), 2), round(float(y), 2)] for x, y in simple[:, 0, :]]


PROMPT = (
    "Make Video1 look like real camera footage, the camera locked off, looking straight down at "
    "the {floor_short} floor of a glass-roofed building. Image1 is the first frame: sunlight "
    "falls through two coloured panes "
    "of glass in the roof and lies on the floor as two coloured patches of light that overlap, "
    "and many {kind} lie scattered on the floor. Nothing moves and nothing changes: the same "
    "{kind} lie exactly where Image1 has them, at their size, shape and colour, and the two "
    "patches of light keep exactly their shape, colour and place; only the faintest natural "
    "life shows (camera grain, sunlight wavering imperceptibly). Nothing is added to the "
    "picture." + restage.LOCK
)


def composite_of(item: str, lay: dict, audit_info: dict) -> dict:
    """The record of a sample's layout (everything the build and the check need), JSON-ready."""
    task = lay["task"]
    objects = []
    order = {k: n for n, k in enumerate(lay["ring_order"])}
    for o in lay["objects"]:
        side = float(sample_at(lay["signed"], o["centre"]))
        objects.append({
            "index": o["index"], "dot": o["dot"], "extra": o["extra"],
            "centre": [round(float(o["centre"][0]), 2), round(float(o["centre"][1]), 2)],
            "planned": [round(float(o["planned"][0]), 2), round(float(o["planned"][1]), 2)],
            "moved_px": round(float(np.hypot(*(o["centre"] - o["planned"]))), 2),
            "radius_px": round(o["radius"], 2), "in_overlap": o["overlap"],
            "edge_px": round(side, 2), "ring": order.get(o["index"]),
        })  # fmt: skip
    plan = ring_plan(len(lay["ring_order"]))
    rings = []
    for n, k in enumerate(lay["ring_order"]):
        rings.append({"object": k, "dot": lay["objects"][k]["dot"],
                      "centre": objects[k]["centre"], **plan[n]})  # fmt: skip
    tint = tints(task)
    white = restage.to_linear(np.array(task["canvas_rgb"][::-1], np.float32))
    both = restage.to_srgb(white * tint["a"] * tint["b"])[::-1]  # RGB of the product on white
    return {
        "item": item, "family": FAMILY, "sample": item.split("/")[1],
        "place": {k: v for k, v in PLACES[item.split("/")[1]].items()},
        "scale": SCALE, "left": round(LEFT, 2), "top": round(TOP, 2),
        "abstract": {
            "dots": len(task["dots"]), "overlap_dots": task["overlap_dots"],
            "ringed_in_final_frame": task["ringed_dots"], "verified": task["verified"],
            "shapes": task["shapes"], "a_rgb": task["a_rgb"], "b_rgb": task["b_rgb"],
            "overlap_rgb": task["overlap_rgb"],
            "product_of_tints_on_white_rgb": [int(v) for v in both],
            "merged_blobs_split": len(task["merged_blobs"]),
            "ring_centres_abstract": task["rings"],
        },
        "patches": {k: {"polygon": polygon_list(v)} for k, v in lay["polygons"].items()},
        "tint_bgr_linear": {k: [round(float(x), 4) for x in v] for k, v in tint.items()},
        "objects": objects, "ring_order": lay["ring_order"], "rings": rings,
        "ring": ring_geometry(), "layout": audit_info,
        "dart_tries": lay["dart_tries"], "sprites_in_pool": lay["pool"],
        "frames": SECONDS * FPS, "fps": FPS, "seconds": SECONDS,
    }  # fmt: skip


def build(item: str, force_own: bool = False) -> dict:
    """The scene, the ring-free 5 s clip (``design/composite.mp4``), ``composite.json``."""
    folder = design_dir(item)
    lay = layout(item)
    info = audit(lay)
    record = composite_of(item, lay, info)
    made = build_scene(item, lay, record, force_own)
    scene = made["image"]
    if made["accepted"]:  # the objects are where the settled picture has them: ring those places
        for o, centre in zip(lay["objects"], made["accepted"]["measured"]):
            o["centre"] = np.array(centre)
        info = audit(lay)
        record = composite_of(item, lay, info)
    rng = np.random.default_rng(int(item.split("/")[1]) + 99)
    frames = []
    for _ in range(SECONDS * FPS):  # a locked-off camera: the same scene, a trace of sensor grain
        grain = rng.normal(0, 0.6, scene.shape).astype(np.float32)
        frames.append(np.clip(scene.astype(np.float32) + grain, 0, 255).astype(np.uint8))
    place = PLACES[item.split("/")[1]]
    spec = {
        "prompt": PROMPT.format(floor_short=place["floor_short"], kind=place["kind"]),
        "references": ["first.png"],
        "duration_s": SECONDS,
    }
    restage.write_design(item, frames, spec)
    record.update(
        scene=made["report"]["scene"],
        centres_from="settled picture (measured)" if made["accepted"] else "layout (exact)",
        image_edit={
            "accepted": made["report"]["scene"] == "settled",
            "tries": made["report"]["settled"],
        },
        scene_info=made["info"],
        objects_total=len(record["objects"]),
        rings_expected=len(record["rings"]),
    )
    (folder / "composite.json").write_text(json.dumps(record, indent=1))
    (folder / "scene.json").write_text(json.dumps({"report": made["report"]}, indent=1))
    return record


def ring_video(item: str, name: str) -> Path:
    """``draws/<name>.ring.mp4``: ``draws/<name>.mp4`` (``still``: the composite) + rings."""
    folder = restage.item_dir(item)
    record = json.loads((folder / "design" / "composite.json").read_text())
    source = (folder / "design" / "composite.mp4" if name == "still"
              else folder / "draws" / f"{name}.mp4")  # fmt: skip
    frames = restage.read_frames(source)
    count = SECONDS * FPS
    frames = (frames + [frames[-1]] * count)[:count]
    target = folder / "draws" / f"{name}.ring.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    restage.prepare.write_video(ringed(frames, record), target, FPS)
    return target


def main() -> None:
    """read; jobs STAGE FILE; build [--own] [ITEM ...]; ring NAME [ITEM ...]."""
    args = sys.argv[1:]
    if args[:1] == ["jobs"]:
        jobs(args[1], Path(args[2]))
    elif args[:1] == ["read"]:
        for item in args[1:] or items():
            task = read(item)
            task.pop("masks")
            print(
                item,
                "dots",
                len(task["dots"]),
                "overlap",
                task["overlap_dots"],
                "rings",
                task["ringed_dots"],
                "shapes",
                task["shapes"],
                "agree",
                task["hull_agreement"],
                "merged",
                [(m["blob_centre"], m["dots"]) for m in task["merged_blobs"]],
                "VERIFIED" if task["verified"] else f"PROBLEMS {task['problems']}",
            )
            edge = sorted((abs(r["edge_px"]), r["index"], r["overlap"]) for r in task["dots"])[:5]
            print("   nearest to the overlap edge (abstract px, dot, overlap):", edge)
    elif args[:1] == ["ring"]:
        for item in args[2:] or items():
            print(item, ring_video(item, args[1]))
    else:
        names = [a for a in args if not a.startswith("-") and a != "build"] or items()
        for item in names:
            record = build(item, "--own" in args)
            info = record["layout"]
            print(
                item,
                record["place"]["kind"],
                "objects",
                record["objects_total"],
                "rings",
                record["rings_expected"],
                "scene",
                record["scene"],
                "moved_max",
                info["moved_px_max"],
                "straddle",
                len(info["straddling_edge"]),
                "ring_intrusions",
                len(info["ring_intrusions"]),
            )


if __name__ == "__main__":
    main()
