"""Composed natural frames: the natural first photograph's own objects moved to their end poses.

Owner, 2026-10-01 ("let's do 1 and 2"): fix the round-11 items whose frames were rejected three
times. Nano Banana's last frames kept changing what must not change (hoops grew 16%, a ball grew
30%, a third spotlight, a fish tank, a word and shifted dominoes appeared), so a last frame is now
COMPOSED from the first photograph instead of re-imagined: each object is cut out of the first
photograph with its shadow and pasted at its end pose, so its kind, colour and size are exact by
construction and nothing else in the picture can change.

Per item, ``design/composite_spec.json`` says what to do (written per item after looking at the
frames; ``suggest`` proposes poses measured on the Blender guide):

.. code-block:: json

    {"plates": {"big": "the large yellow embroidery hoop", "both": "both hoops"},
     "objects": {"big": {"plate": "big", "fill": "both"}},
     "common": [],
     "first": [],
     "last": [{"op": "move", "object": "big", "dx": 0, "dy": 51}]}

* ``plates``: Nano Banana Pro removal edits of the source photograph (``plate_<name>.png``,
  cached). An object's mask is where the source differs from its ``plate`` (shadow included);
  its hole is filled from its ``fill`` plate (default: its own plate) with Poisson blending.
* Every frame is built from the source photograph (``composite_source.png``, the natural first
  frame frozen when the spec is first built): ``common`` ops, then that frame's ops. A frame with
  no ops of its own and no common ops keeps the existing photograph.
* Ops (coordinates in 1280x720 pixels; angles in degrees, counter-clockwise as seen):

  - ``move``: ``object, dx, dy, angle=0, pivot=centroid, opacity=1``; the object leaves its place
    (filled) and is pasted at the new pose, later ops on top (``opacity`` < 1: translucent).
  - ``copy``: like ``move`` but the object also stays where it was (a second, identical piece,
    e.g. a correct tile copied over a wrong one).
  - ``filter``: as ``move``, but a translucent object: the frame at the new pose is multiplied by
    the object's transmission (its pixels over its plate's), so what lies under it shows through
    tinted (a green coaster stacked on a purple one, O-16/00003).
  - ``remove``: ``object``; filled from its plate.
  - ``merge``: ``source`` ("last" = the existing natural last frame, "first" = the source, or a
    file in ``design/``) copied inside ``mask`` (see ``region``), feathered.
  - ``light``: ``pools, to, shape_of``: coloured light pools moved to one spot and added
    (lit = surface x (1 + sum of each pool's extra light)), the merged pool the shape of one pool.
  - ``paint``: ``object, dx, dy, angle, pivot, colour=[r,g,b]``: a flat printed silhouette of the
    object (its mask without the shadow) at that pose, the surface texture showing through.
  - ``line``: ``start, end, colour, width=4, arrow=false``: an ink line (optionally an arrow).
  - ``shadow``: ``centre, axes, strength=0.45``: a soft contact shadow (an ellipse).

``python -m think_gen.omni_photoreal.composed {plates,suggest,build,install} --item F/S`` writes the
plates and an object-mask overlay, Blender pose suggestions with an overlay, the frames with a
preview, and finally installs the frames into the campaign item as the next frame-review round
(the old frames kept as ``natural_*.r<k>.png``).
"""

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import cleanup, client, design, planned, prepare, sources
from think_gen.omni_photoreal.run import OUTPUTS

logger = logging.getLogger(__name__)

RUN_ROOT = Path(__file__).resolve().parents[3] / "outputs/omni-photoreal/runs"
SPEC = "composite_spec.json"
SOURCE = "composite_source.png"
REPORT = "composite.json"
MASK_DE = 12.0  # Lab distance source-vs-plate that marks an object (or shadow) pixel
MIN_AREA = 120  # px; smaller differences are image-model noise
GROW = 3  # px a mask is grown by (a light hoop rim on light wood falls under MASK_DE)
BORDER = 6  # px at the frame edge ignored (an aligned plate leaves an edge seam)
HOLE = 4  # px a leaving object's hole is grown by before filling (its soft shadow edge)
CORRECTION_SIGMA = 12.0  # px; scale of the plate's tone correction around a hole
FEATHER = 5  # Gaussian kernel of the paste alpha
GUIDE_DE = 12.0  # Lab distance guide-first-vs-last that marks where the rendering changes
COLOURS = [(0, 0, 255), (0, 200, 0), (255, 80, 0), (0, 200, 255), (255, 0, 255), (255, 255, 0)]


