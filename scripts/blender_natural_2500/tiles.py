#!/usr/bin/env python3
"""O44 physical rotary tile fixtures with complete recovered L-shaped elbows.

Render only in the authorized namespace. Fixed top-down orthographic projection,
native discrete quarter turns, four tile bases, four complete elbow meshes.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np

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

VERSIONS = [
    ("rubber manifold fixtures", (78, 91, 94), "metal", 0.65, 0.050),
    ("audio cable routing modules", (136, 92, 53), "wood", 0.46, 0.045),
    ("laboratory PFA elbow fixtures", (229, 235, 223), "stone", 0.22, 0.070),
    ("soldered enamel copper track modules", (65, 115, 76), "rubber", 0.36, 0.016),
    ("irrigation service modules", (141, 130, 104), "rubber", 0.39, 0.065),
]


def arguments():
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


def validate(contract):
    if contract.get("schema") != "natural-o44-rigid-tiles/v1":
        raise ValueError("O44 verified tile contract required")
    audit = contract["verification"]
    if (
        audit["status"] != "verified"
        or audit["pipe_minimum_iou"] < 0.985
        or audit["pale_tile_minimum_iou"] < 0.95
    ):
        raise ValueError("O44 source recovery fails strict mask checks")
    angles = np.asarray(contract["angles_image_clockwise_deg"], float)
    if angles.shape != (contract["frame_count"], 4) or not np.isin(angles, [0, 90, 180, 270]).all():
        raise ValueError("Native four-tile quarter-turn contract violated")
    if list(angles[-1]) != [180, 270, 90, 0]:
        raise ValueError("Unexpected final intended pipe adjacency")
    if contract["fps"] != 10:
        raise ValueError("Native frame rate changed")
    return angles


def prism(kit, name, polygon, bottom, top, material):
    points = np.asarray(polygon, float)
    signed = np.sum(
        points[:, 0] * np.roll(points[:, 1], -1) - points[:, 1] * np.roll(points[:, 0], -1)
    )
    if signed < 0:
        points = points[::-1]
    count = len(points)
    vertices = [(x, y, z) for z in (bottom, top) for x, y in points]
    faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    obj = kit.mesh(name, vertices, faces, material)
    # In-plane edges stay within0.3native px; depth edges supply manufactured finish.
    bevel = obj.modifiers.new("Protected precision edge bevel", "BEVEL")
    bevel.width = 0.0025
    bevel.segments = 3
    return obj


def rounded_channel(kit, polygon, bottom, depth, material):
    """Round the section within the exact orthogonal L footprint, including its ends."""
    poly = np.asarray(polygon, float)
    lo, hi = poly.min(axis=0), poly.max(axis=0)
    axes = [np.unique(np.r_[poly[:, i], np.arange(lo[i], hi[i], 0.009), hi[i]]) for i in range(2)]
    xs, ys = axes
    vertices, faces, ids = [], [], {}

    def inside(x, y):
        result = False
        for a, b in zip(poly, np.roll(poly, -1, axis=0), strict=True):
            if (a[1] > y) != (b[1] > y):
                if x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
                    result = not result
        return result

    cells = {
        (i, j)
        for i in range(len(xs) - 1)
        for j in range(len(ys) - 1)
        if inside((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)
    }

    def vertex(i, j, top):
        key = (i, j, top)
        if key not in ids:
            xy = np.array([xs[i], ys[j]])
            a, b = poly, np.roll(poly, -1, axis=0)
            edge = b - a
            t = np.clip(((xy - a) * edge).sum(axis=1) / (edge * edge).sum(axis=1), 0, 1)
            distance = np.linalg.norm(xy - a - edge * t[:, None], axis=1).min()
            fraction = min(float(distance) / 0.045, 1.0)
            z = bottom + (0.003 + depth * math.sqrt(max(0, 1 - (1 - fraction) ** 2)) if top else 0)
            ids[key] = len(vertices)
            vertices.append((xy[0], xy[1], z))
        return ids[key]

    for i, j in sorted(cells):
        corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        faces.append(tuple(vertex(x, y, True) for x, y in corners))
        faces.append(tuple(vertex(x, y, False) for x, y in reversed(corners)))
        neighbours = [(i, j - 1), (i + 1, j), (i, j + 1), (i - 1, j)]
        for k, neighbour in enumerate(neighbours):
            if neighbour not in cells:
                a, b = corners[k], corners[(k + 1) % 4]
                faces.append(
                    (vertex(*a, False), vertex(*b, False), vertex(*b, True), vertex(*a, True))
                )
    obj = kit.mesh("complete_blue_L_elbow", vertices, faces, material)
    for face in obj.data.polygons:
        face.use_smooth = face.normal.z > 0.1
    return obj


def build_modules(contract, variant):
    title, rgb, finish, roughness, pipe_depth = VERSIONS[variant]
    side = contract["tile_side_px"] * 0.01
    white = env._material(f"tile_face_{variant}", rgb, 0.55 if variant != 2 else 0.22, kind=finish)
    blue = env._material(
        "source_blue_identity",
        contract["pipe_rgb"],
        roughness,
        0.32 if variant == 3 else 0.02,
        kind="rubber" if variant == 0 else None,
    )
    copper = env._material("copper_substrate", (165, 98, 45), 0.27, 0.8)
    seam = env._material("tile_edge_insert", (77, 86, 83), 0.62)
    modules = []
    for index, centre in enumerate(contract["centres_px"]):
        world = ((centre[0] - 384) * 0.01, (256 - centre[1]) * 0.01, 0)
        # Fixed support below the rotary face. Every fixture has real contact.
        stand = empty(f"fixed_index_support_{index}")
        stand.location = world
        support = env._Kit(stand, (109, 123, 124))
        support.cyl("index_bearing", (0, 0, 0.033), 0.54, 0.066, "metal", vertices=64)
        support.ring("index_rebate", (0, 0, 0.067), 0.48, 0.016, "dark")
        group = empty(f"rotary_tile_and_complete_elbow_{index}")
        group.location = world
        kit = env._Kit(group, rgb)
        # Rasterized tile face is half a source pixel off the elbow pivot. The
        # physical face is centred on the mechanical pivot; recorded0.5px offset
        # is below the separately audited pale-face silhouette uncertainty.
        kit.box("rotary_panel_face", (0, 0, 0.10), (side, side, 0.066), white, 0.009)
        kit.box(
            "panel_edge_laminate", (0, 0, 0.071), (side - 0.018, side - 0.018, 0.016), seam, 0.006
        )
        for x in [-0.55, 0.55]:
            for y in [-0.55, 0.55]:
                kit.cyl(
                    "recessed_fastener",
                    (x, y, 0.135),
                    0.026,
                    0.007,
                    copper if variant == 3 else "metal",
                    vertices=20,
                )
                kit.box("fastener_slot", (x, y, 0.139), (0.031, 0.004, 0.0015), "dark", 0.0005, 0.3)
        poly = np.asarray(contract["pipe_canonical_polygon_px"], float) * [0.01, -0.01]
        # Exactly one connected L mesh, with the original six-corner silhouette.
        elbow = (
            prism(kit, "complete_blue_L_elbow", poly, 0.137, 0.137 + pipe_depth, blue)
            if variant == 3
            else rounded_channel(kit, poly, 0.137, pipe_depth, blue)
        )
        elbow["task_element"] = "e_pipe"
        elbow["tile_index"] = index
        if variant == 3:
            prism(kit, "copper_elbow_sidewall", poly, 0.131, 0.137, copper)
            # Tiny solder pads remain wholly inside the blue elbow footprint.
            for x, y in [(-0.62, 0), (0, 0.62)]:
                kit.cyl(
                    "solder_terminal",
                    (x, y, 0.137 + pipe_depth + 0.002),
                    0.019,
                    0.004,
                    "metal",
                    vertices=20,
                )
            for x in np.linspace(-0.52, -0.18, 4):
                kit.box(
                    "trace_cover_witness",
                    (x, 0, 0.137 + pipe_depth + 0.001),
                    (0.004, 0.052, 0.002),
                    blue,
                    0.0004,
                )
        else:
            # Collar geometry is inside the9px stroke, never a new branch.
            for x, y, rot in [(-0.58, 0, 0), (0, 0.58, math.pi / 2)]:
                for offset in [-0.025, 0.025]:
                    at = (
                        x + offset * math.cos(rot),
                        y + offset * math.sin(rot),
                        0.137 + pipe_depth + 0.002,
                    )
                    kit.box(
                        "contained_connector_band",
                        at,
                        (0.008, 0.068, 0.006),
                        "metal" if variant in [1, 2] else blue,
                        0.002,
                        rot,
                    )
            if variant == 0:
                # Fine molded parting witness on the flexible elbow surface.
                kit.line(
                    "rubber_mould_witness",
                    [
                        (-0.51, 0, 0.137 + pipe_depth + 0.001),
                        (0, 0, 0.137 + pipe_depth + 0.001),
                        (0, 0.51, 0.137 + pipe_depth + 0.001),
                    ],
                    0.0014,
                    blue,
                )
            elif variant == 1:
                for x in [-0.49, -0.43, -0.37]:
                    kit.box(
                        "cable_sleeve_groove",
                        (x, 0, 0.137 + pipe_depth + 0.001),
                        (0.005, 0.054, 0.002),
                        "dark",
                        0.001,
                    )
                kit.box(
                    "panel_label_recess", (0.34, -0.37, 0.136), (0.32, 0.095, 0.003), "paper", 0.004
                )
                for x in [0.23, 0.26, 0.29, 0.32, 0.35]:
                    kit.box("label_tick", (x, -0.37, 0.138), (0.009, 0.040, 0.001), "dark", 0.0003)
            elif variant == 2:
                # Real frosted clip shoes outside bluepath; no additional fluid path.
                for at in [(-0.31, -0.09, 0.143), (0.09, 0.31, 0.143)]:
                    kit.box("pfa_retaining_clip", at, (0.070, 0.030, 0.020), "white", 0.004)
                for y in [-0.38, -0.34, -0.30]:
                    kit.box(
                        "moulded_panel_rib", (0.33, y, 0.139), (0.26, 0.010, 0.010), white, 0.003
                    )
            elif variant == 4:
                for x in np.linspace(0.20, 0.45, 5):
                    kit.box(
                        "polyethylene_reinforcing_rib",
                        (x, -0.32, 0.139),
                        (0.016, 0.32, 0.016),
                        white,
                        0.004,
                    )
                kit.cyl("drain_service_cap", (0.35, 0.35, 0.145), 0.055, 0.025, white, vertices=24)
                kit.box(
                    "service_cap_slot", (0.35, 0.35, 0.159), (0.057, 0.008, 0.003), "dark", 0.001
                )
        for obj in list(group.children_recursive) + list(stand.children_recursive):
            if hasattr(obj, "visible_shadow"):
                obj.visible_shadow = True
        modules.append(group)
    return modules, {
        "tile_count": 4,
        "whole_elbow_count": 4,
        "construction": title,
        "elbow_section": "flat enamelled copper"
        if variant == 3
        else "rounded within source footprint",
        "fixture_face_rgb": list(rgb),
        "fixture_face_colour_is_context": True,
        "physical_blue_elbow_polygon_px": contract["pipe_canonical_polygon_px"],
        "tile_face_centre_offset_from_source_px": [-0.5, -0.5],
        "pipe_pivots_and_angles_exact": True,
        "pipe_top_height": 0.137 + pipe_depth,
    }


def environment(design, assets, span):
    key, spec = env.environment_spec(design)
    mat, record = env._pbr_surface(SimpleNamespace(assets=assets), key, spec)
    root = empty("real_work_surface")
    kit = env._Kit(root, spec["accent_rgb"])
    bench = kit.box("continuous_workbench", (0, 0, -0.08), (12, 12, 0.16), mat, 0.03)
    bench.visible_shadow = True
    # Real setting edges run beyond the protected fixture block.
    if key == "recording_studio":
        for y in np.arange(-5, 5, 0.63):
            kit.box("desktop_plank_seam", (0, y, 0.001), (12, 0.009, 0.002), "dark", 0)
    elif key == "dye_lab":
        for q in np.arange(-5, 5, 0.72):
            kit.box("wet_bench_grout_x", (q, 0, 0.001), (0.007, 12, 0.002), "white", 0)
            kit.box("wet_bench_grout_y", (0, q, 0.001), (12, 0.007, 0.002), "white", 0)
    elif key == "greenhouse":
        # Galvanized tray lip at physical edge of the visible propagation workbench.
        kit.box(
            "galvanized_bench_lip",
            (0, -span / 2 + 0.022, 0.035),
            (span, 0.044, 0.07),
            "metal",
            0.01,
        )
    props = list(design.get("props", spec["props"]))
    if not 3 <= len(props) <= 6:
        raise ValueError("Expected3–6 explicit context props")
    slots = [
        [-2.23, 0.32, -1.63, 1.52],
        [1.63, -1.52, 2.23, -0.32],
        [-2.23, -1.52, -1.63, -0.32],
        [1.63, 0.32, 2.23, 1.52],
        [-0.65, 1.64, 0.65, 2.22],
        [-0.65, -2.22, 0.65, -1.64],
    ]
    records = []
    for idx, prop in enumerate(props):
        group = empty("context_" + prop)
        sub = env._Kit(group, spec["accent_rgb"])
        env._prop(sub, prop)
        lo, hi = (
            np.asarray(group_vertices(group)).min(axis=0),
            np.asarray(group_vertices(group)).max(axis=0),
        )
        box = np.asarray(slots[idx])
        size = hi - lo
        scale = min((box[2] - box[0]) / size[0], (box[3] - box[1]) / size[1]) * 0.90
        centre = (box[:2] + box[2:]) / 2
        group.scale = (scale,) * 3
        group.location = (
            centre[0] - (lo[0] + hi[0]) * 0.5 * scale,
            centre[1] - (lo[1] + hi[1]) * 0.5 * scale,
            -lo[2] * scale + 0.003,
        )
        vertices = group_vertices(group)
        left, bottom = vertices[:, :2].min(axis=0)
        right, top = vertices[:, :2].max(axis=0)
        if not (right < -1.57 or left > 1.57 or top < -1.57 or bottom > 1.57):
            raise ValueError(f"Context prop{prop} enters protected complete tile envelope")
        if max(abs(left), abs(right), abs(bottom), abs(top)) >= span / 2 - 0.01:
            raise ValueError(f"Context prop{prop} cropped")
        for obj in group.children_recursive:
            if hasattr(obj, "visible_shadow"):
                obj.visible_shadow = True
        records.append(
            {
                "id": prop,
                "parts": sub.count,
                "world_xy_bounds": [left, bottom, right, top],
                "physically_supported": True,
                "task_overlap": False,
            }
        )
    return {
        "environment": key,
        "working_surface": record,
        "props": records,
        "protected_world_xy": [-1.57, -1.57, 1.57, 1.57],
    }


def main():
    args = arguments()
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace.is_file() or namespace.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("O44 Blender rendering only authorized in svcl-self-improve namespace")
    started = time.monotonic()
    plan = json.loads(args.plan.read_text())
    raw = plan.get("geometry_contract")
    raw = raw.get("path") if isinstance(raw, dict) else raw
    path = Path(raw or "tiles.json")
    path = path if path.is_absolute() else args.plan.parent / path
    contract = json.loads(path.read_text())
    angles = validate(contract)
    variant = int(plan.get("domain_index", plan["natural_design"]["index"]))
    size = args.preview_size
    if size < 400 or size % 2:
        raise ValueError("Even output size>=400 required")
    scene = configure(size, args.samples, args.threads)
    devices = enable_device(args.device)
    scene.frame_end = len(angles)
    modules, subject = build_modules(contract, variant)
    camera_data = bpy.data.cameras.new("fixed_true_top_down")
    camera = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0, 0, 10)
    camera.rotation_euler = (0, 0, 0)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 4.6
    scene.camera = camera
    dressing = environment(plan["natural_design"], args.assets_root, 4.6)
    lighting = setup_world(args.assets_root)
    args.out.mkdir(parents=True, exist_ok=True)
    frames = args.out / "frames"
    frames.mkdir(exist_ok=True)
    indices = [0, len(angles) // 2, len(angles) - 1] if args.probe else list(range(len(angles)))
    cache = {}
    renders = 0
    build_time = time.monotonic() - started
    for index in indices:
        scene.frame_set(index + 1)
        for module, angle in zip(modules, angles[index], strict=True):
            module.rotation_euler.z = -math.radians(angle)
        key = tuple(angles[index])
        target = frames / f"frame_{index:06d}.png"
        if key in cache:
            shutil.copyfile(cache[key], target)
        else:
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            cache[key] = target
            renders += 1
        print(f"TILE_FRAME{index + 1}/{len(angles)}", flush=True)
    for label, index in [("first", 0), ("mid", len(angles) // 2), ("last", len(angles) - 1)]:
        shutil.copyfile(frames / f"frame_{index:06d}.png", args.out / f"probe_{label}.png")
    video = (
        encode(args.out, contract["fps"], len(angles), size)
        if not args.probe
        else {"verified": False, "reason": "three-frame probe only"}
    )
    write_json(
        args.out / "render.json",
        {
            "status": "probe" if args.probe else "rendered",
            "family": "O-44",
            "sample": contract["sample"],
            "domain_index": variant,
            "enabled_devices": devices,
            "execution_namespace": "svcl-self-improve",
            "native_frame_count": len(angles),
            "native_fps": contract["fps"],
            "frames_rendered": len(indices),
            "cycles_renders": renders,
            "probe_frames": {"first": 0, "mid": len(angles) // 2, "last": len(angles) - 1},
            "output": {"width": size, "height": size},
            "video": video,
            "natural_design": plan["natural_design"],
            "subject": subject,
            "dressing": dressing,
            "lighting": lighting,
            "geometry_contract": {
                "path": str(path),
                "sha256": sha(path),
                "verification": contract["verification"],
                "native_quarter_turn_events": contract["events"],
                "limitations": contract["limitations"],
            },
            "camera": {
                "projection": "orthographic",
                "view": "exact_top_down",
                "world_span": 4.6,
                "fixed": True,
            },
            "source_sha256": sha(__file__),
            "visual_review": "pending",
            "semantic_review": "pending",
            "build_seconds": round(build_time, 3),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
    )
    print("TILE_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
