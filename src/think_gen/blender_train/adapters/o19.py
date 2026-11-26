"""O-19 mirror reflection: extend the reflected ray from the hit point to the image edge.

Parameters (all 10,000 clips, profiled 2026-11-21): the incident ray always starts at
``y = 50`` (``x`` from -2105 to 471, so it often starts off-canvas) and ends at the hit
``(512, 512)``; the reflected ray starts at the hit and ends on the image boundary
(``x = 1024`` or ``y = 0``). ``theta_incident == theta_reflected`` (5-80 deg) everywhere;
``reflectivity`` 0.30-1.00 is stated in the prompt and does NOT change the drawing (red is
(250, 0, 0) at R 0.32 and at R 0.99).

Drawing, measured on staged clips (1024^2, 16 fps, 35 frames on 200 of 200):

* mirror: black band rows 510-515 across the whole width, a 1 px grey rule and 1 px grey
  hatching below it (removed by G1's opening; not modelled);
* normal: 1 px grey (148, 150, 147) vertical line at x = 512, rows 482-542 (only rows
  516-542 are modelled, see ``build``);
* rays: 3 px, blue (0, 0, 255) and red (255, 0, 0), drawn over the mirror; each has an open
  arrowhead of two 30 px strokes at +-30 deg from the backward direction; where the
  incident arrowhead crosses the mirror band it renders dark blue (0, 0, ~125), i.e. under
  the band, so the record draws it before the mirror;
* the reflected ray appears on frame 6 and grows linearly to full length on frame 29
  (length fraction ``(f - 5) / 24``, fitted on 6 clips to +-0.002), then holds;
* an angle arc and a "theta = NN deg" label sit in x 472-636, y 472-505 on frames 0-12 only
  (union over 200 clips). They have no natural counterpart: ``g1_ignore`` + flag.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-19"
FRAMES, FPS = 35, 16.0
GROW_START, GROW_END = 5, 29  # length fraction (f - 5) / 24; first red on frame 6
LABEL_END = 12  # angle arc + label visible on frames 0..12
HIT = (512.0, 512.0)
MIRROR_Y, MIRROR_H = 512.5, 6.0
RAY_W = 3.0
HEAD_LEN, HEAD_DEG = 30.0, 30.0
BLUE, RED, BLACK = (0, 0, 255), (255, 0, 0), (0, 0, 0)
NORMAL_GREY = (148, 150, 147)
BACKGROUND = (251, 253, 250)
LABEL_BOX = [468, 468, 640, 509]
NORMAL_LOW = (516, 542)  # the normal below the mirror band (rows, inclusive)
COINCIDE_DEG = 6.0  # a 3 px stroke within 6 deg of another over 30 px shares its pixels


def grow(frame: int) -> float:
    """Reflected-ray length fraction at ``frame``."""
    return min(max((frame - GROW_START) / (GROW_END - GROW_START), 0.0), 1.0)


def visible_start(start: tuple[float, float]) -> tuple[float, float]:
    """Where the incident ray enters the canvas (the source starts it off-canvas for x < 0)."""
    sx, sy = start
    if sx >= 0:
        return sx, sy
    t = (0 - sx) / (HIT[0] - sx)
    return 0.0, sy + t * (HIT[1] - sy)


def _angle(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Direction a -> b in degrees, counter-clockwise, y up."""
    return math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))


