"""O-34 dot to dot: numbered dots joined in numerical order by red straight lines.

Parameters (all 10,000 clips): ``objects`` (4-8 dots, uniform), each with ``number``
(1..n, equal to ``index + 1``), ``center`` (135-889 px), ``radius`` (always 45) and
``color`` (8 colours); centres are at least 202 px apart. ``connection_type`` is always
"sequential" and ``line_color`` always (255, 80, 80). The v8 prompt is one constant string.

Drawing, measured 2026-11-22 on the staged clips:

* background (251, 253, 250);
* a dot is a filled circle of ``radius`` with a 3 px black outline drawn inward;
* the number is white DejaVu Sans Bold 54 px, placed with PIL's ``la`` anchor at
  ``(cx - tw // 2, cy - th // 2)`` where ``(tw, th)`` come from ``font.getbbox`` (so the
  ink sits below the centre: y -7..31 for every digit); fitted on the ink boxes of 241
  numbers on 40 first frames (mean error 0.3 px per box edge over the eight digits, best of
  DejaVu Sans / Serif, regular / bold, 44-59 px); a black copy offset (+2, +2) lies under it
  (inside the number's edge band, so not a separate entity);
* each line runs centre to centre, 4 px wide, in ``line_color``, drawn UNDER the dots.

Timing (fitted on 20 clips, confirmed by G1 on 200): 10 fps; line ``k`` (dot ``k+1`` to
``k+2``) appears whole on frame ``5 + 15k`` and stays; the small frame-to-frame changes that
follow each reveal are codec refinement, not growth (the full stroke is present on the
reveal frame); frames = ``15 (n - 1) + 10``.

The eval build hand-tuned each sample's digits and reveal frames from pixels
(``recover_sprinkler_anchors.py``); here both come from the parameters and this timing.
Flags: ``collinear_overlap`` when a later line runs over an earlier one (another line's
centre within 6 px of a line, the case that made the eval's sample 00000 ambiguous; 242 /
10,000 clips), and ``line_crosses_dot`` when a line passes under a dot it does not join
(4,120 / 10,000). Both are source geometry, rendered as is.

G1 opt-in ``g1_glyph_max_px`` on the numbers: white digit pixels lie within the background's
colour tolerance, so the generic checks see little of a wrong digit; with the glyph check,
numbers 1 and 2 printed on each other's dot are rejected on 20 / 20 clips
(``scripts/blender_train/o34_answer_control.py``).
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import ImageFont

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import TEXT_FONT
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-34"
FPS = 10.0
FIRST, STEP, TAIL = 5, 15, 5
BACKGROUND = (251, 253, 250)
OUTLINE_PX = 3
LINE_W = 4
DIGIT_FONT = "DejaVuSans-Bold.ttf"
DIGIT_SIZE = 54
WHITE = (255, 255, 255)
# G1 opt-in: every number must match the source glyph (gate_g1.glyph_mismatch). Measured on
# 60 staged clips: true numbers 0 px; numbers 1 and 2 printed on each other's dot 104 px.
GLYPH_MAX_PX = 40


def frames_for(n: int) -> int:
    """Clip length for ``n`` dots."""
    return FIRST + STEP * (n - 1) + TAIL


def reveal_frame(k: int) -> int:
    """Frame on which line ``k`` (dot k+1 -> k+2) appears."""
    return FIRST + STEP * k


def digit_anchor(number: int, cx: float, cy: float) -> tuple[int, int]:
    """Top-left (PIL ``la``) of the printed number."""
    font = ImageFont.truetype(str(Path(TEXT_FONT).parent / DIGIT_FONT), DIGIT_SIZE)
    bb = font.getbbox(str(number))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    return int(cx - tw // 2), int(cy - th // 2)


def _dist_to_segment(p, a, b) -> tuple[float, float]:
    """(distance, parameter t) of point ``p`` to segment ``a``-``b``."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)
    tc = min(max(t, 0.0), 1.0)
    return math.hypot(p[0] - ax - tc * dx, p[1] - ay - tc * dy), t


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-34 record."""
    p = clip.parameters
    dots = sorted(p["objects"], key=lambda o: o["number"])
    n = len(dots)
    if [o["number"] for o in dots] != list(range(1, n + 1)):
        raise ValueError(f"{clip.clip_id}: numbers are not 1..{n}")
    frames = frames_for(n)
    line_rgb = tuple(p["line_color"])
    ents: list[Entity] = []
    flags: set[str] = set()
    centers = [tuple(o["center"]) for o in dots]
    for k in range(n - 1):
        (x0, y0), (x1, y1) = centers[k], centers[k + 1]
        length = math.hypot(x1 - x0, y1 - y0)
        angle = math.degrees(math.atan2(-(y1 - y0), x1 - x0))
        r = reveal_frame(k)
        ents.append(
            Entity(
                f"line_{k + 1}_{k + 2}",
                "route_line",
                "task",
                Geom("segment", {"length": round(length, 2), "width": LINE_W}),
                line_rgb,
                [state(x0, y0, angle=round(angle, 3), visible=f >= r) for f in range(frames)],
                answer_dependent=True,
                attrs={"start": k + 1, "end": k + 2, "reveal": r},
            )
        )
        for j, c in enumerate(centers):
            if j in (k, k + 1):
                continue
            d, t = _dist_to_segment(c, centers[k], centers[k + 1])
            if d < dots[j]["radius"] and 0 < t < 1:
                flags.add("line_crosses_dot")
        for m in range(k):
            a, b = centers[m], centers[m + 1]
            if (
                _dist_to_segment(centers[k], a, b)[0] < 6
                and _dist_to_segment(centers[k + 1], a, b)[0] < 6
            ) or (
                _dist_to_segment(a, centers[k], centers[k + 1])[0] < 6
                and _dist_to_segment(b, centers[k], centers[k + 1])[0] < 6
            ):
                flags.add("collinear_overlap")
    for o in dots:
        cx, cy = o["center"]
        ents.append(
            Entity(
                f"dot_{o['number']}",
                "numbered_dot",
                "task",
                Geom("circle", {"r": float(o["radius"])}),
                tuple(o["color"]),
                constant_track(frames, x=cx, y=cy),
                attrs={"number": o["number"], "outlined": True},
            )
        )
    for o in dots:
        cx, cy = o["center"]
        x, y = digit_anchor(o["number"], cx, cy)
        ents.append(
            Entity(
                f"number_{o['number']}",
                "dot_number",
                "static",
                Geom("text", {"text": str(o["number"]), "size": DIGIT_SIZE, "font": DIGIT_FONT}),
                WHITE,
                constant_track(frames, x=x, y=y),
                attrs={
                    "part_of": f"dot_{o['number']}",
                    "number": o["number"],
                    "g1_glyph_max_px": GLYPH_MAX_PX,
                },
            )
        )
    events = [{"frame": reveal_frame(k), "type": f"line_{k + 1}_{k + 2}"} for k in range(n - 1)]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"order": list(range(1, n + 1)), "segments": n - 1},
        background=BACKGROUND,
        scene={"n_dots": n},
        events=events,
        flags=sorted(flags),
    )
