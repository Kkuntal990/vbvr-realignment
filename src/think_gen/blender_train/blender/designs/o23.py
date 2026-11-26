"""O-23 training design: the eval phone-chain cascade (``review_motion.contact_cascade``).

Kept from the accepted eval design: cellphones standing on end on a maple test table, a
START card in front of the first phone, a "CHAIN TEST" score pad, four case colours, the
oblique orthographic camera, art-studio HDRI and softbox, and **solver-owned motion**: a
fresh Bullet rigid-body simulation per clip, refused unless its outcome equals the record.

Generalised for training parameters: the eval layout was recovered per bench sample; here
it is generated from the record's chains (trunk straight, branches diverging at 35 deg,
0.88 m pitch, the geometry the eval simulation validated). A blocked branch becomes a real
gap: every piece after ``block_after_index`` is moved 1.75 phone heights further down the
branch, so the earlier piece physically cannot reach it and visibly stops short. The
source only drew a red X at normal spacing, so this deliberately changes geometry to make
the outcome physical.

Clip refusal (raises, so the runtime records an error instead of shipping a wrong clip):
the simulated fallen/standing sets differ from the record, or the cascade has not settled
3 frames before the clip ends.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import stage as st
from mathutils import Quaternion, Vector
from review_objects import table

from think_gen.blender_train.blender.common import (
    Built,
    DesignContext,
    jitter,
    lighting,
    ortho_camera,
)
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-23"
VERSION = "o23-v3"
W, DEPTH, H = 1.02, 0.26, 1.6
PITCH = 0.88
BRANCH_ANGLE = math.radians(35.0)
FIRST_OFFSET = 0.5406  # lateral offset of the first branch phone (eval layout)
CASES = [(41, 65, 82), (146, 53, 38), (72, 108, 75), (180, 133, 47)]
PUSH_END = 9  # last frame of the scripted push (1-based); the source starts tipping at 11
TIME_SCALE = 1.8  # probe 2: 1.6 left 3/8 long chains still falling at the clip end
FALLEN_DEG, STANDING_DEG = 35.0, 3.0
GAP_HEIGHTS = 1.75
SETTLE = 2e-3  # world units per frame; below this a resting phone counts as still


def layout(rec: TaskRecord) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """World XY centre and yaw per piece id. The chain runs towards -Y (towards camera)."""
    ch = rec.scene["chains"]
    pos: dict[str, np.ndarray] = {}
    yaw: dict[str, float] = {}
    for i, pid in enumerate(ch["trunk"]):
        pos[pid] = np.array([0.0, -0.5 - PITCH * i])
        yaw[pid] = math.pi
    last = pos[ch["trunk"][-1]]
    blocked, after = rec.scene.get("blocked_branch"), rec.scene.get("block_after_index")
    for name, side in (("A", -1.0), ("B", 1.0)):
        d = np.array([side * math.sin(BRANCH_ANGLE), -math.cos(BRANCH_ANGLE)])
        p = last + np.array([side * FIRST_OFFSET, -PITCH])
        for i, pid in enumerate(ch[name]):
            if i:
                p = p + d * PITCH
            if name == blocked and after is not None and i == after + 1:
                # A real, visible gap. One phone height was enough physically but the
                # fallen phone's tip then lay at the foot of the next one, which stood in
                # front of it from the camera (probe 2, clips 028/220): ambiguous and
                # occluded. GAP_HEIGHTS leaves open table between them.
                p = p + d * H * GAP_HEIGHTS
            pos[pid] = p.copy()
            # Eval layout: branch A (side -1) phones have yaw pi - 35 deg, so they topple
            # along their own branch direction (-sin yaw, cos yaw) == d.
            yaw[pid] = math.pi + side * BRANCH_ANGLE
    return pos, yaw


def simulate(rec: TaskRecord, pos: dict, yaw: dict, m: dict) -> tuple[list, dict[str, int]]:
    """Bullet cascade; returns per-frame poses ``[{id: (loc, quat)}]`` and fall onsets."""
    scene = bpy.context.scene
    ids = list(pos)
    ground = 0.012
    floor = b.box("Contact ground", (0, 0, ground - 0.1), (40, 40, 0.2), m["maple"], bevel=0)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.rigidbody.object_add()
    floor.rigid_body.type = "PASSIVE"
    floor.rigid_body.friction = 0.76
    floor.rigid_body.restitution = 0.005
    bodies = {}
    for pid in ids:
        x, y = pos[pid]
        ob = b.box("Collision envelope", (x, y, ground + H / 2), (W, DEPTH, H), m["black"], bevel=0)
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = Quaternion((0, 0, 1), yaw[pid])
        bpy.context.view_layer.objects.active = ob
        bpy.ops.rigidbody.object_add()
        rb = ob.rigid_body
        rb.type, rb.collision_shape, rb.mass = "ACTIVE", "BOX", 0.2
        rb.friction, rb.restitution = 0.70, 0.005
        rb.linear_damping, rb.angular_damping = 0.18, 0.24
        rb.use_margin, rb.collision_margin = True, 0.0005
        rb.use_deactivation = True
        rb.deactivate_linear_velocity, rb.deactivate_angular_velocity = 0.025, 0.04
        bodies[pid] = ob
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = 48, 100
    world.point_cache.frame_start, world.point_cache.frame_end = 1, rec.frames
    world.time_scale = TIME_SCALE
    first = bodies[ids[0]]
    first.rigid_body.kinematic = True
    first.rigid_body.keyframe_insert("kinematic", frame=1)
    first.rigid_body.keyframe_insert("kinematic", frame=PUSH_END)
    first.rigid_body.kinematic = False
    first.rigid_body.keyframe_insert("kinematic", frame=PUSH_END + 1)
    y0 = yaw[ids[0]]
    direction = np.array([-math.sin(y0), math.cos(y0)])
    axis = Vector((-direction[1], direction[0], 0))
    for f, theta in [
        (1, 0),
        (PUSH_END - 6, 0),
        (PUSH_END - 4, 0.06),
        (PUSH_END - 2, 0.16),
        (PUSH_END, 0.34),
    ]:
        first.rotation_quaternion = Quaternion(axis, theta) @ Quaternion((0, 0, 1), y0)
        first.keyframe_insert("rotation_quaternion", frame=f)
        p = pos[ids[0]] + direction * (
            DEPTH / 2 - DEPTH / 2 * math.cos(theta) + H / 2 * math.sin(theta)
        )
        first.location = (
            p[0],
            p[1],
            ground + DEPTH / 2 * math.sin(theta) + H / 2 * math.cos(theta),
        )
        first.keyframe_insert("location", frame=f)
    for fc in first.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT" if "kinematic" in fc.data_path else "LINEAR"
    poses, onset = [], {}
    for f in range(1, rec.frames + 1):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        row = {}
        for pid, ob in bodies.items():
            loc, q, _ = ob.evaluated_get(deps).matrix_world.decompose()
            row[pid] = (tuple(loc), tuple(q))
            tilt = math.degrees(math.acos(max(-1.0, min(1.0, (q @ Vector((0, 0, 1))).z))))
            if pid not in onset and tilt > 5.0:
                onset[pid] = f - 1
        poses.append(row)
    for ob in [*bodies.values(), floor]:
        bpy.data.objects.remove(ob, do_unlink=True)
    scene.rigidbody_world.point_cache.frame_end = rec.frames
    return poses, onset


def tilt_deg(q: tuple) -> float:
    """Angle between a pose's local up axis and world up."""
    z = (Quaternion(q) @ Vector((0, 0, 1))).z
    return math.degrees(math.acos(max(-1.0, min(1.0, z))))


