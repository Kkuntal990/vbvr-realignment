"""O-13 shape analogy, style then move: A -> B -> C :: D -> ? -> ?.

Facts measured 2026-11-21 on the 200 staged clips (parameter facts on all 10,000):

* 64 frames at 16 fps (200/200); background (251, 253, 250).
* Six cells. Centres are in the parameters: columns x 188 / 476 / 764, rows y 341 / 682;
  the right column is shifted vertically by ``move_to`` (``center`` 0, ``*_tiny`` 25,
  ``*_small`` 40, plain 60, ``*_large`` 80, ``*_huge`` 100 px). One symbol per row, one
  colour for all six cells, A/D in ``style_from``, B/C/E/F in ``style_to`` (10,000/10,000).
  ``move_from`` is never drawn.
* Symbols are the O-7..O-14 generator library at half-size 80 (``PRIMITIVES``, bounding
  boxes measured, inclusive integer corners): compound symbols are overlapping rectangles
  whose outline styles show both rectangles' strokes; the crescent is a disc with a
  background disc drawn over it (filled) or both circles' outlines.
* Outline styles are strokes drawn inside the shape edge: ``thin_outline`` 2, ``outline``
  4, ``thick_outline`` 6 px.
* Four black arrows (40 px, 12 px heads) at x 332 / 620 on both rows; a small grey "?"
  marks each empty bottom-row slot.
* Timing (40 clips by pixel activity, confirmed by G1 on 200):
  - frame 12: the E "?" is replaced by E drawn **filled**;
  - frame 22: E takes ``style_to``;
  - frame 32: the F "?" is replaced by F at the row centre in ``style_to``; F moves
    linearly to its shifted centre, ``y = 682 + floor(dy * (f - 32) / 19)``, reaching it on
    frame 51;
  - when ``style_to`` is ``filled`` E and F are drawn as **thin outlines** from frame 22 /
    32 and become filled on frame 52 (the generator's final hold).
* 909 of 10,000 clips have ``move_to == center``: the second step draws no movement
  (flag ``no_visible_move``).
"""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-13"
FRAMES, FPS = 64, 16.0
SHOW_E, STYLE_E, SHOW_F, MOVE_END, FINAL = 12, 22, 32, 51, 52
BACKGROUND = (251, 253, 250)
ARROW = (0, 0, 0)
ARROW_POLY = [[-20, -1.5], [12, -1.5], [12, -6], [20, 0], [12, 6], [12, 1.5], [-20, 1.5]]
ARROW_X = (332, 620)
ROW_Y = (341, 682)
COL_X = (188, 476, 764)
QMARK = (150, 152, 150)
QMARK_OFFSET = (-2, 2)
HALF = 80
OFFSETS = {
    "center": 0, "up_tiny": -25, "down_tiny": 25, "up_small": -40, "down_small": 40,
    "up": -60, "down": 60, "up_large": -80, "down_large": 80, "up_huge": -100,
    "down_huge": 100,
}  # fmt: skip
WIDTH = {"thin_outline": 2, "outline": 4, "thick_outline": 6}
STYLES = ("filled", *WIDTH)
BLINK = "thin_outline"  # what a ``filled`` target shows until the final hold
# Manufactured die geometry for the natural design (designs/o13.py), as insets in source px
# at its 0.015 world units per px: steel wall 0.044, coloured lips 0.05 / 0.10 / 0.15
# (thin / outline / thick, the source's 1:2:3 weights), leather insert 0.052 inside the edge.
DIE_INSETS = (
    ("steel", 2.93), ("thin_outline", 3.33), ("outline", 6.67), ("thick_outline", 10.0),
    ("insert", 3.47),
)  # fmt: skip
SS = 4  # supersampling for contour extraction


def _regular(n: int, r: float, a0: float) -> list[tuple[float, float]]:
    return [
        (r * math.cos(math.radians(a0 + 360 * k / n)), r * math.sin(math.radians(a0 + 360 * k / n)))
        for k in range(n)
    ]


def _star(r: float) -> list[tuple[float, float]]:
    out = []
    for k in range(10):
        rad = r if k % 2 == 0 else 0.4 * r
        a = math.radians(-90 + 36 * k)
        out.append((rad * math.cos(a), rad * math.sin(a)))
    return out