def load(path: Path) -> np.ndarray:
    """BGR image, raising when missing."""
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(path)
    return image


# ---- plates and masks
def make_plate(design_dir: Path, name: str, removed: str, keys: list[client.Key]) -> Path:
    """``plate_<name>.png``: the source photograph with ``removed`` taken out (cached)."""
    path = design_dir / f"plate_{name}.png"
    if not path.exists():
        text = design.ENVIRONMENT_PROMPT.format(removed=removed)
        n = sum(map(ord, name)) % len(keys)
        design._image(
            client.image_edit_request(design_dir / SOURCE, text, "16:9"),
            keys[n],
            path,
            (prepare.OUT_W, prepare.OUT_H),
        )
        logger.info("plate %s made: %s", name, path)
    return path


def object_mask(source: np.ndarray, plate: np.ndarray, box: list[int] | None = None) -> np.ndarray:
    """Pixels where ``source`` differs from its removal ``plate`` (object and shadow)."""
    diff = cleanup.delta(source, plate) > MASK_DE
    mask = cv2.morphologyEx(diff.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    if box:
        keep = np.zeros_like(mask)
        x0, y0, x1, y1 = box
        keep[y0:y1, x0:x1] = 1
        mask &= keep
    mask[:BORDER], mask[-BORDER:], mask[:, :BORDER], mask[:, -BORDER:] = 0, 0, 0, 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out = np.zeros(mask.shape, np.uint8)
    if count < 2:
        return out.astype(bool)
    # The object is the largest blob and what touches its box: a plate also nudges far-away
    # things (G-194/00001: the pins in their tin), which are not the object.
    main = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mx, my, mw, mh = (int(v) for v in stats[main, :4])
    for index in range(1, count):
        x, y, w, h = (int(v) for v in stats[index, :4])
        near = x < mx + mw + 20 and mx < x + w + 20 and y < my + mh + 20 and my < y + h + 20
        if stats[index, cv2.CC_STAT_AREA] >= MIN_AREA and (near or box):
            out[labels == index] = 1
    grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1))
    return cv2.dilate(out, grow).astype(bool)


