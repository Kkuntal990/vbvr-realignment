"""G-222 re-staged: real pumpkins seen from above, a drawn ring on the point where two touch.

Abstract task ("mark the tangent point"): two or three coloured circles, exactly two of them
touch at one point, and a small ring is drawn round that point. Owner's staging (2026-10-13): two
pumpkins touching, the touching point circled digitally, every pumpkin looking very real, in a
store, farm or garden. Here:

* each abstract circle becomes one real pumpkin (a different variety, loosely the circle's colour)
  photographed alone from directly above on a pure blue ground and cut out; the picture is 1280x720
  and the abstract square is mapped into its middle at ``SCALE`` (the largest pumpkin is about
  300 px across), keeping the layout and the relative sizes;
* the two that touch really touch: the second is slid along the line between the two abstract
  centres until the two outlines meet (``OVERLAP`` px of overlap) and the contact point is read
  from the two cut-outs, never from the abstract's coordinates. A third pumpkin keeps a clear gap
  (``CLEAR`` px) from both, so it is moved off its abstract place when the abstract has it nearly
  touching;
* the setting is a different real place per sample, photographed straight down with nothing in the
  middle; the pumpkins get a contact shadow, a soft cast shadow and a little straw, leaf or vine
  over their feet; then ONE image-model edit settles the whole scene into one photograph, accepted
  only if every pumpkin kept its place (else the pasted scene stays);
* the clip is 5 s at 24 fps: the still scene, then (``ring`` subcommand) a thin red ring with a
  white edge is drawn once round the contact point over 0.7 s from 1.2 s on. ``build`` writes the
  clip WITHOUT the ring: it is the Omni source (a locked-off camera, a breeze in the straw), and
  the ring is drawn on the polished video afterwards so it is exact by construction.

Run from the worktree root (items are ``G-222/00000``; none given: all five):

    export PYTHONPATH=src
    B=scripts/omni_photoreal/restage/g222_pumpkins.py
    .venv/bin/python $B jobs assets A.json         # pumpkin photographs and debris sheets
    .venv/bin/python $B jobs places P.json         # the five bare places
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs A.json
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs P.json
    .venv/bin/python $B build --scene              # pasted scenes (scene_own.png)
    .venv/bin/python $B jobs settle T.json         # the image-model edit of each pasted scene
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs T.json
    .venv/bin/python $B build                      # scene.png, composite, composite.json
    .venv/bin/python -m think_gen.omni_photoreal.restage polish --items G-222/00000 --draws 1
    .venv/bin/python $B ring draw1                 # draws/draw1.ring.mp4 (or: ring still)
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
    / "G-222_mark_tangent_point_of_circles_data-generator"
)
FAMILY = "G-222"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
W, H = restage.SIZE
FPS = restage.FPS
SECONDS = 5

SCALE = 0.64  # abstract px -> picture px: the 1024 square becomes a 655 px square at the middle
LEFT = (W - 1024 * SCALE) / 2
TOP = (H - 1024 * SCALE) / 2
OVERLAP = 1.5  # px the two touching outlines overlap (1 to 2)
CLEAR = 30.0  # px the third pumpkin keeps from both others (at least 25)
CLEAR_MIN = 25.0

# The ring: a thin red stroke with a fine white edge, a faint drop shadow, drawn once round.
RING_R, RING_THICK, RING_EDGE = 26.0, 4.0, 1.6  # px
RING_START_S, RING_DRAW_S = 1.2, 0.7
RING_RED = (38, 38, 226)  # BGR
RING_SS = 4  # supersampling of the stroke

# Place photographs: (key, wanted look). One real place per sample, photographed straight down.
PLACES = {
    "market": "the top of a farmers' market stall table: wide weathered grey-brown wooden planks "
    "running left to right with visible grain, a few nail heads and narrow gaps between the "
    "planks; at the far right edge of the picture only, a small hand-lettered cardboard price "
    "card lying flat on the planks",
    "patch": "the ground of a pumpkin patch in autumn: dark brown tilled soil with dry clods and "
    "scattered dry bits of vine; green pumpkin vines with big lobed leaves creep in from the far "
    "left and far right edges, while the middle third is mostly bare soil with only a few thin "
    "tendrils",
    "straw": "the floor of a farm stand: a thick even layer of loose golden straw covering the "
    "whole floor with the grain of the straw lying in every direction; at the far left and far "
    "right edges the pale wooden slats of the stand's base show",
    "lawn": "a garden lawn in autumn: short green grass with a lot of fallen brown, orange and "
    "yellow leaves scattered on it, more of them near the left and right edges than in the "
    "middle",
    "crate": "the slatted bottom of a big shallow wooden farm crate: four wide pale unfinished "
    "wooden slats running left to right with narrow dark gaps, a few wisps of straw lying in the "
    "gaps; the crate's inner side walls show only at the far left and far right edges",
}
PLACE_OF = {
    "G-222/00000": "market",
    "G-222/00001": "patch",
    "G-222/00002": "straw",
    "G-222/00003": "lawn",
    "G-222/00004": "crate",
}
# What lies over a pumpkin's feet in each place (a sheet of loose pieces, cut out and pasted).
DEBRIS_OF = {"market": "straw", "patch": "vine", "straw": "straw", "lawn": "leaf", "crate": "straw"}
PLACE_PROMPT = (
    "A real photograph looking STRAIGHT DOWN (a perfect top view, the camera pointing exactly at "
    "the ground, no horizon, no perspective) at {place}. Wide 16:9 picture. The whole middle of "
    "the picture, from its top edge to its bottom edge and from 20 percent to 80 percent of its "
    "width, is one open, empty stretch of the surface with nothing lying on it: no pumpkins, no "
    "produce, no objects, no people, no hands. Soft diffuse daylight, no hard shadows. Sharp, "
    "natural colour, high resolution. No text except the hand-lettering on a price card if one is "
    "mentioned."
)

# Pumpkin varieties (a loose match to a circle's colour) and how each is described to the camera.
VARIETY = {
    "golden": "a golden-yellow round pumpkin (a yellow winter-squash variety) with shallow ribs, "
    "slightly dusty skin and a thick green-brown stalk",
    "creamy": "a pale cream-yellow round squash with fine green stripes along its ribs (a "
    "Sweet Dumpling type) and a short corky stalk",
    "galeux": "a pink-salmon Galeux d'Eysines pumpkin with deep ribs and the warty peanut-like "
    "growths this variety has, and a thick curved stalk",
    "kabocha": "a deep green kabocha squash with pale green speckled stripes along its shallow "
    "ribs and a short grey-brown corky stalk",
    "jarrahdale": "a grey-blue Jarrahdale pumpkin with deep even ribs, matte pale blue-grey "
    "skin and a short stalk",
    "field": "a classic orange field pumpkin (Howden type) with shallow ribs, a few small "
    "blemishes and a thick green-brown stalk",
    "queensland": "a big round blue-grey Queensland Blue pumpkin with fine shallow ribs, matte "
    "skin and a short stalk",
    "knuckle": "an orange warty knucklehead pumpkin with a few warty growths and a thick stalk",
}
# Per sample: the pumpkin of each abstract circle (circles ordered by their centre's x, then y),
# and optional variants of a photograph ("b" etc.) to re-shoot when one is not straight down.
PUMPKINS = {
    "G-222/00000": ["golden", "kabocha"],
    "G-222/00001": ["creamy", "golden", "galeux"],
    "G-222/00002": ["jarrahdale", "field"],
    "G-222/00003": ["jarrahdale", "galeux"],
    "G-222/00004": ["jarrahdale", "kabocha", "queensland"],
}
PUMPKIN_PROMPT = (
    "A real product photograph looking STRAIGHT DOWN from directly above (a perfect top view, the "
    "camera pointing exactly at the ground) at ONE whole {pumpkin}. It sits on its base, so you "
    "look down onto its top: the stalk stands up in the middle and the ribs run out from the "
    "stalk to the round edge. The whole pumpkin, with a wide margin all round it, is inside the "
    "picture: nothing cropped. It sits alone in the centre on a perfectly flat, uniform, bright "
    "pure blue (#0000FF) background with soft even daylight and no cast shadow on the "
    "background; the background has no texture. Photographic detail, real skin texture. No "
    "other objects, no text."
)
DEBRIS = {
    "straw": "fourteen loose small bunches of golden straw (each a few straws, about the length "
    "of a hand, some bent), laid apart with space between them, none touching",
    "leaf": "fourteen fallen autumn leaves (oak, maple, beech and birch) in different browns, "
    "oranges, yellows and reds, each lying flat and apart, none touching",
    "vine": "ten short pieces of pumpkin vine, each a curling green stem with one or two big "
    "lobed hairy leaves and a tendril, laid apart, none touching",
}
DEBRIS_PROMPT = (
    "A product photograph looking straight down from directly above at {what}. Wide 16:9 "
    "picture. They lie on a perfectly flat, uniform, bright pure blue (#0000FF) background with "
    "flat even light and no shadows; nothing is blue. Nothing else in the picture, no text."
)
SETTLE_PROMPT = (
    "Make this one real photograph taken straight down at a farm: settle each pumpkin into its "
    "surroundings with natural contact shadows and a few stalks of straw or leaves against it; "
    "keep every pumpkin exactly where it is, at its size, shape and colour; the two pumpkins "
    "that touch still touch at the same point; add no pumpkin and remove none. Keep the ground, "
    "the place and its scenery as they are (the same surface and colours). Nothing lies over the "
    "top of any pumpkin, and nothing lies over or hides the point where the two pumpkins touch: "
    "that point and the ground right around it stay clear and in plain view."
)
SETTLED = ("scene_settled.png", "scene_settled2.png", "scene_settled3.png")
PROMPT = (
    "Make Video1 look like real camera footage, the camera locked off, looking straight down at "
    "the pumpkins in Image1 on {place}. Image1 is the first frame. The pumpkins never move and "
    "never change: the same {count} pumpkins, at exactly their size, shape and colour, in the "
    "places Image1 has them, touching where they touch; only a light breeze stirs the "
    "{loose} and the daylight wavers very slightly. Nothing is added to the picture." + restage.LOCK
)
# The second wording (``build --breeze``, draw 3): draws 1 and 2 of the first wording came back
# almost still, so this one asks for the loose things to be seen moving.
PROMPT_BREEZE = (
    "Make Video1 look like real camera footage, the camera locked off, looking straight down at "
    "the pumpkins in Image1 on {place}. Image1 is the first frame. The pumpkins never move and "
    "never change: the same {count} pumpkins, at exactly their size, shape and colour, in the "
    "places Image1 has them, touching where they touch. A gentle breeze is blowing: the {loose} "
    "visibly sway and flutter a little all through the clip, and the daylight shifts slightly as "
    "thin cloud passes; nothing else moves. Nothing is added to the picture." + restage.LOCK
)
PLACE_WORDS = {
    "market": ("the planks of a market stall", "dried bits of straw"),
    "patch": ("the soil of a pumpkin patch", "vine tendrils and leaves"),
    "straw": ("the straw floor of a farm stand", "straw"),
    "lawn": ("a garden lawn with fallen leaves", "leaves and the grass"),
    "crate": ("the slatted bottom of a wooden farm crate", "wisps of straw"),
}


def items() -> list[str]:
    """Every item of the family."""
    return [f"{FAMILY}/{sample}" for sample in SAMPLES]


def design_dir(item: str) -> Path:
    """The design folder of an item."""
    return restage.item_dir(item) / "design"


def asset(name: str) -> Path:
    """A shared asset of the run (photographs, cut-outs)."""
    return restage.RUN / "assets" / f"g222_{name}.png"


def photo_of(item: str, k: int, variant: str = "") -> Path:
    """The photograph of the ``k``-th pumpkin of a sample (variant ``b``, ``c``: a re-shoot)."""
    return asset(f"pumpkin_{item.split('/')[1]}_{k}{variant}")


# ---- reading the abstract task
def read(item: str) -> dict:
    """The circles of one abstract sample (centre, radius, colour; which two touch, where).

    Found from ``first_frame.png`` by connected components of non-background pixels, each peeled
    into inscribed circles by distance transform and refined by a least-squares fit to its edge;
    the marked point is the centre of the drawn ring in ``final_frame.png``. Circles are ordered
    by x, then y, which is the order of ``PUMPKINS``.
    """
    folder = BENCH / item.split("/")[1]
    first = cv2.imread(str(folder / "first_frame.png")).astype(np.float64)
    final = cv2.imread(str(folder / "final_frame.png")).astype(np.float64)
    ys, xs = np.nonzero(np.abs(first - final).sum(2) > 150)
    ring = (float(xs.mean()), float(ys.mean()))
    foreground = (np.abs(first - np.array([251.0, 253.0, 250.0])).sum(2) > 25).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(foreground, 8)
    circles = []
    for k in range(1, count):
        if stats[k, 4] < 5000:
            continue
        mask = (labels == k).astype(np.uint8)
        edge = mask - cv2.erode(mask, np.ones((3, 3), np.uint8))
        ey, ex = np.nonzero(edge)
        work = mask.copy()
        while True:
            distance = cv2.distanceTransform(work, cv2.DIST_L2, 5)
            if distance.max() < 25:
                break
            y, x = np.unravel_index(distance.argmax(), distance.shape)
            r = float(distance.max())
            near = np.abs(np.hypot(ex - x, ey - y) - r) < 6
            X, Y = ex[near].astype(float), ey[near].astype(float)
            sol = np.linalg.lstsq(np.c_[2 * X, 2 * Y, np.ones_like(X)], X**2 + Y**2, rcond=None)[0]
            cx, cy = float(sol[0]), float(sol[1])
            colour = first[int(cy) - 5 : int(cy) + 5, int(cx) - 5 : int(cx) + 5].reshape(-1, 3)
            circles.append({"cx": round(cx, 1), "cy": round(cy, 1),
                            "r": round(float(np.sqrt(sol[2] + cx**2 + cy**2)), 1),
                            "rgb": [int(v) for v in colour.mean(0)[::-1]]})  # fmt: skip
            cv2.circle(work, (int(x), int(y)), int(r) + 4, 0, -1)
    circles.sort(key=lambda c: (round(c["cx"]), c["cy"]))
    gaps = {}
    for i in range(len(circles)):
        for j in range(i + 1, len(circles)):
            a, b = circles[i], circles[j]
            gaps[(i, j)] = float(np.hypot(a["cx"] - b["cx"], a["cy"] - b["cy"]) - a["r"] - b["r"])
    touch = min(gaps, key=lambda pair: gaps[pair])
    problems = []
    if len(circles) != len(PUMPKINS[item]):
        problems.append(f"{len(circles)} circles, {len(PUMPKINS[item])} pumpkins planned")
    if abs(gaps[touch]) > 4:
        problems.append(f"the nearest pair is {gaps[touch]:.1f} px apart, not touching")
    return {"item": item, "circles": circles, "touch": list(touch), "ring_xy": ring,
            "gaps": {f"{i}-{j}": round(g, 1) for (i, j), g in gaps.items()},
            "problems": problems}  # fmt: skip


# ---- jobs
def jobs(stage: str, path: Path) -> None:
    """Write the photograph jobs of one stage: ``assets``, ``places`` or ``settle[2|3]``."""
    todo: list[dict] = []
    if stage == "assets":
        for item in items():
            for k, variety in enumerate(PUMPKINS[item]):
                prompt = PUMPKIN_PROMPT.format(pumpkin=VARIETY[variety])
                todo.append({"out": str(photo_of(item, k)), "aspect": "1:1", "prompt": prompt})
        for name, what in DEBRIS.items():
            todo.append({"out": str(asset(f"debris_{name}")), "aspect": "16:9",
                         "prompt": DEBRIS_PROMPT.format(what=what)})  # fmt: skip
    elif stage == "places":
        for item in items():
            todo.append({"out": str(design_dir(item) / "bare.png"), "size": [W, H],
                         "aspect": "16:9",
                         "prompt": PLACE_PROMPT.format(place=PLACES[PLACE_OF[item]])})  # fmt: skip
    else:  # settle, settle2, settle3: the n-th try, only for scenes no earlier try was accepted
        number = int(stage[6:] or 1)
        for item in items():
            folder = design_dir(item)
            saved = folder / "scene.json"
            if number > 1 and (
                not saved.exists() or json.loads(saved.read_text())["report"]["scene"] == "settled"
            ):
                continue
            todo.append({"out": str(folder / SETTLED[number - 1]),
                         "sources": [str(folder / "scene_own.png")], "size": [W, H],
                         "aspect": "16:9", "prompt": SETTLE_PROMPT})  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- cut-outs
def cutout_of(path: Path) -> dict:
    """A photographed pumpkin on a blue ground: its pixels and alpha, cropped (full resolution).

    The ground is what is clearly bluer than red and green, or a saturated blue hue (the dark blue
    shadow under the pumpkin too), AND connected to the picture's border; a blue-grey skin is far
    less saturated than the key, so a pumpkin's own bluish rim is never taken for ground.
    """
    image = cv2.imread(str(path))
    b, g, r = (image[..., k].astype(np.int16) for k in range(3))
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    deep = (hsv[..., 0] >= 100) & (hsv[..., 0] <= 135) & (hsv[..., 1] > 100) & (hsv[..., 2] > 20)
    ground = (((b - np.maximum(r, g) > 22) & (b > 30)) | deep).astype(np.uint8)
    _, labels = cv2.connectedComponents(ground, connectivity=4)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    solid = (~np.isin(labels, edge[edge > 0])).astype(np.uint8)  # holes inside stay solid
    solid = cv2.morphologyEx(solid, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    _, comp, stats, _ = cv2.connectedComponentsWithStats(solid, 8)
    mask = (comp == 1 + int(np.argmax(stats[1:, 4]))).astype(np.uint8)
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = max(ys.min() - 6, 0), ys.max() + 7, max(xs.min() - 6, 0), xs.max() + 7
    return {"bgr": image[y0:y1, x0:x1], "alpha": mask[y0:y1, x0:x1]}


def sprite(path: Path, diameter: float) -> dict:
    """The cut-out scaled so its area is that of a circle of ``diameter``, centred on its centroid.

    No blue ground colour survives on the rim (blue limited to red/green there); the
    sprite is square and centred on the alpha centroid, so ``restage.placed`` turns it about it.
    """
    cut = cutout_of(path)
    alpha = cut["alpha"]
    scale = 3 * diameter / (2 * np.sqrt(alpha.sum() / np.pi))
    size = (int(round(alpha.shape[1] * scale)), int(round(alpha.shape[0] * scale)))
    bgr = cv2.resize(cut["bgr"], size, interpolation=cv2.INTER_AREA)
    soft = cv2.resize(alpha.astype(np.float32), size, interpolation=cv2.INTER_AREA)
    disc = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))  # noqa: E731
    core = cv2.erode((soft > 0.5).astype(np.uint8), disc(7))
    # in a band either side of the rim (3x working size, about 2 px in the picture) the blue of
    # the ground is taken out: blue limited to the larger of red and green
    band = (cv2.dilate(core, disc(11)) > 0) & (cv2.erode(core, disc(9)) == 0)
    limit = np.maximum(bgr[..., 1], bgr[..., 2])
    bgr[..., 0] = np.where(band, np.minimum(bgr[..., 0], limit), bgr[..., 0])
    feather = cv2.GaussianBlur(core.astype(np.float32), (0, 0), 1.5)
    ys, xs = np.nonzero(core)
    cx, cy = float(xs.mean()), float(ys.mean())
    half = int(np.ceil(np.hypot(xs - cx, ys - cy).max())) + 6
    pad = np.zeros((2 * half, 2 * half), np.float32)
    pad_bgr = np.zeros((2 * half, 2 * half, 3), np.uint8)
    x0, y0 = int(round(half - cx)), int(round(half - cy))
    h, w = feather.shape
    pad[y0 : y0 + h, x0 : x0 + w] = feather[: 2 * half - y0, : 2 * half - x0]
    pad_bgr[y0 : y0 + h, x0 : x0 + w] = bgr[: 2 * half - y0, : 2 * half - x0]
    final = max(int(round(2 * half / 3)), 8)
    return {"bgr": cv2.resize(pad_bgr, (final, final), interpolation=cv2.INTER_AREA),
            "alpha": cv2.resize(pad, (final, final), interpolation=cv2.INTER_AREA),
            "diameter": float(diameter)}  # fmt: skip


def alpha_at(piece: dict, centre: np.ndarray, angle: float) -> np.ndarray:
    """Full-frame alpha of a sprite placed at ``centre``, turned ``angle`` degrees."""
    h, w = piece["alpha"].shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    matrix[:, 2] += (centre[0] - w / 2, centre[1] - h / 2)
    return cv2.warpAffine(piece["alpha"], matrix, (W, H), flags=cv2.INTER_LINEAR)


def gap_between(a: np.ndarray, b: np.ndarray) -> float:
    """Smallest distance (px) between two boolean masks (negative: how many px they overlap)."""
    if (a & b).any():
        return -float(cv2.distanceTransform((a & b).astype(np.uint8), cv2.DIST_L2, 3).max())
    far = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
    return float(far[b].min())


# ---- the layout: where each pumpkin is, which two touch, the contact point
def layout(item: str) -> dict:
    """Pumpkin sprites, angles and centres of one sample; the second touching one is slid in."""
    task = read(item)
    if task["problems"]:
        raise SystemExit(f"{item}: {task['problems']}")
    circles, (i, j) = task["circles"], task["touch"]
    rng = np.random.default_rng(int(item.split("/")[1]) + 222)
    pieces = [sprite(photo_of(item, k), 2 * c["r"] * SCALE) for k, c in enumerate(circles)]
    angles = [float(rng.uniform(0, 360)) for _ in circles]
    centres = [np.array([LEFT + c["cx"] * SCALE, TOP + c["cy"] * SCALE]) for c in circles]

    def mask(k: int) -> np.ndarray:
        return alpha_at(pieces[k], centres[k], angles[k]) > 0.5

    # slide j along the line between the two abstract centres until the outlines meet
    axis = (centres[j] - centres[i]) / np.linalg.norm(centres[j] - centres[i])
    reach = float(np.linalg.norm(centres[j] - centres[i]))
    base = centres[i].copy()
    mask_i = mask(i)
    t = reach + 20.0
    centres[j] = base + axis * t
    while (mask_i & mask(j)).any():
        t += 1.0
        centres[j] = base + axis * t
    while not (mask_i & mask(j)).any():
        t -= 0.25
        centres[j] = base + axis * t
    first_contact = t
    t -= OVERLAP
    centres[j] = base + axis * t
    # a third pumpkin keeps CLEAR px from both: pushed straight away from the nearer one
    moved = {}
    for k in range(len(circles)):
        if k in (i, j):
            continue
        start = centres[k].copy()
        for _ in range(120):
            mine = mask(k)
            gaps = {m: gap_between(mask(m), mine) for m in (i, j)}
            near = min(gaps, key=lambda m: gaps[m])
            if gaps[near] >= CLEAR:
                break
            away = centres[k] - centres[near]
            centres[k] = centres[k] + away / np.linalg.norm(away)
        moved[k] = round(float(np.linalg.norm(centres[k] - start)), 1)
    masks = [mask(k) for k in range(len(circles))]
    lens = cv2.dilate((masks[i] & masks[j]).astype(np.uint8), np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(lens)
    contact = np.array([xs.mean(), ys.mean()])
    gaps = {f"{a}-{b}": round(gap_between(masks[a], masks[b]), 1)
            for a in range(len(circles)) for b in range(a + 1, len(circles))}  # fmt: skip
    return {"task": task, "pieces": pieces, "angles": angles, "centres": centres,
            "touch": (i, j), "contact": contact, "gaps": gaps, "moved_third": moved,
            "slide_px": round(reach - first_contact, 1), "masks": masks}  # fmt: skip


# ---- the scene
def straws(canvas: np.ndarray, spot: np.ndarray, away: float, rng: np.random.Generator,
           palette: np.ndarray) -> np.ndarray:  # fmt: skip
    """A few thin straws lying against a pumpkin's rim at ``spot`` (``away``: outward angle)."""
    scale = 2
    x0, y0 = int(spot[0]) - 70, int(spot[1]) - 70
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x0 + 140, W), min(y0 + 140, H)
    local = np.zeros(((y1 - y0) * scale, (x1 - x0) * scale), np.float32)
    shade = np.zeros_like(local)
    colours = []
    for _ in range(int(rng.integers(5, 9))):
        length = rng.uniform(30, 70)
        # lying along the rim (tangent) more often than across it
        heading = away + (np.pi / 2 if rng.random() < 0.7 else 0.0) + rng.uniform(-0.7, 0.7)
        start = spot + rng.normal(0, 8, 2) + 0.15 * length * np.array([np.cos(away), np.sin(away)])
        bow = rng.uniform(-0.12, 0.12) * length
        along = np.array([np.cos(heading), np.sin(heading)])
        side = np.array([-along[1], along[0]])
        pts = [start + along * length * u + side * bow * (1 - 4 * u * u)
               for u in np.linspace(-0.5, 0.5, 9)]  # fmt: skip
        pts = (np.array(pts) - (x0, y0)) * scale
        thick = int(round(rng.uniform(1.0, 1.7) * scale))
        cv2.polylines(shade, [np.round(pts + (1.5 * scale, 2.0 * scale)).astype(np.int32)], False,
                      1.0, thick, cv2.LINE_AA)  # fmt: skip
        layer = np.zeros_like(local)
        cv2.polylines(layer, [np.round(pts).astype(np.int32)], False, 1.0, thick, cv2.LINE_AA)
        colours.append((layer, palette[int(rng.integers(len(palette)))] * rng.uniform(0.82, 1.0)))
        local = np.maximum(local, layer)
    box = (slice(y0, y1), slice(x0, x1))
    shade = cv2.resize(cv2.GaussianBlur(shade, (0, 0), 1.2), (x1 - x0, y1 - y0),
                       interpolation=cv2.INTER_AREA)  # fmt: skip
    canvas[box] *= 1 - 0.28 * shade[..., None]
    for layer, colour in colours:
        a = cv2.resize(layer, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)[..., None]
        canvas[box] = canvas[box] * (1 - a) + colour * a
    return canvas


