"""G-38 symmetry (shape): mirror a continuous shape across the vertical axis.

The task is G-37's with a 4-connected shape instead of a random scatter, drawn by a sibling
generator with its own constants; the record is built by :func:`g37.build_symmetry`.

Parameters: ``grid_size`` (8-12), ``color`` (one RGB per clip, uniform in [50, 255]^3, 9,995
distinct over 10,000 clips) and ``shape`` (5-15 cells). **``shape`` stores ``[x, y]`` =
``[col, row]``**, unlike G-37's ``[row, col]`` (asserted by G1: the transposed reading fails).
The answer is the mirror image ``[row, grid_size - 1 - col]`` of every cell.

Drawing, measured 2026-11-23 on staged frames (1024^2, 16 fps):

* cells fill ``[c * cell, (c + 1) * cell)`` in ``color`` over the grid lines; background about
  RGB 251,253,250; grid lines 1 px (drawn 2 px by the rasteriser), about RGB 134,136,133;
* the axis is a black dashed line at x = 511-513 (3 px), dashes 11 px on / 4 px off from
  y = 0, drawn *under* the cells (a mirrored cell covers it as it fades in).

Timing (20 staged clips, start 5.55 +- 0.16, end 43.04 +- 0.17): 49 frames; every mirrored
cell fades in at once, linearly from background to ``color`` between frames 5.55 and 43.04
(first changed frame 6, first full frame 44); the shape holds.

Source register (all 10,000 clips): every shape is one 4-connected region, no duplicate
cell, none in the right half or on the centre column. 146 clips draw ``color`` within 60 RGB
of the background; flagged ``low_contrast_source`` (as G-37).

G1 on 200 staged clips: 200/200, no standard control passed (same opt-ins as G-37).
"""

from __future__ import annotations

from think_gen.blender_train.adapters.g37 import Style, build_symmetry
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-38"
STYLE = Style(
    family=FAMILY,
    cells_key="shape",
    col_row=True,
    frames=49,
    fade_start=5.55,
    fade_end=43.04,
    grid_rgb=(134, 136, 133),
    axis_rgb=(0, 0, 0),
    axis_width=3,
    dash_on=11,
    dash_off=4,
    axis_on_top=False,
    axis_x=512.0,
)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-38 record."""
    return build_symmetry(clip, STYLE)
