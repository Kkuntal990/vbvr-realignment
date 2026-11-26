"""G-48 training design: a ceramic bearing ball zig-zagging between two guide bars on a
metrology surface plate into one of a column of red ball seats.

New design (no bench samples; setting S01, "bearing inspection station"). The scene: a
light-grey cast-iron surface plate on a steel inspection bench. Two hardened, ground steel
parallel bars are clamped on the plate at the clip's lane width; a black silicon-nitride
bearing ball rests near the left bar; a column of red anodised ball seats is set flush into
the plate beside the right bar. An alignment laser on a small stand at the head of the lane
shows a red arrow on the plate from the ball until it starts; the ball, inked with
engineer's marking blue, rolls at a steady speed, rebounds from bar to bar and drops into
one seat, leaving its blue track on the plate. Context outside the lane: a micrometer, a
dial indicator on a magnetic base, a gauge-block box, a folded shop cloth and an inspection
sheet on a clipboard.

Concept choice (three candidates, 2026-11-23):

1. **Bearing inspection plate with guide bars and ball seats (chosen).** The source's
   walls sit 60-420 px apart and move with every clip, which only an adjustable fixture
   explains: parallel bars are set to a gauge width as a matter of course. A ceramic ball
   on a lapped plate has almost no rolling resistance, so the source's constant speed is
   credible as it is; ground bars reflect it specularly; a flush seat (a counterbore with a
   red anodised rim) captures the ball when it rolls over its bore, a real, abrupt stop.
   The route never passes within 32 px of a non-hit seat, so no seat could catch it early.
2. **Air-hockey table (rejected).** Separation rule: the Out-of-Domain O-27 design is an
   air-hockey table with marked target circles. A table's width is also fixed, while the
   lane width changes by 7x between clips.
3. **Bumper-bowling lane (rejected).** A ball between two bumper rails is a real bounce, but
   the lane width is fixed (one fixed ball : lane ratio against the source's 2.3-16 ball
   widths), and nothing on a lane stops a ball at a mark beside the rail.

Sibling distinction: O-15 (In-Domain parent) is a pool hall billiards table; G-35 is a
billiards coaching table with a cue ball and vinyl rings. This is a metrology bench: cast-iron
plate, steel bars, a black ceramic ball, red seats, measuring instruments. Separation rule
(Out-of-Domain cards compared): O-27 air hockey + target circles, G-222 rubber balls on a
workbench (contact inspection), O-62 ball drop with a height scale, G-169 string
intersections on a lawn, O-6 / G-167 workshop-bench metal parts: none uses a surface plate,
guide bars, a bearing ball or ball seats.

Task fidelity (adapter ``g48``): the record IS the source (route, constant speed, frames);
method: **replay** with physically credible contacts (exact reflection at the bar faces,
constant speed, a capture seat for the stop). The ball sinks into the seat on the stop frame
by the depth a sphere of its radius drops into the seat bore (``SINK``).

Drawn sizes: the ball radius is ``BALL_R_PX`` canvas px (source 13; below about 22 it
spans under 26 px at the far end of the lane, verifier floor 24) and each bar's face stands
at the centre limit plus that radius (O-15 precedent), so contacts happen exactly where the
route turns. Seats: rim outer radius ``SEAT_R_PX`` = the ball's (the source ring is 13.5
for a 13 px ball), bore ``BORE_R_PX``. The camera looks up the lane from its near end at
``ELEVATION``; at that angle the rim's near arc stays in front of the seated ball (a 30+ px
crescent), so the hit seat stays visible and legible at rest, as a ball sitting in a seat
looks. Seat paint is matte and non-metallic (g48-probe1: metallic anodising mirrored the
room and the same red read 0.04-0.07 apart between seats). The laser arrow is the source's
40 px arrow scaled with the ball, from the ball edge forward; it is light, so where it
crosses a bar it lies on the bar's top.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import v2_assets as a
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-48"
VERSION = "g48-v1"
S = 10.0 / 1024  # world units per canvas px
BALL_R_PX = 22.0
SEAT_R_PX, BORE_R_PX = 22.0, 11.0
BAR_W_PX, BAR_H = 34.0, 0.42  # bar width (canvas px) and height (world)
BAR_END_PX = 70.0  # bars run this far beyond the start and the last seat
ARROW_GAP_PX, ARROW_TIP_PX = 4.0, 58.0  # beyond the ball edge
SHAFT_W_PX, HEAD_LEN_PX, HEAD_HALF_PX = 5.0, 15.0, 8.0
TRAIL_W_PX = 3.0
PLATE_Z = 0.0
LIFT = 0.003
ELEVATION, AZIMUTH, LENS = 52.0, 0.0, 70.0
FRAME_MARGIN = 0.03
EXPOSURE_EV = -1.0
BENCH_H = 13.0  # plate top above the floor
PROMPT_RULES = [
    (
        "A black ball starts with the shown initial direction arrow.",
        "A black ceramic bearing ball on an inspection plate starts with the initial "
        "direction arrow shown by an alignment laser.",
    ),
    ("the two vertical walls", "the two parallel steel guide bars"),
    ("the red hollow circle targets", "the red ring-rimmed ball seats"),
    ("which target circle is hit", "which ball seat is hit"),
]


def bore_sink() -> float:
    """Depth (world) a ball of ``BALL_R_PX`` sinks into a bore of ``BORE_R_PX``."""
    r, rb = BALL_R_PX * S, BORE_R_PX * S
    return r - math.sqrt(r * r - rb * rb)


class Frame:
    """Canvas -> world mapping for one clip: x about the lane centre, y about the envelope."""

    def __init__(self, rec: TaskRecord) -> None:
        route = np.array(rec.scene["route"])
        ys = [s["y"] for e in rec.entities if e.kind == "target_circle" for s in e.track[:1]]
        self.top = float(route[0][1]) - BAR_END_PX
        self.bottom = max(ys) + BAR_END_PX
        self.yc = (self.top + self.bottom) / 2

    def xy(self, cx: float, cy: float) -> tuple[float, float]:
        """Canvas px -> world xy."""
        return (cx - 512.0) * S, (self.yc - cy) * S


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


def fit_camera(cam, points: list[Vector], target: Vector) -> dict:
    """Aim at ``target`` from ``ELEVATION`` / ``AZIMUTH`` and fit ``points`` in the frame."""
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
        for c in points:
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
    """The inspection station's materials."""
    return {
        "plate": a.surface("Scraped cast-iron plate", (150, 152, 150), 0.42, 140, 0.08, 0.55),
        "bar": b.mat("Ground steel bar", (186, 190, 192), 0.22, 0.95),
        "bar_side": b.mat("Ground steel bar side", (168, 172, 175), 0.3, 0.9),
        "ball": b.mat("Black silicon nitride", (14, 14, 16), 0.12),
        # Matte, non-metallic: g48-probe1's anodised (metallic) seats mirrored the room and
        # one red read as several (identity chroma 0.04-0.07 between seats).
        "seat": b.mat("Red anodised seat", (176, 22, 26), 0.62),
        "bore": b.mat("Seat bore shadow", (12, 12, 12), 0.7),
        "laser": b.mat("Alignment laser light", (255, 40, 30), 0.6, emission=4.0),
        "trail": b.mat("Engineer's marking blue", (18, 52, 120), 0.55),
        "bench": b.mat("Bench steel blue-grey", (70, 84, 96), 0.45, 0.3),
        "floor": a.surface("Epoxy floor", (124, 128, 124), 0.5, 20, 0.04),
        "wall": a.surface("Lab wall", (196, 198, 194), 0.9, 30, 0.04),
        "black": b.mat("Black oxide", (24, 24, 26), 0.4, 0.6),
        "steel": b.mat("Satin steel", (160, 165, 168), 0.3, 0.85),
        "chrome": b.mat("Chrome", (210, 214, 218), 0.12, 1.0),
        "cloth": a.surface("Shop cloth", (92, 104, 120), 0.95, 60, 0.15),
        "paper": b.mat("Inspection sheet", (236, 234, 226), 0.85),
        "clip": b.mat("Clipboard board", (120, 86, 52), 0.6),
        "wood": b.pbr("Wood062", (110, 70, 40), 0.6),
        "glass": b.mat("Dial glass", (210, 220, 225), 0.05, transmission=0.9),
        "dial": b.mat("Dial face", (240, 238, 230), 0.4),
        "magnet": b.mat("Magnetic base black", (30, 30, 32), 0.5),
        "lamp": b.mat("Lamp diffuser", (255, 250, 240), 0.5, emission=1.0),
    }


