#!/usr/bin/env python3
"""Render O-55 as a fixed physical 3-D assembly and the recovered camera orbit.

This renderer deliberately uses ideal unit cubes instead of Matplotlib's
recovered display-axis compression. Camera elevation, azimuth and native timing
come directly from the verified geometry contract; no projected face sprites
are used. Run inside Blender on an authorized namespace pod.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "polycube_natural_environments", HERE / "environments.py"
)
env = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = env
_spec.loader.exec_module(env)

FINISHES = {
    "wooden_block_kit": {
        "name": "wooden joinery assembly",
        "base": (166, 124, 77),
        "rough": 0.51,
        "bevel": 0.013,
        "pattern": "wood",
    },
    "ceramic_cutout": {
        "name": "bonded glazed ceramic sculpture",
        "base": (217, 199, 162),
        "rough": 0.16,
        "bevel": 0.015,
        "pattern": "stone",
    },
    "metal_blank": {
        "name": "machined calibration assembly",
        "base": (148, 164, 169),
        "rough": 0.32,
        "bevel": 0.009,
        "pattern": "metal",
    },
    "wax_cutout": {
        "name": "fixed wax casting pattern",
        "base": (136, 67, 51),
        "rough": 0.37,
        "bevel": 0.016,
        "pattern": "wax",
    },
    "glass_piece": {
        "name": "bonded satin glass model",
        "base": (219, 246, 231),
        "rough": 0.065,
        "bevel": 0.012,
        "pattern": "glass",
    },
}


def write_json(path, data):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_contract(contract):
    if contract.get("status") != "verified":
        raise ValueError("O-55 requires a verified recovered geometry contract")
    raw = np.asarray(contract["fit"]["voxels"], dtype=float)
    if raw.ndim != 2 or raw.shape[1] != 3 or not np.allclose(raw, np.rint(raw)):
        raise ValueError("Recovered voxel origins must be an integer XYZ lattice")
    voxels = {tuple(map(int, v)) for v in raw}
    if len(voxels) != len(raw) or len(voxels) != contract["block_count"]:
        raise ValueError("Cube count or uniqueness disagrees with recovered contract")
    visited = {next(iter(voxels))}
    stack = list(visited)
    while stack:
        v = stack.pop()
        for axis in range(3):
            for sign in (-1, 1):
                n = list(v)
                n[axis] += sign
                n = tuple(n)
                if n in voxels and n not in visited:
                    visited.add(n)
                    stack.append(n)
    if visited != voxels:
        raise ValueError("Assembly is not one face-connected rigid object")
    camera = contract["camera_contract"]
    frames = camera["frames"]
    if len(frames) != camera["frame_count"] or len(frames) != 35 or float(camera["fps"]) != 10:
        raise ValueError("O-55 expected the recovered 35-frame, 10fps native orbit")
    matrices = [np.asarray(f["camera_to_world_blender"], float) for f in frames]
    for m in matrices:
        if m.shape != (4, 4) or not np.allclose(m[3], [0, 0, 0, 1]):
            raise ValueError("Invalid camera transform")
        if not np.allclose(m[:3, :3].T @ m[:3, :3], np.eye(3), atol=1e-6):
            raise ValueError("Camera orientation is not orthonormal")
    delta = (frames[-1]["azimuth_deg"] - frames[0]["azimuth_deg"]) % 360
    if not math.isclose(delta, 180, abs_tol=1e-5):
        raise ValueError("Camera contract does not describe a 180-degree orbit")
    return sorted(voxels), matrices


def enable_device(requested):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = [requested.upper(), "OPTIX", "CUDA"] if requested != "cpu" else ["CPU"]
    if requested == "cpu":
        raise RuntimeError("This campaign requires a namespace GPU for Blender rendering")
    for backend in dict.fromkeys(order):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            enabled = []
            for device in prefs.devices:
                device.use = device.type == backend
                if device.use:
                    enabled.append(f"{device.type}:{device.name}")
            if enabled:
                bpy.context.scene.cycles.device = "GPU"
                if backend == "OPTIX":
                    bpy.context.scene.cycles.denoiser = "OPTIX"
                return enabled
        except (TypeError, RuntimeError):
            continue
    raise RuntimeError("No supported requested GPU; CPU fallback is disabled")


def empty(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def subject_finish(actor):
    spec = FINISHES[actor]
    mat = env._material(
        "polycube_" + actor,
        spec["base"],
        spec["rough"],
        0.83 if actor == "metal_blank" else 0,
        None if actor == "glass_piece" else spec["pattern"],
    )
    bs = mat.node_tree.nodes.get("Principled BSDF")
    if actor == "wax_cutout":
        bs.inputs["Subsurface Weight"].default_value = 0.15
        bs.inputs["Subsurface Radius"].default_value = (0.8, 0.36, 0.18)
    if actor == "glass_piece":
        # A near-clear, truly transmitting body is visually different from glaze.
        # Frost is confined to ground edges, not an opaque diffuse cube surface.
        bs.inputs["Transmission Weight"].default_value = 0.97
        bs.inputs["IOR"].default_value = 1.46
        bs.inputs["Coat Weight"].default_value = 0.08
    if actor == "ceramic_cutout":
        bs.inputs["Coat Weight"].default_value = 0.34
        bs.inputs["Coat Roughness"].default_value = 0.18
    return mat


def orient_face(obj, normal):
    obj.rotation_euler = Vector(normal).to_track_quat("Z", "Y").to_euler()


def face_text(parent, text, at, tangent1, tangent2, normal, material, size):
    curve = bpy.data.curves.new("Small manufacturing inscription", "FONT")
    curve.body = text
    curve.size = size
    curve.extrude = 0
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    obj = bpy.data.objects.new("Manufacturing mark " + text, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = at
    obj.rotation_euler = Matrix(np.column_stack([tangent1, tangent2, normal]).tolist()).to_euler()
    curve.materials.append(material)
    return obj


def build_subject(voxels, translation, actor):
    root = empty("Fixed connected polycube assembly")
    kit = env._Kit(root, FINISHES[actor]["base"])
    material = subject_finish(actor)
    clay = env._material("polycube_unglazed_clay", (164, 126, 96), 0.87, kind="stone")
    casting_seam = env._material("polycube_wax_casting_seam", (107, 45, 30), 0.47, kind="wax")
    ground_glass = env._material("polycube_ground_glass", (209, 232, 215), 0.46)
    ground_glass.node_tree.nodes.get("Principled BSDF").inputs[
        "Transmission Weight"
    ].default_value = 0.55
    endgrain = env._material("polycube_endgrain", (170, 132, 87), 0.57, kind="wood")
    # End grain is oriented independently from the long grain on the side faces.
    for node in endgrain.node_tree.nodes:
        if node.bl_idname == "ShaderNodeVectorMath" and node.operation == "MULTIPLY":
            node.inputs[1].default_value = (12, 12, 1)
    centres = []
    exposed_faces = 0
    voxel_set = set(voxels)
    for index, voxel in enumerate(voxels):
        centre = np.asarray(voxel, float) + 0.5 + translation
        centres.append(centre)
        body = kit.box(
            f"unit_cube_{index:02d}", centre, (1, 1, 1), material, FINISHES[actor]["bevel"]
        )
        body["voxel_origin"] = list(voxel)
        body["rigid_assembly"] = root.name
        body.visible_shadow = True
        if actor == "wooden_block_kit":
            body.data.materials.append(endgrain)
            body.data.polygons[0].material_index = 1
            body.data.polygons[1].material_index = 1
        for axis in range(3):
            for sign in (-1, 1):
                neighbor = list(voxel)
                neighbor[axis] += sign
                if tuple(neighbor) in voxel_set:
                    continue
                exposed_faces += 1
                normal = np.zeros(3)
                normal[axis] = sign
                tangent1 = np.eye(3)[(axis + 1) % 3]
                tangent2 = np.cross(normal, tangent1)
                face = centre + normal * 0.5003
                if actor == "wooden_block_kit":
                    # Recessed flush dowel end: two visible construction marks,
                    # not extra blocks or a change to the recovered silhouette.
                    for d in (-0.25, 0.25):
                        at = face + tangent1 * d + tangent2 * 0.26
                        disk = kit.cyl(
                            "flush_joinery_dowel",
                            at,
                            0.039,
                            0.002,
                            "wood",
                            axis=normal,
                            vertices=20,
                        )
                        disk.visible_shadow = True
                elif actor == "ceramic_cutout":
                    # The clay foot margin is exposed by masking the glaze before firing.
                    corners = [
                        face + a * tangent1 + b * tangent2
                        for a, b in [
                            (-0.461, -0.461),
                            (0.461, -0.461),
                            (0.461, 0.461),
                            (-0.461, 0.461),
                            (-0.461, -0.461),
                        ]
                    ]
                    for a, b in zip(corners, corners[1:]):
                        kit.rod("ceramic_glaze_margin", a, b, 0.009, clay)
                elif actor == "metal_blank":
                    for a, b in ((-0.29, -0.29), (0.29, 0.29)):
                        at = face + a * tangent1 + b * tangent2
                        kit.cyl(
                            "flush_recessed_screw",
                            at,
                            0.044,
                            0.002,
                            "dark",
                            axis=normal,
                            vertices=20,
                        )
                        kit.cyl(
                            "socket_head",
                            at + normal * 0.002,
                            0.029,
                            0.002,
                            "metal",
                            axis=normal,
                            vertices=16,
                        )
                        kit.rod(
                            "screw_slot",
                            at - tangent1 * 0.019 + normal * 0.004,
                            at + tangent1 * 0.019 + normal * 0.004,
                            0.004,
                            "dark",
                        )
                    face_text(
                        root,
                        "AL 6061",
                        face + tangent2 * 0.31 + normal * 0.002,
                        tangent1,
                        tangent2,
                        normal,
                        kit.m["dark"],
                        0.082,
                    )
                elif actor == "wax_cutout":
                    # Witness seam left by the two-part casting mould, kept entirely
                    # inside the face boundary so recovered cube topology is unchanged.
                    kit.rod(
                        "wax_mould_parting_witness",
                        face - tangent1 * 0.465,
                        face + tangent1 * 0.465,
                        0.006,
                        casting_seam,
                    )
                    for at in (-0.30, 0.30):
                        kit.cyl(
                            "wax_trimmed_gate_witness",
                            face + tangent1 * at + tangent2 * 0.22,
                            0.043,
                            0.002,
                            casting_seam,
                            axis=normal,
                            vertices=28,
                        )
                    # Fine finishing-tool witness marks confined to broad faces.
                    for line in range(3):
                        start = face + tangent1 * (-0.28 + line * 0.055) + tangent2 * -0.22
                        kit.rod(
                            "wax_finishing_witness",
                            start,
                            start + tangent2 * 0.34,
                            0.0014,
                            material,
                        )
                elif actor == "glass_piece":
                    corners = [
                        face + a * tangent1 + b * tangent2
                        for a, b in [
                            (-0.477, -0.477),
                            (0.477, -0.477),
                            (0.477, 0.477),
                            (-0.477, 0.477),
                            (-0.477, -0.477),
                        ]
                    ]
                    for a, b in zip(corners, corners[1:]):
                        kit.rod("satin_glass_ground_edge", a, b, 0.006, ground_glass)
    for obj in root.children_recursive:
        obj.pass_index = 1
    bpy.context.view_layer.update()
    vertices = np.array(
        [
            tuple(obj.matrix_world @ Vector(corner))
            for obj in root.children_recursive
            if obj.type == "MESH"
            for corner in obj.bound_box
        ]
    )
    return (
        root,
        vertices,
        {
            "finish": FINISHES[actor]["name"],
            "voxel_count": len(voxels),
            "exposed_faces": exposed_faces,
            "mesh_parts": kit.count,
            "static_rigid_assembly": True,
            "material_visibility_variation": (
                "Transmitting bonded glass reveals rear/internal interfaces that the opaque "
                "source hides. This variant preserves occupancy and camera motion, "
                "not opaque visibility."
                if actor == "glass_piece"
                else "Opaque solid construction."
            ),
        },
    )


def project(points, matrix, focal_px, width, height):
    points = np.c_[np.asarray(points, float), np.ones(len(points))]
    cam = points @ np.linalg.inv(matrix).T
    depth = -cam[:, 2]
    if np.any(depth <= 0.01):
        return None
    return np.c_[
        width / 2 + focal_px * cam[:, 0] / depth, height / 2 - focal_px * cam[:, 1] / depth
    ]


def bbox(points):
    return np.r_[points.min(axis=0), points.max(axis=0)]


def disjoint(a, b, margin=10):
    return (
        a[2] < b[0] - margin or a[0] > b[2] + margin or a[3] < b[1] - margin or a[1] > b[3] + margin
    )


def group_vertices(group):
    bpy.context.view_layer.update()
    return np.array(
        [
            tuple(obj.matrix_world @ Vector(v))
            for obj in group.children_recursive
            if obj.type == "MESH"
            for v in obj.bound_box
        ]
    )


def setup_camera(matrices, subject_vertices, size):
    width = height = size
    unit = [
        project(subject_vertices, m, 1, width, height) - [width / 2, height / 2] for m in matrices
    ]
    extent = np.abs(np.vstack(unit)).max(axis=0)
    focal_px = float(min(width * 0.31 / extent[0], height * 0.30 / extent[1]))
    data = bpy.data.cameras.new("Orbit camera")
    camera = bpy.data.objects.new("Orbit camera", data)
    bpy.context.scene.collection.objects.link(camera)
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36
    data.lens = focal_px * 36 / width
    data.clip_start = 0.05
    data.clip_end = 300
    data.dof.use_dof = False
    camera.matrix_world = Matrix(matrices[0].tolist())
    bpy.context.scene.camera = camera
    protected = [bbox(project(subject_vertices, m, focal_px, width, height)) for m in matrices]
    return camera, focal_px, protected


def setup_world(assets):
    world = bpy.data.worlds.new("Workshop daylight")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = 0.42
    hdri = assets / "hdri" / "art_studio_2k.hdr"
    if hdri.is_file():
        texture = nodes.new("ShaderNodeTexEnvironment")
        texture.image = bpy.data.images.load(str(hdri), check_existing=True)
        links.new(texture.outputs["Color"], background.inputs["Color"])
    else:
        background.inputs["Color"].default_value = (0.68, 0.75, 0.8, 1)
    links.new(background.outputs["Background"], output.inputs["Surface"])
    for name, at, power, size in [
        ("Large workshop window", (-6, -7, 11), 1300, 7),
        ("Ceiling softbox", (6, 3, 10), 950, 6),
        ("Soft reflected room light", (-3, 7, 7), 650, 6),
    ]:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = power
        data.shape = "DISK"
        data.size = size
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = at
        obj.rotation_euler = (Vector((0, 0, 0)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return {"hdri": str(hdri) if hdri.is_file() else None, "strength": 0.42, "fixed_area_lights": 3}


def room_floor(kit, actor, floor_z):
    """Real architectural floor geometry, viewed beyond the edge of the bench."""
    profiles = {
        "wooden_block_kit": ((131, 108, 78), (93, 70, 48), "planks"),
        "ceramic_cutout": ((167, 98, 70), (195, 170, 138), "terracotta tiles"),
        "metal_blank": ((101, 136, 146), (128, 154, 160), "blue epoxy bays"),
        "wax_cutout": ((189, 183, 165), (128, 122, 109), "concrete expansion joints"),
        "glass_piece": ((220, 220, 211), (96, 111, 113), "checker vinyl"),
    }
    colour, seam, pattern = profiles[actor]
    material = env._material(
        "room_floor_" + actor, colour, 0.74, kind="wood" if actor == "wooden_block_kit" else "stone"
    )
    joint = env._material("room_floor_joint_" + actor, seam, 0.81)
    kit.box("continuous_room_floor", (0, 0, floor_z), (100, 100, 0.1), material, 0)
    if actor == "glass_piece":
        for x in range(-13, 14):
            for y in range(-13, 14):
                if (x + y) % 2:
                    kit.box(
                        "vinyl_floor_tile",
                        (x * 2.1, y * 2.1, floor_z + 0.054),
                        (2.09, 2.09, 0.007),
                        joint,
                        0,
                    )
    else:
        step = {
            "wooden_block_kit": 0.64,
            "ceramic_cutout": 2.0,
            "metal_blank": 5.0,
            "wax_cutout": 6.0,
        }[actor]
        width = 0.018 if actor == "wooden_block_kit" else 0.045
        count = math.ceil(30 / step)
        for i in range(-count, count + 1):
            kit.box(
                "floor_long_joint", (i * step, 0, floor_z + 0.054), (width, 60, 0.008), joint, 0
            )
            if actor != "wooden_block_kit":
                kit.box(
                    "floor_cross_joint",
                    (0, i * step, floor_z + 0.054),
                    (60, width, 0.008),
                    joint,
                    0,
                )
        if actor == "wooden_block_kit":
            for row in range(-count, count):
                for j in range(-6, 7):
                    kit.box(
                        "staggered_board_end",
                        ((row + 0.5) * step, j * 5 + (row % 3) * 1.6, floor_z + 0.054),
                        (step, width, 0.008),
                        joint,
                        0,
                    )
    return {"material": colour, "architectural_pattern": pattern}


def decorate(design, assets, table_height, matrices, focal_px, protected, size, subject_vertices):
    key, spec = env.environment_spec(design)
    # O55 is explicitly a tabletop sculpture even if the general family scene
    # library names a renovation floor. Its working surface is a real bench.
    material_spec = dict(spec)
    actor = next(m["material_actor"] for m in design["element_map"] if m["element"] == "e_cube")
    actor = actor.removeprefix("natural:").removeprefix("proc:")
    if key == "renovation_floor":
        material_spec.update(surface_kind="wood", surface_rgb=[168, 132, 88], pbr="Wood051")
    elif actor == "wax_cutout":
        material_spec.update(surface_kind="rubber", surface_rgb=[76, 103, 91], pbr="Rubber004")
    elif actor == "glass_piece":
        material_spec.update(surface_kind="felt", surface_rgb=[83, 102, 114], pbr="Fabric049")
    surface, surface_record = env._pbr_surface(SimpleNamespace(assets=assets), key, material_spec)
    stage = empty("Fixed workshop and context")
    kit = env._Kit(stage, spec["accent_rgb"])
    support_height = 0.14 if actor == "ceramic_cutout" else 0
    bench_height = table_height - support_height
    table = kit.box("workbench_top", (0, 0, bench_height - 0.16), (20, 20, 0.32), surface, 0.035)
    table.visible_shadow = True
    if support_height:
        lo, hi = subject_vertices.min(axis=0), subject_vertices.max(axis=0)
        centre = (lo + hi) / 2
        radius = float(np.linalg.norm((hi - lo)[:2]) / 2 + 0.32)
        pedestal = env._material("ceramic_banding_plinth", (112, 91, 73), 0.78, kind="stone")
        kit.cyl(
            "low_ceramic_display_plinth",
            (centre[0], centre[1], table_height - 0.075),
            radius,
            0.14,
            pedestal,
            vertices=96,
        )
        kit.ring(
            "ceramic_plinth_edge",
            (centre[0], centre[1], table_height - 0.035),
            radius - 0.015,
            0.014,
            "clay",
        )
    # The real work surface continues naturally across the entire orbit.
    room = room_floor(kit, actor, bench_height - 3.1)
    for x in (-8.7, 8.7):
        for y in (-8.7, 8.7):
            kit.box("workbench_leg", (x, y, table_height - 1.6), (0.34, 0.34, 2.9), "wood", 0.02)
    middle_matrix = matrices[len(matrices) // 2]
    direction = math.atan2(middle_matrix[1, 3], middle_matrix[0, 3])
    records = []
    accepted = []
    for index, prop in enumerate(spec["props"]):
        group = empty("Fixed context " + prop)
        group.parent = stage
        childkit = env._Kit(group, spec["accent_rgb"])
        env._prop(childkit, prop)
        for obj in group.children_recursive:
            obj.visible_shadow = True
        candidates = []
        # Objects stay physically fixed. Search the foreground semicircle, then
        # prove their projected bounds never overlap the moving view of model.
        for scale in (1.45, 1.15, 0.9):
            group.scale = (scale,) * 3
            for radius in (4.4, 5.1, 5.8, 6.5, 7.3):
                for offset_deg in (-56, -38, -21, 0, 21, 38, 56):
                    angle = direction + math.radians(offset_deg)
                    group.location = (
                        radius * math.cos(angle),
                        radius * math.sin(angle),
                        bench_height + 0.008,
                    )
                    group.rotation_euler.z = angle + math.pi / 2
                    vertices = group_vertices(group)
                    boxes = []
                    visible = 0
                    ok = True
                    for m, subject in zip(matrices, protected):
                        projected = project(vertices, m, focal_px, size, size)
                        if projected is None:
                            ok = False
                            break
                        box = bbox(projected)
                        boxes.append(box)
                        if not disjoint(box, subject, margin=13):
                            ok = False
                            break
                        if box[2] > 0 and box[0] < size and box[3] > 0 and box[1] < size:
                            visible += 1
                    if not ok or visible < 9:
                        continue
                    # Context objects must not collide on the work surface.
                    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
                    footprint = np.r_[lo[:2], hi[:2]]
                    if any(not disjoint(footprint, a, margin=0.12) for a in accepted):
                        continue
                    # Reward presence in the review views, not clutter count.
                    preview = sum(
                        0 <= boxes[f][0]
                        and boxes[f][2] <= size
                        and 0 <= boxes[f][1]
                        and boxes[f][3] <= size
                        for f in (0, len(matrices) // 2, len(matrices) - 1)
                    )
                    score = preview * 80 + visible + scale * 8 - radius
                    candidates.append(
                        (score, tuple(group.location), scale, angle, footprint, boxes, visible)
                    )
            if candidates:
                break
        if not candidates:
            raise RuntimeError(f"No fixed non-occluding visible placement for context prop {prop}")
        _, at, scale, angle, footprint, boxes, visible = max(candidates, key=lambda c: c[0])
        group.location = at
        group.scale = (scale,) * 3
        group.rotation_euler.z = angle + math.pi / 2
        accepted.append(footprint)
        records.append(
            {
                "id": prop,
                "world_location": list(at),
                "scale": scale,
                "mesh_parts": childkit.count,
                "visible_frames": visible,
                "subject_overlap_frames": 0,
                "all_frame_projected_bounds": [[round(float(v), 2) for v in b] for b in boxes],
            }
        )
    return {
        "environment": key,
        "working_surface": surface_record,
        "room_floor": room,
        "prop_count": len(records),
        "props": records,
        "placement_rule": "fixed physical props, all 35 projected subject bounds protected",
        "table_height": table_height,
        "support_plinth_height": support_height,
    }


def configure(size, samples, threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 16
    scene.cycles.transmission_bounces = 16
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.fps = 10
    scene.render.fps_base = 1
    scene.render.film_transparent = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35
    scene.view_settings.gamma = 1
    scene.frame_start = 1
    scene.frame_end = 35
    return scene


def encode(out, fps, count, size):
    ffmpeg = (
        Path("/usr/bin/ffmpeg") if Path("/usr/bin/ffmpeg").is_file() else shutil.which("ffmpeg")
    )
    ffprobe = (
        Path("/usr/bin/ffprobe") if Path("/usr/bin/ffprobe").is_file() else shutil.which("ffprobe")
    )
    if not ffmpeg or not ffprobe:
        raise RuntimeError("ffmpeg and ffprobe required")
    movie = out / "video.mp4"
    command = [
        str(ffmpeg),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(out / "frames/frame_%06d.png"),
        "-frames:v",
        str(count),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(movie),
    ]
    subprocess.run(command, check=True, timeout=600)
    result = subprocess.run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,nb_read_frames,r_frame_rate",
            "-of",
            "json",
            str(movie),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    if (stream["width"], stream["height"], int(stream["nb_read_frames"])) != (size, size, count):
        raise RuntimeError(f"Encoded video does not match requested dimensions/count: {stream}")
    numerator, denominator = map(int, stream["r_frame_rate"].split("/"))
    if numerator / denominator != fps:
        raise RuntimeError("Encoded native frame rate mismatch")
    subprocess.run(
        [str(ffmpeg), "-v", "error", "-i", str(movie), "-f", "null", "-"],
        check=True,
        timeout=120,
        capture_output=True,
    )
    return {
        "verified": True,
        "path": "video.mp4",
        "width": size,
        "height": size,
        "frames": count,
        "fps": fps,
        "duration": count / fps,
        "sha256": sha(movie),
    }


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--assets-root", type=Path, required=True)
    p.add_argument("--device", default="optix")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--preview-size", type=int, default=1280)
    p.add_argument("--probe", action="store_true")
    return p.parse_args(argv)


def main():
    args = parse_args()
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace.is_file() or namespace.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("O55 Blender rendering is authorized only in svcl-self-improve pods")
    started = time.monotonic()
    plan = json.loads(args.plan.read_text())
    raw = plan.get("geometry_contract")
    if isinstance(raw, dict):
        raw = raw.get("path")
    contract_path = Path(raw) if raw else Path("polycube.json")
    if not contract_path.is_absolute():
        contract_path = args.plan.parent / contract_path
    contract = json.loads(contract_path.read_text())
    voxels, matrices = validate_contract(contract)
    design = plan["natural_design"]
    mapping = next(m for m in design["element_map"] if m["element"] == "e_cube")
    actor = mapping["material_actor"].removeprefix("natural:").removeprefix("proc:")
    if actor not in FINISHES:
        raise ValueError(f"Unsupported polycube construction {actor}")
    size = int(args.preview_size)
    if size % 2 or size < 400:
        raise ValueError("Output size must be even and at least 400px")
    scene = configure(size, args.samples, args.threads)
    devices = enable_device(args.device)
    args.out.mkdir(parents=True, exist_ok=True)
    translation = np.asarray(contract["camera_contract"]["source_to_world"], float)[:3, 3]
    subject, vertices, subject_record = build_subject(voxels, translation, actor)
    camera, focal_px, protected = setup_camera(matrices, vertices, size)
    table_height = float(min(v[2] for v in voxels) + translation[2])
    dressing = decorate(
        design, args.assets_root, table_height, matrices, focal_px, protected, size, vertices
    )
    lighting = setup_world(args.assets_root)
    build_seconds = time.monotonic() - started
    print(
        f"POLYCUBE_BUILT cubes={len(voxels)} props={dressing['prop_count']} "
        f"seconds={build_seconds:.2f}",
        flush=True,
    )
    frames_dir = args.out / "frames"
    frames_dir.mkdir(exist_ok=True)
    indices = (
        [0, len(matrices) // 2, len(matrices) - 1] if args.probe else list(range(len(matrices)))
    )
    cache = {}
    rendered = 0
    for index in indices:
        scene.frame_set(index + 1)
        camera.matrix_world = Matrix(matrices[index].tolist())
        key = tuple(matrices[index].ravel())
        target = frames_dir / f"frame_{index:06d}.png"
        if key in cache:
            shutil.copyfile(cache[key], target)
        else:
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            cache[key] = target
            rendered += 1
        print(f"POLYCUBE_FRAME {index + 1}/{len(matrices)}", flush=True)
    for label, index in [("first", 0), ("mid", len(matrices) // 2), ("last", len(matrices) - 1)]:
        shutil.copyfile(frames_dir / f"frame_{index:06d}.png", args.out / f"probe_{label}.png")
    video = (
        encode(args.out, 10, len(matrices), size)
        if not args.probe
        else {"verified": False, "reason": "three-frame probe only"}
    )
    record = {
        "status": "probe" if args.probe else "rendered",
        "family": "O-55",
        "sample": contract["sample"],
        "campaign": "blender-natural-2500-20260917",
        "execution_namespace": "svcl-self-improve",
        "enabled_devices": devices,
        "frames_rendered": len(indices),
        "cycles_renders": rendered,
        "native_frame_count": len(matrices),
        "native_fps": 10,
        "output": {"width": size, "height": size},
        "video": video,
        "natural_design": design,
        "subject": subject_record,
        "dressing": dressing,
        "lighting": lighting,
        "geometry_contract": {
            "path": str(contract_path),
            "sha256": sha(contract_path),
            "source_verification": contract["verification"],
            "voxel_origins": voxels,
            "physical_unit_dimensions": [1, 1, 1],
            "display_axis_scaling_omitted": contract["camera_contract"]["display_axis_scaling"],
            "limitations": (
                "Recovered topology is one silhouette-consistent connected solution; "
                "hidden uniqueness is not proven. Ideal cubes and review framing differ "
                "from the anisotropically displayed source."
            ),
        },
        "camera": {
            "source_frame_matrices_used_exactly": True,
            "focal_px": focal_px,
            "lens_mm": camera.data.lens,
            "elevation_deg": contract["elevation_deg"],
            "azimuths_deg": [f["azimuth_deg"] for f in contract["camera_contract"]["frames"]],
            "framing": (
                "Fixed square review lens fitted once over all 35 views; centered principal point"
            ),
            "all_frame_subject_bbox": [[round(float(v), 3) for v in b] for b in protected],
        },
        "visual_review": "pending",
        "semantic_review": "pending",
        "build_seconds": round(build_seconds, 3),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "source_sha256": sha(__file__),
    }
    write_json(args.out / "render.json", record)
    print("POLYCUBE_COMPLETE " + record["status"], flush=True)


if __name__ == "__main__":
    main()
