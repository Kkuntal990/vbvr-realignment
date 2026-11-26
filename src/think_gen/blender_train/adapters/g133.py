"""G-133 select the next figure of a decreasing-size sequence.

Same generator layout as G-131 (all layout constants and their evidence in :mod:`.g131`):
3 sequence items + 4 candidates, slots, fit scale ``FIT = 109``, the seven outlines (regular
pentagon, hexagon and star of circumradius 0.55), the red ring growing on the answer from
frame 5 to 29 over 60 frames at 16 fps. Measured 2026-11-23 on the 200 staged clips:

* the sequence shrinks by a constant step and the answer continues it (10,000 / 10,000);
  sizes 44..160, so the answer is the smallest item and, after the fit scale, 30..67 px;
* the candidates are always the answer plus one wrong-colour, one wrong-shape and one
  wrong-size decoy (10,000 / 10,000); 7 shapes, 30 colours;
* **the ring has a floor.** Its full outer radius is G-131's ``0.78 * eff - 0.2`` but never
  under ``RING_FLOOR`` = 30.4 px. Measured on final frames of 200 staged clips (answers not
  drawn in red): answers over 45 px fit 0.772 * eff - 0.10 (81 clips); every answer from
  30.4 to 37.5 px has an outer radius of 30.3 px; residual against the floored rule at most
  1.3 px (95th percentile 1.0 px). G-131 never reaches the floor (its answer is the largest
  item), so the G-131 rule alone failed G1 on 5 of 30 G-133 clips (mark agreement).

G1 (gate_g1, 200 staged clips, 20 controls): 200 / 200, no control wrongly passed; ring on
each of the three other candidates (``scripts/blender_train/g133_answer_control.py``, 40
clips): 0 / 120 wrongly passed.

Defect register (counts over all 10,000 clips): ``near_colour_decoy`` -- the wrong-colour
decoy is within 50 RGB of the sequence colour (G-131's flag and threshold): **71 clips**, 47
of them under 30 RGB, from three palette pairs: dark orange (255, 140, 0) / orange
(255, 165, 0) 25 apart (28 clips), dim grey (105, 105, 105) / grey (120, 120, 120) 26 apart
(19), azure (0, 128, 255) / dodger blue (30, 144, 255) 34 apart (24). The abstract source is
itself hard to read there; the record keeps the source colours, and the design refuses the
47 clips under 30 RGB (``designs/g133.py`` ``NEAR_REFUSE``; rendered they fall under the
verifier's 25 RGB identity floor).
"""

from __future__ import annotations

from think_gen.blender_train.adapters import g131
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Geom, TaskRecord, state

FAMILY = "G-133"
RING_FLOOR = 30.4  # canvas px, full outer radius of the ring on the smallest answers


def mark_full_radius(answer_eff: float) -> float:
    """Outer radius of the finished mark (canvas px)."""
    return round(max(g131.mark_full_radius("G-131", answer_eff), RING_FLOOR), 2)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-133 record."""
    rec = g131.build_family(clip, "G-131")
    rec.family = FAMILY
    mark = rec.entity("mark")
    answer_eff = rec.entity(mark.attrs["target"]).attrs["eff"]
    r_full = mark_full_radius(answer_eff)
    mark.geom = Geom("ring", {"r": r_full, "width": g131.MARK_WIDTH})
    r0 = g131.MARK_R0["G-131"]
    track = []
    for f, s in enumerate(mark.track):
        if f < g131.MARK_ON:
            track.append(dict(s))
            continue
        t = (min(f, g131.MARK_FULL) - g131.MARK_ON) / (g131.MARK_FULL - g131.MARK_ON)
        track.append(state(s["x"], s["y"], scale=round((r0 + (r_full - r0) * t) / r_full, 4)))
    mark.track = track
    return rec