def matte(mat, specular: float = 0.1):
    """Lower a paint's specular level (G-5 lesson: a shiny paint mirrors the room)."""
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


def bars(lane: dict, fr: Frame, m: dict) -> list:
    """The two guide bars with toe clamps; returns their top corners (for framing)."""
    r = BALL_R_PX * S
    bw = BAR_W_PX * S
    y0, y1 = fr.xy(0, fr.top)[1], fr.xy(0, fr.bottom)[1]
    length = y0 - y1
    ym = (y0 + y1) / 2
    faces = {"left": (lane["lo"] - 512.0) * S - r, "right": (lane["hi"] - 512.0) * S + r}
    pts = []
    for side, face in faces.items():
        sgn = -1 if side == "left" else 1
        xc = face + sgn * bw / 2
        b.box(
            f"Ground parallel bar {side}",
            (xc, ym, BAR_H / 2),
            (bw, length, BAR_H),
            m["bar"],
            bevel=0.012,
        )
        for yy in (y0 - 0.45, y1 + 0.45):
            cx = face + sgn * (bw + 0.28)
            b.box("Toe clamp block", (cx, yy, 0.16), (0.42, 0.5, 0.32), m["black"], bevel=0.03)
            b.cyl("Toe clamp screw", (cx, yy, 0.42), 0.07, 0.32, m["steel"])
            b.cyl("Toe clamp screw head", (cx, yy, 0.6), 0.12, 0.08, m["black"], vertices=6)
        for yy in (y0, y1):
            for x in (face, face + sgn * bw):
                pts.append(Vector((x, yy, BAR_H)))
    return pts


