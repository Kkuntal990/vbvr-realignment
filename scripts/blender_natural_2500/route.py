#!/usr/bin/env python3
"""Five detailed supported O32 machines replaying measured native routes on namespace GPUs."""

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
from types import SimpleNamespace

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/design_previews"))
sys.path.append(str(Path(__file__).resolve().parent))
import render_designs as b  # noqa: E402
import render_v2 as v2  # noqa: E402
import v2_assets as a  # noqa: E402
from toppling import encode  # noqa: E402


def path_data(data):
    """Arc-length Hermite route; native moving centres, denoised stationary codec jitter."""
    src = np.asarray(data["xy_px"], float)
    moving = np.flatnonzero(np.linalg.norm(np.diff(src, axis=0), axis=1) > 0.5)
    first, last = int(moving[0]), int(moving[-1] + 1)
    clean = src.copy()
    clean[: first + 1] = src[first]
    clean[last:] = np.median(src[last:], axis=0)
    error = float(np.linalg.norm(clean - src, axis=1).max())
    if error > 0.75:
        raise ValueError(f"Stationary source drift exceeds codec tolerance: {error}")
    centre = (clean.min(axis=0) + clean.max(axis=0)) / 2
    xy = (clean - centre) * [0.045, -0.045]
    knots = xy[first : last + 1]
    keep = np.r_[True, np.linalg.norm(np.diff(knots, axis=0), axis=1) > 0.005]
    knots = knots[keep]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(knots, axis=0), axis=1))]
    tangents = np.gradient(knots, arc, axis=0)
    ss = np.linspace(0, arc[-1], 240)
    path = []
    for s in ss:
        i = min(len(arc) - 2, max(0, int(np.searchsorted(arc, s) - 1)))
        d = arc[i + 1] - arc[i]
        t = (s - arc[i]) / d
        path.append(
            (2 * t**3 - 3 * t * t + 1) * knots[i]
            + (t**3 - 2 * t * t + t) * d * tangents[i]
            + (-2 * t**3 + 3 * t * t) * knots[i + 1]
            + (t**3 - t * t) * d * tangents[i + 1]
        )
    path = np.asarray(path)
    tangent_indices = np.argmin(np.linalg.norm(xy[:, None, :] - knots[None, :, :], axis=2), axis=1)
    direction = tangents[tangent_indices]
    heading = np.unwrap(np.arctan2(direction[:, 1], direction[:, 0]))
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    return xy, path, heading, distances, error


