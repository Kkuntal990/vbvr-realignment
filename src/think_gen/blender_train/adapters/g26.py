"""G-26 maintain object identity: swap two objects, then point an arrow at one of them.

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source``;
parameter facts on all 10,000 clips):

* 80 frames at 16 fps (200/200); background (251, 253, 250).
* Parameters: ``object1`` (always ``original_position`` left) and ``object2`` (always
  right), each with ``shape`` (circle, triangle, square, diamond, pentagon, hexagon; the two
  shapes always differ), ``size`` 60..140 and ``color`` (free RGB; pair distance 30.8..,
  58 clips under 40); ``arrow`` is ``original_left`` (4,947) or ``original_right`` (5,053).
  The v8 prompt names only the side (2 templates).
* Layout: both centred on y = 512 at x = 512 -/+ 0.625 (s1 + s2) (bbox centres, residual
  <= 1.4 px over 200 first frames; the gap between them is a quarter of their summed size).
* Shapes about the centre (``size`` = s): circle radius s; square axis-aligned, half side
  s; diamond a square on its corner, vertices at 0/90/180/270 deg at s; hexagon pointy top,
  circumradius s; pentagon point up, circumradius s; triangle equilateral with SIDE s, apex
  up, centred on its centroid (circumradius s / sqrt 3). Thin grey outline (G1 band).
* Motion: frames 0-9 hold; frames 10..49 both objects move at once along y = 512, each
  linearly to the other's start (x = x0 + (x1 - x0) (f - 10) / 39); they pass THROUGH each
  other, object2 drawn on top; hold from 49.
* Arrow: black, fades in linearly - opacity (f - 55) / 9 on frames 56..63 (median over the
  final arrow pixels of 8 clips: 0.104, 0.218, 0.332, 0.444, 0.559, 0.669, 0.783, 0.893),
  opaque from frame 64 to the end - below the object the parameter names, at that object's
  final x: tip at
  y = 512 + bottom + 0.4 s (bottom = the shape's lowest point: s for circle / square /
  diamond / hexagon, 0.809 s pentagon, s / (2 sqrt 3) triangle), length 0.8 s, a filled
  head 0.24 s wide and 0.24 s long, a 3 px shaft (measured on 50 clips, and on a 139 px
  square: tip 705.5, head base 739, tail 817).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-26"
FRAMES, FPS = 80, 16.0
MOVE_START, MOVE_END = 10, 49
ARROW_ON, ARROW_FULL = 56, 64  # first frame with the arrow; first opaque frame
BACKGROUND = (251, 253, 250)
ARROW_RGB = (0, 0, 0)
SPACING = 0.625  # half the centre distance per unit of summed size
ARROW_GAP, ARROW_LEN, HEAD = 0.4, 0.8, 0.24
SHAFT_PX = 3.0
SHAPES = ("circle", "triangle", "square", "diamond", "pentagon", "hexagon")


def _ngon(n: int, r: float, start_deg: float) -> list[list[float]]:
    out = []
    for k in range(n):
        a = math.radians(start_deg + k * 360.0 / n)
        out.append([round(r * math.cos(a), 4), round(-r * math.sin(a), 4)])
    return out


def outline(shape: str, s: float) -> list[list[float]]:
    """Local outline (canvas px, y down) about the shape's centre for size ``s``."""
    if shape == "circle":
        return _ngon(96, s, 0.0)
    if shape == "square":
        return [[-s, -s], [s, -s], [s, s], [-s, s]]
    if shape == "diamond":
        return _ngon(4, s, 90.0)
    if shape == "hexagon":
        return _ngon(6, s, 90.0)
    if shape == "pentagon":
        return _ngon(5, s, 90.0)
    if shape == "triangle":
        return _ngon(3, s / math.sqrt(3), 90.0)
    raise ValueError(f"unknown G-26 shape {shape!r}")


def bottom(shape: str, s: float) -> float:
    """Distance from the centre to the shape's lowest point."""
    if shape == "pentagon":
        return s * math.cos(math.radians(36))
    if shape == "triangle":
        return s / (2 * math.sqrt(3))
    return s