def primitives(symbol: str, s: float = HALF) -> list[tuple[str, object]]:
    """Drawing primitives of ``symbol`` at half-size ``s`` (y down, centre 0).

    ``("rect" | "ellipse", (x0, y0, x1, y1))`` boxes or ``("poly", points)``. At ``s = 80``
    every coordinate is the integer the source draws (measured bounding boxes).
    """
    r = round
    table: dict[str, list[tuple[str, object]]] = {
        "square": [("rect", (-s, -s, s, s))],
        "rectangle": [("rect", (-1.4 * s, -0.7 * s, 1.4 * s, 0.7 * s))],
        "minus": [("rect", (-s, -0.25 * s, s, 0.25 * s))],
        "plus": [
            ("rect", (-s, -0.325 * s, s, 0.325 * s)),
            ("rect", (-0.325 * s, -s, 0.325 * s, s)),
        ],
        "cross": [("rect", (-s, -0.25 * s, s, 0.25 * s)), ("rect", (-0.25 * s, -s, 0.25 * s, s))],
        "L_shape": [
            ("rect", (-s, -s, -s + 0.325 * s, s)),
            ("rect", (-s, s - 0.325 * s, s, s)),
        ],
        "T_shape": [
            ("rect", (-s, -s, s, -s + 0.325 * s)),
            ("rect", (-0.1625 * s, -s, 0.1625 * s, s)),
        ],
        "circle": [("ellipse", (-s, -s, s, s))],
        "oval": [("ellipse", (-1.4 * s, -0.7 * s, 1.4 * s, 0.7 * s))],
        "crescent": [
            ("ellipse", (-s, -s, s, s)),
            ("ellipse", (-0.375 * s, -0.7 * s, 1.025 * s, 0.7 * s)),
        ],
        "diamond": [("poly", [(0, -s), (s, 0), (0, s), (-s, 0)])],
        "rhombus": [("poly", [(0, -s), (0.7 * s, 0), (0, s), (-0.7 * s, 0)])],
        "triangle": [("poly", [(0, -s), (s, s), (-s, s)])],
        "trapezoid": [("poly", [(-0.5 * s, -s), (0.5 * s, -s), (s, s), (-s, s)])],
        "hexagon": [("poly", _regular(6, s, 0))],
        "octagon": [("poly", _regular(8, s, -90))],
        "pentagon": [("poly", _regular(5, s, -90))],
        "star": [("poly", _star(s))],
        "heart": [
            (
                "poly",
                [
                    (0.3 * s, -0.5 * s),
                    (0, -0.2 * s),
                    (-0.3 * s, -0.5 * s),
                    (-0.7 * s, 0),
                    (0, s),
                    (0.7 * s, 0),
                ],
            )
        ],  # fmt: skip
        "arrow": [
            (
                "poly",
                [
                    (0, -s),
                    (0, -0.5 * s),
                    (-s, -0.5 * s),
                    (-s, 0.5 * s),
                    (0, 0.5 * s),
                    (0, s),
                    (s, 0),
                ],
            )
        ],  # fmt: skip
    }
    out = table[symbol]
    if s == HALF:  # the source's integer coordinates
        out = [
            (k, tuple(r(v) for v in g) if k != "poly" else g)  # type: ignore[union-attr]
            for k, g in out
        ]
    return out


SYMBOLS = (
    "square", "rectangle", "minus", "plus", "cross", "L_shape", "T_shape", "circle", "oval",
    "crescent", "diamond", "rhombus", "triangle", "trapezoid", "hexagon", "octagon", "pentagon",
    "star", "heart", "arrow",
)  # fmt: skip
# Symbols whose outline style draws nested, not overlapping, primitives.
NESTED = {"crescent"}


def win_for(s: float) -> int:
    """Half window (px) that holds a symbol of half-size ``s`` (the rectangle reaches 1.4 s)."""
    return int(math.ceil(1.45 * s)) + 8


