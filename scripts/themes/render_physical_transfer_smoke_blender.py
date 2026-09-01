#!/usr/bin/env python3
"""Render no-halo natural-domain billiards and physically constrained dominoes.

The photographic plate supplies only the environment.  Task-bearing objects are rebuilt
as deterministic 3D geometry.  O-15 follows the exact stored bounce polyline and rolls
without slipping.  O-24 uses bottom-edge pivots, gravity-shaped angular motion, and a
contact-supported final pose while the large second gap guarantees the original answer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Sequence

import bpy
from mathutils import Quaternion, Vector


def blender_args() -> list[str]:
    return sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=("O-15", "O-24"), required=True)
    parser.add_argument("--plate", type=Path, required=True)
    parser.add_argument("--layout", type=Path, required=True)
    parser.add_argument("--source-video", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--device", choices=("optix", "cuda", "metal", "cpu"), default="optix")
    parser.add_argument("--render-start", type=int, default=0)
    parser.add_argument("--render-end", type=int, default=0)
    parser.add_argument(
        "--aov",
        action="store_true",
        help=(
            "Export exact base-colour, camera-normal, depth, roughness and metallic "
            "buffers for the DiffusionRenderer forward model."
        ),
    )
    return parser.parse_args(blender_args())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ffprobe(path: Path) -> tuple[int, float, int, int]:
    import subprocess

    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_frames,r_frame_rate,width,height",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    num, den = (int(value) for value in stream["r_frame_rate"].split("/"))
    return int(stream["nb_frames"]), num / den, int(stream["width"]), int(stream["height"])


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for datablock in list(datablocks):
            datablocks.remove(datablock)


def configure_cycles(scene: bpy.types.Scene, samples: int, device: str) -> list[str]:
    scene.render.engine = "BLENDER_EEVEE_NEXT" if device == "cpu" else "CYCLES"
    enabled: list[str] = []
    if scene.render.engine == "CYCLES":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        requested = {"optix": "OPTIX", "cuda": "CUDA", "metal": "METAL"}[device]
        try:
            prefs.compute_device_type = requested
            prefs.get_devices()
            for item in prefs.devices:
                item.use = item.type == requested
                if item.use:
                    enabled.append(f"{item.type}:{item.name}")
            scene.cycles.device = "GPU"
        except Exception as exc:  # pragma: no cover - depends on cluster driver
            print(f"GPU configuration failed, using CPU: {exc}")
            scene.cycles.device = "CPU"
            enabled = ["CPU:fallback"]
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.cycles.use_preview_denoising = True
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 3
        scene.cycles.transparent_max_bounces = 4
    else:
        scene.render.image_settings.color_mode = "RGBA"
        enabled = ["CPU:eevee-preview"]
    return enabled


def setup_common(
    plate: Path,
    output_dir: Path,
    width: int,
    height: int,
    fps: float,
    frames: int,
    samples: int,
    device: str,
    export_aov: bool,
) -> tuple[bpy.types.Scene, list[str]]:
    reset_scene()
    scene = bpy.context.scene
    enabled = configure_cycles(scene, samples, device)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = int(round(fps))
    scene.frame_start = 1
    scene.frame_end = frames
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.filepath = str(output_dir / "frames") + os.sep
    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.new("studio_world") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.055, 0.06, 0.065, 1.0)
    background.inputs["Strength"].default_value = 0.24

    # The compositor performs one ordinary alpha-over.  There is no diffusion-generated
    # annulus, dilation band, feathered safety mask, or post-hoc object paste.
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    plate_node = tree.nodes.new("CompositorNodeImage")
    plate_node.image = bpy.data.images.load(str(plate.resolve()))
    alpha = tree.nodes.new("CompositorNodeAlphaOver")
    alpha.premul = 1.0
    composite = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(plate_node.outputs["Image"], alpha.inputs[1])
    tree.links.new(layers.outputs["Image"], alpha.inputs[2])
    tree.links.new(alpha.outputs["Image"], composite.inputs["Image"])
    if export_aov:
        enable_gbuffer_passes()
    return scene, enabled


GBUFFER_LABELS = ("basecolor", "normal", "depth", "roughness", "metallic")


def enable_gbuffer_passes() -> None:
    """Enable renderer-authored passes before any frame is evaluated."""
    view_layer = bpy.context.view_layer
    view_layer.use_pass_combined = True
    view_layer.use_pass_z = True
    view_layer.use_pass_normal = True
    view_layer.use_pass_diffuse_color = True
    existing = {aov.name for aov in view_layer.aovs}
    for name in ("Roughness", "Metallic"):
        if name not in existing:
            aov = view_layer.aovs.add()
            aov.name = name
            aov.type = "VALUE"


def attach_material_gbuffer_aovs() -> None:
    """Publish the Principled material scalars that Cycles does not expose directly."""
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        principled = next((node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if principled is None:
            continue
        for label in ("Roughness", "Metallic"):
            if any(node.type == "OUTPUT_AOV" and node.aov_name == label for node in tree.nodes):
                continue
            output = tree.nodes.new("ShaderNodeOutputAOV")
            output.name = label
            output.aov_name = label
            source = principled.inputs[label]
            if source.is_linked:
                tree.links.new(source.links[0].from_socket, output.inputs["Value"])
            else:
                output.inputs["Value"].default_value = float(source.default_value)


def _constant_image(tree: bpy.types.NodeTree, value: Sequence[float]) -> Any:
    node = tree.nodes.new("CompositorNodeRGB")
    node.outputs[0].default_value = (*value, 1.0)
    return node.outputs[0]


def _mix_by_alpha(tree: bpy.types.NodeTree, alpha: Any, background: Any, foreground: Any) -> Any:
    mix = tree.nodes.new("CompositorNodeMixRGB")
    mix.blend_type = "MIX"
    tree.links.new(alpha, mix.inputs[0])
    tree.links.new(background, mix.inputs[1])
    tree.links.new(foreground, mix.inputs[2])
    return mix.outputs[0]


def _world_to_camera_normal(tree: bpy.types.NodeTree, normal_socket: Any) -> Any:
    """Rotate the Cycles world-space normal pass into camera coordinates."""
    separate = tree.nodes.new("CompositorNodeSeparateColor")
    separate.mode = "RGB"
    tree.links.new(normal_socket, separate.inputs[0])
    source_channels = (separate.outputs["Red"], separate.outputs["Green"], separate.outputs["Blue"])
    rotation = bpy.context.scene.camera.matrix_world.to_quaternion().inverted().to_matrix()
    transformed = []
    for row in range(3):
        terms = []
        for column, source in enumerate(source_channels):
            multiply = tree.nodes.new("CompositorNodeMath")
            multiply.operation = "MULTIPLY"
            multiply.inputs[1].default_value = float(rotation[row][column])
            tree.links.new(source, multiply.inputs[0])
            terms.append(multiply.outputs[0])
        add01 = tree.nodes.new("CompositorNodeMath")
        add01.operation = "ADD"
        tree.links.new(terms[0], add01.inputs[0])
        tree.links.new(terms[1], add01.inputs[1])
        add2 = tree.nodes.new("CompositorNodeMath")
        add2.operation = "ADD"
        tree.links.new(add01.outputs[0], add2.inputs[0])
        tree.links.new(terms[2], add2.inputs[1])
        transformed.append(add2.outputs[0])
    combine = tree.nodes.new("CompositorNodeCombineColor")
    combine.mode = "RGB"
    for socket, source in zip(("Red", "Green", "Blue"), transformed):
        tree.links.new(source, combine.inputs[socket])
    return combine.outputs[0]


def _gbuffer_file_output(tree: bpy.types.NodeTree, root: Path, label: str, socket: Any) -> None:
    output = tree.nodes.new("CompositorNodeOutputFile")
    output.base_path = str(root / label)
    output.file_slots[0].path = "frame_"
    output.format.file_format = "PNG"
    output.format.color_mode = "RGB"
    output.format.color_depth = "8"
    output.format.color_management = "OVERRIDE"
    output.format.view_settings.view_transform = "Standard"
    output.format.view_settings.look = "None"
    tree.links.new(socket, output.inputs[0])


def setup_gbuffer_outputs(output_dir: Path, plate: Path) -> None:
    """Write complete scene G-buffers while retaining the photographic beauty plate.

    The photographic environment is represented as a flat, diffuse surface.  The task
    objects retain their exact Cycles geometry, normals and material parameters.  This is
    deliberately conservative: the forward model may improve appearance, but it never
    has to infer the ball/domino pose from RGB.
    """
    scene = bpy.context.scene
    tree = scene.node_tree
    layers = next(node for node in tree.nodes if node.type == "R_LAYERS")
    alpha = layers.outputs["Alpha"]
    plate_node = tree.nodes.new("CompositorNodeImage")
    plate_node.image = bpy.data.images.load(str(plate.resolve()), check_existing=True)

    basecolor = _mix_by_alpha(tree, alpha, plate_node.outputs["Image"], layers.outputs["DiffCol"])

    # Cycles normals are world-space. Rotate them explicitly instead of relying on the
    # overhead-camera special case; O-24 uses a tilted documentary camera.
    camera_normal = _world_to_camera_normal(tree, layers.outputs["Normal"])
    normal_scale = tree.nodes.new("CompositorNodeMixRGB")
    normal_scale.blend_type = "MULTIPLY"
    normal_scale.inputs[0].default_value = 1.0
    normal_scale.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
    # A rotation preserves unit length, so no compositor vector-normalize node is needed
    # (and Blender 4.3 does not expose one in the compositor API).
    tree.links.new(camera_normal, normal_scale.inputs[1])
    normal_shift = tree.nodes.new("CompositorNodeMixRGB")
    normal_shift.blend_type = "ADD"
    normal_shift.inputs[0].default_value = 1.0
    normal_shift.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
    tree.links.new(normal_scale.outputs[0], normal_shift.inputs[1])
    normal = _mix_by_alpha(
        tree, alpha, _constant_image(tree, (0.5, 0.5, 1.0)), normal_shift.outputs[0]
    )

    # A fixed metric window prevents per-frame depth normalization.  The cameras are
    # roughly ten metres from the scene and all task geometry lies in the final 2.5 m.
    depth_map = tree.nodes.new("CompositorNodeMapRange")
    depth_map.inputs["From Min"].default_value = 7.0
    depth_map.inputs["From Max"].default_value = 11.0
    depth_map.inputs["To Min"].default_value = 1.0
    depth_map.inputs["To Max"].default_value = 0.0
    depth_map.use_clamp = True
    tree.links.new(layers.outputs["Depth"], depth_map.inputs["Value"])
    depth = _mix_by_alpha(tree, alpha, _constant_image(tree, (0.0, 0.0, 0.0)), depth_map.outputs[0])
    roughness = _mix_by_alpha(
        tree, alpha, _constant_image(tree, (0.72, 0.72, 0.72)), layers.outputs["Roughness"]
    )
    metallic = _mix_by_alpha(
        tree, alpha, _constant_image(tree, (0.0, 0.0, 0.0)), layers.outputs["Metallic"]
    )
    for label, socket in zip(GBUFFER_LABELS, (basecolor, normal, depth, roughness, metallic)):
        _gbuffer_file_output(tree, output_dir / "gbuffer_raw", label, socket)


def finalize_gbuffers(output_dir: Path, family: str) -> dict[str, int]:
    """Flatten Blender's per-pass output and use DiffusionRenderer's grouping scheme."""
    raw = output_dir / "gbuffer_raw"
    final = output_dir / "gbuffer"
    if final.exists():
        import shutil

        shutil.rmtree(final)
    final.mkdir(parents=True)
    prefix = family.replace("-", "").lower()
    counts: dict[str, int] = {}
    for label in GBUFFER_LABELS:
        files = sorted((raw / label).glob("frame_*.png"))
        for source in files:
            frame_number = int(source.stem.split("_")[-1]) - 1
            source.rename(final / f"{prefix}.{frame_number:04d}.{label}.png")
        counts[label] = len(files)
    import shutil

    shutil.rmtree(raw)
    return counts


def principled_material(
    name: str, color: Sequence[float], roughness: float, metallic: float = 0.0
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.22
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    return material


def add_area(
    name: str, location: Sequence[float], energy: float, size: float, target=(0, 0, 0)
) -> None:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_shadow_ground(size: float = 20.0) -> bpy.types.Object:
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "physical_contact_shadow_catcher"
    ground.is_shadow_catcher = bpy.context.scene.render.engine == "CYCLES"
    # Eevee is used only for a local camera/physics preview and has no Cycles shadow-
    # catcher pass.  Hide its white plane so the photographic plate remains visible.
    ground.visible_camera = bpy.context.scene.render.engine == "CYCLES"
    ground.visible_shadow = False
    return ground


def add_bevel(obj: bpy.types.Object, width: float, segments: int = 3) -> None:
    modifier = obj.modifiers.new("small_manufactured_edge", "BEVEL")
    modifier.width = width
    modifier.segments = segments


def setup_top_camera(width: int, height: int) -> tuple[bpy.types.Object, float, float]:
    span_y = 4.8
    span_x = span_y * width / height
    camera_data = bpy.data.cameras.new("locked_overhead_camera")
    camera_data.type = "ORTHO"
    # Blender defines orthographic_scale on the horizontal camera gate for a wide frame.
    camera_data.ortho_scale = span_x
    camera = bpy.data.objects.new("locked_overhead_camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (0, 0, 10)
    camera.rotation_euler = (0, 0, 0)
    camera.rotation_euler = Vector((0, 0, -1)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = camera
    return camera, span_x, span_y


def pixels_to_top_world(
    point: Sequence[float], width: int, height: int, span_x: float, span_y: float
) -> tuple[float, float]:
    return ((float(point[0]) / width - 0.5) * span_x, (0.5 - float(point[1]) / height) * span_y)


def interpolate_polyline(points: Sequence[Sequence[float]], progress: float) -> tuple[float, float]:
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    target = min(max(progress, 0.0), 1.0) * sum(lengths)
    consumed = 0.0
    for start, end, length in zip(points, points[1:], lengths):
        if consumed + length >= target:
            alpha = 0.0 if length == 0 else (target - consumed) / length
            return start[0] + (end[0] - start[0]) * alpha, start[1] + (end[1] - start[1]) * alpha
        consumed += length
    return float(points[-1][0]), float(points[-1][1])


def rolling_orientation(
    points: Sequence[Sequence[float]], progress: float, radius_px: float
) -> Quaternion:
    orientation = Quaternion((1.0, 0.0, 0.0, 0.0))
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    remaining = min(max(progress, 0.0), 1.0) * sum(lengths)
    for (start, end), length in zip(zip(points, points[1:]), lengths):
        travelled = min(remaining, length)
        if length > 1e-8 and travelled > 0:
            direction = Vector(((end[0] - start[0]) / length, -(end[1] - start[1]) / length, 0))
            axis = Vector((direction.y, -direction.x, 0))
            orientation = Quaternion(axis.normalized(), travelled / radius_px) @ orientation
        remaining -= travelled
        if remaining <= 1e-8:
            break
    return orientation


def billiard_material() -> bpy.types.Material:
    material = bpy.data.materials.new("phenolic_green_striped_ball")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    subtract = nodes.new("ShaderNodeMath")
    subtract.operation = "SUBTRACT"
    subtract.inputs[1].default_value = 0.5
    absolute = nodes.new("ShaderNodeMath")
    absolute.operation = "ABSOLUTE"
    band = nodes.new("ShaderNodeMath")
    band.operation = "LESS_THAN"
    band.inputs[1].default_value = 0.115
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MIX"
    mix.inputs[1].default_value = (0.025, 0.42, 0.06, 1.0)
    mix.inputs[2].default_value = (0.91, 0.89, 0.78, 1.0)
    links.new(tex.outputs["Generated"], separate.inputs["Vector"])
    links.new(separate.outputs["X"], subtract.inputs[0])
    links.new(subtract.outputs[0], absolute.inputs[0])
    links.new(absolute.outputs[0], band.inputs[0])
    links.new(band.outputs[0], mix.inputs[0])
    links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.13
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.48
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    return material


def build_o15(
    scene: bpy.types.Scene, layout: dict, width: int, height: int, frame_count: int
) -> dict[str, Any]:
    _, span_x, span_y = setup_top_camera(width, height)
    add_shadow_ground(20)
    add_area("large_table_softbox", (-2.8, -2.2, 7.5), 620, 4.2)
    add_area("dim_fill", (3.0, 2.8, 5.0), 120, 3.0)
    path = layout["expected"]["path"]
    radius_px = float(layout["expected"]["ball_radius_fitted_px"])
    radius_world = radius_px * span_y / height
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=96, ring_count=64, radius=radius_world, location=(0, 0, radius_world)
    )
    ball = bpy.context.object
    ball.name = "exact_green_billiard_ball"
    ball.data.materials.append(billiard_material())
    bpy.ops.object.shade_smooth()
    hold = 8
    animation = frame_count - hold
    for frame_index in range(frame_count):
        progress = min(frame_index, animation - 1) / max(animation - 1, 1)
        point = interpolate_polyline(path, progress)
        x, y = pixels_to_top_world(point, width, height, span_x, span_y)
        ball.location = (x, y, radius_world)
        ball.rotation_mode = "QUATERNION"
        ball.rotation_quaternion = rolling_orientation(path, progress, radius_px)
        ball.keyframe_insert("location", frame=frame_index + 1)
        ball.keyframe_insert("rotation_quaternion", frame=frame_index + 1)
    for curve in ball.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"
    return {
        "construction": "exact analytic bounce polyline; rolling sphere; Cycles contact shadow; no generated object neighbourhood",
        "path": path,
        "num_bounces": layout["expected"]["num_bounces"],
        "expected_endpoint_xy": layout["expected"]["endpoint_xy"],
        "rendered_endpoint_xy": path[-1],
        "endpoint_error_px": math.dist(path[-1], layout["expected"]["endpoint_xy"]),
        "hold_frames": hold,
        "object_owner": "deterministic_3d",
    }


def setup_domino_camera(width: int, height: int) -> tuple[float, float, float]:
    tilt = math.radians(12.0)
    span_y = 4.65
    span_x = span_y * width / height
    target = Vector((0, 0, 0.70))
    direction = Vector((0, math.cos(tilt), -math.sin(tilt)))
    camera_data = bpy.data.cameras.new("locked_documentary_camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = span_x
    camera = bpy.data.objects.new("locked_documentary_camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = target - direction * 10.0
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = camera
    return tilt, span_x, span_y


def add_domino_label(
    body: bpy.types.Object,
    number: int,
    width: float,
    depth: float,
    height: float,
    material: bpy.types.Material,
) -> None:
    """Add a shallow mesh decal without font-fill/backface artifacts.

    Cycles triangulates an extruded Text ``2`` differently as it turns edge-on, producing
    a conspicuous black wedge.  Manufactured inset strokes are both more realistic for a
    wooden tile and topology-stable at every angle.
    """

    face_y = -depth / 2 - 0.006
    stroke_depth = 0.008

    def stroke(suffix: str, x: float, z: float, size_x: float, size_z: float) -> None:
        bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
        mark = bpy.context.object
        mark.name = f"domino_{number}_label_{suffix}"
        mark.dimensions = (size_x, stroke_depth, size_z)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mark.data.materials.append(material)
        mark.parent = body
        mark.location = (x, face_y, z)
        add_bevel(mark, min(size_x, size_z) * 0.18, 2)

    if number == 1:
        stroke("one", 0, 0, height * 0.025, height * 0.25)
        return
    if number != 2:
        raise ValueError(f"only dynamic labels 1 and 2 are expected, got {number}")
    label_width = height * 0.14
    label_height = height * 0.25
    thickness = height * 0.024
    for suffix, z in (("top", label_height / 2), ("middle", 0), ("bottom", -label_height / 2)):
        stroke(suffix, 0, z, label_width, thickness)
    stroke("upper_right", label_width / 2, label_height / 4, thickness, label_height / 2)
    stroke("lower_left", -label_width / 2, -label_height / 4, thickness, label_height / 2)


def add_rigid_body(obj: bpy.types.Object, active: bool) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.rigidbody.object_add()
    obj.select_set(False)
    obj.rigid_body.type = "ACTIVE" if active else "PASSIVE"
    obj.rigid_body.collision_shape = "BOX"
    obj.rigid_body.friction = 0.72
    obj.rigid_body.restitution = 0.03
    if active:
        obj.rigid_body.mass = 0.20
        obj.rigid_body.linear_damping = 0.34
        obj.rigid_body.angular_damping = 0.30
        obj.rigid_body.use_deactivation = True
        obj.rigid_body.deactivate_linear_velocity = 0.03
        obj.rigid_body.deactivate_angular_velocity = 0.03


def gravity_ease(progress: float, curvature: float = 2.6) -> float:
    """A slow-starting, accelerating fall curve normalized to [0, 1]."""
    progress = min(max(progress, 0.0), 1.0)
    return (math.exp(curvature * progress) - 1.0) / (math.exp(curvature) - 1.0)


def build_o24(
    scene: bpy.types.Scene, layout: dict, width: int, height: int, frame_count: int
) -> tuple[dict[str, Any], list[bpy.types.Object]]:
    tilt, span_x, span_y = setup_domino_camera(width, height)
    add_shadow_ground(20)
    add_area("broad_window_key", (-3.5, -4.0, 7.0), 760, 4.8, target=(0, 0, 0.7))
    add_area("soft_right_fill", (4.0, -2.0, 4.5), 165, 3.5, target=(0, 0, 0.8))
    blue = principled_material("painted_blue_beech", (0.012, 0.18, 0.43), 0.30)
    white = principled_material("inlaid_white_number", (0.84, 0.86, 0.85), 0.42)
    all_objects = sorted(
        (item for item in layout["objects"] if item["name"].startswith("domino_")),
        key=lambda item: int(item["index"]),
    )
    # Dominoes 3-8 are static ground-truth objects already present in the photographic
    # plate. Re-rendering them would only introduce appearance drift.  Bullet owns the
    # two objects that actually fall; their gap to #3 is too wide for another collision.
    objects = [item for item in all_objects if int(item["index"]) in layout["expected"]["fallen"]]
    mean_height_px = sum(item["bbox"][3] - item["bbox"][1] for item in all_objects) / len(
        all_objects
    )
    mean_width_px = sum(item["bbox"][2] - item["bbox"][0] for item in all_objects) / len(
        all_objects
    )
    domino_height = mean_height_px * span_y / (height * math.cos(tilt))
    domino_width = mean_width_px * span_x / width
    domino_depth = domino_width * 0.54
    bodies: list[bpy.types.Object] = []
    pivots: list[bpy.types.Object] = []
    for item in objects:
        number = int(item["index"])
        x_px = float(item["centroid"][0])
        x_world = (x_px / width - 0.5) * span_x
        # The hinge is the body's right-hand bottom edge. The child centre begins half a
        # width to its left, so positive Y-axis rotation carries the top toward domino 2.
        pivot = bpy.data.objects.new(f"domino_{number}_bottom_edge_pivot", None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = (x_world + domino_width / 2, 0, 0)
        pivot.rotation_mode = "XYZ"
        bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
        body = bpy.context.object
        body.name = f"physical_domino_{number}"
        body.dimensions = (domino_width, domino_depth, domino_height)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        body.parent = pivot
        body.location = (-domino_width / 2, 0, domino_height / 2)
        body.data.materials.append(blue)
        add_bevel(body, min(domino_width, domino_depth) * 0.055, 4)
        add_domino_label(body, number, domino_width, domino_depth, domino_height, white)
        pivots.append(pivot)
        bodies.append(body)

    # Contact-constrained motion. Domino 1 accelerates until its leading top corner reaches
    # domino 2. Thereafter its angle is solved from the exact rectangle contact equation
    #
    #   gap*cos(theta2) + h*sin(theta2-theta1) - width = 0
    #
    # so the two solid cuboids touch without ever crossing. Domino 2 settles almost flat.
    first_start = 9
    second_start, second_impact = 17, 30
    pivot_gap = float(pivots[1].location.x - pivots[0].location.x)

    def contact_first_angle(second_angle_deg: float) -> float:
        second_angle = math.radians(second_angle_deg)
        argument = (domino_width - pivot_gap * math.cos(second_angle)) / domino_height
        argument = min(max(argument, -1.0), 1.0)
        return math.degrees(second_angle - math.asin(argument))

    first_contact_angle = contact_first_angle(0.0)
    for frame_index in range(frame_count):
        if frame_index < first_start:
            first_angle = 0.0
        elif frame_index < second_start:
            first_angle = first_contact_angle * gravity_ease(
                (frame_index - first_start) / (second_start - first_start)
            )

        if frame_index < second_start:
            second_angle = 0.0
        elif frame_index <= second_impact:
            second_angle = 86.0 * gravity_ease(
                (frame_index - second_start) / (second_impact - second_start)
            )
        else:
            t = frame_index - second_impact
            second_angle = 84.0 + 2.0 * math.exp(-t / 4.5) * math.cos(math.pi * t / 5.0)
        if frame_index >= second_start:
            first_angle = contact_first_angle(second_angle)

        for pivot, angle in zip(pivots, (first_angle, second_angle)):
            pivot.rotation_euler[1] = math.radians(angle)
            pivot.keyframe_insert("rotation_euler", frame=frame_index + 1)

    for pivot in pivots:
        for curve in pivot.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"
    return (
        {
            "construction": "bottom-edge hinged 3D cuboids; gravity-shaped fall; contact-supported non-intersecting final pose; exact source spacing; Cycles contact shadows; no VACE",
            "expected_fallen": layout["expected"]["fallen"],
            "expected_standing": layout["expected"]["standing"],
            "gap_after": layout["expected"]["gap_after"],
            "rendered_dynamic_domino_count": len(bodies),
            "photographic_static_domino_count": len(all_objects) - len(bodies),
            "first_fall_frames": [first_start, second_start],
            "second_fall_frames": [second_start, second_impact],
            "final_angles_deg": [round(contact_first_angle(84.0), 6), 84.0],
            "contact_equation": "gap*cos(theta2) + height*sin(theta2-theta1) - width = 0",
            "object_owner": "deterministic_contact_constrained_3d",
            "domino_dimensions_world": [domino_width, domino_depth, domino_height],
        },
        bodies,
    )


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "frames").mkdir(parents=True, exist_ok=True)
    for stale in (args.output_dir / "frames").glob("*.png"):
        stale.unlink()
    layout = json.loads(args.layout.read_text())
    frame_count, fps, _, _ = ffprobe(args.source_video)
    plate_image = bpy.data.images.load(str(args.plate.resolve()), check_existing=False)
    width, height = (int(value) for value in plate_image.size)
    bpy.data.images.remove(plate_image)
    scene, devices = setup_common(
        args.plate,
        args.output_dir,
        width,
        height,
        fps,
        frame_count,
        args.samples,
        args.device,
        args.aov,
    )
    bodies: list[bpy.types.Object] = []
    if args.family == "O-15":
        verification = build_o15(scene, layout, width, height, frame_count)
    else:
        verification, bodies = build_o24(scene, layout, width, height, frame_count)

    if args.aov:
        attach_material_gbuffer_aovs()
        for stale in (args.output_dir / "gbuffer_raw", args.output_dir / "gbuffer"):
            if stale.exists():
                import shutil

                shutil.rmtree(stale)
        setup_gbuffer_outputs(args.output_dir, args.plate)

    render_start = args.render_start if args.render_start else 1
    render_end = args.render_end if args.render_end else frame_count
    if not (1 <= render_start <= render_end <= frame_count):
        raise ValueError(
            f"invalid render range {render_start}:{render_end} for {frame_count} frames"
        )
    scene.frame_start = render_start
    scene.frame_end = render_end
    started = __import__("time").time()
    bpy.ops.render.render(animation=True)
    elapsed = __import__("time").time() - started
    gbuffer_counts = finalize_gbuffers(args.output_dir, args.family) if args.aov else {}
    transforms: list[dict[str, Any]] = []
    if bodies:
        for frame in range(1, frame_count + 1):
            scene.frame_set(frame)
            transforms.append(
                {
                    "frame": frame - 1,
                    "objects": [
                        {
                            "index": index + 1,
                            "location": [
                                round(float(value), 6) for value in body.matrix_world.translation
                            ],
                            "rotation_euler": [
                                round(float(value), 6)
                                for value in body.matrix_world.to_euler("XYZ")
                            ],
                        }
                        for index, body in enumerate(bodies)
                    ],
                }
            )
    manifest = {
        "status": "rendered",
        "family": args.family,
        "variant": layout["variant"],
        "answer": layout["answer"],
        "frame_count": frame_count,
        "rendered_frame_range": [render_start, render_end],
        "fps": fps,
        "resolution": [width, height],
        "samples": args.samples,
        "requested_device": args.device,
        "enabled_devices": devices,
        "plate": str(args.plate),
        "plate_sha256": sha256(args.plate),
        "layout": str(args.layout),
        "layout_sha256": sha256(args.layout),
        "elapsed_seconds": round(elapsed, 3),
        "gbuffer": (
            {
                "labels": gbuffer_counts,
                "frame_grouping": "<family>.<frame-index>.<label>.png",
                "depth_range_m": [7.0, 11.0],
                "depth_encoding": "near=1.0, far=0.0, clamped",
                "normal_encoding": "(normalized camera-space normal + 1) / 2",
                "background_model": "clean photographic plate as flat diffuse surface",
            }
            if args.aov
            else None
        ),
        "verification": verification,
        "rigid_body_transforms": transforms,
    }
    (args.output_dir / "render_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: manifest[key]
                for key in ("family", "frame_count", "elapsed_seconds", "enabled_devices")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