def phone(pid: str, j: int, m: dict) -> bpy.types.Object:
    """One detailed phone (eval construction), origin at its centre."""
    root = b.root(f"Rigid cellphone {pid}")
    case = st.tint("Fixed phone case", CASES[j % 4], 0.4)
    b.box("Cellphone protective case", (0, 0, 0), (W, DEPTH, H), case, root, bevel=0.07)
    screen = b.mat("Unchanging phone screen", (25, 35, 43), 0.25, emission=0.12)
    for side in (-1, 1):
        y = side * (DEPTH / 2 + 0.003)
        b.box(
            "Phone glass screen", (0, y, 0), (W * 0.88, 0.012, H * 0.88), screen, root, bevel=0.05
        )
        b.text(
            "Phone clock",
            "10:24",
            (0, side * (DEPTH / 2 + 0.012), H * 0.22),
            H * 0.16,
            m["paperwhite"],
            root,
            plane="XZ",
        )
        b.box(
            "Phone speaker slit",
            (0, side * (DEPTH / 2 + 0.012), H * 0.41),
            (W * 0.22, 0.012, 0.024),
            m["steel"],
            root,
            bevel=0.01,
        )
        for k in range(3):
            b.box(
                "Phone screen app icon",
                ((k - 1) * W * 0.23, side * (DEPTH / 2 + 0.014), -H * 0.26),
                (W * 0.14, 0.012, W * 0.14),
                case,
                root,
                bevel=0.025,
            )
    b.box(
        "Phone side button",
        (W / 2 + 0.005, 0, H * 0.15),
        (0.018, DEPTH * 0.45, H * 0.16),
        m["steel"],
        root,
        bevel=0.01,
    )
    return root


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build, simulate and keyframe the cascade for one record."""
    rng = ctx.rng("o23")
    m = st.mats()
    pos, yaw = layout(rec)
    poses, onset = simulate(rec, pos, yaw, m)
    final = poses[-1]
    fallen = sorted(p for p in pos if tilt_deg(final[p][1]) > FALLEN_DEG)
    standing = sorted(p for p in pos if tilt_deg(final[p][1]) < STANDING_DEG)
    if fallen != rec.answer["fallen"] or standing != rec.answer["standing"]:
        raise RuntimeError(f"simulated outcome {fallen}/{standing} != record {rec.answer}")
    moving = [
        f
        for f in range(1, len(poses))
        if any(
            np.linalg.norm(np.subtract(poses[f][p][0], poses[f - 1][p][0])) > SETTLE for p in pos
        )
    ]
    if moving and moving[-1] > rec.frames - 4:
        raise RuntimeError(f"cascade still moving on frame {moving[-1]} of {rec.frames}")
    table(m, "Game room wood table")
    pts = np.array(list(pos.values()))
    center = pts.mean(axis=0)
    roots = {}
    for j, pid in enumerate(pos):
        root = phone(pid, j, m)
        root.rotation_mode = "QUATERNION"
        for f, row in enumerate(poses, 1):
            loc, q = row[pid]
            root.location = (loc[0] - center[0], loc[1] - center[1], loc[2])
            root.rotation_quaternion = q
            root.keyframe_insert("location", frame=f)
            root.keyframe_insert("rotation_quaternion", frame=f)
        roots[pid] = root
    first = list(pos)[0]
    span = max(float(np.ptp(pts[:, 0])) + H * 2, float(np.ptp(pts[:, 1])) + H * 2, 9.0)
    d0 = np.array([-math.sin(yaw[first]), math.cos(yaw[first])])
    lab = pos[first] - center - d0 * 0.55
    b.text("Start label", "START", (lab[0], lab[1], 0.02), 0.18, m["black"])
    b.box(
        "Game score pad",
        (span * 0.38, span * 0.34, 0.04),
        (1.6, 1.0, 0.08),
        m["paperwhite"],
        bevel=0.02,
    )
    b.text("Score pad title", "CHAIN TEST", (span * 0.38, span * 0.34, 0.09), 0.15, m["black"])
    cam = ortho_camera(
        (7 + rng.uniform(-0.4, 0.4), -11, 14), (0, 0, 0.5), jitter(rng, span + 2, 0.03)
    )
    lighting("art_studio_2k.hdr", jitter(rng, 0.65, 0.12), (0, -3, 10), jitter(rng, 1500, 0.12))

    def top(pid: str):
        def f(frame: int) -> tuple[float, float, float]:
            loc, q = poses[frame][pid]
            v = Quaternion(q) @ Vector((0, 0, H * 0.3))
            return (loc[0] - center[0] + v.x, loc[1] - center[1] + v.y, loc[2] + v.z)

        return f

    def key(frame: int) -> str:
        return repr(
            [tuple(round(v, 4) for v in poses[frame][p][0] + poses[frame][p][1]) for p in pos]
        )

    prompt = (
        "Cellphones stand on end like dominoes on a wooden table, with a START card in front "
        "of the first phone. Push the phone at START to begin the chain reaction. Show the "
        "complete falling process."
    )
    return Built(
        camera=cam,
        entity_objects={pid: [r] for pid, r in roots.items()},
        anchors={pid: top(pid) for pid in pos},
        prompt=prompt,
        audit={
            "identity_entities": [],  # case colours are decorative; colour is not task state
            "fallen": fallen,
            "standing": standing,
            "onset_frame": onset,
            "layout_xy": {p: [round(float(v), 4) for v in pos[p]] for p in pos},
        },
        state_key=key,
    )