def sprite_pool(kind: str) -> list[dict]:
    """The leaves or vine pieces of a debris sheet, cut out (``cutouts`` on blue)."""
    sheet = cv2.imread(str(asset(f"debris_{kind}")))
    return restage.cutouts(sheet, 30000, ground="blue")


def render(item: str, lay: dict) -> tuple[np.ndarray, dict]:
    """The pasted scene (no image-model edit): shadows, pumpkins, a little debris at their feet."""
    place = PLACE_OF[item]
    bare = cv2.imread(str(design_dir(item) / "bare.png")).astype(np.float32)
    rng = np.random.default_rng(int(item.split("/")[1]) + 7)
    canvas = bare.copy()
    pieces, angles, centres, masks = lay["pieces"], lay["angles"], lay["centres"], lay["masks"]
    luminance = float(cv2.cvtColor(bare.astype(np.uint8), cv2.COLOR_BGR2GRAY)[:, 300:980].mean())
    gain = float(np.clip((luminance / 125.0) ** 0.45, 0.82, 1.06))
    mean_colour = bare[:, 300:980].reshape(-1, 3).mean(0)
    # shadows first (the ground only): a tight dark rim, a soft cast shadow, a wide ambient halo
    for k, piece in enumerate(pieces):
        d = piece["diameter"]
        alpha = alpha_at(piece, centres[k], angles[k])
        rim = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((5, 5), np.uint8)), (0, 0), 2.4) * 0.62
        shift = np.float32([[1, 0, 0.045 * d], [0, 1, 0.075 * d]])
        cast = cv2.GaussianBlur(cv2.warpAffine(alpha, shift, (W, H)), (0, 0), 0.07 * d) * 0.42
        ambient = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((9, 9), np.uint8)),
                                   (0, 0), 0.16 * d) * 0.24  # fmt: skip
        dark = 1 - (1 - np.clip(rim, 0, 1)) * (1 - cast) * (1 - ambient)
        canvas *= 1 - dark[..., None] * np.array([1.0, 0.97, 0.92], np.float32)
    # the pumpkins, darker in the crease where two meet
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    near = np.hypot(xx - lay["contact"][0], yy - lay["contact"][1])
    noise = rng.normal(0, 1.4, (H, W, 3)).astype(np.float32)
    for k, piece in enumerate(pieces):
        bgr, alpha = restage.placed(piece, tuple(centres[k]), angles[k], 1.0, canvas.shape)
        tone = bgr.astype(np.float32) * gain
        tone = tone * 0.9 + 0.1 * tone.mean(axis=2, keepdims=True) * (
            mean_colour / mean_colour.mean()
        )
        if k in lay["touch"]:
            tone *= 1 - 0.30 * np.exp(-((near / 13.0) ** 2))[..., None]
        canvas = restage.over(canvas, np.clip(tone + noise, 0, 255), alpha)
    # debris over their feet: straw is drawn, leaves and vine pieces are cut out of a sheet
    kind = DEBRIS_OF[place]
    palette = np.array([(95, 160, 205), (110, 175, 220), (80, 140, 190), (120, 185, 225)], float)
    if place == "straw":
        palette = bare[:, 100:300].reshape(-1, 3)[::97]
        palette = palette[palette.mean(1) > np.percentile(palette.mean(1), 55)]
    pool = sprite_pool(kind) if kind != "straw" else []
    placed_debris = []
    for k, piece in enumerate(pieces):
        d = piece["diameter"]
        mask = masks[k]
        angles_ok = []
        for a in np.arange(0, 360, 10):
            direction = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
            r = 0.5 * d
            while (
                r < d
                and mask[
                    int(np.clip(centres[k][1] + direction[1] * r, 0, H - 1)),
                    int(np.clip(centres[k][0] + direction[0] * r, 0, W - 1)),
                ]
            ):
                r += 1.0  # fmt: skip
            spot = centres[k] + direction * r
            others = [m for m in range(len(pieces)) if m != k]
            clear = all(
                np.hypot(*(spot - centres[m])) > pieces[m]["diameter"] / 2 + 55 for m in others
            )
            if np.hypot(*(spot - lay["contact"])) > 85 and clear and 20 < spot[0] < W - 20 \
                    and 20 < spot[1] < H - 20:  # fmt: skip
                angles_ok.append((a, spot))
        count = 3 if d > 200 else 2
        picks = rng.permutation(len(angles_ok))[:count] if angles_ok else []
        for pick in picks:
            a, spot = angles_ok[int(pick)]
            if kind == "straw":
                canvas = straws(canvas, spot, np.radians(a), rng, palette)
                placed_debris.append({"kind": "straw", "at": [round(float(v), 1) for v in spot]})
                continue
            leaf = pool[int(rng.integers(len(pool)))]
            h, w = leaf["alpha"].shape
            longest = rng.uniform(80, 120) if kind == "leaf" else rng.uniform(130, 170)
            scale = longest / max(h, w)
            size = (max(int(w * scale), 2), max(int(h * scale), 2))
            small = {
                "bgr": cv2.resize(leaf["bgr"], size, interpolation=cv2.INTER_AREA),
                "alpha": cv2.resize(leaf["alpha"], size, interpolation=cv2.INTER_AREA),
            }
            outward = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
            centre = spot + outward * 0.18 * longest
            lbgr, lalpha = restage.placed(small, tuple(centre), float(rng.uniform(0, 360)), 1.0,
                                          canvas.shape)  # fmt: skip
            canvas = restage.shadow(canvas, lalpha, (2, 3), 2.0, 0.40)
            canvas = restage.over(canvas, np.clip(lbgr.astype(np.float32) * gain, 0, 255), lalpha)
            placed_debris.append({"kind": kind, "at": [round(float(v), 1) for v in centre]})
    return np.clip(canvas, 0, 255).astype(np.uint8), {
        "gain": round(gain, 3),
        "debris": placed_debris,
    }


