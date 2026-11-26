"""O-32 rolling ball: a ball rolls from the first platform of a chain to the last.

Parameters (all 10,000 clips): ``num_platforms`` 8-17; ``trajectory_type`` ``default`` (3,933)
or ``complex`` (6,067); one ball (``radius`` 0.04, ``initial_center_3d`` = platform 0,
``final_center_3d`` = the last platform, one of 10 colours) and the platforms in chain order
(``position_3d`` with z = 0.2 everywhere, ``direction``, 0.2 x 0.2 x 0.03, one of 10 colours,
shared by all platforms of a clip). One constant v8 prompt. Nothing in the parameters says
how the ball travels between platforms; that rule was fitted from the videos (below).

Drawing, measured 2026-11-22 on the staged clips (1024^2, 64 frames, 16 fps on 200/200;
background (251, 253, 250)):

* **Projection.** World x, y map to the canvas by a similarity: rotate by
  ``atan(1/2)`` (26.57 deg; x runs up-right on screen, y up-left), scale
  ``k = (1024 / 3) / (max(x span, y span) + 0.3)`` px per unit, and the centre of the
  platforms' x-y bounding box lands on (511.5, 511.5). Global least-squares fit over 2,502
  platform centroids of the 200 staged clips: C = 341.6, m = 0.294, angle 26.55 deg, centre
  (511.1, 511.9), rms 1.1 px; the round values used here give rms 1.2 px, max 5.8 px (the
  largest platforms, whose centroid is biased by their shading). z is never drawn (constant).
* **Platforms** are squares of side ``0.2 k`` turned to their ``direction``, filled with the
  platform colour, with a ~2 px outline in colour - 64 and the triangle between the corner
  nearest the top-left (smallest x + y on screen) and its two neighbours drawn lighter
  (colour + 72), both clipped to 0..255.
* **Ball**: a disc of fixed radius 40 px whatever ``k`` or ``radius`` is (the parameter's
  0.04 units would be 2-6 px), ball colour, ~2.5 px darker outline, a highlight disc of
  radius 12 px at (-21, -21) in colour + 96 (clipped). Drawn over the platforms.

Timing (route recovery, plan section 5.2): the ball's track was recovered from 20 staged
videos (centroid of the ball colour, mapped back through the projection) and a deterministic
rule reproduces it: the ball holds on platform 0 to frame 3, then its platform-index
coordinate is ``u = (n - 1) (1 - (1 - t)^3)``, ``t = clip((f - 3) / 52, 0, 1)`` (cubic ease
out, at rest from frame 55), and inside segment ``i = floor(u)`` it moves along the straight
line from platform ``i`` to ``i + 1`` with smoothstep easing ``3 p^2 - 2 p^3`` of
``p = u - i`` (it settles on every platform). Residual over the 20 clips: rms 0.02-0.09, max
0.14 of a segment (1-4 px), against 0.07 for any other easing pair tried (linear, quadratic,
sine, exponential). Gate G1: 199/200 staged clips, 0/80 standard controls and 0/80
family controls (``stops_early``, ``linear_route``) wrongly passed; the failure, 00009180,
is one 12 px tile scoring 0.34 against the 0.40 static floor.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-32"
FRAMES, FPS = 64, 16.0
BACKGROUND = (251, 253, 250)
THETA = math.atan(0.5)
SCALE_C, SPAN_PAD = 1024 / 3, 0.3
CENTRE = (511.5, 511.5)
PLATFORM_SIDE = 0.2  # world units (all clips)
BALL_R = 40.0
HIGHLIGHT_R, HIGHLIGHT_OFF = 12.0, (-21.0, -21.0)
HIGHLIGHT_ADD, PLATFORM_LIGHT_ADD = 96, 72
OUTLINE_W, OUTLINE_SUB = 2.0, 64
HOLD, EASE_FRAMES = 3, 52


def projection(points: list[list[float]]) -> tuple[float, tuple[float, float]]:
    """(``k`` px per unit, world centre) for a clip's platform positions."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    return SCALE_C / (span + SPAN_PAD), ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def to_canvas(x: float, y: float, k: float, ctr: tuple[float, float]) -> tuple[float, float]:
    """World x, y -> canvas px (y down)."""
    c, s = math.cos(THETA), math.sin(THETA)
    dx, dy = x - ctr[0], y - ctr[1]
    return CENTRE[0] + k * (c * dx - s * dy), CENTRE[1] + k * (-s * dx - c * dy)


def lift(color: list[int], add: int) -> tuple[int, int, int]:
    """``color`` shifted by ``add`` per channel, clipped to 0..255."""
    return tuple(max(0, min(255, int(v) + add)) for v in color)  # type: ignore[return-value]


def route_u(f: int, n: int) -> float:
    """Platform-index coordinate of the ball at frame ``f`` (0 .. n - 1)."""
    t = min(1.0, max(0.0, (f - HOLD) / EASE_FRAMES))
    return (n - 1) * (1.0 - (1.0 - t) ** 3)


def route_point(u: float, pts: list[tuple[float, float]]) -> tuple[float, float]:
    """World position at platform-index coordinate ``u`` (smoothstep inside a segment)."""
    i = min(int(math.floor(u)), len(pts) - 2)
    p = u - i
    e = p * p * (3 - 2 * p)
    a, b = pts[i], pts[i + 1]
    return a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e


