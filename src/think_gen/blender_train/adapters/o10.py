"""O-10 shape-style analogy: A -> B :: C -> ?, the style (fill or outline weight) changes.

Facts measured 2026-11-21 on the 200 staged clips (all 10,000 for parameter facts):

* 60 frames at 16 fps (200/200); background (251, 253, 250); nothing moves.
* Four cells at fixed centres (160, 256), (864, 256), (160, 768), (864, 768); A and B share
  a symbol, C and D share another, all four share one colour (10,000/10,000). Two black
  arrows at x 482-542 (3 px shaft to x 527, head to 542, half-height 8) on both rows.
* Symbols are drawn PIL-style around the centre with a size of 80 px (bounding boxes
  measured per symbol, inclusive integer corners; ``PRIMITIVES``). Compound symbols
  (``plus``, ``cross``, ``L_shape``, ``T_shape``) are two overlapping rectangles, so their
  outline styles show the internal seams of both rectangles; ``crescent`` is a disc with a
  second, background-filled disc of radius 56 at (+26, 0) drawn over it (filled), or both
  circles' outlines (outline styles).
* Outline styles are strokes drawn *inside* the shape edge, widths measured by integrated
  ink across the stroke (median of 84-130 cells per style, 5th-95th pct within 0.2 px):
  ``thin`` 2, ``outline`` / ``dashed`` / ``dotted`` / ``solid`` 4, ``thick`` 6,
  ``very_thick`` 8 px. **Dashed and dotted are not drawn dashed or dotted**: they are plain
  4 px strokes, so the 1,947 clips whose two styles both draw at 4 px (dashed<->outline,
  dotted<->outline, dashed<->dotted, solid<->dashed) show no visible change (flag
  ``no_visible_change``).
* Timing (D-cell pixel activity, 40 clips, confirmed by G1 on 200): frames 0-14 a small
  grey "?" (about 7 x 8 px) at the D centre; frame 15 it is replaced by an unchanged copy of
  C; frame 30 the copy takes the target style; both steps instantaneous. When C and the
  answer draw the same, only the step at 15 is visible.
* The raw prompt names "fill-to-outline" in 142 clips, all of which are ``fill_to_outline``
  (the five bench samples' prompts named it wrongly, the eval's five render flags); the v8
  prompts name no transformation (three templates).

The record also carries, per cell, the manufactured cutter geometry the natural design needs
(``attrs["cutter"]``): the union outline with a hole inset by the true stroke width
(per-circle rings for ``crescent``), or the filled outline. It is computed here because it
needs OpenCV, which Blender's Python lacks.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-10"
FRAMES, FPS = 60, 16.0
COPY_STEP, ANSWER_STEP = 15, 30
BACKGROUND = (251, 253, 250)
ARROW = (0, 0, 0)
ARROW_POLY = [[-30, -1.5], [15, -1.5], [15, -8], [30, 0], [15, 8], [15, 1.5], [-30, 1.5]]
ARROW_X = 512
QMARK = (150, 152, 150)
QMARK_AT = (862, 770)
SIZE = 80
WIDTH = {
    "thin_outline": 2,
    "outline": 4,
    "dashed_outline": 4,
    "dotted_outline": 4,
    "solid_outline": 4,
    "thick_outline": 6,
    "very_thick_outline": 8,
}
STYLES = ("filled", *WIDTH)
SS = 4  # supersampling for contour extraction
HALF = 140  # half window (px) that holds any symbol


def _regular(n: int, r: float, a0: float) -> list[tuple[float, float]]:
    return [
        (r * math.cos(math.radians(a0 + 360 * k / n)), r * math.sin(math.radians(a0 + 360 * k / n)))
        for k in range(n)
    ]


def _star() -> list[tuple[float, float]]:
    out = []
    for k in range(10):
        r = 80 if k % 2 == 0 else 32
        a = math.radians(-90 + 36 * k)
        out.append((r * math.cos(a), r * math.sin(a)))
    return out


# ("rect" | "ellipse", (x0, y0, x1, y1) inclusive) or ("poly", points); y down, centre 0.
PRIMITIVES: dict[str, list[tuple[str, object]]] = {
    "square": [("rect", (-80, -80, 80, 80))],
    "rectangle": [("rect", (-112, -56, 112, 56))],
    "minus": [("rect", (-80, -20, 80, 20))],
    "plus": [("rect", (-80, -26, 80, 26)), ("rect", (-26, -80, 26, 80))],
    "cross": [("rect", (-80, -20, 80, 20)), ("rect", (-20, -80, 20, 80))],
    "L_shape": [("rect", (-80, -80, -54, 80)), ("rect", (-80, 54, 80, 80))],
    "T_shape": [("rect", (-80, -80, 80, -54)), ("rect", (-13, -80, 13, 80))],
    "circle": [("ellipse", (-80, -80, 80, 80))],
    "oval": [("ellipse", (-112, -56, 112, 56))],
    "crescent": [("ellipse", (-80, -80, 80, 80)), ("ellipse", (-30, -56, 82, 56))],
    "diamond": [("poly", [(0, -80), (80, 0), (0, 80), (-80, 0)])],
    "rhombus": [("poly", [(0, -80), (56, 0), (0, 80), (-56, 0)])],
    "triangle": [("poly", [(0, -80), (80, 80), (-80, 80)])],
    "trapezoid": [("poly", [(-40, -80), (40, -80), (80, 80), (-80, 80)])],
    "hexagon": [("poly", _regular(6, 80, 0))],
    "octagon": [("poly", _regular(8, 80, -90))],
    "pentagon": [("poly", _regular(5, 80, -90))],
    "star": [("poly", _star())],
    "heart": [("poly", [(24, -40), (0, -16), (-24, -40), (-56, 0), (0, 80), (56, 0)])],
    "arrow": [("poly", [(0, -80), (0, -40), (-80, -40), (-80, 40), (0, 40), (0, 80), (80, 0)])],
}
# Symbols whose outline style draws nested, not overlapping, primitives: the cutter keeps
# one ring per primitive instead of the union outline.
NESTED = {"crescent"}


def _prim_mask(kind: str, g: object) -> np.ndarray:
    """Supersampled fill mask of one primitive (window of ``2 * HALF`` px, centre at HALF)."""
    n = 2 * HALF * SS
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    o = HALF * SS
    if kind == "poly":
        d.polygon([(o + x * SS, o + y * SS) for x, y in g], fill=1)  # type: ignore[union-attr]
    else:
        x0, y0, x1, y1 = g  # type: ignore[misc]
        box = (o + x0 * SS, o + y0 * SS, o + (x1 + 1) * SS - 1, o + (y1 + 1) * SS - 1)
        (d.rectangle if kind == "rect" else d.ellipse)(box, fill=1)
    return np.asarray(im, np.uint8)


def _contours(mask: np.ndarray) -> list[list[list[float]]]:
    """External contours of a supersampled mask, in canvas px relative to the centre."""
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if cv2.contourArea(c) < (2 * SS) ** 2:
            continue
        a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
        pts = (a - (SS - 1) / 2) / SS - HALF  # supersampled index -> canvas pixel centre
        out.append([[round(float(x), 2), round(float(y), 2)] for x, y in pts])
    return out


def _erode(mask: np.ndarray, px: float) -> np.ndarray:
    """Move the contour ``px`` canvas px inward (the outer contour sits 1/8 px inside the
    true edge, hence the one supersampled pixel less)."""
    r = max(1, int(round(px * SS)) - 1)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return cv2.erode(mask, k)


@lru_cache(maxsize=64)
def fill_region(symbol: str) -> np.ndarray:
    """Supersampled mask of the filled symbol (crescent: outer disc minus inner disc)."""
    prims = PRIMITIVES[symbol]
    if symbol == "crescent":
        return _prim_mask(*prims[0]) & (1 - _prim_mask(*prims[1]))
    out = _prim_mask(*prims[0])
    for p in prims[1:]:
        out = out | _prim_mask(*p)
    return out


@lru_cache(maxsize=256)
def stroke_loops(symbol: str, width: float) -> list[list[list[float]]]:
    """Centrelines of the source's inside strokes: each primitive inset by ``width / 2``."""
    out = []
    for p in PRIMITIVES[symbol]:
        out += _contours(_erode(_prim_mask(*p), width / 2))
    return out


