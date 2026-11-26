"""G-33 training design (new, no bench samples): a short Jenga tower taken apart by a robot.

**Task.** A column of 3-5 objects; take them out one at a time from the top, each one out of
the frame before the next (``adapters/g33.py``: source timing, exits and the D6 register).

**Owner direction (2026-10-19, repeated for this set):** "an actual Jenga set": real wooden
blocks, a real tower, a real table setting.

**Three candidate concepts** (plan 6.3, step 2):

1. *A short Jenga tower on a games-room table, taken apart layer by layer by a robot
   gripper that reaches in from above the frame.* Each source object is one Jenga layer:
   three real Jenga blocks (1.5 x 2.5 x 7.5 cm hardwood, stained in the object's colour)
   side by side, so the tower has the Jenga look - three block ends on one layer, a long
   block face on the next. A square source object becomes a layer whose blocks point at the
   camera, a wide one a layer whose blocks run across, so each layer keeps its source width
   class and the tower is criss-cross wherever the class changes. Every layer rests on the
   one below; the only layer ever moved is the top one, clamped by a parallel gripper with
   two wide jaws on a robot forearm and slid out sideways or lifted out of the top of the
   frame. Supported, moved and stopped by something credible at every frame. CHOSEN.
2. *One block per object (a single-block column).* Built and rendered in g33-probe1: three
   or four lone blocks read as coloured bricks, not as a Jenga tower. Rejected for the
   owner's "real tower".
3. *No actor (an arranged demonstration, objects gliding out by themselves)* or *painted
   blocks on a wall shelf with a vacuum lifter* (the first Omni design, answered by the
   owner with "have an actual jenga set"). Rejected: a layer slid past the edge of the one
   below must tip and fall and one that rises needs something lifting it; and the shelf
   design is the one the owner turned down.

**Separation check** against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``):
O-22 (container yard, RTG gantry crane, shipping containers - the unstacking near twin),
O-5 (wooden shape-sorter pieces on a play table), O-43 (craft objects on a craft table),
O-58 (biscuits), G-140 (painted canvas on a studio wall), and the ``blocks`` kit cards on
workshop / bakery benches (G-167, G-223, O-64, O-65, O-85). None uses a Jenga kit, a robot
gripper or a games-room table; the mechanism here is a gripper on a forearm, not a crane.

**Scene.** A games-room table (oak top) with the tower at its middle; context outside the
task envelope (never between camera and tower, never in an exit corridor): the set's
cardboard box with its lid off and a few spare blocks inside, a coffee mug on a cork
coaster, a score pad and pencil, a bowl of pretzel sticks, a stack of board-game boxes;
behind the table a sideboard with more game boxes and a table lamp, a plastered wall. One
softbox centred over the tower, Standard view at ``EXPOSURE_EV``.

**Mapping.** Real Jenga size: layer height ``BH`` = 1.5 cm = 146 source px; the camera looks
at the tower's middle (the source column is centred on canvas y = 512) from ``CAM_ELEV``
degrees, framed ``FRAME_W`` wide at the tower. A layer's vertical drift on a followed
(rising) side exit maps through the same scale. The exit distance is not a canvas
distance: each layer leaves along its line to the point where it and the gripper are just
out of the camera frame, reached on the record's ``gone`` frame (the source's), solved
against the live camera. After that the layer is hidden (put down off-camera).

**Gripper timeline per layer.** At frame 0 the gripper waits above the frame (the first
frame shows no actor and no cue). It comes down onto the top layer (jaws open), closes on
the frame the layer's move starts, carries it out, and then waits above the frame for the
next layer (the off-camera return is not shown).

Entities: ``block_<order>`` -> the three blocks of that layer (the gripper is never part of a
mask). Anchors: a point on the layer's camera-facing face, right of the middle, from the
record pose mapped through the scale above (not read back from Blender). Colour is not task
state (the task is the order and the exits), so no identity check is declared; the stain
still carries the source colour.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-33"
VERSION = "g33-v3"
BH, BW, BL = 0.15, 0.25, 0.75  # Jenga block (units of 10 cm): height, width, length
GAP = 0.003  # between the blocks of a layer
HALF = 1.5 * BW + GAP  # half footprint of a layer (square, 7.5 cm + gaps)
PX = BH / 146.0  # world units per source px (vertical drift only)
FRAME_W = 2.5  # frame width at the tower (25 cm)
CAM_ELEV = 24.0
CAM_LENS = 50.0
EXPOSURE_EV = -0.8
OUT_MARGIN = 0.01  # share of the frame beyond the edge that counts as out of view
# Gripper (local frame: origin at the layer's top-face centre, jaws along local x).
JAW_W, JAW_T, JAW_H = 0.58, 0.04, 0.22
JAW_REACH = 0.1  # jaw bottoms below the layer top (layer is BH = 0.15 tall)
JAW_OPEN = 0.05  # extra opening on each side while the gripper approaches
BODY = (HALF * 2 + 0.22, 0.24, 0.15)
WRIST_Z, FOREARM_R, FOREARM_LEN = 0.27, 0.085, 5.0
PROMPT_RULES = [
    (
        "The scene shows objects stacked vertically.",
        "The scene shows a short wooden Jenga tower on a table: layers of three blocks stacked "
        "vertically.",
    ),
    ("Extract the objects one by one", "Extract the layers one by one"),
    ("moving each object out of the frame", "moving each layer out of the frame"),
    ("all objects have been removed from the frame", "all layers have been removed from the frame"),
]


def smooth_out(t: float) -> float:
    """Ease-out: full speed in, zero speed on arrival."""
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 2


def tower(rec: TaskRecord) -> list:
    """Layer entities top first."""
    return sorted(
        (e for e in rec.entities if e.kind == "block"), key=lambda e: e.attrs["stack_index"]
    )


def rest_pose(rec: TaskRecord, e) -> tuple[float, float, float, float]:  # noqa: ANN001
    """(x, y, z, yaw) of a layer at rest; yaw is its blocks' long axis (square -> to camera)."""
    n = rec.scene["blocks"]
    j = n - 1 - e.attrs["stack_index"]  # 0 = bottom
    yaw = math.pi / 2 if e.attrs["width_class"] == "square" else 0.0
    return 0.0, 0.0, BH * (j + 0.5), yaw