def geom(shape: str, s: float) -> Geom:
    """Raster geometry of one object."""
    if shape == "circle":
        return Geom("circle", {"r": float(s)})
    return Geom("poly", {"points": outline(shape, s)})


def arrow_points(s: float) -> list[list[float]]:
    """Arrow outline relative to its tip (y down): head 0.24 s, total length 0.8 s."""
    h, w, ln, sh = HEAD * s, HEAD * s / 2, ARROW_LEN * s, SHAFT_PX / 2
    return [[0.0, 0.0], [w, h], [sh, h], [sh, ln], [-sh, ln], [-sh, h], [-w, h]]


def positions(s1: float, s2: float) -> tuple[float, float]:
    """Start x of object1 (left) and object2 (right)."""
    d = SPACING * (s1 + s2)
    return 512.0 - d, 512.0 + d


def progress(f: int) -> float:
    """Fraction of the swap done on frame ``f``."""
    return min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def arrow_alpha(f: int) -> float:
    """Opacity of the arrow on frame ``f`` (linear fade-in from ``ARROW_ON``)."""
    return min(max((f - ARROW_ON + 1) / (ARROW_FULL - ARROW_ON + 1), 0.0), 1.0)


def arrow_state(x: float, tip: float, f: int) -> dict:
    """Arrow track state: hidden before ``ARROW_ON``, composited while it fades in."""
    a = arrow_alpha(f)
    if a <= 0:
        return state(x, tip, visible=False)
    if a < 1:
        return state(x, tip, visible=True, alpha=round(a, 4))
    return state(x, tip, visible=True)


def arrow_entity(target: dict, x: float) -> Entity:
    """The arrow under the object ``target`` (parameters) standing at ``x`` after the swap."""
    s = float(target["size"])
    tip = 512.0 + bottom(target["shape"], s) + ARROW_GAP * s
    return Entity(
        "arrow",
        "arrow",
        "task",
        Geom("poly", {"points": arrow_points(s)}),
        ARROW_RGB,
        [arrow_state(x, tip, f) for f in range(FRAMES)],
        answer_dependent=True,
        attrs={"tip": [x, tip], "length": ARROW_LEN * s, "head": HEAD * s},
    )


def build(clip: SourceClip, arrow: str | None = None) -> TaskRecord:
    """Build the G-26 record (``arrow`` overrides the parameter, for answer controls)."""
    p = clip.parameters
    o1, o2 = p["object1"], p["object2"]
    s1, s2 = float(o1["size"]), float(o2["size"])
    xl, xr = positions(s1, s2)
    ents = []
    for eid, o, x0, x1 in (("object1", o1, xl, xr), ("object2", o2, xr, xl)):
        ents.append(
            Entity(
                eid,
                f"{o['shape']}_object",
                "task",
                geom(o["shape"], float(o["size"])),
                tuple(int(v) for v in o["color"]),
                [state(x0 + (x1 - x0) * progress(f), 512.0) for f in range(FRAMES)],
                attrs={
                    "shape": o["shape"],
                    "size": float(o["size"]),
                    "original_position": o["original_position"],
                    "start_x": x0,
                    "end_x": x1,
                    # While object1 passes under object2 its visible remainder can be a thin
                    # sliver inside its own outline band (G-3 precedent).
                    "g1_skip_outline_sliver": eid == "object1",
                },
            )
        )
    which = arrow or p["arrow"]
    target, x_end = (o1, xr) if which == "original_left" else (o2, xl)
    ents.append(arrow_entity(target, x_end))
    flags = ["near_colours"] if math.dist(o1["color"], o2["color"]) < 40 else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "arrow": which,
            "target": "object1" if which == "original_left" else "object2",
            "arrow_x": x_end,
        },
        background=BACKGROUND,
        scene={"move_start": MOVE_START, "move_end": MOVE_END, "arrow_on": ARROW_ON,
               "arrow_full": ARROW_FULL,
               "x_left": xl, "x_right": xr},  # fmt: skip
        events=[
            {"frame": MOVE_START, "type": "swap_start"},
            {"frame": 30, "type": "passing"},
            {"frame": MOVE_END, "type": "swapped"},
            {"frame": ARROW_ON, "type": "arrow_on"},
            {"frame": ARROW_FULL, "type": "arrow"},
        ],
        flags=flags,
    )
