"""G-4 identify objects: outline every object of the asked kind (by shape, colour or both).

Parameters (all 10,000 clips): ``objects`` (3-8; ``shape`` in circle / square / rectangle /
triangle / pentagon / hexagon, ``color`` in red / orange / yellow / green / blue, ``size`` 80-120,
``position`` = ``[x, y]``, ``is_target``), ``target_criteria`` (``shape``, ``color``, ``focus`` =
shape 3,552 / color 3,394 / both 3,054), ``type`` and ``outline_color`` (blue (0, 0, 255) 7,330,
green (0, 180, 0) 2,204, red 323, yellow 109, orange (255, 165, 0) 34). Nothing moves.

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source/G-4``;
first-frame masks, outline-band signed distances and per-frame blend weights):

* 50 frames at 16 fps on 200/200; background (251, 253, 250);
* objects are flat fills in the light palette of the VBVR shape generators (G-5): red
  (253, 98, 96), orange (253, 163, 98), yellow (253, 254, 96), green (97, 255, 97), blue
  (97, 99, 254); first-frame masks of 1,133 objects give the footprints (``s`` = ``size``):
  circle diameter ``s``; square ``s`` x ``s``; rectangle ``(s + 15)`` x ``s`` (least squares
  over 110 rectangles: width 1.007 s + 14.6, height 1.012 s - 1.5, residual <= 1.7 px);
  triangle, pentagon (vertex up) and hexagon (vertex right, flat top) regular with
  circumradius ``s / 2`` centred on ``position`` (triangle centroid at ``position``: bbox
  0.837 x 0.730 s; pentagon 0.933 x 0.891 s; hexagon 0.983 x 0.856 s);
* the video is a dissolve from the first picture to the outlined picture:
  ``t = clamp((f - 10) / 29, 0, 1)`` (blend weight measured in the outline band of 30 clips:
  0.034 max on frame 11, 0.997 on frame 39, flat before 11 and after 39);
* the outline is a 10 px band **inside** each target's own boundary (the PIL ``width``
  convention; signed distance to the boundary -10 .. -1 px on every shape), in
  ``outline_color``;
* every outlined object is an object of the asked kind and every asked object is outlined
  (200/200 clips under G1, plus the answer controls of ``scripts/blender_train/
  g4_answer_control.py``);
* **target rectangles are redrawn in the outlined picture**: the outline is a
  ``(s + 40)`` x ``s`` frame (least squares width 1.012 s + 38.4) and the fill on top of it a
  ``(1.5 s - 20)`` x ``(s - 20)`` rectangle (1.493 s - 20.3, 0.999 s - 20.8; residuals
  <= 1.5 px), so the rectangle grows by up to 24 px across and its side outline is hidden
  under the fill when ``s`` is large.

Source-defect register (plan 5.3, D6), counted over all 10,000 clips:

* ``is_target_label`` - 4,644 clips: ``is_target`` marks only the generator's seed object(s);
  the prompt asks for every object of the kind and the video outlines all of them (shape
  focus 2,330, colour focus 2,314; ``is_target`` is always a subset of the asked set). The
  clip agrees with its own prompt, so the answer is the asked set; nothing is re-solved.
* ``rectangle_target_resized`` - 2,260 clips (``REGISTER`` below): the outlined picture
  redraws every target rectangle wider and shorter, which contradicts the prompt's "keep all
  objects unchanged in their shape, color, size, and position". Re-solved under the stated
  rule (D6): :func:`build` keeps the rectangle as it was and outlines it in place, like every
  other shape; :func:`g1_record` keeps the source's redraw so gate G1 tests the drawing and
  timing model against the video on every clip. 0 excluded.
* ``outline_matches_target_colour`` - 14 clips with a blue outline on blue targets. The
  band is still visible in the source (139 RGB from the fill) and in the natural design (a
  lit ring outside the object); kept, flagged.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-4"
FRAMES, FPS = 50, 16.0
BACKGROUND = (251, 253, 250)
PALETTE = {
    "red": (253, 98, 96),
    "orange": (253, 163, 98),
    "yellow": (253, 254, 96),
    "green": (97, 255, 97),
    "blue": (97, 99, 254),
}
OUTLINE_NAMES = {
    (0, 0, 255): "blue",
    (0, 180, 0): "green",
    (255, 0, 0): "red",
    (255, 255, 0): "yellow",
    (255, 165, 0): "orange",
}
SHAPES = ("circle", "square", "rectangle", "triangle", "pentagon", "hexagon")
RECT_EXTRA = 15.0  # rectangle width = size + RECT_EXTRA, height = size
BAND = 10.0  # outline band width, inside the boundary
FADE_START, FADE_END = 10, 39  # dissolve weight t = (f - 10) / 29, clamped
# Outlined-picture redraw of a target rectangle (source only, g1_record).
RESIZED_FRAME_EXTRA = 40.0  # frame outer width = size + 40, height = size
RESIZED_FILL = (1.5, -20.0, -20.0)  # fill width = 1.5 size - 20, height = size - 20
# Register over all 10,000 clips (``tests/blender_train/test_g4.py`` recounts on the cache).
REGISTER = {
    "is_target_label": 4644,
    "rectangle_target_resized": 2260,
    "outline_matches_target_colour": 14,
}


def fade(f: int) -> float:
    """Weight of the outlined picture on frame ``f``."""
    return max(0.0, min(1.0, (f - FADE_START) / (FADE_END - FADE_START)))


def _regular(n: int, r: float, phase_deg: float) -> list[list[float]]:
    """Regular polygon of circumradius ``r``, first vertex at ``phase_deg`` (y down)."""
    out = []
    for k in range(n):
        a = math.radians(phase_deg + 360.0 * k / n)
        out.append([round(r * math.cos(a), 3), round(-r * math.sin(a), 3)])
    return out


POLY = {"triangle": (3, 90.0), "pentagon": (5, 90.0), "hexagon": (6, 0.0)}


def outline_points(shape: str, size: float) -> list[list[float]]:
    """The object's boundary as a polygon (local canvas px, y down); circles as a 64-gon."""
    r = size / 2
    if shape == "circle":
        return _regular(64, r, 0.0)
    if shape == "square":
        return [[-r, -r], [r, -r], [r, r], [-r, r]]
    if shape == "rectangle":
        w = (size + RECT_EXTRA) / 2
        return [[-w, -r], [w, -r], [w, r], [-w, r]]
    n, ph = POLY[shape]
    return _regular(n, r, ph)


