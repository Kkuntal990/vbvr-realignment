"""G-34 training design (new, no bench samples): machine parts into a factory tote by a SCARA.

**Task.** 2-5 coloured parts lie on the left; put them into the container on the right one
at a time in the colour order the prompt gives (``adapters/g34.py``: layout, slots, source
timing and the natural cycle timing).

**Owner direction (2026-10-19):** "a factory or a workshop with enough background details
... the objects can be the usual factory objects", e.g. a factory tote filled with factory
parts.

**Three candidate concepts** (plan 6.3, step 2):

1. *A robot kitting cell: a SCARA robot on a steel workbench moves powder-coated machine
   parts from a rubber staging mat into a grey plastic tote.* Each source outline becomes a
   real part of that outline (circle - bolted flange, square - square mounting plate,
   triangle - three-bolt gusset plate, diamond - two-bolt rhombic flange bearing, pentagon -
   pentagon nut, hexagon - hex nut, star - star clamping knob). A part is lifted by the
   robot's electromagnet, carried over the tote rim and set down in its slot; at the
   source's pace (one placement every 5-10 frames) only a high-speed SCARA is credible, and
   it is the standard machine for exactly this pick-and-place. CHOSEN.
2. *Parts sliding along the bench into the tote by themselves (arranged demonstration).*
   Rejected: a part cannot climb the tote wall, and unsupported flight is not allowed.
3. *An overhead gantry crane lowering parts into a crate.* Rejected: an overhead gantry
   is the mechanism of the Out-of-Domain O-22 design (``consistent_crane``), and a crane
   hook cannot pick five small parts in two seconds.

**Separation check** against the 50 Out-of-Domain cards: G-135 and G-160 (``cartons`` on a
``warehouse_floor``: parcel boxes and racks), O-22 (container yard, gantry crane), O-46 and
O-59 (cakes, pastries), O-30's archival cartons (In-Domain, also distinct). No Out-of-Domain
card uses machine parts, a plastic tote, a SCARA or a factory workcell.

**Scene.** A robot kitting cell: steel workbench (grey frame, steel top), a dark rubber
staging mat under the parts, a light-grey stacking tote (ribbed walls, handle slots, label
holder) at the source container's place, the SCARA on a pedestal at the back-left of the
bench. Context outside the task envelope: the robot's teach pendant, a digital caliper, a
clipboard with a work order, an open bin of hex bolts, an emergency-stop station. Behind the
bench: a yellow safety fence with wire-mesh panels and hazard-taped floor, a machining
centre and a pallet rack with parts bins. One softbox centred over the bench, Standard view
at ``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (0.8 mm, 1 unit = 10 cm); canvas x centred on
the work area, canvas y up = away from the camera. Parts are ``PART_SCALE`` of the source
size so the 5-object slots (76 px pitch, under the 81 px object size) leave a gap between
neighbours. Colour names select one matte powder-coat paint each (``PAINT``), the colour
the prompt names.

**Motion.** The natural record's cycle (``adapters.g34.natural_windows``): the robot reaches
the next part, lowers onto it, lifts it to a travel height above the tote rim, carries it,
lowers it into its slot on the source's arrival frame and goes for the next part. At frame
0 the robot stands at its home pose over the open bench between mat and tote (no part
singled out); it returns there after the last placement.

Entities: ``part_<colour>`` -> the part (all of its pieces); identity parts are the painted
pieces. Anchors: a point on each part's top face on the camera side of the magnet, from the
record track mapped through ``S`` (not read back from Blender).
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-34"
VERSION = "g34-v4"
S = 0.008  # world units per source px
XC = 465.0  # canvas x of the work-area centre (world x = 0)
PART_SCALE = 0.92
EXPOSURE_EV = -1.0
PAINT_SPECULAR = 0.15
PAINT = {
    "red": (196, 30, 32),
    "orange": (228, 110, 18),
    "yellow": (226, 190, 28),
    "green": (42, 148, 62),
    "blue": (30, 70, 186),
    "purple": (116, 48, 156),
    "pink": (234, 122, 164),
    "cyan": (34, 168, 194),
    "brown": (110, 66, 38),
}
MAT_Z = 0.024  # staging mat top
TOTE_FLOOR = 0.06  # tote inner floor top
TOTE_H, TOTE_WALL = 1.0, 0.045
TRAVEL_Z = 1.65  # magnet face height while carrying (rim 1.0 + tallest part 0.3 + clearance)
LIFT_SHARE = 0.2  # share of a move spent lifting (and lowering)
# SCARA: base axis, link lengths, link heights (world units).
BASE_XY = (-1.6, 2.9)
L1, L2 = 2.6, 2.4
Z_LINK1 = 3.2
HOME = (0.1, -0.8, TRAVEL_Z)
CAM_ELEV = 50.0
CAM_LENS = 40.0
FRAME_MARGIN = 0.07
MAGNET_R = 0.14
PROMPT_RULES = [
    (
        "The scene shows objects on the left side and a container on the right side.",
        "The scene shows colored machine parts on the left side of a factory workbench and a "
        "parts tote on the right side, with a robot arm at the back of the bench.",
    ),
    ("Place the objects into the container", "Place the parts into the tote"),
    ("Each object must be placed individually", "Each part must be placed individually"),
    ("all objects must end up inside the container", "all parts must end up inside the tote"),
]
THICK = {  # body thickness per outline (world units)
    "circle": 0.1,
    "square": 0.1,
    "triangle": 0.1,
    "diamond": 0.1,
    "pentagon": 0.26,
    "hexagon": 0.28,
    "star": 0.2,
}


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world xy."""
    return (x - XC) * S, (512.0 - y) * S


