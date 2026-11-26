"""G-134 select the next figure of a large/small alternating sequence.

Same generator layout as G-131 (all constants and evidence in :mod:`.g131`); differences
measured 2026-11-21 on the 200 staged clips: the candidate row is centred at y = 854 (not
864) and the pentagon and hexagon are squashed into the unit box instead of being regular
(``g131.OUTLINES["G-134"]``). Six shapes (no star), 20 colours, sizes 40-140 in steps of 10.
"""

from __future__ import annotations

from think_gen.blender_train.adapters.g131 import build_family
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-134"


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-134 record."""
    return build_family(clip, FAMILY)