def shape_geom(shape: str, size: float) -> Geom:
    """Footprint of one object centred on its ``position``."""
    if shape == "circle":
        return Geom("circle", {"r": size / 2})
    if shape == "square":
        return Geom("rect", {"w": size, "h": size})
    if shape == "rectangle":
        return Geom("rect", {"w": size + RECT_EXTRA, "h": size})
    return Geom("poly", {"points": outline_points(shape, size)})


def _inset(points: list[list[float]], d: float) -> list[list[float]]:
    """A convex polygon (y down, any winding) moved ``d`` px inwards along every edge."""
    n = len(points)
    cx = sum(p[0] for p in points) / n
    cy = sum(p[1] for p in points) / n
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        nx, ny = -ey / ln, ex / ln
        if (cx - x0) * nx + (cy - y0) * ny < 0:  # point the normal inwards
            nx, ny = -nx, -ny
        lines.append((x0 + nx * d, y0 + ny * d, ex, ey))
    out = []
    for i in range(n):
        ax, ay, adx, ady = lines[i - 1]
        bx, by, bdx, bdy = lines[i]
        den = adx * bdy - ady * bdx
        t = ((bx - ax) * bdy - (by - ay) * bdx) / den
        out.append([round(ax + adx * t, 3), round(ay + ady * t, 3)])
    return out


def band_points(outer: list[list[float]], width: float = BAND) -> list[list[float]]:
    """A closed band (outer boundary minus its ``width`` inset) as one keyhole polygon.

    The rasteriser fills a single polygon, so the band is the outer loop followed by the
    inner loop in the opposite direction, joined by a zero-width slit at vertex 0.
    """
    inner = _inset(outer, width)
    return [*outer, outer[0], inner[0], *reversed(inner[1:]), inner[0]]


def outline_geom(shape: str, size: float) -> Geom:
    """The 10 px band inside the object's boundary (the source's outline)."""
    if shape == "circle":
        return Geom("ring", {"r": size / 2, "width": BAND})
    return Geom("poly", {"points": band_points(outline_points(shape, size))})


def asked(o: dict, criteria: dict) -> bool:
    """Whether an object is of the asked kind."""
    by_shape = o["shape"] == criteria["shape"]
    by_colour = o["color"] == criteria["color"]
    return {"shape": by_shape, "color": by_colour}.get(criteria["focus"], by_shape and by_colour)


