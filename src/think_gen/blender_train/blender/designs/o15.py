"""O-15 training design: the eval "Billiards cushion drill" (card ``O-15-S1``).

Transferred: the eval builder ``render_pilot.scene_o15`` (a pool hall: square practice table
with rubber cushions, wooden rails with mother-of-pearl diamond sights, turned legs, three
green glass lamp shades on a brass bar, a cue rack, a slate score board, a stool, a side
table with racked balls, a cue on the floor and a cube of blue chalk; the ball is a black
eight ball that rolls along the path; an orange chalk arrow on the cloth shows the start
direction; ``billiard_hall_2k`` HDRI) with ``render_pilot.main``'s scene setup (36 mm sensor,
studio lights, LINEAR location / CONSTANT visibility keys). ``P`` is synthesised from the
task record: the per-frame ball path is the record's solver-owned route (never a physics
engine), ``bounds`` the cushion faces.

Deviations from the eval card, each for a stated reason:

* **Ball size and cushions** (verifier floor, plan defect class 3). The eval ball (radius
  ``10.5 px * 2.2``) spans 12-16 px at 512^2, and even the source's radius-30 ball at the
  eval camera spans 17 px on the far cushion (computed, 24 px floor). The ball is drawn at
  ``BALL_R_PX`` (38 canvas px) and the cushion faces sit at the centre limits (90 / 934)
  plus that radius, so every contact still touches the cushion exactly where the source's
  centre stops: the route, the bounce points and the answer are unchanged; the playing
  field is 2 % wider than the source's box.
* **Camera** (same reason). The eval's 38 deg / 42 mm view from (2.6, -13.2, 10.4) is
  replaced by ``ELEVATION`` / ``LENS`` from the same azimuth, fitted so the cushions and
  the inner rail fill the frame; the room stays behind the table. Lamps hang above the
  line of sight to the far cushion.
* **Arrow direction and timing.** The eval aimed its arrow from path[0] to path[3]; that
  crosses a bounce when the ball starts near a cushion (source clip 00000045 bounces on
  frame 1), so the arrow takes the record's ``direction``, and it shows on the record's
  arrow frames (0-1, the source's) instead of the eval's frames 0-2.
* **Arrow near a cushion.** The source draws its arrow straight through the wall and off
  the canvas when the ball starts close to one (20 % of clips at the eval arrow length). A
  chalk mark cannot do that. The eval arrow stays in front of the ball, clipped short of the
  cushion, when the part the camera sees past the ball (ray-sphere test from the fitted
  camera) spans ``MIN_SPAN_PX`` on the first frame and on any arrow frame that is a
  verifier key frame; otherwise the same arrow, pointing
  the same way, is chalked BEHIND the ball with its tip at the ball; failing both, either
  one is lengthened to ``LONG_ARROW``. Probe o15-probe1 showed
  why visibility, not room, decides: an arrow draped over the cushion was hidden behind a
  ball that reached the cushion on frame 1 (verifier: 17 px span; 438 of 10,000 clips bounce
  by frame 1).
* **Score board** printed "5 CUSHIONS" (the bench sample's bounce count); it prints the
  record's bounce count, which the v8 prompt states.

Not rendered (the training generator draws neither): the eval flags' "trail element
missing" and "red-and-yellow stop marker" describe the bench generator, whose final frame
drew them; the training source's frames show only the ball (D5: nothing to add).
"""