def part_radius(e) -> float:  # noqa: ANN001
    """World half-extent of a part (source size x PART_SCALE)."""
    return e.attrs["size"] / 2 * S * PART_SCALE


def outline_world(e) -> list[tuple[float, float]]:  # noqa: ANN001
    """The part's outline in world xy about its centre, counter-clockwise."""
    k = S * PART_SCALE
    g = e.geom
    if g.type == "circle":
        r = g.params["r"] * k
        pts = [
            (r * math.cos(t * math.tau / 48), r * math.sin(t * math.tau / 48)) for t in range(48)
        ]
    elif g.type == "rect":
        w, h = g.params["w"] * k / 2, g.params["h"] * k / 2
        pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
    else:
        pts = [(px * k, -py * k) for px, py in g.params["points"]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def anchor_offset(e) -> tuple[float, float]:  # noqa: ANN001
    """Top-face point on the camera side of the magnet (inside every outline)."""
    r = part_radius(e)
    if e.attrs["shape"] == "star":
        a = math.radians(288)  # along a lower point of the star
        return 0.6 * r * math.cos(a), 0.6 * r * math.sin(a)
    return 0.0, -0.62 * r


def scara_ik(x: float, y: float) -> tuple[float, float, tuple[float, float]]:
    """(link-1 angle, link-2 absolute angle, elbow xy) for a tool at (x, y); one hand only."""
    bx, by = BASE_XY
    dx, dy = x - bx, y - by
    r = math.hypot(dx, dy)
    if not abs(L1 - L2) + 1e-3 < r < L1 + L2 - 1e-3:
        raise ValueError(f"SCARA cannot reach ({x:.3f}, {y:.3f}): r = {r:.3f}")
    phi = math.atan2(dy, dx)
    alpha = math.acos(max(-1.0, min(1.0, (r * r + L1 * L1 - L2 * L2) / (2 * r * L1))))
    t1 = phi - alpha
    ex, ey = bx + L1 * math.cos(t1), by + L1 * math.sin(t1)
    return t1, math.atan2(y - ey, x - ex), (ex, ey)


def lift(u: float) -> float:
    """0 at the ends of a move, 1 over its middle (straight lift, carry, straight lower)."""
    return max(0.0, min(1.0, min(u, 1.0 - u) / LIFT_SHARE))


def plan(rec: TaskRecord) -> tuple[dict, list]:
    """Per-frame part poses ``{id: [(x, y, z)]}`` and tool poses ``[(x, y, z)]``.

    ``z`` of a part is its base height; the tool z is the magnet face height.
    """
    parts = sorted((e for e in rec.entities if e.role == "task"), key=lambda e: e.attrs["rank"])
    frames = rec.frames
    poses: dict[str, list] = {}
    for e in parts:
        out = []
        d0, d1 = e.attrs["depart"], e.attrs["arrive"]
        th = THICK[e.attrs["shape"]]
        for f in range(frames):
            s = e.track[f]
            u = min(max((f - d0) / (d1 - d0), 0.0), 1.0)
            x, y = xy(s["x"], s["y"])
            h = lift(u)
            top = TRAVEL_Z * h + ((MAT_Z + th) * (1 - u) + (TOTE_FLOOR + th) * u) * (1 - h)
            out.append((x, y, top - th))
        poses[e.id] = out
    tool: list = [None] * frames

    def top_of(e, f: int) -> float:  # noqa: ANN001
        return poses[e.id][f][2] + THICK[e.attrs["shape"]]

    prev = (HOME, 0)  # (tool xyz, frame)
    for e in parts:
        d0, d1 = e.attrs["depart"], e.attrs["arrive"]
        start = (poses[e.id][d0][0], poses[e.id][d0][1], top_of(e, d0))
        (px, py, pz), f0 = prev
        for f in range(f0, d0 + 1):
            u = 1.0 if d0 == f0 else (f - f0) / (d0 - f0)
            h = lift(u)
            x, y = px + (start[0] - px) * u, py + (start[1] - py) * u
            z0 = pz + (start[2] - pz) * u
            tool[f] = (x, y, TRAVEL_Z * h + z0 * (1 - h))
        for f in range(d0, d1 + 1):
            x, y, _ = poses[e.id][f]
            tool[f] = (x, y, top_of(e, f))
        end = poses[e.id][d1]
        prev = ((end[0], end[1], top_of(e, d1)), d1)
    (px, py, pz), f0 = prev
    back = min(6, frames - 1 - f0)
    for f in range(f0, frames):
        u = 1.0 if back <= 0 else min((f - f0) / back, 1.0)
        h = lift(u) if u < 0.5 else 1.0
        x, y = px + (HOME[0] - px) * u, py + (HOME[1] - py) * u
        z0 = pz + (HOME[2] - pz) * u
        tool[f] = (x, y, TRAVEL_Z * h + z0 * (1 - h))
    return poses, tool


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901, PLR0915 - Blender types
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g34")
    scene = bpy.context.scene
    m = st.mats()
    parts = sorted((e for e in rec.entities if e.role == "task"), key=lambda e: e.attrs["rank"])
    poses, tool = plan(rec)
    for f, (x, y, _) in enumerate(tool):
        scara_ik(x, y)  # raises (refuses the clip) if any pose is out of reach
    cont = rec.scene["container"]
    tx, ty = xy(*cont["position"])
    tw = cont["size"] * S

    # ------------------------------------------------------------------ shop and bench
    floor = b.pbr("Concrete033", (128, 126, 120), 0.4)
    b.box("Shop floor", (0, 0, -7.6), (90, 90, 0.2), floor, bevel=0)
    frame_paint = b.mat("Bench frame blue grey", (64, 76, 92), 0.45, 0.3)
    steel_top = b.mat("Bench steel top", (150, 154, 156), 0.42, 0.55, noise=0.08)
    bx0, bx1, by0, by1 = -5.0, 5.0, -2.6, 3.8
    b.box(
        "Workbench steel top",
        ((bx0 + bx1) / 2, (by0 + by1) / 2, -0.12),
        (bx1 - bx0, by1 - by0, 0.24),
        steel_top,
        bevel=0.02,
    )
    for x in (bx0 + 0.3, bx1 - 0.3):
        for y in (by0 + 0.3, by1 - 0.3):
            b.box("Bench leg", (x, y, -3.9), (0.35, 0.35, 7.3), frame_paint, bevel=0.02)
    b.box(
        "Bench lower shelf", (0, (by0 + by1) / 2, -6.2), (9.6, 5.8, 0.12), frame_paint, bevel=0.01
    )
    mat_rubber = b.pbr("Rubber004", (44, 48, 50), 1.5)
    b.box("Staging mat", (-2.0, 0.0, MAT_Z / 2), (3.6, 2.9, MAT_Z), mat_rubber, bevel=0.006)
    # Floor: hazard tape along the fence line.
    tape_y, tape_b = b.mat("Hazard tape yellow", (226, 186, 30), 0.6), m["black_ptd"]
    for odd, mat in ((1, tape_y), (0, tape_b)):
        stripes = [
            ((k * 0.6, 6.6, -7.49), (0.3, 0.5, 0.01)) for k in range(-30, 31) if k % 2 == odd
        ]
        boxes_mesh("Hazard tape stripes", stripes, mat, b)

    # ------------------------------------------------------------------ tote
    plastic = b.mat("Tote polypropylene grey", (186, 190, 188), 0.55, noise=0.05)
    tote = b.root("Parts tote")
    tote.location = (tx, ty, 0.0)
    h, t = TOTE_H, TOTE_WALL
    b.box("Tote floor", (0, 0, TOTE_FLOOR / 2), (tw, tw, TOTE_FLOOR), plastic, tote, bevel=0.01)
    for sy in (-1, 1):
        b.box(
            "Tote wall", (0, sy * (tw / 2 - t / 2), h / 2), (tw, t, h), plastic, tote, bevel=0.008
        )
        b.box(
            "Tote rim",
            (0, sy * (tw / 2 + 0.01), h - 0.04),
            (tw + 0.1, 0.07, 0.08),
            plastic,
            tote,
            bevel=0.01,
        )
        for k in range(5):  # outer ribs
            b.box(
                "Tote rib",
                ((k - 2) * tw / 5, sy * (tw / 2 + 0.015), h * 0.45),
                (0.04, 0.03, h * 0.8),
                plastic,
                tote,
                bevel=0.005,
            )
    for sx in (-1, 1):
        b.box(
            "Tote end wall",
            (sx * (tw / 2 - t / 2), 0, h / 2),
            (t, tw, h),
            plastic,
            tote,
            bevel=0.008,
        )
        b.box(
            "Tote rim",
            (sx * (tw / 2 + 0.01), 0, h - 0.04),
            (0.07, tw + 0.1, 0.08),
            plastic,
            tote,
            bevel=0.01,
        )
        b.box(
            "Tote handle slot",
            (sx * (tw / 2 + 0.003), 0, h * 0.76),
            (0.02, tw * 0.36, 0.13),
            b.mat("Handle slot shadow", (26, 27, 28), 0.9),
            tote,
            bevel=0.01,
        )
    b.box(
        "Label holder",
        (0, -tw / 2 - 0.02, h * 0.55),
        (tw * 0.42, 0.025, 0.28),
        b.mat("Label holder", (160, 164, 162), 0.4),
        tote,
        bevel=0.01,
    )
    b.box(
        "Blank label card",
        (0, -tw / 2 - 0.034, h * 0.55),
        (tw * 0.36, 0.004, 0.2),
        m["paperwhite"],
        tote,
        bevel=0,
    )

    # ------------------------------------------------------------------ parts
    entity_objects, identity_objects, anchors = {}, {}, {}
    dark = b.mat("Bore shadow", (18, 18, 19), 0.7)
    zinc = b.mat("Zinc-plated steel", (176, 180, 182), 0.3, 0.85)
    for e in parts:
        paint = b.mat(f"Powder coat {e.attrs['color_name']}", PAINT[e.attrs["color_name"]], 0.55)
        bsdf = paint.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Specular IOR Level"].default_value = PAINT_SPECULAR
        root, painted = make_part(e, paint, dark, zinc, b, K)
        entity_objects[e.id] = [root]
        identity_objects[e.id] = painted
        for f, (x, y, z) in enumerate(poses[e.id]):
            root.location = (x, y, z)
            root.keyframe_insert("location", frame=f + 1)
        ox, oy = anchor_offset(e)
        top = THICK[e.attrs["shape"]]

        def anchor(f: int, e=e, ox=ox, oy=oy, top=top) -> tuple[float, float, float]:
            x, y, z = poses[e.id][f]
            return (x + ox, y + oy, z + top + 0.004)

        anchors[e.id] = anchor

    # ------------------------------------------------------------------ SCARA robot
    white = b.mat("Robot cover white", (222, 224, 222), 0.4)
    black = b.mat("Robot joint black", (34, 36, 38), 0.45)
    accent = b.mat("Robot accent blue", (36, 88, 164), 0.4)
    bxr, byr = BASE_XY
    b.box("Robot pedestal plate", (bxr, byr, 0.04), (1.5, 1.5, 0.08), m["steel"], bevel=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("Pedestal bolt", (bxr + sx * 0.6, byr + sy * 0.6, 0.1), 0.05, 0.05, m["steel"])
    b.box("Robot base housing", (bxr, byr + 0.15, 0.62), (1.1, 1.4, 1.1), white, bevel=0.08)
    b.box("Base connector panel", (bxr, byr + 0.86, 0.6), (0.7, 0.02, 0.6), black, bevel=0.01)
    b.cyl("Robot column", (bxr, byr, (1.17 + Z_LINK1) / 2), 0.42, Z_LINK1 - 1.17, white)
    b.cyl("Column accent ring", (bxr, byr, Z_LINK1 - 0.4), 0.43, 0.1, accent)
    link1 = b.root("SCARA link 1")
    link1.location = (bxr, byr, Z_LINK1)
    b.cyl("Shoulder joint", (0, 0, 0.22), 0.48, 0.44, black, link1)
    b.box("Link 1 arm", (L1 / 2, 0, 0.22), (L1, 0.7, 0.4), white, link1, bevel=0.06)
    b.cyl("Elbow housing", (L1, 0, 0.22), 0.4, 0.42, white, link1)
    link2 = b.root("SCARA link 2")
    b.cyl("Elbow joint", (0, 0, 0.62), 0.36, 0.42, black, link2)
    b.box("Link 2 arm", (L2 / 2, 0, 0.62), (L2, 0.6, 0.36), white, link2, bevel=0.05)
    b.box("Link 2 stripe", (L2 / 2, 0, 0.805), (L2 * 0.6, 0.12, 0.01), accent, link2, bevel=0)
    b.box("Quill housing", (L2, 0, 0.62), (0.75, 0.7, 0.62), white, link2, bevel=0.06)
    quill = b.root("SCARA quill")
    b.cyl("Ball-screw spline shaft", (0, 0, 2.1), 0.075, 4.0, m["chrome"], quill)
    b.cyl("Tool flange", (0, 0, 0.27), 0.17, 0.05, m["steel"], quill)
    b.cyl("Electromagnet body", (0, 0, 0.13), MAGNET_R, 0.22, black, quill)
    b.cyl("Magnet face", (0, 0, 0.012), MAGNET_R * 0.92, 0.024, m["steel"], quill)
    b.box("Magnet cable gland", (0.15, 0, 0.2), (0.08, 0.08, 0.08), black, quill, bevel=0.01)
    duct = b.mat("Cable duct black", (24, 24, 26), 0.6)
    for f, (x, y, z) in enumerate(tool):
        t1, t2, (ex, ey) = scara_ik(x, y)
        link1.rotation_euler = (0, 0, t1)
        link1.keyframe_insert("rotation_euler", frame=f + 1)
        link2.location = (ex, ey, Z_LINK1)
        link2.rotation_euler = (0, 0, t2)
        link2.keyframe_insert("location", frame=f + 1)
        link2.keyframe_insert("rotation_euler", frame=f + 1)
        quill.location = (x, y, z)
        quill.keyframe_insert("location", frame=f + 1)
    b.tube(
        "Robot cable duct",
        [
            (bxr + 0.2, byr + 0.7, 1.2),
            (bxr + 0.3, byr + 1.2, 2.6),
            (bxr + 0.15, byr + 0.9, Z_LINK1 + 0.9),
            (bxr, byr + 0.15, Z_LINK1 + 0.47),
        ],
        0.09,
        duct,
    )

    # ------------------------------------------------------------------ context props
    pend = b.root("Teach pendant")
    pend.location = (0.55 + rng.uniform(-0.1, 0.1), 2.3 + rng.uniform(-0.05, 0.05), 0.0)
    pend.rotation_euler.z = math.radians(rng.uniform(14, 26))
    b.box(
        "Pendant body",
        (0, 0, 0.09),
        (1.0, 1.5, 0.18),
        b.mat("Pendant grey", (70, 74, 78), 0.5),
        pend,
        bevel=0.06,
    )
    b.box("Pendant screen", (0, 0.15, 0.185), (0.72, 0.8, 0.01), m["glass"], pend, bevel=0.005)
    b.cyl(
        "Pendant stop collar",
        (0.3, -0.5, 0.2),
        0.12,
        0.05,
        b.mat("Stop collar yellow", (230, 190, 30), 0.5),
        pend,
    )
    b.cyl("Pendant stop button", (0.3, -0.5, 0.25), 0.08, 0.08, m["red"], pend)
    for k in range(4):
        b.box(
            "Pendant key",
            (-0.3 + k * 0.12, -0.45, 0.19),
            (0.08, 0.08, 0.02),
            black,
            pend,
            bevel=0.01,
        )
    b.tube(
        "Pendant cable",
        [(0, 0.75, 0.08), (-0.4, 1.1, 0.05), (-1.2, 1.3, 0.05), (-1.55, 1.35, 0.3)],
        0.04,
        duct,
        pend,
    )
    cal = b.root("Digital caliper")
    cal.location = (-3.5 + rng.uniform(-0.1, 0.1), 2.5, 0.0)
    cal.rotation_euler.z = math.radians(rng.uniform(-14, -4))
    steel = m["steel"]
    b.box("Caliper beam", (0, 0, 0.025), (2.4, 0.18, 0.04), steel, cal, bevel=0.008)
    b.box("Caliper fixed jaw", (-1.15, -0.3, 0.025), (0.12, 0.45, 0.04), steel, cal, bevel=0.008)
    b.box("Caliper slider", (-0.45, -0.04, 0.05), (0.6, 0.34, 0.08), steel, cal, bevel=0.012)
    b.box("Caliper display", (-0.45, -0.05, 0.092), (0.38, 0.18, 0.006), m["glass"], cal, bevel=0)
    b.box("Caliper moving jaw", (-0.72, -0.32, 0.025), (0.12, 0.45, 0.04), steel, cal, bevel=0.008)
    clip = b.root("Work order clipboard")
    clip.location = (2.3 + rng.uniform(-0.1, 0.1), 2.3, 0.0)
    clip.rotation_euler.z = math.radians(rng.uniform(-8, 8))
    b.box("Clipboard", (0, 0, 0.015), (1.0, 1.4, 0.03), m["kraft"], clip, bevel=0.008)
    b.box(
        "Work order sheet", (0, -0.05, 0.033), (0.86, 1.15, 0.004), m["paperwhite"], clip, bevel=0
    )
    for k in range(7):
        b.box(
            "Sheet rule",
            (0, 0.35 - k * 0.13, 0.036),
            (0.7, 0.01, 0.001),
            b.mat("Print grey", (120, 120, 120), 0.9),
            clip,
            bevel=0,
        )
    b.box("Clipboard clip", (0, 0.66, 0.05), (0.5, 0.12, 0.05), steel, clip, bevel=0.01)
    bin_ = b.root("Bolt bin")
    bin_.location = (3.9, 2.7, 0.0)
    binmat = b.mat("Bolt bin blue", (40, 84, 150), 0.5)
    b.box("Bin floor", (0, 0, 0.03), (1.2, 1.0, 0.06), binmat, bin_, bevel=0.01)
    for sy in (-1, 1):
        b.box("Bin wall", (0, sy * 0.48, 0.3), (1.2, 0.04, 0.6), binmat, bin_, bevel=0.01)
    for sx in (-1, 1):
        b.box("Bin wall", (sx * 0.58, 0, 0.3), (0.04, 1.0, 0.6), binmat, bin_, bevel=0.01)
    for k in range(18):
        bolt = b.cyl(
            "Hex bolt shank",
            (rng.uniform(-0.42, 0.42), rng.uniform(-0.32, 0.32), 0.35 + rng.uniform(0, 0.12)),
            0.04,
            0.5,
            zinc,
            bin_,
            axis="X",
            vertices=12,
        )
        bolt.rotation_euler.z = rng.uniform(0, math.pi)
    stop = b.root("Emergency stop station")
    stop.location = (-4.4, 1.6, 0.0)
    b.box(
        "Stop box",
        (0, 0, 0.35),
        (0.7, 0.7, 0.7),
        b.mat("Stop box yellow", (226, 188, 32), 0.5),
        stop,
        bevel=0.04,
    )
    b.cyl("Stop collar", (0, 0, 0.73), 0.24, 0.06, black, stop)
    b.cyl("Stop mushroom", (0, 0, 0.82), 0.22, 0.14, m["red"], stop)

    # ------------------------------------------------------------------ background
    fence_y = 6.4
    post = b.mat("Fence post yellow", (222, 180, 28), 0.5)
    mesh = b.mat("Fence mesh dark", (52, 56, 60), 0.5, 0.4)
    for x in (-12.0, -6.0, 0.0, 6.0, 12.0):
        b.box("Fence post", (x, fence_y, 2.5), (0.3, 0.3, 20.0), post, bevel=0.02)
    wires = []
    for x0 in (-12.0, -6.0, 0.0, 6.0):
        wires += [((x0 + k * 0.3, fence_y, 2.8), (0.02, 0.02, 18.0)) for k in range(1, 20)]
        wires += [((x0 + 3.0, fence_y, -6.5 + k * 0.6), (6.0, 0.02, 0.02)) for k in range(31)]
    boxes_mesh("Fence wire mesh", wires, mesh, b)
    cnc = b.root("Machining centre")
    cnc.location = (-6.0, 15.0, -7.5)
    grey = b.mat("Machine enclosure grey", (196, 198, 194), 0.5)
    b.box("Machine enclosure", (0, 0, 7.0), (12.0, 6.0, 14.0), grey, cnc, bevel=0.1)
    b.box("Machine door window", (-1.0, -3.02, 8.0), (5.0, 0.05, 5.0), m["glass"], cnc, bevel=0.05)
    b.box(
        "Machine door frame",
        (-1.0, -3.04, 8.0),
        (5.6, 0.04, 5.6),
        b.mat("Door frame dark", (60, 64, 68), 0.5),
        cnc,
        bevel=0.02,
    )
    b.box(
        "Machine plinth",
        (0, -2.9, 0.6),
        (12.0, 0.3, 1.2),
        b.mat("Plinth dark", (50, 52, 54), 0.5),
        cnc,
        bevel=0.02,
    )
    b.box(
        "Control panel",
        (4.6, -3.2, 8.5),
        (2.0, 0.4, 3.0),
        b.mat("Panel grey", (82, 86, 90), 0.5),
        cnc,
        bevel=0.05,
    )
    b.box(
        "Control screen",
        (4.6, -3.42, 9.2),
        (1.5, 0.02, 1.1),
        b.mat("Screen glow", (70, 120, 160), 0.3, emission=0.8),
        cnc,
        bevel=0,
    )
    b.box("Signal tower", (5.3, -1.0, 14.8), (0.25, 0.25, 1.6), m["steel"], cnc, bevel=0.01)
    rack = b.root("Pallet rack")
    rack.location = (8.0, 13.0, -7.5)
    orange = b.mat("Rack beam orange", (214, 104, 28), 0.5)
    blue = b.mat("Rack upright blue", (36, 66, 130), 0.5)
    for x in (-5.0, 5.0):
        b.box("Rack upright", (x, 0, 9.0), (0.4, 3.0, 18.0), blue, rack, bevel=0.02)
    for z in (0.3, 4.5, 8.7, 12.9):
        b.box("Rack beam", (0, -1.4, z), (10.4, 0.3, 0.4), orange, rack, bevel=0.02)
        for k in range(5):
            b.box(
                "Rack parts bin",
                (-3.9 + k * 1.95, 0, z + 1.1),
                (1.6, 2.6, 1.6),
                b.mat("Rack bin blue", (40, 96, 170), 0.5),
                rack,
                bevel=0.04,
            )
    b.box(
        "Back wall",
        (0, 22.0, 6.0),
        (90, 0.3, 30),
        b.mat("Shop wall", (200, 202, 196), 0.85),
        bevel=0,
    )
    for x in (-10.0, 0.0, 10.0):
        b.box(
            "Strip light",
            (x, 8.0, 16.0),
            (6.0, 0.4, 0.2),
            b.mat("Strip light", (250, 250, 245), 0.3, emission=6.0),
            bevel=0,
        )

    # ------------------------------------------------------------------ light and view
    b.studio("art_studio_2k.hdr", 0.5 * (1 + rng.uniform(-0.08, 0.08)))
    b.area(
        "Close-up softbox",
        (0.0, 0.3, 14.0),
        4200 * (1 + rng.uniform(-0.06, 0.06)),
        10.0,
        (0, 0.3, 0),
        (1, 0.98, 0.95),
    )
    view_s = scene.view_settings
    view_s.view_transform, view_s.look, view_s.exposure = "Standard", "None", EXPOSURE_EV

    target = Vector((0.0, 0.25, 0.3))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 20), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 400
    pts = []
    for e in parts:
        r = part_radius(e)
        for f in (0, rec.frames - 1):
            x, y, z = poses[e.id][f]
            pts += [Vector((x + dx, y + dy, z)) for dx in (-r, r) for dy in (-r, r)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts.append(Vector((tx + sx * (tw / 2 + 0.06), ty + sy * (tw / 2 + 0.06), 0.0)))
            pts.append(Vector((tx + sx * (tw / 2 + 0.06), ty + sy * (tw / 2 + 0.06), TOTE_H)))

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

    lo, hi = 3.0, 80.0
    assert fits(hi), "work area does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi * (1 + rng.uniform(0.0, 0.03)))
    # The frame width is set by the long work area, which leaves slack below it (empty bench
    # front). A vertical lens shift moves that slack to the top (robot and shop behind).
    slack = min(world_to_camera_view(scene, cam, p).y for p in pts) - FRAME_MARGIN
    cam.data.shift_y = max(0.0, slack)
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    def key(f: int) -> str:
        parts_ = [poses[e.id][f] for e in parts] + [tool[f]]
        return repr([tuple(round(v, 4) for v in p) for p in parts_])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "identity_entities": sorted(entity_objects),
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": {e.id: list(PAINT[e.attrs["color_name"]]) for e in parts},
            "part_kind": {e.id: PART_NAMES[e.attrs["shape"]] for e in parts},
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "camera_shift_y": round(cam.data.shift_y, 4),
        },
        state_key=key,
    )


