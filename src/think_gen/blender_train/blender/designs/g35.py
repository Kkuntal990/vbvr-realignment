"""G-35 training design: a bank shot onto target rings at a billiards coaching table.

New design (no bench samples). The scene: a square, pocketless cushioned practice table in a
billiards coaching studio. A white training cue ball with six red dots (the "measle" ball
coaches use so the roll can be seen) rests on tournament-blue cloth; 4-6 white vinyl target
rings (the position stickers coaches lay out for drills) sit on the right half of the cloth;
an overhead drill projector on a boom stand shows a white aim arrow on the cloth from the
ball until the shot starts. The ball banks off the black rubber cushions and rolls to rest
inside one ring. Context outside the table: a wall cue rack with cues, the projector boom,
a coaching poster, a tripod video camera, a stool, a blue chalk cube on a rail corner.

Concept choice (three candidates, 2026-11-23):

1. **Billiards bank shot at a coaching table (chosen).** A ball on cloth rolls straight,
   rebounds off rubber cushions by the law of reflection and slows under rolling resistance;
   speed is continuous through every cushion and it stops wherever its pace runs out, so a
   target ring is reached by a real, credible mechanism. Flat vinyl rings let the ball roll
   over non-target rings (1,011 of 10,000 source routes cross one). The box is square and
   pocketless like the O-15 table, so its ball : table ratio (1 : 14, forced by the 24 px
   verifier floor) is the eval's accepted practice-table proportion.
2. **Carrom striker rebound shot (rejected).** A carrom board is a real square board with
   cushions and the striker slides and slows by friction, but every real board has four
   corner pockets: about 1,100 source routes pass within a pocket radius of a corner and the
   striker would drop in, so the object cannot do 11 % of the source motions, and a
   pocketless carrom board does not exist.
3. **Mini-golf bank shot (rejected).** Bank putts off timber kerbs are real, but at the
   required 1 : 14 ball : box ratio the hole is a 60 cm box (a toy, not a course), several
   target cups would capture the ball when it rolls over them (1,011 routes), and flat rings
   on turf have no real counterpart; ``S04`` putting is also G-1's seed setting.

Sibling distinction (O-15 is the In-Domain billiards family; O-29 also uses a pool table):
O-15 is a pool hall with a pale-green table, light wooden rails, mother-of-pearl diamonds,
turned legs, green glass lamp shades, a black eight ball and an orange chalk arrow; this is a
modern coaching studio with tournament-blue cloth, black laminate rails with aluminium
corner caps and round white sights, square black legs, a red-dot training ball, white vinyl
target rings and a projected light arrow under a projector boom. Separation rule: checked
against the Out-of-Domain cards; nearest are O-27 (air hockey table with dashed target
circles, workshop), G-222 (rubber balls on a workbench) and O-62 (ball drop with a height
scale): none uses a billiards table, cloth, cushions or a cue ball.

Task fidelity (adapter ``g35``): the record's route is the exact reflection route (re-solved,
D6) and its time law one uniform deceleration over the source's moving window, so every
contact is specular and the ball's speed never jumps; the ball rolls (it rotates about the
axis perpendicular to its motion by arc / radius, so the dots turn with the roll). Method:
**replay** of that record (no physics engine); contacts are physically credible by
construction (exact reflection at the cushion face, no speed jump, rest on the target).

Drawn sizes and camera (probe g35-probe1: the 38 px ball spanned 25 px on the far cushion
and the 29 px rings 19 px, under the 24 px verifier floor): the ball's radius is
``BALL_R_PX`` (source 30) and the cushion faces stand at the centre limits plus that radius,
so every contact touches the cushion exactly where the route's centre turns (O-15
precedent). Rings: outer radius ``RING_R_PX`` (= the source's 30). The camera looks down at
``ELEVATION`` through a long lens (less perspective shrink at the far cushion) and is fitted
to the cushion tops plus ``FRAME_EXTRA`` of rail, so the cloth fills the frame and the outer
rails run out of it (O-15 training precedent: the table fills the frame). At that elevation
a resting ball hides everything within ``R tan(e / 2)`` = 29.4 px in front of its centre, so
the target ring (30 px) is covered once the ball rests on it, as in the source; the record
marks it ``covered`` and the build refuses a clip where more than ``HIDDEN_MAX_PX`` of it
would show. The arrow: from the ball edge forward (``ARROW_GAP`` .. ``ARROW_LEN`` beyond the
edge, the source's 92 px), clipped short of a cushion; where too little of it is seen past
the ball from the camera, the same arrow is projected behind the ball, pointing at it (O-15
precedent); a ball against a cushion with the arrow pointing into it gets the arrow
across the cushion and rail tops (projected light lies on whatever is under it).

Design refusals (pinhole copy of the probe camera over all 10,000 clips, 2026-11-23): 268
clips (2.7 %) are refused because on a contact key frame the ball stands half over a target
ring (mostly the row's last ring, 18 px from the right cushion's contact line): such a ring
is neither covered nor legible (< 50 px or < 25 px span), so the verifier could only fail
it. No arrow refusals once the draped layout exists (112 before it); 525 clips use the
behind-the-ball arrow; plus the adapter's 8 source exclusions.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import v2_assets as a
from mathutils import Quaternion, Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-35"
VERSION = "g35-v1"
S = 10.0 / 1024  # world units per canvas px
BALL_R_PX = 42.0
RING_R_PX, RING_W_PX = 30.0, 5.0
CUSHION_W, CUSHION_H = 0.32, 0.5
RAIL_W, RAIL_TOP = 0.55, 0.58
CLOTH_Z = 0.0
TABLE_H = 5.4  # cloth height above the floor
ARROW_GAP, ARROW_LEN = 6.0, 120.0  # canvas px beyond the ball edge (source 92 for a 30 px ball)
ARROW_LONG = 170.0
SHAFT_W_PX, HEAD_LEN_PX, HEAD_HALF_PX = 8.0, 24.0, 13.0
CUSHION_CLEAR_PX = 10.0
MIN_ARROW_SPAN = 26.0  # px at 512^2 the arrow outline seen past the ball must span
ELEVATION, AZIMUTH, LENS = 70.0, 6.0, 90.0
FRAME_MARGIN = 0.012
FRAME_EXTRA = 0.15  # world units of rail kept in frame beyond the cushion tops
HIDDEN_MAX_PX = 15.0  # a covered ring may show at most this much past the ball
PARTIAL_MIN_PX, PARTIAL_MIN_SPAN = 50.0, 25.0  # a visible ring must show at least this
EXPOSURE_EV = -1.0
LIFT = 0.004
PROMPT_RULES = [
    (
        "The scene shows a ball with an arrow indicating its initial direction",
        "A training cue ball sits on a square billiards practice table, with a projected "
        "arrow indicating its initial direction",
    ),
    (
        "several empty target positions (hollow circles) on the right side",
        "several empty target rings stuck on the cloth on the right side",
    ),
    ("bouncing off walls", "bouncing off the cushions"),
    ("one of the target positions", "one of the target rings"),
]


def xy(cx: float, cy: float) -> tuple[float, float]:
    """Canvas px -> world xy (canvas centre at the origin, y up)."""
    return (cx - 512.0) * S, (512.0 - cy) * S


def table_half(rec: TaskRecord) -> float:
    """Half-width (world) of the square inside the cushion faces."""
    lo, hi = rec.scene["centre_limits"]
    return ((hi - lo) / 2 + BALL_R_PX) * S


def arrow_candidates(start: np.ndarray, u: np.ndarray, half: float) -> list[dict]:
    """Front / behind arrow layouts in world units along ``u`` from the ball centre.

    Each is ``{"tail", "tip", "behind"}`` (signed distances along ``u``); the head is the
    last ``HEAD_LEN_PX`` before ``tip``. Front arrows stop ``CUSHION_CLEAR_PX`` short of the
    cushion face; behind arrows end ``ARROW_GAP`` behind the ball, pointing at it.
    """

    def room(direction: np.ndarray) -> float:
        ts = []
        for k in (0, 1):
            if abs(direction[k]) > 1e-9:
                ts.append((math.copysign(half, direction[k]) - start[k]) / direction[k])
        return min(t for t in ts if t > 0) - CUSHION_CLEAR_PX * S

    r = BALL_R_PX * S
    front, back = room(u), room(-u)
    out = []
    for length in (ARROW_LEN, ARROW_LONG):
        tail = r + ARROW_GAP * S
        out.append({"tail": tail, "tip": min(r + length * S, front), "behind": False})
        tip = -(r + ARROW_GAP * S)
        out.append({"tail": -min(back, r + length * S), "tip": tip, "behind": True})
    # Last resort (a ball against a cushion, the arrow pointing into it): projected light
    # falls on whatever is in its way, so the same arrow lies across the cushion and rail
    # tops in front of the ball.
    rail_room = front + (CUSHION_W + RAIL_W - 0.12) * min(
        1 / max(abs(u[0]), 1e-9), 1 / max(abs(u[1]), 1e-9)
    )
    out.append(
        {
            "tail": r + ARROW_GAP * S,
            "tip": min(r + ARROW_LEN * S, rail_room),
            "behind": False,
            "draped": True,
        }
    )
    return out


def surface_z(p: np.ndarray, half: float) -> float:
    """Height of the surface the projected light falls on at plate point ``p``: cloth inside
    the cushion faces, then the cushion top, then the rail top."""
    d = max(abs(float(p[0])), abs(float(p[1])))
    if d <= half:
        return CLOTH_Z
    if d <= half + CUSHION_W - 0.12:
        return CUSHION_H
    return RAIL_TOP


def seen(points: np.ndarray, cam: np.ndarray, centres: list[np.ndarray], r: float) -> np.ndarray:
    """Mask of world ``points`` (N, 3) the camera sees past spheres of radius ``r``."""
    d = points - cam
    keep = np.ones(len(points), bool)
    for c in centres:
        t = np.clip(((c - cam) @ d.T) / (d * d).sum(1), 0, 1)
        keep &= np.linalg.norm(cam + t[:, None] * d - c, axis=1) > r * 1.04
    return keep


def project_fn(cam, size: int):
    """World points (N, 3) -> pixels (N, 2)."""
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene

    def project(pts: np.ndarray) -> np.ndarray:
        out = []
        for p in pts:
            v = world_to_camera_view(scene, cam, Vector(tuple(float(c) for c in p)))
            out.append((v.x * size, (1 - v.y) * size))
        return np.array(out)

    return project


def plan_arrow(start: np.ndarray, u: np.ndarray, half: float, cam_loc: np.ndarray, project) -> dict:
    """The first arrow layout whose drawn outline, seen past the resting ball, spans the
    minimum (the verifier measures the mask's extent, shaft and head together)."""
    r = BALL_R_PX * S
    ball = np.array([start[0], start[1], CLOTH_Z + r])
    n = np.array([-u[1], u[0]])
    tried = []
    for c in arrow_candidates(start, u, half):
        shaft_end = c["tip"] - HEAD_LEN_PX * S
        if shaft_end - c["tail"] < 0.05:
            c["visible"] = 0.0
            tried.append(c)
            continue
        s = np.arange(c["tail"], c["tip"], 0.01)
        half_w = np.where(
            s > shaft_end,
            HEAD_HALF_PX * S * (c["tip"] - s) / (HEAD_LEN_PX * S),
            SHAFT_W_PX * S / 2,
        )
        out = []
        for side in (-1.0, 0.0, 1.0):
            q = start[None] + u[None] * s[:, None] + n[None] * (side * half_w)[:, None]
            out.append(np.c_[q, [surface_z(v, half) + LIFT for v in q]])
        pts = np.concatenate(out)
        ok = seen(pts, cam_loc, [ball], r)
        span = float(np.ptp(project(pts[ok]), axis=0).max()) if ok.sum() > 1 else 0.0
        c["visible"] = round(span, 1)
        centre_ok = ok[len(s) : 2 * len(s)]
        shaft = s[centre_ok & (s <= shaft_end)]
        c["anchor"] = float(shaft[len(shaft) // 2]) if len(shaft) else None
        tried.append(c)
        if span >= MIN_ARROW_SPAN and c["anchor"] is not None:
            return c
    raise ValueError(
        "no legible arrow layout (seen px: "
        + " / ".join(f"{c.get('visible', 0):.1f}" for c in tried)
        + ")"
    )


def arrow_meshes(start: np.ndarray, u: np.ndarray, plan: dict, mat, half: float) -> list:
    """Projected light arrow: a shaft strip and a head triangle laid on the surfaces under it
    (the cloth; for a draped arrow also the cushion and rail tops)."""
    n = np.array([-u[1], u[0]])
    w = SHAFT_W_PX * S / 2
    base = plan["tip"] - HEAD_LEN_PX * S

    def z(p: np.ndarray) -> float:
        return surface_z(p, half) + LIFT

    verts, faces = [], []
    for k, t in enumerate(np.linspace(plan["tail"], base + 0.01, 32)):
        p = start + u * t
        verts += [(*(p + n * w), z(p)), (*(p - n * w), z(p))]
        if k:
            i = 2 * k
            faces.append((i - 2, i, i + 1, i - 1))
    shaft = b.mesh("Projected arrow shaft", [tuple(map(float, v)) for v in verts], faces, mat)
    c, tip = start + u * base, start + u * plan["tip"]
    hh = HEAD_HALF_PX * S
    tri = [tip, c + n * hh, c - n * hh]
    head = b.mesh(
        "Projected arrow head",
        [(float(q[0]), float(q[1]), z(q)) for q in tri],
        [(0, 1, 2)],
        mat,
    )
    return [shaft, head]


def ring_mesh(name: str, centre: tuple[float, float], mat) -> bpy.types.Object:
    """A flat vinyl ring sticker (annulus, 0.3 mm proud of the cloth)."""
    import render_pilot as pilot

    r_out, r_in = RING_R_PX * S, (RING_R_PX - RING_W_PX) * S
    ob = pilot.annulus(name, r_in, r_out, CLOTH_Z, CLOTH_Z + 0.003, mat)
    ob.location = (centre[0], centre[1], 0.0)
    return ob


def ring_anchor(
    centre: tuple[float, float], cam_loc: np.ndarray, balls: list[np.ndarray], project
) -> tuple[tuple[float, float, float], float]:
    """A point on the ring band seen past the ball on every key frame (nearest the camera
    first). Returns the point and the number of key frames it is seen on (all, or fewer)."""
    rr = (RING_R_PX - RING_W_PX / 2) * S
    ang = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    pts = np.c_[
        centre[0] + rr * np.cos(ang),
        centre[1] + rr * np.sin(ang),
        np.full(len(ang), CLOTH_Z + 0.003),
    ]
    r = BALL_R_PX * S
    counts = np.zeros(len(ang))
    for c in balls:
        counts += seen(pts, cam_loc, [c], r)
    # Prefer points seen on every key frame, then the one nearest the camera.
    dist = np.linalg.norm(pts - cam_loc, axis=1)
    order = np.lexsort((dist, -counts))
    i = int(order[0])
    return (float(pts[i][0]), float(pts[i][1]), float(pts[i][2])), float(counts[i])


def ring_seen_px(
    c: tuple[float, float], cam_loc: np.ndarray, ball: np.ndarray, project
) -> tuple[float, float]:
    """(pixel area, pixel span) of a ring band the camera sees past one ball position."""
    r_in, r_out = (RING_R_PX - RING_W_PX) * S, RING_R_PX * S
    rad = np.linspace(r_in, r_out, 6)
    ang = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    rr, aa = np.meshgrid(rad, ang)
    pts = np.c_[
        c[0] + (rr * np.cos(aa)).ravel(),
        c[1] + (rr * np.sin(aa)).ravel(),
        np.full(rr.size, CLOTH_Z + 0.003),
    ]
    ok = seen(pts, cam_loc, [ball], BALL_R_PX * S)
    ring = np.c_[c[0] + r_out * np.cos(ang), c[1] + r_out * np.sin(ang), np.full(len(ang), 0.0)]
    q = project(ring)
    x, y = q[:, 0], q[:, 1]
    outer_px = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    band_px = outer_px * (1 - (r_in / r_out) ** 2)
    span = float(np.ptp(project(pts[ok]), axis=0).max()) + 1 if ok.sum() > 2 else 0.0
    return band_px * float(ok.mean()), span


def fit_camera(cam, corners: list[Vector], target: Vector) -> dict:
    """Aim at ``target`` from ``ELEVATION`` / ``AZIMUTH`` and fit ``corners`` in the frame."""
    from bpy_extras.object_utils import world_to_camera_view

    cam.data.lens = LENS
    cam.data.sensor_width = 36
    e, az = math.radians(ELEVATION), math.radians(AZIMUTH)
    direction = Vector((math.sin(az) * math.cos(e), -math.cos(az) * math.cos(e), math.sin(e)))

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        m = FRAME_MARGIN
        for c in corners:
            p = world_to_camera_view(bpy.context.scene, cam, c)
            if not (p.z > 0 and m <= p.x <= 1 - m and m <= p.y <= 1 - m):
                return False
        return True

    lo, hi = 1.0, 300.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    return {"distance": round(hi, 3), "elevation": ELEVATION, "azimuth": AZIMUTH, "lens": LENS}


def materials() -> dict:
    """The studio's materials."""
    return {
        "cloth": a.surface("Tournament blue cloth", (34, 86, 132), 0.95, 260, 0.05),
        "cushion": a.surface("Cushion cloth", (30, 76, 118), 0.93, 260, 0.05),
        "rail": b.mat("Black laminate rail", (26, 27, 30), 0.38),
        "alu": b.mat("Brushed aluminium cap", (176, 180, 184), 0.3, 0.9),
        "sight": b.mat("White rail sight", (236, 234, 226), 0.3),
        "ball": b.mat("Training cue ball resin", (236, 232, 222), 0.16),
        "dot": b.mat("Training ball red dot", (190, 28, 34), 0.2),
        "ring": b.mat("White vinyl ring", (232, 232, 226), 0.62),
        "arrow": b.mat("Projected arrow light", (236, 244, 255), 0.6, emission=2.6),
        "floor": b.pbr("Wood048", (176, 136, 92), 0.45),
        "wall": a.surface("Studio wall", (150, 154, 156), 0.9, 30, 0.04),
        "black": b.mat("Satin black", (22, 22, 24), 0.45),
        "steel": b.mat("Satin steel", (155, 160, 164), 0.32, 0.8),
        "maple": b.pbr("Wood048", (196, 152, 96), 0.7),
        "chalk": b.mat("Cue chalk blue", (40, 92, 172), 0.9),
        "paper": b.mat("Poster paper", (228, 224, 212), 0.85),
        "lens": b.mat("Projector lens glass", (30, 40, 48), 0.08, 0.2),
        "leather": b.mat("Stool leather", (64, 40, 28), 0.55),
    }


def build_table(half: float, m: dict) -> list[Vector]:
    """Cloth bed, cushions, rails with sights and aluminium caps, apron and legs.

    Returns the rail-top corners (for framing).
    """
    outer = half + CUSHION_W + RAIL_W - 0.12
    b.box("Practice table bed", (0, 0, -0.35), (outer * 2, outer * 2, 0.62), m["rail"], bevel=0.03)
    b.box(
        "Cloth bed",
        (0, 0, CLOTH_Z - 0.03),
        ((half + CUSHION_W) * 2,) * 2 + (0.06,),
        m["cloth"],
        bevel=0,
    )
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        long = half * 2 + CUSHION_W * 2
        size = (CUSHION_W, long, CUSHION_H) if sx else (long, CUSHION_W, CUSHION_H)
        c = half + CUSHION_W / 2
        b.box("Rubber cushion", (sx * c, sy * c, CUSHION_H / 2), size, m["cushion"], bevel=0.07)
        rc = half + CUSHION_W + RAIL_W / 2 - 0.12
        rlong = outer * 2
        # The rail runs down to the bed so no gap shows under it from outside.
        rh = RAIL_TOP + 0.5
        rsize = (RAIL_W, rlong, rh) if sx else (rlong, RAIL_W, rh)
        b.box("Laminate rail", (sx * rc, sy * rc, RAIL_TOP - rh / 2), rsize, m["rail"], bevel=0.05)
        for t in np.linspace(-half * 0.75, half * 0.75, 7):
            loc = (sx * rc, t, RAIL_TOP + 0.004) if sx else (t, sy * rc, RAIL_TOP + 0.004)
            b.cyl("Round rail sight", loc, 0.055, 0.012, m["sight"], vertices=20)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(
                "Aluminium corner cap",
                (sx * (outer - 0.45), sy * (outer - 0.45), RAIL_TOP + 0.01),
                (0.9, 0.9, 0.05),
                m["alu"],
                bevel=0.04,
            )
            b.box(
                "Square table leg",
                (sx * (outer - 0.7), sy * (outer - 0.7), -TABLE_H / 2 - 0.3),
                (0.75, 0.75, TABLE_H - 0.6),
                m["rail"],
                bevel=0.03,
            )
            b.cyl(
                "Leveling foot",
                (sx * (outer - 0.7), sy * (outer - 0.7), -TABLE_H + 0.06),
                0.3,
                0.12,
                m["alu"],
            )
    return [Vector((sx * outer, sy * outer, RAIL_TOP)) for sx in (-1, 1) for sy in (-1, 1)]


def build_room(half: float, m: dict, rng) -> dict:
    """Studio floor and walls, the projector boom, cue rack, poster, tripod and stool."""
    floor_z = -TABLE_H
    wall_y = half + 7.5
    b.box("Studio floor", (0, 0, floor_z - 0.1), (80, 80, 0.2), m["floor"], bevel=0)
    b.box("Studio back wall", (0, wall_y + 0.15, floor_z + 11), (80, 0.3, 22), m["wall"], bevel=0)
    b.box("Studio side wall", (-half - 9.0, 0, floor_z + 11), (0.3, 80, 22), m["wall"], bevel=0)
    b.box(
        "Skirting board", (0, wall_y - 0.03, floor_z + 0.25), (80, 0.08, 0.5), m["black"], bevel=0
    )
    # Cue rack on the back wall.
    b.box("Wall cue rack", (-3.2, wall_y - 0.12, 2.8), (4.6, 0.16, 0.5), m["maple"], bevel=0.04)
    b.box("Cue rack foot", (-3.2, wall_y - 0.25, floor_z + 0.9), (4.6, 0.4, 0.25), m["maple"])
    for i, x in enumerate(np.linspace(-5.0, -1.4, 6)):
        cue = b.lathe(
            "Racked cue",
            [(0, 0.075), (6.6, 0.042), (7.2, 0.036)],
            b.pbr("Wood062", (150, 104, 60), 1.2),
            center=(x, wall_y - 0.3, floor_z + 0.8),
        )
        cue.rotation_euler.x = math.radians(-2.5)
    # Coaching poster.
    b.box("Drill poster frame", (3.6, wall_y - 0.05, 3.2), (3.4, 0.08, 2.4), m["black"], bevel=0.02)
    b.box("Drill poster", (3.6, wall_y - 0.1, 3.2), (3.1, 0.02, 2.1), m["paper"], bevel=0)
    b.text("Poster title", "BANK SHOTS", (3.6, wall_y - 0.12, 3.95), 0.32, m["black"], plane="XZ")
    for k in range(4):
        b.box(
            "Poster diagram line",
            (3.6 + (k - 1.5) * 0.65, wall_y - 0.12, 2.9),
            (0.42, 0.01, 0.06),
            m["chalk"],
            bevel=0,
        )
    # Tripod with a coaching camera at the right of the far side.
    tx, ty = half + 2.4, half + 3.4
    for k in range(3):
        ang = k * 2 * math.pi / 3 + 0.4
        b.tube(
            "Tripod leg",
            [(tx, ty, 2.0), (tx + 1.0 * math.cos(ang), ty + 1.0 * math.sin(ang), floor_z)],
            0.045,
            m["black"],
        )
    b.box("Coaching camera body", (tx, ty, 2.35), (0.7, 0.45, 0.5), m["black"], bevel=0.05)
    b.cyl("Coaching camera lens", (tx - 0.2, ty - 0.35, 2.35), 0.16, 0.4, m["lens"], axis="Y")
    # Stool by the near-right corner.
    sx, sy = half + 2.6, -half + 1.0
    b.cyl("Stool seat", (sx, sy, floor_z + 3.0), 0.7, 0.18, m["leather"])
    for k in range(4):
        ang = k * math.pi / 2 + 0.3
        b.tube(
            "Stool leg",
            [
                (sx + 0.3 * math.cos(ang), sy + 0.3 * math.sin(ang), floor_z + 2.9),
                (sx + 0.6 * math.cos(ang), sy + 0.6 * math.sin(ang), floor_z),
            ],
            0.05,
            m["steel"],
        )
    # A house cue resting along the near rail and a folded towel on the far rail: what a
    # coaching table carries between drills, both outside the cloth.
    rc = half + CUSHION_W + RAIL_W / 2 - 0.12
    cue = b.lathe(
        "Cue resting on the rail",
        [(0, 0.075), (0.25, 0.075), (0.3, 0.06), (6.2, 0.042), (8.4, 0.03), (8.6, 0.03)],
        b.pbr("Wood062", (150, 104, 60), 1.2),
        center=(0.0, 0.0, 0.0),
    )
    b.cyl("Cue ferrule", (0.0, 0.0, 8.62), 0.031, 0.08, m["sight"], cue)
    cue.rotation_euler = (0.0, math.pi / 2, 0.0)
    cue.location = (-half * 0.95, -rc - 0.05, RAIL_TOP + 0.075)
    b.box(
        "Folded microfibre towel",
        (half * 0.45, rc, RAIL_TOP + 0.06),
        (1.3, 0.5, 0.12),
        a.surface("Microfibre towel", (196, 200, 204), 0.97, 90, 0.2),
        bevel=0.05,
    )
    # Chalk cube on a near rail corner.
    outer = half + CUSHION_W + RAIL_W - 0.12
    b.box(
        "Cue chalk cube",
        (outer - 0.5, -outer + 0.5, RAIL_TOP + 0.1),
        (0.2, 0.2, 0.17),
        m["chalk"],
        bevel=0.015,
    )
    return {}


def inside(poly: np.ndarray, p: np.ndarray) -> bool:
    """Point-in-polygon (even-odd) for a projected outline."""
    x, y = p
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, axis=0)):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def place_projector(half: float, corners: list[Vector], project, size: int, m: dict) -> dict:
    """The drill projector on a boom stand behind the far-left table corner.

    The head goes where the camera sees it (top-left of the frame, off the table's outline),
    as high as that allows, with its lens turned to the table centre.
    """
    outline = project(np.array([tuple(c) for c in corners]))
    hull = outline[np.argsort(np.arctan2(*(outline - outline.mean(0)).T[::-1]))]
    floor_z = -TABLE_H
    best = None
    for z in np.linspace(7.0, 1.2, 15):
        for x in np.linspace(-half - 0.4, -half - 3.0, 9):
            for y in np.linspace(half + 1.0, half + 3.5, 6):
                q = project(np.array([[x, y, z]]))[0] / size
                ok = 0.05 <= q[0] <= 0.32 and 0.03 <= q[1] <= 0.24
                if ok and not inside(hull, q * size):
                    best = (x, y, z)
                    break
            if best:
                break
        if best:
            break
    if best is None:
        return {"projector": None}
    hx, hy, hz = best
    bx, by = hx - 0.9, hy + 1.4
    b.cyl("Boom stand base", (bx, by, floor_z + 0.08), 0.9, 0.16, m["black"])
    b.cyl(
        "Boom stand pole", (bx, by, (floor_z + hz + 0.6) / 2), 0.09, hz + 0.6 - floor_z, m["steel"]
    )
    b.tube(
        "Boom arm", [(bx, by, hz + 0.6), (hx, hy, hz + 0.6), (hx, hy, hz + 0.25)], 0.07, m["steel"]
    )
    head = b.root("Drill projector", (hx, hy, hz))
    b.box("Drill projector housing", (0, 0, 0), (1.1, 0.85, 0.42), m["black"], head, bevel=0.06)
    b.cyl("Projector lens", (0, -0.43, -0.02), 0.17, 0.14, m["lens"], head, axis="Y")
    for k in range(5):
        b.box(
            "Projector vent slot",
            (-0.3 + 0.15 * k, 0.43, 0.0),
            (0.05, 0.01, 0.22),
            m["steel"],
            head,
            bevel=0,
        )
    aim = Vector((0.0, 0.0, 0.0)) - Vector((hx, hy, hz))
    head.rotation_euler = aim.to_track_quat("-Y", "Z").to_euler()
    return {"projector": [round(float(v), 3) for v in best]}


def lights(rng) -> dict:
    """Low HDRI, window/fill from ``b.studio`` and one softbox centred over the table."""
    power = jitter(rng, 0.75, 0.1)
    b.studio("art_studio_2k.hdr", power)
    energy = jitter(rng, 1600, 0.1)
    b.area("Close-up softbox", (0.0, 0.0, 12.0), energy, 12.0, (0, 0, 0), (1, 0.98, 0.95))
    return {"hdri_power": round(power, 3), "softbox_energy": round(energy, 1)}


def ball_object(r: float, m: dict) -> bpy.types.Object:
    """The training cue ball: white resin with six red dots, origin at its centre."""
    root = b.root("Training cue ball")
    root.rotation_mode = "QUATERNION"
    b.sphere("Cue ball resin", (0, 0, 0), r, m["ball"], root)
    for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        v = Vector(d) * r * 0.985
        dot = b.sphere("Red training dot", tuple(v), r * 0.17, m["dot"], root, (1, 1, 0.25))
        dot.rotation_mode = "QUATERNION"
        dot.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(d))
    return root