from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-15"
VERSION = "o15-v2"
CARD = "O-15-S1"
BALL_R_PX = 38.0  # drawn ball radius, canvas px (source 30)
EVAL_R_FACTOR = 2.2  # scene_o15: r = radius_px * S * 2.2
ELEVATION, LENS, AZIMUTH = 50.0, 70.0, 10.8  # deg, mm, deg (eval azimuth)
FRAME_MARGIN = 0.012  # of the frame, around the fitted square
RAIL_SHOWN = 0.25  # world units of rail kept in frame beyond the cushions
# Eval chalk arrow (world units from the ball centre): shaft 0.35 -> 1.6, head 0.3 long,
# 0.18 half-width; tube radius 0.035; laid 0.01 above the surface.
SHAFT_FROM, SHAFT_TO, HEAD, HEAD_HALF, SHAFT_R, LIFT = 0.35, 1.6, 0.3, 0.18, 0.035, 0.01
LONG_ARROW = 2.6  # world units: a longer arrow, only where the eval length does not read
MIN_SPAN_PX = 30.0  # px at 512^2 the seen arrow must span (verifier floor 24)
CUSHION_GAP = 0.06  # chalk stops this short of a cushion face
BEHIND_GAP = 0.05  # a behind-the-ball arrow's tip stops this short of the ball
# scene_o15 table: cloth top 0.01, cushion 0.28 wide x 0.30 high, rail top 0.36.
CLOTH_Z, CUSHION_W, CUSHION_Z, RAIL_Z = 0.01, 0.28, 0.30, 0.36
PROMPT_RULES = [
    (
        "A ball is placed at the initial position with a direction arrow indicating its "
        "movement direction.",
        "A billiard ball is placed at its initial position on a cushioned practice table, "
        "with a chalk arrow indicating its movement direction.",
    ),
    ("off the boundary walls", "off the table's cushions"),
    (
        "at the wall where the last collision occurs",
        "at the cushion where the last collision occurs",
    ),
]


def eval_input(rec: TaskRecord) -> dict:
    """The builder's ``P`` for this record."""
    lo, hi = rec.scene["centre_limits"]
    ball = rec.entity("ball")
    path = [[s["x"], s["y"]] for s in ball.track]
    r = BALL_R_PX
    return {
        "family": rec.family,
        "frames": rec.frames,
        "fps": rec.fps,
        "bounds": [[lo - r, lo - r], [hi + r, hi + r]],
        "ball": {"path": path, "radius_px": r / EVAL_R_FACTOR},
        "objects": [{"size": [2 * r, 2 * r]}],
        "source_prompt": rec.prompt,
    }


def _exit(p: np.ndarray, u: np.ndarray, edge: float) -> float:
    """Distance from ``p`` along unit ``u`` to the square ``max(|x|, |y|) = edge``."""
    ts = [(np.sign(u[k]) * edge - p[k]) / u[k] for k in (0, 1) if abs(u[k]) > 1e-9]
    return min(t for t in ts if t > 0)


def seen_samples(
    start: np.ndarray,
    u: np.ndarray,
    tail: float,
    tip: float,
    r: float,
    balls: list[np.ndarray],
    cam: np.ndarray,
) -> np.ndarray:
    """Positions (distance along ``u``, 0.01 apart) on the arrow ``[tail, tip]`` that the
    camera sees past the ball on every frame showing the arrow (ball at ``balls``, x, y)."""
    if tip - tail <= 0:
        return np.zeros(0)
    s = np.arange(tail, tip, 0.01)
    pts = np.c_[start[0] + u[0] * s, start[1] + u[1] * s, np.full(len(s), CLOTH_Z + LIFT)]
    d = pts - cam
    keep = np.ones(len(s), bool)
    for bxy in balls:
        c = np.array([bxy[0], bxy[1], r])
        t = np.clip(((c - cam) @ d.T) / (d * d).sum(1), 0, 1)
        keep &= np.linalg.norm(cam + t[:, None] * d - c, axis=1) > r * 1.05
    return s[keep]


