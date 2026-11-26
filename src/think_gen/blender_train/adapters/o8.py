"""O-8 shape rotation analogy: A -> B :: C -> ?, the shape turns about its centre.

Facts measured 2026-11-23 on the staged clips (parameter facts on all 10,000):

* 72 frames at 16 fps; background (251, 253, 250).
* Four cells at fixed centres (240, 256), (784, 256), (240, 768), (784, 768); A and B share
  one symbol, C and D another (A != C); all four share one colour (400 colours). A and C
  are drawn at rotation 0, B and D at ``rotation_angle`` (46 values, 15-345 in 7.5 steps).
* Rotation is **clockwise on screen** by ``rotation_angle`` about the cell centre (the
  record's angle convention is counter-clockwise, so states carry ``angle = -rotation``).
* Every shape carries a filled black **marker dot**, radius 12, at (-56, -56) from the
  centre before rotation, turning with the shape and drawn over it (also where it falls
  outside the outline: triangle, kite, heart, star, chevron, minus, diamond). The raw prompt
  explained it ("a small black marker dot to indicate its orientation"); v6/v7 deleted that
  sentence and the audit ruling keeps it deleted, but the generator still draws the dot.
* Symbols are filled with a thin black outline, half-size 80; the library differs from
  O-7/O-10/O-13 (``primitives``): ``cross`` bars 0.3 s, ``plus`` bars 0.4 s, ``T_shape``
  top bar 0.4 s and stem 0.2 s, ``L_shape`` bars 0.4 s, ``arrow`` shaft half-height 0.3 s
  from x -s to 0.3 s, and three symbols of its own: ``kite``, ``chevron``, ``parallelogram``.
* Two black arrows at x 442-582 (3 px shaft to 566, head from 567, half-height 8, tip 582).
* Timing (marker-dot angle tracked on 8 clips, rms 0.2-0.5 deg against the model, confirmed
  by G1 on 200): frames 0-11 a small grey "?" at the D centre; frame 12 it is replaced by a
  copy of C at rotation 0; D then turns linearly, ``angle = R * (f - 12) / 47``, reaching
  ``R`` on frame 59 and holding to 71.
* v8 prompt: one constant text for all 10,000 clips (no shape names: the raw prompt's
  "A (<shape>)" / "C (<shape>)" parentheticals went with the deleted sentence).

Source facts registered (D6, counted over 10,000 by ``symmetry_flags``):

* ``outline_symmetric_example``: B's outline equals A's (the rotation is a symmetry of A),
  so only the marker dot shows the rotation; ``outline_symmetric_answer``: the same for C/D.
  The dot makes both visible in the source, so these are not "no visible change" clips once
  the dot is drawn, and the design carries it as a physical locating pin.
  Counted over all 10,000: 295 example and 294 answer clips (68 both); none refused.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import _rot
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-8"
FRAMES, FPS = 72, 16.0
COPY_STEP, TURN_FRAMES = 12, 47
TURN_END = COPY_STEP + TURN_FRAMES  # 59
BACKGROUND = (251, 253, 250)
ARROW = (0, 0, 0)
ARROW_POLY = [[-70, -1.5], [55, -1.5], [55, -8], [70, 0], [55, 8], [55, 1.5], [-70, 1.5]]
ARROW_X = 512
QMARK = (150, 152, 150)
HALF = 80
DOT = (0, 0, 0)
DOT_AT = (-56.0, -56.0)  # local, y down, before rotation
DOT_R = 12
SS = 4
WIN = 170


def _regular(n: int, r: float, a0: float) -> list[tuple[float, float]]:
    return [
        (r * math.cos(math.radians(a0 + 360 * k / n)), r * math.sin(math.radians(a0 + 360 * k / n)))
        for k in range(n)
    ]


def _star(r: float, inner: float = 0.4) -> list[tuple[float, float]]:
    out = []
    for k in range(10):
        rad = r if k % 2 == 0 else inner * r
        a = math.radians(-90 + 36 * k)
        out.append((rad * math.cos(a), rad * math.sin(a)))
    return out


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def primitives(symbol: str, s: float = HALF) -> list[list[tuple[float, float]]]:
    """Polygons of ``symbol`` (y down, centre 0); compound symbols are overlapping parts."""
    table: dict[str, list[list[tuple[float, float]]]] = {
        "square": [_rect(-s, -s, s, s)],
        "rectangle": [_rect(-1.4 * s, -0.7 * s, 1.4 * s, 0.7 * s)],
        "minus": [_rect(-s, -0.25 * s, s, 0.25 * s)],
        "cross": [_rect(-s, -0.3 * s, s, 0.3 * s), _rect(-0.3 * s, -s, 0.3 * s, s)],
        "plus": [_rect(-s, -0.4 * s, s, 0.4 * s), _rect(-0.4 * s, -s, 0.4 * s, s)],
        "L_shape": [_rect(-s, -s, -0.6 * s, s), _rect(-s, 0.6 * s, s, s)],
        "T_shape": [_rect(-s, -s, s, -0.6 * s), _rect(-0.2 * s, -s, 0.2 * s, s)],
        "diamond": [[(0, -s), (s, 0), (0, s), (-s, 0)]],
        "rhombus": [[(0, -s), (0.7 * s, 0), (0, s), (-0.7 * s, 0)]],
        "triangle": [[(0, -s), (s, s), (-s, s)]],
        "trapezoid": [[(-0.5 * s, -s), (0.5 * s, -s), (s, s), (-s, s)]],
        "parallelogram": [[(-0.7 * s, -s), (1.3 * s, -s), (0.7 * s, s), (-1.3 * s, s)]],
        "kite": [[(0, -s), (0.4 * s, -0.2 * s), (0, 0.6 * s), (-0.4 * s, -0.2 * s)]],
        "chevron": [
            [
                (-s, -0.5 * s),
                (0, 0.5 * s),
                (s, -0.5 * s),
                (0.6 * s, -0.8 * s),
                (0, 0.1 * s),
                (-0.6 * s, -0.8 * s),
            ]
        ],  # fmt: skip
        "heart": [
            [
                (0.3 * s, -0.5 * s),
                (0, -0.2 * s),
                (-0.3 * s, -0.5 * s),
                (-0.7 * s, 0),
                (0, s),
                (0.7 * s, 0),
            ]
        ],  # fmt: skip
        "arrow": [
            [
                (0.3 * s, -s),
                (0.3 * s, -0.3 * s),
                (-s, -0.3 * s),
                (-s, 0.3 * s),
                (0.3 * s, 0.3 * s),
                (0.3 * s, s),
                (s, 0),
            ]
        ],  # fmt: skip
        "hexagon": [_regular(6, s, 0)],
        "octagon": [_regular(8, s, -90)],
        "pentagon": [_regular(5, s, -90)],
        "star": [_star(s)],
    }
    return table[symbol]


SYMBOLS = (
    "square", "rectangle", "minus", "cross", "plus", "L_shape", "T_shape", "diamond", "rhombus",
    "triangle", "trapezoid", "parallelogram", "kite", "chevron", "heart", "arrow", "hexagon",
    "octagon", "pentagon", "star",
)  # fmt: skip


@lru_cache(maxsize=64)
def fill_region(symbol: str, s: float = HALF) -> np.ndarray:
    """Supersampled mask (window ``2 * WIN`` px, centre at WIN) of the filled symbol."""
    n = 2 * WIN * SS
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    o = WIN * SS
    for poly in primitives(symbol, s):
        d.polygon([(o + x * SS, o + y * SS) for x, y in poly], fill=1)
    return np.asarray(im, np.uint8)


@lru_cache(maxsize=64)
def outline(symbol: str, s: float = HALF) -> list[list[float]]:
    """The filled symbol's outer contour (canvas px, centre-relative, y down)."""
    cs, _ = cv2.findContours(fill_region(symbol, s), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    a = cv2.approxPolyDP(c, 0.5 * SS, True)[:, 0, :].astype(float)
    pts = (a - (SS - 1) / 2) / SS - WIN
    return [[round(float(x), 2), round(float(y), 2)] for x, y in pts]


@lru_cache(maxsize=64)
def symmetry_order(symbol: str) -> int:
    """Largest n such that a turn by 360/n maps the outline onto itself (IoU > 0.98)."""
    m = fill_region(symbol).astype(np.float32)
    c = (m.shape[1] / 2 - 0.5, m.shape[0] / 2 - 0.5)
    for n in (8, 6, 5, 4, 3, 2):
        rot = cv2.warpAffine(m, cv2.getRotationMatrix2D(c, 360 / n, 1.0), m.shape[::-1])
        inter = float(np.minimum(m, rot).sum())
        union = float(np.maximum(m, rot).sum())
        if inter / union > 0.98:
            return n
    return 1


def outline_unchanged(symbol: str, rotation: float) -> bool:
    """Whether turning ``symbol`` by ``rotation`` leaves its outline unchanged."""
    n = symmetry_order(symbol)
    step = 360.0 / n
    r = rotation % step
    return n > 1 and min(r, step - r) < 1e-6


def turn(rotation: float, f: int) -> float:
    """D's clockwise rotation (degrees) on frame ``f``."""
    return rotation * min(max((f - COPY_STEP) / TURN_FRAMES, 0.0), 1.0)


def dot_xy(cx: float, cy: float, cw: float) -> tuple[float, float]:
    """Marker dot centre for a shape at (cx, cy) turned clockwise by ``cw`` degrees."""
    ((dx, dy),) = _rot([DOT_AT], -cw)
    return cx + dx, cy + dy


def _cell(eid: str, o: dict, row: int, col: int, answer: bool, track: list[dict]) -> Entity:
    return Entity(
        eid,
        "analogy_shape",
        "task",
        Geom("poly", {"points": outline(o["symbol"])}),
        tuple(o["color"]),
        track,
        answer_dependent=answer,
        attrs={"symbol": o["symbol"], "row": row, "col": col, "outlined": True},
    )


def _dot(eid: str, of: str, track: list[dict], answer: bool) -> Entity:
    return Entity(
        eid,
        "orientation_dot",
        "task",
        Geom("circle", {"r": DOT_R}),
        DOT,
        track,
        answer_dependent=answer,
        attrs={"part_of": of},
    )


def answer_cells(d: dict, rotation: float) -> list[Entity]:
    """D and its dot, hidden before 12, turning to ``rotation`` by 59.

    Also used by ``scripts/blender_train/o8_answer_control.py`` for wrong-answer records.
    """
    cx, cy = d["center"]
    shape, dot = [], []
    for f in range(FRAMES):
        cw = turn(rotation, f)
        on = f >= COPY_STEP
        shape.append(state(cx, cy, angle=-cw, visible=on))
        dot.append(state(*dot_xy(cx, cy, cw), visible=on))
    return [_cell("cell_D", d, 1, 1, True, shape), _dot("dot_D", "cell_D", dot, True)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-8 record."""
    p = clip.parameters
    a, b, c, d = p["objects"]
    rot = float(p["rotation_angle"])
    if a["symbol"] != b["symbol"] or c["symbol"] != d["symbol"]:
        raise ValueError(f"{clip.clip_id}: row symbols differ")
    if float(a["rotation"]) != 0 or float(c["rotation"]) != 0:
        raise ValueError(f"{clip.clip_id}: A/C not at rotation 0")
    if float(b["rotation"]) != rot or float(d["rotation"]) != rot:
        raise ValueError(f"{clip.clip_id}: B/D rotation is not rotation_angle")
    if not (a["color"] == b["color"] == c["color"] == d["color"]):
        raise ValueError(f"{clip.clip_id}: colours differ")
    ents: list[Entity] = []
    for eid, o, row, col, cw in (
        ("A", a, 0, 0, 0.0),
        ("B", b, 0, 1, rot),
        ("C", c, 1, 0, 0.0),
    ):
        cx, cy = o["center"]
        ents.append(_cell(f"cell_{eid}", o, row, col, False,
                          constant_track(FRAMES, x=cx, y=cy, angle=-cw)))  # fmt: skip
        dx, dy = dot_xy(cx, cy, cw)
        ents.append(_dot(f"dot_{eid}", f"cell_{eid}", constant_track(FRAMES, x=dx, y=dy), False))
    ents += answer_cells(d, rot)
    qx, qy = d["center"]
    ents.append(
        Entity(
            "question_mark",
            "question_mark",
            "marker",
            Geom("text", {"text": "?", "size": 11, "anchor": "mm"}),
            QMARK,
            [state(qx - 3, qy - 1, visible=f < COPY_STEP) for f in range(FRAMES)],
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
    if outline_unchanged(a["symbol"], rot):
        flags.append("outline_symmetric_example")
    if outline_unchanged(c["symbol"], rot):
        flags.append("outline_symmetric_answer")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"symbol": d["symbol"], "rotation_cw": rot},
        background=BACKGROUND,
        scene={
            "transformation": p["transformation_type"],
            "rotation_cw": rot,
            "symbols": {"0": a["symbol"], "1": c["symbol"]},
            "outlines": {"0": outline(a["symbol"]), "1": outline(c["symbol"])},
            "dot_at": list(DOT_AT),
            "dot_r": DOT_R,
        },
        events=[
            {"frame": COPY_STEP, "type": "reveal_copy"},
            {"frame": TURN_END, "type": "turn_done"},
        ],
        flags=flags,
    )