# ---- the image-model edit: did every pumpkin keep its place?
def registered(own: np.ndarray, edit: np.ndarray, mask: np.ndarray, reach: int = 14) -> tuple:
    """How far a pumpkin of ``own`` moved in ``edit``: (dx, dy, correlation), sub-pixel.

    Template matching of the pumpkin's tone-free texture (grey minus its blur) in a window of
    ``reach`` px around it, over the pixels of ``mask`` only.
    """
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    pad = reach + 30  # the blur's reach, so crops give the same texture as whole pictures
    top, left = max(y0 - pad, 0), max(x0 - pad, 0)
    bottom, right = min(y1 + pad, H), min(x1 + pad, W)

    def texture(image: np.ndarray) -> np.ndarray:
        grey = cv2.cvtColor(image[top:bottom, left:right], cv2.COLOR_BGR2GRAY).astype(np.float32)
        return grey - cv2.GaussianBlur(grey, (0, 0), 9)

    inside = mask[y0:y1, x0:x1].astype(np.float32)
    template = texture(own)[y0 - top : y1 - top, x0 - left : x1 - left] * inside
    wy0, wx0 = max(y0 - reach, 0), max(x0 - reach, 0)
    window = texture(edit)[wy0 - top : min(y1 + reach, H) - top,
                           wx0 - left : min(x1 + reach, W) - left]  # fmt: skip
    score = cv2.matchTemplate(window, template.astype(np.float32), cv2.TM_CCORR_NORMED,
                              mask=inside)  # fmt: skip
    py, px = np.unravel_index(score.argmax(), score.shape)
    dx = dy = 0.0
    if 0 < px < score.shape[1] - 1:
        a, b, c = score[py, px - 1], score[py, px], score[py, px + 1]
        dx = 0.5 * (a - c) / (a - 2 * b + c + 1e-9)
    if 0 < py < score.shape[0] - 1:
        a, b, c = score[py - 1, px], score[py, px], score[py + 1, px]
        dy = 0.5 * (a - c) / (a - 2 * b + c + 1e-9)
    return float(wx0 + px + dx - x0), float(wy0 + py + dy - y0), float(score.max())


