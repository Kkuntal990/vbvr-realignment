"""G-35 hit a target after a bounce: a ball sent along an arrow banks off the walls of a box
and comes to rest on one of 4-6 hollow target circles.

No generator source survives; everything below was measured on the staged clips
(2026-11-23; 1024^2, 16 fps, background (251, 253, 250), 80 frames on every clip).

Parameters (all 10,000 clips, profiled 2026-11-23): ``ball_x`` 132-307, ``ball_y`` 132-892
(``[x, y]``, y down); ``ball_color`` one of 20 RGB colours; ``angle`` 10.0-80.0 deg,
counter-clockwise from +x with y UP (heading ``(cos, -sin)`` in the canvas); ``circles``
4-6 targets of radius 30 in one of five fixed layouts (a row at y 256 from x 614 with a 65 px
pitch, 4 or 5 circles; a diagonal from (614, 256) with a (47, 47) step, 4-6 circles);
``target_circle`` (id) and ``bounce_points``: the route from the start through every wall
contact (ball centre on the centre limits 132 / 892) to the target centre. 0-10 contacts
(2,214 clips have none). One constant v8 prompt.

Drawing (measured): a 2 px black square outline with inner rows / columns 102-103 and
921-922 (PIL ``rectangle((102, 102, 922, 922), width=2)``); a 2 px black dashed line at rows
912-913, x 102-922, 11 px dashes on a 15 px pitch (diagram furniture: no natural counterpart,
kept as a static entity so G1 explains it, not rendered by the design); hollow target
circles, radius 30, 1 px black outline; the ball, a filled disc of radius 30 in
``ball_color``; a black arrow from the ball centre along ``angle`` (4 px shaft, head from
108 to 122 px, 15 px wide), drawn over the ball on frames 0-15 only.

Timing (fitted on 20 clips, then G1 on 200): the ball rests on frames 0-15; the generator
then splits the route into legs of ``STEPS`` = 50 equal steps each (equal TIME per leg,
whatever its length), and moving frame ``k`` = 1..48 (frame 15 + k) shows point
``min(k * n // 48, n - 1)`` of the ``n = 50 * legs + 1`` route points; frames 64-79 hold the
target. :func:`g1_record` reproduces exactly that (gate G1 tests it on every clip).

Source defects and the policy applied (D6), counted over all 10,000 clips by
``scripts/blender_train/g35_register.py``:

* **Speed jumps at every contact** (equal time per leg): the ball changes speed by up to
  ~10x at a cushion. No real ball does that. The shipped record keeps the source's moving
  window (frames 15-63) and replaces the time law by one uniform deceleration along the
  whole route, from twice the mean speed to rest exactly on the target (rolling
  resistance); speed is continuous through every contact. Applies to every clip.
* **Final leg not specular** (the generator bends its last leg onto the target centre, up
  to ~15 deg; some routes are a fallback leg that is no reflection at all) and a few bent
  interior contacts near corners. The clip contradicts its own prompt ("bouncing off walls
  following the law of reflection"), so the shipped record is RE-SOLVED under the stated
  rule: the same start, the same target (the answer) and the same number of contacts with
  the vertical and with the horizontal walls; the exact reflection route is the straight
  line to the target's image in the box mirrored that many times, and the arrow takes that
  route's first direction (median change 0.7 deg). Flag ``route_resolved`` where a source
  contact moves by more than ``RESOLVE_PX``; ``arrow_turned`` where the arrow turns by more
  than 2 deg.
* **The re-solved arrow is far from the clip's** (more than ``MAX_TURN`` deg): the source
  route is a generator fallback that no reading of its own first frame reproduces, and the
  re-solve would be a different instance. Excluded: :func:`build` raises.
* **Zero-length first leg** (the ball starts touching the top wall and the arrow points into
  it): followed; the contact counts as an immediate bounce. Flag ``starts_on_wall``.
* **No wall contact** (the arrow points straight at the target; the prompt presupposes a
  bounce): followed (the clip is well posed). Flag ``no_wall_hit``.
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

FAMILY = "G-35"
FPS = 16.0
FRAMES = 80
BACKGROUND = (251, 253, 250)
BLACK = (0, 0, 0)
BOX_LO, BOX_HI = 102.0, 922.0  # outer pixel rows / columns of the 2 px square outline
RADIUS = 30.0
LO, HI = BOX_LO + RADIUS, BOX_HI - RADIUS  # ball-centre limits 132 / 892
WIDTH = HI - LO
RING_R, RING_W = 30.0, 1.0
DASH_Y, DASH_W = 912.5, 2.0
REST = 15  # frame 15 is the last frame before the ball moves (k = 0)
MOVE = 48  # moving frames 16..63
STEPS = 50  # route points per leg in the source
ARROW_LAST = 15  # the arrow shows on frames 0..15
SHAFT_W = 4.0
HEAD_BASE, HEAD_TIP, HEAD_HALF = 108.0, 122.0, 7.5
WALL_TOL = 0.05  # px: a bounce point lies on a centre limit within this
RESOLVE_PX = 2.0
MAX_TURN = 10.0  # deg
COVER_PX = 0.5  # the ball covers the target ring once it rests on it


def walls() -> list[Entity]:
    """The 2 px square outline as four static strips (inclusive pixel rectangles)."""
    a, b = BOX_LO, BOX_HI
    rects = {
        "wall_top": (a, a, b, a + 1),
        "wall_bottom": (a, b - 1, b, b),
        "wall_left": (a, a, a + 1, b),
        "wall_right": (b - 1, a, b, b),
    }
    return [
        Entity(
            k,
            "wall",
            "static",
            Geom("rect", {"w": x1 - x0, "h": y1 - y0}),
            BLACK,
            constant_track(FRAMES, x=(x0 + x1) / 2, y=(y0 + y1) / 2),
        )
        for k, (x0, y0, x1, y1) in rects.items()
    ]


def source_points(p: dict) -> np.ndarray:
    """``bounce_points`` as an (n, 2) array (zero-length legs kept)."""
    return np.array(p["bounce_points"], np.float64)


def contacts(route: np.ndarray) -> tuple[int, int, list[str]]:
    """Contacts with the vertical walls, with the horizontal walls, and their order.

    Interior points of the source route; a zero-length first leg (the ball starts on the
    wall) is a contact too. Raises when an interior point is on no wall.
    """
    hx = hy = 0
    order = []
    for x, y in route[1:-1]:
        on_x = min(abs(x - LO), abs(x - HI)) < WALL_TOL
        on_y = min(abs(y - LO), abs(y - HI)) < WALL_TOL
        if not (on_x or on_y):
            raise ValueError(f"bounce point ({x:.2f}, {y:.2f}) is on no wall")
        hx += on_x
        hy += on_y
        if on_x:
            order.append("left" if abs(x - LO) < WALL_TOL else "right")
        if on_y:
            order.append("top" if abs(y - LO) < WALL_TOL else "bottom")
    return hx, hy, order


def _unfold(v: float, hits: int) -> float:
    """Where the box coordinate ``v`` lies after mirroring the box ``hits`` times."""
    return v + hits * WIDTH if hits % 2 == 0 else 2 * HI - v + (hits - 1) * WIDTH


def _fold(v: float) -> float:
    """The box coordinate an unfolded coordinate falls on (a triangle wave)."""
    ph = (v - LO) % (2 * WIDTH)
    return LO + (ph if ph <= WIDTH else 2 * WIDTH - ph)


def exact_route(
    start: tuple[float, float], target: tuple[float, float], hx: int, hy: int
) -> tuple[np.ndarray, float, list[str]]:
    """The reflection route from ``start`` to ``target`` with ``hx`` / ``hy`` contacts.

    Coordinates in the canvas (y down); the unfolding runs with y up so that both axes grow
    along the ball's way (the arrow always points up and right). Returns the polyline (start,
    every contact, target), its first direction in degrees (y up) and the walls in order.
    """
    x0, y0 = start[0], 1024.0 - start[1]
    dx = _unfold(target[0], hx) - x0
    dy = _unfold(1024.0 - target[1], hy) - y0
    if dx <= 0 or dy <= 0:
        raise ValueError("the unfolded route does not run up and right")
    theta = math.degrees(math.atan2(dy, dx))
    cross = [((HI + k * WIDTH - x0) / dx, "x") for k in range(hx)]
    cross += [((HI + k * WIDTH - y0) / dy, "y") for k in range(hy)]
    pts = [np.array(start, np.float64)]
    order = []
    for t, axis in sorted(cross):
        p = np.array([_fold(x0 + t * dx), 1024.0 - _fold(y0 + t * dy)])
        if axis == "x":
            order.append("left" if abs(p[0] - LO) < 0.5 else "right")
        else:
            order.append("top" if abs(p[1] - LO) < 0.5 else "bottom")
        if np.linalg.norm(p - pts[-1]) > 1e-6:
            pts.append(p)
    pts.append(np.array(target, np.float64))
    return np.array(pts), theta, order


def wall_of(q: np.ndarray) -> str:
    """The wall a contact point (ball centre on a centre limit) touches."""
    d = {"left": abs(q[0] - LO), "right": abs(q[0] - HI), "top": abs(q[1] - LO),
         "bottom": abs(q[1] - HI)}  # fmt: skip
    return min(d, key=d.get)


def contact_shift(src: np.ndarray, route: np.ndarray) -> float:
    """Largest distance (px) a source contact moves in the re-solved route.

    Contacts are matched in order; a source contact at the start (zero-length first leg) is
    matched to the start, which the re-solved polyline does not repeat.
    """
    a = list(src[1:-1])
    b = list(route[1:-1])
    b = [route[0]] * (len(a) - len(b)) + b
    if not a:
        return 0.0
    return max(float(np.linalg.norm(p - q)) for p, q in zip(a, b))


def polyline_at(pts: np.ndarray, s: float) -> tuple[float, float]:
    """Point at arc length ``s`` along a polyline."""
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    s = min(max(s, 0.0), float(cum[-1]))
    i = int(min(np.searchsorted(cum, s, side="right") - 1, len(seg) - 1))
    a = (s - cum[i]) / seg[i] if seg[i] > 0 else 0.0
    q = pts[i] + a * (pts[i + 1] - pts[i])
    return float(q[0]), float(q[1])


def source_track(route: np.ndarray) -> list[tuple[float, float]]:
    """Ball centre per frame as the source draws it (equal time per leg)."""
    pts = [route[0]]
    for a, b in zip(route[:-1], route[1:]):
        pts += [a + (b - a) * j / STEPS for j in range(1, STEPS + 1)]
    n = len(pts)
    out = [tuple(route[0])] * REST
    for k in range(MOVE + 1):
        q = pts[min(k * n // MOVE, n - 1)]
        out.append((float(q[0]), float(q[1])))
    out += [tuple(route[-1])] * (FRAMES - len(out))
    return out


def decel_track(route: np.ndarray) -> tuple[list[tuple[float, float]], list[float]]:
    """Ball centre per frame under one uniform deceleration over the source's moving window.

    Frame ``REST + k`` (k = 0..48) is at arc ``L * (1 - (1 - k / 48)^2)``: it leaves the start
    at twice the mean speed and comes to rest on the target at frame 63. Also returns the arc
    length per frame.
    """
    length = float(np.linalg.norm(np.diff(route, axis=0), axis=1).sum())
    arcs = [0.0] * REST
    arcs += [length * (1 - (1 - k / MOVE) ** 2) for k in range(MOVE + 1)]
    arcs += [length] * (FRAMES - len(arcs))
    return [polyline_at(route, s) for s in arcs], arcs


def arrow_entities(x0: float, y0: float, angle_deg: float) -> list[Entity]:
    """The black arrow: shaft and head, shown on frames 0..ARROW_LAST."""
    a = math.radians(angle_deg)
    u = (math.cos(a), -math.sin(a))
    n = (-u[1], u[0])
    on = [f <= ARROW_LAST for f in range(FRAMES)]
    shaft = Entity(
        "arrow_shaft",
        "direction_arrow",
        "marker",
        Geom("segment", {"length": HEAD_BASE + 1.0, "width": SHAFT_W}),
        BLACK,
        [state(x0, y0, angle=angle_deg, visible=v) for v in on],
    )
    bx, by = HEAD_BASE * u[0], HEAD_BASE * u[1]
    head_pts = [
        (HEAD_TIP * u[0], HEAD_TIP * u[1]),
        (bx + HEAD_HALF * n[0], by + HEAD_HALF * n[1]),
        (bx - HEAD_HALF * n[0], by - HEAD_HALF * n[1]),
    ]
    head = Entity(
        "arrow_head",
        "direction_arrow",
        "marker",
        Geom("poly", {"points": [(round(px, 3), round(py, 3)) for px, py in head_pts]}),
        BLACK,
        [state(x0, y0, visible=v) for v in on],
    )
    return [shaft, head]


def layout_name(circles: list[dict]) -> str:
    """``row`` (y constant) or ``diagonal``."""
    ys = {c["position"][1] for c in circles}
    return "row" if len(ys) == 1 else "diagonal"


def _record(clip: SourceClip, follow_source: bool) -> TaskRecord:
    p = clip.parameters
    src = source_points(p)
    start = (float(p["ball_x"]), float(p["ball_y"]))
    if np.abs(src[0] - start).max() > 0.01:
        raise ValueError("the route does not start at the ball")
    circles = sorted(p["circles"], key=lambda c: c["id"])
    by_id = {c["id"]: tuple(float(v) for v in c["position"]) for c in circles}
    target_id = int(p["target_circle"])
    target = by_id[target_id]
    if np.abs(src[-1] - target).max() > 0.01:
        raise ValueError("the route does not end on the target circle")
    hx, hy, src_order = contacts(src)
    flags = []
    if len(src) >= 2 and np.linalg.norm(src[1] - src[0]) < 0.5:
        flags.append("starts_on_wall")
    if hx + hy == 0:
        flags.append("no_wall_hit")
    route, theta, order = exact_route(start, target, hx, hy)
    turn = theta - float(p["angle"])
    moved = contact_shift(src, route)
    if moved > RESOLVE_PX:
        flags.append("route_resolved")
    if abs(turn) > 2.0:
        flags.append("arrow_turned")
    if follow_source:
        centres = source_track(src)
        arcs = None
        arrow_angle = float(p["angle"])
        drawn_route = src
    else:
        if abs(turn) > MAX_TURN:
            raise ValueError(
                f"{clip.clip_id}: the reflection route turns the arrow {turn:+.2f} deg "
                f"(> {MAX_TURN}); the source route is a generator fallback (excluded)"
            )
        centres, arcs = decel_track(route)
        arrow_angle = theta
        drawn_route = route
    ents = walls()
    ents.append(
        Entity(
            "dashed_line",
            "diagram_line",
            "static",
            Geom("segment", {"length": BOX_HI - BOX_LO, "width": DASH_W}),
            BLACK,
            constant_track(FRAMES, x=BOX_LO, y=DASH_Y, angle=0.0),
            attrs={"rendered": False},
        )
    )
    for c in circles:
        x, y = by_id[c["id"]]
        track = constant_track(FRAMES, x=x, y=y)
        if not follow_source and c["id"] == target_id:
            # Shipped record: the ball at rest on the target covers it (``covered``), as the
            # source's ball covers its ring; the verifier then requires an empty mask.
            for f, (bx, by) in enumerate(centres):
                if math.hypot(bx - x, by - y) < COVER_PX:
                    track[f]["visible"] = False
                    track[f]["covered"] = True
        ents.append(
            Entity(
                f"target_{c['id']}",
                "target_circle",
                "marker",
                Geom("ring", {"r": RING_R, "width": RING_W}),
                BLACK,
                track,
                attrs={"target_id": c["id"]},
            )
        )
    ents.append(
        Entity(
            "ball",
            "ball",
            "task",
            Geom("circle", {"r": RADIUS}),
            rgb(p["ball_color"]),
            [state(x, y) for x, y in centres],
            answer_dependent=True,
        )
    )
    ents += arrow_entities(start[0], start[1], arrow_angle)
    # Events: each contact on the first frame whose ball has reached it, then the stop.
    events = []
    seg = np.linalg.norm(np.diff(drawn_route, axis=0), axis=1)
    if follow_source:
        legs = len(drawn_route) - 1
        n = STEPS * legs + 1
        for j in range(1, legs):
            k = next(k for k in range(MOVE + 1) if min(k * n // MOVE, n - 1) >= STEPS * j)
            events.append({"frame": REST + k, "type": "bounce", "index": j})
    else:
        cum = np.cumsum(seg)[:-1]
        for j, (s, q) in enumerate(zip(cum, drawn_route[1:-1]), 1):
            f = next(f for f, a in enumerate(arcs) if a >= s - 1e-6)
            events.append({"frame": f, "type": "bounce", "index": j, "wall": wall_of(q)})
    events.append({"frame": REST, "type": "release"})
    events.append({"frame": REST + MOVE, "type": "stop"})
    events.sort(key=lambda e: e["frame"])
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"target_id": target_id, "target_center": list(target), "walls": order},
        background=BACKGROUND,
        scene={
            "route": [[round(float(a), 3), round(float(b), 3)] for a, b in drawn_route],
            "route_length": round(float(seg.sum()), 3),
            "arrow_deg": round(arrow_angle, 4),
            "source_arrow_deg": float(p["angle"]),
            "arrow_turn_deg": round(turn, 4),
            "contacts_moved_px": round(moved, 3),
            "source_walls": src_order,
            "centre_limits": [LO, HI],
            "box": [BOX_LO, BOX_HI],
            "layout": layout_name(circles),
            "rest_frames": REST,
            "moving_frames": MOVE,
            "time_law": "source_equal_time_legs" if follow_source else "uniform_deceleration",
        },
        events=events,
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: reflection route re-solved, uniform deceleration (see module doc)."""
    return _record(clip, follow_source=False)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (its route and time law), for gate G1."""
    return _record(clip, follow_source=True)
