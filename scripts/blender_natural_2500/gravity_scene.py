"""Source-faithful gravity-room dressing and native-canvas ball clipping."""

from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector


def build(builder, env):
    """Put large contextual assemblies only in measured empty source regions."""
    if builder.plan.get("family") != "O-62":
        return None
    design = builder.plan["natural_design"]
    _, spec = env.environment_spec(design)
    choices = [
        ("basket", "bench", "towel", "sports_ball"),
        ("bearing_cage", "caliper", "parts_tray", "manual"),
        ("cue_rack", "chalk", "scoreboard", "cloth"),
        ("net_post", "deck_chair", "basket", "towel"),
        ("ball_rack", "bowling_pin", "scoreboard", "towel"),
    ]
    source_rects = [
        (80, 145, 218, 335),
        (80, 435, 218, 717),
        (380, 150, 515, 365),
        (380, 455, 530, 717),
    ]
    union = builder.all_union()
    records = []
    for i, (prop, rect) in enumerate(zip(choices[int(design["index"])], source_rects, strict=True)):
        x0, y0, x1, y1 = rect
        if union[y0 - 8 : y1 + 8, x0 - 8 : x1 + 8].any():
            raise ValueError(f"Gravity context {prop} overlaps measured source content")
        a0, b0 = builder.mapping.edge_to_plane(x0, y1)
        a1, b1 = builder.mapping.edge_to_plane(x1, y0)
        pixels = builder.camera.project_local(np.array([[a0, b0, 0], [a1, b1, 0]], float))
        projected = [pixels[:, 0].min(), pixels[:, 1].min(), pixels[:, 0].max(), pixels[:, 1].max()]
        group = bpy.data.objects.new(f"gravity_room_{i}_{prop}", None)
        bpy.context.scene.collection.objects.link(group)
        group.parent = builder.root
        group.rotation_euler.x = -math.pi / 2
        kit = env._Kit(group, spec["accent_rgb"])
        env._prop(kit, prop)
        bb, local = env._fit_margin(builder, group, projected)
        support = env._side_support(builder, group, local, spec)
        bpy.context.view_layer.update()
        world = support.matrix_world.copy()
        support.parent = group
        support.matrix_world = world
        bb, _ = env._fit_margin(builder, group, projected)
        records.append(
            {
                "prop": prop,
                "source_empty_rectangle": list(rect),
                "projected_bbox": bb.tolist(),
                "mesh_parts": kit.count,
                "clearance_source_px": 8,
            }
        )
    # A perspective clipping plane through the camera reproduces the source's
    # lower canvas boundary even though our room camera has wider framing.
    balls = [r for r in builder.runtimes if r.layer.id == "gravity_ball"]
    if len(balls) != 1:
        raise ValueError("Gravity scene requires exactly one recovered ball")
    centre = np.asarray(builder.camera.centre_local())
    a, b = builder.mapping.edge_to_plane(0, builder.height)
    edge = np.array([a, b, 0.0])
    normal = np.cross([1.0, 0.0, 0.0], edge - centre)
    normal /= np.linalg.norm(normal)
    if normal @ np.array([0.0, 1.0, 0.0]) < 0:
        normal = -normal
    rotation = builder.root.matrix_world.to_3x3()
    world_normal = np.asarray(rotation @ Vector(normal.tolist()))
    world_centre = np.asarray(builder.root.matrix_world @ Vector(centre.tolist()))
    materials = []
    objects = [balls[0].obj, *balls[0].obj.children_recursive]
    for obj in objects:
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            if slot.material is None:
                continue
            mat = slot.material.copy()
            slot.material = mat
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
            if not out.inputs["Surface"].links:
                raise ValueError("Ball material has no surface")
            surface = out.inputs["Surface"].links[0].from_socket
            position = nodes.new("ShaderNodeNewGeometry")
            subtract = nodes.new("ShaderNodeVectorMath")
            subtract.operation = "SUBTRACT"
            subtract.inputs[1].default_value = world_centre.tolist()
            links.new(position.outputs["Position"], subtract.inputs[0])
            dot = nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = world_normal.tolist()
            links.new(subtract.outputs["Vector"], dot.inputs[0])
            visible = nodes.new("ShaderNodeMath")
            visible.operation = "GREATER_THAN"
            visible.inputs[1].default_value = 0
            links.new(dot.outputs["Value"], visible.inputs[0])
            transparent = nodes.new("ShaderNodeBsdfTransparent")
            mix = nodes.new("ShaderNodeMixShader")
            links.new(visible.outputs[0], mix.inputs[0])
            links.new(transparent.outputs[0], mix.inputs[1])
            links.new(surface, mix.inputs[2])
            links.new(mix.outputs[0], out.inputs["Surface"])
            materials.append(mat.name)
    return {
        "assemblies": records,
        "native_bottom_clip": {
            "source_y": builder.height,
            "plane_through_camera": True,
            "materials": materials,
        },
        "source_motion_modified": False,
    }