def _prim_mask(kind: str, g: object, win: int) -> np.ndarray:
    """Supersampled fill mask of one primitive (window ``2 * win`` px, centre at win).

    Boxes are PIL's inclusive pixel corners: a box (x0, x1) covers pixels x0..x1.
    """
    n = 2 * win * SS
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    o = win * SS
    if kind == "poly":
        d.polygon([(o + x * SS, o + y * SS) for x, y in g], fill=1)  # type: ignore[union-attr]
    else:
        x0, y0, x1, y1 = g  # type: ignore[misc]
        box = (o + x0 * SS, o + y0 * SS, o + (x1 + 1) * SS - 1, o + (y1 + 1) * SS - 1)
        (d.rectangle if kind == "rect" else d.ellipse)(box, fill=1)
    return np.asarray(im, np.uint8)


def _contours(mask: np.ndarray) -> list[list[list[float]]]:
    """External contours of a supersampled mask, in canvas px relative to the centre."""
    win = mask.shape[0] // (2 * SS)
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if cv2.contourArea(c) < (2 * SS) ** 2:
            continue
        a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
        pts = (a - (SS - 1) / 2) / SS - win
        out.append([[round(float(x), 2), round(float(y), 2)] for x, y in pts])
    return out


def _erode(mask: np.ndarray, px: float) -> np.ndarray:
    r = max(1, int(round(px * SS)) - 1)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return cv2.erode(mask, k)


@lru_cache(maxsize=256)
def fill_region(symbol: str, s: float = HALF) -> np.ndarray:
    """Supersampled mask of the filled symbol (crescent: outer disc minus inner disc)."""
    prims, w = primitives(symbol, s), win_for(s)
    if symbol in NESTED:
        return _prim_mask(*prims[0], w) & (1 - _prim_mask(*prims[1], w))
    out = _prim_mask(*prims[0], w)
    for p in prims[1:]:
        out = out | _prim_mask(*p, w)
    return out


@lru_cache(maxsize=512)
def stroke_loops(symbol: str, width: float, s: float = HALF) -> list[list[list[float]]]:
    """Centrelines of the source's inside strokes: each primitive inset by ``width / 2``."""
    out = []
    for p in primitives(symbol, s):
        out += _contours(_erode(_prim_mask(*p, win_for(s)), width / 2))
    return out


@lru_cache(maxsize=256)
def outline(symbol: str, s: float = HALF) -> list[list[float]]:
    """The filled symbol's outer contour (canvas px, centre-relative, y down)."""
    return max(_contours(fill_region(symbol, s)), key=len)


@lru_cache(maxsize=512)
def profile(symbol: str, s: float, insets: tuple[tuple[str, float], ...]) -> dict:
    """Manufactured geometry for a natural design (canvas px, centre-relative, y down).

    ``{"loops": [{"outer", "holes": {name: [contour, ...]}}], "fill": [contour, ...]}``: one
    loop per drawn outline (the union outline; the crescent's two circles), each with its
    contours inset by every ``insets`` distance (px), and the filled symbol's own outline
    (the crescent's open C). Computed here because it needs OpenCV, which Blender lacks.
    """
    regions = (
        [_prim_mask(*p, win_for(s)) for p in primitives(symbol, s)]
        if symbol in NESTED
        else [fill_region(symbol, s)]
    )
    loops = []
    for m in regions:
        loops.append(
            {
                "outer": max(_contours(m), key=len),
                "holes": {name: _contours(_erode(m, px)) for name, px in insets},
            }
        )
    fill = fill_region(symbol, s)
    return {
        "loops": loops,
        "fill": _contours(fill),
        "fill_inset": {name: _contours(_erode(fill, px)) for name, px in insets},
    }


def geom(symbol: str, style: str, s: float = HALF) -> Geom:
    """The record geometry of one cell as the source draws it."""
    if style == "filled":
        return Geom("poly", {"points": outline(symbol, s)})
    loops = stroke_loops(symbol, WIDTH[style], s)
    return Geom("outline", {"points": loops[0], "loops": loops, "width": WIDTH[style]})


