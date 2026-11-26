"""G-11 handle object reappearance: one object leaves the frame and returns to the centre.

Parameters (all 10,000 clips, profiled 2026-11-23): ``direction`` (up 2,546 / down 2,508 /
left 2,476 / right 2,470), ``shape`` (10 classes: heptagon 1,071, triangle 1,061, hexagon
1,026, octagon 1,015, diamond 1,002, rectangle 996, square 978, pentagon 974, star 963,
circle 914), ``size`` 81..184 (every integer) and ``color`` (an RGB triple; 9,991 distinct).
Nothing else: the object always starts at the canvas centre (512, 512). The v8 prompt has
four variants, one per direction ("Move the object <dir> off-screen, then return along the
same path to the center.").

Measured from pixels (200 staged clips, ``outputs/blender-train-1m/source/G-11``):

* 80 frames at 16 fps in 200/200; background (232, 234, 231); no outline; the fill equals
  the ``color`` parameter within 4 RGB (codec);
* shapes at size s (local, y down): circle diameter s; square s x s; rectangle 1.5 s wide x
  s tall; triangle equilateral with side s, apex up, its BOUNDING BOX centred on the
  position; diamond a square on its corner with vertices at +-s/2; regular polygons with
  circumradius s/2 centred on the position: pentagon and hexagon with a vertex up,
  heptagon with a vertex pointing RIGHT, octagon flat-topped; star five points apex up,
  outer s/2, inner ``STAR_INNER`` of that;
* timing: constant speed ``v = (512 + s) / 30.83`` px per frame straight out along the
  direction for frames 0..31, mirrored back (``pos(k) = pos(62 - k)``) for 31..62, then a
  hold at the centre for frames 62..79 (196/200 clips hold to the pixel; the other 4 differ
  by codec noise only). The fit of v over 200 clips: v = 16.580 + 0.032435 s (residual std
  0.019 px/frame, max 0.05, i.e. under 1.6 px at the turning point). The object is fully
  off-canvas on a symmetric interval around frame 31: (30, 32) for the smallest objects,
  (27, 35) for the largest; the predicted interval matches the measured one on 191/196,
  the 5 others differ by a 1 px sliver at both ends (:func:`visibility` marks such frames
  ``ambiguous``).

Source facts: an object whose colour lies within ``LOW_CONTRAST`` RGB of the background is
nearly invisible in the source (one of the 200 staged clips, 00000156); the record is the
same, the natural scene shows it on its own surface, and the clip is flagged
``low_contrast_source`` (G1 cannot see that object, so its drop/shift checks are vacuous
there).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, rgb, state

if TYPE_CHECKING:  # the design imports this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-11"
FPS = 16.0
FRAMES = 80
BACKGROUND = (232, 234, 231)
CENTRE = 512.0
PEAK = 31  # turning point (always off-canvas)
BACK = 62  # first frame back at the centre
SPEED_C, SPEED_T = 512.0, 30.83  # v = (SPEED_C + s) / SPEED_T px per frame
STAR_INNER = 0.4
AMBIGUOUS_PX = 3.0
LOW_CONTRAST = 60.0
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
SHAPES = (
    "circle", "square", "rectangle", "triangle", "diamond",
    "pentagon", "hexagon", "heptagon", "octagon", "star",
)  # fmt: skip
POLY_START = {
    "pentagon": (5, 90.0),
    "hexagon": (6, 90.0),
    "heptagon": (7, 0.0),
    "octagon": (8, 22.5),
}


def speed(size: float) -> float:
    """Source speed in canvas px per frame for an object of ``size``."""
    return (SPEED_C + size) / SPEED_T


def offset(size: float, f: int) -> float:
    """Distance (px) of the object's position from the centre on frame ``f``."""
    return speed(size) * min(f, max(0, BACK - f))


def shape_points(kind: str, size: float) -> list[tuple[float, float]] | None:
    """Local outline (y down) of a polygonal shape; None for a circle."""
    r = size / 2
    if kind == "circle":
        return None
    if kind == "square":
        return [(-r, -r), (r, -r), (r, r), (-r, r)]
    if kind == "rectangle":
        return [(-1.5 * r, -r), (1.5 * r, -r), (1.5 * r, r), (-1.5 * r, r)]
    if kind == "triangle":
        h = size * math.sqrt(3) / 2
        return [(0.0, -h / 2), (r, h / 2), (-r, h / 2)]
    if kind == "diamond":
        return [(0.0, -r), (r, 0.0), (0.0, r), (-r, 0.0)]
    if kind in POLY_START:
        n, a0 = POLY_START[kind]
        return [
            (
                r * math.cos(math.radians(a0 + 360 * k / n)),
                -r * math.sin(math.radians(a0 + 360 * k / n)),
            )
            for k in range(n)
        ]
    if kind == "star":
        out = []
        for k in range(10):
            rad = r if k % 2 == 0 else r * STAR_INNER
            a = math.radians(90 - 36 * k)
            out.append((rad * math.cos(a), -rad * math.sin(a)))
        return out
    raise ValueError(f"unknown G-11 shape {kind!r}")