def boxes_mesh(name: str, boxes: list, material, b):  # noqa: ANN001, ANN201
    """Many axis-aligned boxes ((centre, size) pairs) as one mesh object (fast to build)."""
    verts, faces = [], []
    for (cx, cy, cz), (sx, sy, sz) in boxes:
        o = len(verts)
        verts += [
            (cx + dx * sx / 2, cy + dy * sy / 2, cz + dz * sz / 2)
            for dz in (-1, 1)
            for dy in (-1, 1)
            for dx in (-1, 1)
        ]
        faces += [
            (o, o + 2, o + 3, o + 1),
            (o + 4, o + 5, o + 7, o + 6),
            (o, o + 1, o + 5, o + 4),
            (o + 2, o + 6, o + 7, o + 3),
            (o, o + 4, o + 6, o + 2),
            (o + 1, o + 3, o + 7, o + 5),
        ]
    return b.mesh(name, verts, faces, material)


PART_NAMES = {
    "circle": "bolted round flange",
    "square": "square mounting plate",
    "triangle": "three-bolt gusset plate",
    "diamond": "two-bolt rhombic flange bearing",
    "pentagon": "pentagon nut",
    "hexagon": "hex nut",
    "star": "star clamping knob",
}


def prism(name: str, pts: list, z0: float, z1: float, material, parent, b, bevel: float):  # noqa: ANN001, ANN201
    """A closed prism over a counter-clockwise outline, with a bevelled edge."""
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    ob = b.mesh(name, verts, faces, material, parent)
    if bevel:
        mod = ob.modifiers.new("Machined chamfer", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
    return ob


def make_part(e, paint, dark, zinc, b, K):  # noqa: ANN001, ANN201, C901
    """One machine part for a G-34 outline; returns (root, painted pieces)."""
    shape = e.attrs["shape"]
    r = part_radius(e)
    th = THICK[shape]
    root = b.root(f"Machine part {e.id} ({PART_NAMES[shape]})")
    outline = outline_world(e)
    painted = []

    def hole(x: float, y: float, rad: float, z: float) -> None:
        b.cyl("Bolt hole", (x, y, z), rad, 0.006, dark, root, vertices=20)

    if shape in ("circle", "square", "triangle", "diamond"):
        plate = prism("Plate body", outline, 0.0, th, paint, root, b, 0.012)
        painted.append(plate)
        boss_r = {"circle": 0.48, "square": 0.4, "triangle": 0.3, "diamond": 0.42}[shape] * r
        boss_h = 0.12 if shape == "diamond" else 0.07
        boss = b.cyl(
            "Raised boss", (0, 0, th + boss_h / 2), boss_r, boss_h, paint, root, vertices=40
        )
        painted.append(boss)
        if shape == "diamond":
            b.cyl("Bearing insert", (0, 0, th + boss_h + 0.004), boss_r * 0.7, 0.012, zinc, root)
        hole(0, 0, boss_r * 0.42, th + boss_h + 0.006)
        if shape == "circle":
            spots = [
                (0.74 * r * math.cos(a), 0.74 * r * math.sin(a))
                for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)
            ]
        elif shape == "square":
            spots = [(sx * 0.68 * r, sy * 0.68 * r) for sx in (-1, 1) for sy in (-1, 1)]
        elif shape == "triangle":
            cy = sum(p[1] for p in outline) / 3
            spots = [(0.52 * px, cy + 0.52 * (py - cy)) for px, py in outline]
        else:
            spots = [(-0.7 * r, 0.0), (0.7 * r, 0.0)]
        for x, y in spots:
            hole(x, y, 0.075 * r / 0.279 * 0.5, th + 0.001)
    elif shape in ("pentagon", "hexagon"):
        body = prism("Nut body", outline, 0.0, th, paint, root, b, 0.03)
        painted.append(body)
        b.cyl(
            "Thread bore",
            (0, 0, th + 0.002),
            (0.4 if shape == "hexagon" else 0.36) * r,
            0.006,
            dark,
            root,
            vertices=32,
        )
        b.cyl(
            "Bore thread ring",
            (0, 0, th + 0.004),
            (0.46 if shape == "hexagon" else 0.42) * r,
            0.004,
            zinc,
            root,
            vertices=32,
        )
        b.cyl(
            "Thread bore",
            (0, 0, th + 0.006),
            (0.4 if shape == "hexagon" else 0.36) * r,
            0.004,
            dark,
            root,
            vertices=32,
        )
    else:  # star clamping knob
        body = prism("Knob star body", outline, 0.0, th, paint, root, b, 0.035)
        painted.append(body)
        hub = b.cyl("Knob hub", (0, 0, th + 0.05), 0.36 * r, 0.1, paint, root, vertices=40)
        painted.append(hub)
        b.cyl("Threaded insert", (0, 0, th + 0.104), 0.17 * r, 0.012, zinc, root, vertices=24)
        b.cyl("Insert bore", (0, 0, th + 0.112), 0.09 * r, 0.006, dark, root, vertices=20)
    return root, painted