def animate_ball(root, rec: TaskRecord, r: float) -> None:
    """Per-frame location and rolling rotation (axis z x motion, angle = arc / r)."""
    track = rec.entity("ball").track
    q = Quaternion()
    prev = None
    for f, s in enumerate(track):
        x, y = xy(s["x"], s["y"])
        if prev is not None:
            dx, dy = x - prev[0], y - prev[1]
            dist = math.hypot(dx, dy)
            if dist > 1e-9:
                q = Quaternion(Vector((-dy / dist, dx / dist, 0.0)), dist / r) @ q
        prev = (x, y)
        root.location = (x, y, CLOTH_Z + r)
        root.rotation_quaternion = q
        root.keyframe_insert("location", frame=f + 1)
        root.keyframe_insert("rotation_quaternion", frame=f + 1)
    for fc in root.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the coaching-table scene for one record."""
    rng = ctx.rng("g35")
    m = materials()
    half = table_half(rec)
    r = BALL_R_PX * S
    corners = build_table(half, m)
    room = build_room(half, m, rng)
    light = lights(rng)
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    cam = b.camera((0, -20, 20), (0, 0, 0), LENS)
    edge = half + CUSHION_W + FRAME_EXTRA
    frame_pts = [Vector((sx * edge, sy * edge, CUSHION_H)) for sx in (-1, 1) for sy in (-1, 1)]
    framing = fit_camera(cam, frame_pts, Vector((0.0, 0.0, CUSHION_H / 2)))
    project = project_fn(cam, ctx.size)
    room.update(place_projector(half, corners, project, ctx.size, m))
    cam_loc = np.array(cam.location)
    # Ball.
    ball = ball_object(r, m)
    animate_ball(ball, rec, r)
    track = rec.entity("ball").track
    key = sorted({0, rec.frames - 1, *(int(e["frame"]) for e in rec.events)})
    balls = [np.array([*xy(track[f]["x"], track[f]["y"]), CLOTH_Z + r]) for f in key]
    # Projected ball sizes on the key frames (verifier floor 24 px).
    spans = []
    for c in balls:
        ring = np.array(
            [
                [c[0] + r * math.cos(t), c[1] + r * math.sin(t), c[2]]
                for t in np.linspace(0, 2 * np.pi, 16, endpoint=False)
            ]
        )
        spans.append(float(np.ptp(project(ring), axis=0).max()))
    if min(spans) < 26.0:
        raise ValueError(f"ball spans only {min(spans):.1f} px on a key frame")
    # Target rings.
    entity_objects: dict[str, list] = {"ball": [ball]}
    anchors = {}

    def ball_anchor(f: int) -> tuple[float, float, float]:
        x, y = xy(track[f]["x"], track[f]["y"])
        return (x, y, CLOTH_Z + r)

    anchors["ball"] = ball_anchor
    ring_seen, ring_hidden = {}, {}
    for e in rec.entities:
        if e.kind != "target_circle":
            continue
        c = xy(e.track[0]["x"], e.track[0]["y"])
        ob = ring_mesh(f"Vinyl target ring {e.attrs['target_id']}", c, m["ring"])
        entity_objects[e.id] = [ob]
        shown = [i for i, f in enumerate(key) if e.track[f].get("visible", True)]
        pt, n_seen = ring_anchor(c, cam_loc, [balls[i] for i in shown], project)
        ring_seen[e.id] = f"{int(n_seen)}/{len(shown)}"
        anchors[e.id] = lambda f, pt=pt: pt
        for i, f in enumerate(key):
            area, span = ring_seen_px(c, cam_loc, balls[i], project)
            if i not in shown:
                ring_hidden[e.id] = max(ring_hidden.get(e.id, 0.0), round(area, 1))
                if area > HIDDEN_MAX_PX:
                    raise ValueError(f"{e.id} shows {area:.0f} px past the ball at rest")
            elif area < PARTIAL_MIN_PX or span < PARTIAL_MIN_SPAN:
                # The ball stands over this ring on a key frame (a contact next to it):
                # half covered, neither hidden nor legible. Refused (about 2.7 % of clips).
                raise ValueError(
                    f"{e.id} half under the ball on key frame {f} ({area:.0f} px, span {span:.0f})"
                )

    # Arrow: the record's start and direction, projected light on frames 0..15.
    s0 = rec.entity("arrow_shaft").track[0]
    start = np.array(xy(s0["x"], s0["y"]))
    th = math.radians(rec.scene["arrow_deg"])
    u = np.array([math.cos(th), math.sin(th)])  # world y is up, as the record's angle
    plan = plan_arrow(start, u, half, cam_loc, project)
    arrow = arrow_meshes(start, u, plan, m["arrow"], half)
    shown = [bool(s.get("visible", True)) for s in rec.entity("arrow_shaft").track]
    for ob in arrow:
        for f, on in enumerate(shown):
            ob.hide_render = ob.hide_viewport = not on
            ob.keyframe_insert("hide_render", frame=f + 1)
            ob.keyframe_insert("hide_viewport", frame=f + 1)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    mid = start + u * plan["anchor"]
    arrow_pt = (float(mid[0]), float(mid[1]), surface_z(mid, half) + LIFT)
    entity_objects["arrow_shaft"] = arrow
    anchors["arrow_shaft"] = lambda f: arrow_pt
    bpy.context.view_layer.update()
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "concept": "billiards coaching table, bank shot onto vinyl target rings",
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "ball_radius_world": round(r, 4),
            "table_half_world": round(half, 4),
            "ball_span_px_min": round(min(spans), 1),
            "ring_anchor_seen_key_frames": ring_seen,
            "covered_ring_px_seen": ring_hidden,
            "key_frames": key,
            "arrow": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in plan.items()},
            "camera_location": [round(v, 4) for v in cam.location],
            "framing": framing,
            "room": room,
            "lights": light,
            "method": "replay of the re-solved reflection route, uniform deceleration",
        },
    )