def greenhouse(data):
    xy, path, heading, distance, error = path_data(data)
    m = b.common_mats()
    b.box(
        "Greenhouse concrete aisle",
        (0, 0, -0.13),
        (18, 16, 0.26),
        b.pbr("Concrete033", (158, 163, 147), 0.6),
    )
    b.ribbon("Recessed carrier guide strip", path, 0.10, 0.006, m["blue"])
    carrier = b.root("Tracked route subject")
    b.cyl("Circular carrier bumper", (0, 0, 0.20), 0.57, 0.20, m["black"], carrier, vertices=64)
    b.cyl("Powder coated carrier body", (0, 0, 0.30), 0.53, 0.17, m["red"], carrier, vertices=64)
    b.cyl("Raised load deck", (0, 0, 0.405), 0.49, 0.04, m["steel"], carrier, vertices=64)
    b.cyl("Non-slip loading pad", (0, 0, 0.432), 0.44, 0.014, m["black"], carrier, vertices=64)
    for x in (-0.34, 0.34):
        for y in (-0.38, 0.38):
            b.wheel(carrier, x, y, 0.12, m)
    for angle in np.linspace(0, 2 * math.pi, 8, endpoint=False):
        b.cyl(
            "Deck recessed fastener",
            (0.465 * math.cos(angle), 0.465 * math.sin(angle), 0.43),
            0.018,
            0.01,
            m["black"],
            carrier,
        )
    b.box(
        "Protected status lens",
        (0.50, -0.15, 0.32),
        (0.025, 0.10, 0.045),
        m["glass"],
        carrier,
        0.01,
    )
    plant = a.plant((0, 0, 0.442), 0.50)
    plant.parent = carrier
    reserve = float(xy[:, 1].max() + 2.25)
    for x in (-4.0, 0, 4.0):
        for leg in (-1.25, 1.25):
            b.box("Potting bench leg", (x + leg, reserve, 0.70), (0.10, 0.85, 1.4), m["steel"])
        for j in range(7):
            b.box(
                "Slatted potting bench",
                (x, reserve - 0.4 + j * 0.13, 1.43),
                (3.1, 0.10, 0.09),
                m["wood"],
            )
        for offset in (-0.95, 0, 0.95):
            a.plant((x + offset, reserve, 1.48), 0.60)
    # Glasshouse mullions and translucent far glazing establish a built environment.
    glazing = b.mat("Greenhouse glazing", (193, 222, 216), 0.15, transmission=0.65)
    for x in np.arange(-8, 9, 2):
        b.box(
            "Aluminium greenhouse mullion",
            (float(x), reserve + 1.0, 2.15),
            (0.07, 0.09, 4.3),
            m["steel"],
        )
        if x < 8:
            b.box(
                "Frosted greenhouse pane",
                (float(x + 1), reserve + 1.04, 2.15),
                (1.91, 0.025, 4.1),
                glazing,
                bevel=0,
            )
    for z in (0.1, 2.0, 4.2):
        b.box("Greenhouse horizontal frame", (0, reserve + 1, z), (16, 0.10, 0.07), m["steel"])
    tools = b.root("Garden tools", (-4.2, float(xy[:, 1].min() - 1.7), 0))
    green = b.mat("Watering can enamel", (79, 118, 98), 0.32, 0.25)
    b.cyl("Watering can body", (0, 0, 0.34), 0.29, 0.62, green, tools)
    b.tube(
        "Watering can curved handle",
        [(-0.18, 0, 0.57), (-0.43, 0, 0.76), (-0.54, 0, 0.46), (-0.23, 0, 0.20)],
        0.045,
        green,
        tools,
    )
    b.tube(
        "Watering can spout",
        [(0.23, 0, 0.16), (0.54, 0, 0.42), (0.73, 0, 0.60)],
        0.055,
        green,
        tools,
    )
    b.sphere("Watering rose", (0.76, 0, 0.63), 0.11, m["steel"], tools, (0.45, 1, 1))
    for i in range(3):
        packet = b.box(
            "Seed packet",
            (0.1 + i * 0.28, -0.7, 0.013 + i * 0.004),
            (0.24, 0.38, 0.014),
            m["pale"],
            tools,
            0.008,
        )
        b.box(
            "Seed packet print",
            (packet.location.x, -0.7, packet.location.z + 0.009),
            (0.16, 0.20, 0.003),
            m["green"],
            tools,
            0,
        )
    b.box("Trowel handle", (0.7, 0.6, 0.07), (0.40, 0.11, 0.10), m["wood"], tools, 0.04)
    b.sphere("Trowel steel blade", (1.02, 0.6, 0.055), 0.20, m["steel"], tools, (1.1, 0.6, 0.12))
    b.camera((2.5, -9.6, 10.8), (0, 0, 0.3), 43)
    v2.illumination("R1")
    for f, (pos, yaw, dist) in enumerate(zip(xy, heading, distance), 1):
        carrier.location = (float(pos[0]), float(pos[1]), 0)
        carrier.rotation_euler.z = float(yaw)
        carrier.keyframe_insert("location", frame=f)
        carrier.keyframe_insert("rotation_euler", frame=f)
        for ob, mode, radius in b.ANIM:
            if mode == "wheel":
                ob.rotation_euler.y = float(dist / radius)
                ob.keyframe_insert("rotation_euler", frame=f)
    return {
        "object_count": 1,
        "world_xy": xy.tolist(),
        "source_xy": data["xy_px"],
        "smoothing_max_error_source_px": error,
        "support": "Continuous greenhouse concrete floor",
        "motion": "Measured route replay with driven wheel rotation",
        "not_pixel_exact": True,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--assets-root", type=Path, required=True)
    p.add_argument("--device", default="optix")
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--preview-size", type=int, default=1280)
    p.add_argument("--probe", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace.exists() or namespace.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("Blender generation requires svcl-self-improve pods/jobs")
    plan = json.loads(args.plan.read_text())
    contract_path = Path(plan["geometry_contract"])
    data = json.loads(contract_path.read_text())
    state = json.loads(Path(plan["state"]).read_text())
    if data["source_sha256"] != state["source_sha256"] or data["family"] != "O-32":
        raise ValueError("Route contract does not match source state")
    started = time.time()
    args.out.mkdir(parents=True, exist_ok=True)
    b.ASSETS = args.assets_root
    b.ANIM.clear()
    random.seed(1932)
    scene, devices = v2.configure(
        SimpleNamespace(size=args.preview_size, samples=args.samples, device=args.device), data
    )
    scene.render.threads = args.threads
    v2.path_data = path_data
    variant = int(plan["domain_index"])
    record = greenhouse(data) if variant == 4 else v2.route_scene(f"R{variant + 1}", data)
    for ob in scene.objects:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "LINEAR"
    frames = [1, 25, 50] if args.probe else list(range(1, data["frames"] + 1))
    (args.out / "frames").mkdir(exist_ok=True)
    animated = [ob for ob in scene.objects if ob.animation_data]
    cache = {}
    for frame in frames:
        scene.frame_set(frame)
        target = args.out / "frames" / f"{frame:04d}.png"
        signature = tuple(
            tuple(round(float(v), 7) for v in (*ob.location, *ob.rotation_euler)) for ob in animated
        )
        if signature in cache:
            shutil.copyfile(cache[signature], target)
        else:
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            cache[signature] = target
        print("ROUTE_FRAME", data["sample"], variant, frame, flush=True)
    for label, frame in zip(("first", "mid", "last"), (1, 25, 50)):
        shutil.copyfile(args.out / "frames" / f"{frame:04d}.png", args.out / f"probe_{label}.png")
    result = {
        "schema": "natural-route/1",
        "status": "probe" if args.probe else "rendered",
        "family": "O-32",
        "sample": data["sample"],
        "enabled_devices": devices,
        "natural_design": plan["natural_design"],
        "motion_validation": record,
        "source_native_timing_preserved": True,
        "presentation_changes": [
            "Three-quarter camera and uniformly scaled measured route",
            "Continuous physical support replaces disconnected pictorial dashes",
            "Vehicle footprint and heading replace source circular marker",
        ],
        "source_frames": data["frames"],
        "fps": data["fps"],
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "execution_namespace": "svcl-self-improve",
        "visual_review": "pending",
        "semantic_review": "pending",
        "contract_sha256": hashlib.sha256(contract_path.read_bytes()).hexdigest(),
        "elapsed_s": time.time() - started,
    }
    if not args.probe:
        result["video"] = encode(
            args.out,
            data["frames"],
            data["fps"],
            scene.render.resolution_x,
            scene.render.resolution_y,
        )
    (args.out / "render.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
