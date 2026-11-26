"""O-15 ball bounces: a ball rebounds elastically off four walls and stops at the N-th bounce.

The generator source survives (``vbvr-realignment/outputs/theme-smoke/repos/
O-15_ball_bounces_given_time_data-generator``, commit 29f2ea7, 2026-02-16). The route and
the timing below are that code, ported; the drawing constants were re-measured on staged
clips.

Parameters (all 10,000 clips, profiled 2026-11-21): one ball of radius 30 in one of 20
palette colours; ``initial_center`` uniform in ``[90, 934]^2`` (walls at 60 and 964);
``direction`` is ``atan2(vy, vx)`` in the y-down frame; ``num_bounces`` 2-6. The route is
solver-owned: straight runs reflected at the centre limits 90 / 934, stopping AT the
``num_bounces``-th contact, which reproduces ``final_center`` to 0.012 px on 200 of 200
staged clips (the plan's 10,000 / 10,000 audit), and the tracked source ball stays within
1.4 px of it (8 clips).

**Timing is not in the parameters.** The clip moves at the initial speed (uniform 50-150
px/s, not stored) for ``int(16 * min(T, 4.5))`` frames (clamped to 10-160), ``T`` = route
length / speed, then holds 8 frames: ``frames = moving + 8`` (80 on 194 / 200 staged
clips; 35-79 on the rest, all predicted). The speed is recovered per clip by replaying the
generator's seeded random stream (``scripts/blender_train/o15_draws.py``: every run's 10
draws reproduce colour, start, direction and bounce count on 10,000 of 10,000) and stored
with the raw start and angle in ``data/o15_draws.json``. ``T`` is the generator's float sum
of ``t_step`` (``dt = 0.01``) increments, ported verbatim and fed the raw draws (the
parameters round start and direction to 6 decimals): ``4.5 / T * T`` can land a hair under
4.5 and truncate to 71 moving frames (clip 00000850: 79 frames; 00008105 is the converse),
which only the exact sum reproduces. Frame ``i``
of the moving part shows the ball at route time ``i / (moving - 1) * T``.

Drawing (generator source, measured on staged clips): white background (decodes
~(251, 253, 250)); four grey (100, 100, 100) walls, 10 px bands with inner edges at 62 /
962 (rows / columns 53-62 and 962-971); the ball, a filled disc of radius 30 drawn last;
the orange (255, 140, 0) velocity arrow, a 10 px shaft of 160 px from the ball centre and a
filled head (30 px long, 40 px wide), drawn under the ball on frames where the route time
is under 0.1 s or the frame index is under 2 (frames 0-1 on every staged clip). The arrow
is a diagram overlay: it crosses the walls and leaves the canvas where the ball starts near
one. No trail and no final-position marker are drawn in the training generator (both are
commented out), unlike the bench clips the eval flags describe.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, rgb, state

FAMILY = "O-15"
FPS = 16.0
RADIUS = 30.0
MARGIN = 60.0
LOW, HIGH = MARGIN + RADIUS, 1024 - MARGIN - RADIUS  # centre limits 90 / 934
DT = 0.01
TARGET_S, HOLD_S = 5.0, 0.5
HOLD = int(FPS * HOLD_S)  # 8
WALL_GREY = (100, 100, 100)
ARROW_ORANGE = (255, 140, 0)
ARROW_LEN, ARROW_W = 160.0, 10.0
HEAD_LEN, HEAD_HALF_W = 30.0, 20.0
ARROW_T = 0.1  # s: the arrow shows while route time < 0.1 s (or frame < 2)
BACKGROUND = (255, 255, 255)
# PIL rectangles (inclusive) of the four walls: inner edges at 60 + 2 and 964 - 2, 9 px out.
WALLS = {
    "wall_left": (53, 53, 62, 971),
    "wall_right": (962, 53, 971, 971),
    "wall_top": (53, 53, 971, 62),
    "wall_bottom": (53, 962, 971, 971),
}
DRAWS = Path(__file__).parent / "data" / "o15_draws.json"
PARAM_TOL = 1e-5  # the parameters store start and direction to 6 decimals


@lru_cache(maxsize=1)
def draws() -> dict[str, list[float]]:
    """``clip_id -> [x0, y0, speed, angle]``, the generator's raw draws (``o15_draws.py``)."""
    return json.loads(DRAWS.read_text())


