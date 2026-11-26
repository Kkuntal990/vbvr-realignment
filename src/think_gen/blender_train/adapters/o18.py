"""O-18 glass refraction: draw the refracted ray from the hit point to the image margin.

The generator source survives (``vbvr-realignment/outputs/theme-smoke/repos/
O-18_glass_refraction_data-generator``, commit e62ec8e, 2026-02-16); every constant below is
read from it and re-measured on staged clips.

Parameters (all 10,000 clips, profiled 2026-11-21): ``n_air`` is 1.0; ``n_glass`` 1.30-2.00
and ``theta_incident_degrees`` 5-80 are stated in the v8 prompt (2 and 1 decimals). The
incident ray starts on the 50 px margin (``x = 50`` on 4,678 clips, ``y = 50`` on 5,322, so
it is always on canvas) and ends at the hit ``(512, 512)``; the refracted ray starts at the
hit and ends on the margin (``y = 974``, or ``x = 974`` on 123 clips). Snell's law holds to
0.01 deg on 10,000 of 10,000 and both stored angles match the start / end points.

Drawing (generator source; 1024^2, 16 fps, 70 frames on 200 of 200 staged clips):

* glass surface: black 3 px line on row 512 (rows 511-513), across the full width; 1 px
  grey (100, 100, 100) 45 deg hatching below it from row 517 (removed by G1's opening, not
  modelled);
* normal: 1 px grey (150, 150, 150) vertical line at x = 512, rows 482-542; only rows
  516-542 are modelled (above the surface it lies inside ``LABEL_BOX``);
* rays: 3 px, blue (0, 0, 255) incident and red (255, 0, 0) refracted, each with an open
  arrowhead of two 15 px strokes at +-30 deg from the backward direction;
* timing: frames 0-14 hold the first state; transition frame ``i`` (0-39) is clip frame
  ``15 + i`` and draws the red ray to fraction ``i / 39`` (none at ``i = 0``), so red first
  shows on frame 16 and is full on frame 54 (measured on 4 clips: fraction
  ``(f - 15) / 39`` to +-0.003); frames 55-69 hold the final state;
* an angle arc (r = 40) and a "theta = NN deg" label (``f"{theta:.0f}"``) at (552, 472) are
  drawn on frames 0-26 (``progress < 0.3``; measured: gone from frame 27 on 200 of 200).
  They are not task state for G1 (``g1_ignore``); the design prints the label on the
  worksheet for the same frames.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-18"
HOLD, TRANSITION = 15, 40
FRAMES, FPS = HOLD + TRANSITION + HOLD, 16.0
LABEL_END = HOLD + 11  # progress i / 39 < 0.3 for i <= 11 -> frames 0..26
HIT = (512.0, 512.0)
SURFACE_Y, SURFACE_H = 512.0, 3.0
RAY_W = 3.0
HEAD_LEN, HEAD_DEG = 15.0, 30.0
BLUE, RED, BLACK = (0, 0, 255), (255, 0, 0), (0, 0, 0)
NORMAL_GREY = (150, 150, 150)
BACKGROUND = (251, 253, 250)
# Arc (x 472-512, y 472-512) and label (x 552-~640, y 472-~497) on frames 0-26; the incident
# arrowhead also lies inside it.
LABEL_BOX = [468, 466, 644, 509]
NORMAL_LOW = (516, 542)  # the normal below the surface band (rows, inclusive)
COINCIDE_DEG = 6.0  # a 3 px stroke this close to horizontal loses its chroma (4:2:0)
# An incident wing leaves the hit ON the surface row: within this angle of horizontal its
# whole 15 px stays within 4.5 px of row 512, i.e. on the black band, where 4:2:0 chroma
# averages it with black (measured: clip 00000057, wing at 189.5 deg, agreement 0.39).
SURFACE_DEG = math.degrees(math.asin((SURFACE_H + RAY_W) / 2 / HEAD_LEN))
# The normal below the surface is 1 px wide; a refracted ray passing within this many px of
# it at the normal's lowest row bleeds red into it (clip 00000106, theta_r 5 deg: 0.0).
NORMAL_BLEED_PX = 6.0


def grow(frame: int) -> float:
    """Refracted-ray length fraction at ``frame`` (0 before frame 16, 1 from frame 54)."""
    return min(max((frame - HOLD) / (TRANSITION - 1), 0.0), 1.0)


def label_text(theta_incident: float) -> str:
    """The source's angle label, e.g. ``"θ = 70°"``."""
    return f"θ = {theta_incident:.0f}°"


