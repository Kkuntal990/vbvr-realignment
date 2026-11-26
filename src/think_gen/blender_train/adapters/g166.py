"""G-166 highlight horizontal lines: a red ellipse grows round every horizontal line.

Facts measured 2026-11-23 on the 200 staged source clips (``outputs/blender-train-1m/source``,
scratch measurement ``measure1.py``) and the parameters of all 10,000 clips:

* every clip is 35 frames at 30 fps; background (255, 255, 255); nothing moves;
* 5-15 black lines (10,000/10,000 ``lines`` with ``x, y, length, thickness, is_horizontal``),
  1-14 of them horizontal (no clip without one; 110 clips have no vertical line), length
  123-369 px, thickness 4-12 px;
  ``(x, y)`` is the left end (horizontal) or the top end (vertical) of the centre line and
  the stroke is a PIL ``line`` of width ``thickness`` centred on it (drawn extents match
  ``[x, x + length] x [y - t/2, y + t/2]`` within 1 px on 2,048 of 2,052 measured lines;
  the other four are one crossing pair and two lines cut by the canvas edge);
* the answer is one red ellipse per horizontal line, all growing together, drawn over the
  lines: centred on the line's midpoint, outer semi-axes
  ``rx = length/2 + PAD_X * s`` and ``ry = PAD_Y * s`` with ``PAD_X = max(10, 2t)``,
  ``PAD_Y = max(13, 3t)``, stroke ``max(3, t // 2)`` drawn inward (PIL ellipse outline, so a
  flat early ellipse reads filled), and ``s = (f - 5) / 24`` clamped to [0, 1]: a 1 px
  line on frame 5, full size from frame 29 (median final offsets equal the formula on
  every thickness 4-12; median growth within 0.5 px of linear on every frame).

Register (all 10,000 clips): 26 clips have a horizontal and a vertical line crossing
(``lines_cross``; the source draws the later line over the earlier one); 30 clips have a
horizontal line running past the right canvas edge by 5-241 px (``line_beyond_canvas``:
the record keeps the parameter length, so the canvas clips it exactly as the source does);
33 clips have a final ellipse passing over part of another line (``ring_over_line``, a fact
of the drawing, not a defect). ``is_horizontal`` decides the answer; there are no ties and
nothing to re-solve or exclude.

G1 (``gate_g1`` opt-in ``g1_occluder_margin_px`` on the lines): line pixels within 2 px of a
covering ellipse are not scored, since the ellipse's edge over a thin black line is decided
by chroma blending (a correct record scored 0.13 there); wrong answers (an ellipse on a
vertical line, one dropped or added, a line turned) are rejected by G1 on 200/200 staged
clips (``scripts/blender_train/g166_answer_control.py``).
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import CANVAS, Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-166"
FRAMES, FPS = 35, 30.0
BACKGROUND = (255, 255, 255)
INK = (0, 0, 0)
RED = (255, 0, 0)
RING_START, RING_FULL = 5, 29  # s = 0 on frame 5 (a 1 px line), s = 1 from frame 29
RING_VISIBLE = RING_START + 1  # the record draws the ellipse from its first non-degenerate frame
# G1: line pixels this close to a covering ellipse are not scored (gate_g1 opt-in; the
# ellipse's edge over a thin black line is decided by chroma blending, not by the record).
G1_OCCLUDER_MARGIN = 2


def ring_scale(f: int) -> float:
    """Growth share of every ellipse on frame ``f`` (0 before frame 5, 1 from frame 29)."""
    return min(1.0, max(0.0, (f - RING_START) / (RING_FULL - RING_START)))


def pads(thickness: int) -> tuple[float, float, float]:
    """(PAD_X, PAD_Y, stroke) of the full ellipse round a line of ``thickness`` px."""
    t = int(thickness)
    return float(max(10, 2 * t)), float(max(13, 3 * t)), float(max(3, t // 2))


def ellipse_axes(length: float, thickness: int, f: int) -> tuple[float, float]:
    """Outer semi-axes (rx, ry) of the ellipse round a line on frame ``f``."""
    px, py, _ = pads(thickness)
    s = ring_scale(f)
    return length / 2 + px * s, py * s


def _rect(ln: dict) -> tuple[float, float, float, float]:
    x, y, length, t = ln["x"], ln["y"], ln["length"], ln["thickness"]
    if ln["is_horizontal"]:
        return x, y - t / 2, x + length, y + t / 2
    return x - t / 2, y, x + t / 2, y + length


def _overlap(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _ellipse_covers(h: dict, o: dict) -> bool:
    rx, ry = ellipse_axes(h["length"], h["thickness"], RING_FULL)
    cx, cy = h["x"] + h["length"] / 2, h["y"]
    x0, y0, x1, y1 = _rect(o)
    for i in range(11):
        for j in range(11):
            px, py = x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * j / 10
            if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1:
                return True
    return False


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-166 record."""
    lines = clip.parameters["lines"]
    ents: list[Entity] = []
    for i, ln in enumerate(lines):
        hz = bool(ln["is_horizontal"])
        ents.append(
            Entity(
                f"line_{i}",
                "line",
                "task",
                Geom("segment", {"length": float(ln["length"]), "width": float(ln["thickness"])}),
                INK,
                constant_track(FRAMES, x=ln["x"], y=ln["y"], angle=0.0 if hz else -90.0),
                attrs={
                    "horizontal": hz,
                    "length": int(ln["length"]),
                    "thickness": int(ln["thickness"]),
                    "g1_occluder_margin_px": G1_OCCLUDER_MARGIN,
                },
            )
        )
    horiz = [i for i, ln in enumerate(lines) if ln["is_horizontal"]]
    for i in horiz:
        ln = lines[i]
        length, t = float(ln["length"]), int(ln["thickness"])
        px, py, w = pads(t)
        cx, cy = ln["x"] + length / 2, float(ln["y"])
        rx1, ry1 = ellipse_axes(length, t, RING_FULL)
        track = [
            state(cx, cy, visible=f >= RING_VISIBLE, rx=round(ax[0], 3), ry=round(ax[1], 3))
            for f, ax in ((f, ellipse_axes(length, t, f)) for f in range(FRAMES))
        ]
        ents.append(
            Entity(
                f"ring_{i}",
                "answer_ellipse",
                "task",
                Geom("ellipse", {"rx": round(rx1, 3), "ry": round(ry1, 3), "width": w}),
                RED,
                track,
                answer_dependent=True,
                attrs={"target": f"line_{i}", "pad_x": px, "pad_y": py, "stroke": w},
            )
        )
    flags = []
    rects = [_rect(ln) for ln in lines]
    if any(_overlap(rects[i], rects[j]) for i in range(len(lines)) for j in range(i)):
        flags.append("lines_cross")
    if any(lines[i]["x"] + lines[i]["length"] > CANVAS - 1 for i in horiz):
        flags.append("line_beyond_canvas")
    if any(_ellipse_covers(lines[i], o) for i in horiz for o in lines if o is not lines[i]):
        flags.append("ring_over_line")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"horizontal": horiz, "n_lines": len(lines)},
        background=BACKGROUND,
        events=[
            {"frame": RING_START - 1, "type": "before_rings"},
            {"frame": RING_FULL, "type": "rings_full"},
        ],
        flags=flags,
    )