def trajectory(
    x0: float, y0: float, vx: float, vy: float, bounces: int
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, str]]]:
    """The generator's ``_calculate_bounce_trajectory``, ported verbatim (float order kept)."""
    left, right, top, bottom, r = MARGIN, 1024 - MARGIN, MARGIN, 1024 - MARGIN, RADIUS
    traj = [(x0, y0, 0.0)]
    hits: list[tuple[float, float, str]] = []
    x, y, t = x0, y0, 0.0
    while len(hits) < bounces:
        best, wall = float("inf"), None
        if vx < 0:
            tc = (left - (x - r)) / vx
            if 0 < tc < best:
                best, wall = tc, "left"
        if vx > 0:
            tc = (right - (x + r)) / vx
            if 0 < tc < best:
                best, wall = tc, "right"
        if vy < 0:
            tc = (top - (y - r)) / vy
            if 0 < tc < best:
                best, wall = tc, "top"
        if vy > 0:
            tc = (bottom - (y + r)) / vy
            if 0 < tc < best:
                best, wall = tc, "bottom"
        if wall is None:
            break
        steps = max(2, int(best / DT))
        t_step = best / steps
        for i in range(steps):
            t += t_step
            x += vx * t_step
            y += vy * t_step
            if i == steps - 1:
                if wall == "left":
                    x = left + r
                elif wall == "right":
                    x = right - r
                elif wall == "top":
                    y = top + r
                else:
                    y = bottom - r
            traj.append((x, y, t))
        if wall in ("left", "right"):
            vx = -vx
        else:
            vy = -vy
        hits.append((x, y, wall))
    return traj, hits


def moving_frames(total: float) -> int:
    """Animated frames before the hold (the generator's ``animation_frames``)."""
    avail = TARGET_S - HOLD_S
    scale = avail / total if total > avail else 1.0
    return max(10, min(int(FPS * (total * scale)), int(FPS * 10)))


def position(traj: list[tuple[float, float, float]], t: float) -> tuple[float, float]:
    """The generator's lookup of the ball centre at route time ``t``."""
    for i in range(len(traj) - 1):
        t1, t2 = traj[i][2], traj[i + 1][2]
        if t1 <= t <= t2:
            if abs(t2 - t1) < 1e-6:
                return traj[i + 1][0], traj[i + 1][1]
            a = (t - t1) / (t2 - t1)
            return (
                traj[i][0] + a * (traj[i + 1][0] - traj[i][0]),
                traj[i][1] + a * (traj[i + 1][1] - traj[i][1]),
            )
    return traj[-1][0], traj[-1][1]