def tone_matched(edit: np.ndarray, own: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``edit`` with its smooth tone put back to ``own``'s, learnt where ``keep`` is set.

    The smooth tone is the ratio of the two pictures' colours blurred over 50 px, measured at an
    eighth of the size (fast) and applied at full size.
    """
    small = (W // 8, H // 8)
    sigma = 50.0 / 8

    def shrink(image: np.ndarray) -> np.ndarray:
        return cv2.resize(image.astype(np.float32), small, interpolation=cv2.INTER_AREA)

    k = shrink(keep.astype(np.float32))
    weight = cv2.GaussianBlur(k, (0, 0), sigma)[..., None]
    a = cv2.GaussianBlur(shrink(edit) * k[..., None], (0, 0), sigma)
    b = cv2.GaussianBlur(shrink(own) * k[..., None], (0, 0), sigma)
    gain = np.clip((b + 1e-3) / (a + 1e-3), 0.6, 1.6)
    gain = cv2.resize(np.where(weight > 0.02, gain, 1.0).astype(np.float32), (W, H),
                      interpolation=cv2.INTER_LINEAR)  # fmt: skip
    return np.clip(edit.astype(np.float32) * gain, 0, 255)


def smooth_lab(image: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    """A picture in Lab (OpenCV scale), blurred a little."""
    lab = cv2.cvtColor(np.clip(image, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB)
    return cv2.GaussianBlur(lab.astype(np.float32), (0, 0), sigma)


def pumpkin_overlap(lab_own: np.ndarray, lab_edit: np.ndarray, lay: dict, k: int) -> tuple:
    """Share of a pumpkin's planned outline that reads as the pumpkin, in ``own`` and in ``edit``.

    A pixel inside the outline (eroded 3 px) is the pumpkin when its colour is nearer (Mahalanobis,
    Lab) to the colours of the pumpkin's middle than to the colours of the ground in a 14-px band
    round it, both taken from the same picture. A pumpkin the edit recoloured is therefore still
    one, but one it covered with straw, soil or a leaf at the rim is not. Both numbers are
    returned: a pumpkin whose rim is speckled, or whose colours resemble the ground, scores below
    1.0 even in the pasted scene itself.
    """
    mask = lay["masks"][k].astype(np.uint8)
    others = np.zeros(mask.shape, bool)
    for q, other in enumerate(lay["masks"]):
        if q != k:
            others |= cv2.dilate(other.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    inner = cv2.erode(mask, np.ones((15, 15), np.uint8)) > 0
    ring = (cv2.dilate(mask, np.ones((41, 41), np.uint8)) > 0) & ~(
        cv2.dilate(mask, np.ones((13, 13), np.uint8)) > 0
    )
    ring &= ~others
    edge = cv2.erode(mask, np.ones((7, 7), np.uint8)) > 0

    def model(samples: np.ndarray) -> tuple:
        return samples.mean(0), np.linalg.inv(np.cov(samples.T) + np.eye(3) * 4)

    def distance(x: np.ndarray, mu: np.ndarray, inverse: np.ndarray) -> np.ndarray:
        return np.einsum("ij,jk,ik->i", x - mu, inverse, x - mu)

    scores = []
    for lab in (lab_own, lab_edit):
        pumpkin, ground, x = model(lab[inner]), model(lab[ring]), lab[edge]
        scores.append(float((distance(x, *pumpkin) < distance(x, *ground)).mean()))
    return scores[0], scores[1]


def lump_of_change(difference: np.ndarray, busy: np.ndarray) -> dict:
    """The largest round solid blob of change away from the pumpkins (a new pumpkin would be one).

    Straw, leaves and soil that the edit lays about are ragged or long; a pumpkin is a solid
    round disc: more than 3000 px, solidity above 0.9 and circularity above 0.75.
    """
    changed = (cv2.GaussianBlur(difference, (0, 0), 3) > 150) & ~busy
    contours, _ = cv2.findContours(changed.astype(np.uint8), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)  # fmt: skip
    worst = {"area": 0, "solidity": 0.0, "circularity": 0.0}
    for contour in contours:
        area = cv2.contourArea(contour)
        hull = cv2.contourArea(cv2.convexHull(contour))
        length = cv2.arcLength(contour, True)
        if area < 3000 or hull <= 0 or length <= 0:
            continue
        solidity, circularity = area / hull, 4 * np.pi * area / length**2
        if solidity > 0.9 and circularity > 0.75 and area > worst["area"]:
            worst = {"area": int(area), "solidity": round(float(solidity), 2),
                     "circularity": round(float(circularity), 2)}  # fmt: skip
    return worst


def settled_report(own: np.ndarray, edit: np.ndarray, lay: dict) -> dict:
    """Is every pumpkin of ``own`` still in its place in ``edit``, the two still touching?

    Accepted only if (1) every pumpkin still covers its planned outline: its overlap with the
    outline in the edit is at least 0.9 of the pasted scene's own (``pumpkin_overlap``), (2) its
    texture sits on its planned position within 4 px (correlation at least 0.5), (3) its mean
    colour moved at most 12 (Lab), (4) the two touching ones keep their separation along their
    axis within 3 px and the contact point (planned plus the mean of their two shifts, re-measured
    here) moves at most 6 px, (5) the third stands clear (gaps, shifted, at least 15 px), (6) the
    ground is the same place (mean Lab drift of the smooth ground colour at most 10) and (7) no
    pumpkin-sized round solid blob appears anywhere else.
    """
    masks, (i, j) = lay["masks"], lay["touch"]
    busy = np.zeros((H, W), bool)
    for mask in masks:
        busy |= cv2.dilate(mask.astype(np.uint8), np.ones((61, 61), np.uint8)) > 0
    toned = tone_matched(edit, own, ~busy)
    lab_own, lab_edit = smooth_lab(own), smooth_lab(toned)
    drift = np.sqrt(
        (
            (
                cv2.GaussianBlur(smooth_lab(own, 0.1), (0, 0), 25)
                - cv2.GaussianBlur(smooth_lab(edit, 0.1), (0, 0), 25)
            )
            ** 2
        ).sum(2)
    )
    ground = float(drift[~busy].mean())  # fmt: skip
    rows, shifts = [], []
    for k, mask in enumerate(masks):
        dx, dy, score = registered(own, toned.astype(np.uint8), mask)
        shifts.append(np.array([dx, dy]))
        inner = cv2.erode(mask.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
        colour = float(np.linalg.norm(lab_own[inner].mean(0) - lab_edit[inner].mean(0)))
        mine, theirs = pumpkin_overlap(lab_own, lab_edit, lay, k)
        rows.append({"pumpkin": k, "overlap_own": round(mine, 3), "overlap_edit": round(theirs, 3),
                     "overlap_ratio": round(theirs / max(mine, 1e-6), 3),
                     "shift_px": [round(dx, 1), round(dy, 1)], "correlation": round(score, 2),
                     "colour_move": round(colour, 1)})  # fmt: skip
    axis = lay["centres"][j] - lay["centres"][i]
    axis /= np.linalg.norm(axis)
    along = float((shifts[j] - shifts[i]) @ axis)
    contact_move = float(np.linalg.norm((shifts[i] + shifts[j]) / 2))
    clear = []
    for k in range(len(masks)):
        if k in (i, j):
            continue
        for m in (i, j):
            gap = lay["gaps"][f"{min(k, m)}-{max(k, m)}"]
            toward = lay["centres"][m] - lay["centres"][k]
            toward /= np.linalg.norm(toward)
            clear.append(round(gap + float((shifts[m] - shifts[k]) @ toward), 1))
    lump = lump_of_change(np.abs(toned - own.astype(np.float32)).sum(2), busy)
    ok = (
        all(r["overlap_ratio"] >= 0.9 and r["correlation"] >= 0.5 for r in rows)
        and all(np.hypot(*s) <= 4.0 for s in shifts)
        and all(r["colour_move"] <= 12.0 for r in rows)
        and abs(along) <= 3.0
        and contact_move <= 6.0
        and all(g >= 15.0 for g in clear)
        and ground <= 10.0
        and lump["area"] == 0
    )
    return {"accepted": bool(ok), "pumpkins": rows, "axis_shift_px": round(along, 1),
            "contact_shift_px": [round(float(v), 1) for v in (shifts[i] + shifts[j]) / 2],
            "third_gaps_px": clear, "ground_drift": round(ground, 1),
            "new_round_blob": lump}  # fmt: skip


def with_contact_kept(own: np.ndarray, edit: np.ndarray, contact: np.ndarray, shift: np.ndarray,
                      radius: float = 56.0, feather: float = 22.0) -> np.ndarray:  # fmt: skip
    """``edit`` with the ground and the two rims round the contact point put back from ``own``.

    The image model lays straw, leaves or soil over a point where two pumpkins meet: a ring drawn
    there would circle a heap. Inside ``radius`` of the (accepted) contact point the pasted scene,
    moved by the pumpkins' measured ``shift`` and in the edit's tone (the ratio of the two on a
    band outside), replaces the edit; it fades out over ``feather`` px.
    """
    matrix = np.float32([[1, 0, shift[0]], [0, 1, shift[1]]])
    moved = cv2.warpAffine(own, matrix, (W, H), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REPLICATE).astype(np.float32)  # fmt: skip
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    distance = np.hypot(xx - contact[0], yy - contact[1])
    alpha = np.clip((radius + feather - distance) / feather, 0.0, 1.0)
    band = (distance > radius + feather + 4) & (distance < radius + feather + 30)
    gain = np.clip(edit[band].mean(0) / np.maximum(moved[band].mean(0), 1.0), 0.8, 1.25)
    patch = np.clip(moved * gain, 0, 255)
    return np.clip(edit * (1 - alpha[..., None]) + patch * alpha[..., None], 0, 255).astype(
        np.uint8
    )


def build_scene(item: str, lay: dict, force_own: bool = False) -> dict:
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
        row = dict(settled_report(own, tried, lay), file=name)
        report["settled"].append(row)
        if row["accepted"]:
            shift = np.array(row["contact_shift_px"], float)
            chosen = with_contact_kept(own, tried, lay["contact"] + shift, shift)
            accepted = row
            break
    report["scene"] = "settled" if accepted else "own"
    cv2.imwrite(str(folder / "scene.png"), chosen)
    (folder / "scene.json").write_text(json.dumps({"report": report, "info": info}, indent=1))
    return {"report": report, "info": info, "image": chosen, "accepted": accepted}


# ---- the clip
def polygon_of(mask: np.ndarray) -> list[list[float]]:
    """The outline of a boolean mask as a simplified polygon (x, y)."""
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    biggest = max(contours, key=cv2.contourArea)
    return [[float(x), float(y)] for x, y in cv2.approxPolyDP(biggest, 0.8, True)[:, 0, :]]


def ring_geometry() -> dict:
    """The ring's look and timing, as written into ``composite.json``."""
    return {"radius_px": RING_R, "thickness_px": RING_THICK, "edge_px": RING_EDGE,
            "colour_bgr": list(RING_RED), "start_s": RING_START_S, "draw_s": RING_DRAW_S,
            "start_angle_deg": -90.0, "direction": "clockwise", "fps": FPS,
            "start_frame": int(round(RING_START_S * FPS)),
            "end_frame": int(round((RING_START_S + RING_DRAW_S) * FPS))}  # fmt: skip


def build(item: str, breeze: bool = False) -> dict:
    """The scene, the ring-less 5 s clip (``design/composite.mp4``), ``composite.json``."""
    folder = design_dir(item)
    lay = layout(item)
    made = build_scene(item, lay)
    place = PLACE_OF[item]
    i, j = lay["touch"]
    accepted = made["accepted"]
    shifts = [np.zeros(2) for _ in lay["masks"]]
    if accepted:
        for k, row in enumerate(accepted["pumpkins"]):
            shifts[k] = np.array(row["shift_px"], float)
    contact = lay["contact"] + (shifts[i] + shifts[j]) / 2
    pumpkins = []
    for k, c in enumerate(lay["task"]["circles"]):
        mask = lay["masks"][k]
        ys, xs = np.nonzero(mask)
        centre = lay["centres"][k] + shifts[k]
        polygon = (np.array(polygon_of(mask)) + shifts[k]).round(1).tolist()
        pumpkins.append({
            "index": k, "variety": PUMPKINS[item][k], "photo": photo_of(item, k).name,
            "abstract": c, "angle_deg": round(lay["angles"][k], 1),
            "box": [int(xs.min() + round(shifts[k][0])), int(ys.min() + round(shifts[k][1])),
                    int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)],
            "centre": [round(float(v), 1) for v in centre],
            "planned_centre": [round(float(v), 1) for v in lay["centres"][k]],
            "width_px": round(float(2 * np.sqrt(mask.sum() / np.pi)), 1),
            "touches": k in (i, j), "polygon": polygon,
        })  # fmt: skip
    frames = [made["image"]] * (SECONDS * FPS)
    words = {2: "two", 3: "three"}[len(pumpkins)]
    wording = PROMPT_BREEZE if breeze else PROMPT
    spec = {"prompt": wording.format(place=PLACE_WORDS[place][0], count=words,
                                     loose=PLACE_WORDS[place][1]),
            "references": ["first.png"], "duration_s": SECONDS}  # fmt: skip
    restage.write_design(item, frames, spec)
    third = [k for k in range(len(pumpkins)) if k not in (i, j)]
    report = {
        "item": item, "place": place, "scale": SCALE, "touch": [i, j],
        "third": third[0] if third else None,
        "contact": [round(float(v), 2) for v in contact],
        "contact_planned": [round(float(v), 2) for v in lay["contact"]],
        "abstract_ring_xy": [round(float(v), 1) for v in lay["task"]["ring_xy"]],
        "slide_px": lay["slide_px"], "overlap_px": OVERLAP, "gaps_px": lay["gaps"],
        "third_moved_px": lay["moved_third"], "pumpkins": pumpkins,
        "image_edit": {"accepted": made["report"]["scene"] == "settled",
                       "tries": made["report"]["settled"]},
        "scene": made["report"]["scene"], "scene_info": made["info"],
        "frames": len(frames), "fps": FPS, "seconds": SECONDS, "ring": ring_geometry(),
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


# ---- the ring
def stroke(progress: float, scale: int = RING_SS) -> np.ndarray | None:
    """The ring after ``progress`` (0-1) of one turn from the top: BGRA patch, centre at its middle.

    Drop shadow, white edge, red body; a round cap at the stroke's end. None before it starts.
    """
    if progress <= 0:
        return None
    half = int(RING_R + RING_THICK + 8)
    size = (2 * half + 1) * scale
    middle = (half * scale + scale // 2, half * scale + scale // 2)
    axes = (int(round(RING_R * scale)), int(round(RING_R * scale)))
    sweep = 360.0 * min(progress, 1.0)

    def arc(thickness: float, colour: tuple, plane: np.ndarray) -> None:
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
    shade = cv2.GaussianBlur(np.roll(shade, (int(2.0 * scale), int(1.5 * scale)), (0, 1)),
                             (0, 0), 1.6 * scale) * 0.30  # fmt: skip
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


def ring_progress(frame: int) -> float:
    """Share of the turn drawn at video frame ``frame`` (eased, from 1.2 s over 0.7 s)."""
    u = (frame / FPS - RING_START_S) / RING_DRAW_S
    return float(restage.ease(u)) if u > 0 else 0.0


def draw_ring(frame: np.ndarray, centre: tuple[float, float], progress: float) -> np.ndarray:
    """``frame`` with the ring at ``progress`` drawn round ``centre`` (sub-pixel placed)."""
    layer = stroke(progress)
    if layer is None:
        return frame
    half = (layer.shape[0] - 1) // 2
    cx, cy = centre
    matrix = np.float32([[1, 0, cx - np.floor(cx) - 0.0], [0, 1, cy - np.floor(cy) - 0.0]])
    shifted = cv2.warpAffine(
        layer, matrix, (layer.shape[1], layer.shape[0]), flags=cv2.INTER_LINEAR
    )
    x0, y0 = int(np.floor(cx)) - half, int(np.floor(cy)) - half
    out = frame.copy()
    ys, xs = (
        slice(max(y0, 0), min(y0 + layer.shape[0], H)),
        slice(max(x0, 0), min(x0 + layer.shape[1], W)),
    )
    sub = shifted[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0]
    base = out[ys, xs].astype(np.float32)
    out[ys, xs] = np.clip(base * (1 - sub[..., 3:4]) + sub[..., :3], 0, 255).astype(np.uint8)
    return out


def ring_video(item: str, name: str) -> Path:
    """``draws/<name>.ring.mp4``: ``draws/<name>.mp4`` (or, for ``still``, the composite) + ring."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    source = (
        folder / "design" / "composite.mp4" if name == "still" else folder / "draws" / f"{name}.mp4"
    )
    frames = restage.read_frames(source)
    count = SECONDS * FPS
    frames = (frames + [frames[-1]] * count)[:count]
    cx, cy = report["contact"]
    out = [draw_ring(frame, (cx, cy), ring_progress(k)) for k, frame in enumerate(frames)]
    target = folder / "draws" / f"{name}.ring.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    restage.prepare.write_video(out, target, FPS)
    return target


def main() -> None:
    """``jobs STAGE FILE``; ``read``; ``build [--scene] [ITEM ...]``; ``ring NAME [ITEM ...]``."""
    args = sys.argv[1:]
    if args[:1] == ["jobs"]:
        jobs(args[1], Path(args[2]))
    elif args[:1] == ["read"]:
        for item in args[1:] or items():
            print(json.dumps(read(item)))
    elif args[:1] == ["ring"]:
        for item in args[2:] or items():
            print(item, ring_video(item, args[1]))
    else:
        names = [a for a in args if not a.startswith("-") and a != "build"] or items()
        for item in names:
            if "--scene" in args:
                lay = layout(item)
                made = build_scene(item, lay, "--own" in args)
                print(item, "scene", made["report"]["scene"],
                      [(t["accepted"], t["file"]) for t in made["report"]["settled"]],
                      "contact", lay["contact"].round(1), "gaps", lay["gaps"])  # fmt: skip
                continue
            r = build(item, "--breeze" in args)
            print(item, r["place"], "touch", r["touch"], "contact", r["contact"], "scene",
                  r["scene"], "gaps", r["gaps_px"])  # fmt: skip


if __name__ == "__main__":
    main()