def shape_geom(kind: str, size: float) -> Geom:
    """Raster geometry of the object."""
    if kind == "circle":
        return Geom("circle", {"r": size / 2})
    pts = shape_points(kind, size)
    return Geom("poly", {"points": [[round(x, 3), round(y, 3)] for x, y in pts]})


def extent(kind: str, size: float) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) of the shape relative to its position (y down)."""
    pts = shape_points(kind, size)
    if pts is None:
        r = size / 2
        return -r, r, -r, r
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def position(direction: str, size: float, f: int) -> tuple[float, float]:
    """Canvas position of the object on frame ``f``."""
    dx, dy = DIRS[direction]
    d = offset(size, f)
    return CENTRE + dx * d, CENTRE + dy * d


def _state_at(kind: str, size: float, x: float, y: float) -> str:
    x0, x1, y0, y1 = extent(kind, size)
    lo_x, hi_x, lo_y, hi_y = x + x0, x + x1, y + y0, y + y1
    if hi_x <= -0.5 or lo_x >= 1023.5 or hi_y <= -0.5 or lo_y >= 1023.5:
        return "off"
    if lo_x >= -0.5 and hi_x <= 1023.5 and lo_y >= -0.5 and hi_y <= 1023.5:
        return "in"
    return "partial"


def visibility(rec: TaskRecord, margin: float = AMBIGUOUS_PX) -> list[str]:
    """Per frame: ``in`` (whole shape on canvas), ``partial``, ``off`` or ``ambiguous``.

    A frame is ambiguous when moving the object ``margin`` px along its direction changes
    the state (a 1-2 px sliver at the canvas edge, see the module docstring).
    """
    e = rec.entity("object")
    kind, size = e.attrs["shape"], e.attrs["size"]
    dx, dy = DIRS[e.attrs["direction"]]
    out = []
    for f in range(rec.frames):
        s = e.track[f]
        opts = {
            _state_at(kind, size, s["x"] + d * dx, s["y"] + d * dy) for d in (-margin, 0, margin)
        }
        out.append(opts.pop() if len(opts) == 1 else "ambiguous")
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-11 record."""
    p = clip.parameters
    kind, size, direction = p["shape"], int(p["size"]), p["direction"]
    if kind not in SHAPES or direction not in DIRS:
        raise ValueError(f"G-11 {clip.clip_id}: unknown shape/direction {kind}/{direction}")
    color = rgb(p["color"])
    track = []
    for f in range(FRAMES):
        x, y = position(direction, size, f)
        track.append(state(x, y, visible=_state_at(kind, size, x, y) != "off"))
    obj = Entity(
        "object",
        "object",
        "task",
        shape_geom(kind, size),
        color,
        track,
        answer_dependent=False,
        attrs={"shape": kind, "size": size, "direction": direction, "color_rgb": list(color)},
    )
    rec = TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=[obj],
        answer={
            "returns_to": [CENTRE, CENTRE],
            "path": direction,
            "unchanged": {"shape": kind, "size": size, "color": list(color)},
        },
        background=BACKGROUND,
    )
    vis = visibility(rec)
    off = [f for f, v in enumerate(vis) if v == "off"]
    if PEAK not in off:
        raise RuntimeError(f"G-11 {clip.clip_id}: object not off-canvas at the turning point")
    # Key frames avoid edge slivers: outbound and inbound halfway to the edge, the turning
    # point (always off-canvas), back at the centre, and the end of the hold.
    out_mid = max(f for f in range(1, PEAK) if vis[f] == "in") // 2
    rec.events = [
        {"frame": out_mid, "type": "outbound"},
        {"frame": PEAK, "type": "off_screen"},
        {"frame": BACK - out_mid, "type": "inbound"},
        {"frame": BACK, "type": "back_at_centre"},
    ]
    rec.scene = {
        "visibility": {
            k: [f for f, v in enumerate(vis) if v == k] for k in ("partial", "off", "ambiguous")
        },
        "speed_px_per_frame": round(speed(size), 4),
    }
    flags = []
    if math.dist(color, BACKGROUND) < LOW_CONTRAST:
        flags.append("low_contrast_source")
    rec.flags = flags
    return rec
