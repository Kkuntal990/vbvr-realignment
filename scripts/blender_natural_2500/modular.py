#!/usr/bin/env python3
"""Render O-25's measured assembly as coherent, detailed physical modules.

Native pose timing and stud-grid occupancy are protected. The source's open-sided
pictograms become closed manufactured bodies with real connectors and a neutral
rear fixture. Instruction pixels remain a separate, timed presentation layer.
Blender GPU execution is restricted to svcl-self-improve namespace pods.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import polycube as common  # noqa: E402

env = common.env
STYLE_ACTORS = {
    "lego_brick": "lego",
    "wooden_block_kit": "wood",
    "ceramic_cutout": "ceramic",
    "circuit_plate": "pcb",
    "foam_cutout_kit": "foam",
}
COLOURS = {
    "red": (181, 35, 22),
    "blue": (28, 82, 161),
    "white": (222, 225, 217),
    "black": (30, 34, 33),
}
FINISHES = {
    "lego": (0.26, None),
    "wood": (0.55, "wood"),
    "ceramic": (0.22, "stone"),
    "pcb": (0.40, "rubber"),
    "foam": (0.86, "felt"),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate(contract):
    if contract.get("schema") != "natural2500-modular-scene/v1":
        raise ValueError("O25 requires a measured modular-scene contract")
    if (contract["family"], contract["frames"], contract["fps"]) != ("O-25", 52, 15):
        raise ValueError("Unexpected O25 native source timing")
    camera = contract["camera"]
    to_world = np.asarray(camera["grid_to_physical_matrix"], float)
    to_image = np.asarray(camera["physical_to_image_matrix"], float)
    if not np.allclose(to_image @ to_world, camera["grid_to_image_matrix"]):
        raise ValueError("Contract camera and physical coordinate systems disagree")
    basis = np.stack(
        [camera["screen_right_world"], camera["screen_up_world"], camera["camera_backward_world"]],
        axis=1,
    )
    if not np.allclose(basis.T @ basis, np.eye(3)) or np.linalg.det(basis) < 0.999:
        raise ValueError("Camera basis must be a right-handed orthonormal transform")
    parts = contract["static_parts"] + [contract["incoming_part"]]
    if len(parts) != contract["physical_object_count_final"]:
        raise ValueError("Module count disagrees with source contract")
    if len({p["id"] for p in parts}) != len(parts):
        raise ValueError("Module identities are not unique")
    for part in parts:
        dims = part["size_studs"]
        if len(part["stud_centres_grid"]) != dims[0] * dims[1]:
            raise ValueError("Stud grid count mismatch")
        if part["colour_class"] not in COLOURS:
            raise ValueError("Unknown source identity colour")
    poses = contract["trajectory"]["poses"]
    if len(poses) != 52 or [p["frame"] for p in poses] != list(range(52)):
        raise ValueError("Missing native source pose")
    if not np.allclose(poses[-1]["position_grid"], parts[-1]["position_grid"]):
        raise ValueError("Incoming part does not end at its target slot")
    return to_world, to_image, basis


def style_for(design):
    mapping = next(m for m in design["element_map"] if m["element"] == "e_moving_piece")
    actor = mapping["actor"].removeprefix("proc:").removeprefix("natural:")
    if actor not in STYLE_ACTORS:
        raise ValueError(f"Unsupported physical module construction {actor}")
    return STYLE_ACTORS[actor]


def body_material(style, colour):
    rough, pattern = FINISHES[style]
    mat = env._material(f"modular_{style}_{colour}", COLOURS[colour], rough, kind=pattern)
    bs = mat.node_tree.nodes.get("Principled BSDF")
    if style in {"lego", "ceramic", "pcb"}:
        bs.inputs["Coat Weight"].default_value = 0.32 if style == "ceramic" else 0.18
        bs.inputs["Coat Roughness"].default_value = 0.18
    if style == "foam":
        bs.inputs["Subsurface Weight"].default_value = 0.025
    return mat


def shell_mesh(length, width, height, wall=0.11):
    """One watertight manufactured shell with a real open receiving recess below."""
    outer_bottom = [(0, 0, 0), (length, 0, 0), (length, -width, 0), (0, -width, 0)]
    outer_top = [(x, y, height) for x, y, _ in outer_bottom]
    inner_bottom = [
        (wall, -wall, 0),
        (length - wall, -wall, 0),
        (length - wall, -width + wall, 0),
        (wall, -width + wall, 0),
    ]
    inner_top = [(x, y, height - 0.18) for x, y, _ in inner_bottom]
    vertices = outer_bottom + outer_top + inner_bottom + inner_top
    # Clockwise XY loops; outward surface winding and reversed cavity surfaces.
    faces = [(7, 6, 5, 4), (12, 13, 14, 15)]
    for i in range(4):
        j = (i + 1) % 4
        faces.extend([(i + 4, j + 4, j, i), (j + 8, j + 12, i + 12, i + 8), (j + 8, i + 8, i, j)])
    # Normalize winding by signed volume; the shell is one closed solid, not sheets.
    vv = np.asarray(vertices)
    volume = sum(
        np.dot(vv[f[0]], np.cross(vv[f[k]], vv[f[k + 1]])) / 6
        for f in faces
        for k in range(1, len(f) - 1)
    )
    if volume < 0:
        faces = [tuple(reversed(f)) for f in faces]
    return vertices, faces


def build_module(part, style, contract):
    root = common.empty("Module " + part["id"])
    root["source_identity"] = part["id"]
    root["answer_bearing"] = True
    root["colour_class"] = part["colour_class"]
    kit = env._Kit(root, COLOURS[part["colour_class"]])
    material = body_material(style, part["colour_class"])
    length, width, levels = part["size_studs"]
    height = levels * contract["camera"]["grid_z_physical_scale"]
    vertices, faces = shell_mesh(length, width, height)
    body = kit.mesh("closed_module_shell", vertices, faces, material)
    bevel = body.modifiers.new("Soft manufactured edges", "BEVEL")
    bevel.width = 0.028 if style in {"wood", "foam"} else 0.018
    bevel.segments = 3
    bevel.affect = "EDGES"
    geometry = contract["styles"][style]["meshes_by_size"]["x".join(map(str, part["size_studs"]))]
    timber = env._material("module_unpainted_timber", (173, 126, 73), 0.57, kind="wood")
    copper = env._material("module_connector_brass", (176, 146, 79), 0.3, 0.64)
    for number, connector in enumerate(geometry["connectors"]):
        at = connector["centre"]
        if style == "foam":
            stud = kit.ball(
                f"soft_locating_dome_{number:02d}",
                (at[0], at[1], height + 0.06),
                0.29,
                material,
                (1, 1, 0.46),
            )
        else:
            radius, depth, top, segments, finish = {
                "lego": (0.30, 0.16, 0.30, 48, material),
                "wood": (0.17, 0.28, 0.17, 32, timber),
                "ceramic": (0.24, 0.16, 0.16, 48, material),
                "pcb": (0.22, 0.25, 0.22, 6, copper),
            }[style]
            stud = kit.cyl(
                f"connector_{number:02d}",
                (at[0], at[1], height + depth / 2),
                radius,
                depth,
                finish,
                vertices=segments,
                top=top,
            )
            edge = stud.modifiers.new("Rounded connector lip", "BEVEL")
            edge.width = 0.015
            edge.segments = 3
        if style == "lego":
            kit.ring(
                "connector_mould_witness",
                (at[0], at[1], height + 0.013),
                connector["radius"] * 0.985,
                0.0038,
                material,
            )
        if style == "pcb":
            # One threaded boss per recovered stud centre, with a dark socket.
            kit.cyl(
                "mounting_boss_socket",
                (at[0], at[1], height + 0.252),
                0.092,
                0.002,
                "dark",
                vertices=24,
            )
    if style == "lego":
        for a, b in [
            ((0.04, -width - 0.003, 0.14), (length - 0.04, -width - 0.003, 0.14)),
            ((-0.003, -0.04, 0.14), (-0.003, -width + 0.04, 0.14)),
        ]:
            kit.rod("fine_mould_parting_line", a, b, 0.0025, material)
    elif style == "wood":
        grain = env._material(
            "module_wood_endgrain_" + part["colour_class"],
            (173, 126, 73),
            0.6,
            kind="wood",
        )
        for node in grain.node_tree.nodes:
            if node.bl_idname == "ShaderNodeVectorMath" and node.operation == "MULTIPLY":
                node.inputs[1].default_value = (12, 12, 1)
        # Flush end-grain face veneer: preserves envelope and material identity.
        kit.box(
            "endgrain_face",
            (-0.0005, -width / 2, height / 2),
            (0.001, width - 0.09, height - 0.09),
            grain,
            0.001,
        )
        for z in (0.10, height - 0.10):
            kit.rod(
                "joinery_scribe",
                (0.06, -width - 0.001, z),
                (length - 0.06, -width - 0.001, z),
                0.002,
                material,
            )
        kit.box(
            "exposed_lower_joinery_band",
            (length / 2, -width - 0.001, 0.11),
            (length - 0.07, 0.003, 0.14),
            timber,
            0.003,
        )
    elif style == "ceramic":
        clay = env._material("module_unglazed_clay", (163, 128, 98), 0.83, kind="stone")
        for a, b in [
            ((0.03, -width - 0.001, 0.065), (length - 0.03, -width - 0.001, 0.065)),
            ((-0.001, -0.03, 0.065), (-0.001, -width + 0.03, 0.065)),
        ]:
            kit.rod("unglazed_foot_margin", a, b, 0.035, clay)
    elif style == "pcb":
        copper = env._material("module_trace_copper", (181, 142, 76), 0.34, 0.65)
        chip = env._material("module_chip_epoxy", (29, 34, 36), 0.63)
        # Side-board circuitry avoids adding false candidates to the protected stud grid.
        kit.box(
            "laminated_circuit_side",
            (length / 2, -width - 0.005, height * 0.48),
            (length - 0.18, 0.012, height * 0.48),
            material,
            0.007,
        )
        for z in (height * 0.31, height * 0.43):
            kit.rod(
                "etched_conductor",
                (0.16, -width - 0.014, z),
                (length - 0.16, -width - 0.014, z),
                0.009,
                copper,
            )
        kit.box(
            "flush_integrated_component",
            (length * 0.53, -width - 0.039, height * 0.55),
            (0.42, 0.06, 0.22),
            chip,
            0.012,
        )
        for x in np.linspace(length * 0.53 - 0.16, length * 0.53 + 0.16, 5):
            kit.box(
                "component_pin",
                (x, -width - 0.035, height * 0.55 - 0.13),
                (0.022, 0.048, 0.07),
                copper,
                0.003,
            )
    elif style == "foam":
        # A shallow manufacturing compression band and fine pores distinguish cut foam.
        for y in (-0.003, -width + 0.003):
            kit.rod(
                "foam_cutting_witness", (0.05, y, 0.08), (length - 0.05, y, 0.08), 0.003, material
            )
    for obj in root.children_recursive:
        obj.pass_index = 1
        obj.visible_shadow = True
    return root, {
        "id": part["id"],
        "colour_class": part["colour_class"],
        "dimensions_studs": part["size_studs"],
        "connector_count": length * width,
        "mesh_parts": kit.count,
        "style": style,
        "closed_solid_shell": True,
        "underside_receiving_recess": True,
    }


def setup_camera(contract, basis, size):
    camera_data = bpy.data.cameras.new("Calibrated fixed assembly camera")
    camera = bpy.data.objects.new("Calibrated fixed assembly camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = contract["camera"]["orthographic_vertical_span_studs"]
    camera_data.clip_start = 0.03
    camera_data.clip_end = 300
    camera_data.dof.use_dof = False
    pp = contract["camera"]["pixels_per_physical_stud"]
    ox, oy = contract["camera"]["origin_image_px"]
    # World origin must appear at the measured, off-centre source origin.
    centre = basis[:, 0] * ((256 - ox) / pp) + basis[:, 1] * ((oy - 256) / pp)
    matrix = np.eye(4)
    matrix[:3, :3] = basis
    matrix[:3, 3] = centre + basis[:, 2] * 60
    camera.matrix_world = Matrix(matrix.tolist())
    bpy.context.scene.camera = camera
    from bpy_extras.object_utils import world_to_camera_view

    points = np.array([[0, 0, 0], [4, -2, 1.2], [-6, 0, 6.0]])
    expected = points @ np.asarray(contract["camera"]["physical_to_image_matrix"]).T + [ox, oy]
    bpy.context.view_layer.update()
    got = []
    for p in points:
        uv = world_to_camera_view(bpy.context.scene, camera, Vector(p))
        got.append([uv.x * 512, (1 - uv.y) * 512])
    maximum = float(np.max(np.abs(np.asarray(got) - expected)))
    if maximum > 0.01:
        raise RuntimeError(f"Blender camera projection differs from contract by {maximum}px")
    return (
        camera,
        centre,
        {
            "type": "orthographic",
            "native_max_projection_error_px": maximum,
            "source_origin_px": [ox, oy],
            "output_scale": size / 512,
            "source_camera_preserved": True,
            "matrix_world": matrix.tolist(),
        },
    )


def physical_bbox(root, projection, origin):
    vertices = common.group_vertices(root)
    xy = vertices @ projection.T + origin
    return np.r_[xy.min(axis=0), xy.max(axis=0)], vertices


def annotation_frames(source, expected_sha):
    if sha(source) != expected_sha:
        raise ValueError("Source clip hash does not match modular geometry contract")
    ffmpeg = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"
    raw = subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(source), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        check=True,
        capture_output=True,
    ).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 512, 512, 3)
    if len(frames) != 52:
        raise ValueError("Instruction decode does not have all 52 source frames")
    layers, records = [], []
    yy, xx = np.mgrid[:512, :512]
    for index, frame in enumerate(frames):
        rgb = frame.astype(np.int16)
        alpha = np.zeros((512, 512), np.float32)
        # Real instruction-card paper is retained only while present in source.
        panel = frame[161:292, 71:181]
        panel_present = float(np.mean(np.min(panel, axis=2) > 245)) > 0.30
        if panel_present:
            alpha[160:293, 70:182] = 1
        badge = (xx - 31) ** 2 + (yy - 22) ** 2 <= 24**2
        alpha[badge] = 1
        dark_arrow = np.zeros((512, 512), bool)
        if index < 8:
            # Follow the arrow component from its observed callout-side stem.
            # A rectangular crop would either clip the long wall arrow or copy
            # dark edges of the existing assembly into the instruction sheet.
            dark = (rgb.max(axis=2) < 125) & (xx >= 175) & (xx < 350) & (yy > 175) & (yy < 390)
            seeds = np.argwhere(dark[200:238, 177:209]) + [200, 177]
            queue = deque(map(tuple, seeds.tolist()))
            while queue:
                y, x = queue.popleft()
                if dark_arrow[y, x] or not dark[y, x]:
                    continue
                dark_arrow[y, x] = True
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if 0 <= y + dy < 512 and 0 <= x + dx < 512:
                            queue.append((y + dy, x + dx))
            alpha[dark_arrow] = 1
            # The source wall's 2x4 callout visibly extends outside its card.
            callout_overflow = (
                (xx >= 50)
                & (xx < 71)
                & (yy >= 180)
                & (yy < 292)
                & (rgb[:, :, 0] > rgb[:, :, 1] + 60)
                & (rgb[:, :, 0] > rgb[:, :, 2] + 60)
            )
            alpha[callout_overflow] = 1
        halo = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 175) & (rgb[:, :, 2] < 165)
        # Exclude the original source callout, assembly, and other background pixels.
        alpha[halo] = 0.8
        rgb01 = frame.astype(np.float32) / 255
        linear = np.where(rgb01 <= 0.04045, rgb01 / 12.92, ((rgb01 + 0.055) / 1.055) ** 2.4)
        rgba = np.dstack([linear, alpha])
        layers.append(rgba)
        records.append(
            {
                "frame": index,
                "card_present": panel_present,
                "instruction_pixels": int(np.count_nonzero(alpha)),
                "halo_pixels": int(np.count_nonzero(halo)),
                "arrow_pixels": int(np.count_nonzero(dark_arrow)),
            }
        )
    if not records[0]["card_present"] or records[-1]["card_present"]:
        raise RuntimeError("Instruction paper segmentation failed source first/final visibility")
    return layers, records


def instruction_surface(camera, centre, basis, contract):
    span = contract["camera"]["orthographic_vertical_span_studs"]
    # Shared camera-facing presentation sheet; no physical answer components here.
    parent = common.empty("Timed source instruction presentation")
    kit = env._Kit(parent, (227, 222, 202))
    z = centre + basis[:, 2] * 55
    corners = [
        z + basis[:, 0] * x + basis[:, 1] * y
        for x, y in [
            (-span / 2, -span / 2),
            (span / 2, -span / 2),
            (span / 2, span / 2),
            (-span / 2, span / 2),
        ]
    ]
    image = bpy.data.images.new(
        "Timed original instruction texture", width=512, height=512, alpha=True
    )
    image.alpha_mode = "STRAIGHT"
    image.colorspace_settings.name = "Non-Color"
    material = bpy.data.materials.new("Timed source instruction projection")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    mix = nodes.new("ShaderNodeMixShader")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    emission = nodes.new("ShaderNodeEmission")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.interpolation = "Linear"
    links.new(texture.outputs["Color"], emission.inputs["Color"])
    links.new(texture.outputs["Alpha"], mix.inputs[0])
    links.new(transparent.outputs[0], mix.inputs[1])
    links.new(emission.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])
    obj = kit.mesh("shared_instruction_sheet", [list(v) for v in corners], [(0, 1, 2, 3)], material)
    uv = obj.data.uv_layers.new(name="Instruction source UV")
    for loop, xy in zip(obj.data.loops, [(0, 0), (1, 0), (1, 1), (0, 1)], strict=True):
        uv.data[loop.index].uv = xy
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_camera = True
    return image


def build_fixture(contract, to_world):
    spec = contract["fixture"]
    root = common.empty("Neutral nonanswer rear assembly fixture")
    root["answer_bearing"] = False
    kit = env._Kit(root, (148, 155, 155))
    for record in spec["rails"] + spec["uprights"]:
        a = to_world @ record["start_grid"]
        b = to_world @ record["end_grid"]
        kit.rod("continuous_rear_support_rail", a, b, record["radius_studs"], "metal")
    # Continuous ledges support every grid row equally; no target-specific tab
    # introduces an extra placement cue before the incoming part arrives.
    for rail in spec["rails"]:
        a = to_world @ rail["start_grid"]
        b = to_world @ rail["end_grid"]
        kit.box(
            "continuous_rear_support_ledge",
            ((a[0] + b[0]) / 2, 0.07, a[2] - 0.03),
            (abs(b[0] - a[0]), 0.34, 0.06),
            "metal",
            0.012,
        )
    for upright in spec["uprights"]:
        p = to_world @ upright["start_grid"]
        kit.box("fixture_mounting_foot", (p[0], p[1], 0.035), (0.5, 0.48, 0.07), "metal", 0.025)
    for obj in root.children_recursive:
        obj.visible_shadow = True
    return {
        "mesh_parts": kit.count,
        "answer_bearing": False,
        "construction": (
            "continuous rear frame, uniform full-width support ledges, "
            "neutral mounting feet; no target-specific tabs"
        ),
        "source_added_context": True,
    }


def decorate(design, assets, projection, origin, protected):
    key, spec = env.environment_spec(design)
    surface, surface_record = env._pbr_surface(SimpleNamespace(assets=assets), key, spec)
    stage = common.empty("Fixed " + spec["title"])
    kit = env._Kit(stage, spec["accent_rgb"])
    kit.box("continuous_work_surface", (0, 0, -0.17), (44, 44, 0.32), surface, 0.035)
    # Under-edge layered construction gives a workshop surface rather than a flat image.
    kit.box("worktop_substrate", (0, 0, -0.37), (44, 44, 0.12), "wood", 0.025)
    floor = env._material("modular_room_floor", (153, 151, 139), 0.9, kind="concrete")
    kit.box("room_floor", (0, 0, -4.1), (150, 150, 0.15), floor, 0.02)
    for x in (-20.5, 20.5):
        for y in (-20.5, 20.5):
            kit.box("workbench_leg", (x, y, -2.2), (0.55, 0.55, 3.8), "wood", 0.04)
    occupied, records = [], []
    inverse = np.linalg.inv(projection[:, :2])
    centres = [(75, 390), (91, 93), (288, 474), (465, 370), (72, 305), (210, 90), (468, 150)]
    for index, prop in enumerate(spec["props"]):
        root = common.empty("Context " + prop)
        root.parent = stage
        propkit = env._Kit(root, spec["accent_rgb"])
        env._prop(propkit, prop)
        choices = []
        for scale in (2.0, 1.6, 1.25, 1.0, 0.8):
            root.scale = (scale,) * 3
            for px, py in centres:
                target = inverse @ (np.array([px, py]) - origin)
                root.location = (float(target[0]), float(target[1]), 0.008)
                root.rotation_euler.z = math.radians((index * 47 + 13) % 180)
                box, vertices = physical_bbox(root, projection, origin)
                if box[0] < 8 or box[1] < 45 or box[2] > 504 or box[3] > 504:
                    continue
                if any(not common.disjoint(box, p, margin=8) for p in protected + occupied):
                    continue
                footprint = np.r_[vertices.min(axis=0)[:2], vertices.max(axis=0)[:2]]
                choices.append(
                    (
                        float(np.prod(box[2:] - box[:2])),
                        scale,
                        root.location.copy(),
                        root.rotation_euler.copy(),
                        box,
                        footprint,
                    )
                )
        if not choices:
            raise RuntimeError(f"No nonoccluding physical location for required prop {prop}")
        _, scale, at, rotation, box, footprint = max(choices, key=lambda item: item[0])
        root.scale = (scale,) * 3
        root.location = at
        root.rotation_euler = rotation
        occupied.append(box)
        for obj in root.children_recursive:
            obj.visible_shadow = True
        records.append(
            {
                "id": prop,
                "mesh_parts": propkit.count,
                "scale": scale,
                "physical_location": list(at),
                "native_projected_bbox": box.tolist(),
                "protected_overlap": False,
                "footprint": footprint.tolist(),
            }
        )
    return {
        "environment": key,
        "working_surface": surface_record,
        "prop_count": len(records),
        "props": records,
        "placement": "fixed real props outside all native-frame subject and instruction bounds",
    }


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--device", default="optix")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--preview-size", type=int, default=1280)
    parser.add_argument("--probe", action="store_true")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace.is_file() or namespace.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("O25 rendering requires a svcl-self-improve GPU pod")
    started = time.monotonic()
    plan = json.loads(args.plan.read_text())
    raw = plan.get("geometry_contract")
    if isinstance(raw, dict):
        raw = raw.get("path")
    contract_path = Path(raw) if raw else Path(plan["state"]).parent / "modular-scene.json"
    if not contract_path.is_absolute():
        contract_path = args.plan.parent / contract_path
    contract = json.loads(contract_path.read_text())
    to_world, projection, basis = validate(contract)
    design = plan["natural_design"]
    style = style_for(design)
    size = args.preview_size or 1280
    if size < 400 or size % 2:
        raise ValueError("Render size must be even and at least 400px")
    scene = common.configure(size, args.samples or 48, args.threads or 6)
    scene.render.fps = 15
    scene.frame_end = 52
    devices = common.enable_device(args.device)
    args.out.mkdir(parents=True, exist_ok=True)
    origin = np.asarray(contract["camera"]["origin_image_px"])
    camera, centre, camera_record = setup_camera(contract, basis, size)
    records, roots, protected = [], [], []
    for part in contract["static_parts"] + [contract["incoming_part"]]:
        root, record = build_module(part, style, contract)
        root.location = to_world @ part["position_grid"]
        records.append(record)
        roots.append(root)
        if part["id"] != "incoming":
            box, _ = physical_bbox(root, projection, origin)
            protected.append(box)
    moving = roots[-1]
    for pose in contract["trajectory"]["poses"]:
        if pose["visible"]:
            moving.location = to_world @ pose["position_grid"]
            box, _ = physical_bbox(moving, projection, origin)
            protected.append(box)
    moving.location = to_world @ contract["incoming_part"]["position_grid"]
    protected.extend(
        [
            np.array([65, 155, 185, 299]),
            np.array([175, 175, 265, 390])
            if contract["sample"] == "00000"
            else np.array([175, 175, 346, 322]),
            np.array([0, 0, 62, 57]),
        ]
    )
    fixture_record = build_fixture(contract, to_world)
    dressing = decorate(design, args.assets_root, projection, origin, protected)
    lighting = common.setup_world(args.assets_root)
    source = Path(plan.get("source_video", contract["source"]))
    instruction_images, instruction_records = annotation_frames(source, contract["source_sha256"])
    image = instruction_surface(camera, centre, basis, contract)
    frames_dir = args.out / "frames"
    frames_dir.mkdir(exist_ok=True)
    indices = [0, 26, 51] if args.probe else list(range(52))
    print(
        f"MODULAR_BUILT parts={len(roots)} props={dressing['prop_count']} style={style}", flush=True
    )
    build_seconds = time.monotonic() - started
    cache, renders = {}, 0
    for index in indices:
        scene.frame_set(index + 1)
        pose = contract["trajectory"]["poses"][index]
        moving.location = to_world @ pose["position_grid"]
        for obj in moving.children_recursive:
            obj.hide_render = not pose["visible"]
        rgba = instruction_images[index]
        image.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).ravel())
        image.update()
        key = (pose["visible"], *pose["position_grid"], hashlib.sha256(rgba.tobytes()).hexdigest())
        target = frames_dir / f"frame_{index:06d}.png"
        if key in cache:
            shutil.copyfile(cache[key], target)
        else:
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            cache[key] = target
            renders += 1
        print(f"MODULAR_FRAME {index + 1}/52", flush=True)
    for label, index in [("first", 0), ("mid", 26), ("last", 51)]:
        shutil.copyfile(frames_dir / f"frame_{index:06d}.png", args.out / f"probe_{label}.png")
    video = (
        common.encode(args.out, 15, 52, size)
        if not args.probe
        else {"verified": False, "reason": "three-frame probe only"}
    )
    record = {
        "status": "probe" if args.probe else "rendered",
        "family": "O-25",
        "sample": contract["sample"],
        "campaign": "blender-natural-2500-20260917",
        "execution_namespace": "svcl-self-improve",
        "enabled_devices": devices,
        "frames_rendered": len(indices),
        "cycles_renders": renders,
        "native_frame_count": 52,
        "native_fps": 15,
        "output": {"width": size, "height": size},
        "video": video,
        "natural_design": design,
        "subject": {
            "parts": records,
            "count_initial": contract["physical_object_count_initial"],
            "count_final": contract["physical_object_count_final"],
            "style": style,
        },
        "dressing": dressing,
        "lighting": lighting,
        "camera": camera_record,
        "fixture": fixture_record,
        "instruction_frames": instruction_records,
        "geometry_contract": {
            "path": str(contract_path),
            "sha256": sha(contract_path),
            "source_video_sha256": contract["source_sha256"],
            "source_validation": contract["validation"],
            "assumptions": contract["assumptions"],
        },
        "presentation_conversion": {
            "source_pose_timing_replayed": True,
            "source_grid_occupancy_preserved": True,
            "native_camera_preserved": True,
            "closed_body_faces_added": True,
            "source_omits_some_side_faces": True,
            "connector_cap_offset_native_px": {
                "lego": 3.2,
                "wood": 5.6,
                "ceramic": 3.2,
                "pcb": 5.0,
                "foam": 3.868,
            }[style],
            "connector_geometry": (
                "material-specific connector geometry at exact source grid XY; "
                "caps sit above the schematic grid plane"
            ),
            "rear_fixture_added": "neutral continuous nonanswer support for source overhangs",
            "instructions": (
                "source-timed camera-facing annotation sheet; "
                "only instruction card, badge, arrow and halo copied"
            ),
            "motion_interpretation": (
                "measured assembly presentation animation with depth fixed "
                "at target row; no unconstrained physics claim"
            ),
            "naturalised_silhouette_matches_source": False,
        },
        "visual_review": "pending",
        "semantic_review": "pending",
        "build_seconds": round(build_seconds, 3),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "source_sha256": sha(__file__),
    }
    common.write_json(args.out / "render.json", record)
    print("MODULAR_COMPLETE " + record["status"], flush=True)


if __name__ == "__main__":
    main()
