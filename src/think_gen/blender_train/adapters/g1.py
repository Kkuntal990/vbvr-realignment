"""G-1 object trajectory: move one filled shape onto its dashed outline in a straight line.

Parameters: ``start_pos`` and ``end_pos`` (canvas px, centres), ``ball_color`` (``#RRGGBB``)
and ``shape`` (circle / square / triangle / diamond). No size parameter: every shape has one
fixed size.

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source/G-1``):

* canvas 1024^2, 64 frames at 16 fps on every clip (200/200); background (251, 253, 250);
* geometry (IoU against first-frame masks incl. the 1 px dark edge, 8 clips per shape:
  0.994-0.998): circle radius 70; square half-side 70; diamond = square on its corner,
  vertices at 84 px on the axes; triangle equilateral, apex up, circumradius 84 about
  ``start_pos`` (the position is the triangle's centroid, measured 200/200 by tracking);
* the target is the same footprint at ``end_pos`` drawn as a black dashed outline, 3 px
  wide. Polygons: each edge is dashed from its first vertex, vertices in screen-clockwise
  order starting at the top (square: top-left), dash 5 px (6 px drawn) every 10 px
  (square and diamond reproduce the source pixels exactly, IoU 1.000; triangle 0.883).
  Circle: 43 = int(2 pi 70 / 10) PIL arcs of the radius-70 box, each 180/43 deg long,
  starting at 0 deg every 360/43 deg (IoU 1.000 with PIL's own arc); the record draws each
  arc as three chords (IoU 0.63 with the arcs, the rest is G1's 1 px stroke tolerance);
* motion (tracked centroids, 12 clips, every frame): the object holds frames 0-15, moves at
  constant speed ``p(f) = (f - 15) / 32`` and arrives on frame 47, then holds to frame 63;
  the path is straight (largest perpendicular deviation 1.2 px). The object is drawn over
  the outline.

Over all 10,000 clips: centres in 80-944 on both axes, start-to-target distance 358-1141 px
(so the object never overlaps its target on the first frame), colours with every channel in
50-200, shapes balanced (circle 2,531 / square 2,529 / triangle 2,474 / diamond 2,466), one
v8 prompt text for every clip. No source defect found.

Flag ``partly_off_canvas`` (not a defect of the task): a footprint reaches past the canvas
edge at the start or the target (centre within 84 px of an edge); the source crops it.
221 of 10,000 clips. The natural design keeps the whole field in frame, so nothing is cut.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, rgb, state

FAMILY = "G-1"
FRAMES, FPS = 64, 16.0
MOVE_START, MOVE_FRAMES = 15, 32  # last still frame, frames of motion (arrives on frame 47)
BACKGROUND = (251, 253, 250)
OUTLINE = (0, 0, 0)
OUTLINE_W = 3.0
DASH, PERIOD = 5.0, 10.0
CIRCLE_R = 70.0
SQUARE_H = 70.0
CORNER_R = 84.0  # diamond vertices and triangle circumradius
CIRCLE_DASHES = 43
CHORDS_PER_ARC = 3
GLYPH_MAX_PX = 60  # largest footprint mismatch blob (px at 1024^2) G1 accepts


def footprint(shape: str) -> list[list[float]]:
    """Polygon footprint about the centre (canvas px, y down), first vertex at the top,
    screen-clockwise - the generator's edge order. Empty for the circle."""
    if shape == "square":
        h = SQUARE_H
        return [[-h, -h], [h, -h], [h, h], [-h, h]]
    if shape == "diamond":
        r = CORNER_R
        return [[0.0, -r], [r, 0.0], [0.0, r], [-r, 0.0]]
    if shape == "triangle":
        r = CORNER_R
        c = r * math.sqrt(3) / 2
        return [[0.0, -r], [round(c, 3), r / 2], [round(-c, 3), r / 2]]
    if shape == "circle":
        return []
    raise ValueError(f"unknown G-1 shape {shape!r}")


def shape_geom(shape: str) -> Geom:
    """Filled footprint of the moving object."""
    if shape == "circle":
        return Geom("circle", {"r": CIRCLE_R})
    return Geom("poly", {"points": footprint(shape)})