def shadow_part(source: np.ndarray, plate: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The shadow inside an object mask: darker than the plate with about the same colour."""
    a, b = cleanup.lab(source), cleanup.lab(plate)
    darker = a[..., 0] < 0.85 * b[..., 0]
    same_hue = np.hypot(a[..., 1] - b[..., 1], a[..., 2] - b[..., 2]) < 10
    return mask & darker & same_hue


class Scene:
    """The source photograph, its plates and its object masks for one item."""

    def __init__(self, item_dir: Path, spec: dict[str, Any]) -> None:
        self.dir = item_dir
        self.design = item_dir / "design"
        self.spec = spec
        self.source = load(self.design / SOURCE)
        self.plates = {
            name: cleanup.align(load(self.design / f"plate_{name}.png"), self.source)
            for name in spec.get("plates", {})
        }
        self.masks: dict[str, np.ndarray] = {}
        self.images: dict[str, np.ndarray] = {}
        objects = spec.get("objects", {})
        for key, obj in objects.items():
            plate = self.plates[obj.get("plate", key)]
            self.masks[key] = object_mask(self.source, plate, obj.get("box"))
            self.images[key] = self.source
        # An object partly covered by another (G-194/00001: the small hoop crosses the big one)
        # takes its hidden part from the plate without the other one, where the image model
        # has completed it.
        for key, obj in objects.items():
            for other in obj.get("under", []):
                cover = self.masks[other]
                without = self.plates[objects[other].get("plate", other)]
                hidden = object_mask(without, self.fill_plate(key), obj.get("box")) & cover
                image = self.images[key].copy()
                image[cover] = without[cover]
                self.images[key] = image
                self.masks[key] = self.masks[key] & ~(cover & ~hidden) | hidden

    def fill_plate(self, key: str) -> np.ndarray:
        """The plate an object's hole is filled from."""
        obj = self.spec["objects"][key]
        return self.plates[obj.get("fill", obj.get("plate", key))]

    def centroid(self, key: str) -> tuple[float, float]:
        """Mask centroid."""
        ys, xs = np.nonzero(self.masks[key])
        return float(xs.mean()), float(ys.mean())

    def core(self, key: str) -> np.ndarray:
        """Object mask without its shadow."""
        obj = self.spec["objects"][key]
        plate = self.plates[obj.get("plate", key)]
        return self.masks[key] & ~shadow_part(self.source, plate, self.masks[key])


# ---- ops
def transform(op: dict[str, Any], pivot: tuple[float, float]) -> np.ndarray:
    """2x3 affine of a move/paint op: rotate about the pivot, then translate."""
    centre = tuple(op.get("pivot") or pivot)
    matrix = cv2.getRotationMatrix2D(
        centre, float(op.get("angle", 0.0)), float(op.get("scale", 1.0))
    )
    matrix[:, 2] += (float(op.get("dx", 0.0)), float(op.get("dy", 0.0)))
    return matrix


def warp(image: np.ndarray, matrix: np.ndarray, nearest: bool = False) -> np.ndarray:
    """Warp to the frame size."""
    flags = cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR
    return cv2.warpAffine(image, matrix, (image.shape[1], image.shape[0]), flags=flags)


def region(scene: Scene, spec: Any) -> np.ndarray:
    """A mask from a region spec: a list of {"guide_diff": {...}}, {"circle": [x, y, r]},
    {"box": [x0, y0, x1, y1]}, {"polygon": [[x, y], ...]}, {"object": key}; each may carry
    ``dilate`` (px). ``{"not": [...]}`` subtracts."""
    height, width = scene.source.shape[:2]
    out = np.zeros((height, width), np.uint8)
    parts = spec if isinstance(spec, list) else [spec]
    for part in parts:
        mask = np.zeros((height, width), np.uint8)
        if "guide_diff" in part:
            g = part["guide_diff"]
            first = load(scene.design / "guide_first.png")
            last = load(scene.design / "guide_last.png")
            diff = cleanup.delta(first, last) > g.get("threshold", GUIDE_DE)
            mask = cv2.morphologyEx(diff.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
        elif "circle" in part:
            x, y, r = part["circle"]
            cv2.circle(mask, (int(x), int(y)), int(r), 1, -1)
        elif "box" in part:
            x0, y0, x1, y1 = (int(v) for v in part["box"])
            mask[y0:y1, x0:x1] = 1
        elif "polygon" in part:
            cv2.fillPoly(mask, [np.array(part["polygon"], np.int32)], 1)
        elif "object" in part:
            mask = scene.masks[part["object"]].astype(np.uint8)
        elif "not" in part:
            continue
        if part.get("dilate"):
            k = 2 * int(part["dilate"]) + 1
            mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        out |= mask
    for part in parts:
        if "not" in part:
            out &= ~region(scene, part["not"]).astype(np.uint8) & 1
    return out.astype(bool)


def fill_hole(canvas: np.ndarray, plate: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """``canvas`` with ``mask`` (grown by ``HOLE``) filled from ``plate``, feathered, the plate
    corrected by the smooth canvas-minus-plate difference measured just outside the hole
    (normalised convolution). A Poisson clone over a hole grown 15 px, and then one mean shift per
    region, both left a pale ring where a hoop had been (G-194/00001, the board's light varies)."""
    grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * HOLE + 1, 2 * HOLE + 1))
    hole = cv2.dilate(mask.astype(np.uint8), grow)
    outside = (1 - cv2.dilate(hole, np.ones((5, 5), np.uint8))).astype(np.float32)
    diff = (canvas.astype(np.float32) - plate.astype(np.float32)) * outside[..., None]
    num = cv2.GaussianBlur(diff, (0, 0), CORRECTION_SIGMA)
    den = cv2.GaussianBlur(outside, (0, 0), CORRECTION_SIGMA)[..., None]
    layer = plate.astype(np.float32) + num / np.maximum(den, 1e-3)
    alpha = cv2.GaussianBlur(hole.astype(np.float32), (7, 7), 0)
    alpha = np.maximum(alpha, mask.astype(np.float32))  # the object itself goes entirely
    return blend(canvas, np.clip(layer, 0, 255), alpha)


def blend(canvas: np.ndarray, layer: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """``canvas`` with ``layer`` over it by ``alpha`` (HxW float in 0..1)."""
    a = alpha[..., None]
    return (canvas.astype(np.float32) * (1 - a) + layer.astype(np.float32) * a).astype(np.uint8)


def soft(mask: np.ndarray, kernel: int = FEATHER) -> np.ndarray:
    """Feathered float alpha of a boolean mask."""
    return cv2.GaussianBlur(mask.astype(np.float32), (kernel, kernel), 0)


def op_light(scene: Scene, canvas: np.ndarray, op: dict[str, Any]) -> np.ndarray:
    """Coloured light pools moved to one spot and added: each pool's extra light is
    (source / plate - 1) inside its mask; the pools are removed, then their extra light, each
    centred on ``to`` and cut to the shape of ``shape_of``, is added on the surface."""
    target = np.array(op["to"], np.float32)
    base = canvas.astype(np.float32)
    extra = np.zeros_like(base)
    shape_key = op.get("shape_of", op["pools"][0])
    sx, sy = scene.centroid(shape_key)
    shape = warp(scene.masks[shape_key].astype(np.float32),
                 np.float32([[1, 0, target[0] - sx], [0, 1, target[1] - sy]]))  # fmt: skip
    for key in op["pools"]:
        plate = scene.fill_plate(key).astype(np.float32)
        mask = scene.masks[key]
        gain = np.where(mask[..., None], (scene.source + 4.0) / (plate + 4.0) - 1.0, 0.0)
        gain = cv2.GaussianBlur(gain.astype(np.float32), (9, 9), 0)
        cx, cy = scene.centroid(key)
        shift = np.float32([[1, 0, target[0] - cx], [0, 1, target[1] - cy]])
        extra += warp(gain, shift) * soft(shape > 0.5, 15)[..., None]
        base = np.where(mask[..., None], plate, base)  # the pool's own spot goes dark
    return np.clip(base * (1.0 + extra), 0, 255).astype(np.uint8)


def op_paint(scene: Scene, canvas: np.ndarray, op: dict[str, Any]) -> np.ndarray:
    """A flat printed silhouette of an object at a pose; the surface's texture shows through."""
    core = scene.core(op["object"]).astype(np.float32)
    matrix = transform(op, scene.centroid(op["object"]))
    shape = warp(core, matrix) > 0.5
    shape = cv2.morphologyEx(shape.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))) > 0
    grey = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY).astype(np.float32)
    texture = grey / max(float(np.median(grey[shape])), 1.0)
    r, g, b = op.get("colour", [235, 200, 40])
    ink = np.clip(np.float32([b, g, r])[None, None, :] * np.clip(texture, 0.8, 1.15)[..., None],
                  0, 255)  # fmt: skip
    return blend(canvas, ink, soft(shape, 3) * float(op.get("opacity", 0.92)))


