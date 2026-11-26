"""Second design batch: detailed assets, Bullet cascades, measured curved routes."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_designs as b
import v2_assets as a


def physics_chain(design, data):
    """Simulate nine untethered collision envelopes, then bake poses for rendering."""
    scene = bpy.context.scene
    w, d, h = a.DIMS[design]
    # Decorative relief is included conservatively in the contact envelope.
    d += {
        "D1": 0.01,
        "D2": 0.0,
        "D3": 0.012,
        "D4": 0.01,
        "C1": 0.025,
        "C2": 0.006,
        "C3": 0.045,
        "C4": 0.025,
        "P1": 0.045,
        "P2": 0.052,
        "P3": 0.063,
        "P4": 0.04,
    }[design]
    source = np.array([ob["pivot_px"][0] for ob in data["objects"]])
    xs = (source - (source[0] + source[-1]) / 2) * (h / 71)
    if design == "C4":
        # Thick pralines need room to pass their balance point before contact.
        xs *= 1.35
    ground = 0.014
    floor = b.box("Physics-only floor", (0, 0, ground - 0.10), (40, 40, 0.20), None, bevel=0)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.rigidbody.object_add()
    floor.rigid_body.type = "PASSIVE"
    floor.rigid_body.friction = 0.72
    floor.rigid_body.restitution = 0.015
    bodies = []
    initial = Quaternion((0, 0, 1), -math.pi / 2)
    for i, x in enumerate(xs):
        body = b.box(
            f"Contact envelope {i + 1}", (float(x), 0, ground + h / 2), (w, d, h), None, bevel=0
        )
        body.rotation_mode = "QUATERNION"
        body.rotation_quaternion = initial
        bpy.context.view_layer.objects.active = body
        bpy.ops.rigidbody.object_add()
        rb = body.rigid_body
        rb.type = "ACTIVE"
        rb.collision_shape = "BOX"
        rb.mass = 0.2
        rb.friction = 0.64 if design[0] != "P" else 0.78
        rb.restitution = 0.01
        rb.linear_damping = 0.18
        rb.angular_damping = 0.24
        rb.use_margin = True
        rb.collision_margin = 0.0005
        rb.use_deactivation = True
        rb.deactivate_linear_velocity = 0.025
        rb.deactivate_angular_velocity = 0.04
        bodies.append(body)
    world = scene.rigidbody_world
    world.substeps_per_frame = 36
    world.solver_iterations = 100
    world.point_cache.frame_start = 1
    world.point_cache.frame_end = data["frames"]
    # A short controlled initiating push; after release, every body is dynamic.
    first = bodies[0]
    first.rigid_body.kinematic = True
    first.rigid_body.keyframe_insert("kinematic", frame=1)
    first.rigid_body.keyframe_insert("kinematic", frame=20)
    first.rigid_body.kinematic = False
    first.rigid_body.keyframe_insert("kinematic", frame=21)
    push_scale = 1.6 if design == "C4" else 1.0
    for f, theta in [(1, 0), (14, 0), (16, 0.06), (18, 0.16), (20, 0.31)]:
        theta *= push_scale
        first.rotation_quaternion = Quaternion((0, 1, 0), theta) @ initial
        first.location = (
            xs[0] + d / 2 - d / 2 * math.cos(theta) + h / 2 * math.sin(theta),
            0,
            ground + d / 2 * math.sin(theta) + h / 2 * math.cos(theta),
        )
        first.keyframe_insert("location", frame=f)
        first.keyframe_insert("rotation_quaternion", frame=f)
    for ob in bodies:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR" if "kinematic" not in fc.data_path else "CONSTANT"
    poses = []
    angles = []
    for f in range(1, data["frames"] + 1):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        row = []
        aa = []
        for ob in bodies:
            mat = ob.evaluated_get(deps).matrix_world.copy()
            loc, quat, _ = mat.decompose()
            row.append((list(loc), list(quat)))
            aa.append(math.degrees(math.acos(max(-1, min(1, (quat @ Vector((0, 0, 1))).z)))))
        poses.append(row)
        angles.append(aa)
    final = np.array(angles[-1])
    fallen = [i + 1 for i, v in enumerate(final) if v > 35]
    standing = [i + 1 for i, v in enumerate(final) if v < 3]
    if fallen != [1, 2, 3, 4, 5] or standing != [6, 7, 8, 9]:
        raise ValueError(f"Cascade outcome invalid: {design}: {final.tolist()}")
    onsets = [next((f + 1 for f, row in enumerate(angles) if row[i] > 5), None) for i in range(9)]
    assert all(onsets[i] < onsets[i + 1] for i in range(4)), onsets
    # Quantize settled numerical jitter only; hold once all 5 positions stabilize.
    stable_from = None
    for f in range(60, len(poses) - 5):
        delta = max(
            np.max(np.abs(np.array(poses[f + j][i][0]) - np.array(poses[f][i][0])))
            for j in range(1, 6)
            for i in range(9)
        )
        qdelta = max(
            np.max(np.abs(np.array(poses[f + j][i][1]) - np.array(poses[f][i][1])))
            for j in range(1, 6)
            for i in range(9)
        )
        if delta < 0.0005 and qdelta < 0.0005:
            stable_from = f + 1
            for j in range(f + 1, len(poses)):
                poses[j] = poses[f]
            break
    # Ground support: BOX collision envelope corners may penetrate slightly under Bullet.
    min_z = 100
    for row in poses:
        for loc, quat in row:
            q = Quaternion(quat)
            for xx in (-w / 2, w / 2):
                for yy in (-d / 2, d / 2):
                    for zz in (-h / 2, h / 2):
                        min_z = min(min_z, (q @ Vector((xx, yy, zz)) + Vector(loc)).z)
    assert min_z > ground - 0.015, (design, min_z)
    bpy.ops.rigidbody.world_remove()
    for ob in bodies + [floor]:
        bpy.data.objects.remove(ob, do_unlink=True)
    scene.frame_set(1)
    return poses, {
        "object_count": 9,
        "fallen_final": fallen,
        "standing_final": standing,
        "motion": "Blender Bullet rigid-body simulation; initiating push then free dynamics",
        "collision_geometry": (
            "Conservative box envelopes including front relief; not detailed mesh contacts"
        ),
        "source_gap_position": 5,
        "source_order_preserved": True,
        "source_onsets": data["diagnostics"]["red_from"],
        "simulated_onsets_frame": onsets,
        "final_tilt_deg": final.tolist(),
        "settled_hold_from_frame": stable_from,
        "minimum_envelope_z": min_z,
        "ground_z": ground,
        "substeps_per_frame": 36,
        "solver_iterations": 100,
        "not_pixel_exact": True,
        "timing": (
            "Physical simulation in normalized scene units; does not replay source onset times"
        ),
        "collision_envelope_dimensions": [w, d, h],
        "initial_centres_x": xs.tolist(),
        "angles_deg": angles,
    }


def illumination(kind):
    # HDRI supplies reflections and illumination but cannot appear as an unrelated room.
    b.studio("farmland_overcast_2k.hdr" if kind in ("D4", "R3", "R4") else "art_studio_2k.hdr", 0.6)
    world = bpy.context.scene.world
    nt = world.node_tree
    n = nt.nodes
    links = nt.links
    bg = n.get("Background")
    out = n.get("World Output")
    ray = n.new("ShaderNodeLightPath")
    mix = n.new("ShaderNodeMixShader")
    flat = n.new("ShaderNodeBackground")
    flat.inputs["Color"].default_value = b.rgba((115, 123, 119))
    flat.inputs["Strength"].default_value = 0.4
    links.new(ray.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(bg.outputs[0], mix.inputs[1])
    links.new(flat.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    b.area("Tall side window", (-4, -3, 6), 750, 4, (0, 0, 0.7), (1, 0.9, 0.75))
    b.area("Cool room bounce", (3, 3, 4), 420, 3, (0, 0, 0.7), (0.76, 0.87, 1))
    if kind in ("R2", "D2"):
        # Move softbox reflections outside the task strip on water and polished stone.
        for name, position in [("Soft fill", (8, -9, 9)), ("Cool room bounce", (-8, -8, 6))]:
            light = bpy.data.objects[name]
            light.location = position
            light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()


def chain_scene(kind, data):
    poses, record = physics_chain(kind, data)
    a.contextual_scene(kind)
    w, d, h = a.DIMS[kind]
    for i in range(9):
        moving = b.root(f"Tracked object {i + 1}")
        moving.rotation_mode = "QUATERNION"
        visual = b.root(f"Detailed asset {i + 1}", (0, 0, 0), moving)
        if kind.startswith("D"):
            a.domino(kind, i, visual)
        elif kind.startswith("C"):
            a.chocolate(kind, i, visual)
        else:
            a.phone(kind, i, visual)
        visual.location.z = -h / 2
        for f, row in enumerate(poses, 1):
            moving.location = row[i][0]
            moving.rotation_quaternion = row[i][1]
            moving.keyframe_insert("location", frame=f)
            moving.keyframe_insert("rotation_quaternion", frame=f)
    # Broad three-quarter view makes layered fronts and object thickness visible.
    c = b.camera((-7.1, -13.5, 7.4), (0, 0.25, 0.54), 60)
    if kind == "D4":
        c.location = (-7.8, -14.2, 6.2)
    if kind == "C4":
        c.location = (-8.5, -16.5, 9.4)
    c.rotation_euler = (Vector((0, 0.25, 0.54)) - c.location).to_track_quat("-Z", "Y").to_euler()
    illumination(kind)
    return record


def path_data(data):
    src = np.asarray(data["xy_px"])
    _, indices = np.unique(np.round(src[:, 0], 1), return_index=True)
    fit = np.polynomial.Polynomial.fit(src[indices, 0], src[indices, 1], 6)
    error = float(np.abs(fit(src[:, 0]) - src[:, 1]).max())
    assert error <= 1.5
    cx = (src[:, 0].min() + src[:, 0].max()) / 2
    cy = (src[:, 1].min() + src[:, 1].max()) / 2
    xy = np.column_stack(((src[:, 0] - cx) * 0.045, -(fit(src[:, 0]) - cy) * 0.045))
    xs = np.linspace(src[:, 0].min() - 12, src[:, 0].max() + 12, 180)
    path = np.column_stack(((xs - cx) * 0.045, -(fit(xs) - cy) * 0.045))
    heading = -np.arctan(fit.deriv()(src[:, 0]))
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    return xy, path, heading, distances, error


def camera_dolly(parent, m):
    b.box("Dolly chassis", (0, 0, 0.27), (1.15, 0.76, 0.13), m["black"], parent, 0.035)
    b.box(
        "Operator platform",
        (-0.2, 0, 0.36),
        (0.85, 0.66, 0.04),
        b.pbr("Metal007", (91, 99, 96), 4),
        parent,
    )
    for x in (-0.43, 0.43):
        for y in (-0.41, 0.41):
            b.wheel(parent, x, y, 0.13, m)
    b.cyl("Hydraulic pedestal", (0, 0, 0.63), 0.09, 0.57, m["steel"], parent)
    b.cyl("Pedestal collar", (0, 0, 0.46), 0.14, 0.08, m["black"], parent)
    b.box("Fluid head", (0, 0, 0.96), (0.24, 0.26, 0.16), m["black"], parent, 0.035)
    b.box("Cinema camera body", (0.02, 0, 1.19), (0.46, 0.36, 0.34), m["black"], parent, 0.025)
    b.box("Camera side battery", (-0.29, 0, 1.2), (0.14, 0.32, 0.3), m["black"], parent, 0.02)
    for j in range(7):
        b.box(
            "Camera cooling slot",
            (-0.04 + j * 0.043, -0.188, 1.18),
            (0.014, 0.01, 0.13),
            m["steel"],
            parent,
            0.003,
        )
    for x, r in [(0.31, 0.14), (0.43, 0.155), (0.51, 0.13)]:
        b.cyl("Cinema lens barrel", (x, 0, 1.2), r, 0.15, m["black"], parent, "X")
    for x in (0.34, 0.41, 0.46):
        b.cyl("Focus ring", (x, 0, 1.2), 0.162, 0.018, m["steel"], parent, "X")
    b.cyl(
        "Front lens glass",
        (0.596, 0, 1.2),
        0.12,
        0.01,
        b.mat("Cinema lens coating", (21, 57, 73), 0.07, 0.5),
        parent,
        "X",
    )
    b.box("Matte box", (0.64, 0, 1.2), (0.065, 0.41, 0.34), m["black"], parent, 0.02)
    b.box(
        "Matte box aperture",
        (0.678, 0, 1.2),
        (0.004, 0.29, 0.22),
        b.mat("Lens dark aperture", (5, 11, 14), 0.09, 0.3),
        parent,
    )
    b.tube(
        "Camera top handle",
        [(-0.15, 0, 1.38), (-0.15, 0, 1.49), (0.19, 0, 1.49), (0.19, 0, 1.38)],
        0.022,
        m["black"],
        parent,
    )
    b.box("Operator monitor", (-0.15, -0.27, 1.51), (0.34, 0.045, 0.2), m["black"], parent, 0.01)
    b.box(
        "Monitor display",
        (-0.15, -0.296, 1.51),
        (0.30, 0.004, 0.163),
        b.mat("Monitor image", (44, 103, 107), 0.27, emission=0.25),
        parent,
    )
    b.tube(
        "Attached camera cable",
        [(-0.22, 0.19, 1.25), (-0.38, 0.25, 1.08), (-0.31, 0.26, 0.97), (-0.05, 0.19, 1.05)],
        0.012,
        m["black"],
        parent,
    )
    b.text("Camera maker mark", "CINEMA", (0.02, -0.195, 1.29), 0.035, m["white"], parent, "XZ")


def pool_cleaner(parent, m):
    shell = b.mat("Pool cleaner blue shell", (35, 137, 162), 0.24)
    b.box("Cleaner chassis", (0, 0, 0.23), (1.03, 0.74, 0.31), shell, parent, 0.10)
    b.box("Filter cover", (-0.03, 0, 0.43), (0.70, 0.53, 0.11), m["white"], parent, 0.05)
    for j in range(9):
        b.box(
            "Filter vent",
            (-0.28 + j * 0.064, 0, 0.49),
            (0.025, 0.37, 0.007),
            m["black"],
            parent,
            0.003,
        )
    for y in (-0.37, 0.37):
        for x in (-0.37, 0, 0.37):
            b.wheel(parent, x, y, 0.15, m)
        for z in (0.015, 0.285):
            b.box("Rubber track band", (0, y, z), (0.75, 0.135, 0.035), m["black"], parent, 0.005)
        for j in range(15):
            tread = b.root("Moving track cleat", (0, y, 0), parent)
            b.box("Track tread", (0, 0, 0), (0.04, 0.145, 0.031), m["black"], tread, 0.005)
            b.ANIM.append((tread, "track", j / 15))
    b.cyl("Front scrubbing roller", (0.46, 0, 0.13), 0.115, 0.70, m["blue"], parent, "Y")
    for j in range(12):
        y = -0.32 + j * 0.058
        b.torus("Scrubber rubber rib", (0.46, y, 0.13), 0.106, 0.012, m["white"], parent, "Y")
    b.tube(
        "Carry handle",
        [(-0.22, -0.22, 0.44), (-0.22, -0.22, 0.62), (-0.22, 0.22, 0.62), (-0.22, 0.22, 0.44)],
        0.028,
        m["black"],
        parent,
    )
    b.cyl(
        "Status LED",
        (0.25, -0.12, 0.498),
        0.025,
        0.01,
        b.mat("Cleaner green LED", (82, 186, 137), 0.3, emission=0.4),
        parent,
    )


def sweeper(parent, m):
    orange = b.mat("Municipal orange enamel", (201, 99, 29), 0.29)
    b.box("Sweeper chassis", (0, 0, 0.25), (1.24, 0.67, 0.22), m["black"], parent, 0.04)
    b.box("Waste hopper", (-0.31, 0, 0.59), (0.62, 0.65, 0.62), orange, parent, 0.055)
    b.box("Hopper top", (-0.31, 0, 0.92), (0.67, 0.68, 0.07), m["pale"], parent, 0.02)
    b.box("Driver cabin", (0.30, 0, 0.62), (0.52, 0.60, 0.62), orange, parent, 0.05)
    glass = b.mat("Cab windshield glass", (38, 70, 76), 0.13, 0.3)
    b.box("Front windshield", (0.569, 0, 0.73), (0.015, 0.50, 0.37), glass, parent, 0.009)
    for y in (-0.309, 0.309):
        b.box("Side cab glass", (0.31, y, 0.73), (0.39, 0.012, 0.37), glass, parent, 0.02)
        b.box("Cab door pillar", (0.27, y, 0.71), (0.023, 0.026, 0.42), orange, parent, 0.006)
        b.box(
            "Door handle", (0.15, y * 1.04, 0.48), (0.105, 0.02, 0.018), m["black"], parent, 0.005
        )
        b.tube(
            "Wing mirror bracket",
            [(0.51, y, 0.88), (0.60, y * 1.32, 0.88)],
            0.016,
            m["black"],
            parent,
        )
        b.box("Wing mirror", (0.60, y * 1.38, 0.84), (0.06, 0.06, 0.14), m["black"], parent, 0.015)
    b.box("Cab roof", (0.28, 0, 0.96), (0.62, 0.68, 0.075), m["white"], parent, 0.025)
    b.cyl(
        "Amber beacon",
        (0.15, 0, 1.05),
        0.055,
        0.09,
        b.mat("Amber beacon lens", (235, 148, 37), 0.22, emission=0.3),
        parent,
    )
    for x in (-0.4, 0.37):
        for y in (-0.37, 0.37):
            b.wheel(parent, x, y, 0.18, m)
    for side in (-1, 1):
        brush = b.root("Rotating sweeper brush", (0.62, side * 0.40, 0.075), parent)
        b.cyl("Brush hub", (0, 0, 0.075), 0.125, 0.04, m["steel"], brush)
        for ang in np.linspace(0, 2 * math.pi, 34, endpoint=False):
            b.tube(
                "Sweeper bristles",
                [
                    (0.105 * math.cos(ang), 0.105 * math.sin(ang), 0.07),
                    (0.23 * math.cos(ang), 0.23 * math.sin(ang), -0.025),
                ],
                0.013,
                m["black"],
                brush,
            )
        b.ANIM.append((brush, "brush", side))
    for y in (-0.21, 0.21):
        b.box("Headlamp", (0.592, y, 0.46), (0.024, 0.11, 0.07), m["white"], parent, 0.01)
    b.text(
        "Municipal fleet lettering",
        "CITY / 07",
        (-0.32, -0.337, 0.66),
        0.068,
        m["white"],
        parent,
        "XZ",
    )
    for j in range(6):
        b.box(
            "Hopper ventilation",
            (-0.5 + j * 0.075, -0.337, 0.46),
            (0.028, 0.012, 0.10),
            m["black"],
            parent,
            0.003,
        )


def narrowboat(parent, m):
    hull = b.mat("Narrowboat navy hull", (24, 50, 68), 0.3)
    green = b.mat("Canal green cabin", (48, 87, 69), 0.32)
    outline = [
        (-0.99, -0.27),
        (0.80, -0.27),
        (1.03, -0.12),
        (1.10, 0),
        (1.03, 0.12),
        (0.80, 0.27),
        (-0.99, 0.27),
    ]
    verts = [(x, y, z) for z in (0.015, 0.29) for x, y in outline]
    n = len(outline)
    boat = b.mesh(
        "Shaped narrowboat hull",
        verts,
        [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)],
        hull,
        parent,
    )
    a.bevel(boat, 0.025)
    b.box("Cabin walls", (-0.08, 0, 0.47), (1.52, 0.46, 0.43), green, parent, 0.035)
    b.box("Cream cabin roof", (-0.08, 0, 0.71), (1.62, 0.51, 0.055), m["pale"], parent, 0.025)
    brass = b.mat("Boat brass trim", (181, 137, 62), 0.25, 0.8)
    for side in (-1, 1):
        for x in (-0.61, -0.22, 0.20, 0.54):
            a.rounded(
                "Window brass frame",
                (x, side * 0.239, 0.49),
                (0.24, 0.012, 0.225),
                brass,
                parent,
                0.035,
            )
            a.rounded(
                "Cabin window glass",
                (x, side * 0.247, 0.49),
                (0.207, 0.008, 0.19),
                m["glass"],
                parent,
                0.025,
            )
        b.tube(
            "Hull rubbing strip",
            [(-0.95, side * 0.274, 0.21), (0.79, side * 0.274, 0.21), (1.00, side * 0.125, 0.21)],
            0.017,
            m["pale"],
            parent,
        )
        for x in (-0.75, 0.53):
            b.torus("Rope fender", (x, side * 0.304, 0.2), 0.061, 0.020, m["black"], parent, "Y")
    for x in (-0.51, 0.02, 0.48):
        b.cyl("Roof mushroom vent", (x, 0, 0.77), 0.065, 0.047, brass, parent)
        b.sphere("Vent domed cap", (x, 0, 0.8), 0.075, brass, parent, (1, 1, 0.26))
    b.cyl("Stove chimney", (-0.70, 0.11, 0.86), 0.037, 0.25, m["black"], parent)
    b.box("Bow well deck", (0.86, 0, 0.306), (0.3, 0.38, 0.025), m["wood"], parent)
    b.tube(
        "Stern tiller", [(-0.88, 0, 0.36), (-0.88, 0, 0.59), (-0.65, 0, 0.59)], 0.022, brass, parent
    )
    b.text("Canal boat name", "WILLOW", (-0.10, -0.248, 0.33), 0.055, m["white"], parent, "XZ")


def route_scene(kind, data):
    xy, path, heading, distances, error = path_data(data)
    support_extension = 0.0
    if kind in ("R1", "R3", "R4"):
        # Extend the supporting environment beyond the tracked centre's travel.
        # The long hull, wheelbase and brushes must remain supported at both ends.
        support_extension = 1.6
        start_direction = np.array([math.cos(heading[0]), math.sin(heading[0])])
        end_direction = np.array([math.cos(heading[-1]), math.sin(heading[-1])])
        interior = path[(path[:, 0] > xy[0, 0]) & (path[:, 0] < xy[-1, 0])]
        path = np.vstack(
            (
                xy[0] + np.outer(np.linspace(-support_extension, 0, 33), start_direction),
                interior,
                xy[-1] + np.outer(np.linspace(0, support_extension, 33), end_direction),
            )
        )
    m = b.common_mats()
    p = b.root("Tracked route subject")
    z = 0.02
    if kind == "R1":
        b.box(
            "Film studio floor",
            (0, 0, -0.15),
            (18, 15, 0.3),
            b.pbr("Concrete048", (112, 118, 116), 0.5),
        )
        for side in (-1, 1):
            b.tube("Curved dolly rail", b.offset_path(path, side * 0.41, 0.06), 0.045, m["steel"])
        for j in range(0, len(path), 9):
            loc = path[j]
            dv = np.gradient(path, axis=0)[j]
            ob = b.box("Track cross tie", (loc[0], loc[1], 0.018), (0.07, 1.1, 0.035), m["black"])
            ob.rotation_euler.z = math.atan2(dv[1], dv[0])
        camera_dolly(p, m)
        z = 0.045
        for x in (-4.6, 4.4):
            for yy in (1.7, 3.1):
                b.box("Flight case", (x, yy, 0.36), (1, 0.75, 0.72), m["black"], bevel=0.04)
            for yy in (1.4, 2, 2.8):
                b.box("Flightcase aluminium edge", (x, yy, 0.75), (1.02, 0.035, 0.03), m["steel"])
        b.box(
            "Studio backdrop",
            (0, 4.8, 2.3),
            (18, 0.15, 4.6),
            b.mat("Charcoal studio wall", (48, 57, 62), 0.85),
        )
        b.tube(
            "Coiled studio cable",
            [
                (-3.9 + 0.65 * math.cos(t), -2.0 + 0.25 * math.sin(t), 0.03)
                for t in np.linspace(0, 6 * math.pi, 180)
            ],
            0.016,
            m["black"],
        )
    elif kind == "R2":
        grout = b.mat("Pool tile grout", (128, 177, 176), 0.8)
        b.box("Pool floor", (0, 0, -0.14), (17, 12, 0.28), grout)
        colors = [(126, 185, 184), (93, 160, 170), (153, 199, 193), (118, 179, 184)]
        # One mesh per colour keeps the tiled surface inexpensive to render.
        for colorid, col in enumerate(colors):
            verts = []
            faces = []
            for i in range(-18, 19):
                for j in range(-12, 13):
                    if (i * 7 + j * 3) % 4 != colorid:
                        continue
                    x = i * 0.4
                    y = j * 0.4
                    n = len(verts)
                    verts.extend(
                        [
                            (x - 0.191, y - 0.191, 0.003),
                            (x + 0.191, y - 0.191, 0.003),
                            (x + 0.191, y + 0.191, 0.003),
                            (x - 0.191, y + 0.191, 0.003),
                        ]
                    )
                    faces.append((n, n + 1, n + 2, n + 3))
            b.mesh("Glazed pool mosaic", verts, faces, b.mat(f"Pool mosaic {colorid}", col, 0.26))
        b.ribbon(
            "Curved dark mosaic route",
            path,
            0.80,
            0.008,
            b.mat("Deep blue mosaic band", (48, 106, 129), 0.3),
        )
        for j in range(0, len(path), 4):
            pp = path[j]
            ob = b.box(
                "Route mosaic grout", (pp[0], pp[1], 0.012), (0.008, 0.80, 0.004), grout, bevel=0
            )
            dv = np.gradient(path, axis=0)[j]
            ob.rotation_euler.z = math.atan2(dv[1], dv[0])
        pool_cleaner(p, m)
        water = a.surface("Pool water surface", (190, 229, 230), 0.10, 4, 0.08, transmission=1)
        water.node_tree.nodes.get("Principled BSDF").inputs["IOR"].default_value = 1.333
        # Thin real surface with gently varying normals; no opaque water slab.
        b.mesh(
            "Water surface",
            [(-8, -6, 1.2), (8, -6, 1.2), (8, 6, 1.2), (-8, 6, 1.2)],
            [(0, 1, 2, 3)],
            water,
        )
        b.box("Pool far wall", (0, 4.4, 0.55), (17, 0.23, 1.1), grout)
        b.box("Pool coping", (0, 4.4, 1.18), (17, 0.55, 0.15), m["pale"])
    elif kind == "R3":
        b.box(
            "Urban model base",
            (0, 0, -0.14),
            (18, 13, 0.28),
            b.pbr("Concrete033", (146, 145, 129), 0.5),
        )
        b.ribbon("Sweeper asphalt lane", path, 2.1, 0.017, b.pbr("Asphalt033", (67, 72, 70), 1.2))
        for side in (-1, 1):
            b.tube(
                "Curved concrete curb", b.offset_path(path, side * 1.07, 0.075), 0.073, m["pale"]
            )
        sweeper(p, m)
        for x, y in [(-3.5, 2.8), (0, 2.8), (3.5, 2.8)]:
            b.box(
                "Miniature street planter",
                (x, y, 0.22),
                (0.8, 0.7, 0.44),
                b.pbr("Concrete048", (135, 143, 132), 1.3),
            )
            a.plant((x, y, 0.42), 0.62)
        for x in (-4.5, 4.5):
            b.cyl("Street bollard", (x, -1.9, 0.32), 0.085, 0.64, m["black"])
            b.cyl("Bollard reflective band", (x, -1.9, 0.5), 0.089, 0.07, m["white"])
        for j in range(7):
            ob = b.box(
                "Fallen roadside leaf",
                (-2.8 + j * 0.78, -1.55 + random.random() * 0.25, 0.025),
                (0.12, 0.055, 0.004),
                b.mat("Dry leaf", (144, 110, 49), 0.8),
                bevel=0.02,
            )
            ob.rotation_euler.z = random.random() * 6
    else:
        b.box(
            "Landscaped canal ground",
            (0, 0, -0.15),
            (18, 13, 0.3),
            b.pbr("Grass004", (74, 104, 56), 1.2),
        )
        water = a.surface("Canal green water", (45, 91, 80), 0.17, 12, 0.09, metal=0.2)
        b.ribbon("Winding canal water", path, 1.7, 0.045, water)
        for side in (-1, 1):
            b.tube(
                "Stone canal coping",
                b.offset_path(path, side * 0.89, 0.10),
                0.105,
                b.pbr("Concrete034", (144, 138, 113), 1),
            )
        narrowboat(p, m)
        z = 0.037
        for x, y in [(-3.2, 2.6), (2.8, 2.3), (4.7, -2.3)]:
            for j in range(8):
                xx = x + random.uniform(-0.28, 0.28)
                yy = y + random.uniform(-0.22, 0.22)
                b.tube(
                    "Canal reed",
                    [(xx, yy, 0.01), (xx + 0.03, yy, 0.4 + random.random() * 0.35)],
                    0.01,
                    m["green"],
                )
        for x in (-3.0, 2.6):
            for j in range(6):
                b.box(
                    "Towpath boardwalk plank",
                    (x, 2.0 + j * 0.11, 0.08),
                    (1.5, 0.10, 0.08),
                    m["wood"],
                    bevel=0.01,
                )
            for xx in (x - 0.6, x + 0.6):
                b.cyl("Mooring post", (xx, 1.7, 0.26), 0.065, 0.52, m["wood"])
        # Attached local wake, restrained enough not to look like a second path.
        wake = b.mat("Subtle boat wake", (112, 151, 129), 0.24)
        for side in (-1, 1):
            b.tube(
                "Bow ripple",
                [
                    (0.8, side * 0.28, 0.022),
                    (0.4, side * 0.36, 0.022),
                    (-0.1, side * 0.42, 0.022),
                    (-0.6, side * 0.47, 0.022),
                ],
                0.009,
                wake,
                p,
            )
    support_clearance = None
    if support_extension:
        bpy.context.view_layer.update()
        footprint_radius = max(
            np.linalg.norm(np.asarray(ob.matrix_world @ Vector(corner))[:2])
            for ob in p.children_recursive
            if ob.type in {"MESH", "CURVE", "FONT"}
            for corner in ob.bound_box
        )
        support_clearance = (
            min(
                np.min((xy - path[0]) @ start_direction),
                np.min((path[-1] - xy) @ end_direction),
            )
            - footprint_radius
        )
        assert support_clearance > 0.05, (kind, "Subject extends past support", support_clearance)
    b.camera((2.5, -9.6, 10.8), (0, 0, 0.25), 45 if support_extension else 49)
    illumination(kind)
    for f, (pos, yaw, distance) in enumerate(zip(xy, heading, distances), 1):
        p.location = (pos[0], pos[1], z)
        p.rotation_euler.z = float(yaw)
        p.keyframe_insert("location", frame=f)
        p.keyframe_insert("rotation_euler", frame=f)
        for ob, mode, value in b.ANIM:
            if mode == "wheel":
                ob.rotation_euler.y = float(distance / value)
            elif mode == "brush":
                ob.rotation_euler.z = float(distance * 8 * value)
            elif mode == "track":
                # Continuous rounded rectangular belt path, driven by travel distance.
                t = (float(distance) + value * 2.1) % 2.1
                if t < 0.75:
                    xx = -0.375 + t
                    zz = 0.012
                elif t < 1.05:
                    ang = (t - 0.75) / 0.30 * math.pi - math.pi / 2
                    xx = 0.375 + 0.135 * math.cos(ang)
                    zz = 0.147 + 0.135 * math.sin(ang)
                elif t < 1.8:
                    xx = 0.375 - (t - 1.05)
                    zz = 0.282
                else:
                    ang = (t - 1.8) / 0.30 * math.pi + math.pi / 2
                    xx = -0.375 + 0.135 * math.cos(ang)
                    zz = 0.147 + 0.135 * math.sin(ang)
                ob.location.x = xx
                ob.location.z = zz
                ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
    return {
        "world_xy": xy.tolist(),
        "source_xy": data["xy_px"],
        "object_count": 1,
        "smoothing_max_error_source_px": error,
        "support_end_extension_world": support_extension,
        "minimum_end_support_clearance_world": support_clearance,
        "motion": "Measured route replay with articulated object mechanisms",
        "not_pixel_exact": True,
        "subject": "Tracked route subject",
    }


def configure(args, data):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.use_animated_seed = False
    scene.cycles.adaptive_threshold = 0.035
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.render.resolution_x = args.size
    scene.render.resolution_y = round(args.size * 0.625 / 2) * 2
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.fps = round(data["fps"])
    scene.frame_start = 1
    scene.frame_end = data["frames"]
    devices = []
    if args.device != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ["METAL"] if args.device == "metal" else ["OPTIX", "CUDA"]:
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                for dev in prefs.devices:
                    dev.use = dev.type != "CPU"
                devices = [dev.name for dev in prefs.devices if dev.use]
                if devices:
                    scene.cycles.device = "GPU"
                    if backend == "OPTIX":
                        scene.cycles.denoiser = "OPTIX"
                    break
            except Exception:
                pass
        if not devices:
            raise RuntimeError("Requested GPU unavailable")
    return scene, devices


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True, choices=a.TITLES)
    ap.add_argument("--motion", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--assets", type=Path, required=True)
    ap.add_argument("--size", type=int, default=1280)
    ap.add_argument("--samples", type=int, default=40)
    ap.add_argument("--device", default="metal", choices=["metal", "gpu", "cpu"])
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--physics-only", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    b.ASSETS = args.assets
    random.seed(19017)
    family = "O-32" if args.id.startswith("R") else "O-24"
    data = json.loads(args.motion.read_text())[family]
    scene, devices = configure(args, data)
    started = time.time()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.physics_only:
        _, record = physics_chain(args.id, data)
        (args.out / "physics.json").write_text(json.dumps(record, indent=2))
        print(json.dumps(record))
        return
    record = route_scene(args.id, data) if family == "O-32" else chain_scene(args.id, data)
    for ob in scene.objects:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    sha = hashlib.sha256()
    for name in ("render_v2.py", "v2_assets.py", "render_designs.py"):
        sha.update(Path(__file__).with_name(name).read_bytes())
    metadata = {
        "id": args.id,
        "title": a.TITLES[args.id],
        "schema": "design-preview/v2",
        "family": family,
        "source_sample": data["sample"],
        "source": data["source"],
        "source_frames": data["frames"],
        "fps": data["fps"],
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "renderer": bpy.app.version_string,
        "engine": "CYCLES",
        "samples": args.samples,
        "denoiser": scene.cycles.denoiser,
        "devices": devices or ["CPU"],
        "release_certified": False,
        "motion_validation": record,
        "source_code_sha256": sha.hexdigest(),
        "camera": {
            "matrix_world": [list(row) for row in scene.camera.matrix_world],
            "lens": scene.camera.data.lens,
        },
        "description": a.DETAILS[args.id],
    }
    (args.out / "frames").mkdir(exist_ok=True)
    (args.out / "render.json").write_text(json.dumps(metadata, indent=2))
    frames = (
        [1, round(data["frames"] * 0.45), data["frames"]]
        if args.probe
        else range(1, data["frames"] + 1)
    )
    animated = [ob for ob in scene.objects if ob.animation_data]
    cache = {}
    reused = 0
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = str(args.out / "frames" / f"frame_{f:04d}.png")
        pose = tuple(
            tuple(
                round(float(v), 6)
                for v in (*ob.location, *ob.rotation_euler, *ob.rotation_quaternion, *ob.scale)
            )
            for ob in animated
        )
        if not Path(scene.render.filepath).exists():
            if pose in cache:
                shutil.copy2(cache[pose], scene.render.filepath)
                reused += 1
            else:
                bpy.ops.render.render(write_still=True)
        cache[pose] = scene.render.filepath
        print(f"V2_FRAME {args.id} {f}/{data['frames']}", flush=True)
    # Separate first-frame detail image for appreciating small asset features.
    scene.frame_set(1)
    cam = scene.camera
    oldloc = cam.location.copy()
    oldrot = cam.rotation_euler.copy()
    oldlens = cam.data.lens
    if family == "O-24":
        target = scene.objects["Tracked object 2"].location.copy()
        cam.location = target + Vector((-3.1, -3.6, 1.55))
        cam.data.lens = 55
    else:
        target = scene.objects["Tracked route subject"].location.copy() + Vector((0, 0, 0.45))
        cam.location = target + Vector((2.7, -3.5, 2.6))
        cam.data.lens = 56
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(args.out / "detail.png")
    if not Path(scene.render.filepath).exists():
        bpy.ops.render.render(write_still=True)
    cam.location = oldloc
    cam.rotation_euler = oldrot
    cam.data.lens = oldlens
    metadata.update(
        status="probe" if args.probe else "frames_complete",
        elapsed_s=time.time() - started,
        identical_pose_frames_reused=reused,
    )
    (args.out / "render.json").write_text(json.dumps(metadata, indent=2))
    print(f"V2_COMPLETE {args.id} {metadata['elapsed_s']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
