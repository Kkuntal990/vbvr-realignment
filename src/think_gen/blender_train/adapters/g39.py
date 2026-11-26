"""G-39 attention shift (different objects): move the green box from one object to the other.

Facts measured 2026-11-21 on the 200 staged clips (``scripts/blender_train/g39_measure.py``):

* 25 frames at 16 fps on every clip (200/200). Two objects on the row ``y = 512``; the
  parameters state shape, colour, ``size``, ``angle`` and centre, and which object starts
  boxed (``start_index``) and which ends boxed (``end_index``, always the other one).
* Object geometry (screen y down): vertices at radius ``size`` from the centre, at
  y-up angles ``base - angle``: diamond base 0/90/180/270, hexagon 0/60/.../300, square
  45/135/225/315 at radius ``sqrt(2) size`` (half-side = size), circle radius ``size``.
  The **triangle is the generator's wedge**: vertices at base 30/90/150, a flat sliver in
  the upper half of its box (vertex polar fits within 1 %; area 0.433 size^2 measured 0.445).
  It is followed as drawn (D6), and flagged ``triangle_wedge``.
* The box is a square outline, colour ``(68, 139, 67)``, 8 px stroke drawn inward from its
  outer edge, centred on the object, outer half-size ``H = max(|x|, |y| of the rotated
  vertices) + 30`` (circle: ``size + 30``); residual <= 1 px on 290 boxes.
* Motion: **the box slides and resizes, it does not crossfade** (the bench generator, and
  therefore the eval design, crossfades; the training generator does not). Centre and
  half-size are linear in ``u = (f - 5) / 14`` from frame 5 to frame 19, then hold
  (per-frame medians within 0.001 of the model on 40 clips).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-39"
FRAMES, FPS = 25, 16.0
MOVE_START, MOVE_END = 5, 19
BACKGROUND = (251, 253, 250)
BOX_RGB = (68, 139, 67)
BOX_PAD, BOX_STROKE = 30.0, 8.0
ROW_Y = 512.0
BASE_ANGLES = {
    "diamond": ((0, 90, 180, 270), 1.0),
    "hexagon": ((0, 60, 120, 180, 240, 300), 1.0),
    "square": ((45, 135, 225, 315), math.sqrt(2)),
    "triangle": ((30, 90, 150), 1.0),
}
SIDES = ("top", "bottom", "left", "right")


def vertices(obj: dict) -> list[tuple[float, float]] | None:
    """Screen-space vertex offsets (y down) of a polygon object; None for a circle."""
    if obj["shape"] == "circle":
        return None
    base, k = BASE_ANGLES[obj["shape"]]
    r = k * obj["size"]
    return [
        (
            r * math.cos(math.radians(t - obj["angle"])),
            -r * math.sin(math.radians(t - obj["angle"])),
        )
        for t in base
    ]


def box_half(obj: dict) -> float:
    """Outer half-size of the attention box around ``obj``."""
    v = vertices(obj)
    if v is None:
        return obj["size"] + BOX_PAD
    return max(max(abs(x) for x, _ in v), max(abs(y) for _, y in v)) + BOX_PAD


def box_track(start: dict, end: dict, frames: int = FRAMES) -> list[tuple[float, float]]:
    """``(centre_x, half)`` of the box on every frame."""
    x0, h0 = start["center"][0], box_half(start)
    x1, h1 = end["center"][0], box_half(end)
    out = []
    for f in range(frames):
        u = min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)
        out.append((x0 + (x1 - x0) * u, h0 + (h1 - h0) * u))
    return out


def side_segment(side: str, cx: float, h: float) -> tuple[float, float, float]:
    """Start point and angle of one box side as a raster ``segment`` (centre line)."""
    inset = BOX_STROKE / 2 - 0.5
    if side == "top":
        return cx - h, ROW_Y - h + inset, 0.0
    if side == "bottom":
        return cx - h, ROW_Y + h - inset, 0.0
    if side == "left":
        return cx - h + inset, ROW_Y - h, -90.0
    return cx + h - inset, ROW_Y - h, -90.0


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-39 record."""
    p = clip.parameters
    objs = p["objects"]
    ents: list[Entity] = []
    flags = []
    for k, o in enumerate(objs):
        v = vertices(o)
        if v is None:
            geom = Geom("circle", {"r": float(o["size"])})
        else:
            geom = Geom("poly", {"points": [[round(x, 2), round(y, 2)] for x, y in v]})
        if o["shape"] == "triangle":
            flags.append("triangle_wedge")
        side = "left" if o["center"][0] < objs[1 - k]["center"][0] else "right"
        ents.append(
            Entity(f"object_{k}", f"{o['shape']}_object", "task", geom, tuple(o["color"]),
                   constant_track(FRAMES, x=o["center"][0], y=o["center"][1]),
                   attrs={"shape": o["shape"], "size": o["size"], "angle": o["angle"],
                          "side": side, "outlined": True})
        )  # fmt: skip
    start, end = objs[p["start_index"]], objs[p["end_index"]]
    track = box_track(start, end)
    h0 = track[0][1]
    for s in SIDES:
        st = []
        for cx, h in track:
            x, y, ang = side_segment(s, cx, h)
            st.append(
                state(x, y, angle=ang, scale=round(h / h0, 5), cx=round(cx, 2), half=round(h, 2))
            )
        ents.append(
            Entity(f"box_{s}", "attention_box_side", "task",
                   Geom("segment", {"length": 2 * h0, "width": BOX_STROKE}),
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
        answer={
            "start": f"object_{p['start_index']}",
            "end": f"object_{p['end_index']}",
            "direction": p["direction"],
        },
        background=BACKGROUND,
        scene={"box": [[round(cx, 2), round(h, 2)] for cx, h in track]},
        events=[
            {"frame": MOVE_START, "type": "box_move_start"},
            {"frame": (MOVE_START + MOVE_END) // 2, "type": "box_midway"},
            {"frame": MOVE_END, "type": "box_move_end"},
        ],  # fmt: skip
        flags=sorted(set(flags)),
    )