def seat(name: str, c: tuple[float, float], m: dict) -> tuple:
    """A flush red anodised ball seat: rim annulus and a dark bore. Returns (rim, bore)."""
    import render_pilot as pilot

    rim = pilot.annulus(
        name, BORE_R_PX * S, SEAT_R_PX * S, PLATE_Z - 0.04, PLATE_Z + 0.002, m["seat"]
    )
    rim.location = (c[0], c[1], 0.0)
    # The bore reads as a dark disc flush with the plate (the plate is one solid block).
    bore = b.cyl(f"{name} bore", (c[0], c[1], PLATE_Z + 0.001), BORE_R_PX * S, 0.002, m["bore"])
    return rim, bore


def seat_anchor(
    c: tuple[float, float], cam_loc: np.ndarray, balls: list[np.ndarray]
) -> tuple[tuple[float, float, float], int]:
    """A point on the red rim seen past the ball on every key frame, nearest the camera."""
    rr = (SEAT_R_PX + BORE_R_PX) / 2 * S
    ang = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    pts = np.c_[c[0] + rr * np.cos(ang), c[1] + rr * np.sin(ang), np.full(len(ang), 0.002)]
    r = BALL_R_PX * S
    counts = np.zeros(len(ang))
    for ball in balls:
        counts += seen(pts, cam_loc, [ball], r)
    dist = np.linalg.norm(pts - cam_loc, axis=1)
    i = int(np.lexsort((dist, -counts))[0])
    return (float(pts[i][0]), float(pts[i][1]), float(pts[i][2])), int(counts[i])


def arrow_z(p: np.ndarray, faces: tuple[float, float]) -> float:
    """Height of the projected laser light at plate point ``p``: a bar's top where it lies
    over a bar, else the plate."""
    left_face, right_face = faces
    bw = BAR_W_PX * S
    on_bar = (right_face <= p[0] <= right_face + bw) or (left_face - bw <= p[0] <= left_face)
    return (BAR_H if on_bar else PLATE_Z) + LIFT


