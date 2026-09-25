#!/usr/bin/env python3
"""Render one procedural object per image, large, for an eye check against its build sheet.

    Blender -b --python-exit-code 1 -P scripts/bench500/smoke/pilot_probe.py -- \\
        --out <dir> [--size 512] [--spp 48] [--keys poker_chip,hex_nut]

The smoke test renders everything at once, top-down and orthographic, because that is what
reads the containment invariant exactly. It is the wrong picture for judging construction: a
top-down orthographic view of a domino shows neither its layer seam nor its chamfers. This
renders each object alone under a 52 mm three-quarter view -- A's framing reason, "broad
three-quarter view makes layered fronts and object thickness visible"
(``render_v2.py:236``) -- so every construction bullet can be pointed at or declared missing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent, HERE.parents[1] / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import archetypes as arch  # noqa: E402
import engine_geometry as eg  # noqa: E402
import real_objects as ro  # noqa: E402
import real_objects_smoke as smoke  # noqa: E402

PILOT: list[tuple[str, str, tuple[int, int, int]]] = [
    ("poker_chip", "disc", (196, 42, 46)),
    ("scrabble_tile", "square", (226, 204, 156)),
    ("domino_tile_heritage", "rect", (236, 230, 214)),
    ("give_way_sign", "triangle", (238, 236, 230)),
    ("hex_nut", "polygon", (150, 154, 160)),
    ("jar_band", "ring", (206, 188, 150)),
    ("pencil", "line", (226, 176, 40)),
    ("steel_washer", "disc", (186, 190, 196)),
    ("chessboard", "grid", (214, 184, 132)),
    ("house_number", "digit", (32, 34, 38)),
    ("ball_bearing", "dot", (188, 192, 198)),
    ("beaker", "disc", (222, 228, 226)),
]


def reset(size: int, spp: int) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    # AgX + Medium High Contrast, as every approved preview was graded (render_v2.py:790).
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.45, 0.5, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    for name, loc, energy, size_m, colour in (
        ("key", (-2.4, -2.0, 3.4), 900.0, 2.4, (1.0, 0.94, 0.84)),
        ("fill", (2.6, 1.6, 2.2), 320.0, 3.0, (0.8, 0.88, 1.0)),
    ):
        light = bpy.data.lights.new(name, type="AREA")
        light.shape = "DISK"
        light.energy = energy
        light.size = size_m
        light.color = colour
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = loc
        direction = np.array(loc)
        obj.rotation_euler = _aim(direction)


def _aim(location: np.ndarray) -> tuple[float, float, float]:
    from mathutils import Vector

    return (-Vector(tuple(location))).to_track_quat("-Z", "Y").to_euler()


def frame(centre: np.ndarray, reach: float) -> None:
    from mathutils import Vector

    data = bpy.data.cameras.new("camera")
    data.lens = 52.0
    cam = bpy.data.objects.new("camera", data)
    bpy.context.scene.collection.objects.link(cam)
    # Fill the frame: a 52 mm lens at 3.6 reach sees 2.5 reach across, so the object's
    # bounding sphere covers ~80 % of the width and its construction is legible at 512 px.
    direction = np.array([-1.35, -2.05, 1.5])
    offset = direction / np.linalg.norm(direction) * reach * 3.6
    cam.location = tuple(centre + offset)
    cam.rotation_euler = (
        (Vector(tuple(centre - (centre + offset)))).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.scene.camera = cam


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--spp", type=int, default=48)
    parser.add_argument("--keys", default="")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    wanted = {k for k in args.keys.split(",") if k}
    records = []
    for key, shape_class, rgb in PILOT:
        if wanted and key not in wanted:
            continue
        reset(args.size, args.spp)
        arch.reset_layer_images()
        mapping = eg.PlaneMapping(1024, 1024, "top_down")
        ground = smoke.add_ground(3.0 * mapping.half_a)
        ground.data.materials.clear()
        ground.data.materials.append(
            arch.solid_material("probe_ground", (132, 130, 126), roughness=0.85)
        )
        # A probe draws its line footprints at a plausible stroke: the smoke grid's fixed
        # 7 px stroke against a 190 px reach would make a pencil a hairline.
        fp = smoke.make_footprint(
            mapping, shape_class, 512.0, 512.0, 190.0, stroke_px=max(7.0, 0.16 * 190.0)
        )
        objects = ro.build(fp, key, rgb, None, 1, "oblique_low", name=f"P_{key}")
        archetype = ro.REAL_REGISTRY[f"proc:{key}"]
        if archetype.centred:
            objects[0].location = (fp.centre[0], fp.centre[1], 0.0)
        bpy.context.view_layer.update()
        pts = np.vstack(
            [
                np.array([o.matrix_world @ v.co for v in o.data.vertices])
                for o in objects
                if getattr(o.data, "vertices", None)
            ]
        )
        centre = np.array([pts[:, 0].mean(), pts[:, 1].mean(), pts[:, 2].mean()])
        reach = float(np.linalg.norm(pts - centre, axis=1).max())
        frame(centre, reach)
        bpy.context.scene.render.filepath = str(out / f"{key}.png")
        bpy.ops.render.render(write_still=True)
        records.append({"key": key, "objects": [o.name for o in objects], "reach": reach})
        print(f"{key:22s} {len(objects)} objects -> {out / (key + '.png')}")
    (out / "probes.json").write_text(
        json.dumps({"schema": "bench500-pilot-probe/v1", "probes": records}, indent=1)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