def arrow_points(x0: float, y0: float, direction: float) -> dict:
    """Integer shaft ends and head triangle exactly as the generator draws them."""
    dx, dy = ARROW_LEN * math.cos(direction), ARROW_LEN * math.sin(direction)
    ex, ey = x0 + dx, y0 + dy
    ang = math.atan2(dy, dx)
    bx, by = ex - HEAD_LEN * math.cos(ang), ey - HEAD_LEN * math.sin(ang)
    px_, py_ = math.cos(ang + math.pi / 2), math.sin(ang + math.pi / 2)
    return {
        "tail": (int(x0), int(y0)),
        "tip": (int(ex), int(ey)),
        "left": (int(bx + HEAD_HALF_W * px_), int(by + HEAD_HALF_W * py_)),
        "right": (int(bx - HEAD_HALF_W * px_), int(by - HEAD_HALF_W * py_)),
    }


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-15 record."""
    p = clip.parameters
    ball = p["objects"][0]
    x0, y0, speed, angle = draws()[clip.clip_id]
    vx, vy = speed * math.cos(angle), speed * math.sin(angle)
    direction = math.atan2(vy, vx)
    stored = [*ball["initial_center"], ball["direction"]]
    if any(abs(a - b) > PARAM_TOL for a, b in zip((x0, y0, direction), stored)):
        raise ValueError(f"{clip.clip_id}: replayed draws do not match the parameters")
    traj, hits = trajectory(x0, y0, vx, vy, int(p["num_bounces"]))
    end = (traj[-1][0], traj[-1][1])
    err = math.dist(end, ball["final_center"])
    if len(hits) != int(p["num_bounces"]) or err > 0.05:
        raise ValueError(f"{clip.clip_id}: route ends {err:.3f} px from final_center")
    total = traj[-1][2]
    n = moving_frames(total)
    frames = n + HOLD
    times = [(i / (n - 1) if n > 1 else 0.0) * total for i in range(n - 1)] + [total]
    times = [min(t, total) for t in times]
    centres = [position(traj, t) for t in times] + [position(traj, total)] * HOLD
    arrow_on = [t < ARROW_T or i < 2 for i, t in enumerate(times)]
    arrow_on += [arrow_on[-1]] * HOLD
    ents = []
    for wid, (a, b, c, d) in WALLS.items():
        ents.append(
            Entity(
                wid,
                "wall",
                "static",
                Geom("rect", {"w": c - a, "h": d - b}),
                WALL_GREY,
                constant_track(frames, x=(a + c) / 2, y=(b + d) / 2),
            )
        )
    ap = arrow_points(x0, y0, direction)
    (tx0, ty0), (tx1, ty1) = ap["tail"], ap["tip"]
    shaft_len = math.dist(ap["tail"], ap["tip"])
    shaft_ang = math.degrees(math.atan2(-(ty1 - ty0), tx1 - tx0))
    ents.append(
        Entity(
            "arrow_shaft",
            "velocity_arrow",
            "marker",
            Geom("segment", {"length": shaft_len, "width": ARROW_W}),
            ARROW_ORANGE,
            [state(tx0, ty0, angle=shaft_ang, visible=on) for on in arrow_on],
        )
    )
    head_local = [
        (float(q[0] - tx1), float(q[1] - ty1)) for q in (ap["tip"], ap["left"], ap["right"])
    ]
    ents.append(
        Entity(
            "arrow_head",
            "velocity_arrow",
            "marker",
            Geom("poly", {"points": head_local}),
            ARROW_ORANGE,
            [state(tx1, ty1, visible=on) for on in arrow_on],
        )
    )
    ents.append(
        Entity(
            "ball",
            "ball",
            "task",
            Geom("circle", {"r": RADIUS}),
            rgb(ball["color"]),
            [state(x, y) for x, y in centres],
            answer_dependent=True,
        )
    )
    # Contact frames: the first frame whose route time reaches each bounce.
    hit_times = []
    k = 0
    for i, pt in enumerate(traj):
        if k < len(hits) and (pt[0], pt[1]) == (hits[k][0], hits[k][1]) and i > 0:
            hit_times.append(pt[2])
            k += 1
    events = []
    for j, (ht, h) in enumerate(zip(hit_times, hits)):
        f = next(i for i, t in enumerate(times) if t >= ht - 1e-9)
        events.append({"frame": f, "type": "bounce", "index": j + 1, "wall": h[2]})
    events.append({"frame": n - 1, "type": "stop"})
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "final_center": [round(end[0], 3), round(end[1], 3)],
            "walls": [h[2] for h in hits],
        },
        background=BACKGROUND,
        scene={
            "speed_px_s": round(speed, 6),
            "route_s": round(total, 6),
            "moving_frames": n,
            "direction_rad": direction,
            "start": [x0, y0],
            "route": [[round(h[0], 3), round(h[1], 3)] for h in [(x0, y0, "")] + hits],
            "centre_limits": [LOW, HIGH],
            "arrow_frames": [i for i, on in enumerate(arrow_on) if on],
        },
        events=events,
        flags=[],
    )