def arrow_span() -> tuple[float, float, float]:
    """(tail, shaft end, tip) of the laser arrow, world distances from the ball centre."""
    r = BALL_R_PX * S
    tip = r + ARROW_TIP_PX * S
    return r + ARROW_GAP_PX * S, tip - HEAD_LEN_PX * S, tip


def laser_arrow(start: np.ndarray, u: np.ndarray, faces: tuple[float, float], m: dict) -> list:
    """The projected red arrow from the ball edge forward; on a bar's top where it crosses."""
    n = np.array([-u[1], u[0]])
    tail, base, tip = arrow_span()

    def z_at(p: np.ndarray) -> float:
        return arrow_z(p, faces)

    obs = []
    w = SHAFT_W_PX * S / 2
    s = np.linspace(tail, base + 0.01, 24)
    verts, faces_ = [], []
    for k, t in enumerate(s):
        p = start + u * t
        z = z_at(p)
        verts += [(*(p + n * w), z), (*(p - n * w), z)]
        if k:
            i = 2 * k
            faces_.append((i - 2, i, i + 1, i - 1))
    obs.append(
        b.mesh("Laser arrow shaft", [tuple(map(float, v)) for v in verts], faces_, m["laser"])
    )
    c, t = start + u * base, start + u * tip
    hh = HEAD_HALF_PX * S
    tri = [t, c + n * hh, c - n * hh]
    obs.append(
        b.mesh(
            "Laser arrow head",
            [(float(p[0]), float(p[1]), z_at(p)) for p in tri],
            [(0, 1, 2)],
            m["laser"],
        )
    )
    return obs