def op_line(canvas: np.ndarray, op: dict[str, Any]) -> np.ndarray:
    """An ink line (or arrow) drawn on the surface."""
    layer = np.zeros(canvas.shape[:2], np.float32)
    start = tuple(int(round(v)) for v in op["start"])
    end = tuple(int(round(v)) for v in op["end"])
    width = int(op.get("width", 4))
    if op.get("arrow"):
        cv2.arrowedLine(layer, start, end, 1.0, width, cv2.LINE_AA, tipLength=op.get("tip", 0.08))
    else:
        cv2.line(layer, start, end, 1.0, width, cv2.LINE_AA)
    layer = cv2.GaussianBlur(layer, (3, 3), 0)
    r, g, b = op.get("colour", [200, 30, 30])
    ink = np.empty_like(canvas)
    ink[:] = (b, g, r)
    return blend(canvas, ink, layer * float(op.get("opacity", 0.9)))


def op_shadow(canvas: np.ndarray, op: dict[str, Any]) -> np.ndarray:
    """A soft contact shadow: an ellipse darkened by ``strength``."""
    layer = np.zeros(canvas.shape[:2], np.float32)
    centre = tuple(int(round(v)) for v in op["centre"])
    axes = tuple(int(round(v)) for v in op["axes"])
    cv2.ellipse(layer, centre, axes, 0, 0, 360, 1.0, -1)
    k = 2 * int(op.get("blur", max(axes) // 2)) + 1
    layer = cv2.GaussianBlur(layer, (k, k), 0) * float(op.get("strength", 0.45))
    return (canvas.astype(np.float32) * (1 - layer[..., None])).astype(np.uint8)


def build_frame(scene: Scene, ops: list[dict[str, Any]]) -> tuple[np.ndarray, list[dict]]:
    """Apply ``ops`` to the source photograph; return the frame and a per-op report."""
    canvas = scene.source.copy()
    report = []
    # Objects that leave their place (moved or removed) are taken out first, each from its own
    # fill plate, so a later paste can land on top of where another one stood.
    leaving = [op["object"] for op in ops if op["op"] in ("move", "remove", "filter")]
    for key in dict.fromkeys(leaving):
        canvas = fill_hole(canvas, scene.fill_plate(key), scene.masks[key])
    for op in ops:
        kind = op["op"]
        if kind in ("move", "copy"):
            key = op["object"]
            matrix = transform(op, scene.centroid(key))
            if op.get("shadow"):
                canvas = op_shadow(canvas, op["shadow"])
            # ``opacity`` < 1 lets what lies under show through (a translucent coaster stacked
            # on another: the reviewer wants both colours to read, O-16/00003)
            alpha = warp(soft(scene.masks[key]), matrix) * float(op.get("opacity", 1.0))
            canvas = blend(canvas, warp(scene.images[key], matrix), alpha)
            moved = warp(scene.masks[key].astype(np.uint8), matrix, nearest=True)
            report.append({"op": kind, "object": key, "area_before": int(scene.masks[key].sum()),
                           "area_after": int(moved.sum())})  # fmt: skip
        elif kind == "filter":
            key = op["object"]
            matrix = transform(op, scene.centroid(key))
            plate = scene.plates[scene.spec["objects"][key].get("plate", key)].astype(np.float32)
            gain = np.clip((scene.images[key].astype(np.float32) + 4.0) / (plate + 4.0), 0, 1.2)
            gain = warp(gain, matrix)
            alpha = warp(soft(scene.masks[key]), matrix)[..., None]
            tinted = canvas.astype(np.float32) * (1 - alpha + alpha * gain)
            canvas = np.clip(tinted, 0, 255).astype(np.uint8)
            report.append({"op": kind, "object": key, "area_before": int(scene.masks[key].sum())})
        elif kind == "remove":
            report.append({"op": kind, "object": op["object"]})
        elif kind == "merge":
            name = op.get("source", "last")
            source = {
                "last": lambda: load(scene.design / "natural_last.prev.png"),
                "first": lambda: scene.source,
            }.get(name, lambda: load(scene.design / name))()
            source = cleanup.align(source, scene.source) if op.get("align", True) else source
            mask = region(scene, op["mask"])
            canvas = blend(canvas, source, soft(mask, int(op.get("feather", 7)) | 1))
            report.append({"op": kind, "source": name, "area": int(mask.sum())})
        elif kind == "light":
            canvas = op_light(scene, canvas, op)
            report.append({"op": kind, "pools": op["pools"], "to": op["to"]})
        elif kind == "paint":
            canvas = op_paint(scene, canvas, op)
            report.append({"op": kind, "object": op["object"]})
        elif kind == "line":
            canvas = op_line(canvas, op)
            report.append({"op": kind, "start": op["start"], "end": op["end"]})
        elif kind == "shadow":
            canvas = op_shadow(canvas, op)
            report.append({"op": kind})
        else:
            raise ValueError(f"unknown op {kind}")
    return canvas, report


# ---- Blender pose suggestion
def rotated(image: np.ndarray, angle: float, side: int) -> np.ndarray:
    """``image`` rotated about its centre onto a ``side`` x ``side`` canvas."""
    h, w = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    matrix[:, 2] += ((side - w) / 2, (side - h) / 2)
    return cv2.warpAffine(image, matrix, (side, side))


def blender_pose(
    guide_first: np.ndarray, guide_last: np.ndarray, mask: np.ndarray, step: float = 3.0
) -> dict[str, float]:
    """Where the rendering's object under ``mask`` (first frame) ends in the last frame: the
    rigid pose (rotation about the mask's box centre, then a shift) whose rotated template
    matches the last frame best. Ties between angles go to the smallest turn (discs, rings)."""
    ys, xs = np.nonzero(mask)
    pad = 10
    x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
    x1 = min(mask.shape[1], int(xs.max()) + pad + 1)
    y1 = min(mask.shape[0], int(ys.max()) + pad + 1)
    template = guide_first[y0:y1, x0:x1]
    weight = cv2.dilate(mask[y0:y1, x0:x1].astype(np.uint8), np.ones((9, 9))).astype(np.float32)
    side = int(np.ceil(np.hypot(x1 - x0, y1 - y0))) + 2
    small = cv2.resize(guide_last, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)

    def score(angle: float, image: np.ndarray, scale: float) -> tuple[float, tuple[float, float]]:
        """Best match of the template turned by ``angle``: (score, pivot position, full res)."""
        t = rotated(template, angle, side)
        w = rotated(weight, angle, side)
        if scale != 1.0:
            t = cv2.resize(t, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            w = cv2.resize(w, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        ys, xs = np.nonzero(w > 0.05)
        ox, oy = int(xs.min()), int(ys.min())
        t = t[oy : int(ys.max()) + 1, ox : int(xs.max()) + 1]
        w = w[oy : int(ys.max()) + 1, ox : int(xs.max()) + 1]
        # pad so a template larger than the frame (or one ending at its edge) still fits
        py, px = t.shape[0], t.shape[1]
        padded = cv2.copyMakeBorder(image, py, py, px, px, cv2.BORDER_CONSTANT, value=0)
        res = cv2.matchTemplate(padded, t, cv2.TM_CCORR_NORMED, mask=np.dstack([w] * 3))
        res = np.nan_to_num(res, nan=-1.0, posinf=-1.0, neginf=-1.0)
        _, best, _, (lx, ly) = cv2.minMaxLoc(res)
        centre = (lx - px - ox + scale * side / 2, ly - py - oy + scale * side / 2)
        return float(best), (centre[0] / scale, centre[1] / scale)

    coarse = [(a, *score(a, small, 0.5)) for a in np.arange(-180.0, 180.0, step)]
    top = max(s for _, s, _ in coarse)
    angle = min((a for a, s, _ in coarse if s >= top - 0.002), key=abs)
    fine = [(a, *score(a, guide_last, 1.0)) for a in np.arange(angle - step, angle + step, 0.5)]
    top = max(s for _, s, _ in fine)
    angle, best, (ex, ey) = min(
        ((a, s, c) for a, s, c in fine if s >= top - 0.001), key=lambda r: abs(r[0])
    )
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return {
        "angle": round(float(angle), 1),
        "pivot": [round(cx, 1), round(cy, 1)],
        "dx": round(ex - cx, 1),
        "dy": round(ey - cy, 1),
        "score": round(best, 4),
    }


# ---- CLI stages
def item_dir(run: str, item: str) -> Path:
    """Item folder of a campaign run."""
    return RUN_ROOT / run / item


def read_spec(d: Path) -> dict[str, Any]:
    """The item's composite spec."""
    return json.loads((d / "design" / SPEC).read_text())


def freeze_source(d: Path) -> None:
    """Keep the natural first and last frames the spec starts from (once)."""
    des = d / "design"
    if not (des / SOURCE).exists():
        (des / SOURCE).write_bytes((des / "natural_first.png").read_bytes())
    if (des / "natural_last.png").exists() and not (des / "natural_last.prev.png").exists():
        (des / "natural_last.prev.png").write_bytes((des / "natural_last.png").read_bytes())


def stage_plates(d: Path, keys: list[client.Key]) -> Path:
    """Plates, then an overlay of every object mask (``composite_masks.jpg``)."""
    freeze_source(d)
    spec = read_spec(d)
    for name, removed in spec.get("plates", {}).items():
        make_plate(d / "design", name, removed, keys)
    scene = Scene(d, spec)
    shown = scene.source.copy()
    for n, (key, mask) in enumerate(scene.masks.items()):
        colour = COLOURS[n % len(COLOURS)]
        shown[mask] = (0.5 * shown[mask] + 0.5 * np.array(colour)).astype(np.uint8)
        x, y = scene.centroid(key) if mask.any() else (10, 20 + 20 * n)
        cv2.putText(shown, f"{key} {int(mask.sum())}px", (int(x), int(y)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)  # fmt: skip
    out = d / "design" / "composite_masks.jpg"
    cv2.imwrite(str(out), shown, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out


def guide_frame(d: Path, t: float) -> np.ndarray:
    """The Blender guide video's frame at ``t`` seconds."""
    frames = prepare.read_frames(d / "guide" / "guide.mp4")
    return frames[min(len(frames) - 1, max(0, int(round(t * prepare.OUT_FPS))))]


def stage_suggest(d: Path, at: float | None = None) -> dict[str, Any]:
    """Blender poses of every object (``composite_suggest.json``) and an overlay of the moved
    masks on the Blender last frame (``composite_suggest.jpg``); with ``at``, the poses at that
    time of the guide video (``composite_suggest_t<at>.json``/``.jpg``), for step keyframes."""
    spec = read_spec(d)
    scene = Scene(d, spec)
    first = load(d / "design" / "guide_first.png")
    last = load(d / "design" / "guide_last.png") if at is None else guide_frame(d, at)
    poses = {}
    shown = last.copy()
    for n, (key, mask) in enumerate(scene.masks.items()):
        if not mask.any():
            continue
        pose = blender_pose(first, last, scene.core(key))
        poses[key] = pose
        moved = warp(mask.astype(np.uint8), transform(pose, tuple(pose["pivot"])), nearest=True)
        contours, _ = cv2.findContours(moved, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(shown, contours, -1, COLOURS[n % len(COLOURS)], 2)
        start, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)  # fmt: skip
        cv2.drawContours(shown, start, -1, (200, 200, 200), 1)
    stem = "composite_suggest" if at is None else f"composite_suggest_t{at:g}"
    (d / "design" / f"{stem}.json").write_text(json.dumps(poses, indent=1))
    cv2.imwrite(str(d / "design" / f"{stem}.jpg"), shown, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return poses


def stage_build(d: Path) -> dict[str, Any]:
    """Build the frames into ``design/composed_first.png`` / ``composed_last.png`` with a preview
    (``composite_preview.jpg``: composed first | composed last | Blender last) and a report."""
    spec = read_spec(d)
    scene = Scene(d, spec)
    common = spec.get("common", [])
    report: dict[str, Any] = {"spec": spec}
    frames = {}
    for name in ("first", "last"):
        ops = common + spec.get(name, [])
        if not ops:
            frames[name] = scene.source if name == "first" else None
            continue
        frame, steps = build_frame(scene, ops)
        frames[name] = frame
        cv2.imwrite(str(d / "design" / f"composed_{name}.png"), frame)
        report[name] = steps
    if frames["last"] is None:
        raise ValueError("the spec builds no last frame")
    keyframes = spec.get("keyframes")
    if keyframes is not None:  # step keyframes (round 12): K0 = first, K1..Kn-1 here, Kn = last
        strip = [frames["first"]]
        for kf in keyframes:
            frame, steps = build_frame(scene, common + kf["ops"])
            cv2.imwrite(str(d / "design" / f"composed_{kf['name']}.png"), frame)
            report[kf["name"]] = steps
            strip.append(frame)
        strip.append(frames["last"])
        tiles = [cv2.resize(t, (384, 216), interpolation=cv2.INTER_AREA) for t in strip]
        labels = ["first"] + [kf["name"] for kf in keyframes] + ["last"]
        times = [0.0] + [kf.get("t") for kf in keyframes] + [None]
        guide_row = []
        for tile, label, t in zip(tiles, labels, times):
            cv2.putText(tile, label, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
            g = load(d / "design" / "guide_last.png") if t is None else guide_frame(d, float(t))
            g = cv2.resize(g, (384, 216), interpolation=cv2.INTER_AREA)
            cv2.putText(
                g, f"Blender {label}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2
            )
            guide_row.append(g)
        cv2.imwrite(str(d / "design" / "keyframes_preview.jpg"),
                    np.vstack([np.hstack(tiles), np.hstack(guide_row)]),
                    [cv2.IMWRITE_JPEG_QUALITY, 85])  # fmt: skip
    tiles = [frames["first"], frames["last"], load(d / "design" / "guide_last.png")]
    tiles = [cv2.resize(t, (640, 360), interpolation=cv2.INTER_AREA) for t in tiles]
    for tile, label in zip(tiles, ("composed first", "composed last", "Blender last")):
        cv2.putText(tile, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    preview = d / "design" / "composite_preview.jpg"
    cv2.imwrite(str(preview), np.hstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 88])
    (d / "design" / "composite_build.json").write_text(json.dumps(report, indent=1))
    return report


def stage_refirst(d: Path, item: str, note: str, keys: list[client.Key]) -> Path:
    """A new natural first frame from the image model with ``note`` (for first frames whose
    layout itself was wrong: O-32's track, O-62's mast labels). The old first frame and its tries
    are kept as ``*.old<k>.png``; the composite source is reset so the spec starts from the new
    photograph."""
    des = d / "design"
    k = 1 + len(list(des.glob("natural_first.old*.png")))
    for path in list(des.glob("natural_first*.png")) + list(des.glob("natural_first*.json")):
        if ".old" not in path.name:
            path.rename(path.with_name(f"{path.stem}.old{k}{path.suffix}"))
    (des / SOURCE).unlink(missing_ok=True)
    (des / "reviewer_first.txt").write_text(note.strip())
    items = sources.load_items(OUTPUTS)
    return planned.make_first_frame(items[item], d, keys)


def stage_install(d: Path) -> dict[str, Any]:
    """Make the composed frames the item's natural frames and queue a new frame review.

    Keeps the previous frames (``natural_first.r<k>.png``), marks the last frame review applied
    (so the controller does not remake frames from it), moves ``final.json`` aside, and, when the
    first frame changed, drops the plan so it is re-planned from the new photograph. Run the
    controller with ``--max-frame-rounds`` one above the last round to review it.
    """
    des = d / "design"
    rounds = sorted(int(p.name.split("-r")[1].split(".")[0]) for p in
                    (d / "review").glob("frames-r*.verdict.json"))  # fmt: skip
    last_round = rounds[-1] if rounds else 0
    refirst = any(des.glob("natural_first.old*.png"))  # a new photograph from ``refirst``
    changed_first = (des / "composed_first.png").exists() or refirst
    if refirst and not (des / "composed_first.png").exists():
        (des / "composed_first.png").write_bytes((des / SOURCE).read_bytes())
    for name in ("natural_first", "natural_last"):
        keep = des / f"{name}.r{last_round}.png"
        if (des / f"{name}.png").exists() and not keep.exists():
            keep.write_bytes((des / f"{name}.png").read_bytes())
    if changed_first:
        (des / "natural_first.png").write_bytes((des / "composed_first.png").read_bytes())
    (des / "natural_last.png").write_bytes((des / "composed_last.png").read_bytes())
    build = json.loads((des / "composite_build.json").read_text())
    marker = {
        "first_changed": changed_first,
        "round": last_round + 1,
        "spec": build["spec"],
        "report": {k: build.get(k) for k in ("first", "last")},
    }
    (des / REPORT).write_text(json.dumps(marker, indent=1))
    if last_round:
        (d / "review" / f"frames-r{last_round}.applied").write_text("composed")
    if (d / "final.json").exists():
        (d / "final.json").rename(d / f"final.r{last_round}.json")
    if changed_first:
        for path in (d / "plan").glob("*"):
            path.rename(path.with_name(path.name + f".r{last_round}"))
        (d / "prep.json").unlink(missing_ok=True)
    return {"item": str(d), "next_round": last_round + 1, "first_changed": changed_first}


def stage_motion(d: Path, times: list[float]) -> dict[str, Any]:
    """Where the Blender guide moves: mean frame-to-frame change per 0.25 s (pauses between
    steps are the natural keyframe times), and the guide frames at ``times`` with a strip
    (``design/guide_steps.jpg``) to choose step keyframes from."""
    frames = prepare.read_frames(d / "guide" / "guide.mp4")
    grey = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames]
    energy = [0.0] + [float(np.abs(b - a).mean()) for a, b in zip(grey[:-1], grey[1:])]
    step = prepare.OUT_FPS // 4
    profile = [round(float(np.mean(energy[i : i + step])), 3) for i in range(0, len(energy), step)]
    if times:
        tiles = []
        for t in times:
            g = guide_frame(d, t)
            cv2.imwrite(str(d / "design" / f"guide_t{t:g}.png"), g)
            g = cv2.resize(g, (384, 216), interpolation=cv2.INTER_AREA)
            cv2.putText(g, f"{t:g} s", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            tiles.append(g)
        blank = np.zeros_like(tiles[0])
        rows = []
        for i in range(0, len(tiles), 4):
            row = tiles[i : i + 4]
            rows.append(np.hstack(row + [blank] * (4 - len(row))))
        cv2.imwrite(str(d / "design" / "guide_steps.jpg"), np.vstack(rows),
                    [cv2.IMWRITE_JPEG_QUALITY, 85])  # fmt: skip
    return {"seconds": round(len(frames) / prepare.OUT_FPS, 2), "per_quarter_second": profile}


def usable_keys(skip: list[str]) -> list[client.Key]:
    """The API keys without the named ones (a dead key failed every plate hashed to it)."""
    return [key for key in client.load_keys() if key.name not in skip]


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "stage", choices=["refirst", "plates", "suggest", "build", "install", "motion"]
    )
    parser.add_argument("--at", type=float, default=None, help="suggest: guide time in seconds")
    parser.add_argument("--times", type=float, nargs="*", default=[], help="motion: frames to save")
    parser.add_argument("--note", default="", help="refirst: what the new first frame must fix")
    parser.add_argument("--run", default="real20-r11")
    parser.add_argument("--item", required=True, help="F/S")
    parser.add_argument(
        "--skip-keys", nargs="*", default=["key-05"], help="key names not to use (key-05: 401)"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    d = item_dir(args.run, args.item)
    if args.stage == "refirst":
        if not args.note:
            parser.error("refirst needs --note")
        print(stage_refirst(d, args.item, args.note, usable_keys(args.skip_keys)))
    elif args.stage == "plates":
        print(stage_plates(d, usable_keys(args.skip_keys)))
    elif args.stage == "suggest":
        print(json.dumps(stage_suggest(d, args.at), indent=1))
    elif args.stage == "motion":
        print(json.dumps(stage_motion(d, args.times)))
    elif args.stage == "build":
        report = stage_build(d)
        print(json.dumps({k: v for k, v in report.items() if k != "spec"}, indent=1))
    else:
        print(json.dumps(stage_install(d), indent=1))


if __name__ == "__main__":
    main()