def _square(side: float, angle: float) -> list[list[float]]:
    """Local corners (canvas px, y down) of a square turned ``angle`` deg CCW on screen."""
    a = math.radians(angle)
    ux, uy = math.cos(a), -math.sin(a)
    vx, vy = -uy, ux
    h = side / 2
    return [
        [round(h * (sx * ux + sy * vx), 3), round(h * (sx * uy + sy * vy), 3)]
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-32 record."""
    p = clip.parameters
    ball = p["objects"][0]
    plats = sorted((o for o in p["objects"] if o["symbol"] == "platform"), key=lambda o: o["index"])
    n = len(plats)
    if ball["symbol"] != "ball" or n != p["num_platforms"] or n < 2:
        raise ValueError(f"{clip.clip_id}: unexpected objects")
    if [o["index"] for o in plats] != list(range(n)):
        raise ValueError(f"{clip.clip_id}: platform indices are not 0..n-1")
    world = [(o["position_3d"][0], o["position_3d"][1]) for o in plats]
    if math.dist(world[0], ball["initial_center_3d"][:2]) > 1e-6:
        raise ValueError(f"{clip.clip_id}: ball does not start on platform 0")
    if math.dist(world[-1], ball["final_center_3d"][:2]) > 1e-6:
        raise ValueError(f"{clip.clip_id}: ball does not end on the last platform")
    k, ctr = projection([list(w) for w in world])
    c, s = math.cos(THETA), math.sin(THETA)
    ents = []
    for o, (x, y) in zip(plats, world):
        cx, cy = to_canvas(x, y, k, ctr)
        dx, dy = o["direction"][0], o["direction"][1]
        sx, sy = c * dx - s * dy, -s * dx - c * dy  # screen direction, y down
        angle = math.degrees(math.atan2(-sy, sx))
        corners = _square(PLATFORM_SIDE * k, angle)
        lit = min(range(4), key=lambda q: corners[q][0] + corners[q][1])
        tri = [corners[(lit - 1) % 4], corners[lit], corners[(lit + 1) % 4]]
        i = o["index"]
        ents.append(
            Entity(
                f"platform_{i}",
                "platform",
                "static",
                Geom("poly", {"points": corners}),
                tuple(o["color"]),
                constant_track(FRAMES, x=cx, y=cy),
                attrs={
                    "index": i,
                    "world": [x, y],
                    "first": i == 0,
                    "last": i == n - 1,
                    # Under the passing ball only an outline sliver can be left (G-3 opt-in).
                    "g1_skip_outline_sliver": True,
                },
            )
        )
        # Shading and outline are drawn as their own explain-only entities: they are not
        # task state, and leaving them in the fill's mask would score a 11-36 px tile mostly
        # on its 2 px outline and lit half.
        ents.append(
            Entity(
                f"platform_{i}_light",
                "platform_shading",
                "static",
                Geom("poly", {"points": tri}),
                lift(o["color"], PLATFORM_LIGHT_ADD),
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"part_of": f"platform_{i}", "g1_explain_only": True},
            )
        )
        ents.append(
            Entity(
                f"platform_{i}_outline",
                "platform_outline",
                "static",
                Geom("outline", {"points": corners, "width": OUTLINE_W}),
                lift(o["color"], -OUTLINE_SUB),
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"part_of": f"platform_{i}", "g1_explain_only": True},
            )
        )
    track, us = [], []
    for f in range(FRAMES):
        u = route_u(f, n)
        us.append(round(u, 5))
        track.append(state(*to_canvas(*route_point(u, world), k, ctr), u=round(u, 5)))
    bcol = tuple(ball["color"])
    ents.append(
        Entity(
            "ball",
            "ball",
            "task",
            Geom("circle", {"r": BALL_R}),
            bcol,
            track,
            answer_dependent=True,
            attrs={"world_radius": ball["radius"]},
        )
    )
    ents.append(
        Entity(
            "ball_highlight",
            "ball_shading",
            "static",
            Geom("circle", {"r": HIGHLIGHT_R}),
            lift(list(bcol), HIGHLIGHT_ADD),
            [state(t["x"] + HIGHLIGHT_OFF[0], t["y"] + HIGHLIGHT_OFF[1]) for t in track],
            attrs={"part_of": "ball"},
        )
    )
    rest = next(f for f in range(FRAMES) if us[f] >= n - 1 - 1e-6)
    straight = all(
        abs((world[i][0] - world[0][0]) * (world[-1][1] - world[0][1])
            - (world[i][1] - world[0][1]) * (world[-1][0] - world[0][0]))
        < 1e-3 * math.dist(world[0], world[-1]) ** 2
        for i in range(n)
    )  # fmt: skip
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"final_platform": n - 1, "final_center": list(track[-1].values())[:2]},
        background=BACKGROUND,
        scene={
            "k": round(k, 4),
            "world_centre": [round(v, 4) for v in ctr],
            "num_platforms": n,
            "trajectory_type": p["trajectory_type"],
            "straight": straight,
            "platforms_world": [list(w) for w in world],
            "rest_frame": rest,
        },
        events=[
            {"frame": HOLD, "type": "start"},
            {"frame": HOLD + EASE_FRAMES // 4, "type": "rolling"},
            {"frame": rest, "type": "rest"},
        ],
        flags=["route_rule_fitted_from_video"],
    )
