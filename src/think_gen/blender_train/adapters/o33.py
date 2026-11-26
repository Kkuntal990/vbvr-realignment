"""O-33 count the objects: each object is highlighted once, then "Count: N" is shown.

Parameters (all 10,000 clips): ``objects`` (2-10 per clip, uniform), each with ``shape``
(circle / square / triangle / star, ~25 % each), ``color`` (5 colours), ``center`` (50-974)
and ``size`` (50-100 px); centres are at least 140 px apart, so objects never overlap.
``num_objects`` equals ``len(objects)``. The v8 prompt is one constant string.

Drawing, measured 2026-11-22 on the staged clips (fill/outline bounding boxes of 159
objects on 30 first frames, pixel profiles, PIL re-rendering):

* background (237, 239, 236);
* ``size`` is the extent of the shape: circle = ellipse box ``center +- size/2``; square =
  side ``size``; triangle = equilateral, apex up, width ``size``, height ``size*sqrt(3)/2``,
  vertically centred on ``center``; star = five points, outer radius ``size/2`` (top point
  up), inner radius ``STAR_INNER * size/2``;
* a 2 px black outline drawn inward of every shape;
* the highlight is a pure yellow (255, 255, 0) outline 6 px deep drawn inward of the shape
  (PIL ``outline=..., width=6``), over the black outline. The record draws it as the shape
  filled yellow with the uncovered fill on top (``highlight_inner_k``, computed with PIL:
  star tips are solid yellow); circles are an inward ring;
* the caption: DejaVu Sans Bold 102 px, text "Count: N" placed at
  ``((1024 - tw) // 2, (1024 - th) // 2)`` with ``(tw, th)`` from ``font.getbbox`` (PIL
  ``la`` anchor, so the ink sits low in its box), on a white box padded 20 px around that
  text box; ink and box reproduce to the pixel for N = 2..10 (9 clips).

Timing (fitted on 20 clips, confirmed by G1 on 200): 10 fps; nothing changes for frames
0-9; object ``k`` (parameter order) is highlighted for frames ``[10 + 5k, 15 + 5k)`` and only
then; the caption appears on frame ``10 + 5n`` and holds; frames = ``20 + 5n``.

Source facts kept as flags: the caption box is drawn over objects near the centre
(``caption_occludes_object``, 5,922 / 10,000 clips); the natural design shows the total on a
separate display instead.

G1 opt-ins: ``g1_skip_outline_sliver`` on objects (the box can leave only an outline sliver
of one) and ``g1_glyph_max_px`` on the caption (a wrong count passed G1 without it on 23 of
42 controls; see ``scripts/blender_train/o33_answer_control.py``).
"""

from __future__ import annotations

import math

from PIL import ImageFont

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import TEXT_FONT
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-33"
FPS = 10.0
START, STEP, TAIL = 10, 5, 10
BACKGROUND = (237, 239, 236)
HIGHLIGHT = (255, 255, 0)
HIGHLIGHT_W = 6
STAR_INNER = 0.4
CAPTION_FONT = "DejaVuSans-Bold.ttf"
CAPTION_SIZE = 102
CAPTION_PAD = 20
INK = (0, 0, 0)
# G1 opt-in: the caption must match the source glyph for glyph (gate_g1.glyph_mismatch).
# Measured on 60 staged clips: true caption 0 px; caption N - 1 / N + 1 at least 218 px.
GLYPH_MAX_PX = 40
WHITE = (255, 255, 255)


def frames_for(n: int) -> int:
    """Clip length for ``n`` objects."""
    return START + STEP * n + TAIL


def count_frame(n: int) -> int:
    """First frame of the caption."""
    return START + STEP * n


def highlight_window(k: int) -> tuple[int, int]:
    """Frames ``[a, b)`` in which object ``k`` is highlighted."""
    return START + STEP * k, START + STEP * (k + 1)


def outline(shape: str, size: float) -> list[list[float]]:
    """Local outline of a non-circle shape (canvas px, y down, centred)."""
    h = size / 2
    if shape == "square":
        return [[-h, -h], [h, -h], [h, h], [-h, h]]
    if shape == "triangle":
        t = size * math.sqrt(3) / 2
        return [[0.0, -t / 2], [h, t / 2], [-h, t / 2]]
    if shape == "star":
        pts = []
        for i in range(10):
            r = h if i % 2 == 0 else h * STAR_INNER
            a = math.radians(-90 + 36 * i)
            pts.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
        return pts
    raise ValueError(shape)