def half_extent(shape: str) -> float:
    """Largest distance of the footprint from its centre along x or y."""
    return CIRCLE_R if shape in ("circle", "square") else CORNER_R


def dash_segments(shape: str) -> list[list[list[float]]]:
    """The source's dashes as straight segments ``[[x0, y0], [x1, y1]]`` about the centre.

    Polygon edges are dashed from their first vertex: a dash covers ``[t, t + DASH]`` along
    the edge for ``t = 0, PERIOD, ...`` below the edge length. Circle dashes are the 43
    arcs of the generator, each split into ``CHORDS_PER_ARC`` chords on the stroke's centre
    radius (PIL draws an arc of width 3 inside its box: radii 67-70).
    """
    out: list[list[list[float]]] = []
    if shape == "circle":
        rc = CIRCLE_R - 1.0
        step = 2 * math.pi / CIRCLE_DASHES
        for i in range(CIRCLE_DASHES):
            a0 = i * step
            pts = [
                (
                    rc * math.cos(a0 + 0.5 * step * k / CHORDS_PER_ARC),
                    rc * math.sin(a0 + 0.5 * step * k / CHORDS_PER_ARC),
                )
                for k in range(CHORDS_PER_ARC + 1)
            ]
            for k in range(CHORDS_PER_ARC):
                out.append([[round(v, 3) for v in pts[k]], [round(v, 3) for v in pts[k + 1]]])
        return out
    poly = footprint(shape)
    for i, (x0, y0) in enumerate(poly):
        x1, y1 = poly[(i + 1) % len(poly)]
        length = math.hypot(x1 - x0, y1 - y0)
        t = 0.0
        while t < length:
            t1 = min(t + DASH, length)
            out.append(
                [
                    [round(x0 + (x1 - x0) * t / length, 3), round(y0 + (y1 - y0) * t / length, 3)],
                    [
                        round(x0 + (x1 - x0) * t1 / length, 3),
                        round(y0 + (y1 - y0) * t1 / length, 3),
                    ],
                ]
            )
            t += PERIOD
    return out


def progress(frame: int) -> float:
    """Fraction of the path covered on ``frame``."""
    return min(max((frame - MOVE_START) / MOVE_FRAMES, 0.0), 1.0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-1 record."""
    p = clip.parameters
    shape = p["shape"]
    sx, sy = (float(v) for v in p["start_pos"])
    ex, ey = (float(v) for v in p["end_pos"])
    track = []
    for f in range(FRAMES):
        u = progress(f)
        track.append(state(sx + (ex - sx) * u, sy + (ey - sy) * u))
    target = Entity(
        "target",
        "dashed_outline",
        "marker",
        Geom("outline", {"points": [], "loops": dash_segments(shape), "width": OUTLINE_W}),
        OUTLINE,
        constant_track(FRAMES, x=ex, y=ey),
        attrs={"shape": shape},
    )
    obj = Entity(
        "object",
        shape,
        "task",
        shape_geom(shape),
        rgb(p["ball_color"]),
        track,
        answer_dependent=True,
        # Opt-in G1 shape check (gate_g1.glyph_mismatch): agreement and the unexplained-blob
        # check accepted a square drawn where the source has a circle (the circle fills 79 %
        # of the square; family control ``wrong_shape``, 30 of 40 clips passed). The filled
        # footprint is compared with the source pixels of its colour instead.
        attrs={"shape": shape, "color_hex": p["ball_color"], "g1_glyph_max_px": GLYPH_MAX_PX},
    )
    flags = []
    h = half_extent(shape)
    if any(v - h < 0 or v + h > 1024 for v in (sx, sy, ex, ey)):
        flags.append("partly_off_canvas")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=[target, obj],
        answer={"final_pos": [ex, ey]},
        background=BACKGROUND,
        scene={
            # Opt-in: colours are mid-tones (channels 50-200), so the RGB inverse of the recolor
            # control can land within the colour tolerance of the original (1 of 20 controls
            # passed); the farthest RGB-cube corner is always far away.
            "g1_recolor_corner": True,
            "shape": shape,
            "start": [sx, sy],
            "end": [ex, ey],
            "distance": round(math.hypot(ex - sx, ey - sy), 2),
        },
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_START + MOVE_FRAMES, "type": "arrive"},
        ],
        flags=flags,
    )