def arrow_plan(
    start: np.ndarray,
    u: np.ndarray,
    r: float,
    half: float,
    balls: list[np.ndarray],
    cam: np.ndarray,
    project,
) -> dict:
    """Where the chalk arrow lies along the start direction (distances from the centre).

    ``tail`` and ``tip`` bound the arrow; the head is the last ``HEAD`` before ``tip``. The
    eval arrow in front of the ball (clipped ``CUSHION_GAP`` short of the cushion) when the
    part the camera sees past the ball at every position in ``balls`` spans at least
    ``MIN_SPAN_PX`` in the frame (``project``: world points (N, 3) -> pixels (N, 2));
    otherwise the same arrow behind the ball, tip ``BEHIND_GAP`` from it, pointing the same
    way; then both again at ``LONG_ARROW``. Raises when none reads (the clip is refused).
    """
    front = _exit(start, u, half) - CUSHION_GAP
    back = _exit(start, -u, half) - CUSHION_GAP
    cands = []
    # Preference order: the eval arrow in front, behind; then longer (LONG_ARROW) ones.
    for length in (SHAFT_TO + HEAD - SHAFT_FROM, LONG_ARROW):
        cands.append({"tail": SHAFT_FROM, "tip": min(SHAFT_FROM + length, front), "behind": False})
        tip = -(r + BEHIND_GAP)
        cands.append({"tail": -min(back, -tip + length), "tip": tip, "behind": True})
    for c in cands:
        seen = seen_samples(start, u, c["tail"], c["tip"], r, balls, cam)
        span = 0.0
        if len(seen) > 1:
            q = project(np.c_[start[0] + u[0] * seen, start[1] + u[1] * seen,
                              np.full(len(seen), CLOTH_Z + LIFT)])  # fmt: skip
            span = float(np.ptp(q, axis=0).max())
        c["visible"] = round(span, 1)
        # Anchor: the middle seen sample of the shaft.
        shaft = seen[seen <= c["tip"] - HEAD]
        c["anchor"] = float(shaft[len(shaft) // 2]) if len(shaft) else None
        if c["visible"] >= MIN_SPAN_PX and c["anchor"] is not None:
            return c
    raise ValueError(
        "no room for a legible chalk arrow (seen px: "
        + " / ".join(f"{c['visible']:.1f}" for c in cands)
        + ")"
    )


def chalk_arrow(start: np.ndarray, u: np.ndarray, plan: dict, mat) -> list:
    """The arrow on the cloth: a chalk tube shaft and a flat head."""
    import render_designs as b

    def at(s: float) -> tuple[float, float, float]:
        q = start + u * s
        return (float(q[0]), float(q[1]), CLOTH_Z + LIFT)

    base = plan["tip"] - HEAD
    shaft = b.tube("Chalk arrow shaft", [at(plan["tail"]), at(base + 0.02)], SHAFT_R, mat)
    n = np.array([-u[1], u[0]])
    c, t = start + u * base, start + u * plan["tip"]
    z = CLOTH_Z + LIFT
    head = b.mesh(
        "Chalk arrow head",
        [
            (float(t[0]), float(t[1]), z),
            (float(c[0] + n[0] * HEAD_HALF), float(c[1] + n[1] * HEAD_HALF), z),
            (float(c[0] - n[0] * HEAD_HALF), float(c[1] - n[1] * HEAD_HALF), z),
        ],
        [(0, 1, 2)],
        mat,
    )
    return [shaft, head]


def project_fn(cam, size: int):
    """World points (N, 3) -> pixel coordinates (N, 2) through the scene camera."""
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene

    def project(pts: np.ndarray) -> np.ndarray:
        out = []
        for p in pts:
            v = world_to_camera_view(scene, cam, Vector(tuple(float(c) for c in p)))
            out.append((v.x * size, (1 - v.y) * size))
        return np.array(out)

    return project


def fit_camera(cam, extent: float) -> dict:
    """Aim at the table centre from ``ELEVATION`` / ``AZIMUTH`` and fit the square."""
    from bpy_extras.object_utils import world_to_camera_view

    cam.data.lens = LENS
    cam.data.sensor_width = 36
    target = Vector((0.0, 0.0, CUSHION_Z / 2))
    e, a = math.radians(ELEVATION), math.radians(AZIMUTH)
    direction = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    corners = [Vector((sx * extent, sy * extent, RAIL_Z)) for sx in (-1, 1) for sy in (-1, 1)]

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        pts = [world_to_camera_view(bpy.context.scene, cam, c) for c in corners]
        m = FRAME_MARGIN
        return all(p.z > 0 and m <= p.x <= 1 - m and m <= p.y <= 1 - m for p in pts)

    lo, hi = 1.0, 200.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    return {"distance": round(hi, 3), "elevation": ELEVATION, "lens": LENS}


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import render_designs as b
    import render_pilot as pilot

    P = eval_input(rec)
    pilot.HEIGHTS.clear()
    cam, hdri, power = pilot.scene_o15(P)
    S = pilot.S
    (x0, _), (x1, _) = P["bounds"]
    half = (x1 - x0) / 2 * S
    r = BALL_R_PX * S
    objs = bpy.data.objects
    # Score board: the record's bounce count (the eval printed its sample's 5).
    bounces = len(rec.answer["walls"])
    board = objs["Score chalk"]
    board.data.body = f"TABLE 4\nPRACTICE  DRILL\n{bounces} CUSHION{'S' if bounces > 1 else ''}"
    # Arrow: the record's direction and frames, laid on the table surfaces.
    chalk = objs["Chalk arrow shaft"].active_material
    for name in ("Chalk arrow shaft", "Chalk arrow head"):
        objs.remove(objs[name], do_unlink=True)
    start = np.array(pilot.px(rec.scene["start"]))
    th = rec.scene["direction_rad"]
    u = np.array([math.cos(th), -math.sin(th)])  # canvas y-down -> world y-up
    framing = fit_camera(cam, half + CUSHION_W + RAIL_SHOWN)
    # The arrow must read on the first frame (the task input) and on any arrow frame the
    # verifier checks (an event frame); on other frames the ball may roll over the chalk.
    events = {int(e["frame"]) for e in rec.events}
    legible = [f for f in rec.scene["arrow_frames"] if f == 0 or f in events]
    balls = [np.array(pilot.px(P["ball"]["path"][f])) for f in legible]
    plan = arrow_plan(start, u, r, half, balls, np.array(cam.location), project_fn(cam, ctx.size))
    arrow = chalk_arrow(start, u, plan, chalk)
    shown = set(rec.scene["arrow_frames"])
    for ob in arrow:
        for f in range(rec.frames):
            on = f in shown
            ob.hide_render = ob.hide_viewport = not on
            ob.keyframe_insert("hide_render", frame=f + 1)
            ob.keyframe_insert("hide_viewport", frame=f + 1)
    b.studio(hdri, power)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    bpy.context.view_layer.update()

    ball_root = objs["Cue ball track"]
    track = rec.entity("ball").track

    def ball_anchor(f: int) -> tuple[float, float, float]:
        x, y = pilot.px([track[f]["x"], track[f]["y"]])
        return (x, y, r)

    if plan["anchor"] is None:
        raise ValueError("no part of the arrow shaft is seen past the ball")
    mid = start + u * plan["anchor"]
    arrow_pt = (float(mid[0]), float(mid[1]), CLOTH_Z + LIFT)
    return Built(
        camera=cam,
        # The record splits the source arrow into shaft and head; the chalk arrow is one
        # mark, verified as one (its head alone spans < 24 px at 512^2).
        entity_objects={"ball": [ball_root], "arrow_shaft": arrow},
        anchors={"ball": ball_anchor, "arrow_shaft": lambda f: arrow_pt},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "builder": "render_pilot.scene_o15",
            "hdri": hdri,
            "identity_entities": [],
            "ball_radius_world": round(r, 4),
            "cushion_half_world": round(half, 4),
            "arrow": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in plan.items()},
            "camera_location": [round(v, 4) for v in cam.location],
            "framing": framing,
            "score_board": board.data.body,
        },
    )