def cell(
    eid: str,
    symbol: str,
    style: str,
    color: list[int],
    row: int,
    col: int,
    xy: list[tuple[float, float]],
    shown: range,
    answer: bool,
    role_style: str | None = None,
) -> Entity:
    """One analogy cell drawn in one style over the frames ``shown``."""
    return Entity(
        eid,
        "analogy_shape",
        "task",
        geom(symbol, style),
        tuple(color),
        [state(x, y, visible=f in shown) for f, (x, y) in enumerate(xy)],
        answer_dependent=answer,
        attrs={
            "symbol": symbol,
            "style": style,
            "final_style": role_style or style,
            "width": WIDTH.get(style),
            "row": row,
            "col": col,
            "outlined": style != "filled",
            # A 2 px stroke loses its chroma to 4:2:0 subsampling (O-10 measurement), so G1
            # uses it to explain pixels but does not score its colour.
            "g1_explain_only": WIDTH.get(style) == 2,
        },
    )


def f_path(dy: int) -> list[tuple[float, float]]:
    """Centre of F on every frame (row centre until 32, linear to the shift by 51)."""
    out = []
    for f in range(FRAMES):
        u = min(max((f - SHOW_F) / (MOVE_END - SHOW_F), 0.0), 1.0)
        out.append((COL_X[2], ROW_Y[1] + math.floor(dy * u + 1e-9)))
    return out


def alike_flags(top: str, bottom: str, s_from: str, s_to: str) -> list[str]:
    """Source rendering defect: a diamond's ``thin_outline`` and ``outline`` draw alike.

    Measured 2026-11-21: both are a 3 px horizontal run on the 45 deg edges (staged clips
    00000544, 00009419, 00002066, 00003551; source/model ink ratio 1.00 against 1.27-1.74
    for every other symbol). The record and the natural design draw the parameters, so the
    natural clip shows a difference the source does not.
    """
    pair = {"thin_outline", "outline"}
    flags = []
    if top == "diamond" and {s_from, s_to} == pair:
        flags.append("diamond_example_change_not_drawn")
    if bottom == "diamond" and s_to in pair:
        flags.append("diamond_answer_weight_drawn_alike")
    return flags


def answer_cells(
    sym: str, s_to: str, color: list[int], e_xy: list[tuple[float, float]], dy: int
) -> list[Entity]:
    """E and F from the style change on: E in ``s_to`` from 22, F sliding by ``dy`` from 32.

    A ``filled`` target is drawn as a thin outline until the final hold (52). Also used by
    ``scripts/blender_train/o13_answer_control.py`` to build wrong-answer records.
    """
    path = f_path(dy)
    if s_to == "filled":
        return [
            cell("cell_E_blink", sym, BLINK, color, 1, 1, e_xy, range(STYLE_E, FINAL), True, s_to),
            cell("cell_E", sym, s_to, color, 1, 1, e_xy, range(FINAL, FRAMES), True),
            cell("cell_F_blink", sym, BLINK, color, 1, 2, path, range(SHOW_F, FINAL), True, s_to),
            cell("cell_F", sym, s_to, color, 1, 2, path, range(FINAL, FRAMES), True),
        ]
    return [
        cell("cell_E", sym, s_to, color, 1, 1, e_xy, range(STYLE_E, FRAMES), True),
        cell("cell_F", sym, s_to, color, 1, 2, path, range(SHOW_F, FRAMES), True),
    ]


@lru_cache(maxsize=256)
def rim_loops(s: float, width: float) -> list[list[list[float]]]:
    """Centreline of the stroke the source draws round a filled crescent's inner disc."""
    inner = _prim_mask(*primitives("crescent", s)[1], win_for(s))
    return _contours(_erode(inner, width / 2))


