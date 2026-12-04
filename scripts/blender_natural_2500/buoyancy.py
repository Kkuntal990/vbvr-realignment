#!/usr/bin/env python3
"""G273 regulated-level comparison tanks with measured native cube trajectories."""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polycube import (
    configure,
    empty,
    enable_device,
    encode,
    env,
    group_vertices,
    setup_world,
    sha,
    write_json,
)
from tiles import arguments

K = 0.001
BASE = 0.025


def xyz(x, y, depth=0):
    return ((x - 512) * K, depth, (922 - y) * K + BASE)


def transparent(name, rgb, transmission, roughness):
    mat = env._material(name, rgb, roughness)
    node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node.inputs["Transmission Weight"].default_value = transmission
    node.inputs["IOR"].default_value = 1.333 if "liquid" in name else 1.46
    return mat


def build(contract, design, assets):
    variant = design["index"]
    key, setting = env.environment_spec(design)
    work, surface = env._pbr_surface(SimpleNamespace(assets=assets), key, setting)
    root = empty("supported_comparison_apparatus")
    kit = env._Kit(root, setting["accent_rgb"])
    kit.box("workbench", (0, 0, -0.026), (2.6, 1.4, 0.05), work, 0.003)
    backdrop = env._material("room_wall", (211, 213, 203), 0.89)
    kit.box("room_wall", (0, 0.40, 0.6), (2.6, 0.03, 1.7), backdrop, 0.001)
    glass = transparent("clear_tank_glass", (242, 250, 247), 0.98, 0.055)
    # Constant liquid levels match the source: a regulated apparatus, without
    # inventing fluid displacement or a newly simulated density explanation.
    for side, (tank, liquid) in enumerate(
        zip(contract["tank_boxes_px"], contract["liquid_boxes_px"], strict=True)
    ):
        x0, y0, x1, y1 = tank
        width = (x1 - x0) * K
        bottom = xyz(0, y1)[2]
        top = xyz(0, y0)[2]
        cx = xyz((x0 + x1) / 2, 0)[0]
        kit.box(
            "tank_plinth",
            (cx, 0, bottom / 2),
            (width + 0.024, 0.24, bottom),
            "metal" if variant in (0, 3) else "white",
            0.004,
        )
        # Open-top vessel, four thin separate walls and a bottom; no opaque box.
        for x in [cx - width / 2, cx + width / 2]:
            kit.box(
                "glass_side_wall",
                (x, 0, (bottom + top) / 2),
                (0.003, 0.21, top - bottom),
                glass,
                0.0006,
            )
            kit.box(
                "support_corner_post",
                (x, 0.105, (bottom + top) / 2),
                (0.004, 0.005, top - bottom),
                "metal",
                0.0008,
            )
        for y in [-0.105, 0.105]:
            kit.box(
                "clear_viewing_wall",
                (cx, y, (bottom + top) / 2),
                (width, 0.002, top - bottom),
                glass,
                0.0004,
            )
        kit.box("tank_bottom", (cx, 0, bottom + 0.002), (width, 0.21, 0.004), glass, 0.0005)
        for y in [-0.107, 0.107]:
            kit.box(
                "top_edge_protection",
                (cx, y, top),
                (width + 0.004, 0.004, 0.004),
                "metal" if variant == 3 else "white",
                0.001,
            )
        lx0, ly0, lx1, ly1 = liquid
        level = xyz(0, ly0)[2]
        # A pale transmissive surface keeps submerged identity surfaces readable.
        # Saturated diffuse blue at both water interfaces made yellow specimens
        # appear almost black. Dye remains visible without that double tint.
        dye = np.asarray(contract["liquid_rgb"][side], float)
        fluid_rgb = np.rint(0.22 * dye + 0.78 * 255).astype(int).tolist()
        fluid = transparent("measured_liquid_" + str(side), fluid_rgb, 0.98, 0.025)
        kit.box(
            "liquid_volume",
            (cx, 0, (bottom + level) / 2),
            (width - 0.007, 0.204, level - bottom),
            fluid,
            0.0003,
        )
        # A matching narrow meniscus is inside each vessel, at its measured level.
        kit.box("liquid_meniscus", (cx, 0, level), (width - 0.008, 0.202, 0.0012), fluid, 0.0002)
        # Back-mounted overflow hardware supports the constant-level interpretation.
        kit.line(
            "regulated_overflow_return",
            [
                (cx + width / 2 - 0.014, 0.119, level),
                (cx + width / 2 - 0.014, 0.119, bottom + 0.014),
            ],
            0.004,
            "white",
        )
        kit.cyl(
            "return_union",
            (cx + width / 2 - 0.014, 0.119, level),
            0.008,
            0.012,
            "metal",
            vertices=24,
        )
    pattern = ["metal", "rubber", "felt", "metal", "wax"][variant]
    rough = [0.3, 0.82, 0.90, 0.25, 0.42][variant]
    movers = []
    cube_size = contract["cube_side_px"] * K
    for side in range(2):
        group = empty("complete_test_cube_" + str(side))
        sub = env._Kit(group, (223, 182, 26))
        body = env._material(
            "cube_identity_" + str(side),
            contract["cube_frames"][20][side]["rgb"],
            rough,
            0.35 if variant == 3 else 0,
            kind=pattern,
        )
        sub.box("complete_cube", (0, 0, 0), (cube_size, cube_size, cube_size), body, 0.0012)
        if variant == 0:
            # Coated laboratory specimens: smooth lacquer with mould witness seams.
            sub.line(
                "coating_mould_witness",
                [
                    (-cube_size * 0.46, -cube_size * 0.503, -cube_size * 0.46),
                    (cube_size * 0.46, -cube_size * 0.503, -cube_size * 0.46),
                ],
                0.0005,
                body,
            )
        elif variant == 1:
            for z in np.linspace(-cube_size * 0.40, cube_size * 0.40, 7):
                sub.line(
                    "foam_cut_surface_ridge",
                    [
                        (-cube_size * 0.45, -cube_size * 0.503, z),
                        (cube_size * 0.45, -cube_size * 0.503, z),
                    ],
                    0.0003,
                    body,
                )
        elif variant == 2:
            # Porous propagation substrate, small protected face fibres.
            for z in np.linspace(-cube_size * 0.41, cube_size * 0.41, 9):
                for x in np.linspace(-cube_size * 0.41, cube_size * 0.41, 9):
                    sub.box(
                        "compressed_fibre",
                        (x, -cube_size * 0.504, z),
                        (0.0015, 0.0006, 0.0005),
                        body,
                        0.0001,
                    )
        elif variant == 3:
            for x in [-cube_size * 0.43, cube_size * 0.43]:
                sub.line(
                    "flush_weld_seam",
                    [
                        (x, -cube_size * 0.504, -cube_size * 0.44),
                        (x, -cube_size * 0.504, cube_size * 0.44),
                    ],
                    0.0006,
                    "metal",
                )
            for x in [-cube_size * 0.40, cube_size * 0.40]:
                for z in [-cube_size * 0.40, cube_size * 0.40]:
                    sub.cyl(
                        "sealed_corner_fastener",
                        (x, -cube_size * 0.509, z),
                        0.0015,
                        0.001,
                        "metal",
                        axis=(0, 1, 0),
                        vertices=16,
                    )
        else:
            sub.box(
                "wax_mould_parting_face",
                (0, -cube_size * 0.501, 0),
                (cube_size * 0.89, 0.0005, cube_size * 0.89),
                body,
                0.0001,
            )
        movers.append(group)
    mark = empty("timed_hollow_selection_annotation")
    ink = env._material("selection_red", (230, 40, 40), 0.7)
    mb = contract["marker_frames"][150]
    outbox = mb["outer_bbox"]
    inner = mb["inner_bbox"]
    ann = env._Kit(mark, (230, 40, 40))
    x0, y0, x1, y1 = outbox
    ix0, iy0, ix1, iy1 = inner
    for b in [(x0, y0, x1, iy0), (x0, iy1, x1, y1), (x0, iy0, ix0, iy1), (ix1, iy0, x1, iy1)]:
        u0, v0, u1, v1 = b
        centre = xyz((u0 + u1) / 2, (v0 + v1) / 2, -0.115)
        ann.box("source_selection_ink", centre, ((u1 - u0) * K, 0.0002, (v1 - v0) * K), ink, 0)
    props = []
    for index, name in enumerate(design["props"]):
        group = empty("context_" + name)
        sub = env._Kit(group, setting["accent_rgb"])
        env._prop(sub, name)
        verts = group_vertices(group)
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        scale = min(0.14 / max(hi[0] - lo[0], 0.001), 0.25 / max(hi[2] - lo[2], 0.001))
        x = -0.56 if index % 2 == 0 else 0.56
        y = -0.035 if index < 2 else 0.16
        group.scale = (scale,) * 3
        group.location = (
            x - (lo[0] + hi[0]) * scale / 2,
            y - (lo[1] + hi[1]) * scale / 2,
            -lo[2] * scale,
        )
        placed = group_vertices(group)
        if np.any((abs(placed[:, 0]) < 0.425) & (placed[:, 2] > 0)):
            raise ValueError("Context prop entered tank silhouette envelope")
        props.append(
            {"id": name, "parts": sub.count, "task_overlap": False, "physically_supported": True}
        )
    for obj in list(root.children_recursive) + [o for g in movers for o in g.children_recursive]:
        obj.visible_shadow = True
    return movers, mark, {"environment": key, "working_surface": surface, "props": props}


