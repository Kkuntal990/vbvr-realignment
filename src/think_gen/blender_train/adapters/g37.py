"""G-37 symmetry (random scatter): mirror a scatter of filled cells across the vertical axis.

Parameters give the whole task: ``grid_size`` (8-12), ``color`` (one RGB per clip, uniform in
[50, 255]^3, 9,992 distinct over 10,000 clips), ``initial_scatter`` (5-15 cells,
``[row, col]``) and ``scatter_size`` (= the cell count on all 10,000 clips). The answer is the
mirror image ``[row, grid_size - 1 - col]`` of every cell; no solver choice is left open.

Drawing, measured 2026-11-23 on staged frames (1024^2, 16 fps):

* the canvas is an N x N grid of cells of ``1024 / N`` px; cell ``[r, c]`` fills
  ``[c * cell, (c + 1) * cell) x [r * cell, (r + 1) * cell)`` in ``color``, covering its grid
  lines; background about RGB 251,253,250;
* grid lines 2 px, about RGB 196,198,195;
* the axis is a vertical dashed line at x = 512-513, 2 px, about RGB 96,98,95, drawn from
  y = 0 with dash d = int(cell / 4): d + 1 px on, d - 1 px off (N = 8: 33/31, 9: 29/27,
  10: 26/24, 11: 24/22, 12: 22/20; measured on all five sizes), drawn over the cells (it
  stays visible across a filled cell at the axis). For odd N it runs through the middle of
  the centre column, which never holds a cell (0 of 10,000).

Timing (20 staged clips, fitted per clip, start 4.31 +- 0.17, end 42.82 +- 0.21): 48 frames;
every mirrored cell fades in at once, linearly from background to ``color`` between frames
4.31 and 42.82 (first changed frame 5, first full frame 43); the left cells hold.

Coordinates: ``[row, col]`` (asserted by G1: a transposed record fails every clip).

Source register (all 10,000 clips): no duplicate cell, no cell in the right half or on the
centre column, ``scatter_size`` always equals the cell count. 171 clips draw ``color`` within
60 RGB of the background (the gate's colour tolerance), so the abstract source barely shows
the pattern; policy: follow the parameters, flag ``low_contrast_source`` (the natural design
renders the pattern legibly whatever the colour).

G1 opt-ins (all stricter than the defaults): ``g1_agree_tol`` 15 (a 9-frame delay of the fade
moves a cell by only 0.23 of its distance from the background, inside 60 RGB for most
colours, so the late control passed), ``g1_explain_tol`` 20 (pale fills were explained as
background, so the drop control passed on 00001316 of G-38) and ``g1_recolor_corner``
(mid-grey fills). Mirrored cells are drawn under the grid lines (see :func:`build_symmetry`).
G1 on 200 staged clips: 200/200, no standard control passed; family wrong-answer controls in
``scripts/blender_train/g37_answer_control.py``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-37"
CANVAS = 1024
BACKGROUND = (251, 253, 250)
COLOR_TOL = 60.0  # gate_g1.COLOR_TOL: closer to the background than this is "low contrast"
AGREE_TOL = 15.0
EXPLAIN_TOL = 20.0


@dataclass(frozen=True)
class Style:
    """Per-family drawing and timing constants of the two VBVR symmetry generators."""

    family: str
    cells_key: str
    col_row: bool  # parameters store ``[x, y]`` = ``[col, row]`` (G-38) instead of ``[row, col]``
    frames: int
    fade_start: float
    fade_end: float
    grid_rgb: tuple[int, int, int]
    axis_rgb: tuple[int, int, int]
    axis_width: int
    dash_on: int  # fixed dash pattern (px); 0 = derived from the cell size (G-37)
    dash_off: int
    axis_on_top: bool  # the axis is drawn over the cells (G-37) or under them (G-38)
    axis_x: float  # centre of the axis stroke (G-37: px 512-513; G-38: px 511-513)


STYLE = Style(
    family=FAMILY,
    cells_key="initial_scatter",
    col_row=False,
    frames=48,
    fade_start=4.31,
    fade_end=42.82,
    grid_rgb=(196, 198, 195),
    axis_rgb=(96, 98, 95),
    axis_width=2,
    dash_on=0,
    dash_off=0,
    axis_on_top=True,
    axis_x=512.5,
)


def cells_rc(p: dict, style: Style) -> list[tuple[int, int]]:
    """The filled cells as ``(row, col)`` in parameter order."""
    raw = p[style.cells_key]
    return [(int(b), int(a)) if style.col_row else (int(a), int(b)) for a, b in raw]


def mirror(cells: list[tuple[int, int]], n: int) -> list[tuple[int, int]]:
    """Mirror image of ``cells`` across the vertical axis of an ``n``-column grid."""
    return [(r, n - 1 - c) for r, c in cells]


def lit_share(f: int, style: Style) -> float:
    """How far a mirrored cell has faded in on frame ``f`` (0 = background, 1 = colour)."""
    u = (f - style.fade_start) / (style.fade_end - style.fade_start)
    return min(max(u, 0.0), 1.0)


def _mix(c0: tuple[int, ...], c1: tuple[int, ...], u: float) -> list[int]:
    return [int(round(x + (y - x) * u)) for x, y in zip(c0, c1)]


def dash_pattern(style: Style, n: int) -> tuple[int, int]:
    """(on, off) px of the axis dashes: fixed (G-38) or ``int(cell / 4)`` +- 1 (G-37)."""
    if style.dash_on:
        return style.dash_on, style.dash_off
    d = int(CANVAS / n / 4)
    return d + 1, d - 1


def axis_dashes(style: Style, n: int) -> list[list[list[float]]]:
    """Dash segments of the axis as 2-point loops local to the axis anchor."""
    on, off = dash_pattern(style, n)
    out, y, period = [], 0, on + off
    while y < CANVAS:
        y1 = min(y + on - 1, CANVAS - 1)
        out.append([[0.0, float(y)], [0.0, float(y1)]])
        y += period
    return out


def connected(cells: list[tuple[int, int]]) -> bool:
    """Whether ``cells`` form one 4-connected region."""
    todo, seen = [cells[0]], {cells[0]}
    rest = set(cells)
    while todo:
        r, c = todo.pop()
        for q in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if q in rest and q not in seen:
                seen.add(q)
                todo.append(q)
    return len(seen) == len(rest)


def build_symmetry(clip: SourceClip, style: Style) -> TaskRecord:
    """Build the record of one symmetry clip under ``style``."""
    p = clip.parameters
    n = int(p["grid_size"])
    color = tuple(int(v) for v in p["color"][:3])
    cells = cells_rc(p, style)
    if len(set(cells)) != len(cells):
        raise ValueError(f"{clip.clip_id}: duplicate cells")
    if any(not (0 <= r < n and 0 <= c < n // 2) for r, c in cells):
        raise ValueError(f"{clip.clip_id}: a cell lies outside the left half")
    cell = CANVAS / n
    frames = style.frames
    grid = Entity(
        "grid",
        "grid",
        "static",
        Geom("grid", {"rows": n, "cols": n, "cell": cell, "origin": [0.0, 0.0]}),
        style.grid_rgb,
        constant_track(frames, x=CANVAS / 2, y=CANVAS / 2),
    )
    axis = Entity(
        "axis",
        "axis",
        "static",
        Geom(
            "outline",
            {
                "points": [[0.0, 0.0], [0.0, 1.0]],
                "loops": axis_dashes(style, n),
                "width": style.axis_width,
            },
        ),  # fmt: skip
        style.axis_rgb,
        constant_track(frames, x=style.axis_x, y=0.0),
        attrs=dict(zip(("dash_on", "dash_off"), dash_pattern(style, n))),
    )
    shares = [lit_share(f, style) for f in range(frames)]
    left, right = [], []
    for k, (r, c) in enumerate(cells):
        x, y = (c + 0.5) * cell, (r + 0.5) * cell
        left.append(
            Entity(
                f"cell_{k}",
                "cell",
                "task",
                Geom("rect", {"w": cell, "h": cell}),
                color,
                constant_track(frames, x=x, y=y, lit=1.0),
                attrs={"row": r, "col": c, "side": "left"},
            )
        )
        mc = n - 1 - c
        right.append(
            Entity(
                f"mirror_{k}",
                "cell",
                "task",
                Geom("rect", {"w": cell, "h": cell}),
                color,
                [
                    state((mc + 0.5) * cell, y, color=_mix(BACKGROUND, color, u), lit=round(u, 4))
                    for u in shares
                ],
                answer_dependent=True,
                attrs={"row": r, "col": mc, "side": "right", "mirror_of": f"cell_{k}"},
            )
        )
    # Mirrored cells are drawn *under* the grid: the source shows the grid lines through an
    # empty or fading cell (it covers them only once opaque, where the grid's 3 px edge band
    # explains the difference). Drawn over the grid in background colour, they hid the top
    # border line of row 0 from the grid entity and left a 2 px x cell-wide unexplained blob
    # at the image edge, where the 3 x 3 opening does not remove it (112 of 200 G1 fails).
    if style.axis_on_top:
        order = right + [grid] + left + [axis]
    else:
        order = right + [grid, axis] + left
    contrast = math.dist(color, BACKGROUND)
    flags = ["low_contrast_source"] if contrast < COLOR_TOL else []
    first = next(f for f, u in enumerate(shares) if u > 0)
    full = next(f for f, u in enumerate(shares) if u >= 1.0)
    mid = min(range(frames), key=lambda f: abs(shares[f] - 0.5))
    return TaskRecord(
        family=style.family,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=16.0,
        prompt=clip.prompt,
        entities=order,
        answer={"mirrored": [[r, n - 1 - c] for r, c in cells], "axis_x": CANVAS / 2},
        background=BACKGROUND,
        scene={
            "grid_size": n,
            "cell_px": cell,
            "color": list(color),
            "cells": [[r, c] for r, c in cells],
            "coords": "col_row" if style.col_row else "row_col",
            "contrast_rgb": round(contrast, 1),
            # Flat fills: a 9-frame delay of the 38-frame fade moves a cell by only 0.23 of
            # its colour distance from the background, within 60 RGB for most colours, so
            # the late control passed at the default tolerance.
            "g1_agree_tol": AGREE_TOL,
            # Pale fills within 60 RGB of the background were explained as background, so a
            # missing cell passed the drop control (00001316 of G-38): explain by background
            # and raster within 20 RGB (codec noise on the flat fills is a few RGB).
            "g1_explain_tol": EXPLAIN_TOL,
            # Mid-grey cell colours: the RGB inverse is no change.
            "g1_recolor_corner": True,
        },
        events=[
            {"frame": first, "type": "fade_start"},
            {"frame": mid, "type": "fade_half"},
            {"frame": full, "type": "fade_end"},
        ],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-37 record."""
    return build_symmetry(clip, STYLE)
