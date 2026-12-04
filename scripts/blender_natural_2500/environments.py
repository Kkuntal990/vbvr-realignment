"""Detailed, strict scene dressing for the natural 2,500 Blender render batch.

All geometry is expressed in SceneBuilder's plane-local coordinates and parented
under its root. Task geometry is untouched. Context props are fitted into screen
margins with an explicit projected-bounds exclusion check. Import only in Blender;
the accompanying JSON registry can be read by the ordinary Python compiler.
"""

from __future__ import annotations

import math
from typing import Any

import bpy
import numpy as np
from mathutils import Vector


def _profile(title, kind, tone, accent, props, pbr):
    return {
        "title": title,
        "surface_kind": kind,
        "surface_rgb": tone,
        "accent_rgb": accent,
        "props": props.split(),
        "pbr": pbr,
    }


ENVIRONMENTS = {
    "bearing_inspection": _profile(
        "Bearing inspection station",
        "metal",
        [103, 114, 118],
        [47, 81, 94],
        "caliper parts_tray cloth bearing_cage manual",
        "Metal007",
    ),
    "billiards_room": _profile(
        "Neighborhood billiards room",
        "felt",
        [48, 99, 74],
        [111, 62, 31],
        "cue_rack chalk scoreboard cloth",
        "Fabric029",
    ),
    "orchard_packing": _profile(
        "Orchard packing line",
        "metal",
        [157, 161, 157],
        [88, 117, 64],
        "crate scale carton gloves plant_pot",
        "Metal007",
    ),
    "putting_corner": _profile(
        "Indoor putting practice",
        "grass",
        [80, 110, 65],
        [218, 218, 194],
        "putter basket sports_ball bench tool_case",
        "Grass004",
    ),
    "coin_service": _profile(
        "Coin mechanism service bench",
        "rubber",
        [74, 94, 101],
        [187, 139, 56],
        "screwdriver spring parts_tray caliper manual",
        "Rubber004",
    ),
    "bookshop": _profile(
        "Bookshop display counter",
        "wood",
        [146, 101, 67],
        [72, 94, 100],
        "books bookend receipt twine ledger",
        "Wood048",
    ),
    "ceramic_workshop": _profile(
        "Ceramic tile workshop",
        "stone",
        [181, 168, 150],
        [48, 84, 135],
        "tile_stack sponge glaze_jar brush bucket",
        "Concrete034",
    ),
    "soap_packing": _profile(
        "Soapmaker packing bench",
        "paper",
        [209, 186, 150],
        [106, 132, 114],
        "wrapping_roll twine stamp scale ingredient_jar",
        "Paper004",
    ),
    "confectionery": _profile(
        "Confectioner pastry counter",
        "stone",
        [207, 201, 191],
        [125, 74, 51],
        "mould scraper ingredient_jar wrapping_roll cloth",
        "Marble012",
    ),
    "renovation_floor": _profile(
        "Renovation materials staging",
        "concrete",
        [146, 143, 134],
        [174, 119, 59],
        "timber_stack ruler tool_case gloves bucket",
        "Concrete033",
    ),
    "film_studio": _profile(
        "Film studio grip floor",
        "wood",
        [118, 103, 86],
        [53, 61, 68],
        "sandbag light_stand cable_coil tool_case manual",
        "Wood062",
    ),
    "residential_pool": _profile(
        "Residential pool floor",
        "tile",
        [126, 186, 193],
        [232, 229, 203],
        "skimmer towel deck_chair plant_pot bottle",
        "PavingStones037",
    ),
    "park_path": _profile(
        "Park maintenance path",
        "paving",
        [155, 148, 134],
        [75, 107, 61],
        "bench bin bollard plant_pot gloves",
        "PavingStones037",
    ),
    "canal_basin": _profile(
        "Canal maintenance basin",
        "water",
        [75, 119, 114],
        [149, 106, 58],
        "rope_coil bollard shed bucket plant_pot",
        "Ground033",
    ),
    "warehouse_aisle": _profile(
        "Warehouse picking aisle",
        "concrete",
        [149, 149, 143],
        [173, 119, 50],
        "pallet hand_truck shelving carton tool_case",
        "Concrete033",
    ),
    "greenhouse": _profile(
        "Greenhouse propagation bench",
        "metal",
        [160, 165, 149],
        [60, 106, 59],
        "watering_can seed_packets trowel plant_pot crate",
        "Metal007",
    ),
    "scrap_yard": _profile(
        "Scrap sorting yard",
        "asphalt",
        [88, 89, 84],
        [157, 102, 57],
        "tyre_stack shed bin gloves tool_case",
        "Asphalt033",
    ),
    "museum_archive": _profile(
        "Museum storage aisle",
        "paper",
        [201, 195, 174],
        [104, 118, 118],
        "framed_art archive_box cloth ledger brush",
        "Paper001",
    ),
    "tailoring": _profile(
        "Tailor cutting table",
        "felt",
        [152, 161, 143],
        [144, 77, 67],
        "scissors ruler thread_spool fabric_swatches manual",
        "Fabric029",
    ),
    "stained_glass": _profile(
        "Stained glass assembly bench",
        "wood",
        [169, 149, 115],
        [56, 127, 134],
        "pliers foil_roll burnisher cloth engraved_plate",
        "Wood051",
    ),
    "gasket_inspection": _profile(
        "Gasket inspection mat",
        "rubber",
        [121, 145, 140],
        [111, 84, 57],
        "caliper parts_tray punch ruler manual",
        "Rubber004",
    ),
    "mosaic_restoration": _profile(
        "Mosaic restoration table",
        "stone",
        [193, 181, 158],
        [123, 90, 62],
        "brush mortar_bowl scraper tile_stack chart_clipboard",
        "Concrete034",
    ),
    "pastry": _profile(
        "Pastry cutting station",
        "paper",
        [223, 214, 188],
        [143, 92, 54],
        "rolling_pin cutter cooling_rack ingredient_jar cloth",
        "Paper004",
    ),
    "electronics": _profile(
        "Electronics assembly bench",
        "rubber",
        [101, 144, 138],
        [65, 81, 106],
        "probe_holder multimeter cable_coil screwdriver parts_tray",
        "Rubber004",
    ),
    "recording_studio": _profile(
        "Recording studio patch station",
        "wood",
        [116, 86, 64],
        [59, 67, 82],
        "headphones meter_rack cable_coil manual cloth",
        "Wood062",
    ),
    "printmaking": _profile(
        "Printmaking color bench",
        "paper",
        [217, 211, 191],
        [97, 116, 126],
        "squeegee ink_tin ruler ledger engraved_plate",
        "Paper001",
    ),
    "theatre": _profile(
        "Theatre lighting rehearsal",
        "felt",
        [90, 90, 93],
        [152, 113, 58],
        "light_stand meter_rack cable_coil tool_case fabric_swatches",
        "Fabric054",
    ),
    "optics_lab": _profile(
        "Classroom optics station",
        "metal",
        [151, 159, 160],
        [71, 84, 99],
        "protractor clamp tool_case cloth engraved_plate",
        "Metal007",
    ),
    "dye_lab": _profile(
        "Dye laboratory wet bench",
        "tile",
        [210, 218, 209],
        [94, 139, 149],
        "pipette_stand beaker bottle cloth ingredient_jar",
        "Marble012",
    ),
    "instrument_repair": _profile(
        "Instrument repair desk",
        "wood",
        [151, 115, 73],
        [162, 140, 88],
        "loupe clock_movement chart_clipboard parts_tray ledger",
        "Wood048",
    ),
    "bowling_lane": _profile(
        "Bowling practice lane",
        "wood",
        [181, 139, 82],
        [111, 61, 55],
        "ball_rack bowling_pin scoreboard towel bench",
        "Wood051",
    ),
    "air_hockey": _profile(
        "Air hockey game table",
        "laminate",
        [209, 217, 213],
        [53, 97, 130],
        "hockey_mallet scoreboard cloth sports_ball",
        "Plastic012A",
    ),
    "sports_equipment": _profile(
        "Sports equipment test floor",
        "rubber",
        [134, 139, 126],
        [139, 90, 68],
        "ball_rack sports_ball basket towel net_post",
        "Rubber004",
    ),
    "beach_sports": _profile(
        "Seaside sports court",
        "concrete",
        [193, 182, 155],
        [90, 125, 140],
        "net_post sports_ball towel bench basket",
        "Ground033",
    ),
}

PROP_KEYS = set(
    (
        "caliper parts_tray cloth bearing_cage cue_rack chalk scoreboard crate scale carton "
        "basket putter tool_case screwdriver spring manual books bookend receipt twine "
        "tile_stack sponge bucket glaze_jar wrapping_roll stamp mould scraper ingredient_jar "
        "gloves timber_stack sandbag light_stand cable_coil skimmer towel deck_chair bench "
        "bin bollard rope_coil shed pallet hand_truck shelving watering_can seed_packets "
        "trowel plant_pot tyre_stack framed_art archive_box scissors ruler thread_spool "
        "pliers foil_roll brush mortar_bowl rolling_pin cutter cooling_rack probe_holder "
        "multimeter headphones meter_rack squeegee ink_tin protractor clamp beaker bottle "
        "pipette_stand loupe clock_movement chart_clipboard engraved_plate punched_ticket "
        "fabric_swatches ledger ball_rack bowling_pin hockey_mallet sports_ball net_post "
        "burnisher punch"
    ).split()
)