def main():
    args = arguments()
    started = time.monotonic()
    ns = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not ns.is_file() or ns.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("Blender generation requires the authorized namespace")
    plan = json.loads(args.plan.read_text())
    contract_path = Path(plan["geometry_contract"])
    contract = json.loads(contract_path.read_text())
    v = contract["verification"]
    if (
        contract["schema"] != "natural-g273-buoyancy/v1"
        or v["status"] != "verified"
        or v["cube_minimum_iou"] < 0.98
        or v["liquid_visible_minimum_iou"] < 0.985
        or v["maximum_cube_boundary_error_px"] > 2
    ):
        raise ValueError("Source motion/visibility contract failed")
    count = contract["frame_count"]
    scene = configure(args.preview_size, args.samples, args.threads)
    devices = enable_device(args.device)
    movers, mark, dressing = build(contract, plan["natural_design"], args.assets_root)
    camera_data = bpy.data.cameras.new("fixed_front_camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0, -5, 0.51)
    camera.rotation_euler = (
        (Vector((0, 0, 0.51)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 1.28
    scene.camera = camera
    lighting = setup_world(args.assets_root)
    frames = args.out / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    indices = [0, count // 2, count - 1] if args.probe else list(range(count))
    cache = {}
    renders = 0
    for f in indices:
        scene.frame_set(f + 1)
        for side, group in enumerate(movers):
            data = contract["cube_frames"][f][side]
            group.location = xyz(data["cx"], data["cy"])
        for obj in mark.children_recursive:
            obj.hide_render = contract["marker_frames"][f] is None
        key = tuple(tuple(round(float(q), 5) for q in g.location) for g in movers) + (
            contract["marker_frames"][f] is not None,
        )
        path = frames / f"frame_{f:06d}.png"
        if key in cache:
            shutil.copyfile(cache[key], path)
        else:
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            cache[key] = path
            renders += 1
        print("BUOYANCY_FRAME", f + 1, count, flush=True)
    for label, f in [("first", 0), ("mid", count // 2), ("last", count - 1)]:
        shutil.copyfile(frames / f"frame_{f:06d}.png", args.out / f"probe_{label}.png")
    movie = (
        encode(args.out, contract["fps"], count, args.preview_size)
        if not args.probe
        else {"verified": False, "reason": "three-frame probe"}
    )
    write_json(
        args.out / "render.json",
        {
            "status": "probe" if args.probe else "rendered",
            "family": "G-273",
            "sample": contract["sample"],
            "domain_index": plan["domain_index"],
            "execution_namespace": "svcl-self-improve",
            "enabled_devices": devices,
            "native_frame_count": count,
            "native_fps": contract["fps"],
            "frames_rendered": len(indices),
            "cycles_renders": renders,
            "probe_frames": {"first": 0, "mid": count // 2, "last": count - 1},
            "output": {"width": args.preview_size, "height": args.preview_size},
            "video": movie,
            "natural_design": plan["natural_design"],
            "subject": {
                "whole_cube_count": 2,
                "open_tank_count": 2,
                "liquid_level_source_preserved": True,
                "construction": plan["natural_design"]["subject_category"],
            },
            "dressing": dressing,
            "lighting": lighting,
            "geometry_contract": {
                "path": str(contract_path),
                "sha256": sha(contract_path),
                "verification": v,
                "limitations": contract["limitations"],
            },
            "camera": {
                "fixed": True,
                "projection": "orthographic",
                "view": "front",
                "world_span": 1.28,
            },
            "visual_review": "pending",
            "semantic_review": "pending",
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
    )


if __name__ == "__main__":
    main()
