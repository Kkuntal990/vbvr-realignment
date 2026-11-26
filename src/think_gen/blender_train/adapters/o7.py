"""O-7 shape colour analogy: A -> B :: C -> ?, the colour changes.

Facts measured 2026-11-23 on the staged clips (parameter facts on all 10,000):

* 60 frames at 16 fps; background (251, 253, 250); nothing moves.
* Four cells at fixed centres (255, 256), (769, 256), (255, 768), (769, 768). A and B share
  one symbol, C and D another (A != C); A and C are ``source_color``, B and D
  ``target_color`` (10,000/10,000). 400 colours, 380 symbol pairs.
* Two black arrows at x 482-542 (the O-10 arrow: 3 px shaft to x 527, head to 542,
  half-height 8) on both rows.
* Symbols are filled in their colour with a thin black outline, half-size **75** (O-10/O-13
  use 80), PIL boxes with ``int()`` truncation (minus 18.75 -> 18). Differences from the
  O-10/O-13 library (``PRIMITIVES``):
  - ``plus`` bars are s/3 wide (25 px), ``cross`` bars s/4 (18 px); ``T_shape`` top bar s/3,
    stem s/6; ``L_shape`` bars s/3; ``arrow`` shaft half-height s/2 from x 0;
  - ``heart`` is two discs of radius 0.4 s at (+-0.3 s, -0.2 s) and a downward triangle
    (+-0.5 s, -0.2 s) -> (0, s), each outlined (internal seams);
  - ``star`` is the pentagram {5/2} of the radius-s pentagon, filled even-odd: five points
    around an **empty** central pentagon (the hole is background);
  - compound symbols are overlapping primitives, each outlined (seams; ``outlined`` attr).
* Timing (D-cell interior colour, 6 clips by eye and 20 by fit, confirmed by G1 on 200):
  frames 0-14 a small grey "?" at the D centre; frame 15 it is replaced by a copy of C in
  ``source_color``; its colour then moves linearly in RGB, ``u = (f - 15) / 29``, reaching
  ``target_color`` on frame 44 and holding.
* v8 prompts: one template over all 10,000 (shape words only, no colour words; the 1,438
  ``a unknown`` article defects of the raw prompt were removed by v3/v7).

Source defects (D6):

* ``near_identical_colors``: 42 of 10,000 clips change colour by less than 25 RGB (min 8.3).
  The change is not legible (the verifier's own separation bar is 25 RGB), so the design
  refuses these clips (``designs/o7.py``); the record keeps them for G1.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-7"
FRAMES, FPS = 60, 16.0
COPY_STEP, FADE_END = 15, 44
BACKGROUND = (251, 253, 250)
ARROW = (0, 0, 0)
ARROW_POLY = [[-30, -1.5], [15, -1.5], [15, -8], [30, 0], [15, 8], [15, 1.5], [-30, 1.5]]
ARROW_X = 512
QMARK = (150, 152, 150)
HALF = 75
MIN_LEGIBLE_RGB = 25.0
TRIM_PX = 4.0  # black trim cap of the natural light box, source px
SS = 4  # supersampling for contour extraction
WIN = 160  # half window (px) that holds any symbol


def _t(v: float) -> int:
    """The generator's integer truncation (``int()``, towards zero)."""
    return int(v)


def _regular(n: int, r: float, a0: float) -> list[tuple[float, float]]:
    return [
        (r * math.cos(math.radians(a0 + 360 * k / n)), r * math.sin(math.radians(a0 + 360 * k / n)))
        for k in range(n)
    ]