def highlight_inner(pts: list[list[float]], cx: float, cy: float) -> list[list[float]] | None:
    """Local outline of the fill a PIL highlight leaves uncovered (None if fully covered).

    PIL draws ``polygon(..., outline=c, width=w)`` as a stroke along the edges kept inside
    the polygon (w px deep), so sharp star tips are filled solid and reflex corners round.
    The mitred inset of the outline (o33 G1 run 1: 11 / 200 clips failed on small stars,
    whose tips the inset left in the object colour) cannot reproduce that; drawing it with
    PIL can. The fill is drawn in a local window at the centre's integer position so PIL's
    pixel rounding matches the source canvas.
    """
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    pad = 64
    ox, oy = pad - int(cx), pad - int(cy)
    xy = [(cx + x + ox, cy + y + oy) for x, y in pts]
    fill = Image.new("1", (2 * pad, 2 * pad), 0)
    ImageDraw.Draw(fill).polygon(xy, fill=1)
    ink = Image.new("1", (2 * pad, 2 * pad), 0)
    ImageDraw.Draw(ink).polygon(xy, outline=1, width=HIGHLIGHT_W)
    left = (np.asarray(fill) & ~np.asarray(ink)).astype(np.uint8)
    cs, _ = cv2.findContours(left, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cs = [c for c in cs if cv2.contourArea(c) >= 4]
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)[:, 0, :]
    # Window pixel (x, y) is canvas (x - ox, y - oy); points are local to the centre.
    return [[round(float(x - ox - cx), 2), round(float(y - oy - cy), 2)] for x, y in c]


def caption(n: int) -> dict:
    """Caption text, its ``la`` anchor and the white box (canvas px)."""
    text = f"Count: {n}"
    font = ImageFont.truetype(str(_font_path()), CAPTION_SIZE)
    bb = font.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x, y = (1024 - tw) // 2, (1024 - th) // 2
    box = [x - CAPTION_PAD, y - CAPTION_PAD, x + tw + CAPTION_PAD, y + th + CAPTION_PAD]
    return {"text": text, "x": x, "y": y, "box": box}


def _font_path():
    from pathlib import Path

    return Path(TEXT_FONT).parent / CAPTION_FONT


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-33 record."""
    obs = clip.parameters["objects"]
    n = len(obs)
    frames = frames_for(n)
    cf = count_frame(n)
    ents: list[Entity] = []
    for k, o in enumerate(obs):
        cx, cy = o["center"]
        s = float(o["size"])
        if o["shape"] == "circle":
            geom = Geom("circle", {"r": s / 2})
        else:
            geom = Geom("poly", {"points": outline(o["shape"], s)})
        ents.append(
            Entity(
                f"obj_{k}",
                "counted_object",
                "task",
                geom,
                tuple(o["color"]),
                constant_track(frames, x=cx, y=cy),
                # The caption box covers objects near the centre; what it leaves of one can
                # be a sliver inside the 2 px black outline (G1 opt-in, see gate_g1).
                attrs={
                    "shape": o["shape"],
                    "size": s,
                    "outlined": True,
                    "order": k,
                    "g1_skip_outline_sliver": True,
                },
            )
        )
    for k, o in enumerate(obs):
        cx, cy = o["center"]
        s = float(o["size"])
        a, b = highlight_window(k)
        inner = None
        if o["shape"] == "circle":
            geom = Geom("ring", {"r": s / 2, "width": HIGHLIGHT_W})
        else:
            # PIL's wide polygon outline: the whole shape in yellow, then the part the
            # inward stroke leaves uncovered in the object colour on top (see highlight_inner).
            pts = outline(o["shape"], s)
            geom = Geom("poly", {"points": pts})
            inner = highlight_inner(pts, cx, cy)
        window = [state(cx, cy, visible=a <= f < b) for f in range(frames)]
        ents.append(
            Entity(
                f"highlight_{k}",
                "count_highlight",
                "task",
                geom,
                HIGHLIGHT,
                window,
                attrs={"of": f"obj_{k}", "window": [a, b]},
            )
        )
        if inner:
            ents.append(
                Entity(
                    f"highlight_inner_{k}",
                    "highlight_inner",
                    "static",
                    Geom("poly", {"points": inner}),
                    tuple(o["color"]),
                    [dict(st) for st in window],
                    attrs={"part_of": f"highlight_{k}"},
                )
            )
    cap = caption(n)
    x0, y0, x1, y1 = cap["box"]
    ents.append(
        Entity(
            "caption_box",
            "caption_box",
            "static",
            Geom("rect", {"w": x1 - x0 + 1, "h": y1 - y0 + 1}),
            WHITE,
            [state((x0 + x1) / 2, (y0 + y1) / 2, visible=f >= cf) for f in range(frames)],
        )
    )
    ents.append(
        Entity(
            "caption",
            "count_caption",
            "task",
            Geom("text", {"text": cap["text"], "size": CAPTION_SIZE, "font": CAPTION_FONT}),
            INK,
            [state(cap["x"], cap["y"], visible=f >= cf) for f in range(frames)],
            answer_dependent=True,
            attrs={"text": cap["text"], "g1_glyph_max_px": GLYPH_MAX_PX},
        )
    )
    flags = []
    for o in obs:
        cx, cy = o["center"]
        h = o["size"] / 2
        if cx + h > x0 and cx - h < x1 and cy + h > y0 and cy - h < y1:
            flags.append("caption_occludes_object")
            break
    events = [{"frame": highlight_window(k)[0], "type": f"highlight_{k}"} for k in range(n)]
    events.append({"frame": cf, "type": "count"})
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"count": n, "order": list(range(n))},
        background=BACKGROUND,
        scene={"count_frame": cf, "caption": cap},
        events=events,
        flags=flags,
    )