def with_rims(ents: list[Entity], copy_width: int, skip: tuple[str, ...] = ()) -> list[Entity]:
    """Add the inner-disc rim of every filled crescent, right after its cell.

    Measured 2026-11-21: the source draws a filled crescent as a disc with a background disc
    over it, and that disc keeps an outline in the shape colour: 2 px, except on the filled
    copy that first appears in the answer row (O-13 E at frame 12, O-14 F at 45), where it is
    the width of ``style_from`` (6 px thick in 00003266, 00004407, 00006082: the three
    G1 failures before this rim was drawn). The rim crosses the outer disc's right edge by
    2 px. Rims are G1 parts (``part_of``); the natural designs do not draw them.
    """
    out = []
    for e in ents:
        out.append(e)
        if (
            e.kind != "analogy_shape"
            or e.id in skip
            or e.attrs["symbol"] != "crescent"
            or e.attrs["style"] != "filled"
        ):
            continue
        w = copy_width if e.id in ("cell_E_fill", "cell_F_fill") else 2
        s = e.attrs.get("half", HALF)
        loops = rim_loops(round(s, 2), w)
        out.append(
            Entity(
                e.id + "_rim",
                "analogy_rim",
                "task",
                Geom("outline", {"points": loops[0], "loops": loops, "width": w}),
                e.color,
                [dict(st) for st in e.track],
                answer_dependent=e.answer_dependent,
                attrs={"part_of": e.id, "outlined": True, "g1_explain_only": w == 2},
            )
        )
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-13 record."""
    p = clip.parameters
    a, b, c, d, e, f_ = p["objects"]
    s_from, s_to = p["style_from"], p["style_to"]
    color = list(a["color"])
    dy = OFFSETS[p["move_to"]]
    allf = range(FRAMES)

    def still(o: dict) -> list[tuple[float, float]]:
        return [tuple(o["center"])] * FRAMES  # type: ignore[list-item]

    ents = [
        cell("cell_A", a["symbol"], s_from, color, 0, 0, still(a), allf, False),
        cell("cell_B", b["symbol"], s_to, color, 0, 1, still(b), allf, False),
        cell("cell_C", c["symbol"], s_to, color, 0, 2, still(c), allf, False),
        cell("cell_D", d["symbol"], s_from, color, 1, 0, still(d), allf, False),
    ]
    if WIDTH.get(s_from) == 2:
        # G1's drop and recolour controls act on the first task entity; a thin (explain-only)
        # one would make the recolour control vacuous. A and B never share a style.
        ents[0], ents[1] = ents[1], ents[0]
    sym = d["symbol"]
    ents.append(
        cell("cell_E_fill", sym, "filled", color, 1, 1, still(e), range(SHOW_E, STYLE_E), False)
    )
    ents += answer_cells(sym, s_to, color, still(e), dy)
    ents = with_rims(ents, WIDTH.get(s_from, 2))
    for eid, (cx, cy), until in (
        ("question_E", e["center"], SHOW_E),
        ("question_F", (COL_X[2], ROW_Y[1]), SHOW_F),
    ):
        qx, qy = cx + QMARK_OFFSET[0], cy + QMARK_OFFSET[1]
        ents.append(
            Entity(
                eid,
                "question_mark",
                "marker",
                Geom("text", {"text": "?", "size": 11, "anchor": "mm"}),
                QMARK,
                [state(qx, qy, visible=k < until) for k in range(FRAMES)],
                attrs={"g1_explain_only": True},
            )
        )
    for y in ROW_Y:
        for x in ARROW_X:
            ents.append(
                Entity(
                    f"arrow_{y}_{x}",
                    "analogy_arrow",
                    "static",
                    Geom("poly", {"points": ARROW_POLY}),
                    ARROW,
                    constant_track(FRAMES, x=x, y=y),
                )
            )
    flags = []
    if dy == 0:
        flags.append("no_visible_move")
    flags += alike_flags(a["symbol"], sym, s_from, s_to)
    if f_["center"][1] != ROW_Y[1] + dy:
        raise ValueError(f"{clip.clip_id}: F centre {f_['center']} is not the {dy} px move")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"symbol": sym, "style": s_to, "width": WIDTH.get(s_to), "dy": dy},
        background=BACKGROUND,
        scene={
            "transformation": p["transformation_type"],
            "style_from": s_from,
            "style_to": s_to,
            "move_to": p["move_to"],
            "dy": dy,
            "profiles": {
                "0": profile(a["symbol"], HALF, DIE_INSETS),
                "1": profile(sym, HALF, DIE_INSETS),
            },
            # Thin (2 px) strokes survive only a 2 x 2 opening (O-10).
            "g1_open_px": 2,
        },
        events=[
            {"frame": SHOW_E, "type": "show_e_filled"},
            {"frame": STYLE_E, "type": "style_e"},
            {"frame": SHOW_F, "type": "show_f"},
            {"frame": MOVE_END, "type": "move_done"},
            {"frame": FINAL, "type": "final_hold"},
        ],
        flags=flags,
    )
