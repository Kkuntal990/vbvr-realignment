#!/usr/bin/env python3
"""Detailed physical O-24/O-23 toppling with source-count and stop-outcome gates.

Run only inside the campaign namespace. Source identities, order, relative initial
spacings (O-24), graph membership and gap-stop answer are protected. Source 2D
rotations are replaced by untethered Bullet contacts. Native frame count/rate are
retained, but onset times and the presentation camera change. Outcome gates fail closed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/design_previews"))
import render_designs as b  # noqa: E402
import render_v2 as v2  # noqa: E402
import v2_assets as a  # noqa: E402

DIMS = {
    "book": (1.02, 0.26, 1.60),
    "soap_bar": (0.80, 0.28, 1.60),
    "timber": (0.76, 0.27, 1.60),
    "standing_tile": (0.94, 0.23, 1.60),
    "wafer": (0.49, 0.346, 1.60),
}
COLORS = [(37, 79, 98), (145, 56, 42), (82, 101, 71), (174, 128, 53), (88, 66, 103)]


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def source_contract(plan):
    """One source plugin identity per physical item, not one actor per colour phase."""
    state = json.loads(Path(plan["state"]).read_text())
    if state["family"] == "O-23":
        path = Path(plan["state"]).with_name("toppling_contract.json")
        branch = json.loads(path.read_text())
        if branch.get("source_video_sha256") != state["source_sha256"]:
            raise ValueError("O-23 physical identity contract belongs to a different source")
        identities = branch["identities"]
        return {
            "family": "O-23",
            "sample": state["sample"],
            "frames": state["frames"],
            "fps": state["fps"],
            "source": state["source"],
            "source_video_sha256": state["source_sha256"],
            "object_count": len(identities),
            "branch": branch,
            "fallen_expected": [i + 1 for i, item in enumerate(identities) if item["fallen"]],
            "standing_expected": [i + 1 for i, item in enumerate(identities) if not item["fallen"]],
        }
    if state["family"] != "O-24":
        raise ValueError("Physical toppling supports recovered O-24 or O-23 sources only")
    plugin = state.get("plugin", {})
    if plugin.get("name") != "domino_chain":
        raise ValueError("O-24 rigid identity recovery is required")
    rects = np.asarray(plugin["outer_rects_edge"], float)
    n = int(plugin["dominoes"])
    onsets = plugin["red_from"]
    fallen = [i + 1 for i, frame in enumerate(onsets) if frame is not None]
    standing = [i + 1 for i in range(n) if i + 1 not in fallen]
    if len(rects) != n or not fallen or not standing or fallen != list(range(1, len(fallen) + 1)):
        raise ValueError("Source must contain one unbroken prefix cascade and one stopping gap")
    height = float(np.median(rects[:, 3] - rects[:, 1]))
    centres = (rects[:, 0] + rects[:, 2]) / 2
    if not np.all(np.diff(centres) > 0):
        raise ValueError("Recovered source order is inconsistent")
    stop = len(fallen)
    if centres[stop] - centres[stop - 1] <= height:
        raise ValueError("Recovered stopping gap does not exceed a source piece height")
    return {
        "family": state["family"],
        "sample": state["sample"],
        "frames": state["frames"],
        "fps": state["fps"],
        "source": state["source"],
        "source_video_sha256": state["source_sha256"],
        "source_state_sha256": hashlib.sha256(Path(plan["state"]).read_bytes()).hexdigest(),
        "object_count": n,
        "centres_px": centres.tolist(),
        "height_px": height,
        "source_rects": rects.tolist(),
        "source_onsets": onsets,
        "fallen_expected": fallen,
        "standing_expected": standing,
        "stop_identity": stop,
    }


def layout(kind, contract):
    """Convert schematic branches into one physical contact graph with actual gaps."""
    w, d, h = DIMS[kind]
    if contract["family"] == "O-24":
        centres = np.asarray(contract["centres_px"])
        xs = (centres - (centres[0] + centres[-1]) / 2) * h / contract["height_px"]
        positions = np.c_[xs, np.zeros(len(xs))]
        return positions, [-math.pi / 2] * len(xs), [(i, i + 1) for i in range(len(xs) - 1)]
    branch = contract["branch"]
    counts = branch["group_counts"]
    n_trunk = counts["T"] + 1
    spacing = 0.55 * h
    positions = [[0, -0.5 - i * spacing] for i in range(n_trunk)]
    yaws = [math.pi] * n_trunk
    edges = [(i, i + 1) for i in range(n_trunk - 1)]
    labels = [row["label"] for row in branch["identities"]]
    fallen = set(branch["fallen_labels"])
    for group, sign in [("A", -1), ("B", 1)]:
        direction = np.array([sign * math.sin(math.radians(35)), -math.cos(math.radians(35))])
        half_separation = max(
            w * 0.53, (w * math.cos(math.radians(35)) + d * math.sin(math.radians(35))) / 2 + 0.012
        )
        point = np.array([sign * half_separation, positions[n_trunk - 1][1] - 0.55 * h])
        predecessor = n_trunk - 1
        for ordinal in range(1, counts[group] + 1):
            if ordinal > 1:
                previous = f"{group}{ordinal - 1}"
                current = f"{group}{ordinal}"
                distance = 1.45 * h if previous in fallen and current not in fallen else spacing
                point = point + direction * distance
            index = len(positions)
            if labels[index] != f"{group}{ordinal}":
                raise ValueError("Branch identity contract has unexpected ordering")
            positions.append(point.tolist())
            yaws.append(math.pi + sign * math.radians(35))
            edges.append((predecessor, index))
            predecessor = index
    return np.asarray(positions), yaws, edges


def simulate(kind, contract):
    """Simulate free rigid pieces with one brief, explicit initiating push."""
    scene = bpy.context.scene
    w, d, h = DIMS[kind]
    positions, yaws, edges = layout(kind, contract)
    ground = 0.012
    floor = b.box("Physics floor", (0, 0, ground - 0.10), (40, 40, 0.20), None, bevel=0)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.rigidbody.object_add()
    floor.rigid_body.type = "PASSIVE"
    floor.rigid_body.friction = 0.76
    floor.rigid_body.restitution = 0.005
    bodies = []
    initial = Quaternion((0, 0, 1), yaws[0])
    for i, (x, y) in enumerate(positions):
        body = b.box(
            f"Collision envelope {i + 1}",
            (float(x), float(y), ground + h / 2),
            (w, d, h),
            None,
            bevel=0,
        )
        body.rotation_mode = "QUATERNION"
        body.rotation_quaternion = Quaternion((0, 0, 1), yaws[i])
        bpy.context.view_layer.objects.active = body
        bpy.ops.rigidbody.object_add()
        rb = body.rigid_body
        rb.type = "ACTIVE"
        rb.collision_shape = "BOX"
        rb.mass = 0.20
        rb.friction = 0.70
        rb.restitution = 0.005
        rb.linear_damping = 0.18
        rb.angular_damping = 0.24
        rb.use_margin = True
        rb.collision_margin = 0.0005
        rb.use_deactivation = True
        rb.deactivate_linear_velocity = 0.025
        rb.deactivate_angular_velocity = 0.04
        bodies.append(body)
    world = scene.rigidbody_world
    world.substeps_per_frame = 48
    world.solver_iterations = 100
    world.point_cache.frame_start = 1
    world.point_cache.frame_end = contract["frames"]
    if contract["family"] == "O-23":
        world.time_scale = 1.4
    first = bodies[0]
    shift = -8 if contract["family"] == "O-23" else 0
    first.rigid_body.kinematic = True
    for frame in [1, 20 + shift]:
        first.rigid_body.keyframe_insert("kinematic", frame=frame)
    first.rigid_body.kinematic = False
    first.rigid_body.keyframe_insert("kinematic", frame=21 + shift)
    direction = np.array([-math.sin(yaws[0]), math.cos(yaws[0])])
    axis = Vector((-direction[1], direction[0], 0))
    for frame, theta in [(1, 0), (14, 0), (16, 0.06), (18, 0.16), (20, 0.34)]:
        frame = max(1, frame + shift)
        first.rotation_quaternion = Quaternion(axis, theta) @ initial
        xy = positions[0] + direction * (d / 2 - d / 2 * math.cos(theta) + h / 2 * math.sin(theta))
        first.location = (
            float(xy[0]),
            float(xy[1]),
            ground + d / 2 * math.sin(theta) + h / 2 * math.cos(theta),
        )
        first.keyframe_insert("location", frame=frame)
        first.keyframe_insert("rotation_quaternion", frame=frame)
    for ob in bodies:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT" if "kinematic" in fc.data_path else "LINEAR"
    poses, angles = [], []
    minimum_z = float("inf")
    for frame in range(1, contract["frames"] + 1):
        scene.frame_set(frame)
        deps = bpy.context.evaluated_depsgraph_get()
        row, tilt = [], []
        for ob in bodies:
            loc, quat, _ = ob.evaluated_get(deps).matrix_world.decompose()
            row.append((list(loc), list(quat)))
            tilt.append(math.degrees(math.acos(np.clip((quat @ Vector((0, 0, 1))).z, -1, 1))))
            for x in [-w / 2, w / 2]:
                for y in [-d / 2, d / 2]:
                    for z in [-h / 2, h / 2]:
                        minimum_z = min(minimum_z, (quat @ Vector((x, y, z)) + loc).z)
        poses.append(row)
        angles.append(tilt)
    final = np.asarray(angles[-1])
    fallen = [i + 1 for i, tilt in enumerate(final) if tilt > 35]
    standing = [i + 1 for i, tilt in enumerate(final) if tilt < 3]
    onsets = [
        next((f + 1 for f, row in enumerate(angles) if row[i] > 5), None)
        for i in range(len(bodies))
    ]
    errors = []
    if fallen != contract["fallen_expected"] or standing != contract["standing_expected"]:
        errors.append(
            f"Wrong cascade outcome: fallen={fallen}, standing={standing}, tilt={final.tolist()}"
        )
    active_edges = [(a, z) for a, z in edges if z + 1 in contract["fallen_expected"]]
    if any(
        onsets[a] is None or onsets[z] is None or onsets[a] >= onsets[z] for a, z in active_edges
    ):
        errors.append(f"Wrong causal onset order: {onsets}")
    if minimum_z < ground - 0.015:
        errors.append(f"Contact envelope penetrates support plane: minimum_z={minimum_z}")
    record = {
        "object_count": len(bodies),
        "fallen_final": fallen,
        "standing_final": standing,
        "simulated_onsets_frame": onsets,
        "final_tilt_deg": final.tolist(),
        "minimum_envelope_z": minimum_z,
        "ground_z": ground,
        "collision_envelope_dimensions": [w, d, h],
        "initial_centres_xy": positions.tolist(),
        "contact_graph_edges_zero_based": edges,
        "initial_yaws_rad": yaws,
        "simulation_time_scale": 1.4 if contract["family"] == "O-23" else 1.0,
        "motion": "Bullet rigid-body simulation; initiating push then free untethered dynamics",
        "collision_geometry": "Conservative BOX envelopes; detailed visual surfaces are separate",
        "substeps_per_frame": 48,
        "solver_iterations": 100,
        "source_order_preserved": not errors,
        "outcome_verified": not errors,
        "source_pixel_trajectory_replayed": False,
        "timing": (
            "Native duration/rate retained; physical contact timings replace source 2D rotation"
        ),
        "angles_deg": angles,
        "errors": errors,
    }
    bpy.ops.rigidbody.world_remove()
    for ob in bodies + [floor]:
        bpy.data.objects.remove(ob, do_unlink=True)
    scene.frame_set(1)
    if errors:
        raise RuntimeError(json.dumps(record))
    return poses, record


def number_mark(parent, index, w, d, h, material):
    b.text(
        "Small inventory impression",
        str(index + 1),
        (0, -d / 2 - 0.002, h * 0.16),
        0.10,
        material,
        parent,
        "XZ",
    )


def detailed_asset(kind, index, parent, identity=None):
    """Model construction, material and small-scale detail appropriate to each category."""
    w, d, h = DIMS[kind]
    cream = a.surface("Warm paper", (224, 215, 187), 0.86, 120, 0.12)
    dark = b.mat("Dark impressed mark", (48, 43, 35), 0.65)
    if kind == "book":
        cloth = a.surface(f"Woven book cloth {index % 5}", COLORS[index % 5], 0.73, 180, 0.18)
        ink = b.mat("Book foil", (213, 185, 114), 0.39, metal=0.25)
        b.box(
            "Individual page block",
            (0.012, 0, h / 2),
            (w - 0.06, d - 0.048, h - 0.06),
            cream,
            parent,
            0.006,
        )
        for y in [-d / 2 + 0.009, d / 2 - 0.009]:
            b.box("Separate hard cloth cover", (0, y, h / 2), (w, 0.018, h), cloth, parent, 0.009)
        b.box(
            "Rounded cloth spine", (-w / 2 + 0.019, 0, h / 2), (0.038, d, h), cloth, parent, 0.015
        )
        for z in np.linspace(0.055, h - 0.055, 45):
            b.box(
                "Fine page fore-edge",
                (w / 2 - 0.019, 0, float(z)),
                (0.002, d - 0.063, 0.002),
                dark,
                parent,
                0,
            )
        for z in [0.13, 0.24, h - 0.24, h - 0.13]:
            b.box(
                "Raised spine band",
                (-w / 2 - 0.001, 0, z),
                (0.009, d - 0.025, 0.025),
                cloth,
                parent,
                0.004,
            )
        for x in [-w * 0.42, w * 0.42]:
            b.box(
                "Inset jacket border",
                (x, -d / 2 - 0.001, h * 0.53),
                (0.008, 0.002, h * 0.70),
                ink,
                parent,
                0.001,
            )
        for z in [h * 0.18, h * 0.88]:
            b.box(
                "Inset jacket rule",
                (0, -d / 2 - 0.001, z),
                (w * 0.85, 0.002, 0.008),
                ink,
                parent,
                0.001,
            )
        title = [
            "FIELD\nNOTES",
            "THE\nORCHARD",
            "COLLECTED\nPOEMS",
            "COASTAL\nATLAS",
            "WILD\nGARDENS",
        ][index % 5]
        b.text(
            "Letterpress book title", title, (0, -d / 2 - 0.003, h * 0.64), 0.11, ink, parent, "XZ"
        )
        b.text(
            "Publisher imprint",
            "STUDIO EDITIONS",
            (0, -d / 2 - 0.003, h * 0.28),
            0.047,
            ink,
            parent,
            "XZ",
        )
        number_mark(parent, index, w, d, h, ink)
    elif kind == "soap_bar":
        color = [
            (191, 180, 130),
            (160, 181, 149),
            (204, 181, 165),
            (196, 187, 151),
            (171, 186, 177),
        ][index % 5]
        soap = a.surface(f"Hand-cut soap {index % 5}", color, 0.52, 65, 0.10)
        b.box("Flat-based cut soap", (0, 0, h / 2), (w, d, h), soap, parent, 0.035)
        for k in range(17):
            z = 0.11 + k * (h - 0.22) / 16
            b.box(
                "Fine wire-cut striation",
                (w / 2 - 0.006, 0, z),
                (0.008, d * 0.83, 0.0018),
                soap,
                parent,
                0,
            )
        b.box(
            "Shallow mould seam",
            (0, d / 2 - 0.001, h * 0.92),
            (w * 0.94, 0.004, 0.006),
            soap,
            parent,
            0.002,
        )
        b.cyl(
            "Maker seal impression",
            (0, -d / 2 - 0.001, h * 0.57),
            w * 0.24,
            0.002,
            a.surface("Pressed soap mark", (145, 149, 117), 0.66, 60, 0.04),
            parent,
            "Y",
            48,
        )
        b.text(
            "Soap maker lettering",
            "BOTANIC",
            (0, -d / 2 - 0.004, h * 0.57),
            0.070,
            dark,
            parent,
            "XZ",
        )
        b.text(
            "Soap maker subtitle",
            "HAND CUT",
            (0, -d / 2 - 0.004, h * 0.40),
            0.052,
            dark,
            parent,
            "XZ",
        )
        number_mark(parent, index, w, d, h, dark)
    elif kind == "timber":
        wood = a.wood(
            f"Planed offcut {index % 3}",
            [(158, 113, 67), (180, 140, 88), (142, 99, 56)][index % 3],
            axis=(7, 7, 0.25),
            rough=0.65,
        )
        b.box("Solid planed timber", (0, 0, h / 2), (w, d, h), wood, parent, 0.008)
        end = a.wood("Fresh end grain", (187, 153, 99), axis=(0.20, 6, 6), rough=0.77)
        b.box(
            "Upper cut end grain",
            (0, 0, h - 0.002),
            (w - 0.005, d - 0.005, 0.004),
            end,
            parent,
            0.002,
        )
        for z in np.linspace(0.03, h - 0.03, 28):
            b.box(
                "Saw marks on cut edge",
                (w / 2 - 0.001, 0, float(z)),
                (0.002, d * 0.90, 0.0018),
                wood,
                parent,
                0,
            )
        chalk = b.mat("Carpenter pencil", (67, 63, 54), 0.90)
        b.text(
            "Pencil stock annotation",
            f"{index + 1:02d}",
            (0, -d / 2 - 0.002, h * 0.48),
            0.15,
            chalk,
            parent,
            "XZ",
        )
    elif kind == "standing_tile":
        clay = a.surface("Unglazed stoneware body", (159, 115, 80), 0.85, 155, 0.32)
        glaze = a.surface(
            f"Studio glaze {index % 5}",
            [(36, 78, 101), (114, 150, 143), (200, 187, 151), (115, 100, 75), (143, 174, 171)][
                index % 5
            ],
            0.22,
            85,
            0.05,
        )
        b.box("Full ceramic sample body", (0, 0, h / 2), (w, d, h), clay, parent, 0.022)
        b.box(
            "Separate fired glaze face",
            (0, -d / 2 + 0.006, h / 2 + 0.012),
            (w - 0.038, 0.016, h - 0.065),
            glaze,
            parent,
            0.016,
        )
        # Raking-light edge lips and recessed back ridges expose actual tile construction.
        for x in [-w * 0.28, 0, w * 0.28]:
            b.box(
                "Back grip ridge",
                (x, d / 2 - 0.002, h / 2),
                (0.026, 0.005, h * 0.83),
                clay,
                parent,
                0.004,
            )
        number_mark(parent, index, w, d, h, b.mat("Ceramic oxide number", (213, 213, 183), 0.44))
    else:
        a.chocolate("C2", index, parent)
        number_mark(parent, index, w, d, h, b.mat("Cocoa maker imprint", (113, 72, 46), 0.50))
    if identity:
        group = identity["group"]
        color = {"START": (68, 121, 67), "T": (92, 95, 87), "A": (155, 54, 43), "B": (37, 83, 138)}[
            group
        ]
        pigment = a.surface(
            f"Branch material {kind} {group}",
            color,
            0.22 if kind == "standing_tile" else 0.65,
            100,
            0.10,
        )
        for ob in parent.children:
            if ob.type == "FONT" and ob.name.startswith(("Small inventory", "Pencil stock")):
                ob.data.body = identity["label"]
            if ob.type == "MESH":
                for slot in ob.material_slots:
                    if slot.material and slot.material.name.startswith(
                        ("Woven book cloth", "Hand-cut soap", "Studio glaze")
                    ):
                        slot.material = pigment
        light = b.mat("Legible stock identification", (233, 224, 196), 0.62)
        for side in [-1, 1]:
            b.box(
                "Coloured branch maker stripe",
                (0, side * (d / 2 + 0.0007), h * 0.87),
                (w * 0.86, 0.0014, h * 0.095),
                pigment,
                parent,
                0.001,
            )
            mark = b.text(
                "Source branch identity",
                identity["label"],
                (0, side * (d / 2 + 0.002), h * 0.87),
                0.09,
                light,
                parent,
                "XZ",
            )
            if side == 1:
                mark.rotation_euler = (math.pi / 2, 0, math.pi)


def lying_book(loc, index, angle=0):
    p = b.root("Stacked context hardback", loc)
    p.rotation_euler = (math.pi / 2, 0, angle)
    p.scale = (0.72, 0.72, 0.72)
    detailed_asset("book", index, p)
    return p


def set_scene(kind, span):
    """Full-scale surfaces and coherent peripheral props, outside every swept path."""
    materials = b.common_mats()
    if kind == "wafer":
        a.contextual_scene("C2")
        # The reused preview sheet has curled negative vertices that pierce its
        # pastry board. Keep its task-bearing centre planar and every edge above
        # the physical support; decorative side wrappers can remain creased.
        for ob in bpy.context.scene.objects:
            if ob.name.startswith("Creased paper sheet") and abs(ob.location.y) < 0.1:
                for vertex in ob.data.vertices:
                    vertex.co.z = max(0.002, vertex.co.z)
        return {
            "environment": "confectionery",
            "props": ["wafer wrapper", "hazelnuts", "cup", "pastry board"],
        }
    if kind == "standing_tile":
        a.contextual_scene("D3")
        return {
            "environment": "ceramic workshop",
            "props": ["glaze jars", "sample tiles", "brush", "paper"],
        }
    top = {
        "book": ("Wood062", (106, 75, 49)),
        "soap_bar": ("Marble012", (196, 190, 169)),
        "timber": ("Wood048", (151, 119, 76)),
    }[kind]
    b.box(
        "Continuous working surface",
        (0, 0, -0.18),
        (max(16, span + 5), 12, 0.36),
        b.pbr(top[0], top[1], 0.7),
        bevel=0.02,
    )
    wallcolor = {"book": (76, 94, 90), "soap_bar": (167, 175, 155), "timber": (164, 156, 139)}[kind]
    wall = a.surface("Setting plaster", wallcolor, 0.93, 40, 0.12)
    b.box("Real room back wall", (0, 4.8, 2.2), (24, 0.24, 6), wall, bevel=0)
    b.box("Wall timber skirting", (0, 4.63, 0.15), (24, 0.10, 0.30), materials["wood"], bevel=0.015)
    prop_x = min(span * 0.35, 3.5)
    if kind == "book":
        shelfmat = a.wood("Bookshop shelves", (100, 67, 41), rough=0.6)
        # Shelves belong to the room, not the task row; all are behind the worktop.
        for shelf_z in [0.70, 2.05, 3.40]:
            b.box("Library shelf", (0, 4.28, shelf_z), (12, 0.85, 0.12), shelfmat, bevel=0.012)
            for j in range(24):
                rng = random.Random(550 + int(shelf_z * 100) + j)
                x = -5.6 + j * 0.48
                h = rng.uniform(0.70, 1.18)
                col = COLORS[j % 5]
                cloth = a.surface(f"Shelf cloth {j % 5}", col, 0.75, 90, 0.08)
                b.box(
                    "Shelved volume",
                    (x, 4.14, shelf_z + 0.06 + h / 2),
                    (0.37, 0.47, h),
                    cloth,
                    bevel=0.01,
                )
                for z in [0.12, h - 0.13]:
                    b.box(
                        "Shelf spine gilt rule",
                        (x, 3.90, shelf_z + 0.06 + z),
                        (0.25, 0.002, 0.008),
                        materials["brass"],
                        bevel=0,
                    )
        for i in range(3):
            lying_book((-prop_x, 2.25, 0.09 + i * 0.21), i, 0.08 * (i - 1))
        # Metal bookend is a real folded L with a vertical cheek.
        metal = b.mat("Painted iron bookend", (62, 64, 54), 0.47, metal=0.45)
        b.box(
            "Bookend horizontal foot", (prop_x, 2.2, 0.025), (0.85, 0.55, 0.05), metal, bevel=0.01
        )
        b.box(
            "Bookend upright", (prop_x + 0.38, 2.2, 0.42), (0.055, 0.55, 0.82), metal, bevel=0.015
        )
        a.paper(
            (prop_x - 0.55, 2.7, 0.012),
            (0.70, 1.2),
            b.pbr("Paper001", (219, 213, 188), 3),
            angle=-0.17,
        )
        b.text(
            "Shop receipt",
            "BOOKSHOP\n2 VOLUMES\nTHANK YOU",
            (prop_x - 0.55, 2.7, 0.026),
            0.072,
            materials["black"],
        )
        a.cup((-0.9, 3.3, 0.02), scale=2.7)
        return {
            "environment": "bookshop",
            "props": ["full shelves", "stacked books", "iron bookend", "receipt", "tea cup"],
        }
    if kind == "soap_bar":
        kraft = b.pbr("Paper001", (159, 126, 83), 3)
        b.cyl("Kraft wrapping roll", (-prop_x, 2.35, 0.24), 0.24, 1.30, kraft, axis="X")
        b.cyl(
            "Roll cardboard core",
            (-prop_x - 0.652, 2.35, 0.24),
            0.075,
            0.006,
            materials["wood"],
            axis="X",
        )
        a.paper((-prop_x + 0.2, 1.90, 0.012), (1.6, 0.50), kraft, angle=0.04)
        b.cyl(
            "Twine spool",
            (prop_x - 0.1, 2.7, 0.31),
            0.21,
            0.60,
            b.mat("Jute twine", (180, 153, 108), 0.89),
        )
        for z in np.linspace(0.05, 0.59, 25):
            b.torus(
                "Individual twine winding",
                (prop_x - 0.1, 2.7, float(z)),
                0.21,
                0.009,
                materials["pale"],
            )
        b.box(
            "Rubber maker stamp base",
            (0.6, 2.6, 0.10),
            (0.68, 0.45, 0.18),
            materials["wood"],
            bevel=0.02,
        )
        b.lathe(
            "Stamp turned handle",
            [(0, 0.15), (0.08, 0.15), (0.13, 0.07), (0.34, 0.07), (0.40, 0.15), (0.45, 0.16)],
            materials["wood"],
            center=(0.6, 2.6, 0.19),
        )
        metal = b.mat("Scale enamel", (217, 218, 196), 0.35, metal=0.16)
        b.box("Packing scale body", (prop_x, 1.9, 0.16), (1.0, 0.85, 0.30), metal, bevel=0.09)
        b.cyl("Scale steel weighing plate", (prop_x, 1.9, 0.36), 0.45, 0.06, materials["steel"])
        a.plant((-4.8, 3.9, 0), 0.75)
        return {
            "environment": "soap packing studio",
            "props": [
                "kraft wrapping roll",
                "twine spool",
                "maker stamp",
                "packing scale",
                "herb plant",
            ],
        }
    wood = a.wood("Stacked lumber", (144, 108, 67), rough=0.78)
    for j in range(4):
        ob = b.box(
            "Stored timber", (-prop_x, 2.8, 0.10 + j * 0.18), (2.6, 0.55, 0.17), wood, bevel=0.008
        )
        ob.rotation_euler.z = 0.07 * (j % 2)
    b.box(
        "Steel carpenter ruler",
        (prop_x, 2.1, 0.026),
        (1.8, 0.15, 0.018),
        materials["steel"],
        bevel=0.002,
    )
    for j in range(36):
        b.box(
            "Ruler engraved graduation",
            (prop_x - 0.87 + j * 0.05, 2.1, 0.037),
            (0.004, 0.11 if j % 5 == 0 else 0.06, 0.001),
            materials["black"],
            bevel=0,
        )
    b.box(
        "Workshop tool case",
        (0.6, 3.2, 0.22),
        (1.65, 0.95, 0.44),
        b.mat("Tool case green", (66, 81, 58), 0.66),
        bevel=0.10,
    )
    for x in [0.0, 1.2]:
        b.box(
            "Case metal latch",
            (x, 2.71, 0.25),
            (0.16, 0.035, 0.15),
            materials["steel"],
            bevel=0.012,
        )
    b.tube(
        "Case carrying handle",
        [(0.22, 3.2, 0.45), (0.22, 3.2, 0.63), (0.98, 3.2, 0.63), (0.98, 3.2, 0.45)],
        0.045,
        materials["black"],
    )
    glove = b.mat("Worn work glove", (179, 156, 111), 0.90, noise=0.24)
    for gx in [prop_x - 0.2, prop_x + 0.42]:
        b.box("Glove palm", (gx, 2.9, 0.05), (0.45, 0.50, 0.08), glove, bevel=0.10)
        for j in range(4):
            b.box(
                "Glove finger",
                (gx - 0.15 + j * 0.10, 3.20, 0.048),
                (0.088, 0.30 - 0.03 * abs(j - 1), 0.075),
                glove,
                bevel=0.04,
            )
    return {
        "environment": "carpenter workshop",
        "props": ["timber stack", "engraved ruler", "work gloves", "latched tool case"],
    }


def build(kind, contract, poses):
    w, d, h = DIMS[kind]
    xs = [p[0][0] for p in poses[0]]
    span = float(max(xs) - min(xs) + h)
    set_record = set_scene(kind, span)
    for index in range(contract["object_count"]):
        mover = b.root(f"Physical item {index + 1}")
        mover.rotation_mode = "QUATERNION"
        visual = b.root(f"Detailed {kind} {index + 1}", (0, 0, -h / 2), mover)
        identity = contract["branch"]["identities"][index] if "branch" in contract else None
        detailed_asset(kind, index, visual, identity)
        for frame, row in enumerate(poses, 1):
            mover.location = row[index][0]
            mover.rotation_quaternion = row[index][1]
            mover.keyframe_insert("location", frame=frame)
            mover.keyframe_insert("rotation_quaternion", frame=frame)
        for fc in mover.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "LINEAR"
    # A readable three-quarter demonstration view; count and stopping gap stay visible.
    distance = max(8.1, span)
    if "branch" in contract:
        ys = [p[0][1] for p in poses[0]]
        middle = (min(ys) + max(ys)) / 2
        extent = max(span, max(ys) - min(ys) + h, 7.0)
        camera = b.camera((0, middle - extent * 0.92, extent * 1.24), (0, middle, 0.40), 48)
        surface = bpy.data.objects.get("Continuous working surface")
        surface.location.y = -3
        surface.dimensions.y = 19
        # All source task pieces occupy negative Y. Context stays behind the
        # junction, and the larger continuous support contains every swept path.
        for ob in list(bpy.context.scene.objects):
            if (
                kind == "wafer"
                and ob.name.startswith(("Creased paper sheet", "Pastry board"))
                and abs(ob.location.y) < 0.1
            ):
                bpy.data.objects.remove(ob, do_unlink=True)
    else:
        camera = b.camera(
            (-0.53 * distance, -1.25 * distance, 0.63 * distance), (0, 0.28, 0.59), 53
        )
    v2.illumination(
        "D4"
        if kind == "timber"
        else "C2"
        if kind == "wafer"
        else "D2"
        if kind == "soap_bar"
        else "D3"
    )
    if "branch" in contract:
        from bpy_extras.object_utils import world_to_camera_view

        # Protect every actual swept 3D corner, not just the upright footprints.
        # The downstream book face can extend much farther than its initial base.
        points = []
        for row in poses:
            for location, quaternion in row:
                q, p = Quaternion(quaternion), Vector(location)
                for xx in (-w / 2, w / 2):
                    for yy in (-d / 2, d / 2):
                        for zz in (-h / 2, h / 2):
                            points.append(q @ Vector((xx, yy, zz)) + p)
        target = Vector((0, middle, 0.4))
        for _ in range(20):
            bpy.context.view_layer.update()
            projected = [world_to_camera_view(bpy.context.scene, camera, p) for p in points]
            low = min(min(p.x, p.y) for p in projected)
            high = max(max(p.x, p.y) for p in projected)
            if low >= 0.07 and high <= 0.93:
                break
            camera.location = target + (camera.location - target) * 1.055
        else:
            raise RuntimeError("Cannot frame all physical branch poses with a safe margin")
        set_record["all_pose_screen_bounds"] = {"min": low, "max": high, "margin_required": 0.07}
    bpy.context.view_layer.update()
    return set_record, camera


def encode(out, frames, fps, width, height):
    """Encode and independently probe the exact expected sequence; no fallback codec."""
    ffmpeg = "/usr/bin/ffmpeg" if Path("/usr/bin/ffmpeg").exists() else shutil.which("ffmpeg")
    ffprobe = "/usr/bin/ffprobe" if Path("/usr/bin/ffprobe").exists() else shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("ffmpeg and ffprobe are required for verified campaign videos")
    video = out / "video.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            str(fps),
            "-start_number",
            "1",
            "-i",
            str(out / "frames" / "%04d.png"),
            "-frames:v",
            str(frames),
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(video),
        ],
        check=True,
    )
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,nb_read_frames,avg_frame_rate",
            "-of",
            "json",
            str(video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    rate = stream["avg_frame_rate"].split("/")
    actual = float(rate[0]) / float(rate[1])
    if (int(stream["nb_read_frames"]), stream["width"], stream["height"]) != (
        frames,
        width,
        height,
    ) or abs(actual - fps) > 1e-6:
        raise ValueError(f"Encoded video differs from required sequence: {stream}")
    return {
        "path": str(video),
        "verified": True,
        "sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
        "stream": stream,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--device", default="optix")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--preview-size", type=int, default=1280)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--physics-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    ns = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not ns.exists() or ns.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("Campaign Blender execution requires svcl-self-improve namespace")
    args.out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    plan = json.loads(args.plan.read_text())
    contract = source_contract(plan)
    kind = next(
        (
            m["actor"]
            for m in plan["natural_design"]["element_map"]
            if m["element"] in {"e_domino", "e_start"}
        ),
        None,
    )
    kind = {"timber_offcut": "timber", "ceramic_cutout": "standing_tile"}.get(kind, kind)
    if kind not in DIMS:
        raise ValueError(f"Unsupported physical toppling category {kind}")
    b.ASSETS = args.assets_root
    random.seed(plan["seed"])
    scene, devices = v2.configure(
        SimpleNamespace(
            samples=args.samples,
            size=args.preview_size,
            device="cpu" if args.physics_only else "gpu",
        ),
        contract,
    )
    scene.render.threads = args.threads
    if contract["family"] == "O-23":
        scene.render.resolution_y = args.preview_size
    poses, physics = simulate(kind, contract)
    record = {
        "schema": "blender-natural-2500-toppling/v1",
        "family": contract["family"],
        "sample": contract["sample"],
        "natural_design": plan["natural_design"],
        "source_contract": contract,
        "physics": physics,
        "enabled_devices": devices,
        "presentation_changes": [
            "Three-quarter perspective view frames the real work surface",
            "Decorative question/status graphics omitted",
            "Natural material remains constant while falling",
            "Physical contacts replace nonphysical source pivot rotations",
        ],
        "source_native_timing_preserved": False,
        "source_duration_and_fps_preserved": True,
        "source_initial_relative_spacing_preserved": contract["family"] == "O-24",
        "source_contact_graph_preserved": physics["outcome_verified"],
        "source_labels_preserved": contract["family"] == "O-23",
        "execution_namespace": "svcl-self-improve",
        "visual_review": "pending",
        "semantic_review": "physical outcome verified; visual identity review pending",
        "source_code_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [
                Path(__file__),
                *[
                    ROOT / "scripts/design_previews" / name
                    for name in ("render_designs.py", "render_v2.py", "v2_assets.py")
                ],
            ]
        },
    }
    write(args.out / "physics.json", physics)
    if args.physics_only:
        record.update(status="physics_verified", elapsed_s=time.time() - started)
        write(args.out / "render.json", record)
        print(
            "TOPPLING_PHYSICS",
            contract["sample"],
            kind,
            json.dumps(physics["fallen_final"]),
            flush=True,
        )
        return
    set_record, camera = build(kind, contract, poses)
    record.update(
        environment=set_record,
        objects=contract["object_count"],
        renderer=bpy.app.version_string,
        width=scene.render.resolution_x,
        height=scene.render.resolution_y,
        fps=contract["fps"],
        source_frames=contract["frames"],
        samples=args.samples,
        camera={
            "matrix_world": [list(row) for row in camera.matrix_world],
            "lens": camera.data.lens,
        },
    )
    # Keep measured scene and physics evidence even if rendering/encoding fails;
    # only a verified encoded sequence receives status "rendered".
    write(args.out / "render.json", {**record, "status": "scene_ready"})
    frames = (
        [1, max(1, round(contract["frames"] * 0.45)), contract["frames"]]
        if args.probe
        else list(range(1, contract["frames"] + 1))
    )
    (args.out / "frames").mkdir(exist_ok=True)
    pose_cache = {}
    for frame in frames:
        scene.frame_set(frame)
        target = args.out / "frames" / f"{frame:04d}.png"
        # Reuse only bitwise-identical rounded rigid poses, including the source hold.
        signature = tuple(
            round(v, 7) for item in poses[frame - 1] for component in item for v in component
        )
        if signature in pose_cache:
            shutil.copyfile(pose_cache[signature], target)
        else:
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            pose_cache[signature] = target
        print("TOPPLING_FRAME", contract["sample"], kind, frame, flush=True)
    for label, frame in zip(
        ["first", "mid", "last"], [frames[0], frames[len(frames) // 2], frames[-1]]
    ):
        shutil.copyfile(args.out / "frames" / f"{frame:04d}.png", args.out / f"probe_{label}.png")
    if not args.probe:
        record["video"] = encode(
            args.out,
            contract["frames"],
            contract["fps"],
            scene.render.resolution_x,
            scene.render.resolution_y,
        )
    record.update(
        status="probe" if args.probe else "rendered",
        frames_rendered=len(frames),
        elapsed_s=time.time() - started,
    )
    write(args.out / "render.json", record)
    print("TOPPLING_COMPLETE", contract["sample"], kind, record["status"], flush=True)


if __name__ == "__main__":
    main()