def trail_curve(route_w: np.ndarray, m: dict) -> bpy.types.Object:
    """The marking-blue track: a flattened tube along the route, revealed by bevel factor."""
    cu = bpy.data.curves.new("Marking blue track", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 1
    cu.bevel_depth = TRAIL_W_PX * S / 2
    cu.bevel_resolution = 1
    cu.bevel_factor_mapping_start = "SPLINE"
    cu.bevel_factor_mapping_end = "SPLINE"
    sp = cu.splines.new("POLY")
    sp.points.add(len(route_w) - 1)
    for p, v in zip(sp.points, route_w):
        p.co = (float(v[0]), float(v[1]), PLATE_Z + 0.0015, 1)
    ob = bpy.data.objects.new("Marking blue track", cu)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(m["trail"])
    ob.scale = (1, 1, 0.15)
    return ob


def props(lane: dict, fr: Frame, m: dict, rng) -> list[str]:
    """Instruments on the plate and the bench, outside the lane (and the bars' clamps)."""
    outer_l = (lane["lo"] - 512.0) * S - BALL_R_PX * S - BAR_W_PX * S - 0.9
    outer_r = (lane["hi"] - 512.0) * S + BALL_R_PX * S + BAR_W_PX * S + 0.9
    y0, y1 = fr.xy(0, fr.top)[1], fr.xy(0, fr.bottom)[1]
    ym = (y0 + y1) / 2
    placed = []
    # Vernier caliper lying on the plate, left of the lane: beam with a scale, fixed and
    # sliding jaws, depth rod.
    cx, cy = outer_l - 1.2, ym + 1.0
    cal = b.root("Vernier caliper", (cx, cy, 0.0))
    b.box("Caliper beam", (0, 0, 0.03), (2.6, 0.2, 0.05), m["steel"], cal, bevel=0.01)
    for k in range(14):
        b.box(
            "Caliper scale tick",
            (-1.0 + 0.15 * k, 0.04, 0.057),
            (0.012, 0.07 if k % 5 else 0.11, 0.004),
            m["black"],
            cal,
            bevel=0,
        )
    b.box("Caliper fixed jaw", (-1.25, -0.32, 0.03), (0.16, 0.5, 0.05), m["steel"], cal, bevel=0.01)
    b.box(
        "Caliper sliding jaw", (-0.5, -0.27, 0.035), (0.34, 0.42, 0.07), m["steel"], cal, bevel=0.02
    )
    b.box(
        "Caliper thumb wheel", (-0.3, 0.16, 0.05), (0.12, 0.12, 0.09), m["black"], cal, bevel=0.02
    )
    cal.rotation_euler.z = rng.uniform(-0.25, 0.25) + math.pi / 2
    placed.append("vernier caliper")
    # Dial indicator on a magnetic base, right of the lane, far side; its face is turned up
    # toward the camera (white face, ticks, needle).
    dx, dy = outer_r + 1.0, ym + 1.4
    b.box("Magnetic base", (dx, dy, 0.3), (0.7, 0.9, 0.6), m["magnet"], bevel=0.05)
    b.box("Magnetic base switch", (dx + 0.38, dy, 0.42), (0.1, 0.25, 0.12), m["steel"], bevel=0.02)
    b.cyl("Indicator post", (dx, dy, 1.4), 0.06, 1.8, m["chrome"])
    b.tube("Indicator arm", [(dx, dy, 2.2), (dx - 0.7, dy - 0.2, 2.0)], 0.05, m["chrome"])
    dial = b.root("Dial indicator", (dx - 0.85, dy - 0.25, 1.85))
    b.cyl("Dial indicator bezel", (0, 0, 0), 0.4, 0.16, m["chrome"], dial)
    b.cyl("Dial face", (0, 0, 0.085), 0.35, 0.01, m["dial"], dial)
    for k in range(20):
        t = k * math.pi / 10
        b.box(
            "Dial tick",
            (0.3 * math.cos(t), 0.3 * math.sin(t), 0.092),
            (0.012, 0.06, 0.004),
            m["black"],
            dial,
            bevel=0,
        ).rotation_euler.z = t + math.pi / 2
    b.box("Dial needle", (0.08, 0.06, 0.096), (0.26, 0.018, 0.004), m["black"], dial, bevel=0)
    b.cyl("Dial stem", (0, 0, -0.3), 0.04, 0.5, m["chrome"], dial)
    dial.rotation_euler.x = math.radians(40)
    placed.append("dial indicator")
    # Gauge-block box, right of the lane, near side.
    gx, gy = outer_r + 1.2, ym - 1.6
    b.box("Gauge block case", (gx, gy, 0.12), (1.6, 1.0, 0.24), m["wood"], bevel=0.03)
    for k in range(6):
        b.box(
            "Gauge block",
            (gx - 0.6 + 0.24 * k, gy, 0.27),
            (0.14, 0.6, 0.08),
            m["chrome"],
            bevel=0.01,
        )
    placed.append("gauge blocks")
    # Folded shop cloth and the inspection sheet, left of the lane.
    a.paper((outer_l - 1.2, ym - 1.4, 0.035), (1.4, 1.9), m["paper"], angle=rng.uniform(-0.1, 0.1))
    b.box("Clipboard", (outer_l - 1.2, ym - 1.4, -0.01), (1.6, 2.2, 0.04), m["clip"], bevel=0.01)
    b.box("Clipboard clip", (outer_l - 1.2, ym - 0.45, 0.05), (0.6, 0.15, 0.1), m["steel"])
    b.box(
        "Folded shop cloth",
        (outer_l - 0.6, y1 - 0.4, 0.06),
        (1.1, 0.8, 0.12),
        m["cloth"],
        bevel=0.05,
    )
    placed.append("clipboard + cloth")
    return placed


def room(m: dict, plate: tuple[float, float]) -> None:
    """Plate, bench, floor, wall and an inspection lamp."""
    pw, pd = plate
    b.box("Cast-iron surface plate", (0, 0, -0.45), (pw, pd, 0.9), m["plate"], bevel=0.04)
    for sx in (-1, 1):
        b.box(
            "Plate stiffening rib",
            (sx * (pw / 2 - 0.3), 0, -1.15),
            (0.4, pd - 0.6, 0.5),
            m["plate"],
            bevel=0.02,
        )
    b.box("Inspection bench top", (0, 0, -1.55), (pw + 6, pd + 4, 0.3), m["bench"], bevel=0.04)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(
                "Bench leg",
                (sx * (pw / 2 + 2.6), sy * (pd / 2 + 1.6), -BENCH_H / 2 - 0.8),
                (0.5, 0.5, BENCH_H - 1.6),
                m["bench"],
                bevel=0.02,
            )
    b.box("Lab floor", (0, 0, -BENCH_H - 0.1), (80, 80, 0.2), m["floor"], bevel=0)
    wall_y = pd / 2 + 6
    b.box("Lab back wall", (0, wall_y, -BENCH_H + 12), (80, 0.3, 24), m["wall"], bevel=0)
    b.box("Inspection lamp head", (0, 1.0, 10.5), (6, 1.2, 0.3), m["black"], bevel=0.05)
    b.box("Inspection lamp diffuser", (0, 1.0, 10.33), (5.6, 1.0, 0.04), m["lamp"], bevel=0)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the inspection-plate scene for one record."""
    rng = ctx.rng("g48")
    m = materials()
    matte(m["seat"])
    fr = Frame(rec)
    lane = rec.scene["lane"]
    r = BALL_R_PX * S
    left_face = (lane["lo"] - 512.0) * S - r
    right_face = (lane["hi"] - 512.0) * S + r
    plate_w = max(12.0, right_face - left_face + 2 * BAR_W_PX * S + 7.0)
    plate_d = (fr.bottom - fr.top) * S + 3.0
    room(m, (plate_w, plate_d))
    frame_pts = bars(lane, fr, m)
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    power = jitter(rng, 0.5, 0.1)
    b.studio("art_studio_2k.hdr", power)
    energy = jitter(rng, 1100, 0.1)
    b.area("Close-up softbox", (0.0, 0.0, 9.0), energy, 8.0, (0, 0, 0), (0.95, 0.97, 1.0))
    # Seats.
    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    seat_centres = {}
    for e in rec.entities:
        if e.kind == "target_circle":
            c = fr.xy(e.track[0]["x"], e.track[0]["y"])
            rim, bore = seat(f"Red ball seat {e.attrs['target_id']}", c, m)
            entity_objects[e.id] = [rim, bore]
            identity_objects[e.id] = [rim]
            seat_centres[e.id] = c
            frame_pts.append(Vector((c[0], c[1] - SEAT_R_PX * S, 0.0)))
    cam = b.camera((0, -20, 20), (0, 0, 0), LENS)
    framing = fit_camera(cam, frame_pts, Vector((0.0, 0.0, BAR_H / 2)))
    project = project_fn(cam, ctx.size)
    cam_loc = np.array(cam.location)
    placed = props(lane, fr, m, rng)
    # The ball: replayed track, sunk into the seat from the stop frame.
    track = rec.entity("ball").track
    stop = next(int(e["frame"]) for e in rec.events if e["type"] == "stop")
    sink = bore_sink()

    def z_ball(f: int) -> float:
        return PLATE_Z + r - (sink if f >= stop else 0.0)

    ball = b.sphere("Black ceramic bearing ball", (0, 0, 0), r, m["ball"])
    for f, s in enumerate(track):
        x, y = fr.xy(s["x"], s["y"])
        ball.location = (x, y, z_ball(f))
        ball.keyframe_insert("location", frame=f + 1)
    for fc in ball.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"
    entity_objects["ball"] = [ball]
    identity_objects["ball"] = [ball]

    def ball_anchor(f: int) -> tuple[float, float, float]:
        x, y = fr.xy(track[f]["x"], track[f]["y"])
        return (x, y, z_ball(f))

    key = sorted({0, rec.frames - 1, *(int(e["frame"]) for e in rec.events)})
    balls = [np.array(ball_anchor(f)) for f in key]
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
    anchors = {"ball": ball_anchor}
    seat_seen = {}
    for eid, c in seat_centres.items():
        pt, n_seen = seat_anchor(c, cam_loc, balls)
        seat_seen[eid] = n_seen
        anchors[eid] = lambda f, pt=pt: pt
    # Laser arrow on frames 0..2.
    s0 = rec.entity("arrow_shaft").track[0]
    start = np.array(fr.xy(s0["x"], s0["y"]))
    th = math.radians(s0["angle"])
    u = np.array([math.cos(th), math.sin(th)])
    arrow = laser_arrow(start, u, (left_face, right_face), m)
    shown = [bool(s.get("visible", True)) for s in rec.entity("arrow_shaft").track]
    for ob in arrow:
        for f, on in enumerate(shown):
            ob.hide_render = ob.hide_viewport = not on
            ob.keyframe_insert("hide_render", frame=f + 1)
            ob.keyframe_insert("hide_viewport", frame=f + 1)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    tail, base, _ = arrow_span()
    faces = (left_face, right_face)
    cand = []
    for t in np.linspace(tail, base, 40):
        q = start + u * t
        cand.append([q[0], q[1], arrow_z(q, faces)])
    cand = np.array(cand)
    ok = seen(cand, cam_loc, [balls[0]], r)
    if not ok.any():
        raise ValueError("the laser arrow's shaft is hidden behind the ball")
    mid = cand[ok][len(cand[ok]) // 2]
    arrow_pt = (float(mid[0]), float(mid[1]), float(mid[2]))
    entity_objects["arrow_shaft"] = arrow
    anchors["arrow_shaft"] = lambda f: arrow_pt
    # The marking-blue track, revealed with the ball's progress.
    route_w = np.array([fr.xy(*p) for p in rec.scene["route"]])
    trail = trail_curve(route_w, m)
    length = rec.scene["route_length"]
    total = float(np.linalg.norm(np.diff(np.array(rec.scene["route"]), axis=0), axis=1).sum())
    for f, s in enumerate(track):
        # Arc travelled: from the record's frame law (rest, then constant speed).
        frac = min(max((f - rec.scene["rest_frames"]) / rec.scene["moving_frames"], 0.0), 1.0)
        trail.data.bevel_factor_end = frac
        trail.data.keyframe_insert("bevel_factor_end", frame=f + 1)
        trail.hide_render = frac <= 0.0
        trail.keyframe_insert("hide_render", frame=f + 1)
    for ad in (trail.data.animation_data, trail.animation_data):
        for fc in ad.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    # The alignment laser module at the head of the lane, aimed at the start.
    lx, ly = start[0] - 0.2, fr.xy(0, fr.top)[1] - 0.2
    b.box("Laser stand base", (lx - 1.4, ly + 0.9, 0.2), (0.8, 0.8, 0.4), m["magnet"], bevel=0.04)
    b.tube(
        "Laser stand arm",
        [(lx - 1.4, ly + 0.9, 0.4), (lx - 1.4, ly + 0.9, 2.6), (lx, ly + 0.4, 2.6)],
        0.05,
        m["chrome"],
    )
    head = b.root("Alignment laser", (lx, ly + 0.4, 2.45))
    b.cyl("Laser module body", (0, 0, 0), 0.13, 0.5, m["black"], head)
    b.cyl("Laser aperture", (0, 0, -0.26), 0.06, 0.03, m["laser"], head)
    aim = Vector((start[0], start[1], 0.0)) - Vector((lx, ly + 0.4, 2.45))
    head.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "concept": "bearing inspection plate, guide bars, red ball seats",
            # The prompt names a black ball and red seats; the laser arrow is light, not paint.
            "identity_entities": sorted(k for k in entity_objects if k != "arrow_shaft"),
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "ball_radius_world": round(r, 4),
            "ball_span_px_min": round(min(spans), 1),
            "sink_world": round(sink, 4),
            "seat_anchor_seen_key_frames": seat_seen,
            "key_frames": key,
            "bar_faces_world": [round(left_face, 4), round(right_face, 4)],
            "route_length_px": [length, round(total, 3)],
            "camera_location": [round(v, 4) for v in cam.location],
            "framing": framing,
            "props": placed,
            "lights": {"hdri_power": round(power, 3), "softbox_energy": round(energy, 1)},
            "method": "replay of the source route at its constant speed; capture seat",
        },
    )