@lru_cache(maxsize=256)
def cutter(symbol: str, style: str) -> dict:
    """Manufactured geometry for the natural design (canvas px, centre-relative, y down).

    ``filled``: ``{"polygon"}``. Outline styles: ``{"polygon", "loops": [{"polygon",
    "holes"}]}`` with each hole inset by the true stroke width.
    """
    if style == "filled":
        poly = max(_contours(fill_region(symbol)), key=len)
        return {"polygon": poly, "loops": [{"polygon": poly, "holes": []}]}
    w = WIDTH[style]
    regions = (
        [_prim_mask(*p) for p in PRIMITIVES[symbol]] if symbol in NESTED else [fill_region(symbol)]
    )
    loops = []
    for m in regions:
        outer = max(_contours(m), key=len)
        loops.append({"polygon": outer, "holes": _contours(_erode(m, w))})
    return {"polygon": loops[0]["polygon"], "loops": loops}


def geom(symbol: str, style: str) -> Geom:
    """The record geometry of one cell as the source draws it."""
    if style == "filled":
        return Geom("poly", {"points": max(_contours(fill_region(symbol)), key=len)})
    loops = stroke_loops(symbol, WIDTH[style])
    return Geom("outline", {"points": loops[0], "loops": loops, "width": WIDTH[style]})


