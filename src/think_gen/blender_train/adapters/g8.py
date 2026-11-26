"""G-8 track object movement: the bordered object slides horizontally under the starred one.

Parameters: ``objects`` (``x``, ``y``, ``size``, ``shape``, ``color`` RGB, ``is_target``,
``is_tracked``) and ``target_x`` / ``target_y``. Over all 10,000 clips the target (red star)
is always ``objects[0]`` and the tracked object (green border) always ``objects[1]``;
``target_x`` equals the target's x and ``target_y`` the tracked object's y, so the motion
is purely horizontal; the tracked object always starts 180-279 px below the target. 4 or 5
objects (4,955 / 5,045), sizes 80-120, 100 RGB colours, ten shapes.

Facts measured 2026-11-21 on the 200 staged clips (``outputs/omni-train/train-r1/source``):

* canvas 1024^2, 60 frames at 16 fps on every clip; background (251, 253, 250);
* every shape is a flat fill of its parameter colour with a ~2 px black outline. Footprints
  from first-frame masks of isolated objects (fill extent / size, outline excluded):
  ``size`` is the circumradius of the polygons and half the width of circle and square.
  circle radius 0.5 s; square side s; rectangle 1.5 s x s; triangle, pentagon, hexagon
  (pointy top) regular with a vertex up; heptagon regular with a vertex pointing right;
  octagon regular with flat top (vertex at 22.5 deg); star five-pointed, outer s, inner
  0.40 s (IoU 0.975 against 27 isolated stars); "diamond" is a regular 4-gon of
  circumradius s with vertices at 45 deg, i.e. an axis-aligned square of side 1.41 s (the
  generator never draws a rhombus);
* the tracked object carries a green (0, 199, 0) border: its own shape drawn at 1.1 x
  ``size`` with a 4 px stroke inside that outline (radial green extents on 7 shapes: e.g.
  hexagon 103 vertices 110-114 / edges 95-100 px, circle 81 41-45 px, rectangle 117
  93-98 x 60-65 px; a first guess of a constant 4 px offset failed G1 on 131 of 200
  clips);
* the target carries a red (255, 0, 0) five-point star at its centre, outer radius 23 px,
  inner 0.45 of that (IoU 0.88 over 120 clips), the same size on every clip;
* draw order: objects in list order, then the red star and the green border over
  everything (with the border drawn in list order, G1 left 185-506 px unexplained where the
  mover passes under a later object - clips 00002196, 00003255; border last: 0 px);
* timing: frames 0-5 hold, then the tracked object moves at constant speed from its x to
  ``target_x`` reaching it on frame 54, then holds: ``x(f) = x0 + (tx - x0) *
  clamp((f - 5) / 49)`` (tracked centroids on 5 clips match to the 1-2 px quantisation of
  the source, which is drawn at 512 and upscaled).

Flags: ``diamond_drawn_as_square`` (the record keeps the drawn geometry); ``tiny_move``
when ``|target_x - x| < 25`` px (G1 cannot see the timing of such a move: a 12-frame
delay displaces the object under 6 px); ``objects_overlap`` (two footprints overlap at
rest; drawn over each other in the source, interpenetrating when staged) and
``mover_passes_through`` (the mover's swept footprint meets another object). Over all
10,000 clips: diamond 3,728, tiny_move 73, objects_overlap 917, mover_passes_through 683
(1,249 clips with either overlap).
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-8"
FRAMES, FPS = 60, 16.0
MOVE_START, MOVE_END = 5, 54
BACKGROUND = (251, 253, 250)
BORDER_COLOR = (0, 199, 0)
BORDER_SCALE, BORDER_WIDTH = 1.1, 4.0
STAR_COLOR = (255, 0, 0)
STAR_R, STAR_INNER = 23.0, 0.45
SHAPE_STAR_INNER = 0.40
TINY_MOVE = 25

# shape -> (vertex count, first vertex angle in degrees, counter-clockwise, y up)
REGULAR = {
    "triangle": (3, 90.0),
    "pentagon": (5, 90.0),
    "hexagon": (6, 90.0),
    "heptagon": (7, 0.0),
    "octagon": (8, 22.5),
    "diamond": (4, 45.0),
}


def regular(n: int, radius: float, start_deg: float) -> list[list[float]]:
    """Vertices of a regular polygon (canvas px, y down)."""
    out = []
    for i in range(n):
        a = math.radians(start_deg + 360.0 * i / n)
        out.append([round(radius * math.cos(a), 3), round(-radius * math.sin(a), 3)])
    return out


def star(outer: float, inner: float, points: int = 5) -> list[list[float]]:
    """A star with its first tip up (canvas px, y down)."""
    out = []
    for i in range(2 * points):
        a = math.radians(90.0 + 180.0 * i / points)
        r = outer if i % 2 == 0 else inner
        out.append([round(r * math.cos(a), 3), round(-r * math.sin(a), 3)])
    return out


def outline(shape: str, size: float) -> list[list[float]] | None:
    """Polygon of a shape (``None`` for the circle)."""
    if shape == "circle":
        return None
    if shape == "square":
        h = size / 2
        return [[-h, -h], [h, -h], [h, h], [-h, h]]
    if shape == "rectangle":
        w, h = 0.75 * size, 0.5 * size
        return [[-w, -h], [w, -h], [w, h], [-w, h]]
    if shape == "star":
        return star(size, SHAPE_STAR_INNER * size)
    if shape in REGULAR:
        n, a0 = REGULAR[shape]
        return regular(n, size, a0)
    raise ValueError(f"unknown G-8 shape {shape!r}")


def offset_polygon(points: list[list[float]], d: float) -> list[list[float]]:
    """Mitred outward offset of a simple polygon by ``d`` px."""
    n = len(points)
    area = sum(
        points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
        for i in range(n)
    )
    sign = 1.0 if area > 0 else -1.0  # outward normal side for this winding

    def normal(a: list[float], b: list[float]) -> tuple[float, float]:
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey)
        return sign * ey / ln, -sign * ex / ln

    out = []
    for i in range(n):
        n1 = normal(points[i - 1], points[i])
        n2 = normal(points[i], points[(i + 1) % n])
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        out.append(
            [
                round(points[i][0] + d * (n1[0] + n2[0]) / k, 3),
                round(points[i][1] + d * (n1[1] + n2[1]) / k, 3),
            ]
        )
    return out


def inradius(shape: str, size: float) -> float:
    """Distance from the centre to the outline straight down (canvas +y).

    Used by the design to anchor the target off its centre star. For the star this is the
    inner vertex that points down.
    """
    if shape in ("circle", "square", "rectangle"):
        return size / 2
    if shape == "star":
        return SHAPE_STAR_INNER * size
    n, _ = REGULAR[shape]
    return size * math.cos(math.pi / n)


def shape_geom(shape: str, size: float) -> Geom:
    """Fill footprint of a shape, centred on its ``x, y``."""
    pts = outline(shape, size)
    if pts is None:
        return Geom("circle", {"r": size / 2})
    return Geom("poly", {"points": pts})


def border_geom(shape: str, size: float) -> Geom:
    """The tracking border: the shape drawn at ``BORDER_SCALE`` x size, stroked inward.

    The record holds the stroke's centre line: the scaled outline offset inward by half the
    stroke width.
    """
    big = BORDER_SCALE * size
    pts = outline(shape, big)
    if pts is None:
        return Geom("ring", {"r": big / 2 - BORDER_WIDTH / 2, "width": BORDER_WIDTH})
    return Geom(
        "outline", {"points": offset_polygon(pts, -BORDER_WIDTH / 2), "width": BORDER_WIDTH}
    )


def progress(f: int) -> float:
    """Fraction of the move completed on frame ``f``."""
    return min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def footprint_mask(shape: str, size: float, x: float, y: float, k: float = 0.5) -> np.ndarray:
    """Fill footprint rasterised at ``k`` x canvas scale (for overlap flags)."""
    n = int(1024 * k)
    m = np.zeros((n, n), np.uint8)
    pts = outline(shape, size)
    if pts is None:
        cv2.circle(m, (round(x * k), round(y * k)), round(size / 2 * k), 1, -1)
    else:
        cv2.fillPoly(m, [np.round((np.array(pts) + [x, y]) * k).astype(np.int32)], 1)
    return m


def overlap_flags(p: dict) -> list[str]:
    """``objects_overlap`` (two footprints overlap at rest) and ``mover_passes_through``
    (the mover's swept footprint meets another object)."""
    obs = p["objects"]
    masks = [footprint_mask(o["shape"], o["size"], o["x"], o["y"]) for o in obs]
    flags = []
    if any((masks[i] & masks[j]).any() for i in range(len(obs)) for j in range(i + 1, len(obs))):
        flags.append("objects_overlap")
    i_m = next(i for i, o in enumerate(obs) if o["is_tracked"])
    m = obs[i_m]
    sweep = np.zeros_like(masks[0])
    for u in np.linspace(0.0, 1.0, 16):
        sweep |= footprint_mask(
            m["shape"], m["size"], m["x"] + (p["target_x"] - m["x"]) * u, m["y"]
        )
    if any((sweep & masks[j]).any() for j in range(len(obs)) if j != i_m):
        flags.append("mover_passes_through")
    return flags


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-8 record."""
    p = clip.parameters
    obs = p["objects"]
    target = next(o for o in obs if o["is_target"])
    tracked = next(o for o in obs if o["is_tracked"])
    x0, tx = tracked["x"], p["target_x"]
    xs = [x0 + (tx - x0) * progress(f) for f in range(FRAMES)]
    track = [state(x, tracked["y"]) for x in xs]
    ents: list[Entity] = []
    marks: list[Entity] = []  # drawn after every object (measured, see the docstring)
    for i, o in enumerate(obs):
        moving = o is tracked
        role = "task" if moving else ("marker" if o is target else "static")
        kind = "tracked_object" if moving else ("target_object" if o is target else "distractor")
        ents.append(
            Entity(
                f"obj_{i}",
                kind,
                role,
                shape_geom(o["shape"], o["size"]),
                tuple(o["color"]),
                track if moving else constant_track(FRAMES, x=o["x"], y=o["y"]),
                answer_dependent=moving,
                attrs={
                    "shape": o["shape"],
                    "size": o["size"],
                    "inradius": round(inradius(o["shape"], o["size"]), 3),
                },
            )
        )
        if moving:
            marks.append(
                Entity(
                    "border",
                    "tracking_border",
                    "task",
                    border_geom(o["shape"], o["size"]),
                    BORDER_COLOR,
                    [dict(s) for s in track],
                    answer_dependent=True,
                    attrs={"follows": f"obj_{i}"},
                )
            )
        if o is target:
            marks.insert(
                0,
                Entity(
                    "star",
                    "reference_star",
                    "marker",
                    Geom("poly", {"points": star(STAR_R, STAR_INNER * STAR_R)}),
                    STAR_COLOR,
                    constant_track(FRAMES, x=o["x"], y=o["y"]),
                    attrs={"on": f"obj_{i}"},
                ),
            )
    ents += marks
    flags = []
    if any(o["shape"] == "diamond" for o in obs):
        flags.append("diamond_drawn_as_square")
    if abs(tx - x0) < TINY_MOVE:
        flags.append("tiny_move")
    flags += overlap_flags(p)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"final_x": tx, "y": tracked["y"], "dx": tx - x0},
        background=BACKGROUND,
        scene={"objects": len(obs)},
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "arrive"},
        ],
        flags=flags,
    )
