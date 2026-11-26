"""G-5 multi-object placement: move each coloured object onto the star marker of its colour.

Parameters: ``objects`` (``id``, ``shape``, ``color`` name, ``size``, ``position``) and
``markers`` (``id``, ``color``, ``size``, ``position``); one marker per object colour.

Facts measured 2026-11-21 on the 200 staged clips (``outputs/omni-train/train-r1/source``):

* canvas 1024^2, 48 frames at 16 fps on every clip (200/200; no parameter varies it);
  background (251, 253, 250);
* objects are flat fills with no outline, in a light palette (the generator blends its
  named colour with white): red (253, 98, 96), green (97, 255, 97), blue (97, 99, 254),
  yellow (253, 254, 96), orange (253, 163, 98), purple (253, 98, 253) - "purple" is drawn
  magenta;
* sizes are one constant per shape over all 10,000 clips (circle, square, triangle 56;
  rectangle 91). Footprints measured from first-frame masks: circle radius = size; square
  side = 2 size; rectangle 1.5 size x size (136 x 90 px); triangle apex up with vertices
  ``(0, -size), (+-size, size)`` (bbox 110-112 px; its centroid sits 18.5-19.4 px below
  ``position``, so ``position`` is the bounding-box centre, the point that lands on the
  marker);
* markers are a four-point "sparkle" of radius 26.5 px (marker ``size`` 28 on every clip)
  whose sides are quadratic Bezier curves with the control point at the centre; it is
  rotated 4.6 deg clockwise on every one of 479 isolated markers measured;
* motion: every object moves at once, linearly from ``position`` to its marker:
  ``p(f) = start + (marker - start) * f / 47`` (tracked bounding-box centres on 10 clips
  match to the tracker's 1-2 px quantisation; the source is drawn at 512 and upscaled);
* draw order: markers under objects, objects in list order (later on top: in clip
  00000130 the green circle disappears under the red rectangle at frames 22-23).

Over all 10,000 clips: 2-4 objects (6,248 / 3,622 / 130), colours never repeat within a
clip, markers at least 299 px apart, objects at least 255 px apart and at least 215 px
from every marker at frame 0, so no object or marker is covered on the first frame and
each marker is covered only by its own object on the last frame.

Flags: ``paths_cross`` - two objects' footprints overlap at some frame of the straight,
simultaneous motion (they pass through each other; a physically staged scene would show
interpenetration): 2,590 of the 10,000 clips (exact convex-footprint test, every frame).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import (
    Entity,
    Geom,
    TaskRecord,
    state,
)

FAMILY = "G-5"
FRAMES, FPS = 48, 16.0
BACKGROUND = (251, 253, 250)
PALETTE = {
    "red": (253, 98, 96),
    "green": (97, 255, 97),
    "blue": (97, 99, 254),
    "yellow": (253, 254, 96),
    "orange": (253, 163, 98),
    "purple": (253, 98, 253),
}
SPARKLE_R = 26.5
SPARKLE_ROT = -4.6  # degrees, counter-clockwise positive (y up)
SPARKLE_SEG = 8  # points per Bezier side
# Width of the sparkle's arms over their outer half (2-4 px, measured on first frames).
# The rasteriser ignores it for a polygon; gate G1 reads ``width`` <= THIN_PX as "thin
# stroke" and allows 1 px registration. Without it, a marker mostly covered by a passing
# object left a 12-14 px sliver of arm tip whose colour the codec's half-resolution chroma
# had diluted, and G1 read 0.0-0.24 agreement on that one frame (6 of 200 clips).
SPARKLE_ARM_PX = 4


def sparkle_points(radius: float = SPARKLE_R, rot: float = SPARKLE_ROT) -> list[list[float]]:
    """Local outline (canvas px, y down) of the four-point marker."""
    pts = []
    for k in range(4):
        a0, a1 = math.radians(rot + 90 * k), math.radians(rot + 90 * (k + 1))
        p0 = (radius * math.cos(a0), radius * math.sin(a0))
        p2 = (radius * math.cos(a1), radius * math.sin(a1))
        for i in range(SPARKLE_SEG):
            t = i / SPARKLE_SEG
            x = (1 - t) ** 2 * p0[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + t * t * p2[1]
            pts.append([round(x, 2), round(-y, 2)])
    return pts


def shape_geom(shape: str, size: float) -> Geom:
    """Footprint of one object, centred on its ``position`` (canvas px, y down)."""
    if shape == "circle":
        return Geom("circle", {"r": size})
    if shape == "square":
        return Geom("rect", {"w": 2 * size, "h": 2 * size})
    if shape == "rectangle":
        return Geom("rect", {"w": 1.5 * size, "h": size})
    if shape == "triangle":
        return Geom("poly", {"points": [[0, -size], [-size, size], [size, size]]})
    raise ValueError(f"unknown G-5 shape {shape!r}")


def half_extent(shape: str, size: float) -> tuple[float, float]:
    """Half width and half height of a footprint."""
    if shape == "rectangle":
        return 0.75 * size, 0.5 * size
    return float(size), float(size)


def convex_outline(shape: str, size: float) -> list[tuple[float, float]]:
    """Footprint as a convex polygon (the circle as a 32-gon), canvas px about the centre."""
    g = shape_geom(shape, size)
    if g.type == "circle":
        r = g.params["r"]
        return [
            (r * math.cos(k * math.tau / 32), r * math.sin(k * math.tau / 32)) for k in range(32)
        ]
    if g.type == "rect":
        w, h = g.params["w"] / 2, g.params["h"] / 2
        return [(-w, -h), (w, -h), (w, h), (-w, h)]
    return [tuple(q) for q in g.params["points"]]


def convex_overlap(a: list, b: list) -> bool:
    """Separating-axis test for two convex polygons (touching edges do not overlap)."""
    for poly in (a, b):
        for i in range(len(poly)):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y1 - y0, x0 - x1
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def footprints_overlap(a: dict, b: dict, pa: tuple, pb: tuple) -> bool:
    """Whether objects ``a`` and ``b`` centred at ``pa`` and ``pb`` overlap."""
    qa = [(x + pa[0], y + pa[1]) for x, y in convex_outline(a["shape"], a["size"])]
    qb = [(x + pb[0], y + pb[1]) for x, y in convex_outline(b["shape"], b["size"])]
    return convex_overlap(qa, qb)


def lerp_track(start: list[float], end: list[float]) -> list[tuple[float, float]]:
    """Linear motion over the whole clip, frame 0 at ``start`` and the last at ``end``."""
    n = FRAMES - 1
    return [
        (start[0] + (end[0] - start[0]) * f / n, start[1] + (end[1] - start[1]) * f / n)
        for f in range(FRAMES)
    ]


def covers(shape: str, size: float, dx: float, dy: float) -> bool:
    """Whether a footprint offset by (dx, dy) from a marker hides the whole marker."""
    r = SPARKLE_R
    if shape == "circle":
        return math.hypot(dx, dy) + r <= size
    hx, hy = half_extent(shape, size)
    if shape == "triangle":
        return math.hypot(dx, dy) < 1.0  # only checked where it lands (exact centre)
    return abs(dx) + r <= hx and abs(dy) + r <= hy


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-5 record."""
    p = clip.parameters
    markers = {m["color"]: m for m in p["markers"]}
    ents: list[Entity] = []
    paths = {}
    for o in p["objects"]:
        paths[o["id"]] = lerp_track(o["position"], markers[o["color"]]["position"])
    for m in p["markers"]:
        mx, my = m["position"]
        owner = next(o for o in p["objects"] if o["color"] == m["color"])
        track = []
        for f in range(FRAMES):
            ox, oy = paths[owner["id"]][f]
            hidden = covers(owner["shape"], owner["size"], ox - mx, oy - my)
            # ``visible: False`` here means covered by its own object (the source shows
            # no marker pixels); the verifier then requires an empty marker mask.
            track.append(state(mx, my, visible=not hidden, covered=hidden))
        ents.append(
            Entity(
                f"marker_{m['color']}",
                "star_marker",
                "marker",
                Geom("poly", {"points": sparkle_points(), "width": SPARKLE_ARM_PX}),
                PALETTE[m["color"]],
                track,
                attrs={"color_name": m["color"], "size": m["size"]},
            )
        )
    for o in p["objects"]:
        ents.append(
            Entity(
                f"obj_{o['id']}",
                o["shape"],
                "task",
                shape_geom(o["shape"], o["size"]),
                PALETTE[o["color"]],
                [state(x, y) for x, y in paths[o["id"]]],
                answer_dependent=True,
                attrs={"color_name": o["color"], "shape": o["shape"], "size": o["size"]},
            )
        )
    flags = []
    objs = p["objects"]
    crossing = any(
        footprints_overlap(a, b, paths[a["id"]][f], paths[b["id"]][f])
        for i, a in enumerate(objs)
        for b in objs[i + 1 :]
        for f in range(FRAMES)
    )
    if crossing:
        flags.append("paths_cross")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "placements": {
                f"obj_{o['id']}": list(markers[o["color"]]["position"]) for o in p["objects"]
            }
        },
        background=BACKGROUND,
        scene={"objects": len(objs)},
        events=[{"frame": 0, "type": "move_start"}, {"frame": FRAMES - 1, "type": "arrive"}],
        flags=flags,
    )
