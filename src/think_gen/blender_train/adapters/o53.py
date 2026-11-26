"""O-53 clock: advance an analogue clock by ``hours_to_add`` hours.

Timing (fitted 2026-11-16 on 20 staged clips, max hour-hand error 3 deg): every clip is 120
frames at 16 fps. The clock time advances linearly from frame 11 to frame 107 and holds at
both ends; both hands are driven by that time, so the minute hand spins ``hours_to_add``
full turns and ends where it started. The minute hand is drawn over the hour hand.

Source facts recorded as flags rather than rendered: ``number_style`` (roman / arabic /
none) is not drawn by the generator, so it carries no information in the source video.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import (
    Entity,
    Geom,
    TaskRecord,
    constant_track,
    rgb,
    state,
)

FAMILY = "O-53"
FRAMES = 120
FPS = 16.0
MOVE_START, MOVE_END = 11, 107
HOUR_WIDTH, MINUTE_WIDTH = 8.0, 5.0
BACKGROUND = (251, 253, 250)


def clock_time(t0: float, hours: int, frame: int) -> float:
    """Clock time in hours at ``frame``."""
    u = (frame - MOVE_START) / (MOVE_END - MOVE_START)
    return t0 + hours * min(max(u, 0.0), 1.0)


def hand_angles(t: float) -> tuple[float, float]:
    """(hour, minute) hand angles in degrees, counter-clockwise from +x, y up."""
    return 90.0 - 30.0 * t, 90.0 - 360.0 * (t % 1.0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-53 record."""
    p = clip.parameters
    ob = {o["symbol"]: o for o in p["objects"]}
    face, hh, mh = ob["clock_face"], ob["hour_hand"], ob["minute_hand"]
    cx, cy = face["center"]
    r = float(face["radius"])
    hours = int(p["hours_to_add"])
    t0 = p["initial_hour"] % 12 + p["initial_minute"] / 60.0
    hour_track, minute_track = [], []
    for f in range(FRAMES):
        ah, am = hand_angles(clock_time(t0, hours, f))
        hour_track.append(state(cx, cy, angle=ah))
        minute_track.append(state(cx, cy, angle=am))
    border = rgb(face["border_color"])
    ents = [
        Entity(
            "dial",
            "clock_dial",
            "static",
            Geom("circle", {"r": r}),
            rgb(face["background_color"]),
            constant_track(FRAMES, x=cx, y=cy),
            attrs={"number_style": face["number_style"]},
        ),
        Entity(
            "rim",
            "clock_rim",
            "static",
            Geom("ring", {"r": r - 3, "width": 6}),
            border,
            constant_track(FRAMES, x=cx, y=cy),
        ),
        Entity(
            "hour_ticks",
            "clock_ticks",
            "static",
            Geom("ticks", {"count": 12, "r_inner": 360, "r_outer": 388, "width": 5}),
            border,
            constant_track(FRAMES, x=cx, y=cy),
        ),
        Entity(
            "hour_hand",
            "clock_hour_hand",
            "task",
            Geom("segment", {"length": float(hh["length"]), "width": HOUR_WIDTH}),
            rgb(hh["color"]),
            hour_track,
            answer_dependent=True,
        ),
        Entity(
            "minute_hand",
            "clock_minute_hand",
            "task",
            Geom("segment", {"length": float(mh["length"]), "width": MINUTE_WIDTH}),
            rgb(mh["color"]),
            minute_track,
        ),
        Entity(
            "spindle",
            "clock_spindle",
            "static",
            Geom("circle", {"r": 9}),
            (0, 0, 0),
            constant_track(FRAMES, x=cx, y=cy),
        ),
    ]
    t_end = clock_time(t0, hours, FRAMES - 1)
    expect_h = (p["initial_hour"] + hours) % 12  # parameters store 12 o'clock as 0
    flags = ["number_style_not_rendered_in_source"]
    if hours % 12 == 0:
        flags.append("no_visible_change")
    if expect_h != p["final_hour"] % 12 or p["final_minute"] != p["initial_minute"]:
        flags.append("final_time_disagrees_with_parameters")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "final_hour": p["final_hour"],
            "final_minute": p["final_minute"],
            "final_hour_angle": round(hand_angles(t_end)[0] % 360, 2),
        },
        background=BACKGROUND,
        scene={"center": [cx, cy], "radius": r, "hours_to_add": hours},
        events=[
            {"frame": MOVE_START, "type": "advance_start"},
            {"frame": MOVE_END, "type": "advance_end"},
        ],
        flags=flags,
    )
