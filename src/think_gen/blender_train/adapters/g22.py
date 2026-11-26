"""G-22 attention shift (same objects): move the green box from one identical object to the other.

Parameters (all 10,000 clips): one ``shape`` (circle 1,521 / diamond 1,523 / hexagon 2,326 /
square 2,371 / triangle 2,259), one ``color`` (33 RGB triples), one ``size`` (70..120, 51
values), one ``angle`` (-60..60 deg; always 0 for circles and diamonds) and ``direction``
(``left_to_right`` 4,972 / ``right_to_left`` 5,028). Both objects share every parameter; the
parameters carry no positions.

Facts measured 2026-11-23 on staged source clips (``outputs/omni-train/train-r1/source/G-22``
for the fit, confirmed by gate G1 on the 200 clips in ``outputs/blender-train-1m/source``):

* 31 frames at 16 fps; background (251, 253, 250).
* The two objects stand at canvas (256, 512) and (768, 512).
* Outline (polygon IoU 0.997-1.000 on 18 polygon clips, scratch ``g22_fit.py``): vertices at
  radius ``r`` and y-up angles ``base + k * 360 / n - angle`` with
  triangle base 90, r = size; square base 45, r = sqrt(2) size (half-side = size); diamond
  base 45, r = size (so the diamond is drawn as an axis-aligned square of half-side
  size / sqrt(2): the generator never rotates its diamonds, angle is 0 on all 1,523);
  hexagon base 30, r = size (pointy top); circle radius = size. A dark grey (75, 80, 74)
  outline about 4 px wide lies inside that edge (explained by gate G1's boundary band).
  The hexagon and diamond conventions differ from the sibling G-39's generator.
* Box: a square outline of colour (0, 178, 0), 8 px stroke drawn inward from its outer edge,
  centred on the object, outer half-size ``H = R_box + 40.5`` with ``R_box`` = size for the
  circle, sqrt(2) size for the square (any angle), size / sqrt(2) for the diamond, and the
  largest |x| or |y| of the rotated vertices for triangles and hexagons (G-39's rule; the
  first G1 run, with R_box = size, failed 17 such clips by 2-4 px). Drawn over the objects.
* Motion: the box slides at constant size, its centre linear in ``u = (f - 8) / 14`` from
  frame 8 to frame 22, then holds (box centre per frame within 0.003 of the model on 6
  tracked clips). No crossfade, no resize.

Defect register (all 10,000 clips): none found. The 1M audit (``vbvr-1m/audit/results``)
confirms the stated side and direction agree with ``direction`` on 10,000 / 10,000.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender (no pyarrow there)
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-22"
FRAMES, FPS = 31, 16.0
MOVE_START, MOVE_END = 8, 22
BACKGROUND = (251, 253, 250)
BOX_RGB = (0, 178, 0)
BOX_PAD, BOX_STROKE = 40.5, 8.0
ROW_Y = 512.0
CENTRES = (256.0, 768.0)
# shape -> (n vertices, base angle deg, radius factor); circle handled separately.
POLY = {
    "triangle": (3, 90.0, 1.0),
    "square": (4, 45.0, math.sqrt(2)),
    "diamond": (4, 45.0, 1.0),
    "hexagon": (6, 30.0, 1.0),
}
BOX_RADIUS = {"circle": 1.0, "square": math.sqrt(2), "diamond": 1 / math.sqrt(2)}
SIDES = ("top", "bottom", "left", "right")
# v8 vocabulary -> the natural design's objects (glazed soap dishes); each rule matches all
# 10,000 v8 prompts of the family (checked offline: 0 misses, two templates).
PROMPT_RULES = [
    ("two identical objects", "two identical soap dishes"),
    ("The objects remain", "The soap dishes remain"),
    (" object to the ", " soap dish to the "),
    (" object.", " soap dish."),
]


def vertices(shape: str, size: float, angle: float) -> list[tuple[float, float]] | None:
    """Screen-space vertex offsets (y down) of the object outline; None for a circle."""
    if shape == "circle":
        return None
    n, base, k = POLY[shape]
    r = k * size
    return [
        (
            r * math.cos(math.radians(base + j * 360 / n - angle)),
            -r * math.sin(math.radians(base + j * 360 / n - angle)),
        )
        for j in range(n)
    ]


def box_half(shape: str, size: float, angle: float = 0.0) -> float:
    """Outer half-size of the attention box around an object.

    Triangles and hexagons: the largest |x| or |y| of the rotated vertices + pad (the G-39
    convention); circle, square and diamond: the generator's own radius + pad (a rotated
    square's box does not shrink with its angle). Gate G1 on 200 clips found the triangle /
    hexagon rule: R_box = size was 2-4 px too large on 17 clips at angles away from 0/60.
    """
    if shape in ("triangle", "hexagon"):
        v = vertices(shape, size, angle)
        return max(max(abs(x) for x, _ in v), max(abs(y) for _, y in v)) + BOX_PAD
    return BOX_RADIUS[shape] * size + BOX_PAD


def box_track(x0: float, x1: float, frames: int = FRAMES) -> list[float]:
    """Box centre x on every frame."""
    out = []
    for f in range(frames):
        u = min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)
        out.append(x0 + (x1 - x0) * u)
    return out


def side_segment(side: str, cx: float, h: float) -> tuple[float, float, float]:
    """Start point and angle of one box side as a raster ``segment`` (stroke centre line)."""
    inset = BOX_STROKE / 2 - 0.5
    if side == "top":
        return cx - h, ROW_Y - h + inset, 0.0
    if side == "bottom":
        return cx - h, ROW_Y + h - inset, 0.0
    if side == "left":
        return cx - h + inset, ROW_Y - h, -90.0
    return cx + h - inset, ROW_Y - h, -90.0


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-22 record."""
    p = clip.parameters
    shape, size, angle = p["shape"], float(p["size"]), float(p["angle"])
    color = tuple(int(v) for v in p["color"])
    ents: list[Entity] = []
    for k, cx in enumerate(CENTRES):
        v = vertices(shape, size, angle)
        if v is None:
            geom = Geom("circle", {"r": size})
        else:
            geom = Geom("poly", {"points": [[round(x, 2), round(y, 2)] for x, y in v]})
        ents.append(
            Entity(f"object_{k}", f"{shape}_object", "task", geom, color,
                   constant_track(FRAMES, x=cx, y=ROW_Y),
                   attrs={"shape": shape, "size": size, "angle": angle,
                          "side": ("left", "right")[k], "outlined": True})
        )  # fmt: skip
    start, end = (0, 1) if p["direction"] == "left_to_right" else (1, 0)
    track = box_track(CENTRES[start], CENTRES[end])
    h = box_half(shape, size, angle)
    for s in SIDES:
        st = []
        for cx in track:
            x, y, ang = side_segment(s, cx, h)
            st.append(state(x, y, angle=ang, cx=round(cx, 2), half=round(h, 2)))
        ents.append(
            Entity(f"box_{s}", "attention_box_side", "task",
                   Geom("segment", {"length": 2 * h, "width": BOX_STROKE}),
                   BOX_RGB, st, answer_dependent=True, attrs={"side": s})
        )  # fmt: skip
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"start": f"object_{start}", "end": f"object_{end}", "direction": p["direction"]},
        background=BACKGROUND,
        scene={"box": [[round(cx, 2), round(h, 2)] for cx in track]},
        events=[
            {"frame": MOVE_START, "type": "box_move_start"},
            {"frame": (MOVE_START + MOVE_END) // 2, "type": "box_midway"},
            {"frame": MOVE_END, "type": "box_move_end"},
        ],
        flags=[],
    )