def visible_change(style_c: str, style_d: str) -> bool:
    """Whether the source draws the two styles differently."""
    return WIDTH.get(style_c, 0) != WIDTH.get(style_d, 0)


def _cell(
    eid: str, o: dict, row: int, col: int, shown: range, answer: bool, style: str | None = None
) -> Entity:
    style = style or o["style"]
    cx, cy = o["center"]
    track = [state(cx, cy, visible=f in shown) for f in range(FRAMES)]
    return Entity(
        eid,
        "analogy_shape",
        "task",
        geom(o["symbol"], style),
        tuple(o["color"]),
        track,
        answer_dependent=answer,
        attrs={
            "symbol": o["symbol"],
            "style": style,
            "width": WIDTH.get(style),
            "row": row,
            "col": col,
            "cutter": cutter(o["symbol"], style),
            # A 2 px stroke loses its chroma to 4:2:0 wherever it straddles a chroma block
            # (measured: (31, 7, 153) decodes as (29, 18, 93) on the bottom and right edges of
            # clip 00000655), so G1 uses it to explain pixels but does not score its colour.
            "g1_explain_only": WIDTH.get(style) == 2,
        },
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-10 record."""
    p = clip.parameters
    a, b, c, d = p["objects"]
    change = visible_change(c["style"], d["style"])
    ents = [
        _cell("cell_A", a, 0, 0, range(FRAMES), False),
        _cell("cell_B", b, 0, 1, range(FRAMES), False),
        _cell("cell_C", c, 1, 0, range(FRAMES), False),
    ]
    if WIDTH.get(a["style"]) == 2:
        # G1's drop and recolour controls act on the first task entity; a thin (explain-only)
        # one would make the recolour control vacuous. A and B never share a style.
        ents[0], ents[1] = ents[1], ents[0]
    if change:
        ents.append(_cell("cell_D_copy", d, 1, 1, range(COPY_STEP, ANSWER_STEP), False, c["style"]))
    ents.append(_cell("cell_D", d, 1, 1, range(ANSWER_STEP if change else COPY_STEP, FRAMES), True))
    qx, qy = QMARK_AT
    ents.append(
        Entity(
            "question_mark",
            "question_mark",
            "marker",
            Geom("text", {"text": "?", "size": 11, "anchor": "mm"}),
            QMARK,
            [state(qx, qy, visible=f < COPY_STEP) for f in range(FRAMES)],
            attrs={"g1_explain_only": True},
        )
    )
    for y in (256, 768):
        ents.append(
            Entity(
                f"arrow_{y}",
                "analogy_arrow",
                "static",
                Geom("poly", {"points": ARROW_POLY}),
                ARROW,
                constant_track(FRAMES, x=ARROW_X, y=y),
            )
        )
    flags = []
    if not change:
        flags.append("no_visible_change")
    if {a["style"], b["style"]} & {"dashed_outline", "dotted_outline"}:
        flags.append("dashed_or_dotted_drawn_solid")
    events = [{"frame": COPY_STEP, "type": "reveal_copy"}]
    if change:
        events.append({"frame": ANSWER_STEP, "type": "answer_style"})
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"symbol": d["symbol"], "style": d["style"], "width": WIDTH.get(d["style"])},
        background=BACKGROUND,
        scene={
            "transformation": p["transformation_type"],
            "style_from": p["style_from"],
            "style_to": p["style_to"],
            # Thin (2 px) strokes survive only a 2 x 2 opening; a 3 x 3 one would erase a
            # whole missing thin cutter and blind the drop control.
            "g1_open_px": 2,
        },
        events=events,
        flags=flags,
    )