def outline_name(rgb: list[int]) -> str:
    """Colour name of ``outline_color``."""
    return OUTLINE_NAMES[tuple(int(v) for v in rgb)]


def _fade_track(x: float, y: float, after: bool) -> list[dict]:
    """A dissolve layer's track: weight ``t`` for the outlined picture, ``1 - t`` before."""
    out = []
    for f in range(FRAMES):
        t = fade(f)
        a = t if after else 1.0 - t
        out.append(state(x, y, alpha=round(a, 4), xfade_t=round(t, 4), visible=a > 0.0))
    return out


def _record(clip: SourceClip, follow_source: bool) -> TaskRecord:
    p = clip.parameters
    crit = p["target_criteria"]
    ring = tuple(int(v) for v in p["outline_color"])
    objs = p["objects"]
    targets = [i for i, o in enumerate(objs) if asked(o, crit)]
    if not targets:
        raise ValueError(f"{clip.clip_id}: no object of the asked kind")
    resized = follow_source and any(objs[i]["shape"] == "rectangle" for i in targets)
    ents: list[Entity] = []
    for i, o in enumerate(objs):
        x, y = float(o["position"][0]), float(o["position"][1])
        attrs = {"shape": o["shape"], "color_name": o["color"], "size": o["size"],
                 "target": i in targets, "is_target": bool(o["is_target"])}  # fmt: skip
        if resized and i in targets and o["shape"] == "rectangle":
            # Source only: the outlined picture redraws this rectangle (module docstring).
            track = _fade_track(x, y, after=False)
            attrs["xfade"] = "before"
        else:
            track = constant_track(FRAMES, x=x, y=y)
        ents.append(
            Entity(f"obj_{i}", o["shape"], "task", shape_geom(o["shape"], o["size"]),
                   PALETTE[o["color"]], track, answer_dependent=False, attrs=attrs)
        )  # fmt: skip
    for i in targets:
        o = objs[i]
        x, y = float(o["position"][0]), float(o["position"][1])
        s = float(o["size"])
        if resized and o["shape"] == "rectangle":
            fw = s + RESIZED_FRAME_EXTRA
            frame = [[-fw / 2, -s / 2], [fw / 2, -s / 2], [fw / 2, s / 2], [-fw / 2, s / 2]]
            ka, kb, kc = RESIZED_FILL
            ents.append(
                Entity(f"outline_{i}", "outline_band", "task",
                       Geom("poly", {"points": band_points(frame)}), ring,
                       _fade_track(x, y, after=True), answer_dependent=True,
                       attrs={"target": f"obj_{i}", "xfade": "after"})
            )  # fmt: skip
            ents.append(
                Entity(f"redraw_{i}", "rectangle", "task",
                       Geom("rect", {"w": ka * s + kb, "h": s + kc}), PALETTE[o["color"]],
                       _fade_track(x, y, after=True),
                       attrs={"target": f"obj_{i}", "xfade": "after", "part_of": f"obj_{i}"})
            )  # fmt: skip
            continue
        track = []
        for f in range(FRAMES):
            t = fade(f)
            extra = {"alpha": round(t, 4), "visible": t > 0.0}
            if resized:
                extra["xfade_t"] = round(t, 4)
            track.append(state(x, y, **extra))
        attrs = {"target": f"obj_{i}"}
        if resized:
            attrs["xfade"] = "after"
        ents.append(
            Entity(f"outline_{i}", "outline_band", "task", outline_geom(o["shape"], s), ring,
                   track, answer_dependent=True, attrs=attrs)
        )  # fmt: skip
    flags = []
    if [asked(o, crit) for o in objs] != [bool(o["is_target"]) for o in objs]:
        flags.append("is_target_label")
    if any(objs[i]["shape"] == "rectangle" for i in targets):
        flags.append("rectangle_target_resized")
    if any(objs[i]["color"] == outline_name(ring) for i in targets):
        flags.append("outline_matches_target_colour")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"targets": [f"obj_{i}" for i in targets], "outline_color": outline_name(ring)},
        background=BACKGROUND,
        scene={"criteria": dict(crit), "outline_rgb": list(ring), "objects": len(objs)},
        events=[
            {"frame": FADE_START + 1, "type": "outline_on"},
            {"frame": FADE_END, "type": "outline_full"},
        ],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: every object unchanged, the asked ones outlined in place."""
    return _record(clip, follow_source=False)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (target rectangles redrawn), for gate G1."""
    return _record(clip, follow_source=True)