def _gap(a: float, b: float) -> float:
    """Unsigned angle between two directions in degrees (0-180)."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _in_box(x: float, y: float, box: list[int]) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _head(eid: str, color, track, back_deg: float, answer: bool, role: str) -> list[Entity]:
    """Two arrowhead strokes leaving the tip at +-HEAD_DEG around ``back_deg``."""
    return [
        Entity(
            f"{eid}_{k}",
            "arrowhead",
            role,
            Geom("segment", {"length": HEAD_LEN, "width": RAY_W}),
            color,
            [dict(s, angle=round(back_deg + sign * HEAD_DEG, 3)) for s in track],
            answer_dependent=answer,
        )
        for k, sign in (("l", 1), ("r", -1))
    ]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-19 record."""
    p = clip.parameters
    inc = next(o for o in p["objects"] if o["type"] == "incident")
    ref = next(o for o in p["objects"] if o["type"] == "reflected")
    start = visible_start(tuple(inc["start"]))
    end = (float(ref["end"][0]), float(ref["end"][1]))
    a_inc = _angle(start, HIT)
    a_ref = _angle(HIT, end)
    len_inc = math.dist(start, HIT)
    len_ref = math.dist(HIT, end)
    ref_track, tip_track = [], []
    for f in range(FRAMES):
        u = grow(f)
        on = f > GROW_START
        ref_track.append(state(*HIT, angle=a_ref, scale=round(u, 5), visible=on))
        tx = HIT[0] + (end[0] - HIT[0]) * u
        ty = HIT[1] + (end[1] - HIT[1]) * u
        tip_track.append(state(tx, ty, visible=on))
    ents = [
        # Only the part below the mirror band is modelled: above it the 1 px line shares
        # pixels with the arrowhead and the angle arc, all inside LABEL_BOX (ignored), and
        # 4:2:0 chroma smears a blue stroke over it (measured, clip 00000276).
        Entity(
            "normal",
            "surface_normal",
            "static",
            Geom("rect", {"w": 1, "h": NORMAL_LOW[1] - NORMAL_LOW[0] + 1, "width": 1}),
            NORMAL_GREY,
            constant_track(FRAMES, x=512, y=(NORMAL_LOW[0] + NORMAL_LOW[1]) / 2),
        ),
        Entity(
            "mirror",
            "plane_mirror",
            "marker",
            Geom("rect", {"w": 1040, "h": MIRROR_H}),
            BLACK,
            constant_track(FRAMES, x=512, y=MIRROR_Y),
        ),
        Entity(
            "incident_ray",
            "light_ray",
            "marker",
            Geom("segment", {"length": len_inc, "width": RAY_W}),
            BLUE,
            constant_track(FRAMES, x=start[0], y=start[1], angle=a_inc),
            attrs={"source_start": list(inc["start"])},
        ),
        Entity(
            "reflected_ray",
            "light_ray",
            "task",
            Geom("segment", {"length": len_ref, "width": RAY_W}),
            RED,
            ref_track,
            answer_dependent=True,
        ),
    ]
    # The incident arrowhead lies under the mirror band where they cross (its wing renders
    # dark blue there, measured), so it is drawn before the mirror; the rays after it.
    heads = _head("incident_head", BLUE, constant_track(FRAMES, x=HIT[0], y=HIT[1]),
                  a_inc + 180.0, False, "static")  # fmt: skip
    # A wing that coincides with another stroke (within COINCIDE_DEG) has no pixels of its
    # own: it is hidden where the normal (vertical) or the grown red ray covers it. All
    # incident-wing pixels lie inside LABEL_BOX, so hiding never leaves them unexplained.
    for w in heads:
        a = w.track[0]["angle"]
        for f, st in enumerate(w.track):
            covered = _gap(a, 90.0) < COINCIDE_DEG or (
                _gap(a, a_ref) < COINCIDE_DEG and grow(f) * len_ref >= HEAD_LEN
            )
            if covered:
                st["visible"] = False
    ents = ents[:1] + heads + ents[1:]
    rheads = _head("reflected_head", RED, tip_track, a_ref + 180.0, True, "static")
    # While the angle label is shown (frames 0-12) it is drawn over a wing that reaches
    # into LABEL_BOX (theta ~ 60 deg); those wing states are hidden on those frames.
    for w in rheads:
        for f, st in enumerate(w.track[: LABEL_END + 1]):
            if not st.get("visible", True):
                continue
            r = math.radians(st["angle"])
            pts = [(st["x"] + t * math.cos(r), st["y"] - t * math.sin(r)) for t in (0, 15, 30)]
            if any(_in_box(x, y, LABEL_BOX) for x, y in pts):
                st["visible"] = False
    # A thin stroke within COINCIDE_DEG of horizontal renders dull (clip 00005612: the red
    # wing at 178.5 deg decodes as ~(165, 45, 55), 4:2:0 chroma subsampling): it still
    # explains its pixels in G1 but its colour is not scored.
    for w in heads + rheads:
        a = w.track[0]["angle"]
        if min(_gap(a, 0.0), _gap(a, 180.0)) < COINCIDE_DEG:
            w.attrs["g1_explain_only"] = True
    ents += rheads
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "reflected_end": [round(end[0], 3), round(end[1], 3)],
            "theta_deg": round(float(p["theta_reflected_degrees"]), 4),
        },
        background=BACKGROUND,
        scene={
            "reflectivity": float(p["reflectivity"]),
            "theta_incident_deg": float(p["theta_incident_degrees"]),
            "hit": list(HIT),
            "mirror_row": 512.0,
            "ray_start": [round(start[0], 3), round(start[1], 3)],
            "ray_end": [round(end[0], 3), round(end[1], 3)],
            "g1_ignore": [LABEL_BOX],
            # The answer is a 3 px stroke: the default 3 x 3 opening erased a missing
            # reflected ray outright (drop / late controls passed on 5 of 20 clips).
            "g1_open_px": 2,
        },
        events=[
            # Frame 6 (first red, ~10 px at 512^2) is too small to verify; frame 5 checks
            # that nothing of the answer is shown before it appears.
            {"frame": GROW_START, "type": "before_reflection"},
            {"frame": (GROW_START + GROW_END) // 2, "type": "reflected_half"},
            {"frame": GROW_END, "type": "reflected_full"},
        ],
        flags=["angle_label_not_rendered", "arrowheads_not_rendered"],
    )
