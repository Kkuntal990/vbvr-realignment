"""G-194 concentric rings: move both circles until they share the image centre.

Parameters (all 10,000 clips): ``outer_radius`` 300..450 and ``inner_radius`` 100..250
(gap 51..349 px), ``outer_color`` / ``inner_color`` from a 30-colour palette (equal in
4,984 clips, different in 5,016 — the v8 prompt dropped "of the same color"),
``outer_start_position`` (x, y in 307..710) and ``inner_start_position`` (115..910). The
outer circle starts partly off the canvas in many clips (top edge down to y = -143).

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source``):

* 40 frames at 16 fps (30/30 clips); background (251, 253, 250);
* each circle is an 8 px outline whose OUTER edge is at the radius (PIL ``ellipse`` outline
  drawn inward: colour from r - 7.5 to r + 0.5 on 12/12 clips);
* both circles move at once along the straight line from their start to (512, 512): a
  1-D fit of each ring's position along that line (``scripts/blender_train/g194_track.py``)
  gives t = 0 on frames 0..5, t = (f - 5) / 29 on frames 5..34 (0.0345 per frame, e.g.
  frame 20 -> 0.517) and t = 1 on frames 34..39, identical for both rings.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "G-194"
FRAMES, FPS = 40, 16.0
MOVE_START, MOVE_END = 5, 34
CENTRE = (512.0, 512.0)
STROKE = 8.0
BACKGROUND = (251, 253, 250)


def progress(f: int) -> float:
    """Fraction of the way from start to centre on frame ``f``."""
    return min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-194 record."""
    p = clip.parameters
    ents = []
    for name in ("outer", "inner"):
        r = float(p[f"{name}_radius"])
        x0, y0 = (float(v) for v in p[f"{name}_start_position"])
        track = []
        for f in range(FRAMES):
            u = progress(f)
            track.append(state(x0 + (CENTRE[0] - x0) * u, y0 + (CENTRE[1] - y0) * u))
        ents.append(
            Entity(
                f"{name}_ring",
                "hoop",
                "task",
                Geom("ring", {"r": r, "width": STROKE}),
                tuple(int(v) for v in p[f"{name}_color"]),
                track,
                answer_dependent=True,
                attrs={"radius": r, "start": [x0, y0]},
            )
        )
    same = p["outer_color"] == p["inner_color"]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"centre": list(CENTRE), "same_colour": same},
        background=BACKGROUND,
        scene={"move_start": MOVE_START, "move_end": MOVE_END},
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "concentric"},
        ],
        flags=[] if same else ["ring_colours_differ"],
    )
