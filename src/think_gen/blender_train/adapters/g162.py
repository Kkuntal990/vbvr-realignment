"""G-162 locate the twelve o'clock clock: a red circle appears round it.

Facts measured 2026-11-23 on the staged source clips (``outputs/omni-train/train-r1/source``,
20 clips; re-checked by gate G1 on the 200 staged clips):

* every clip is 35 frames at 16 fps; background (251, 253, 250); nothing moves;
* 2-5 clock faces (radius 180 px in all 10,000 clips), black on the background: a
  ``DIAL_W`` px outline drawn inward from r = 180, 12 ticks from r = 170 to 180 (the four at
  12 / 3 / 6 / 9 ``MAJOR_W`` px wide, the other eight ~1 px), one hour hand from the centre,
  ``HAND_LEN`` = 0.7 r long and ``HAND_W`` px wide (26/26 hands within 1.5 px), a hub dot;
  no numerals, no minute hand;
* ``hour_angle`` is measured clockwise from 12 o'clock (0 = straight up);
* the answer is a red (251, 0, 0) circle centred on ``clocks[target_index]``: absent on
  frames 0-4, a ``RING_W`` px stroke drawn inward from outer radius ``RING_R0`` = r + 10 on
  frame 5, whose outer radius then creeps up by one px every ~2.4 frames
  (``RING_R0 + round(10 (f - 5) / 24)``, 20/20 clips exact) to r + 20 on frame 29, and is
  back at r + 10 from frame 30 to the end.

Register (all 10,000 clips, ``params.iter_family``): exactly one clock has ``hour_angle`` 0
in every clip and ``target_index`` always points at it (0 mismatches); every other hand is
at least 23.0 deg from 12 o'clock; clock rims are at least 30 px apart and inside the
canvas (20-1004 px). No source defect to follow or exclude.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-162"
FRAMES, FPS = 35, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RED = (251, 0, 0)
DIAL_W = 2.0
TICK_IN = 10.0  # ticks run from r - TICK_IN to r
MAJOR_W, MINOR_W = 3.0, 1.0
HAND_LEN = 0.7  # share of the dial radius
HAND_W = 8.0
HUB_R = 5.0
RING_START = 5  # first frame with the circle
RING_RESET = 30  # first frame the circle is back at its first size
RING_GAP, RING_GROW, RING_W = 10.0, 10.0, 6.0
GROW_FRAMES = 24.0


def ring_outer(r: float, f: int) -> float:
    """Outer radius (canvas px) of the red circle round a clock of radius ``r`` on frame ``f``."""
    base = r + RING_GAP
    if f < RING_START or f >= RING_RESET:
        return base
    return base + round(RING_GROW * (f - RING_START) / GROW_FRAMES)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-162 record."""
    p = clip.parameters
    clocks = p["clocks"]
    target = int(p["target_index"])
    hands, statics = [], []
    for i, c in enumerate(clocks):
        x, y = (float(v) for v in c["center"])
        r = float(c["radius"])
        h = float(c["hour_angle"])
        hands.append(
            Entity(
                f"hand_{i}",
                "hour_hand",
                "task",
                Geom("segment", {"length": round(HAND_LEN * r, 3), "width": HAND_W}),
                INK,
                constant_track(FRAMES, x=x, y=y, angle=round(90.0 - h, 4)),
                attrs={"clock": i, "hour_angle": h},
            )
        )
        statics += [
            Entity(
                f"dial_{i}",
                "clock_dial",
                "static",
                Geom("ring", {"r": r, "width": DIAL_W}),
                INK,
                constant_track(FRAMES, x=x, y=y),
                attrs={"clock": i, "radius": r},
            ),
            Entity(
                f"ticks_{i}",
                "clock_ticks",
                "static",
                Geom(
                    "ticks",
                    {"count": 12, "r_inner": r - TICK_IN, "r_outer": r, "width": MINOR_W},
                ),
                INK,
                constant_track(FRAMES, x=x, y=y),
                attrs={"clock": i},
            ),
            Entity(
                f"major_ticks_{i}",
                "clock_ticks",
                "static",
                Geom(
                    "ticks",
                    {"count": 4, "r_inner": r - TICK_IN, "r_outer": r, "width": MAJOR_W},
                ),
                INK,
                constant_track(FRAMES, x=x, y=y),
                attrs={"clock": i},
            ),
            Entity(
                f"hub_{i}",
                "clock_hub",
                "static",
                Geom("circle", {"r": HUB_R}),
                INK,
                constant_track(FRAMES, x=x, y=y),
                attrs={"clock": i},
            ),
        ]
    t = clocks[target]
    tx, ty = (float(v) for v in t["center"])
    tr = float(t["radius"])
    r0 = tr + RING_GAP
    ring = Entity(
        "ring",
        "answer_ring",
        "task",
        Geom("ring", {"r": r0, "width": RING_W}),
        RED,
        [
            state(tx, ty, visible=f >= RING_START, scale=round(ring_outer(tr, f) / r0, 5))
            for f in range(FRAMES)
        ],
        answer_dependent=True,
        attrs={"target": f"hand_{target}", "clock": target},
    )
    flags = []
    zero = [i for i, c in enumerate(clocks) if abs(float(c["hour_angle"])) % 360 < 1e-6]
    if zero != [target]:
        flags.append("target_not_unique_twelve")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        # Hands first: G1's ``drop`` control removes the first task entity.
        entities=hands + statics + [ring],
        answer={
            "target_index": target,
            "hour_angles": [round(float(c["hour_angle"]), 4) for c in clocks],
        },
        background=BACKGROUND,
        events=[
            {"frame": RING_START - 1, "type": "before_ring"},
            {"frame": RING_START, "type": "ring_appears"},
            {"frame": RING_RESET, "type": "ring_final"},
        ],
        flags=flags,
    )
