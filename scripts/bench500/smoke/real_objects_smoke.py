#!/usr/bin/env python3
"""Smoke test for the real-v2 procedural objects: one of each on a plane, checked via the ID pass.

    Blender -b --python-exit-code 1 -P scripts/bench500/smoke/real_objects_smoke.py -- \\
        --out outputs/bench500-blender/real-v2/smoke [--size 512] [--spp 16]

Builds every ``proc:<key>`` object through :func:`real_objects.build` from a synthetic
footprint of its shape class, renders a top-down orthographic still (``objects.png``) and an
object-index pass, and asserts for every object that (1) its ID mask is exactly one 8-connected
region, (2) its pixels carry the pass index it was built with, (3) nothing lies outside its
footprint beyond an allowance (2 px for solids; the rim / plate width for marks and lights,
whose carriers are outside the ink by construction), and (4) every returned part is parented to
the primary and tagged. Orthographic on purpose: the widest band of a solid then projects to
its footprint exactly, so the containment check reads the ``_Cylinder`` rule directly.

Writes ``objects.json`` (per-object statistics) beside the PNG and exits non-zero on failure.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE.parents[1] / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import archetypes as arch  # noqa: E402
import engine_geometry as eg  # noqa: E402
import real_object_shapes as shapes  # noqa: E402
import real_objects as ro  # noqa: E402

ABSTRACT_PX = 1024  # synthetic state resolution; the render is ABSTRACT_PX / downsample
COLUMNS = 7
MIN_PIXELS = 30

# Shape class each object is exercised with (one of its catalogue classes) and its colour.
SCENARIOS: list[tuple[str, str, tuple[int, int, int], str]] = [
    ("billiard_ball", "disc", (12, 12, 12), "keep_hue"),
    ("billiard_ball", "disc", (220, 40, 40), "free"),
    ("bowling_ball", "disc", (30, 60, 200), "keep_hue"),
    ("plain_ball", "disc", (240, 200, 30), "keep_hue"),
    ("hockey_puck", "disc", (20, 20, 22), "keep_hue"),
    ("wood_block", "square", (200, 60, 40), "keep_hue"),
    ("stage_crate", "square", (40, 40, 44), "keep_hue"),
    ("lego_brick", "rect", (13, 105, 172), "keep_hue"),
    ("toy_car", "rect", (60, 140, 60), "keep_hue"),
    ("robot_vacuum", "disc", (230, 230, 226), "keep_hue"),
    ("push_pin", "dot", (220, 40, 40), "keep_hue"),
    ("o_ring", "ring", (20, 20, 20), "keep_hue"),
    ("hoop", "ring", (220, 40, 40), "keep_hue"),
    ("donut", "ring", (200, 60, 120), "keep_hue"),
    ("rod", "line", (120, 80, 40), "keep_hue"),
    ("tape_strip", "line", (240, 200, 30), "keep_hue"),
    ("label_card", "rect", (236, 232, 222), "free"),
    ("printed_card", "text", (20, 120, 40), "keep_hue"),
    ("chalk_trail", "line", (240, 150, 40), "keep_hue"),
    ("chalk_dot", "dot", (240, 150, 40), "keep_hue"),
    ("chalk_arrow", "arrow", (240, 150, 40), "keep_hue"),
    ("marker_trail", "line", (240, 120, 30), "keep_hue"),
    ("paint_ring", "ring", (220, 40, 40), "keep_hue"),
    ("led_ring", "ring", (220, 40, 40), "keep_hue"),
    ("led_dot", "dot", (40, 220, 60), "keep_hue"),
    ("led_line", "line", (40, 120, 240), "keep_hue"),
    ("light_pool", "disc", (240, 200, 60), "keep_hue"),
    ("led_sign", "text", (40, 220, 60), "keep_hue"),
    ("cookie_round", "disc", (240, 120, 160), "keep_hue"),
    ("cookie_cutout", "triangle", (120, 60, 200), "keep_hue"),
    ("cookie_ring", "ring", (60, 160, 220), "keep_hue"),
    ("foam_cutout", "polygon", (228, 228, 204), "keep_hue"),
    ("sign_blank", "polygon", (240, 200, 30), "keep_hue"),
    ("wooden_disc", "disc", (60, 120, 220), "keep_hue"),
    ("wooden_plank", "rect", (220, 120, 40), "keep_hue"),
    ("wooden_wedge", "triangle", (60, 180, 80), "keep_hue"),
    ("cookie_kit", "square", (240, 120, 160), "keep_hue"),
    ("foam_cutout_kit", "disc", (200, 200, 240), "keep_hue"),
    ("sign_blank_kit", "triangle", (220, 40, 40), "keep_hue"),
    ("wooden_block_kit", "polygon", (240, 200, 30), "keep_hue"),
    # natural-2500 pilot objects, one per shape class (docs/natural-2500/BUILDER-BRIEF.md).
    ("poker_chip", "disc", (196, 42, 46), "keep_hue"),
    ("scrabble_tile", "square", (226, 204, 156), "keep_hue"),
    ("domino_tile_heritage", "rect", (236, 230, 214), "keep_hue"),
    ("give_way_sign", "triangle", (238, 236, 230), "keep_hue"),
    ("hex_nut", "polygon", (150, 154, 160), "keep_hue"),
    ("jar_band", "ring", (206, 188, 150), "keep_hue"),
    ("pencil", "line", (226, 176, 40), "keep_hue"),
    ("steel_washer", "disc", (186, 190, 196), "keep_hue"),
    ("chessboard", "grid", (214, 184, 132), "keep_hue"),
    ("house_number", "digit", (32, 34, 38), "keep_hue"),
    ("ball_bearing", "dot", (188, 192, 198), "keep_hue"),
    ("beaker", "disc", (222, 228, 226), "keep_hue"),
]

OBJECT_CONFIGS = HERE.parents[2] / "configs" / "bench500" / "objects"


def declared_overhang(key: str) -> float:
    """The object's declared ``overhang_frac``: the share of its projection outside the mask.

    BUILDER-BRIEF invariant 1 (revised 2026-09-17): a handle, spout or moulding that really
    belongs to the object is allowed as long as the descriptor declares it, so the check is
    "the mesh agrees with the descriptor", never "the mesh has no overhang". An *undeclared*
    overhang still fails, and the raw pixel count is always reported.
    """
    path = OBJECT_CONFIGS / f"{key}.json"
    if not path.exists():
        return 0.0
    try:
        return float(json.loads(path.read_text()).get("overhang_frac") or 0.0)
    except (ValueError, OSError):
        return 0.0


# --------------------------------------------------------------------------------------------
# Synthetic footprints
# --------------------------------------------------------------------------------------------


def polygon_mask(poly: np.ndarray, h: int, w: int) -> np.ndarray:
    """Even-odd rasterisation of one polygon (pixel centres)."""
    ys, xs = np.mgrid[0:h, 0:w]
    px, py = xs + 0.5, ys + 0.5
    inside = np.zeros((h, w), dtype=bool)
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        crosses = (y0 > py) != (y1 > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            x_at = x0 + (py - y0) * (x1 - x0) / (y1 - y0)
        inside ^= crosses & (px < x_at)
    return inside


def regular_polygon(cx: float, cy: float, r: float, n: int, rot: float = 0.0) -> np.ndarray:
    t = rot + 2 * math.pi * np.arange(n) / n
    return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], axis=1)


def rect_polygon(cx: float, cy: float, w: float, h: float, angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    ex, ey = np.array([c, s]) * w / 2, np.array([-s, c]) * h / 2
    centre = np.array([cx, cy])
    return np.array([centre - ex - ey, centre + ex - ey, centre + ex + ey, centre - ex + ey])


def make_footprint(
    mapping: eg.PlaneMapping,
    shape_class: str,
    cx: float,
    cy: float,
    r: float,
    *,
    stroke_px: float = 7.0,
) -> arch.Footprint:
    """A footprint of one shape class centred at pixel ``(cx, cy)`` with reach ``r`` px."""
    h, w = mapping.height, mapping.width
    segments = np.zeros((0, 4))
    thickness = 0.0
    holes: list[bool] | None = None
    if shape_class in ("disc", "dot"):
        polys = [regular_polygon(cx, cy, r, 96)]
    elif shape_class == "ring":
        polys = [regular_polygon(cx, cy, r, 96), regular_polygon(cx, cy, 0.62 * r, 96)]
        holes = [False, True]
    elif shape_class == "square":
        polys = [rect_polygon(cx, cy, 1.6 * r, 1.6 * r, math.radians(12))]
    elif shape_class == "rect":
        polys = [rect_polygon(cx, cy, 2.0 * r, 0.9 * r, math.radians(-20))]
    elif shape_class == "triangle":
        polys = [regular_polygon(cx, cy, r, 3, math.pi / 2)]
    elif shape_class == "polygon":
        polys = [regular_polygon(cx, cy, r, 5, math.pi / 2)]
    elif shape_class == "grid":
        polys = [rect_polygon(cx, cy, 1.7 * r, 1.7 * r, math.radians(6))]
    elif shape_class == "digit":
        # One connected glyph -- a blocky "7". A cast numeral has to be a single ID region,
        # so the three-bar "text" footprint (which only works behind a plate) will not do.
        polys = [
            np.array(
                [
                    [cx - 0.62 * r, cy - 0.95 * r],
                    [cx + 0.62 * r, cy - 0.95 * r],
                    [cx + 0.62 * r, cy - 0.62 * r],
                    [cx + 0.10 * r, cy + 0.95 * r],
                    [cx - 0.22 * r, cy + 0.95 * r],
                    [cx + 0.28 * r, cy - 0.62 * r],
                    [cx - 0.62 * r, cy - 0.62 * r],
                ]
            )
        ]
    elif shape_class in ("line", "arrow"):
        thickness = float(stroke_px)
        p = np.array([cx - 0.85 * r, cy + 0.5 * r])
        q = np.array([cx + 0.85 * r, cy - 0.5 * r])
        d = (q - p) / np.linalg.norm(q - p)
        nrm = np.array([-d[1], d[0]]) * thickness / 2
        polys = [np.array([p - nrm, q - nrm, q + nrm, p + nrm])]
        segments = np.array([[p[0], p[1], q[0], q[1]]])
    elif shape_class == "text":
        polys = [
            rect_polygon(cx - 0.55 * r, cy, 0.25 * r, 0.9 * r, 0.0),
            rect_polygon(cx, cy, 0.25 * r, 0.9 * r, 0.0),
            rect_polygon(cx + 0.55 * r, cy, 0.25 * r, 0.9 * r, 0.0),
        ]
    else:
        raise ValueError(shape_class)
    mask = np.zeros((h, w), dtype=bool)
    for i, poly in enumerate(polys):
        m = polygon_mask(poly, h, w)
        mask = mask & ~m if (holes and holes[i]) else mask | m
    rings = [np.stack(mapping.edge_to_plane(p[:, 0], p[:, 1]), axis=1) for p in polys]
    centre = mapping.uv_to_plane(cx - 0.5, cy - 0.5)
    k = mapping.k
    seg_plane = segments.copy()
    if len(seg_plane):
        a1, b1 = mapping.edge_to_plane(seg_plane[:, 0], seg_plane[:, 1])
        a2, b2 = mapping.edge_to_plane(seg_plane[:, 2], seg_plane[:, 3])
        seg_plane = np.stack([a1, b1, a2, b2], axis=1)
    return arch.Footprint(
        rings=rings,
        centre=(float(centre[0]), float(centre[1])),
        area=float(mask.sum()) * k * k,
        segments=seg_plane,
        thickness=thickness * k,
        mask=mask,
        mapping=mapping,
        shape_class=shape_class,
        hole_flags=holes,
    )


# --------------------------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------------------------


def reset_scene(size: int, spp: int) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.frame_set(1)
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.6, 0.62, 0.66, 1.0)
    background.inputs["Strength"].default_value = 0.8
    sun = bpy.data.lights.new("sun", type="SUN")
    sun.energy = 3.0
    sun.angle = math.radians(3.0)
    sun_obj = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(35.0), 0.0, math.radians(30.0))


def add_ground(side: float) -> bpy.types.Object:
    verts = np.array(
        [[-side, -side, 0.0], [side, -side, 0.0], [side, side, 0.0], [-side, side, 0.0]]
    )
    mesh = arch.make_mesh("ground", verts, [[0, 1, 2, 3]])
    mesh.materials.append(arch.solid_material("ground", (150, 150, 146), roughness=0.8))
    obj = bpy.data.objects.new("ground", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_camera(mapping: eg.PlaneMapping) -> bpy.types.Object:
    data = bpy.data.cameras.new("camera")
    data.type = "ORTHO"
    data.ortho_scale = 2.0 * max(mapping.half_a, mapping.half_b)
    cam = bpy.data.objects.new("camera", data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (0.0, 0.0, 20.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.scene.camera = cam
    return cam


def setup_index_output(index_dir: Path) -> None:
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    view_layer.use_pass_object_index = True
    view_layer.pass_alpha_threshold = 0.5
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    composite = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(layers.outputs["Image"], composite.inputs["Image"])
    output = tree.nodes.new("CompositorNodeOutputFile")
    output.base_path = str(index_dir)
    output.file_slots[0].path = "idx_"
    output.format.file_format = "OPEN_EXR"
    output.format.color_mode = "RGB"
    output.format.color_depth = "32"
    tree.links.new(layers.outputs["IndexOB"], output.inputs[0])


def read_index_exr(path: Path, width: int, height: int) -> np.ndarray:
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        w, h = image.size
        if (w, h) != (width, height):
            raise RuntimeError(f"index pass is {w}x{h}, expected {width}x{height}")
        buffer = np.empty(w * h * image.channels, dtype=np.float32)
        image.pixels.foreach_get(buffer)
        return np.rint(buffer.reshape(h, w, image.channels)[::-1, :, 0]).astype(np.int32)
    finally:
        bpy.data.images.remove(image)


def downsample_max(mask: np.ndarray, factor: int) -> np.ndarray:
    h, w = mask.shape
    return (
        mask[: h - h % factor, : w - w % factor]
        .reshape(h // factor, factor, w // factor, factor)
        .any(axis=(1, 3))
    )


# --------------------------------------------------------------------------------------------
# Lifted helpers and the build() seams the object grid does not exercise
# --------------------------------------------------------------------------------------------


def check_lifted_helpers(mapping: eg.PlaneMapping) -> dict[str, object]:
    """Exercise ``make_car``, ``add_lego_studs``, the striped ball and ``build()`` overrides."""
    report: dict[str, object] = {}
    car = ro.make_car("helper_car", (200, 40, 40), 0.9, 0.4)
    assert car[0].name == "helper_car_body"
    assert all(o.parent is car[0] for o in car[1:]), "car parts must ride the body"
    for obj in car:
        pts = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
        assert shapes.inside_rect(pts, 0.9, 0.4), obj.name
    report["make_car_parts"] = len(car)
    abs_mat = ro.lego_material("helper_abs", (13, 105, 172))
    studs = ro.add_lego_studs("helper_plate", (0.0, 0.0), 0.0, (0.064, 0.032), abs_mat, 0.008)
    assert len(studs) == 32 and studs[0].name.startswith("helper_plate_stud_")  # 8 x 4 on pitch
    xs = np.array([o.location[0] for o in studs])
    assert abs(xs.max() - xs.min() - 7 * 0.008) < 1e-6, "studs must sit on the real pitch"
    report["studs"] = len(studs)
    striped = ro.mat_billiard_ball("helper_stripe", (240, 200, 30), stripe=True)
    assert any(n.type == "VALTORGB" for n in striped.node_tree.nodes)
    plain = ro.mat_billiard_ball("helper_plain", (240, 200, 30))
    bsdf = plain.node_tree.nodes["Principled BSDF"]
    # A node socket is single precision: 0.35 round-trips as 0.3499999940395355, so an exact
    # comparison here fails for every value that is not a dyadic fraction.
    assert abs(bsdf.inputs["Roughness"].default_value - shapes.BILLIARD_ROUGHNESS) < 1e-6  # D11
    assert bsdf.inputs["Coat Weight"].default_value == 0.0
    mid = bsdf.inputs["Base Color"].default_value
    assert abs(mid[0] - 0.871) < 0.01, "the lifted rgb() must linearise (240 -> 0.871)"
    for obj in car + studs:
        bpy.data.objects.remove(obj)
    # build(): a descriptor dict, a size override, a carrier override, an oblique camera.
    fp = make_footprint(mapping, "line", 512.0, 512.0, 40.0)
    descriptor = {
        "schema": "bench500-object/v1",
        "key": "marker_trail",
        "kind": "mark",
        "colour": {"contrast_carrier": "rim"},
        "size_m": {"nominal": 0.02},
    }
    objs = ro.build(fp, descriptor, (240, 120, 30), 0.02, 99, "oblique_low", carrier="none")
    assert len(objs) == 1 and objs[0].pass_index == 99, "carrier=none must build no rim"
    objs = ro.build(fp, descriptor, (240, 120, 30), None, 98, "top_down")
    assert len(objs) == 2 and objs[1].get("carrier") == "rim" and objs[1].parent is objs[0]
    assert all(o.pass_index == 98 for o in objs)
    report["build_rim_parts"] = len(objs)
    square = make_footprint(mapping, "square", 512.0, 512.0, 40.0)
    try:
        ro.build(square, "toy_car", (60, 140, 60), None, 97, "top_down")
    except ValueError as exc:
        report["toy_car_refusal"] = str(exc)
    else:
        raise AssertionError("toy_car must refuse a square footprint")
    for name in list(bpy.data.objects.keys()):
        if name.startswith("L_marker_trail"):
            bpy.data.objects.remove(bpy.data.objects[name])
    return report


# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--spp", type=int, default=16)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if ABSTRACT_PX % args.size:
        raise SystemExit("--size must divide 1024")
    factor = ABSTRACT_PX // args.size

    reset_scene(args.size, args.spp)
    mapping = eg.PlaneMapping(ABSTRACT_PX, ABSTRACT_PX, "top_down")
    add_ground(3.0 * mapping.half_a)
    add_camera(mapping)
    index_dir = out / "idpass"
    index_dir.mkdir(exist_ok=True)
    setup_index_output(index_dir)
    arch.reset_layer_images()
    helper_report = check_lifted_helpers(mapping)
    print("lifted helpers:", helper_report)

    cell = ABSTRACT_PX / COLUMNS
    rows = math.ceil(len(SCENARIOS) / COLUMNS)
    row_h = ABSTRACT_PX / rows
    reach = 0.30 * min(cell, row_h)
    records = []
    footprints = {}
    for index, (key, shape_class, rgb, rule) in enumerate(SCENARIOS):
        pass_index = index + 1
        cx = (index % COLUMNS + 0.5) * cell
        cy = (index // COLUMNS + 0.5) * row_h
        fp = make_footprint(mapping, shape_class, cx, cy, reach)
        objects = ro.build(
            fp,
            key,
            rgb,
            None,
            pass_index,
            "top_down",
            colour_rule=rule,
            name=f"L_{pass_index:02d}_{key}",
        )
        primary = objects[0]
        archetype = ro.REAL_REGISTRY[shapes.PROC_PREFIX + key]
        if archetype.centred:
            primary.location = (fp.centre[0], fp.centre[1], 0.0)
        footprints[pass_index] = fp
        records.append(
            {
                "pass_index": pass_index,
                "key": key,
                "shape_class": shape_class,
                "colour_rule": rule,
                "kind": archetype.kind,
                "centred": archetype.centred,
                "objects": [o.name for o in objects],
                "parts_parented": all(o.parent is primary for o in objects[1:]),
                "pass_tagged": all(o.pass_index == pass_index for o in objects),
                "carriers": sorted({str(o.get("carrier")) for o in objects if o.get("carrier")}),
            }
        )

    scene = bpy.context.scene
    scene.render.filepath = str(out / "objects.png")
    bpy.ops.render.render(write_still=True)
    exr = next(iter(sorted(index_dir.glob("idx_*.exr"))), None)
    if exr is None:
        raise SystemExit("no index EXR written")
    index = read_index_exr(exr, args.size, args.size)

    failures = []
    for record in records:
        pi = record["pass_index"]
        fp = footprints[pi]
        mask = index == pi
        count = int(mask.sum())
        components = shapes.connected_components(mask)
        allowance = 2
        if record["kind"] in ("mark", "light"):
            stroke_px = fp.stroke_width() / fp.k
            allowance += math.ceil(
                max(shapes.rim_px(stroke_px), shapes.PLATE_MARGIN_MAX_PX) / factor
            )
        footprint = eg.dilate(downsample_max(fp.mask, factor), allowance)
        outside = int((mask & ~footprint).sum())
        declared = declared_overhang(record["key"])
        measured = outside / count if count else 0.0
        record.update(
            {
                "pixels": count,
                "components": components,
                "outside_px": outside,
                "allowance_px": allowance,
                "declared_overhang_frac": round(declared, 4),
                "measured_overhang_frac": round(measured, 4),
            }
        )
        problems = []
        if count < MIN_PIXELS:
            problems.append(f"only {count} px")
        if components != 1:
            problems.append(f"{components} components")
        if outside and measured > declared:
            problems.append(
                f"{outside} px outside the footprint (+{allowance} px) = "
                f"{measured:.3f} of the object, over the declared {declared:.3f}"
            )
        if not record["parts_parented"]:
            problems.append("a part is not parented to the primary")
        if not record["pass_tagged"]:
            problems.append("a part lost its pass index")
        record["problems"] = problems
        if problems:
            failures.append(f"{record['key']} (pass {pi}): " + "; ".join(problems))
    report = {
        "schema": "bench500-real-objects-smoke/v1",
        "size": args.size,
        "spp": args.spp,
        "abstract_px": ABSTRACT_PX,
        "objects": records,
        "lifted_helpers": helper_report,
        "failures": failures,
        "blender": bpy.app.version_string,
    }
    (out / "objects.json").write_text(json.dumps(report, indent=1))
    for record in records:
        verdict = "FAIL " + "; ".join(record["problems"]) if record["problems"] else "ok"
        print(
            f"{record['pass_index']:2d} {record['key']:18s} {record['shape_class']:9s} "
            f"px={record['pixels']:6d} comp={record['components']} "
            f"outside={record['outside_px']} "
            f"over={record['measured_overhang_frac']:.3f}/{record['declared_overhang_frac']:.3f} "
            f"carriers={record['carriers']} {verdict}"
        )
    print(f"rendered {out / 'objects.png'}; {len(records) - len(failures)}/{len(records)} ok")
    if failures:
        print("FAILURES:\n  " + "\n  ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