def _angle(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Direction a -> b in degrees, counter-clockwise, y up."""
    return math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))


def _gap(a: float, b: float) -> float:
    """Unsigned angle between two directions in degrees (0-180)."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _head(
    eid: str, color, track, back_deg: float, answer: bool, flat_deg: float = COINCIDE_DEG
) -> list[Entity]:
    """Two arrowhead strokes leaving the tip at +-HEAD_DEG around ``back_deg``.

    A stroke within ``flat_deg`` of horizontal is explain-only (colour not measurable).
    """
    out = []
    for k, sign in (("l", 1), ("r", -1)):
        a = back_deg + sign * HEAD_DEG
        e = Entity(
            f"{eid}_{k}",
            "arrowhead",
            "static",
            Geom("segment", {"length": HEAD_LEN, "width": RAY_W}),
            color,
            [dict(s, angle=round(a, 3)) for s in track],
            answer_dependent=answer,
        )
        if min(_gap(a, 0.0), _gap(a, 180.0)) < flat_deg:
            # Measured on O-19 (same drawing code): a 3 px stroke within a few degrees of
            # horizontal decodes dull; it explains its pixels but its colour is not scored.
            e.attrs["g1_explain_only"] = True
        out.append(e)
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-18 record."""
    p = clip.parameters
    inc = next(o for o in p["objects"] if o["type"] == "incident")
    ref = next(o for o in p["objects"] if o["type"] == "refracted")
    start = (float(inc["start"][0]), float(inc["start"][1]))
    end = (float(ref["end"][0]), float(ref["end"][1]))
    a_inc = _angle(start, HIT)
    a_ref = _angle(HIT, end)
    len_inc = math.dist(start, HIT)
    len_ref = math.dist(HIT, end)
    ref_track, tip_track = [], []
    for f in range(FRAMES):
        u = grow(f)
        on = u > 0
        ref_track.append(state(*HIT, angle=a_ref, scale=round(u, 5), visible=on))
        tx = HIT[0] + (end[0] - HIT[0]) * u
        ty = HIT[1] + (end[1] - HIT[1]) * u
        tip_track.append(state(tx, ty, visible=on))
    ents = [
        Entity(
            "normal",
            "surface_normal",
            "static",
            Geom("rect", {"w": 1, "h": NORMAL_LOW[1] - NORMAL_LOW[0] + 1, "width": 1}),
            NORMAL_GREY,
            constant_track(FRAMES, x=512, y=(NORMAL_LOW[0] + NORMAL_LOW[1]) / 2),
        ),
        Entity(
            "glass_surface",
            "glass_surface",
            "marker",
            Geom("rect", {"w": 1040, "h": SURFACE_H}),
            BLACK,
            constant_track(FRAMES, x=512, y=SURFACE_Y),
        ),
        Entity(
            "incident_ray",
            "light_ray",
            "marker",
            Geom("segment", {"length": len_inc, "width": RAY_W}),
            BLUE,
            constant_track(FRAMES, x=start[0], y=start[1], angle=a_inc),
        ),
    ]
    ents += _head("incident_head", BLUE, constant_track(FRAMES, x=HIT[0], y=HIT[1]),
                  a_inc + 180.0, False, SURFACE_DEG)  # fmt: skip
    drop = NORMAL_LOW[1] - HIT[1]
    if abs(end[0] - HIT[0]) / max(end[1] - HIT[1], 1e-6) * drop < NORMAL_BLEED_PX:
        ents[0].attrs["g1_explain_only"] = True
    ents.append(
        Entity(
            "refracted_ray",
            "light_ray",
            "task",
            Geom("segment", {"length": len_ref, "width": RAY_W}),
            RED,
            ref_track,
            answer_dependent=True,
        )
    )
    ents += _head("refracted_head", RED, tip_track, a_ref + 180.0, True)
    theta_i = float(p["theta_incident_degrees"])
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "refracted_end": [round(end[0], 3), round(end[1], 3)],
            "theta_refracted_deg": round(float(p["theta_refracted_degrees"]), 4),
        },
        background=BACKGROUND,
        scene={
            "n_glass": float(p["n_glass"]),
            "theta_incident_deg": theta_i,
            "angle_label": label_text(theta_i),
            "label_frames": [0, LABEL_END],
            "hit": list(HIT),
            "surface_row": SURFACE_Y,
            "ray_start": [round(start[0], 3), round(start[1], 3)],
            "ray_end": [round(end[0], 3), round(end[1], 3)],
            "g1_ignore": [LABEL_BOX],
            # The answer is a 3 px stroke: the default 3 x 3 opening erases a missing one
            # (the O-19 finding, same drawing code).
            "g1_open_px": 2,
        },
        events=[
            # Frame 15 checks nothing of the answer shows before it is drawn; the first red
            # (frame 16, ~12 px at 1024^2) is too small to verify at 512^2.
            {"frame": HOLD, "type": "before_refraction"},
            {"frame": HOLD + (TRANSITION - 1) // 2, "type": "refracted_half"},
            {"frame": HOLD + TRANSITION - 1, "type": "refracted_full"},
        ],
        flags=[],
    )
