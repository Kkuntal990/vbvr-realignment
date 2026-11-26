"""G-48 multiple bounces: a black ball zig-zags down a lane between two vertical walls,
reflecting off each, until it reaches one of a column of red hollow targets by the right
wall.

No generator source survives; everything below was measured on the staged clips
(2026-11-23; 1024^2, 16 fps, background (251, 253, 250), 96 frames on every clip).

Parameters (all 10,000 clips, profiled 2026-11-23): ``wall_distance`` 60-420 px, the two
walls symmetric about x = 512; ``ball`` ``{x, y}`` (``[x, y]``, y down; always 5 px inside
the left centre limit, y 200-300) in black; ``targets`` 4-6 ``{id, x, y}`` red circles in one
of three fixed columns (y 430-707, 415-722 or 404-733), all 5 px inside the right centre
limit; ``hit_target_id``; ``bounce_points``: start, every wall contact (ball centre on
``512 -+ wall_distance / 2 +- 13``) and the hit target's centre. Every leg has the same
|slope| (exact reflections); the ball always moves down. One constant v8 prompt.

Drawing (measured): two 2 px black vertical lines over the full height at columns
``512 - wd / 2`` and ``512 + wd / 2`` (+1); red (255, 0, 0) target rings, outer radius 13.5,
about 5 px wide; the ball, a black disc of radius 13 (PIL box +-13); a red arrow from the
ball centre along the first leg (2 px, 40 px long, two 8 px head strokes at 30 deg), under the
ball, on frames 0-2 only; a 2 px orange (255, 165, 0) trail from the start to the ball,
under the ball, growing as it moves.

Timing (fitted on 20 clips, checked by G1 on 200): the ball rests on frames 0-2, then moves
at one constant speed along the route, frame ``f`` at arc ``L * (f - 2) / 90``, reaching the
target on frame 92; frames 92-95 hold. Constant speed through every contact, so the source
motion is physically credible as it is: the shipped record IS the source (no re-solve).

Register over all 10,000 (``scripts/blender_train/g48_register.py``): no source defect that
breaks the stated rule. Two staging facts, both followed:

* ``no_wall_hit``: the first leg ends on the target (the prompt presupposes reflections).
* ``rebound_into_target``: the last contact is on the RIGHT wall and the target lies 5 px
  back from it (the ball touches the wall, then settles back onto the target); its incoming
  leg crosses the target column ``10 * slope`` px above the target centre.

The route never comes within 32 px of a non-hit target (target pitch 66-92 px), so the hit
target is always the first target the ball reaches.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import (
    Entity,
    Geom,
    TaskRecord,
    constant_track,
    rgb,
    state,
)

FAMILY = "G-48"
FPS = 16.0
FRAMES = 96
BACKGROUND = (251, 253, 250)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
TRAIL = (255, 165, 0)
CENTRE_X = 512.0
RADIUS = 13.0  # ball, and the centre limits' offset from the wall lines
INSET = 5.0  # start / targets lie this far inside the centre limits
RING_R, RING_W = 13.0, 5.0
TRAIL_W = 2.0
REST = 2  # frames 0..2 at the start
MOVE = 90  # the ball reaches the target on frame 92
ARROW_LAST = 2
SHAFT_W = 2.0
HEAD_TIP, HEAD_LEN, HEAD_SPREAD = 40.0, 8.0, 30.0  # arrow end; head strokes (px, deg)
LIMIT_TOL = 1.5


def lane(wd: float) -> dict[str, float]:
    """Wall lines and ball-centre limits of a lane of ``wall_distance`` wd."""
    wl, wr = CENTRE_X - wd / 2, CENTRE_X + wd / 2
    return {"wall_left": wl, "wall_right": wr, "lo": wl + RADIUS, "hi": wr - RADIUS}


def polyline_at(pts: np.ndarray, s: float) -> tuple[float, float]:
    """Point at arc length ``s`` along a polyline."""
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    s = min(max(s, 0.0), float(cum[-1]))
    i = int(min(np.searchsorted(cum, s, side="right") - 1, len(seg) - 1))
    a = (s - cum[i]) / seg[i] if seg[i] > 0 else 0.0
    q = pts[i] + a * (pts[i + 1] - pts[i])
    return float(q[0]), float(q[1])


def arcs() -> list[float]:
    """Fraction of the route covered on every frame."""
    return [min(max((f - REST) / MOVE, 0.0), 1.0) for f in range(FRAMES)]


def check_params(p: dict) -> dict:
    """Assert the parameter invariants the record relies on; returns the lane."""
    ln = lane(float(p["wall_distance"]))
    route = np.array(p["bounce_points"], np.float64)
    ids = [int(t["id"]) for t in p["targets"]]
    hit = int(p["hit_target_id"])
    if hit not in ids or len(route) < 2:
        raise ValueError("hit target / route inconsistent")
    t = next(q for q in p["targets"] if int(q["id"]) == hit)
    ball = np.array([p["ball"]["x"], p["ball"]["y"]], np.float64)
    if np.linalg.norm(route[0] - ball) > 0.01:
        raise ValueError("route does not start at the ball")
    if np.linalg.norm(route[-1] - np.array([t["x"], t["y"]])) > 1.0:
        raise ValueError("route does not end on the hit target")
    if abs(ball[0] - (ln["lo"] + INSET)) > 1.0:
        raise ValueError("ball is not 5 px inside the left limit")
    if any(abs(q["x"] - (ln["hi"] - INSET)) > 1.0 for q in p["targets"]):
        raise ValueError("targets are not 5 px inside the right limit")
    for x, _ in route[1:-1]:
        if min(abs(x - ln["lo"]), abs(x - ln["hi"])) > LIMIT_TOL:
            raise ValueError(f"contact at x={x:.2f} is on no wall")
    if np.any(np.diff(route[:, 1]) < -0.01):
        raise ValueError("the ball moves up")
    return ln


def build(clip: SourceClip) -> TaskRecord:
    """The G-48 record (the source's route and timing)."""
    p = clip.parameters
    ln = check_params(p)
    route = np.array(p["bounce_points"], np.float64)
    seg = np.linalg.norm(np.diff(route, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    length = float(cum[-1])
    frac = arcs()
    centres = [polyline_at(route, a * length) for a in frac]
    ents = []
    for wid in ("wall_left", "wall_right"):
        x = ln[wid]
        ents.append(
            Entity(
                wid,
                "wall",
                "static",
                Geom("rect", {"w": 1.0, "h": 1023.0}),
                BLACK,
                constant_track(FRAMES, x=x + 0.5, y=511.5),
            )
        )
    targets = sorted(p["targets"], key=lambda t: int(t["id"]))
    for t in targets:
        ents.append(
            Entity(
                f"target_{int(t['id'])}",
                "target_circle",
                "marker",
                Geom("ring", {"r": RING_R, "width": RING_W}),
                rgb(t.get("color", RED)),
                constant_track(FRAMES, x=float(t["x"]), y=float(t["y"])),
                attrs={"target_id": int(t["id"])},
            )
        )
    # The trail: one growing segment per leg (``scale`` = drawn fraction of the leg).
    for i in range(len(seg)):
        a, b = route[i], route[i + 1]
        ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
        track = []
        for fr in frac:
            drawn = 0.0 if seg[i] == 0 else min(max((fr * length - cum[i]) / seg[i], 0.0), 1.0)
            drawn = float(drawn)
            track.append(state(a[0], a[1], angle=float(ang), scale=drawn, visible=drawn > 0))
        ents.append(
            Entity(
                f"trail_{i}",
                "trail",
                "marker",
                Geom("segment", {"length": float(seg[i]), "width": TRAIL_W}),
                TRAIL,
                track,
                attrs={"leg": i},
            )
        )
    x0, y0 = route[0]
    d = route[1] - route[0]
    ang = math.degrees(math.atan2(-d[1], d[0]))
    u = (math.cos(math.radians(ang)), -math.sin(math.radians(ang)))
    on = [f <= ARROW_LAST for f in range(FRAMES)]
    ents.append(
        Entity(
            "arrow_shaft",
            "direction_arrow",
            "marker",
            Geom("segment", {"length": HEAD_TIP, "width": SHAFT_W}),
            RED,
            [state(x0, y0, angle=ang, visible=v) for v in on],
        )
    )
    # The head is two short strokes back from the tip (an OpenCV ``arrowedLine``), not a
    # filled triangle: fitted on 40 staged first frames (stroke 8 px at 30 deg: median
    # agreement 0.93; a filled triangle reached 0.59, its edge pixels lost to the strokes).
    tx, ty = x0 + HEAD_TIP * u[0], y0 + HEAD_TIP * u[1]
    for side, sgn in (("l", 1), ("r", -1)):
        ents.append(
            Entity(
                f"arrow_head_{side}",
                "direction_arrow",
                "marker",
                Geom("segment", {"length": HEAD_LEN, "width": SHAFT_W}),
                RED,
                [state(tx, ty, angle=ang + 180.0 + sgn * HEAD_SPREAD, visible=v) for v in on],
            )
        )
    ents.append(
        Entity(
            "ball",
            "ball",
            "task",
            Geom("circle", {"r": RADIUS}),
            rgb(p["ball"].get("color", BLACK)),
            [state(x, y) for x, y in centres],
            answer_dependent=True,
        )
    )
    events = [{"frame": REST, "type": "release"}]
    walls_hit = []
    for j, (s, q) in enumerate(zip(cum[1:-1], route[1:-1]), 1):
        f = next(f for f, a in enumerate(frac) if a * length >= s - 1e-6)
        wall = "left" if abs(q[0] - ln["lo"]) < abs(q[0] - ln["hi"]) else "right"
        walls_hit.append(wall)
        events.append({"frame": f, "type": "bounce", "index": j, "wall": wall})
    events.append({"frame": REST + MOVE, "type": "stop"})
    flags = []
    if len(route) == 2:
        flags.append("no_wall_hit")
    if walls_hit and walls_hit[-1] == "right":
        flags.append("rebound_into_target")
    hit = int(p["hit_target_id"])
    t = next(q for q in targets if int(q["id"]) == hit)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "target_id": hit,
            "target_center": [float(t["x"]), float(t["y"])],
            "walls": walls_hit,
        },  # fmt: skip
        background=BACKGROUND,
        scene={
            "wall_distance": float(p["wall_distance"]),
            "lane": {k: round(v, 3) for k, v in ln.items()},
            "route": [[round(float(a), 3), round(float(b), 3)] for a, b in route],
            "route_length": round(length, 3),
            "slope": round(float(abs(d[1] / d[0])) if d[0] else float("inf"), 5),
            "rest_frames": REST,
            "moving_frames": MOVE,
        },
        events=sorted(events, key=lambda e: e["frame"]),
        flags=flags,
    )
