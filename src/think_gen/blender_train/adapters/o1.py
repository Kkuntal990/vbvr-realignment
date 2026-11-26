"""O-1 colour mixing (additive light): a framed zone between two lamps fills with their sum.

Parameters (all 10,000 clips, profiled 2026-11-23): ``color1`` (left light), ``color2``
(right light), ``result``. Light channels 0-128; ``result == min(color1 + color2, 255)`` on
10,000 / 10,000 (the clamp acts on 4 clips). The result is the generator's sRGB-value sum,
not physics (light adds in linear radiance: (52,24,18) + (84,77,113) is (136,101,131) by
the rule, about (98,80,116) physically). It is COPIED from ``result``, never recomputed.

Prompt fields (v8 keeps them; CLAUDE.md: the O-1 RGB values are NOT legible from the
frame): each light is named ``an RGB(r, g, b) colored light``, or ``a black/dark light``
when its largest channel is below 50 (1,182 lights on 1,143 clips; 39 clips have two dark
lights). Every prompt names exactly the parameter values (checked on all 10,000).

Drawing and timing, measured on the staged clips (1024^2, 16 fps, 40 frames on every clip),
black background, nothing moves:

* Each light is a flat disc of ``LAMP_GAIN * colour`` (0.926, measured on 26 lights) of
  radius ~86 px centred at (184, 512) and (839, 512), inside a halo that falls off to
  black at ~245 px (radial profile below, fraction of the light colour).
* The zone is a white 6 px border on [387, 637]^2 around a fill on [393, 631]^2 that is
  drawn over the halos. The fill is black on frames 0-4, then ``result * t`` with
  ``t = (f - 4.5) / 30`` (measured slope 0.0335 / frame, offset within 0.005 on 20 clips)
  up to frame 33, and ``result`` from frame 34 on.

Record: the halo is a stack of static circles at the measured profile's band means (so
gate G1 can explain its pixels); the two light discs and the zone fill are the task
entities, the fill first (it is the answer: the standard drop / recolour controls then act
on the answer, and a dark light, within the background tolerance of black, cannot make them
vacuous).
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-1"
FRAMES, FPS = 40, 16.0
BACKGROUND = (0, 0, 0)
LAMP_CENTRES = {"lamp_left": (184.0, 512.0), "lamp_right": (839.0, 512.0)}
LAMP_R = 86.0
LAMP_GAIN = 0.926
# Halo bands (outer radius, fraction of the light colour) over the measured radial profile
# (0.92 at r 86, 0.47 at 140, 0.11 at 207, 0.02 at 240, 0 from 246). Each band's colour is
# within 0.23 of the profile, i.e. within the 60 RGB explanation tolerance for lights of up
# to 128 per channel; the halo is a gradient, so its bands only EXPLAIN pixels
# (``g1_explain_only``) and are never scored for agreement. The outer band stops at 207 px
# so no halo reaches the zone fill (px 393-631); beyond it the halo is within the
# background tolerance of black. Two bands per light, not five: G1 cost grows with the
# entity count (150 s per clip with five on the shared machine at load 150).
HALO = [(207.0, 0.29), (140.0, 0.69)]
ZONE_C = 512.0
BORDER_HALF, BORDER_W = 122.5, 6.0  # white border on px 387-392 and 632-637
FILL_HALF = 119.5  # fill on px 393-631
RAMP_START, RAMP_END = 5, 34  # first frame with colour; first frame at the full result
G1_TOL = 20.0
DARK_MAX = 50  # a light whose largest channel is below this is named "black/dark"


def fill_fraction(frame: int) -> float:
    """Share of the result shown in the zone on ``frame``."""
    if frame < RAMP_START:
        return 0.0
    if frame >= RAMP_END:
        return 1.0
    return (frame - 4.5) / 30.0


def is_dark(color: list[int]) -> bool:
    """Whether the generator names this light ``a black/dark light``."""
    return max(color) < DARK_MAX


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-1 record."""
    p = clip.parameters
    lights = {"lamp_left": tuple(p["color1"]), "lamp_right": tuple(p["color2"])}
    result = tuple(p["result"])
    fill_track = []
    for f in range(FRAMES):
        t = fill_fraction(f)
        fill_track.append(
            state(ZONE_C, ZONE_C, color=[round(v * t) for v in result], fill=round(t, 4))
        )
    ents = [
        Entity(
            "zone_fill",
            "mixing_zone",
            "task",
            Geom("rect", {"w": 2 * FILL_HALF, "h": 2 * FILL_HALF}),
            result,
            fill_track,
            answer_dependent=True,
        )
    ]
    halo = []
    for eid, (cx, cy) in LAMP_CENTRES.items():
        col = lights[eid]
        for i, (r, k) in enumerate(HALO):
            halo.append(
                Entity(
                    f"{eid}_halo{i}",
                    "lamp_halo",
                    "static",
                    Geom("circle", {"r": r}),
                    tuple(round(v * k) for v in col),
                    constant_track(FRAMES, x=cx, y=cy),
                    attrs={"part_of": eid, "g1_explain_only": True},
                )
            )
    lamps = [
        Entity(
            eid,
            "lamp",
            "task",
            Geom("circle", {"r": LAMP_R}),
            tuple(round(v * LAMP_GAIN) for v in lights[eid]),
            constant_track(FRAMES, x=cx, y=cy),
            attrs={"light": list(lights[eid]), "dark": is_dark(list(lights[eid]))},
        )
        for eid, (cx, cy) in LAMP_CENTRES.items()
    ]
    h = BORDER_HALF
    border = Entity(
        "zone_border",
        "zone_border",
        "marker",
        Geom("outline", {"points": [[-h, -h], [h, -h], [h, h], [-h, h]], "width": BORDER_W}),
        (255, 255, 255),
        constant_track(FRAMES, x=ZONE_C, y=ZONE_C),
    )
    # Draw order: the zone fill first (the answer: the standard drop / recolour / late controls
    # act on it), then halos, lamps and the border; no halo reaches the fill.
    entities = ents + halo + lamps + [border]
    flags = ["result_copied_from_parameters"]
    if any(a + b > 255 for a, b in zip(p["color1"], p["color2"])):
        flags.append("result_clamped")
    for eid in lights:
        if is_dark(list(lights[eid])):
            flags.append(f"{eid}_dark")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=entities,
        answer={"result": list(result)},
        background=BACKGROUND,
        # The fill is flat and decodes within ~5 RGB of the record on every frame, so the
        # agreement tolerance is tightened (opt-in, stricter only): at the standard 60 a fill
        # delayed by the late control (8 frames = 0.27 of the result) still agreed.
        scene={"zone": [ZONE_C, ZONE_C, BORDER_HALF + BORDER_W / 2], "g1_agree_tol": G1_TOL},
        events=[
            {"frame": RAMP_START, "type": "fill_start"},
            {"frame": 19, "type": "fill_half"},
            {"frame": RAMP_END, "type": "filled"},
        ],
        flags=flags,
    )