def layer_corners(x: float, y: float, z: float) -> list[tuple[float, float, float]]:
    """The 8 corners of a layer's (square) bounding box."""
    return [
        (x + sx * HALF, y + sy * HALF, z + sz * BH / 2)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]


def gripper_points(x: float, y: float, top: float) -> list[tuple[float, float, float]]:
    """Bounding points of the gripper (jaws, body, wrist) at a layer-top centre."""
    hx = max(HALF + JAW_T + JAW_OPEN, BODY[0] / 2)
    hy = max(JAW_W, BODY[1]) / 2
    return [
        (x + sx * hx, y + sy * hy, z)
        for sx in (-1, 1)
        for sy in (-1, 1)
        for z in (top - JAW_REACH, top + WRIST_Z + 0.1)
    ]


def block_offsets(yaw: float) -> list[tuple[float, float]]:
    """Centres of a layer's three blocks (side by side across their long axis)."""
    step = BW + GAP
    if abs(math.sin(yaw)) > 0.5:  # long axis along y: blocks side by side along x
        return [(-step, 0.0), (0.0, 0.0), (step, 0.0)]
    return [(0.0, -step), (0.0, 0.0), (0.0, step)]


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901, PLR0915 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g33")
    scene = bpy.context.scene
    m = st.mats()
    layers = tower(rec)
    n = len(layers)
    z_mid = n * BH / 2

    # ------------------------------------------------------------------ camera
    target = Vector((0.0, 0.0, z_mid))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    dist = FRAME_W / 2 / (18.0 / CAM_LENS)
    cam = b.camera(tuple(target + direction * dist), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_start, cam.data.clip_end = 0.05, 400
    bpy.context.view_layer.update()

    def view(p) -> Vector:  # noqa: ANN001
        return world_to_camera_view(scene, cam, Vector(p))

    def out_of_view(pts: list, side: str) -> bool:
        """Every point past the ``side`` edge of the frame (or behind the camera)."""
        vs = [view(p) for p in pts]
        if side == "L":
            return all(v.z <= 0 or v.x < -OUT_MARGIN for v in vs)
        if side == "R":
            return all(v.z <= 0 or v.x > 1 + OUT_MARGIN for v in vs)
        return all(v.z <= 0 or v.y > 1 + OUT_MARGIN for v in vs)

    # ------------------------------------------------------------------ layer paths
    poses: dict[str, list[tuple[float, float, float, float]]] = {}
    for e in layers:
        x0, y0, z0, yaw = rest_pose(rec, e)
        side = e.attrs["exit"]
        fx, fy = e.attrs["exit_from"]
        cx, cy = e.attrs["exit_cut"]
        if side in "LR":
            z_end = z0 + (fy - cy) * PX
            sign = -1.0 if side == "L" else 1.0

            def at(d: float, z_end=z_end, sign=sign) -> tuple:
                return (sign * d, y0, z_end)
        else:

            def at(d: float) -> tuple:
                return (x0, y0, z0 + d)

        def gone(d: float, at=at, side=side) -> bool:
            x, y, z = at(d)
            return out_of_view(layer_corners(x, y, z) + gripper_points(x, y, z + BH / 2), side)

        lo, hi = 0.0, 5.0
        assert gone(hi), f"{e.id}: no exit distance takes it out of view"
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if gone(mid) else (mid, hi)
        x1, y1, z1 = at(hi)
        depart, out = e.attrs["move_start"], e.attrs["gone"]
        track = []
        for f in range(rec.frames):
            u = min(max((f - depart) / (out - depart), 0.0), 1.0)
            track.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z0 + (z1 - z0) * u, yaw))
        poses[e.id] = track

    # Staging height: the whole gripper above the top edge of the frame, over the tower.
    def staged(z: float) -> bool:
        return out_of_view(gripper_points(0.0, 0.0, z), "U")

    lo, hi = z_mid, z_mid + 5.0
    assert staged(hi), "no staging height above the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if staged(mid) else (mid, hi)
    z_stage = hi

    # Gripper per frame: (x, y, top z, opening 0..1).
    grip: list[tuple[float, float, float, float] | None] = [None] * rec.frames
    prev_out = -1
    for e in layers:
        depart, out = e.attrs["move_start"], e.attrs["gone"]
        x0, y0, z0, _ = rest_pose(rec, e)
        top = z0 + BH / 2
        d0, d1 = prev_out + 1, depart - 1
        if d1 <= d0:
            raise RuntimeError(f"{e.id}: no frames for the gripper to come down ({d0}..{d1})")
        for f in range(d0, d1 + 1):
            t = smooth_out((f - d0) / (d1 - d0))
            grip[f] = (x0, y0, z_stage + (top - z_stage) * t, 1.0)
        for f in range(depart, out + 1):
            x, y, z, _ = poses[e.id][f]
            grip[f] = (x, y, z + BH / 2, 0.0)
        prev_out = out
    for f in range(prev_out + 1, rec.frames):
        grip[f] = (0.0, 0.0, z_stage, 0.0)

    # ------------------------------------------------------------------ room and table
    floor = b.pbr("Wood051", (120, 86, 58), 0.5)
    b.box("Games room floor", (0, 0, -7.5), (80, 80, 0.2), floor, bevel=0)
    plaster = b.mat("Warm plaster wall", (216, 206, 188), 0.9, noise=0.2)
    wall_y = 17.0
    b.box("Back wall", (0, wall_y, 8.0), (80, 0.3, 31.0), plaster, bevel=0)
    top_mat = b.pbr("Wood048", (176, 132, 86), 2.5)
    tw, td = 13.0, 11.0  # table 1.3 x 1.1 m, tower at its middle
    b.box("Table top", (0, 0, -0.2), (tw, td, 0.4), top_mat, bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(
                "Table leg",
                (sx * (tw / 2 - 0.5), sy * (td / 2 - 0.5), -3.95),
                (0.5, 0.5, 7.1),
                top_mat,
                bevel=0.02,
            )
    side_mat = b.mat("Sideboard painted wood", (206, 200, 186), 0.55, noise=0.12)
    b.box("Sideboard", (-2.0, wall_y - 2.6, -4.25), (16.0, 4.6, 6.5), side_mat, bevel=0.05)
    for x in (-8.5, -4.0, 0.5, 5.0):
        b.box(
            "Sideboard drawer line",
            (x, wall_y - 4.92, -2.0),
            (3.8, 0.05, 0.05),
            m["black_ptd"],
            bevel=0,
        )
        b.box("Drawer pull", (x, wall_y - 4.97, -2.6), (0.9, 0.08, 0.12), m["brass"], bevel=0.02)
    box_cols = [
        (168, 38, 42),
        (34, 86, 140),
        (226, 178, 58),
        (52, 120, 84),
        (120, 60, 120),
        (220, 120, 40),
        (40, 40, 44),
        (210, 206, 196),
    ]
    xg = -9.0
    for i in range(9):
        w = 3.0 + rng.uniform(-0.6, 0.8)
        h = 0.6 + rng.uniform(0.0, 0.6)
        zb = -1.0
        for k in range(1 + (i % 3)):  # small stacks of flat game boxes
            b.box(
                "Board game box",
                (xg + w / 2, wall_y - 2.6 + rng.uniform(-0.3, 0.3), zb + h / 2),
                (w, 3.0, h),
                st.tint("Game box print", box_cols[(i + k) % len(box_cols)], 0.5),
                bevel=0.03,
            )
            zb += h
        xg += w + 0.25
        if xg > 6.0:
            break
    lamp = b.root("Table lamp")
    lamp.location = (6.5, wall_y - 2.6, -1.0)
    b.cyl("Lamp base", (0, 0, 0.15), 0.7, 0.3, m["brass"], lamp)
    b.cyl("Lamp stem", (0, 0, 2.2), 0.07, 4.0, m["brass"], lamp)
    shade = b.mat("Linen lamp shade", (236, 222, 196), 0.8, emission=0.6)
    b.lathe("Lamp shade", [(4.0, 1.6), (4.1, 1.62), (5.6, 1.0), (5.62, 0.98)], shade, lamp)

    # ------------------------------------------------------------------ context props
    # Exit corridors: |y| < 0.6 over the whole table width, and the column above the tower.
    board = b.mat("Game box board", (182, 46, 40), 0.55, noise=0.1)
    inner = b.mat("Box inner board", (214, 200, 172), 0.85)
    jb = b.root("Block set box")
    jb.location = (-2.3 + rng.uniform(-0.15, 0.15), 2.6 + rng.uniform(-0.05, 0.2), 0.0)
    jb.rotation_euler.z = math.radians(rng.uniform(-8, 8))
    bl, bw, bh, t = 2.8, 0.82, 0.8, 0.03
    b.box("Box floor", (0, 0, t / 2), (bl, bw, t), board, jb, bevel=0.005)
    for sy in (-1, 1):
        b.box("Box wall", (0, sy * (bw / 2 - t / 2), bh / 2), (bl, t, bh), board, jb, bevel=0.005)
    for sx in (-1, 1):
        b.box("Box end", (sx * (bl / 2 - t / 2), 0, bh / 2), (t, bw, bh), board, jb, bevel=0.005)
    b.box("Box lining", (0, 0, t + 0.002), (bl - 2 * t, bw - 2 * t, 0.004), inner, jb, bevel=0)
    spare = stained_wood("Natural spare blocks", (206, 170, 120))
    for k in range(3):  # spare natural blocks lying in the box
        b.box(
            "Spare Jenga block",
            (-0.6 + k * 0.85, 0.0, t + BH / 2 + 0.004),
            (BL, BW, BH),
            spare,
            jb,
            bevel=0.012,
        )
    lid = b.root("Block set box lid", parent=jb)
    lid.location = (0.1, 1.05, 0.0)
    b.box("Lid top", (0, 0, 0.012), (bl + 0.04, bw + 0.04, 0.024), board, lid, bevel=0.005)
    for sy in (-1, 1):
        b.box(
            "Lid rim",
            (0, sy * (bw / 2 + 0.01), 0.1),
            (bl + 0.04, 0.02, 0.2),
            board,
            lid,
            bevel=0.004,
        )
    b.box("Lid stripe", (0, 0, 0.026), (bl * 0.8, 0.12, 0.004), m["cream_ptd"], lid, bevel=0)
    mug = b.root("Coffee mug")
    mug.location = (2.2 + rng.uniform(-0.1, 0.1), 2.4 + rng.uniform(-0.05, 0.15), 0.0)
    cork = b.mat("Cork", (168, 124, 80), 0.9, noise=0.4)
    b.cyl("Cork coaster", (0, 0, 0.02), 0.55, 0.04, cork, mug)
    glaze = b.mat("Mug glaze", (60, 92, 120), 0.28)
    b.lathe(
        "Mug body",
        [(0.04, 0.38), (0.05, 0.4), (0.95, 0.42), (0.96, 0.4), (0.93, 0.36), (0.12, 0.34)],
        glaze,
        mug,
    )
    b.cyl("Coffee", (0, 0, 0.82), 0.355, 0.02, b.mat("Coffee", (46, 28, 18), 0.15), mug)
    handle = b.torus("Mug handle", (0.47, 0, 0.5), 0.2, 0.045, glaze, mug, axis="Y")
    handle.scale = (1.0, 1.25, 1.0)
    pad = b.root("Score pad")
    pad.location = (0.8 + rng.uniform(-0.06, 0.06), -0.95 + rng.uniform(-0.03, 0.03), 0.0)
    pad.rotation_euler.z = math.radians(rng.uniform(-14, -4))
    b.box("Score pad paper", (0, 0, 0.03), (0.55, 0.72, 0.06), m["paperwhite"], pad, bevel=0.005)
    rule = b.mat("Pad rule blue", (120, 150, 190), 0.9)
    for k in range(6):
        b.box(
            "Score pad rule", (0, 0.24 - k * 0.1, 0.061), (0.45, 0.008, 0.001), rule, pad, bevel=0
        )
    b.box("Score pad binding", (0, 0.37, 0.05), (0.57, 0.05, 0.07), m["black_ptd"], pad, bevel=0.01)
    yellow = b.mat("Pencil yellow", (226, 182, 40), 0.5)
    pencil = b.cyl("Pencil", (0.38, -0.08, 0.035), 0.03, 0.8, yellow, pad, axis="Y", vertices=6)
    pencil.rotation_euler.z = math.radians(12)
    bowl = b.root("Pretzel bowl")
    bowl.location = (2.9 + rng.uniform(-0.15, 0.15), 4.6, 0.0)
    b.lathe(
        "Bowl",
        [(0.0, 0.3), (0.05, 0.32), (0.55, 0.7), (0.57, 0.68), (0.08, 0.28)],
        b.mat("Bowl stoneware", (70, 86, 104), 0.4),
        bowl,
    )
    stick = b.mat("Pretzel stick", (150, 92, 44), 0.5, noise=0.3)
    for k in range(14):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(0.0, 0.42)
        s = b.cyl(
            "Pretzel stick",
            (r * math.cos(a), r * math.sin(a), 0.5 + rng.uniform(0, 0.15)),
            0.03,
            0.9,
            stick,
            bowl,
            axis="X",
            vertices=8,
        )
        s.rotation_euler = (
            rng.uniform(-0.3, 0.3),
            math.pi / 2 + rng.uniform(-0.35, 0.35),
            rng.uniform(0, math.pi),
        )
    games = b.root("Board game stack")
    games.location = (-4.2 + rng.uniform(-0.2, 0.2), 5.0, 0.0)
    games.rotation_euler.z = math.radians(rng.uniform(-10, 10))
    zb = 0.0
    for k, (w, d, h) in enumerate(((3.0, 3.0, 0.75), (2.6, 2.6, 0.6), (2.2, 1.6, 0.5))):
        b.box(
            "Board game box",
            (0, 0, zb + h / 2),
            (w, d, h),
            st.tint("Game box print", box_cols[(k * 3 + 1) % len(box_cols)], 0.5),
            games,
            bevel=0.02,
        )
        zb += h

    # ------------------------------------------------------------------ tower layers
    entity_objects, anchors = {}, {}
    for e in layers:
        mat = stained_wood(f"Stained Jenga layer {e.id} {tuple(e.color)}", e.color)
        root = b.root(f"Jenga layer {e.id}")
        track = poses[e.id]
        yaw = track[0][3]
        bodies = []
        for ox, oy in block_offsets(yaw):
            blk = b.root("Jenga block", parent=root)
            blk.location = (ox, oy, 0.0)
            blk.rotation_euler.z = yaw
            bodies.append(
                b.box("Jenga block hardwood", (0, 0, 0), (BL, BW, BH), mat, blk, bevel=0.012)
            )
        entity_objects[e.id] = [root]
        for f, (x, y, z, _) in enumerate(track):
            root.location = (x, y, z)
            root.keyframe_insert("location", frame=f + 1)
        out = e.attrs["gone"]
        for body in bodies:
            ra.set_visible(body, True, 1)
            ra.set_visible(body, False, out + 1)

        def anchor(f: int, track=track) -> tuple[float, float, float]:
            # Camera-facing face of the layer, right of the middle (clear of block gaps).
            x, y, z, _ = track[f]
            return (x + 0.25, y - HALF, z)

        anchors[e.id] = anchor

    # ------------------------------------------------------------------ robot gripper
    white = b.mat("Robot arm white", (226, 228, 226), 0.38)
    dark = b.mat("Robot joint dark grey", (52, 55, 58), 0.45)
    blue = b.mat("Robot joint cap blue", (40, 92, 160), 0.4)
    alu = m["alu"]
    pad_mat = b.mat("Gripper pad rubber", (30, 30, 30), 0.85)
    g = b.root("Robot gripper")
    b.box("Gripper body", (0, 0, BODY[2] / 2 + 0.03), BODY, dark, g, bevel=0.02)
    b.box("Gripper rail", (0, 0, 0.025), (BODY[0] * 0.96, 0.08, 0.05), alu, g, bevel=0.008)
    b.box("Gripper cylinder", (0, 0.0, BODY[2] + 0.07), (0.34, 0.16, 0.08), alu, g, bevel=0.01)
    b.cyl("Wrist flange", (0, 0, WRIST_Z - 0.03), 0.13, 0.06, alu, g)
    b.cyl("Wrist joint", (0, 0, WRIST_Z + 0.06), 0.11, 0.14, white, g)
    b.cyl("Wrist cap", (0, 0, WRIST_Z + 0.06), 0.113, 0.03, blue, g)
    b.cyl(
        "Forearm tube", (0, 0, WRIST_Z + 0.13 + FOREARM_LEN / 2), FOREARM_R, FOREARM_LEN, white, g
    )
    cable = b.mat("Cable black", (20, 20, 22), 0.6)
    b.tube(
        "Gripper cable",
        [(0.12, 0.09, 0.12), (0.14, 0.1, 0.3), (0.1, 0.095, 1.2), (0.1, 0.095, FOREARM_LEN)],
        0.016,
        cable,
        g,
    )
    jaws = []
    for sx in (-1, 1):
        jr = b.root(f"Gripper jaw {sx}", parent=g)
        b.box(
            "Jaw plate", (0, 0, -JAW_REACH + JAW_H / 2), (JAW_T, JAW_W, JAW_H), alu, jr, bevel=0.008
        )
        b.box("Jaw carriage", (sx * 0.02, 0, BODY[2] / 2), (0.08, 0.16, 0.12), alu, jr, bevel=0.01)
        b.box(
            "Jaw pad",
            (-sx * (JAW_T / 2 + 0.006), 0, -JAW_REACH + 0.055),
            (0.012, JAW_W * 0.9, 0.08),
            pad_mat,
            jr,
            bevel=0.003,
        )
        jaws.append((sx, jr))
    for f, (x, y, z, opening) in enumerate(grip):
        g.location = (x, y, z)
        g.keyframe_insert("location", frame=f + 1)
        for sx, jr in jaws:
            jr.location = (sx * (HALF + JAW_T / 2 + 0.002 + JAW_OPEN * opening), 0, 0)
            jr.keyframe_insert("location", frame=f + 1)

    # ------------------------------------------------------------------ light and view
    b.studio("art_studio_2k.hdr", 0.45 * (1 + rng.uniform(-0.08, 0.08)))
    b.area(
        "Close-up softbox",
        (0, 0.4, 7.0),
        900 * (1 + rng.uniform(-0.08, 0.08)),
        5.0,
        (0, 0, 0),
        (1, 0.97, 0.92),
    )
    view_s = scene.view_settings
    view_s.view_transform, view_s.look, view_s.exposure = "Standard", "None", EXPOSURE_EV
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    def key(f: int) -> str:
        parts = [grip[f]] + [poses[e.id][f] if f < e.attrs["gone"] else None for e in layers]
        return repr([tuple(round(v, 4) for v in p) if p else None for p in parts])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_elevation_deg": CAM_ELEV,
            "frame_width": FRAME_W,
            "gripper_stage_z": round(z_stage, 4),
            "exits": {e.id: e.attrs["exit"] for e in layers},
            "resolved": rec.scene.get("resolved", {}),
            "orientation": {e.id: e.attrs["width_class"] for e in layers},
        },
        state_key=key,
    )


def stained_wood(name: str, rgb):  # noqa: ANN001, ANN201
    """Hardwood stained in ``rgb``: grain streaks along the block's long (local x) axis."""
    import render_designs as b

    m = b.mat(name, tuple(int(v) for v in rgb), 0.58)
    nt = m.node_tree
    n, links = nt.nodes, nt.links
    bs = n.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.3
    tc = n.new("ShaderNodeTexCoord")
    sc = n.new("ShaderNodeVectorMath")
    sc.operation = "MULTIPLY"
    sc.inputs[1].default_value = (1.5, 26.0, 26.0)
    links.new(tc.outputs["Object"], sc.inputs[0])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Distortion"].default_value = 0.6
    links.new(sc.outputs["Vector"], noise.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = b.rgba(tuple(int(v * 0.8) for v in rgb))
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = b.rgba(tuple(int(v) for v in rgb))
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m