def _box(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
    return (_t(x0), _t(y0), _t(x1), _t(y1))


def primitives(symbol: str, s: float = HALF) -> list[tuple[str, object]]:
    """Drawing primitives of ``symbol`` (y down, centre 0), in the generator's draw order.

    ``("rect" | "ellipse", (x0, y0, x1, y1))`` inclusive boxes, ``("poly", points)`` or
    ``("pentagram", points)`` (a self-intersecting polygon filled even-odd).
    """
    pent = _regular(5, s, -90)
    table: dict[str, list[tuple[str, object]]] = {
        "square": [("rect", _box(-s, -s, s, s))],
        "rectangle": [("rect", _box(-1.4 * s, -0.7 * s, 1.4 * s, 0.7 * s))],
        "minus": [("rect", _box(-s, -s / 4, s, s / 4))],
        "plus": [("rect", _box(-s, -s / 3, s, s / 3)), ("rect", _box(-s / 3, -s, s / 3, s))],
        "cross": [("rect", _box(-s / 4, -s, s / 4, s)), ("rect", _box(-s, -s / 4, s, s / 4))],
        "L_shape": [("rect", _box(-s, -s, -s + s / 3, s)), ("rect", _box(-s, s - s / 3, s, s))],
        "T_shape": [("rect", _box(-s, -s, s, -s + s / 3)), ("rect", _box(-s / 6, -s, s / 6, s))],
        "circle": [("ellipse", _box(-s, -s, s, s))],
        "oval": [("ellipse", _box(-1.4 * s, -0.7 * s, 1.4 * s, 0.7 * s))],
        "crescent": [
            ("ellipse", _box(-s, -s, s, s)),
            ("hole_ellipse", _box(-0.375 * s, -0.7 * s, 1.025 * s, 0.7 * s)),
        ],
        "diamond": [("poly", [(0, -s), (s, 0), (0, s), (-s, 0)])],
        "rhombus": [("poly", [(0, -s), (0.7 * s, 0), (0, s), (-0.7 * s, 0)])],
        "triangle": [("poly", [(0, -s), (s, s), (-s, s)])],
        "trapezoid": [("poly", [(-0.5 * s, -s), (0.5 * s, -s), (s, s), (-s, s)])],
        "hexagon": [("poly", _regular(6, s, 0))],
        "octagon": [("poly", _regular(8, s, -90))],
        "pentagon": [("poly", pent)],
        "star": [("pentagram", [pent[k] for k in (0, 2, 4, 1, 3)])],
        "heart": [
            ("ellipse", _box(-0.7 * s, -0.6 * s, 0.1 * s, 0.2 * s)),
            ("ellipse", _box(-0.1 * s, -0.6 * s, 0.7 * s, 0.2 * s)),
            ("poly", [(-0.5 * s, -0.2 * s), (0.5 * s, -0.2 * s), (0, s)]),
        ],
        "arrow": [
            ("poly", [(0, -s), (0, -s / 2), (-s, -s / 2), (-s, s / 2), (0, s / 2), (0, s), (s, 0)])
        ],
    }
    return table[symbol]


SYMBOLS = (
    "square", "rectangle", "minus", "plus", "cross", "L_shape", "T_shape", "circle", "oval",
    "crescent", "diamond", "rhombus", "triangle", "trapezoid", "hexagon", "octagon", "pentagon",
    "star", "heart", "arrow",
)  # fmt: skip


@lru_cache(maxsize=64)
def fill_region(symbol: str, s: float = HALF) -> np.ndarray:
    """Supersampled mask (window ``2 * WIN`` px, centre at WIN) of the filled symbol."""
    n = 2 * WIN * SS
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    o = WIN * SS
    for kind, g in primitives(symbol, s):
        if kind in ("poly", "pentagram"):
            # PIL fills a self-intersecting polygon even-odd: the pentagram keeps its centre
            # empty, exactly as the source draws the star.
            d.polygon([(o + x * SS, o + y * SS) for x, y in g], fill=1)  # type: ignore[union-attr]
            continue
        x0, y0, x1, y1 = g  # type: ignore[misc]
        box = (o + x0 * SS, o + y0 * SS, o + (x1 + 1) * SS - 1, o + (y1 + 1) * SS - 1)
        if kind == "rect":
            d.rectangle(box, fill=1)
        elif kind == "ellipse":
            d.ellipse(box, fill=1)
        else:  # hole_ellipse: a background disc drawn over the shape
            d.ellipse(box, fill=0)
    return np.asarray(im, np.uint8)


def _contours(mask: np.ndarray, mode: int = cv2.RETR_EXTERNAL) -> list[list[list[float]]]:
    """Contours of a supersampled mask, in canvas px relative to the centre."""
    cs, _ = cv2.findContours(mask, mode, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if cv2.contourArea(c) < (2 * SS) ** 2:
            continue
        a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
        pts = (a - (SS - 1) / 2) / SS - WIN
        out.append([[round(float(x), 2), round(float(y), 2)] for x, y in pts])
    return out


@lru_cache(maxsize=64)
def outline(symbol: str, s: float = HALF) -> list[list[float]]:
    """The filled symbol's outer contour (canvas px, centre-relative, y down)."""
    return max(_contours(fill_region(symbol, s)), key=len)


@lru_cache(maxsize=64)
def holes(symbol: str, s: float = HALF) -> list[list[list[float]]]:
    """Interior holes of the filled symbol (the star's central pentagon), canvas px."""
    m = fill_region(symbol, s)
    cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for c, h in zip(cs, hier[0]):
        if h[3] < 0 or cv2.contourArea(c) < (2 * SS) ** 2:
            continue
        a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
        pts = (a - (SS - 1) / 2) / SS - WIN
        out.append([[round(float(x), 2), round(float(y), 2)] for x, y in pts])
    return out


def _loops(mask: np.ndarray) -> list[dict]:
    """``[{"outer", "holes"}]`` regions of a supersampled mask (canvas px, centre-relative)."""
    cs, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if hier is None:
        return []

    def pts(c: np.ndarray) -> list[list[float]]:
        a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
        q = (a - (SS - 1) / 2) / SS - WIN
        return [[round(float(x), 2), round(float(y), 2)] for x, y in q]

    out = []
    for i, (c, h) in enumerate(zip(cs, hier[0])):
        if h[3] >= 0 or cv2.contourArea(c) < (2 * SS) ** 2:
            continue
        kids = [
            pts(cs[j]) for j, hj in enumerate(hier[0])
            if hj[3] == i and cv2.contourArea(cs[j]) >= (2 * SS) ** 2
        ]  # fmt: skip
        out.append({"outer": pts(c), "holes": kids})
    return out


@lru_cache(maxsize=64)
def profile(symbol: str, trim: float = TRIM_PX) -> dict:
    """Manufactured light-box geometry for ``designs/o7.py`` (canvas px, centre-relative).

    ``body``: the sign's return (its full outline; the star's central pentagon is pulled 2 px
    inward so the five points stay one piece); ``face``: the lit acrylic face, the outline
    inset by ``trim`` px (the black trim cap that stands in for the source's outline).
    Computed here because it needs OpenCV, which Blender's Python lacks.
    """
    body = [{"outer": outline(symbol), "holes": holes(symbol)}]
    if symbol == "star":
        hole = holes(symbol)[0]
        k = 1 - 2.0 / max(math.hypot(x, y) for x, y in hole)
        body[0]["holes"] = [[[round(x * k, 2), round(y * k, 2)] for x, y in hole]]
    r = max(1, int(round(trim * SS)) - 1)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    face = _loops(cv2.erode(fill_region(symbol), kern))
    return {"body": body, "face": face}


def geom(symbol: str, s: float = HALF) -> Geom:
    """Record geometry of one cell: the outline polygon (the star as its even-odd pentagram)."""
    if symbol == "star":
        ((_, pts),) = primitives(symbol, s)
        return Geom("poly", {"points": [[round(x, 2), round(y, 2)] for x, y in pts]})  # type: ignore[union-attr]
    return Geom("poly", {"points": outline(symbol, s)})


def color_at(src: list[int], tgt: list[int], f: int) -> list[int]:
    """D's colour on frame ``f`` (the copy of C from 15, linear in RGB to the target by 44)."""
    u = min(max((f - COPY_STEP) / (FADE_END - COPY_STEP), 0.0), 1.0)
    return [int(round(a + (b - a) * u)) for a, b in zip(src, tgt)]


def _cell(eid: str, o: dict, row: int, col: int, answer: bool, track: list[dict]) -> Entity:
    return Entity(
        eid,
        "analogy_shape",
        "task",
        geom(o["symbol"]),
        tuple(o["color"]),
        track,
        answer_dependent=answer,
        attrs={"symbol": o["symbol"], "row": row, "col": col, "outlined": True},
    )


def d_track(center: list[int], src: list[int], tgt: list[int]) -> list[dict]:
    """D: hidden before the copy step, then C's colour fading to ``tgt``."""
    cx, cy = center
    return [
        state(cx, cy, visible=f >= COPY_STEP, color=color_at(src, tgt, f)) for f in range(FRAMES)
    ]


def color_gap(p: dict) -> float:
    """RGB distance between the source and target colours."""
    return float(np.linalg.norm(np.subtract(p["source_color"], p["target_color"])))


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-7 record."""
    p = clip.parameters
    a, b, c, d = p["objects"]
    src, tgt = list(p["source_color"]), list(p["target_color"])
    if not (a["color"] == c["color"] == src and b["color"] == d["color"] == tgt):
        raise ValueError(f"{clip.clip_id}: colours do not follow source/target")
    if a["symbol"] != b["symbol"] or c["symbol"] != d["symbol"]:
        raise ValueError(f"{clip.clip_id}: row symbols differ")

    def still(o: dict) -> list[dict]:
        return constant_track(FRAMES, x=o["center"][0], y=o["center"][1])

    ents = [
        _cell("cell_A", a, 0, 0, False, still(a)),
        _cell("cell_B", b, 0, 1, False, still(b)),
        _cell("cell_C", c, 1, 0, False, still(c)),
        _cell("cell_D", d, 1, 1, True, d_track(d["center"], src, tgt)),
    ]
    qx, qy = d["center"]
    ents.append(
        Entity(
            "question_mark",
            "question_mark",
            "marker",
            Geom("text", {"text": "?", "size": 11, "anchor": "mm"}),
            QMARK,
            [state(qx, qy - 1, visible=f < COPY_STEP) for f in range(FRAMES)],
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
    gap = color_gap(p)
    if gap < MIN_LEGIBLE_RGB:
        flags.append("near_identical_colors")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"symbol": d["symbol"], "color": tgt},
        background=BACKGROUND,
        scene={
            "transformation": p["transformation_type"],
            "source_color": src,
            "target_color": tgt,
            "color_gap": round(gap, 2),
            "symbols": {"0": a["symbol"], "1": c["symbol"]},
            "profiles": {"0": profile(a["symbol"]), "1": profile(c["symbol"])},
        },
        events=[
            {"frame": COPY_STEP, "type": "reveal_copy"},
            {"frame": FADE_END, "type": "color_done"},
        ],
        flags=flags,
    )
