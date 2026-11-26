"""G-6 resize object: resize one shape until it matches the reference shape beside it.

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source``;
parameter facts on all 10,000 clips):

* 30 frames at 16 fps (200/200). Background (251, 253, 250); the canvas is split into two
  panels (fill (242, 244, 241), within G1's background tolerance): a 2 px grey (117) frame
  from 72 to 952 and a 2 px grey (137) divider at 512 (horizontal for ``layout`` vertical,
  vertical for horizontal).
* Parameters: ``layout`` vertical / horizontal, ``reference_side`` top / bottom (vertical)
  or left / right (horizontal), ``shape`` (10 classes), ``color`` (100 RGB values),
  ``source_size`` and ``target_size`` 39..156 px (never equal; ratio 1.2..4.0, median 1.76;
  5,035 clips grow, 4,965 shrink). The v8 prompt names only the sides (4 templates).
* Both shapes are centred in their panel: (512, 292) / (512, 732) or (292, 512) /
  (732, 512) (bbox centres within 0.5 px). ``size`` is the circumradius (rmax / size
  0.97-0.99 over 200 final frames); shape geometry about the centre, y up:
  circle radius s; triangle vertices 90 + 120k deg; pentagon 90 + 72k; hexagon 30 + 60k
  (pointy top); heptagon 0 + 360k/7; octagon 22.5 + 45k (flat top); star 5 points at
  90 + 72k with inner radius 0.40 s (IoU fit 0.990 over 25 clips); cross: a plus of two
  bars 2 s long and s / 3 wide (bar incl. outline 0.329 s + 0.6 px on 18 crosses);
  ``square`` is a ROUNDED square of half side s, corner radius 0.25 s (diagonal gap
  0.074 s on 42 squares); ``diamond`` is an AXIS-ALIGNED square with vertices at
  45 + 90k deg, half side 0.707 s (bbox 1.40 s on 32 clips) - the generator's "diamond" is
  drawn as a square, and its "square" is larger and rounded. Each shape has a grey
  outline drawn ~2.5 px into the fill (cross bar total minus fill = 5 px); the cross shows
  its bars' outline seams.
* Timing (20 clips, sqrt of the moving shape's area): the reference never changes; the
  other shape holds ``source_size`` on frames 0-5, its size moves linearly to
  ``target_size`` by frame 24 (``s = s0 + (s1 - s0) * (f - 5) / 19``; median progress
  within 0.007 of the line on every frame), then holds to frame 29.

The record: ``resizable`` (the shape that changes, task) and ``reference`` (task, never
changes); the panel frame and divider are ``static`` outlines. ``geom`` is the nominal unit
shape (circumradius 1; the circle as a 96-gon) and the state ``scale`` the size in px, so a
renderer reads the size directly; each state's ``points`` is the coloured fill inside the
grey outline (unit coordinates, see ``OUTLINE_PX``), which is what G1 compares.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-6"
FRAMES, FPS = 30, 16.0
RESIZE_START, RESIZE_END = 5, 24
BACKGROUND = (251, 253, 250)
FRAME_RGB = (117, 119, 116)
DIVIDER_RGB = (137, 139, 136)
FRAME_BOX = (72.5, 72.5, 952.5, 952.5)
CENTRES = {
    "top": (512.0, 292.0),
    "bottom": (512.0, 732.0),
    "left": (292.0, 512.0),
    "right": (732.0, 512.0),
}
OPPOSITE = {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}
STAR_INNER = 0.40
CROSS_WIDTH = 1 / 3
SQUARE_CORNER = 0.25
# The grey outline is drawn ~2.5 px into each shape (cross bar total minus colour fill =
# 5 px on 18 crosses). Track states carry the COLOURED FILL (the nominal outline inset by
# OUTLINE_PX, ``points`` in unit coordinates); ``geom`` keeps the nominal unit outline, which
# the natural design prints. G1's boundary band explains the grey outline either way.
OUTLINE_PX = 2.5
MITER_LIMIT = 1.2
# G1: the standard controls cannot see a wrong SIZE (a shape drawn larger than the source
# still covers it, so agreement stays >= 0.6; the "late" control passed 10/20). Both shapes
# opt in to the glyph comparison (own fill vs source pixels of its colour, both ways, 1 px
# tolerance) with the window padded 40 px past the record mask, so a shape drawn too SMALL
# is seen too (the default 3 px window hid the excess). Threshold set on the 200 staged
# clips (worst blob over all G1 check frames): true records 99th pct 9 px, max 28 (one
# clip); wrong records min 21 (stopping 20 % short), 31 (G1 "late"), 66 (20 % past the
# target), 1846 (not resized) - scripts/blender_train/g6_answer_control.py.
GLYPH_MAX_PX = 20
GLYPH_PAD_PX = 40
SHAPES = (
    "circle", "triangle", "square", "diamond", "pentagon", "hexagon", "heptagon", "octagon",
    "star", "cross",
)  # fmt: skip


GLYPH = {"g1_glyph_max_px": GLYPH_MAX_PX, "g1_glyph_pad_px": GLYPH_PAD_PX}


def _ngon(n: int, start_deg: float) -> list[tuple[float, float]]:
    out = []
    for k in range(n):
        a = math.radians(start_deg + k * 360.0 / n)
        out.append((round(math.cos(a), 6), round(-math.sin(a), 6)))
    return out


def unit_outline(shape: str) -> list[tuple[float, float]]:
    """Outline of ``shape`` at circumradius 1 (canvas orientation: x right, y down)."""
    if shape == "circle":
        return _ngon(96, 0.0)
    if shape == "triangle":
        return _ngon(3, 90.0)
    if shape == "pentagon":
        return _ngon(5, 90.0)
    if shape == "hexagon":
        return _ngon(6, 30.0)
    if shape == "heptagon":
        return _ngon(7, 0.0)
    if shape == "octagon":
        return _ngon(8, 22.5)
    if shape == "diamond":
        return _ngon(4, 45.0)
    if shape == "star":
        pts = []
        for k in range(10):
            r = 1.0 if k % 2 == 0 else STAR_INNER
            a = math.radians(90 + 36 * k)
            pts.append((round(r * math.cos(a), 6), round(-r * math.sin(a), 6)))
        return pts
    if shape == "cross":
        w = CROSS_WIDTH / 2
        return [(-w, -1), (w, -1), (w, -w), (1, -w), (1, w), (w, w), (w, 1), (-w, 1),
                (-w, w), (-1, w), (-1, -w), (-w, -w)]  # fmt: skip
    if shape == "square":
        c, h, pts = SQUARE_CORNER, 1.0, []
        for qx, qy, a0 in ((h - c, -(h - c), -90), (h - c, h - c, 0), (-(h - c), h - c, 90),
                           (-(h - c), -(h - c), 180)):  # fmt: skip
            for k in range(7):
                a = math.radians(a0 + k * 15)
                pts.append((round(qx + c * math.cos(a), 6), round(qy + c * math.sin(a), 6)))
        return pts
    raise ValueError(f"unknown G-6 shape {shape!r}")


def inset(
    points: list[tuple[float, float]], d: float, limit: float = MITER_LIMIT
) -> list[tuple[float, float]]:
    """Offset a closed polygon inward by ``d`` (either orientation).

    Joins are mitred, but no vertex moves more than ``limit * d``: the source's stroked
    outline does not reach into sharp tips (a star tip's fill ends ~2.5 px short of the
    nominal tip, not the 8 px a mitre gives; 4 large stars measured).
    """
    n = len(points)
    area = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
               for i in range(n))  # fmt: skip
    sgn = 1.0 if area > 0 else -1.0
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        nx, ny = -dy / length * sgn, dx / length * sgn
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-12:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        mx, my = p[0] + u[0] * t, p[1] + u[1] * t
        vx, vy = points[i]
        moved = math.hypot(mx - vx, my - vy)
        if moved > limit * d:
            k = limit * d / moved
            mx, my = vx + (mx - vx) * k, vy + (my - vy) * k
        out.append((mx, my))
    return out


def fill_state(x: float, y: float, shape: str, size: float) -> dict:
    """Track state of a shape of circumradius ``size``: scale = size, ``points`` = its fill."""
    fill = inset(unit_outline(shape), OUTLINE_PX / size)
    return state(x, y, scale=round(size, 3), points=[[round(a, 5), round(b, 5)] for a, b in fill])


def size_at(s0: float, s1: float, f: int) -> float:
    """Circumradius (px) of the resizing shape on frame ``f``."""
    u = min(max((f - RESIZE_START) / (RESIZE_END - RESIZE_START), 0.0), 1.0)
    return s0 + (s1 - s0) * u


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-6 record."""
    p = clip.parameters
    shape = p["shape"]
    color = tuple(int(v) for v in p["color"])
    ref_side = p["reference_side"]
    res_side = OPPOSITE[ref_side]
    s0, s1 = float(p["source_size"]), float(p["target_size"])
    geom = Geom("poly", {"points": [list(q) for q in unit_outline(shape)]})
    rx, ry = CENTRES[res_side]
    fx, fy = CENTRES[ref_side]
    resizable = Entity(
        "resizable",
        f"{shape}_shape",
        "task",
        geom,
        color,
        [fill_state(rx, ry, shape, size_at(s0, s1, f)) for f in range(FRAMES)],
        answer_dependent=True,
        attrs={"shape": shape, "side": res_side, "size_from": s0, "size_to": s1, **GLYPH},
    )
    reference = Entity(
        "reference",
        f"{shape}_shape",
        "task",
        geom,
        color,
        [fill_state(fx, fy, shape, s1) for _ in range(FRAMES)],
        attrs={"shape": shape, "side": ref_side, "size": s1, **GLYPH},
    )
    x0, y0, x1, y1 = FRAME_BOX
    frame = Entity(
        "panel_frame",
        "panel_frame",
        "static",
        Geom("outline", {"points": [[x0 - 512, y0 - 512], [x1 - 512, y0 - 512],
                                    [x1 - 512, y1 - 512], [x0 - 512, y1 - 512]],
                         "width": 2}),
        FRAME_RGB,
        constant_track(FRAMES, x=512, y=512),
    )  # fmt: skip
    vertical = p["layout"] == "vertical"
    divider = Entity(
        "panel_divider",
        "panel_divider",
        "static",
        Geom("segment", {"length": x1 - x0, "width": 2}),
        DIVIDER_RGB,
        constant_track(FRAMES, x=x0, y=512.5, angle=0.0)
        if vertical
        else constant_track(FRAMES, x=512.5, y=y1, angle=90.0),
    )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=[resizable, reference, frame, divider],
        answer={"target_size": s1, "resizable_side": res_side, "reference_side": ref_side},
        background=BACKGROUND,
        scene={
            "layout": p["layout"],
            "shape": shape,
            "source_size": s0,
            "target_size": s1,
            "resize_start": RESIZE_START,
            "resize_end": RESIZE_END,
        },
        events=[
            {"frame": RESIZE_START, "type": "resize_start"},
            {"frame": RESIZE_END, "type": "size_matched"},
        ],
        flags=["grows" if s1 > s0 else "shrinks"],
    )
