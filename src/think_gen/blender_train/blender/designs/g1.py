"""G-1 training design (new, no bench samples): a holonomic robot parks in a taped bay.

**Task.** One filled shape (circle, square, triangle or diamond, fixed sizes) holds for 16
frames, travels in a straight line at constant speed to a dashed outline of the same shape
(frames 16-47) and stays there; it never turns.

**Three candidate concepts** (plan 6.3, step 2):

1. *Putting practice corner* (the Appendix B seed, setting S04): a golf ball putted across
   short-pile turf to a cup. Rejected: a ball is round, so the source's square, triangle
   and diamond (7,469 of 10,000 clips) would lose their shape class, and "a dashed outline
   of the same shape" has no counterpart for a ball; a putted ball also cannot hold still
   and then start at full speed without a visible stroke.
2. *Toy car on a marked play-mat floor* (the other seed). Rejected: a car cannot translate
   sideways or diagonally without turning, but the source moves in every direction with a
   fixed orientation, and a car's footprint is a rectangle in every clip (shape class lost).
3. *Holonomic competition robot on a robotics practice field.* School robotics teams build
   omnidirectional robots on omni or mecanum wheels whose chassis come in these four
   outlines: a round three-omni-wheel base, a square four-mecanum base, a triangular
   "kiwi" base with omni wheels at the corners and an X-drive base (a square frame turned
   45 deg, omni wheels on the corners = a diamond). All of them translate in any direction
   without rotating, which is exactly the source motion; the robot is supported by its
   wheels on the foam field tiles, moved by its own motors and stops under its own control.
   Parking spots on a practice field are marked with tape, so the dashed outline is a
   dashed tape bay.

Chosen: 3. **Sibling distinction / separation check.** G-1 has no In-Domain sibling. Against
the Out-of-Domain cards (``cards.json``) that move an object to a marked target: O-27 (air
hockey with marked targets, ``air_hockey_targets``), O-46 (shaped cakes and marked
destinations), G-24 (tool shadow board, ``tools``), O-62 (cargo-hall drop, ``balls``), O-22
(gantry crane) and G-47 (cornfield tractor): none uses a robotics field, foam tiles, a
mobile robot or tape bays. The In-Domain robot designs (G-13/G-15/G-16/G-45/O-47 ``robots``
kit) are service robots on hospital, pool and warehouse floor grids; this is a holonomic
robot (exposed omni / mecanum wheels, lidar turret) on interlocking foam tiles behind a
polycarbonate field wall, with no grid.

**Scene.** A school robotics lab: a 6 x 6 field of grey interlocking foam tiles (jigsaw
seams) inside a low aluminium-framed polycarbonate perimeter wall; one holonomic mobile
robot (lacquered shell of the chassis outline in the record colour, black rubber bumper,
omni or mecanum wheels with light hubs and black rollers showing under the shell, lidar
turret, green status light strip, control panel, aluminium carrying handle); a dashed bay of
white gaffer tape around the target. Context outside the field (never between camera and
field): a pit workbench behind the far wall with a laptop, a battery charger with packs, a
red toolbox and a small-parts organiser; steel shelving with parts totes; a rolling stool.
One softbox centred over the field, pointing down; Standard view at ``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (1 unit = 10 cm, so the 140 px robot is 42 cm,
the competition size limit); canvas up = world +y (away from the camera). The chassis
outline (shell) is the record footprint exactly. The tape bay is that footprint offset outward by
``TAPE_OFFSET`` (centre line), so a parked robot sits inside a visible bay - the source's
3 px outline is hidden under the object on its last frames, which no camera could verify.
Dashes are cut per edge so that every corner is taped and a dash is centred on the front
edge (camera side); the bay's anchor is that front point. The robot replays the record
position frame by frame (no easing, no rotation); wheels spin by the distance rolled along
their own drive direction (mecanum: inverse kinematics of the four wheels).

Entities: ``object`` -> the robot (identity part: the shell lid); ``target`` ->
the tape bay (present from frame 0; it is the task statement, not an answer cue).
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-1"
VERSION = "g1-v2"
S = 0.03  # world units per source px (1 unit = 10 cm)
EXPOSURE_EV = -1.0
# Footprints, source px (copied from ``adapters/g1.py``; tests assert they agree).
CIRCLE_R, SQUARE_H, CORNER_R = 70.0, 70.0, 84.0
TILE = 6.096  # 24 inch foam tile
TILES = 6
WALL_H = 3.05  # 12 inch perimeter wall
SHELL_Z0, SHELL_Z1 = 0.30, 1.55  # robot shell: bottom (wheels show below it) and lid top
CENTRE_MAX = 432.0  # largest |centre - 512| in source px over all 10,000 clips
WHEEL_R, WHEEL_W = 0.40, 0.30
LIDAR_Y = {"circle": 0.45, "square": 0.5, "diamond": 0.45, "triangle": 0.55}
TAPE_W = 0.25  # 1 inch gaffer tape
TAPE_OFFSET = 0.42  # tape centre line outside the chassis outline
DASH, GAP = 1.05, 0.65
CAM_ELEV = 54.0
CAM_LENS = 50.0
FRAME_MARGIN = 0.035
PROMPT_RULES = [
    (
        "an object and a dashed target position (indicated by a dashed outline of the same shape)",
        "a drive-base robot on a robotics practice field and a dashed target position "
        "(indicated by a dashed tape outline of the same shape as the robot's chassis)",
    ),
    ("Move the object", "Move the robot"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def footprint(shape: str) -> list[tuple[float, float]]:
    """Chassis outline in world units about the robot centre, counter-clockwise from above.

    Empty for the circle. Same vertices as ``adapters.g1.footprint`` (canvas y flipped).
    """
    if shape == "square":
        h = SQUARE_H * S
        return [(-h, -h), (h, -h), (h, h), (-h, h)]
    if shape == "diamond":
        r = CORNER_R * S
        return [(0.0, -r), (r, 0.0), (0.0, r), (-r, 0.0)]
    if shape == "triangle":
        r = CORNER_R * S
        c = r * math.sqrt(3) / 2
        return [(-c, -r / 2), (c, -r / 2), (0.0, r)]
    return []


def offset_polygon(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Counter-clockwise convex polygon with every edge moved outward by ``d`` (mitred)."""
    n = len(pts)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        nx, ny = ey / ln, -ex / ln  # outward normal of a CCW polygon
        lines.append(((x0 + nx * d, y0 + ny * d), (ex, ey)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


def tape_dashes(shape: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Tape pieces (centre-line start and end, world units about the bay centre).

    Each polygon edge gets an odd number of equal dashes running corner to corner (taped
    corners, one dash centred on the edge); the circle gets dashes centred on the front
    point. Pieces of a circle are short straight strips, as tape is laid.
    """
    out = []
    if shape == "circle":
        r = CIRCLE_R * S + TAPE_OFFSET
        k = max(8, round(2 * math.pi * r / (DASH + GAP)))
        half = 0.5 * DASH / r
        for i in range(k):
            a = -math.pi / 2 + 2 * math.pi * i / k
            out.append(
                (
                    (r * math.cos(a - half), r * math.sin(a - half)),
                    (r * math.cos(a + half), r * math.sin(a + half)),
                )
            )
        return out
    poly = offset_polygon(footprint(shape), TAPE_OFFSET)
    for i, (x0, y0) in enumerate(poly):
        x1, y1 = poly[(i + 1) % len(poly)]
        length = math.hypot(x1 - x0, y1 - y0)
        k = max(1, round((length + GAP) / (DASH + GAP)))
        if k % 2 == 0:
            k += 1
        dash = (length - (k - 1) * GAP) / k
        for j in range(k):
            t0 = j * (dash + GAP) / length
            t1 = (j * (dash + GAP) + dash) / length
            out.append(
                (
                    (x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0),
                    (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1),
                )
            )
    return out


def tape_front_point(shape: str) -> tuple[float, float]:
    """The bay's point nearest the camera (on a dash), relative to the bay centre."""
    if shape == "circle":
        # Centre of the front tape piece (a straight chord of the bay circle).
        r = CIRCLE_R * S + TAPE_OFFSET
        return (0.0, -r * math.cos(0.5 * DASH / r))
    poly = offset_polygon(footprint(shape), TAPE_OFFSET)
    low = min(p[1] for p in poly)
    xs = [p[0] for p in poly if abs(p[1] - low) < 1e-6]
    return (sum(xs) / len(xs), low)


def wheel_layout(shape: str) -> list[dict]:
    """Wheels in robot coordinates: centre, outward axle direction (unit), drive type.

    ``kind`` "omni": the wheel rolls along the direction perpendicular to its axle.
    ``kind`` "mecanum": axle along +-x, rollers at +-45 deg (``hand`` +1: front-left and
    back-right, -1: front-right and back-left - the usual X roller pattern).
    """
    if shape == "square":
        out = []
        for sx, sy, hand in ((-1, 1, 1), (1, 1, -1), (-1, -1, -1), (1, -1, 1)):
            out.append(
                {
                    "c": (sx * 1.68, sy * 1.25),
                    "axle": (float(sx), 0.0),
                    "kind": "mecanum",
                    "hand": hand,
                }
            )
        return out
    if shape == "diamond":
        angles, dist = (0, 90, 180, 270), 1.45
    elif shape == "triangle":
        angles, dist = (90, 210, 330), 1.35
    else:
        angles, dist = (90, 210, 330), 1.68
    out = []
    for a in angles:
        u = (math.cos(math.radians(a)), math.sin(math.radians(a)))
        out.append({"c": (u[0] * dist, u[1] * dist), "axle": u, "kind": "omni"})
    return out


def wheel_spin(w: dict, dx: float, dy: float) -> float:
    """Wheel rotation about its outward axle (radians, right-handed) for a robot
    displacement (dx, dy) without rotation.

    Rolling without slip: the hub moves with ``v = -omega x r_contact``, so a wheel whose
    outward axle is ``a`` turns by ``-(t . v) / R`` with ``t = (-a_y, a_x)``. Mecanum
    wheels (inverse kinematics, x right, y forward) roll ``vy + vx`` (hand +1) or
    ``vy - vx`` (hand -1) along ``(0, 1)``.
    """
    ax, ay = w["axle"]
    if w["kind"] == "mecanum":
        roll = dy + (dx if w["hand"] > 0 else -dx)
        return -ax * roll / WHEEL_R
    return -(-ay * dx + ax * dy) / WHEEL_R


def _deck_extent(shape: str) -> float:
    return CIRCLE_R * S if shape == "circle" else max(math.hypot(*p) for p in footprint(shape))


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901, PLR0915 - Blender types
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_designs as b
    import stage as st
    import v2_assets as va
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g1")
    m = st.mats()
    obj = rec.entity("object")
    shape = obj.attrs["shape"]
    half_field = TILES * TILE / 2

    # ---------------------------------------------------------------- room
    concrete = b.pbr("Concrete033", (132, 130, 124), 0.5)
    b.box("Lab floor", (0, 0, -0.25), (140, 140, 0.3), concrete, bevel=0)
    wall_y = half_field + 6.2
    plaster = b.mat("Painted block wall", (196, 200, 194), 0.85, noise=0.2)
    b.box("Lab back wall", (0, wall_y + 0.15, 12), (140, 0.3, 26), plaster, bevel=0)
    b.box("Lab skirting", (0, wall_y - 0.05, 0.3), (140, 0.1, 0.6), m["black_ptd"], bevel=0)

    # ---------------------------------------------------------------- field
    foam = va.surface("EVA foam tile grey", (112, 114, 116), 0.92, 120, 0.06)
    seam = b.mat("Tile seam", (34, 35, 37), 0.9)
    for i in range(TILES):
        for j in range(TILES):
            cx = -half_field + (i + 0.5) * TILE
            cy = -half_field + (j + 0.5) * TILE
            b.box(
                "Foam field tile",
                (cx, cy, -0.075),
                (TILE - 0.03, TILE - 0.03, 0.15),
                foam,
                bevel=0.01,
            )
    teeth = 10
    for k in range(1, TILES):
        c = -half_field + k * TILE
        for axis in (0, 1):
            pts = []
            for t in range(teeth * 2 * TILES + 1):
                u = -half_field + t * (TILES * TILE) / (teeth * 2 * TILES)
                off = 0.12 if (t // 2) % 2 else -0.12
                pts.append((c + off, u, 0.002) if axis == 0 else (u, c + off, 0.002))
            b.tube("Interlock seam", pts, 0.018, seam)
    alu = b.mat("Anodised aluminium", (176, 180, 184), 0.32, 0.85)
    poly = b.mat("Polycarbonate panel", (232, 238, 240), 0.06, transmission=0.92)
    for side in range(4):
        along_x = side < 2
        c = (-1 if side in (0, 2) else 1) * (half_field + 0.15)
        for k in range(TILES):
            mid = -half_field + (k + 0.5) * TILE
            loc = (mid, c, WALL_H / 2 + 0.2) if along_x else (c, mid, WALL_H / 2 + 0.2)
            size = (TILE - 0.1, 0.06, WALL_H - 0.4) if along_x else (0.06, TILE - 0.1, WALL_H - 0.4)
            b.box("Field wall panel", loc, size, poly, bevel=0)
        for k in range(TILES + 1):
            u = -half_field + k * TILE
            loc = (u, c, WALL_H / 2) if along_x else (c, u, WALL_H / 2)
            b.box("Field wall post", loc, (0.25, 0.25, WALL_H), alu, bevel=0.02)
        for z, h in ((WALL_H, 0.2), (0.12, 0.24)):
            loc = (0, c, z) if along_x else (c, 0, z)
            size = (2 * half_field + 0.3, 0.3, h) if along_x else (0.3, 2 * half_field + 0.3, h)
            b.box("Field wall rail", loc, size, alu, bevel=0.02)

    # ---------------------------------------------------------------- tape bay (marker)
    tx, ty = xy(rec.entity("target").track[0]["x"], rec.entity("target").track[0]["y"])
    tape_mat = b.mat("White gaffer tape", (232, 230, 222), 0.75)
    bay = b.root("Taped parking bay", (tx, ty, 0.0))
    for (x0, y0), (x1, y1) in tape_dashes(shape):
        ln = math.hypot(x1 - x0, y1 - y0)
        piece = b.box(
            "Gaffer tape piece",
            ((x0 + x1) / 2, (y0 + y1) / 2, 0.004),
            (ln, TAPE_W, 0.008),
            tape_mat,
            bay,
            bevel=0,
        )
        piece.rotation_euler.z = math.atan2(y1 - y0, x1 - x0)

    # ---------------------------------------------------------------- robot
    # A holonomic mobile robot: a lacquered shell of the chassis outline (identity colour),
    # a black rubber bumper round its foot, omni / mecanum wheels in wheel wells (their lower
    # part shows under the shell), a lidar turret, a status light strip, a control panel
    # and a carrying handle on the lid.
    paint = b.mat(f"Robot shell paint {tuple(obj.color)}", tuple(obj.color), 0.6)
    dark = b.mat("Black anodised", (34, 35, 37), 0.45, 0.5)
    hub_white = b.mat("Wheel hub light grey", (196, 198, 200), 0.45)
    rubber = b.mat("Bumper rubber", (28, 28, 30), 0.8)
    robot = b.root("Holonomic mobile robot")
    pts = footprint(shape)

    def slab(name, d, z0, z1, mat):  # noqa: ANN001, ANN202
        if shape == "circle":
            return b.cyl(
                name, (0, 0, (z0 + z1) / 2), CIRCLE_R * S + d, z1 - z0, mat, robot, vertices=96
            )
        return K.prism(name, list(reversed(offset_polygon(pts, d))), z0, z1, mat, robot)

    slab("Robot shell", -0.02, SHELL_Z0, SHELL_Z1 - 0.06, paint)
    deck = slab("Robot shell lid", -0.06, SHELL_Z1 - 0.06, SHELL_Z1, paint)
    slab("Robot shell lid seam", -0.01, SHELL_Z1 - 0.075, SHELL_Z1 - 0.055, dark)
    slab("Robot bumper", 0.0, SHELL_Z0 - 0.02, SHELL_Z0 + 0.2, rubber)
    top = SHELL_Z1
    wheels = []
    for w in wheel_layout(shape):
        (cx, cy), (ax, ay) = w["c"], w["axle"]
        pivot = b.root("Wheel pivot", (cx, cy, WHEEL_R), robot)
        pivot.rotation_euler = (0.0, 0.0, math.atan2(ay, ax))
        spin = b.root("Wheel hub", (0, 0, 0), pivot)
        b.cyl(
            "Wheel hub plate",
            (0, 0, 0),
            WHEEL_R * 0.7,
            WHEEL_W * 0.7,
            hub_white,
            spin,
            axis="X",
            vertices=24,
        )
        b.cyl(
            "Wheel bore", (0, 0, 0), 0.07, WHEEL_W * 0.75, m["steel"], spin, axis="X", vertices=12
        )
        mec = w["kind"] == "mecanum"
        rows = (0.0,) if mec else (-0.08, 0.08)
        for r_i, xo in enumerate(rows):
            n_roll = 9 if mec else 8
            for k in range(n_roll):
                phi = 2 * math.pi * (k + 0.5 * r_i) / n_roll
                roller = b.cyl(
                    "Wheel roller",
                    (xo, WHEEL_R * 0.8 * math.cos(phi), WHEEL_R * 0.8 * math.sin(phi)),
                    0.085,
                    0.3 if mec else 0.19,
                    rubber,
                    spin,
                    vertices=12,
                )
                roller.rotation_mode = "YXZ"
                beta = math.radians(45 * w.get("hand", 0)) if mec else 0.0
                roller.rotation_euler = (phi, beta, 0.0)
        wheels.append((w, spin))
    # Lid fittings, all inside the outline and clear of its front edge (the camera side).
    ly = LIDAR_Y[shape]
    lidar_glass = b.mat("Lidar window", (20, 24, 30), 0.15, 0.2)
    b.cyl("Lidar base", (0, ly, top + 0.06), 0.36, 0.12, dark, robot, vertices=32)
    b.cyl("Lidar window", (0, ly, top + 0.2), 0.3, 0.16, lidar_glass, robot, vertices=32)
    b.cyl("Lidar cap", (0, ly, top + 0.31), 0.32, 0.06, dark, robot, vertices=32)
    b.box(
        "Status light strip",
        (0, ly - 0.75, top + 0.02),
        (0.9, 0.12, 0.04),
        b.mat("Status light green", (70, 220, 110), 0.3, emission=2.5),
        robot,
        bevel=0.01,
    )
    b.box(
        "Control panel",
        (0.0, ly - 1.25, top + 0.03),
        (0.75, 0.36, 0.06),
        b.mat("Panel glass", (26, 30, 36), 0.2),
        robot,
        bevel=0.02,
    )
    b.tube(
        "Carrying handle",
        [
            (-0.45, ly + 0.55, top),
            (-0.45, ly + 0.55, top + 0.32),
            (0.45, ly + 0.55, top + 0.32),
            (0.45, ly + 0.55, top),
        ],
        0.05,
        alu,
        robot,
    )

    # Motion: record position frame by frame; wheels roll with the displacement.
    track = obj.track
    angles = [0.0] * len(wheels)
    for f in range(rec.frames):
        x, y = xy(track[f]["x"], track[f]["y"])
        if f:
            px, py = xy(track[f - 1]["x"], track[f - 1]["y"])
            for i, (w, _) in enumerate(wheels):
                angles[i] += wheel_spin(w, x - px, y - py)
        robot.location = (x, y, 0.0)
        robot.keyframe_insert("location", frame=f + 1)
        for i, (_, spin) in enumerate(wheels):
            spin.rotation_euler.x = angles[i]
            spin.keyframe_insert("rotation_euler", frame=f + 1)

    # ---------------------------------------------------------------- context (outside field)
    # A pit bench right behind the far field wall, low enough to show above it in the
    # oblique view; shelving against the back wall; nothing on the field or in front of it.
    bench_y, bench_z = half_field + 3.0, 7.4
    b.box("Pit bench top", (-4.0, bench_y, bench_z), (24.0, 3.2, 0.35), m["maple"], bevel=0.03)
    for x in (-15.5, 7.5):
        for y in (bench_y - 1.3, bench_y + 1.3):
            b.box(
                "Pit bench leg",
                (x, y, bench_z / 2),
                (0.35, 0.35, bench_z),
                m["black_ptd"],
                bevel=0.02,
            )
    zt = bench_z + 0.18
    lap = b.root("Driver station laptop", (-12.0 + rng.uniform(-0.6, 0.6), bench_y - 0.2, zt))
    shell = b.mat("Laptop shell", (60, 62, 66), 0.4, 0.4)
    b.box("Laptop base", (0, 0, 0.08), (3.2, 2.2, 0.16), shell, lap, bevel=0.04)
    b.box("Laptop keyboard", (0, -0.2, 0.17), (2.7, 1.1, 0.02), m["black"], lap, bevel=0)
    lid = b.root("Laptop lid hinge", (0, 1.1, 0.16), lap)
    lid.rotation_euler.x = math.radians(-14)
    b.box("Laptop lid", (0, 0, 1.05), (3.2, 0.1, 2.1), shell, lid, bevel=0.04)
    b.box(
        "Laptop display",
        (0, -0.06, 1.05),
        (2.9, 0.02, 1.8),
        b.mat("Dark display", (22, 30, 40), 0.2),
        lid,
        bevel=0,
    )
    chg = b.root("Battery charger", (-6.5, bench_y - 0.3, zt))
    b.box("Charger case", (0, 0, 0.35), (2.0, 1.4, 0.7), m["black_ptd"], chg, bevel=0.06)
    wrap = b.mat("Battery wrap", (24, 26, 28), 0.55)
    for k in range(2):
        b.cyl(
            "Charger lamp",
            (-0.5 + k, -0.71, 0.5),
            0.06,
            0.04,
            b.mat("Charger lamp amber", (250, 170, 40), 0.3, emission=3.0),
            chg,
            axis="Y",
            vertices=10,
        )
        b.box("Charging pack", (1.8 + 0.6 * k, 0.1, 0.15), (0.45, 0.95, 0.3), wrap, chg, bevel=0.05)
        b.tube(
            "Charge lead",
            [(-0.3 + 0.6 * k, 0.7, 0.4), (0.6 + 0.6 * k, 0.9, 0.5), (1.8 + 0.6 * k, 0.6, 0.3)],
            0.03,
            m["black"],
            chg,
        )
    tb = b.root("Red toolbox", (0.5 + rng.uniform(-0.5, 0.5), bench_y, zt))
    b.box(
        "Toolbox body",
        (0, 0, 0.6),
        (3.4, 1.5, 1.2),
        b.mat("Toolbox red", (170, 34, 30), 0.4, 0.3),
        tb,
        bevel=0.05,
    )
    b.box("Toolbox lid seam", (0, 0, 1.0), (3.45, 1.55, 0.06), m["black_ptd"], tb, bevel=0)
    b.tube(
        "Toolbox handle",
        [(-0.8, 0, 1.2), (-0.8, 0, 1.55), (0.8, 0, 1.55), (0.8, 0, 1.2)],
        0.06,
        m["black"],
        tb,
    )
    for k in range(2):
        b.box(
            "Toolbox latch",
            (-1.0 + 2.0 * k, -0.77, 0.95),
            (0.3, 0.04, 0.2),
            m["steel"],
            tb,
            bevel=0,
        )
    org = b.root("Small-parts organiser", (5.5, bench_y + 0.2, zt))
    b.box(
        "Organiser frame",
        (0, 0, 0.9),
        (3.0, 1.6, 1.8),
        b.mat("Organiser blue", (52, 92, 150), 0.5),
        org,
        bevel=0.04,
    )
    for r in range(3):
        for c in range(3):
            b.box(
                "Organiser drawer",
                (-0.95 + 0.95 * c, -0.81, 0.35 + 0.55 * r),
                (0.85, 0.04, 0.45),
                b.mat("Drawer clear", (210, 214, 210), 0.3),
                org,
                bevel=0.01,
            )
    b.cyl(
        "Spare omni wheel",
        (-2.6, bench_y + 0.6, zt + 0.5),
        0.5,
        0.36,
        b.mat("Wheel hub light grey", (196, 198, 200), 0.45),
        axis="X",
        vertices=24,
    )
    shelf_x = 14.5
    b.box(
        "Steel shelving upright",
        (shelf_x - 3.0, wall_y - 1.0, 9.0),
        (0.15, 1.8, 18.0),
        m["steel"],
        bevel=0,
    )
    b.box(
        "Steel shelving upright",
        (shelf_x + 3.0, wall_y - 1.0, 9.0),
        (0.15, 1.8, 18.0),
        m["steel"],
        bevel=0,
    )
    for z in (1.0, 5.0, 9.0):
        b.box("Steel shelf", (shelf_x, wall_y - 1.0, z), (6.2, 1.9, 0.12), m["steel"], bevel=0)
        for k in range(3):
            b.box(
                "Parts tote",
                (shelf_x - 2.0 + 2.0 * k, wall_y - 1.0, z + 0.8),
                (1.8, 1.6, 1.5),
                b.mat("Parts tote grey", (96, 104, 112), 0.55),
                bevel=0.05,
            )
    stool = b.root("Rolling stool", (-19.5, half_field + 4.5, 0))
    b.cyl("Stool seat", (0, 0, 5.2), 1.3, 0.4, m["black"], stool, vertices=32)
    b.cyl("Stool column", (0, 0, 2.7), 0.15, 4.8, m["steel"], stool, vertices=16)

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Lab environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.44, 0.46, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    b.area(
        "Overhead softbox",
        (0, 0, 32.0),
        22000 * (1 + rng.uniform(-0.06, 0.06)),
        30.0,
        (0, 0, 0),
        (1, 0.98, 0.95),
    )
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # Camera: oblique from the front, fitted to every place a robot or bay can occupy.
    target = Vector((0.0, 0.0, 0.0))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 60), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 1000
    ext = CENTRE_MAX * S + _deck_extent(shape) + TAPE_OFFSET + TAPE_W
    top_z = SHELL_Z1 + 0.45
    pts = [Vector((x, y, z)) for x in (-ext, ext) for y in (-ext, ext) for z in (0.0, top_z)]
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if not (
                FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN
                and FRAME_MARGIN <= v.y <= 1 - FRAME_MARGIN
                and v.z > 0
            ):
                return False
        return True

    lo, hi = 10.0, 400.0
    assert fits(hi), "field does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    def robot_anchor(f: int) -> tuple[float, float, float]:
        x, y = xy(track[f]["x"], track[f]["y"])
        return (x, y, top)  # deck centre (under the electronics, inside the robot's mask)

    fx, fy = tape_front_point(shape)
    tape_pt = (tx + fx, ty + fy, 0.008)
    return Built(
        camera=cam,
        entity_objects={"object": [robot], "target": [bay]},
        anchors={"object": robot_anchor, "target": lambda f: tape_pt},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"object": [deck]},
        audit={
            "identity_entities": ["object"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "shape": shape,
            "drive": wheel_layout(shape)[0]["kind"],
            "flags": list(rec.flags),
        },
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
    )