def environment_spec(design: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    value = design.get("environment") or design.get("environment_id")
    if isinstance(value, dict):
        key = value.get("id") or value.get("key")
    else:
        key = value
    if key not in ENVIRONMENTS:
        raise ValueError(f"Unknown natural environment {key!r}; valid: {sorted(ENVIRONMENTS)}")
    spec = dict(ENVIRONMENTS[key])
    if isinstance(value, dict):
        spec.update({k: v for k, v in value.items() if k in {"surface_rgb", "accent_rgb", "props"}})
    if "surface_tone" in design:
        spec["surface_rgb"] = list(design["surface_tone"])
    props = design.get("props") or spec["props"]
    props = [p.get("id", p.get("key")) if isinstance(p, dict) else p for p in props]
    unknown = set(props) - PROP_KEYS
    if unknown:
        raise ValueError(f"Unknown natural props: {sorted(unknown)}")
    if not 3 <= len(props) <= 6:
        raise ValueError("Every natural environment requires three to six context props")
    spec["props"] = props
    return str(key), spec


def _linear(c):
    f = float(c) / 255.0
    return f / 12.92 if f <= 0.04045 else ((f + 0.055) / 1.055) ** 2.4


def _material(name, rgb, roughness=0.55, metallic=0.0, kind=None):
    full = "natural2500_" + name
    old = bpy.data.materials.get(full)
    if old is not None:
        return old
    mat = bpy.data.materials.new(full)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    rgba = tuple(_linear(c) for c in rgb) + (1.0,)
    mat.diffuse_color = rgba
    bs.inputs["Base Color"].default_value = rgba
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metallic
    if kind:
        ns, links = mat.node_tree.nodes, mat.node_tree.links
        coord = ns.new("ShaderNodeTexCoord")
        mapping = ns.new("ShaderNodeVectorMath")
        mapping.operation = "MULTIPLY"
        mapping.inputs[1].default_value = (1.2, 34, 3) if kind == "wood" else (1, 1, 1)
        links.new(coord.outputs["Object"], mapping.inputs[0])
        tex = ns.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = {
            "wood": 2.7,
            "felt": 110,
            "grass": 95,
            "paper": 85,
            "water": 1.4,
            "metal": 140,
        }.get(kind, 38)
        tex.inputs["Detail"].default_value = 2
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        ramp = ns.new("ShaderNodeValToRGB")
        for e, gain in zip(ramp.color_ramp.elements, (0.78, 1.10)):
            e.color = tuple(min(1, c * gain) for c in rgba[:3]) + (1,)
        links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
        bump = ns.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.13 if kind != "water" else 0.035
        bump.inputs["Distance"].default_value = 0.003
        links.new(tex.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return mat


class _Kit:
    def __init__(self, parent, accent):
        self.parent = parent
        self.count = 0
        self.m = {
            "metal": _material("brushed_steel", (153, 165, 169), 0.32, 0.78),
            "dark": _material("rubber", (37, 42, 44), 0.74, kind="rubber"),
            "wood": _material("endgrain_wood", (153, 111, 65), 0.54, kind="wood"),
            "paper": _material("cream_paper", (225, 215, 188), 0.78, kind="paper"),
            "cloth": _material("linen", (167, 173, 151), 0.91, kind="felt"),
            "accent": _material("accent_" + "_".join(map(str, accent)), accent, 0.45),
            "white": _material("porcelain", (224, 226, 215), 0.23),
            "green": _material("leaf", (65, 99, 51), 0.75),
            "soil": _material("soil", (72, 52, 36), 0.97, kind="soil"),
            "brass": _material("brass", (163, 125, 64), 0.3, 0.73),
            "glass": _material("dark_glass", (68, 89, 94), 0.13, 0.2),
            "clay": _material("terracotta", (155, 92, 60), 0.84, kind="stone"),
        }

    def mesh(self, name, verts, faces, material):
        self.count += 1
        mesh = bpy.data.meshes.new("nat_" + name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new("nat_" + name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.parent
        mesh.materials.append(self.m.get(material, material))
        obj.pass_index = 0
        # Dressing never contributes a shadow over the protected task domain.
        if hasattr(obj, "visible_shadow"):
            obj.visible_shadow = False
        return obj

    def box(self, name, at, size, mat="accent", bevel=0.025, rot=0):
        x, y, z = [s / 2 for s in size]
        ob = self.mesh(
            name,
            [
                (-x, -y, -z),
                (x, -y, -z),
                (x, y, -z),
                (-x, y, -z),
                (-x, -y, z),
                (x, -y, z),
                (x, y, z),
                (-x, y, z),
            ],
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
            mat,
        )
        ob.location = at
        ob.rotation_euler.z = rot
        if bevel:
            m = ob.modifiers.new("Manufactured rounded edges", "BEVEL")
            m.width = min(bevel, min(size) * 0.22)
            m.segments = 2
        return ob

    def cyl(self, name, at, radius, depth, mat="metal", axis=(0, 0, 1), vertices=24, top=None):
        top = radius if top is None else top
        v = [
            (r * math.cos(t * math.tau / vertices), r * math.sin(t * math.tau / vertices), z)
            for r, z in [(radius, -depth / 2), (top, depth / 2)]
            for t in range(vertices)
        ]
        f = [tuple(reversed(range(vertices))), tuple(range(vertices, 2 * vertices))]
        f += [
            (j, (j + 1) % vertices, (j + 1) % vertices + vertices, j + vertices)
            for j in range(vertices)
        ]
        ob = self.mesh(name, v, f, mat)
        ob.location = at
        ob.rotation_euler = Vector(axis).to_track_quat("Z", "Y").to_euler()
        for p in ob.data.polygons[2:]:
            p.use_smooth = True
        return ob

    def ring(self, name, at, radius, minor, mat="metal", axis=(0, 0, 1)):
        count, cross = 32, 8
        v = [
            (
                (radius + minor * math.cos(j * math.tau / cross)) * math.cos(i * math.tau / count),
                (radius + minor * math.cos(j * math.tau / cross)) * math.sin(i * math.tau / count),
                minor * math.sin(j * math.tau / cross),
            )
            for i in range(count)
            for j in range(cross)
        ]
        f = [
            (
                i * cross + j,
                ((i + 1) % count) * cross + j,
                ((i + 1) % count) * cross + (j + 1) % cross,
                i * cross + (j + 1) % cross,
            )
            for i in range(count)
            for j in range(cross)
        ]
        ob = self.mesh(name, v, f, mat)
        ob.location = at
        ob.rotation_euler = Vector(axis).to_track_quat("Z", "Y").to_euler()
        for p in ob.data.polygons:
            p.use_smooth = True
        return ob

    def ball(self, name, at, radius, mat="accent", scale=(1, 1, 1)):
        rings, sectors = 10, 16
        v = [
            (
                radius
                * math.sin(i * math.pi / rings)
                * math.cos(j * math.tau / sectors)
                * scale[0],
                radius
                * math.sin(i * math.pi / rings)
                * math.sin(j * math.tau / sectors)
                * scale[1],
                radius * math.cos(i * math.pi / rings) * scale[2],
            )
            for i in range(rings + 1)
            for j in range(sectors)
        ]
        f = [
            (
                i * sectors + j,
                i * sectors + (j + 1) % sectors,
                (i + 1) * sectors + (j + 1) % sectors,
                (i + 1) * sectors + j,
            )
            for i in range(rings)
            for j in range(sectors)
        ]
        ob = self.mesh(name, v, f, mat)
        ob.location = at
        for p in ob.data.polygons:
            p.use_smooth = True
        return ob

    def rod(self, name, a, b, radius=0.025, mat="metal"):
        a, b = Vector(a), Vector(b)
        return self.cyl(name, (a + b) / 2, radius, (b - a).length, mat, axis=b - a)

    def bowl(self, name, at, radius=0.35, height=0.4, mat="white"):
        x, y, z = at
        n = 32
        # Open vessel, with outside, lip, inside and visible solid bottom.
        loops = [
            (radius * 0.76, 0),
            (radius, height),
            (radius - 0.035, height),
            (radius * 0.76 - 0.035, 0.055),
        ]
        v = [
            (x + r * math.cos(j * math.tau / n), y + r * math.sin(j * math.tau / n), z + h)
            for r, h in loops
            for j in range(n)
        ]
        f = [
            (q * n + j, q * n + (j + 1) % n, (q + 1) * n + (j + 1) % n, (q + 1) * n + j)
            for q in range(3)
            for j in range(n)
        ]
        f += [tuple(reversed(range(n))), tuple(range(3 * n, 4 * n))]
        return self.mesh(name, v, f, mat)

    def line(self, name, points, radius=0.015, mat="dark"):
        for i, (a, b) in enumerate(zip(points, points[1:])):
            self.rod(f"{name}_{i}", a, b, radius, mat)


def _paper(k, name="paper", width=1.0, height=0.75, z=0.02, ruled=False):
    k.box(name, (0, 0, z), (width, height, 0.028), "paper", 0.005)
    if ruled:
        for i in range(5):
            k.box(
                name + "_printed_rule",
                (0, -height * 0.33 + i * height * 0.145, z + 0.016),
                (width * 0.73, 0.009, 0.002),
                "accent",
                0,
            )


def _tray(k, name="tray", w=1.05, h=0.75, material="metal"):
    k.box(name + "_bottom", (0, 0, 0.035), (w, h, 0.07), material)
    for x in (-w / 2, w / 2):
        k.box(name + "_side", (x, 0, 0.13), (0.045, h, 0.2), material)
    for y in (-h / 2, h / 2):
        k.box(name + "_end", (0, y, 0.13), (w, 0.045, 0.2), material)


def _bottle(k, name="bottle", at=(0, 0, 0), mat="white", capped=True):
    x, y, z = at
    k.cyl(name + "_body", (x, y, z + 0.3), 0.22, 0.56, mat, top=0.205)
    k.cyl(name + "_shoulder", (x, y, z + 0.62), 0.205, 0.12, mat, top=0.095)
    k.cyl(name + "_neck", (x, y, z + 0.72), 0.095, 0.1, mat)
    if capped:
        k.cyl(name + "_cap", (x, y, z + 0.79), 0.112, 0.09, "accent")
        for i in range(12):
            t = i * math.tau / 12
            k.rod(
                name + "_cap_grip",
                (x + 0.11 * math.cos(t), y + 0.11 * math.sin(t), z + 0.76),
                (x + 0.11 * math.cos(t), y + 0.11 * math.sin(t), z + 0.82),
                0.005,
                "dark",
            )
    k.box(name + "_paper_label", (x, y - 0.222, z + 0.35), (0.29, 0.008, 0.22), "paper", 0.006)


def _book(k, at=(0, 0, 0), angle=0, material="accent"):
    x, y, z = at
    k.box("bound_pages", (x, y, z + 0.09), (0.72, 0.51, 0.14), "paper", 0.006, angle)
    for h in (0.013, 0.17):
        k.box("book_cover", (x, y, z + h), (0.78, 0.57, 0.025), material, 0.01, angle)
    k.box("book_spine", (x - 0.375, y, z + 0.09), (0.03, 0.55, 0.17), material, 0.01, angle)


def _tool(k, key):
    if key in {"screwdriver", "burnisher", "punch", "brush", "trowel"}:
        k.cyl(
            key + "_handle",
            (0, -0.3, 0.09),
            0.09,
            0.55,
            "wood" if key in {"brush", "trowel", "burnisher"} else "accent",
            axis=(0, 1, 0),
        )
        k.cyl(key + "_ferrule", (0, 0.005, 0.09), 0.095, 0.09, "metal", axis=(0, 1, 0))
        k.rod(key + "_shaft", (0, 0.04, 0.09), (0, 0.44, 0.09), 0.025, "metal")
        if key == "brush":
            k.box("brush_ferrule", (0, 0.38, 0.09), (0.27, 0.19, 0.09), "metal", 0.015)
            for x in np.linspace(-0.115, 0.115, 12):
                k.rod("brush_bristles", (x, 0.45, 0.07), (x, 0.74, 0.06), 0.012, "wood")
        elif key == "trowel":
            k.ball("trowel_scoop", (0, 0.53, 0.09), 0.2, "metal", (0.85, 1.5, 0.14))
        else:
            k.box(key + "_tip", (0, 0.46, 0.09), (0.08, 0.14, 0.025), "metal", 0.003)
    elif key in {"scissors", "pliers"}:
        for side in (-1, 1):
            k.ring(
                key + "_finger_loop",
                (side * 0.16, -0.32, 0.055),
                0.15,
                0.035,
                "accent",
                axis=(0, 0, 1),
            )
            k.rod(
                key + "_hinged_blade",
                (side * 0.1, -0.2, 0.06),
                (-side * 0.2, 0.54, 0.06),
                0.035,
                "metal",
            )
        k.cyl("hinge_screw", (0, 0.04, 0.088), 0.065, 0.04, "brass")
    elif key == "caliper":
        k.box("caliper_scale", (0, 0, 0.055), (0.12, 1.15, 0.065), "metal", 0.004)
        for y in (-0.35, 0.28):
            k.box("caliper_jaw", (0.12, y, 0.09), (0.34, 0.10, 0.10), "metal", 0.008)
            k.box("caliper_tooth", (0.26, y + 0.05, 0.07), (0.06, 0.18, 0.08), "metal", 0.004)
        k.box("caliper_slider", (0, 0.23, 0.13), (0.22, 0.23, 0.11), "accent")
        for i in range(14):
            k.box(
                "caliper_tick", (0.035, -0.48 + i * 0.07, 0.091), (0.048, 0.008, 0.002), "dark", 0
            )
    elif key in {"ruler", "protractor"}:
        if key == "ruler":
            k.box("steel_rule", (0, 0, 0.023), (0.22, 1.25, 0.034), "metal", 0.004)
            for i in range(20):
                k.box(
                    "rule_tick",
                    (-0.045, -0.58 + i * 0.06, 0.042),
                    (0.105 if i % 5 == 0 else 0.055, 0.009, 0.003),
                    "dark",
                    0,
                )
        else:
            k.ring("angle_scale_rim", (0, 0, 0.024), 0.42, 0.022, "brass")
            k.rod("protractor_baseline", (-0.45, 0, 0.025), (0.45, 0, 0.025), 0.021, "metal")
            for i in range(13):
                t = i * math.pi / 12
                k.rod(
                    "angle_tick",
                    (0.36 * math.cos(t), 0.36 * math.sin(t), 0.03),
                    (0.41 * math.cos(t), 0.41 * math.sin(t), 0.03),
                    0.006,
                    "dark",
                )
    elif key in {"scraper", "squeegee"}:
        k.box(
            "scraper_blade",
            (0, 0.18, 0.045),
            (0.83, 0.36, 0.045),
            "metal" if key == "scraper" else "dark",
            0.008,
        )
        k.cyl("scraper_grip", (0, -0.04, 0.1), 0.08, 0.83, "wood", axis=(1, 0, 0))
    elif key == "rolling_pin":
        k.cyl("rolling_pin_barrel", (0, 0, 0.15), 0.15, 0.82, "wood", axis=(0, 1, 0))
        for y in (-0.53, 0.53):
            k.cyl("rolling_pin_handle", (0, y, 0.15), 0.065, 0.22, "wood", axis=(0, 1, 0))
    else:
        raise ValueError(key)


def _prop(k: _Kit, key: str):
    """A strict semantic registry; each entry is built from recognizable parts."""
    if key not in PROP_KEYS:
        raise ValueError(f"Unknown prop {key!r}")
    if key in {
        "screwdriver",
        "burnisher",
        "punch",
        "brush",
        "trowel",
        "scissors",
        "pliers",
        "caliper",
        "ruler",
        "protractor",
        "scraper",
        "squeegee",
        "rolling_pin",
    }:
        _tool(k, key)
    elif key in {
        "manual",
        "ledger",
        "punched_ticket",
        "chart_clipboard",
        "seed_packets",
        "receipt",
        "fabric_swatches",
    }:
        if key == "fabric_swatches":
            for i in range(3):
                k.box(
                    "fabric_swatch",
                    (i * 0.11, i * 0.1, 0.025 + i * 0.022),
                    (0.72, 0.57, 0.028),
                    "cloth" if i % 2 else "accent",
                    0.01,
                    rot=0.05 * i,
                )
            k.ring("swatch_binding_ring", (-0.24, 0.3, 0.13), 0.08, 0.018, "metal", axis=(1, 0, 0))
        elif key == "seed_packets":
            for i in range(3):
                x = (i - 1) * 0.24
                k.box(
                    "seed_envelope",
                    (x, 0, 0.015 + i * 0.025),
                    (0.35, 0.64, 0.025),
                    "paper",
                    0.003,
                    rot=0.08 * i,
                )
                k.box(
                    "seed_packet_fold",
                    (x, 0.25, 0.035 + i * 0.025),
                    (0.31, 0.12, 0.009),
                    "accent",
                    0.004,
                )
                k.ball(
                    "botanical_print", (x, 0.02, 0.033 + i * 0.025), 0.09, "green", (1, 1, 0.015)
                )
        elif key == "chart_clipboard":
            k.box("clipboard_back", (0, 0, 0.03), (0.86, 1.07, 0.055), "wood", 0.03)
            _paper(k, "chart_sheet", 0.73, 0.91, 0.065, True)
            k.box("clipboard_clip", (0, 0.45, 0.11), (0.30, 0.13, 0.05), "metal", 0.015)
            k.line(
                "blank_chart_axes",
                [(-0.22, -0.25, 0.088), (-0.22, 0.28, 0.088), (0.25, 0.28, 0.088)],
                0.006,
                "dark",
            )
        elif key == "punched_ticket":
            _paper(k, "ticket", 0.47, 1.12, 0.022, True)
            for i in range(5):
                k.cyl(
                    "ticket_perforation",
                    (-0.18, -0.44 + i * 0.2, 0.039),
                    0.014,
                    0.004,
                    "dark",
                    vertices=12,
                )
        elif key == "receipt":
            _paper(k, "receipt", 0.37, 1.05, 0.015, True)
            k.cyl("receipt_roll", (0, 0.49, 0.15), 0.14, 0.38, "paper", axis=(1, 0, 0))
            k.cyl("receipt_core", (0.196, 0.49, 0.15), 0.054, 0.015, "dark", axis=(1, 0, 0))
        else:
            _book(k, material="accent")
            if key == "ledger":
                for x in (-0.23, 0.23):
                    for i in range(4):
                        k.box(
                            "ledger_rule",
                            (x, -0.18 + i * 0.1, 0.188),
                            (0.27, 0.008, 0.003),
                            "brass",
                            0,
                        )
    elif key == "books":
        for i in range(3):
            _book(k, (i * 0.025, 0, i * 0.2), material="accent" if i % 2 else "wood")
    elif key == "bookend":
        k.box("bookend_base", (0, 0, 0.035), (0.75, 0.57, 0.06), "brass")
        k.box("bookend_upright", (0, 0.23, 0.35), (0.75, 0.07, 0.66), "brass")
        for x in (-0.25, 0.25):
            k.rod("bookend_brace", (x, -0.18, 0.07), (x, 0.20, 0.53), 0.024, "brass")
    elif key in {"parts_tray", "mould", "cooling_rack", "bearing_cage"}:
        if key == "parts_tray":
            _tray(k)
            for i in range(3):
                k.ring("spare_washer", (-0.32 + i * 0.28, 0, 0.09), 0.077, 0.025, "metal")
            k.rod("spare_fastener", (-0.2, -0.22, 0.11), (0.18, -0.22, 0.11), 0.025, "brass")
        elif key == "mould":
            _tray(k, "confectionery_mould", 1.05, 0.8, "accent")
            for x in (-0.3, 0, 0.3):
                for y in (-0.19, 0.19):
                    k.bowl("mould_cavity", (x, y, 0.074), 0.115, 0.055, "dark")
        elif key == "cooling_rack":
            for x in (-0.48, 0.48):
                k.rod("rack_side", (x, -0.37, 0.1), (x, 0.37, 0.1), 0.027, "metal")
            for y in np.linspace(-0.36, 0.36, 11):
                k.rod("rack_crossbar", (-0.48, y, 0.1), (0.48, y, 0.1), 0.014, "metal")
            for x in (-0.38, 0.38):
                for y in (-0.26, 0.26):
                    k.rod("rack_foot", (x, y, 0), (x, y, 0.1), 0.02, "metal")
        else:
            k.ring("bearing_outer_ring", (0, 0, 0.07), 0.38, 0.046, "metal")
            k.ring("bearing_inner_ring", (0, 0, 0.07), 0.24, 0.038, "metal")
            for i in range(9):
                t = i * math.tau / 9
                k.ball(
                    "bearing_ball", (0.31 * math.cos(t), 0.31 * math.sin(t), 0.07), 0.047, "metal"
                )
    elif key in {"cloth", "towel", "sponge", "gloves", "sandbag"}:
        if key in {"cloth", "towel"}:
            for i in range(3):
                k.box(
                    "folded_linen_layer",
                    (i * 0.014, 0, 0.023 + i * 0.035),
                    (0.86, 0.53, 0.034),
                    "cloth",
                    0.02,
                )
            for x in (-0.36, 0.36):
                k.box("linen_stitched_hem", (x, 0, 0.11), (0.013, 0.47, 0.005), "paper", 0.002)
            if key == "towel":
                for i in range(12):
                    k.rod(
                        "towel_fringe",
                        (-0.37 + i * 0.064, -0.27, 0.09),
                        (-0.37 + i * 0.064, -0.32, 0.085),
                        0.006,
                        "paper",
                    )
        elif key == "sponge":
            k.box("sponge_cellulose", (0, 0, 0.085), (0.7, 0.43, 0.16), "paper", 0.04)
            k.box("sponge_scourer", (0, 0, 0.176), (0.68, 0.41, 0.035), "green", 0.009)
        elif key == "sandbag":
            k.ball("sandbag_pouch", (0, 0, 0.18), 0.39, "cloth", (1.3, 0.7, 0.45))
            k.box("sandbag_sewn_edge", (0, 0, 0.035), (0.98, 0.58, 0.055), "dark", 0.023)
            k.ring("sandbag_carry_handle", (0, 0.34, 0.14), 0.14, 0.025, "dark", axis=(1, 0, 0))
        else:
            for sign in (-1, 1):
                x = sign * 0.23
                k.box("work_glove_palm", (x, -0.04, 0.065), (0.31, 0.37, 0.11), "cloth", 0.03)
                k.box("glove_cuff", (x, -0.28, 0.046), (0.30, 0.15, 0.07), "accent", 0.01)
                for i in range(4):
                    k.cyl(
                        "glove_finger",
                        (x - 0.11 + i * 0.074, 0.26, 0.06),
                        0.034,
                        0.28 - 0.026 * abs(i - 1),
                        "cloth",
                        axis=(0, 1, 0),
                        vertices=12,
                    )
                k.cyl(
                    "glove_thumb",
                    (x + sign * 0.17, 0.02, 0.063),
                    0.04,
                    0.21,
                    "cloth",
                    axis=(sign * 0.6, 1, 0),
                    vertices=12,
                )
    elif key in {
        "ingredient_jar",
        "glaze_jar",
        "ink_tin",
        "bottle",
        "beaker",
        "mortar_bowl",
        "bucket",
    }:
        if key == "bottle":
            _bottle(k)
        elif key == "beaker":
            k.bowl("laboratory_beaker", (0, 0, 0), 0.3, 0.64, "white")
            k.ring("beaker_lip", (0, 0, 0.64), 0.3, 0.015, "metal")
            for i in range(4):
                k.box(
                    "graduation", (0.19, -0.23, 0.16 + i * 0.10), (0.09, 0.008, 0.008), "accent", 0
                )
            k.cyl("beaker_contents", (0, 0, 0.17), 0.265, 0.22, "accent")
        elif key == "mortar_bowl":
            k.bowl("mortar_bowl", (0, 0, 0), 0.42, 0.27, "stone" if "stone" in k.m else "white")
            k.rod("pestle", (-0.15, -0.06, 0.21), (0.37, 0.19, 0.49), 0.07, "wood")
        elif key == "bucket":
            k.bowl("bucket_body", (0, 0, 0), 0.37, 0.59, "accent")
            k.ring("bucket_rolled_lip", (0, 0, 0.59), 0.37, 0.022, "metal")
            k.ring("bucket_wire_handle", (0, 0, 0.55), 0.37, 0.018, "metal", axis=(0, 1, 0))
        else:
            mat = "glass" if key == "ingredient_jar" else "white" if key == "glaze_jar" else "metal"
            k.cyl(key + "_body", (0, 0, 0.29), 0.29, 0.55, mat)
            k.cyl(key + "_lid", (0, 0, 0.59), 0.30, 0.065, "accent")
            k.ring(key + "_lid_rim", (0, 0, 0.62), 0.281, 0.012, "metal")
            k.box(key + "_label", (0, -0.292, 0.30), (0.33, 0.008, 0.24), "paper", 0.007)
    elif key in {
        "twine",
        "thread_spool",
        "foil_roll",
        "wrapping_roll",
        "cable_coil",
        "rope_coil",
        "spring",
    }:
        if key in {"cable_coil", "rope_coil", "spring"}:
            if key == "spring":
                pts = [
                    (0.14 * math.cos(i * 0.32), -0.42 + i * 0.007, 0.18 + 0.14 * math.sin(i * 0.32))
                    for i in range(120)
                ]
                k.line("coil_spring", pts, 0.021, "metal")
            else:
                mat = "dark" if key == "cable_coil" else "wood"
                for i in range(4):
                    k.ring(key + "_turn", (0, 0, 0.03 + i * 0.048), 0.33, 0.023, mat)
                k.line(
                    "coil_loose_end",
                    [(0.33, 0, 0.04), (0.49, 0.06, 0.03), (0.55, 0.26, 0.03)],
                    0.02,
                    mat,
                )
                if key == "cable_coil":
                    k.box("cable_plug", (0.55, 0.29, 0.05), (0.08, 0.14, 0.07), "dark", 0.014)
        else:
            tall = key in {"thread_spool", "twine"}
            axis = (0, 0, 1) if tall else (1, 0, 0)
            at = (0, 0, 0.29 if tall else 0.17)
            height = 0.52 if tall else 0.96
            material = {
                "thread_spool": "accent",
                "twine": "wood",
                "foil_roll": "metal",
                "wrapping_roll": "paper",
            }[key]
            k.cyl(key + "_winding", at, 0.19 if tall else 0.14, height, material, axis=axis)
            if tall:
                for z in (0.025, 0.56):
                    k.cyl("spool_flange", (0, 0, z), 0.25, 0.04, "wood")
                for z in np.linspace(0.08, 0.49, 8):
                    k.ring("thread_winding", (0, 0, z), 0.191, 0.008, material)
            else:
                for x in (-0.49, 0.49):
                    k.cyl("roll_hollow_core", (x, 0, 0.17), 0.062, 0.01, "dark", axis=(1, 0, 0))
                k.box("unrolled_sheet", (0, -0.23, 0.02), (0.9, 0.44, 0.024), material, 0.005)
    elif key in {"stamp", "scale", "multimeter", "meter_rack", "scoreboard"}:
        if key == "stamp":
            k.box("stamp_rubber", (0, 0, 0.045), (0.64, 0.35, 0.065), "dark")
            k.box("stamp_wood_base", (0, 0, 0.11), (0.68, 0.39, 0.07), "wood")
            k.cyl("stamp_handle", (0, 0, 0.28), 0.095, 0.28, "wood")
            k.ball("stamp_grip", (0, 0, 0.43), 0.15, "wood", (1, 1, 0.65))
        elif key == "scale":
            k.box("scale_base", (0, 0, 0.12), (0.88, 0.71, 0.22), "accent", 0.07)
            k.box("weighing_platform", (0, 0.1, 0.26), (0.77, 0.45, 0.08), "metal", 0.035)
            k.box("scale_display", (0, -0.22, 0.236), (0.29, 0.13, 0.012), "glass", 0.007)
            for x in (-0.27, 0.27):
                k.cyl("scale_button", (x, -0.23, 0.242), 0.037, 0.018, "dark")
        else:
            k.box(key + "_housing", (0, 0, 0.10), (0.80, 0.61, 0.19), "accent", 0.035)
            if key in {"multimeter", "scoreboard"}:
                k.box(key + "_readout", (0, 0.1, 0.204), (0.58, 0.22, 0.015), "glass", 0.012)
                if key == "multimeter":
                    k.cyl("selector_knob", (0, -0.16, 0.24), 0.12, 0.09, "dark")
                    k.box("knob_pointer", (0, -0.19, 0.289), (0.025, 0.12, 0.012), "paper", 0.002)
                else:
                    for x in (-0.17, 0.17):
                        for y in (0.05, 0.10, 0.15):
                            k.box(
                                "inactive_score_segments",
                                (x, y, 0.216),
                                (0.12, 0.012, 0.002),
                                "paper",
                                0,
                            )
            else:
                for x in (-0.23, 0, 0.23):
                    k.box(
                        "rack_meter_window", (x, 0.11, 0.203), (0.17, 0.21, 0.014), "paper", 0.008
                    )
                    k.rod(
                        "resting_meter_needle",
                        (x, -0.01, 0.215),
                        (x + 0.025, 0.16, 0.215),
                        0.005,
                        "dark",
                    )
                    k.cyl("rack_control", (x, -0.17, 0.23), 0.045, 0.065, "dark")
    elif key in {"tool_case", "carton", "archive_box"}:
        material = "accent" if key == "tool_case" else "paper"
        k.box(key + "_body", (0, 0, 0.23), (1.0, 0.67, 0.43), material, 0.035)
        k.box(key + "_lid", (0, 0, 0.47), (1.035, 0.69, 0.065), material, 0.025)
        if key == "tool_case":
            for x in (-0.30, 0.30):
                k.box("case_latch", (x, -0.354, 0.40), (0.13, 0.04, 0.12), "metal", 0.012)
            k.line(
                "case_handle",
                [
                    (-0.18, -0.39, 0.28),
                    (-0.18, -0.51, 0.28),
                    (0.18, -0.51, 0.28),
                    (0.18, -0.39, 0.28),
                ],
                0.033,
                "dark",
            )
        elif key == "carton":
            k.box("carton_tape", (0, 0, 0.506), (0.13, 0.68, 0.008), "wood", 0.002)
            k.box("shipping_label", (0.25, -0.07, 0.507), (0.26, 0.29, 0.008), "white", 0.003)
        else:
            k.box("archive_label_holder", (0, -0.344, 0.26), (0.43, 0.018, 0.18), "metal", 0.01)
            k.box("archive_label", (0, -0.355, 0.26), (0.36, 0.006, 0.12), "paper", 0.002)
    elif key in {"crate", "basket", "pallet", "timber_stack", "tile_stack"}:
        if key == "tile_stack":
            for i in range(5):
                k.box(
                    "tile_clay_core",
                    (i * 0.018, 0, 0.045 + i * 0.072),
                    (0.76, 0.63, 0.069),
                    "clay",
                    0.015,
                )
                k.box(
                    "tile_glazed_face",
                    (i * 0.018, 0, 0.081 + i * 0.072),
                    (0.74, 0.61, 0.01),
                    "white" if i % 2 else "accent",
                    0.01,
                )
        elif key == "timber_stack":
            for i in range(3):
                for j in range(2):
                    k.box(
                        "stacked_lumber",
                        ((j - 0.5) * 0.31, 0, 0.085 + i * 0.17),
                        (0.28, 1.0, 0.15),
                        "wood",
                        0.012,
                    )
        else:
            mat = "metal" if key == "basket" else "wood"
            for x in np.linspace(-0.48, 0.48, 5):
                k.box("slatted_base", (x, 0, 0.055), (0.14, 0.74, 0.10), mat, 0.008)
            if key == "pallet":
                for y in (-0.28, 0.28):
                    k.box("pallet_runner", (0, y, 0.14), (1.04, 0.13, 0.12), "wood", 0.01)
            else:
                for z in (0.18, 0.38, 0.58):
                    for x in (-0.52, 0.52):
                        k.box("basket_side_slat", (x, 0, z), (0.035, 0.76, 0.095), mat, 0.006)
                    for y in (-0.40, 0.40):
                        k.box("basket_end_slat", (0, y, z), (1.04, 0.035, 0.095), mat, 0.006)
                for x in (-0.5, 0.5):
                    for y in (-0.38, 0.38):
                        k.box("basket_corner_post", (x, y, 0.33), (0.065, 0.065, 0.62), mat, 0.008)
    elif key in {"plant_pot", "watering_can"}:
        if key == "plant_pot":
            k.bowl("terracotta_pot", (0, 0, 0), 0.3, 0.37, "clay")
            k.cyl("potting_soil", (0, 0, 0.31), 0.263, 0.04, "soil")
            for i in range(7):
                t = i * math.tau / 7
                a = (0, 0, 0.32)
                b = (0.34 * math.cos(t), 0.34 * math.sin(t), 0.54 + 0.09 * (i % 3))
                k.rod("leaf_stem", a, b, 0.018, "green")
                leaf = k.ball("plant_leaf", b, 0.16, "green", (0.6, 1.6, 0.15))
                leaf.rotation_euler = (0.35 * math.cos(t), 0.35 * math.sin(t), -t)
        else:
            k.bowl("watering_can_body", (0, 0, 0), 0.32, 0.55, "accent")
            k.rod("watering_spout", (0.22, 0, 0.13), (0.73, 0, 0.60), 0.045, "metal")
            k.cyl("watering_rose", (0.76, 0, 0.63), 0.12, 0.09, "metal", axis=(1, 0, 1))
            k.ring("watering_handle", (-0.26, 0, 0.38), 0.26, 0.035, "accent", axis=(0, 1, 0))
    elif key in {"bench", "deck_chair", "shelving", "shed", "framed_art"}:
        if key == "framed_art":
            k.box("art_backing", (0, 0, 0.028), (0.84, 1.04, 0.035), "paper", 0.004)
            for x in (-0.46, 0.46):
                k.box("art_frame_stile", (x, 0, 0.068), (0.10, 1.15, 0.10), "wood", 0.014)
            for y in (-0.52, 0.52):
                k.box("art_frame_rail", (0, y, 0.068), (0.84, 0.10, 0.10), "wood", 0.014)
            k.box("mat_window", (0, 0, 0.054), (0.60, 0.78, 0.014), "cloth", 0.01)
            k.ball("archival_art_motif", (0.035, 0, 0.066), 0.19, "accent", (1, 1.2, 0.006))
        elif key == "shed":
            k.box("shed_wall", (0, 0, 0.42), (0.94, 0.7, 0.8), "wood", 0.012)
            for x in np.linspace(-0.40, 0.4, 7):
                k.box("shed_board_join", (x, -0.36, 0.43), (0.012, 0.008, 0.76), "dark", 0)
            k.box("shed_door", (-0.16, -0.374, 0.34), (0.38, 0.028, 0.61), "accent", 0.008)
            k.cyl("shed_knob", (-0.04, -0.40, 0.35), 0.024, 0.035, "brass", axis=(0, 1, 0))
            roof = k.box("shed_sloping_roof", (0, 0, 0.86), (1.10, 0.83, 0.09), "dark", 0.01)
            roof.rotation_euler.x = 0.12
        elif key == "shelving":
            for x in (-0.5, 0.5):
                for y in (-0.26, 0.26):
                    k.box("shelf_upright", (x, y, 0.6), (0.045, 0.045, 1.2), "metal", 0.005)
            for z in (0.10, 0.56, 1.06):
                k.box("shelf_deck", (0, 0, z), (1.08, 0.62, 0.055), "wood", 0.012)
            k.box("shelf_storage_box", (0, 0, 0.77), (0.56, 0.45, 0.35), "paper", 0.012)
        else:
            for x in (-0.4, 0.4):
                for y in (-0.21, 0.21):
                    k.rod("bench_leg", (x, y, 0), (x, y, 0.45), 0.032, "metal")
            for y in (-0.21, -0.07, 0.07, 0.21):
                k.box(
                    "bench_seat_slat",
                    (0, y, 0.45),
                    (1.08, 0.11, 0.06),
                    "wood" if key == "bench" else "cloth",
                    0.012,
                )
            for z in (0.64, 0.80):
                k.box(
                    "bench_back_slat",
                    (0, 0.28, z),
                    (1.08, 0.07, 0.12),
                    "wood" if key == "bench" else "cloth",
                    0.012,
                )
            for x in (-0.43, 0.43):
                k.rod("bench_back_frame", (x, 0.23, 0.4), (x, 0.29, 0.91), 0.028, "metal")
    elif key in {"bollard", "bin", "tyre_stack", "net_post"}:
        if key == "bollard":
            k.cyl("bollard_foot", (0, 0, 0.04), 0.25, 0.08, "metal")
            k.cyl("bollard_body", (0, 0, 0.38), 0.13, 0.64, "dark")
            k.cyl("bollard_reflector", (0, 0, 0.60), 0.133, 0.075, "paper")
            k.ball("bollard_cap", (0, 0, 0.71), 0.133, "dark", (1, 1, 0.30))
        elif key == "bin":
            k.bowl("litter_bin", (0, 0, 0), 0.33, 0.72, "accent")
            k.ring("bin_top_rim", (0, 0, 0.72), 0.34, 0.035, "metal")
            for i in range(12):
                t = i * math.tau / 12
                k.rod(
                    "bin_vertical_rib",
                    (0.32 * math.cos(t), 0.32 * math.sin(t), 0.08),
                    (0.32 * math.cos(t), 0.32 * math.sin(t), 0.66),
                    0.012,
                    "dark",
                )
        elif key == "tyre_stack":
            for i in range(3):
                k.ring("rubber_tyre", (0, 0, 0.13 + i * 0.22), 0.30, 0.115, "dark")
                k.ring("tyre_sidewall", (0, 0, 0.20 + i * 0.22), 0.30, 0.035, "dark")
        else:
            for x in (-0.42, 0.42):
                k.cyl("net_post", (x, 0, 0.47), 0.035, 0.94, "metal")
                k.cyl("post_base", (x, 0, 0.025), 0.15, 0.05, "dark")
            for z in np.linspace(0.24, 0.86, 6):
                k.rod("net_horizontal", (-0.42, 0, z), (0.42, 0, z), 0.007, "cloth")
            for x in np.linspace(-0.4, 0.4, 9):
                k.rod("net_vertical", (x, 0, 0.24), (x, 0, 0.86), 0.007, "cloth")
    elif key in {"cue_rack", "putter", "skimmer", "light_stand", "hand_truck"}:
        if key == "cue_rack":
            for y in (-0.48, 0.48):
                k.box("cue_rack_holder", (0, y, 0.07), (0.91, 0.12, 0.11), "wood", 0.018)
            for x in np.linspace(-0.34, 0.34, 5):
                k.cyl("billiards_cue", (x, 0, 0.16), 0.019, 1.2, "wood", axis=(0, 1, 0), top=0.032)
                k.cyl("cue_tip", (x, 0.615, 0.16), 0.019, 0.035, "white", axis=(0, 1, 0))
        elif key == "putter":
            k.rod("putter_shaft", (0, -0.55, 0.09), (0, 0.43, 0.09), 0.02, "metal")
            k.cyl("putter_grip", (0, -0.45, 0.09), 0.036, 0.3, "dark", axis=(0, 1, 0))
            k.box("putter_head", (0.10, 0.46, 0.05), (0.36, 0.12, 0.10), "metal", 0.025)
        elif key == "skimmer":
            k.rod("skimmer_pole", (0, -0.62, 0.07), (0, 0.28, 0.07), 0.022, "metal")
            k.ring("skimmer_hoop", (0, 0.53, 0.07), 0.24, 0.023, "accent")
            for x in np.linspace(-0.16, 0.16, 5):
                extent = math.sqrt(max(0, 0.21**2 - x * x))
                k.rod(
                    "skimmer_mesh",
                    (x, 0.53 - extent, 0.055),
                    (x, 0.53 + extent, 0.055),
                    0.005,
                    "cloth",
                )
        elif key == "light_stand":
            k.rod("light_stand_mast", (0, 0, 0.07), (0, 0, 1.03), 0.024, "metal")
            for t in (0, math.tau / 3, 2 * math.tau / 3):
                k.rod(
                    "tripod_leg",
                    (0, 0, 0.27),
                    (0.32 * math.cos(t), 0.32 * math.sin(t), 0.025),
                    0.022,
                    "dark",
                )
            k.box("lamp_housing", (0, 0, 1.07), (0.39, 0.26, 0.28), "dark", 0.035)
            k.cyl("lamp_lens", (0, -0.144, 1.07), 0.12, 0.02, "glass", axis=(0, 1, 0))
            for x in (-0.24, 0.24):
                k.box("lamp_barn_door", (x, -0.10, 1.07), (0.12, 0.025, 0.34), "metal", 0.008)
        else:
            k.box("hand_truck_toe", (0, -0.1, 0.075), (0.67, 0.45, 0.10), "metal", 0.017)
            for x in (-0.25, 0.25):
                k.rod("handtruck_upright", (x, 0.13, 0.05), (x, 0.13, 1.00), 0.025, "accent")
                k.cyl("handtruck_wheel", (x, 0.12, 0.13), 0.135, 0.12, "dark", axis=(1, 0, 0))
            k.rod("handtruck_grip", (-0.25, 0.13, 1.00), (0.25, 0.13, 1.00), 0.035, "dark")
            for z in (0.34, 0.66):
                k.rod("handtruck_crossmember", (-0.25, 0.13, z), (0.25, 0.13, z), 0.019, "metal")
    elif key in {
        "cutter",
        "headphones",
        "loupe",
        "clamp",
        "engraved_plate",
        "clock_movement",
        "probe_holder",
        "pipette_stand",
    }:
        if key == "cutter":
            k.ring("pastry_cutter_wall", (0, 0, 0.10), 0.30, 0.065, "metal")
            k.ring("pastry_cutter_lip", (0, 0, 0.17), 0.30, 0.018, "metal")
        elif key == "headphones":
            k.ring("headphone_band", (0, 0, 0.12), 0.37, 0.046, "dark")
            for x in (-0.34, 0.34):
                k.cyl("ear_cup", (x, -0.03, 0.12), 0.16, 0.11, "accent", axis=(1, 0, 0))
                k.cyl("ear_pad", (x * 0.88, -0.03, 0.12), 0.155, 0.07, "dark", axis=(1, 0, 0))
        elif key == "loupe":
            k.cyl("loupe_barrel", (0, 0, 0.15), 0.22, 0.27, "dark", top=0.17)
            k.cyl("loupe_lens", (0, 0, 0.29), 0.143, 0.02, "glass")
            k.ring("loupe_lens_rim", (0, 0, 0.303), 0.16, 0.023, "metal")
        elif key == "clamp":
            k.line(
                "clamp_C_frame",
                [(-0.27, -0.27, 0.08), (-0.27, 0.27, 0.08), (0.22, 0.27, 0.08)],
                0.06,
                "accent",
            )
            k.rod("clamp_threaded_screw", (0.17, -0.34, 0.08), (0.17, 0.17, 0.08), 0.026, "metal")
            k.cyl("clamp_pressure_pad", (0.17, 0.19, 0.08), 0.082, 0.04, "metal", axis=(0, 1, 0))
            k.rod("clamp_tommy_bar", (0.04, -0.30, 0.08), (0.30, -0.30, 0.08), 0.02, "metal")
        elif key == "engraved_plate":
            k.box("engraved_brass_plate", (0, 0, 0.023), (0.87, 0.67, 0.042), "brass", 0.02)
            for x in (-0.36, 0.36):
                for y in (-0.26, 0.26):
                    k.cyl("plate_mount_screw", (x, y, 0.05), 0.026, 0.015, "metal", vertices=12)
            for y in (-0.14, 0, 0.14):
                k.box("engraved_rule", (0, y, 0.046), (0.49, 0.011, 0.003), "dark", 0)
        elif key == "clock_movement":
            k.cyl("clock_back_plate", (0, 0, 0.05), 0.43, 0.08, "brass")
            for x, y, r in [(-0.18, 0.1, 0.18), (0.17, 0.11, 0.13), (0.07, -0.2, 0.16)]:
                k.cyl("clock_gear", (x, y, 0.12), r, 0.06, "metal")
                for i in range(14):
                    t = i * math.tau / 14
                    k.box(
                        "gear_tooth",
                        (x + r * math.cos(t), y + r * math.sin(t), 0.12),
                        (0.035, 0.035, 0.064),
                        "brass",
                        0.004,
                        rot=t,
                    )
                k.cyl("gear_axle", (x, y, 0.17), 0.025, 0.055, "brass")
        else:
            k.box("instrument_stand_base", (0, 0, 0.05), (0.88, 0.47, 0.08), "white", 0.027)
            for x in (-0.35, 0.35):
                k.rod("stand_post", (x, 0, 0.08), (x, 0, 0.67), 0.025, "metal")
            k.box("stand_upper_rail", (0, 0, 0.64), (0.85, 0.15, 0.055), "accent", 0.014)
            for x in np.linspace(-0.27, 0.27, 4):
                if key == "pipette_stand":
                    k.cyl("pipette_body", (x, 0, 0.51), 0.044, 0.38, "white")
                    k.cyl("pipette_button", (x, 0, 0.74), 0.055, 0.075, "accent")
                    k.cyl("pipette_tip", (x, 0, 0.25), 0.025, 0.19, "paper", top=0.035)
                else:
                    k.cyl("electrical_probe", (x, 0, 0.43), 0.042, 0.56, "accent")
                    k.rod("probe_tip", (x, 0, 0.12), (x, 0, 0.02), 0.012, "metal")
    elif key in {"ball_rack", "bowling_pin", "hockey_mallet", "sports_ball", "chalk"}:
        if key == "ball_rack":
            for y in (-0.22, 0.22):
                k.rod("ball_rack_rail", (-0.53, y, 0.23), (0.53, y, 0.23), 0.025, "metal")
            for x in (-0.45, 0.45):
                for y in (-0.22, 0.22):
                    k.rod("ballrack_foot", (x, y, 0), (x, y, 0.23), 0.024, "metal")
            for x in (-0.32, 0.32):
                k.ball("stored_sport_ball", (x, 0, 0.37), 0.22, "accent" if x < 0 else "dark")
        elif key == "bowling_pin":
            k.ball("pin_belly", (0, 0, 0.23), 0.23, "white", (1, 1, 1.13))
            k.cyl("pin_neck", (0, 0, 0.52), 0.095, 0.27, "white")
            k.ball("pin_head", (0, 0, 0.72), 0.12, "white")
            for z in (0.52, 0.57):
                k.cyl("pin_neck_band", (0, 0, z), 0.097, 0.025, "accent")
        elif key == "hockey_mallet":
            k.cyl("mallet_base", (0, 0, 0.055), 0.31, 0.1, "accent")
            k.cyl("mallet_grip", (0, 0, 0.2), 0.092, 0.23, "accent", top=0.08)
            k.ball("mallet_rounded_top", (0, 0, 0.325), 0.09, "accent", (1, 1, 0.35))
            k.cyl("spare_puck", (0.45, 0, 0.036), 0.14, 0.06, "dark")
        elif key == "sports_ball":
            k.ball("sports_ball", (0, 0, 0.3), 0.3, "paper")
            for axis in [(0, 0, 1), (1, 0, 0), (0, 1, 0)]:
                k.ring("ball_panel_seam", (0, 0, 0.3), 0.298, 0.006, "dark", axis=axis)
        else:
            k.box("cue_chalk_wrapper", (0, 0, 0.11), (0.25, 0.25, 0.21), "paper", 0.014)
            k.box("cue_chalk", (0, 0, 0.226), (0.225, 0.225, 0.028), "accent", 0.007)
            k.ball("chalk_tip_dimple", (0, 0, 0.241), 0.055, "dark", (1, 1, 0.02))
    else:
        raise ValueError(f"Registered prop {key!r} has no builder")


def _pbr_surface(builder, key, spec):
    """Use supplied photographic textures when present; procedural microstructure otherwise."""
    rgb = spec["surface_rgb"]
    rough = {"water": 0.18, "metal": 0.42, "laminate": 0.32, "tile": 0.38}.get(
        spec["surface_kind"], 0.72
    )
    mat = _material(
        "surface_" + key + "_" + "_".join(map(str, rgb)),
        rgb,
        rough,
        0.25 if spec["surface_kind"] == "metal" else 0,
        spec["surface_kind"],
    )
    root = builder.assets / "pbr" / spec["pbr"]
    color_files = sorted(root.glob("*_Color.*")) if root.is_dir() else []
    if not color_files:
        return mat, {"kind": "procedural", "requested_pbr": spec["pbr"], "rgb": rgb}
    tree = mat.node_tree
    nodes, links = tree.nodes, tree.links
    bs = nodes.get("Principled BSDF")
    coord = nodes.new("ShaderNodeTexCoord")
    scale = nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs[3].default_value = 0.34
    links.new(coord.outputs["Object"], scale.inputs[0])

    def image_node(path, noncolor=False):
        image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            image.colorspace_settings.name = "Non-Color"
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        node.projection = "BOX"
        node.projection_blend = 0.16
        links.new(scale.outputs["Vector"], node.inputs["Vector"])
        return node

    tex = image_node(color_files[0])
    # Dark scanned felt/rubber cannot be made lighter by a weak multiply tint.
    # Retain measured surface variation around the intended, readable tone.
    # Sample a deterministic sparse set to normalize each scan's luminance.
    pixel_count = int(tex.image.size[0]) * int(tex.image.size[1])
    buffer = np.empty(len(tex.image.pixels), dtype=np.float32)
    tex.image.pixels.foreach_get(buffer)
    indices = np.linspace(0, max(0, pixel_count - 1), min(512, pixel_count), dtype=int)
    rgb_samples = buffer.reshape((-1, 4))[indices, :3]
    luminances = rgb_samples @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    mean_luminance = max(0.001, float(np.mean(luminances)))
    del buffer, rgb_samples
    gray = nodes.new("ShaderNodeRGBToBW")
    links.new(tex.outputs["Color"], gray.inputs["Color"])
    normalize = nodes.new("ShaderNodeMath")
    normalize.operation = "DIVIDE"
    normalize.inputs[1].default_value = mean_luminance
    links.new(gray.outputs["Val"], normalize.inputs[0])
    variation = nodes.new("ShaderNodeMapRange")
    variation.clamp = True
    variation.inputs["From Min"].default_value = 0.5
    variation.inputs["From Max"].default_value = 1.5
    variation.inputs["To Min"].default_value = 0.65
    variation.inputs["To Max"].default_value = 1.15
    links.new(normalize.outputs[0], variation.inputs["Value"])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    tint.inputs[1].default_value = tuple(_linear(c) for c in rgb) + (1,)
    links.new(variation.outputs["Result"], tint.inputs[2])
    if spec["surface_kind"] == "wood":
        natural_wood = nodes.new("ShaderNodeMixRGB")
        natural_wood.blend_type = "MIX"
        natural_wood.inputs[0].default_value = 0.25
        links.new(tint.outputs["Color"], natural_wood.inputs[1])
        links.new(tex.outputs["Color"], natural_wood.inputs[2])
        links.new(natural_wood.outputs["Color"], bs.inputs["Base Color"])
    else:
        links.new(tint.outputs["Color"], bs.inputs["Base Color"])
    for suffix, inputname in [("Roughness", "Roughness")]:
        files = sorted(root.glob("*_" + suffix + ".*"))
        if files:
            n = image_node(files[0], True)
            links.new(n.outputs["Color"], bs.inputs[inputname])
    normals = sorted(root.glob("*_NormalGL.*"))
    if normals:
        n = image_node(normals[0], True)
        normal = nodes.new("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value = 0.28
        links.new(n.outputs["Color"], normal.inputs["Color"])
        links.new(normal.outputs["Normal"], bs.inputs["Normal"])
    return mat, {
        "kind": "photographic_pbr",
        "pbr": spec["pbr"],
        "source": str(color_files[0]),
        "tint_rgb": rgb,
        "scan_luminance_mean": round(mean_luminance, 6),
        "bounded_luminance_variation": [0.65, 1.15],
    }


def _bounds(builder, group):
    bpy.context.view_layer.update()
    inverse = builder.root.matrix_world.inverted()
    verts = []
    for obj in group.children_recursive:
        if obj.type == "MESH":
            matrix = inverse @ obj.matrix_world
            verts.extend(tuple(matrix @ Vector(v)) for v in obj.bound_box)
    if not verts:
        raise RuntimeError(f"Context group {group.name} has no mesh")
    local = np.array(verts)
    px = builder.camera.project_local(local)
    if not np.isfinite(px).all():
        raise RuntimeError(f"Context group {group.name} is behind camera")
    return np.array([px[:, 0].min(), px[:, 1].min(), px[:, 0].max(), px[:, 1].max()]), local


def _fit_margin(builder, group, rect):
    """Fit by projection, keeping the model rigid and preserving its construction."""
    rect = np.asarray(rect, dtype=float)
    target = (rect[:2] + rect[2:]) / 2
    for _ in range(5):
        bb, _ = _bounds(builder, group)
        extent = np.maximum(bb[2:] - bb[:2], 1e-5)
        room = rect[2:] - rect[:2]
        factor = min(room / extent) * 0.89
        group.scale = tuple(float(s * factor) for s in group.scale)
        bb, _ = _bounds(builder, group)
        centre = (bb[:2] + bb[2:]) / 2
        delta = target - centre
        # a and b are image-plane axes even for a side scene. Derive local
        # derivatives from the actual camera, rather than assuming pixel scale.
        jac = np.zeros((2, 2))
        for axis in (0, 1):
            group.location[axis] += 0.01
            moved, _ = _bounds(builder, group)
            jac[:, axis] = ((moved[:2] + moved[2:]) / 2 - centre) / 0.01
            group.location[axis] -= 0.01
        shift = np.linalg.solve(jac, delta)
        group.location.x += float(shift[0])
        group.location.y += float(shift[1])
    bb, local = _bounds(builder, group)
    if (bb[:2] < rect[:2] - 0.5).any() or (bb[2:] > rect[2:] + 0.5).any():
        raise RuntimeError(f"Unable to fit {group.name} in context margin: {bb} vs {rect}")
    return bb, local


def _separate(bb, protected):
    return bool(
        bb[2] <= protected[0]
        or bb[0] >= protected[2]
        or bb[3] <= protected[1]
        or bb[1] >= protected[3]
    )


def _side_support(builder, group, local, spec):
    """Side-view props stand on actual small shelves outside the task rectangle."""
    # A local prop's Z points up along the task plane's b axis. The support
    # therefore has its thin dimension along b, with n as its front/back depth.
    a0, b0, n0 = local.min(axis=0)
    a1, _, n1 = local.max(axis=0)
    support = bpy.data.objects.new("natural_context_shelf", None)
    bpy.context.scene.collection.objects.link(support)
    support.parent = builder.root
    kit = _Kit(support, spec["accent_rgb"])
    kit.box(
        "context_shelf",
        ((a0 + a1) / 2, b0 - 0.018, (n0 + n1) / 2),
        ((a1 - a0) * 1.08, 0.036, max(0.13, (n1 - n0) * 1.04)),
        "wood",
        0.006,
    )
    for a in (a0 + (a1 - a0) * 0.2, a1 - (a1 - a0) * 0.2):
        kit.rod("shelf_bracket", (a, b0 - 0.16, n0), (a, b0 - 0.02, n1 - 0.02), 0.015, "metal")
    return support


def build_environment(builder, design: dict[str, Any]) -> dict[str, Any]:
    """Dress a built SceneBuilder without modifying any reasoning layer.

    Expected design keys: environment (registered string or {id,...}), optional
    props (3–6 registered strings), optional surface_tone (RGB255 triple).
    Return value is JSON-safe provenance and projected exclusion evidence.
    """
    key, spec = environment_spec(design)
    mat, material_record = _pbr_surface(builder, key, spec)
    changed = []
    # A worktop material is not a wall material. Separate them in side views;
    # the earlier shared wood texture made the room read as a flat diagram.
    cool_rooms = {
        "bearing_inspection",
        "coin_service",
        "electronics",
        "optics_lab",
        "dye_lab",
        "warehouse_aisle",
        "gasket_inspection",
        "residential_pool",
    }
    wall_rgb = [191, 204, 201] if key in cool_rooms else [217, 207, 187]
    if key in {"film_studio", "theatre", "recording_studio"}:
        wall_rgb = [139, 148, 151]
    if key in {"park_path", "greenhouse", "orchard_packing", "canal_basin", "beach_sports"}:
        wall_rgb = [189, 210, 201]
    wall = _material("wall_" + key, wall_rgb, 0.91, kind="plaster")
    for obj in list(builder.root.children):
        if obj.type == "MESH" and obj.name.startswith(("ground_", "backdrop")):
            obj.data.materials.clear()
            obj.data.materials.append(
                wall if builder.view == "side" and obj.name.startswith("backdrop") else mat
            )
            changed.append(obj.name)
    material_record["side_wall_rgb"] = wall_rgb if builder.view == "side" else None
    # A physical task carrier may lower the surrounding work surface. Put
    # context props on that actual surface instead of leaving them suspended at
    # the source plane's former height.
    context_level = 0.0
    bpy.context.view_layer.update()
    if builder.view == "top_down":
        root_inverse = builder.root.matrix_world.inverted()
        levels = []
        for obj in builder.root.children:
            if obj.type == "MESH" and obj.name.startswith(("ground_plane", "ground_board")):
                matrix = root_inverse @ obj.matrix_world
                levels.append(max((matrix @ Vector(v)).z for v in obj.bound_box))
        if levels:
            context_level = max(levels)
    ha, hb = float(builder.mapping.half_a), float(builder.mapping.half_b)
    corners = np.array([[-ha, -hb, 0], [ha, -hb, 0], [ha, hb, 0], [-ha, hb, 0]], dtype=float)
    pixels = builder.camera.project_local(corners)
    protected = np.array(
        [
            pixels[:, 0].min() - 4,
            pixels[:, 1].min() - 4,
            pixels[:, 0].max() + 4,
            pixels[:, 1].max() + 4,
        ]
    )
    protection_basis = "projected complete source image plane"
    explicit_bounds = getattr(builder, "natural_protected_pixel_bbox", None)
    if explicit_bounds is not None:
        explicit_bounds = np.asarray(explicit_bounds, dtype=float)
        if (
            explicit_bounds.shape != (4,)
            or not np.isfinite(explicit_bounds).all()
            or np.any(explicit_bounds[2:] <= explicit_bounds[:2])
        ):
            raise ValueError("Invalid audited all-frame task pixel envelope")
        protected = explicit_bounds + np.array([-4, -4, 4, 4], dtype=float)
        protection_basis = "audited all-frame task envelope provided by natural renderer"
    w, h = builder.width, builder.height
    edge = 5.0
    left, top, right, bottom = protected
    if min(left - edge, top - edge, w - edge - right, h - edge - bottom) < 14:
        raise ValueError(
            "Natural scene needs a visible framing margin; use camera.coverage <= 0.80"
        )
    # Tall side bands plus two short broad top/bottom bands. All rectangles are
    # separated from the projected source image domain, not just object centres.
    slots = [
        (edge, h * 0.12, left - 4, h * 0.43),
        (right + 4, h * 0.53, w - edge, h * 0.88),
        (edge, h * 0.53, left - 4, h * 0.88),
        (right + 4, h * 0.12, w - edge, h * 0.43),
        (w * 0.35, edge, w * 0.65, top - 4),
        (w * 0.35, bottom + 4, w * 0.65, h - edge),
    ]
    if builder.view == "side":
        # Keep upright objects beside the action instead of suspending them over
        # it; a shelf underneath provides a visible support at every elevation.
        slots = [(edge, h * (0.05 + i * 0.31), left - 4, h * (0.30 + i * 0.31)) for i in range(3)]
        slots += [
            (right + 4, h * (0.05 + i * 0.31), w - edge, h * (0.30 + i * 0.31)) for i in range(3)
        ]
    records = []
    meshes = 0
    for i, prop in enumerate(spec["props"]):
        group = bpy.data.objects.new(f"natural_context_{i:02d}_{prop}", None)
        bpy.context.scene.collection.objects.link(group)
        group.parent = builder.root
        group.location = (0, 0, context_level + 0.008)
        if builder.view == "side":
            group.rotation_euler.x = -math.pi / 2
        else:
            group.rotation_euler.z = (-0.12, 0.13, -0.08, 0.09, -0.04, 0.06)[i]
        kit = _Kit(group, spec["accent_rgb"])
        _prop(kit, prop)
        bb, local = _fit_margin(builder, group, slots[i])
        if not _separate(bb, protected):
            raise RuntimeError(f"Context prop {prop} overlaps the protected task region")
        support_name = None
        support_bounds = None
        if builder.view == "side":
            support = _side_support(builder, group, local, spec)
            # The shelf and brackets are geometry too. Preserve their existing
            # world contact with the prop, then fit the complete assembly into
            # its safe margin instead of adding an unchecked overhang afterward.
            bpy.context.view_layer.update()
            support_world = support.matrix_world.copy()
            support.parent = group
            support.matrix_world = support_world
            bb, local = _fit_margin(builder, group, slots[i])
            support_bb, _ = _bounds(builder, support)
            if not _separate(bb, protected) or not _separate(support_bb, protected):
                raise RuntimeError(f"Support for {prop} overlaps the protected task region")
            support_name = support.name
            support_bounds = [round(float(v), 3) for v in support_bb]
        meshes += kit.count
        records.append(
            {
                "id": prop,
                "group": group.name,
                "mesh_parts": kit.count,
                "pixel_bbox": [round(float(v), 3) for v in bb],
                "task_overlap": False,
                "support": support_name,
                "support_pixel_bbox": support_bounds,
            }
        )
    return {
        "environment": key,
        "title": spec["title"],
        "surface": material_record,
        "surface_objects": changed,
        "surface_rgb": spec["surface_rgb"],
        "props": records,
        "prop_count": len(records),
        "mesh_parts": meshes,
        "protected_pixel_bbox": [round(float(v), 3) for v in protected],
        "protection_basis": protection_basis,
        "all_context_outside_task": True,
        "context_shadow_casting": False,
        "context_surface_n": round(context_level, 6),
        "view": builder.view,
        "construction": "multipart geometry; photographic surface where available",
    }
