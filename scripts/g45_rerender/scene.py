"""Blender scene for the G-45 key-door maze re-render (archive-access theme, zoomed in).

The maze grid, keys, doors and the agent's per-frame position all come from
work/<sample>/scene.json (extract.py, measured from the abstract ground truth).
One maze cell is one world unit; the camera looks almost straight down and frames the
11x11 playable area plus a sliver of the outer wall.

    Blender -b --factory-startup -P scripts/g45_rerender/scene.py -- \
        --scene outputs/g45-rerender-20260924/work/00000/scene.json \
        --out outputs/g45-rerender-20260924/work/00000/frames [--probe 0,30,60] [--samples 48]
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

REPO = Path(__file__).resolve().parents[2]
PBR = REPO / "assets/theme-real-v3/pbr"
HDRI = REPO / "assets/theme-real-v3/hdri/storeroom_2k.hdr"
# Saturated paints that keep the abstract hue under the Standard view transform.
PAINT = {
    "red": (0.80, 0.020, 0.015),
    "yellow": (0.95, 0.80, 0.010),
    "blue": (0.025, 0.022, 0.85),
    "green": (0.030, 0.60, 0.035),
}
WALL_H = 0.46
DOOR_H = 0.58
ROBOT_R = 0.31
KEY_Z = 0.0


def args() -> argparse.Namespace:
    """Parse the arguments after Blender's '--'."""
    p = argparse.ArgumentParser()
    p.add_argument("--scene", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--probe", default="")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--res", type=int, default=0)
    p.add_argument("--tilt", type=float, default=11.0)
    p.add_argument(
        "--device",
        default="METAL",
        help="Cycles compute backend: METAL (Mac) or CUDA/OPTIX (cluster)",
    )
    p.add_argument(
        "--assets",
        default="",
        help="root holding pbr/ and hdri/ (default: repo assets/theme-real-v3)",
    )
    return p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])


# ---------------------------------------------------------------- materials
def principled(
    name: str,
    rgb: tuple,
    rough: float = 0.5,
    metal: float = 0.0,
    coat: float = 0.0,
    spec: float = 0.5,
) -> bpy.types.Material:
    """Plain Principled BSDF material with a small roughness variation."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Specular IOR Level"].default_value = spec
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 40
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = rough * 0.8
    rmap.inputs["To Max"].default_value = min(1.0, rough * 1.2)
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bs.inputs["Roughness"])
    return m


def pbr(
    name: str,
    folder: str,
    tint: tuple = (1, 1, 1),
    scale: float = 1.0,
    rough_mul: float = 1.0,
    contrast: float = 1.0,
) -> bpy.types.Material:
    """AmbientCG material (colour, roughness, normal) with box-projected object coords."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    d = PBR / folder
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])

    def tex(kind: str, colour: bool) -> bpy.types.Node | None:
        f = next(d.glob(f"*_{kind}.jpg"), None)
        if f is None:
            return None
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(f), check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        t.projection = "BOX"
        t.projection_blend = 0.3
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        return t

    c = tex("Color", True)
    flat = nt.nodes.new("ShaderNodeMix")
    flat.data_type = "RGBA"
    flat.inputs["Factor"].default_value = 1.0 - contrast
    flat.inputs["B"].default_value = (0.6, 0.6, 0.58, 1)
    nt.links.new(c.outputs["Color"], flat.inputs["A"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs["B"].default_value = (*tint, 1)
    nt.links.new(flat.outputs["Result"], mix.inputs["A"])
    nt.links.new(mix.outputs["Result"], bs.inputs["Base Color"])
    r = tex("Roughness", False)
    if r is not None:
        mm = nt.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = rough_mul
        nt.links.new(r.outputs["Color"], mm.inputs[0])
        nt.links.new(mm.outputs["Value"], bs.inputs["Roughness"])
    n = tex("NormalGL", False)
    if n is not None:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.5
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


# ---------------------------------------------------------------- geometry
def link(o: bpy.types.Object, parent: bpy.types.Object | None) -> bpy.types.Object:
    """Parent without an inverse offset (children are authored in parent space)."""
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse.identity()
    return o


def box(
    name: str,
    loc: tuple,
    size: tuple,
    mat: bpy.types.Material,
    parent=None,
    bevel: float = 0.0,
    rot_z: float = 0.0,
):
    """Axis-aligned box centred at loc."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=(0, 0, rot_z))
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel > 0:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.limit_method = "ANGLE"
    return link(o, parent)


def cyl(
    name: str,
    loc: tuple,
    r: float,
    depth: float,
    mat,
    parent=None,
    verts: int = 48,
    bevel: float = 0.0,
    rot=(0, 0, 0),
):
    """Cylinder along local Z centred at loc."""
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=r, depth=depth, location=loc, rotation=rot
    )
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    if bevel > 0:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 4
        b.limit_method = "ANGLE"
    return link(o, parent)


def torus(name: str, loc: tuple, R: float, r: float, mat, parent=None, rot=(0, 0, 0)):
    """Torus lying in the local XY plane."""
    bpy.ops.mesh.primitive_torus_add(
        major_radius=R,
        minor_radius=r,
        location=loc,
        rotation=rot,
        major_segments=40,
        minor_segments=12,
    )
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return link(o, parent)


def sphere(name: str, loc: tuple, r: float, mat, parent=None, scale=(1, 1, 1)):
    """UV sphere."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return link(o, parent)


def text(name: str, body: str, loc: tuple, size: float, mat, parent=None, rot_z: float = 0.0):
    """Flat text lying on the XY plane, centred."""
    bpy.ops.object.text_add(location=loc, rotation=(0, 0, rot_z))
    o = bpy.context.object
    o.name = name
    o.data.body = body
    o.data.size = size
    o.data.align_x = "CENTER"
    o.data.align_y = "CENTER"
    o.data.extrude = 0.002
    o.data.materials.append(mat)
    return link(o, parent)


def empty(name: str, loc=(0, 0, 0)) -> bpy.types.Object:
    """Plain empty used as a rig root."""
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- props
def key_fob(name: str, colour: str, M: dict, number: str, heading: float = 0.0) -> bpy.types.Object:
    """A hotel-style key: diamond-shaped coloured plastic fob, split ring and brass key.

    The fob is the diamond of the abstract (diagonal 0.70 cell, centred on the root);
    the key lies flat off one tip, pointing along ``heading`` (radians, 0 = +x) so it
    rests in an open corridor and never on a wall.
    """
    root = empty(name)
    root.rotation_euler = (0, 0, heading)
    diag = 0.70
    side = diag / math.sqrt(2)
    box(
        "diamond key fob",
        (0, 0, 0.022),
        (side, side, 0.038),
        M[colour + "_fob"],
        root,
        bevel=0.012,
        rot_z=math.pi / 4,
    )
    box(
        "fob inset face",
        (0, 0, 0.0415),
        (side * 0.80, side * 0.80, 0.002),
        M[colour + "_fob_face"],
        root,
        rot_z=math.pi / 4,
    )
    text("fob room number", number, (0, 0, 0.043), 0.11, M["fob_print"], root, rot_z=-heading)
    tip = diag / 2
    torus("fob grommet", (tip - 0.075, 0, 0.044), 0.028, 0.008, M["brass"], root)
    torus("split key ring", (tip + 0.01, 0, 0.012), 0.055, 0.009, M["steel"], root)
    bow = tip + 0.12
    cyl("key bow", (bow, 0, 0.010), 0.068, 0.014, M["brass"], root, bevel=0.004)
    cyl("key bow hole", (bow - 0.025, 0, 0.012), 0.016, 0.016, M["floor_shadow"], root)
    box("key shoulder", (bow + 0.08, 0, 0.010), (0.04, 0.07, 0.013), M["brass"], root)
    box("key blade", (bow + 0.19, 0, 0.009), (0.20, 0.045, 0.012), M["brass"], root)
    for i, t in enumerate([0.12, 0.155, 0.19, 0.225, 0.26]):
        box(
            "key tooth",
            (bow + t, -0.030, 0.009),
            (0.02, 0.02 + 0.01 * (i % 2), 0.010),
            M["brass"],
            root,
        )
    return root


def door_frame(name: str, colour: str, M: dict, loc: tuple, face: str) -> bpy.types.Object:
    """Colour-coded access doorway: a hollow square portal frame over one corridor cell.

    Seen from above it is the abstract's hollow rectangle (outer 0.80 cell, rails 0.075).
    """
    root = empty(name, loc)
    o, t = 0.80, 0.085
    paint = M[colour + "_door"]
    for dx in (-1, 1):
        for dy in (-1, 1):
            box(
                "door post",
                (dx * (o - t) / 2, dy * (o - t) / 2, DOOR_H / 2),
                (t, t, DOOR_H),
                paint,
                root,
                bevel=0.008,
            )
    for s in (-1, 1):
        box(
            "door lintel", (0, s * (o - t) / 2, DOOR_H - t / 2), (o, t, t), paint, root, bevel=0.008
        )
        box(
            "door lintel", (s * (o - t) / 2, 0, DOOR_H - t / 2), (t, o, t), paint, root, bevel=0.008
        )
    # Threshold tape: hollow square on the floor in the door colour.
    for s in (-1, 1):
        box("threshold tape", (0, s * (o - t) / 2, 0.003), (o, t * 0.9, 0.004), paint, root)
        box("threshold tape", (s * (o - t) / 2, 0, 0.003), (t * 0.9, o, 0.004), paint, root)
    # Card reader on one post (faces the approach side), small and dark.
    rx, ry = {"n": (0.40, 0.30), "s": (-0.40, -0.30), "e": (0.30, -0.40), "w": (-0.30, 0.40)}[face]
    box(
        "card reader",
        (rx * 1.0, ry * 1.0, 0.36),
        (0.07, 0.07, 0.11),
        M["reader"],
        root,
        bevel=0.006,
    )
    return root


def robot(M: dict) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Round green courier robot (diameter 0.62 cell), returns (root, cargo socket)."""
    root = empty("green courier robot")
    cyl("drive skirt", (0, 0, 0.07), ROBOT_R * 0.97, 0.08, M["rubber"], root)
    cyl("green body shell", (0, 0, 0.17), ROBOT_R, 0.19, M["robot_green"], root, bevel=0.035)
    torus("bumper ring", (0, 0, 0.10), ROBOT_R - 0.004, 0.022, M["rubber"], root)
    cyl("top deck", (0, 0, 0.268), ROBOT_R * 0.80, 0.012, M["robot_green_dark"], root, bevel=0.004)
    box(
        "front sensor bar",
        (ROBOT_R * 0.78, 0, 0.23),
        (0.07, 0.24, 0.05),
        M["sensor_glass"],
        root,
        bevel=0.01,
    )
    sphere("lidar dome", (-0.12, 0, 0.29), 0.075, M["sensor_glass"], root, scale=(1, 1, 0.6))
    box("status light", (0.13, 0, 0.276), (0.05, 0.12, 0.008), M["status_led"], root, bevel=0.003)
    socket = empty("cargo socket")
    link(socket, root)
    socket.location = (0.06, 0.0, 0.276)
    return root, socket


# ---------------------------------------------------------------- scene
def build(S: dict, a: argparse.Namespace) -> dict:
    """Build the scene, animate it and return the render report."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    G = S["grid"]
    cell_px = S["cell_px"]

    def w(px: list, z: float = 0.0) -> Vector:
        return Vector((px[0] / cell_px - G / 2, G / 2 - px[1] / cell_px, z))

    def cw(rc: list, z: float = 0.0) -> Vector:
        return Vector((rc[1] + 0.5 - G / 2, G / 2 - rc[0] - 0.5, z))

    M = {
        "floor": pbr("light polished concrete", "Concrete034", (1.08, 1.07, 1.04), 0.45, 0.7, 0.45),
        "wall": pbr("charcoal powder-coated cabinet", "Metal032", (0.075, 0.08, 0.085), 1.2, 0.9),
        "wall_top": pbr("cabinet top brushed steel", "Metal046A", (0.10, 0.105, 0.11), 1.6, 1.0),
        "label": principled("archive label card", (0.80, 0.78, 0.70), 0.7),
        "label_ink": principled("label ink", (0.02, 0.02, 0.02), 0.6),
        "rubber": principled("black rubber", (0.018, 0.018, 0.02), 0.8),
        "steel": principled("key ring steel", (0.75, 0.76, 0.78), 0.25, 1.0),
        "brass": principled("key brass", (0.42, 0.29, 0.09), 0.38, 1.0),
        "floor_shadow": principled("floor grey", (0.35, 0.35, 0.34), 0.7),
        "reader": principled("card reader housing", (0.03, 0.03, 0.035), 0.4),
        "fob_print": principled("fob print white", (0.9, 0.9, 0.88), 0.5),
        "robot_green": principled("courier green paint", PAINT["green"], 0.5, 0.0, 0.0, 0.3),
        "robot_green_dark": principled(
            "courier deck green", tuple(c * 0.75 for c in PAINT["green"]), 0.5
        ),
        "sensor_glass": principled("smoked sensor glass", (0.015, 0.02, 0.025), 0.12, 0.2, 1.0),
        "status_led": principled("status led", (0.9, 0.95, 1.0), 0.3),
    }
    led = M["status_led"].node_tree.nodes["Principled BSDF"]
    led.inputs["Emission Color"].default_value = (0.7, 0.9, 1.0, 1)
    led.inputs["Emission Strength"].default_value = 3.0
    for c in ("red", "yellow", "blue"):
        M[c + "_fob"] = principled(f"{c} fob plastic", PAINT[c], 0.55, 0.0, 0.0, 0.25)
        M[c + "_fob_face"] = principled(
            f"{c} fob face", tuple(v * 0.92 for v in PAINT[c]), 0.6, 0.0, 0.0, 0.25
        )
        M[c + "_door"] = principled(f"{c} door enamel", PAINT[c], 0.55, 0.0, 0.0, 0.25)

    # Floor slab (extends past the maze) and a faint grout grid on cell boundaries.
    box("archive floor", (0, 0, -0.05), (G + 6, G + 6, 0.1), M["floor"])
    grout = principled("floor seam", (0.42, 0.42, 0.40), 0.8)
    for i in range(1, G):
        x = i - G / 2
        box("floor seam", (x, 0, 0.0005), (0.012, G - 2, 0.001), grout)
        box("floor seam", (0, x, 0.0005), (G - 2, 0.012, 0.001), grout)

    # Walls: one flush cabinet block per blocked cell; label holders on some tops.
    blocked = S["blocked"]
    n_wall = 0
    for r in range(G):
        for c in range(G):
            if not blocked[r][c]:
                continue
            p = cw([r, c])
            box("archive cabinet wall", (p.x, p.y, WALL_H / 2), (1.0, 1.0, WALL_H), M["wall"])
            box(
                "cabinet top",
                (p.x, p.y, WALL_H + 0.004),
                (0.96, 0.96, 0.008),
                M["wall_top"],
                bevel=0.003,
            )
            if (r * 5 + c * 3) % 4 == 0 and 0 < r < G - 1 and 0 < c < G - 1:
                box("label holder", (p.x, p.y, WALL_H + 0.011), (0.26, 0.11, 0.006), M["label"])
                box(
                    "label text line",
                    (p.x, p.y + 0.012, WALL_H + 0.0145),
                    (0.18, 0.014, 0.001),
                    M["label_ink"],
                )
                box(
                    "label text line",
                    (p.x - 0.03, p.y - 0.018, WALL_H + 0.0145),
                    (0.12, 0.012, 0.001),
                    M["label_ink"],
                )
            n_wall += 1
    text(
        "facility sign",
        "ARCHIVE ACCESS  -  LEVEL B2",
        (0, G / 2 - 0.5, WALL_H + 0.012),
        0.22,
        M["label"],
    )

    # Archive dressing outside the maze (visible only at the frame edge).
    for s in (-1, 1):
        for k in range(-5, 6, 2):
            box(
                "archive shelf unit",
                (s * (G / 2 + 1.1), k, 0.6),
                (1.2, 1.9, 1.2),
                M["wall"],
                bevel=0.01,
            )
            box(
                "archive shelf unit",
                (k, s * (G / 2 + 1.1), 0.6),
                (1.9, 1.2, 1.2),
                M["wall"],
                bevel=0.01,
            )

    # Keys and doors.
    report_items = []
    fob_numbers = iter(["B-07", "B-12", "B-19"])
    keys = {}
    for it in S["items"]:
        p = cw(it["cell"])
        if it["kind"] == "door":
            r, c = it["cell"]
            face = (
                "n"
                if not blocked[r - 1][c]
                else ("s" if not blocked[r + 1][c] else ("e" if not blocked[r][c + 1] else "w"))
            )
            door_frame(f"{it['colour']} access doorway", it["colour"], M, (p.x, p.y, 0), face)
        else:
            r, c = it["cell"]
            heading = next(
                h
                for (dr, dc, h) in (
                    (1, 0, -math.pi / 2),
                    (0, 1, 0.0),
                    (0, -1, math.pi),
                    (-1, 0, math.pi / 2),
                )
                if not blocked[r + dr][c + dc]
            )
            k = key_fob(f"{it['colour']} key", it["colour"], M, next(fob_numbers), heading)
            k.location = (p.x, p.y, KEY_Z)
            keys[it["colour"]] = (k, it)
        report_items.append(
            {"kind": it["kind"], "colour": it["colour"], "cell": it["cell"], "world": list(p)}
        )

    # Robot rig, per-frame positions from the abstract centroids (no interpolation).
    root, socket = robot(M)
    path = S["agent_path_px"]
    yaw = 0.0
    yaws = []
    for i, px in enumerate(path):
        nxt = next((path[j] for j in range(i + 1, len(path)) if math.dist(path[j], px) > 1), None)
        prv = next((path[j] for j in range(i - 1, -1, -1) if math.dist(path[j], px) > 1), None)
        if nxt is not None:
            yaw = math.atan2(-(nxt[1] - px[1]), nxt[0] - px[0])
        elif prv is not None:
            yaw = math.atan2(-(px[1] - prv[1]), px[0] - prv[0])
        yaws.append(yaw)
    # Unwrap so constant keys never flip through 360 degrees.
    for i in range(1, len(yaws)):
        while yaws[i] - yaws[i - 1] > math.pi:
            yaws[i] -= 2 * math.pi
        while yaws[i] - yaws[i - 1] < -math.pi:
            yaws[i] += 2 * math.pi
    for i, px in enumerate(path):
        root.location = w(px)
        root.rotation_euler = (0, 0, yaws[i])
        root.keyframe_insert("location", frame=i + 1)
        root.keyframe_insert("rotation_euler", frame=i + 1)

    # Picked-up keys: the floor fob disappears at the abstract pickup frame and a
    # carried copy rides on the robot's deck from then on.
    for colour, (k, it) in keys.items():
        pf = it["pickup_frame"]
        if pf is None:
            continue
        carried = key_fob(f"carried {colour} key", colour, M, "B-00")
        carried.scale = (0.52, 0.52, 0.52)
        link(carried, socket)
        carried.location = (0, 0, 0)
        for ob, vis_before in ((k, True), (carried, False)):
            for child in [ob, *ob.children_recursive]:
                # Blender frame pf == abstract index pf-1 (last frame with the key on the floor).
                for f, hide in ((pf, not vis_before), (pf + 1, vis_before)):
                    child.hide_render = hide
                    child.keyframe_insert("hide_render", frame=f)
                    child.hide_viewport = hide
                    child.keyframe_insert("hide_viewport", frame=f)
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    # Lighting: big soft overhead panel + weak angled sun for contact shadows + HDRI fill.
    bpy.ops.object.light_add(type="AREA", location=(0, -1.0, 11))
    L = bpy.context.object
    L.data.shape = "SQUARE"
    L.data.size = 16
    L.data.energy = 2000
    L.rotation_euler = (math.radians(-5), 0, 0)
    bpy.ops.object.light_add(
        type="SUN",
        location=(0, 0, 10),
        rotation=(math.radians(28), math.radians(-14), math.radians(20)),
    )
    sun = bpy.context.object
    sun.data.energy = 0.9
    sun.data.angle = math.radians(12)
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(HDRI))
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.35
    world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])

    # Camera: near-overhead, tilted a.tilt degrees toward north, framed on the playable area.
    res = a.res or S["width"]
    sc.render.resolution_x = res
    sc.render.resolution_y = res * S["height"] // S["width"]
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam_data.sensor_width = 36
    cam = bpy.data.objects.new("camera", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    tilt = math.radians(a.tilt)
    half = G / 2 - 1 + 0.42  # playable half-width plus a sliver of the outer wall
    corners = [
        Vector((sx * half, sy * half, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, WALL_H)
    ]
    bpy.context.view_layer.update()
    best = None
    for dist in [8 + 0.05 * i for i in range(600)]:
        cam.location = (0, -dist * math.sin(tilt), dist * math.cos(tilt))
        cam.rotation_euler = (tilt, 0, 0)
        cam_data.shift_y = 0
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, v) for v in corners]
        ys = [q.y for q in pr]
        cam_data.shift_y = (min(ys) + max(ys) - 1) / 2
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, v) for v in corners]
        lo = min(min(q.x for q in pr), min(q.y for q in pr))
        hi = max(max(q.x for q in pr), max(q.y for q in pr))
        if lo >= 0.004 and hi <= 0.996:
            best = dist
            break
    assert best is not None, "camera framing failed"

    # Render settings.
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = a.device
    prefs.get_devices()
    for dv in prefs.devices:
        # On the cluster the pod has 2 CPUs: render on the GPU only.
        dv.use = dv.type != "CPU" or a.device == "METAL"
    assert any(dv.use and dv.type != "CPU" for dv in prefs.devices), (
        f"no {a.device} GPU visible to Cycles"
    )
    sc.cycles.device = "GPU"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    sc.cycles.max_bounces = 6
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.fps = int(round(S["fps"]))
    sc.frame_start = 1
    sc.frame_end = S["frames"]

    # Projection report: every frame's robot centre (top deck) and every item in pixels.
    H, W = sc.render.resolution_y, sc.render.resolution_x

    def to_px(v: Vector) -> list:
        q = world_to_camera_view(sc, cam, v)
        return [round(q.x * W, 2), round((1 - q.y) * H, 2)]

    proj_path = [to_px(w(px, 0.27)) for px in path]
    for it in report_items:
        it["px"] = to_px(
            Vector(it["world"]) + Vector((0, 0, 0.04 if it["kind"] == "key" else DOOR_H))
        )
        it["px_floor"] = to_px(Vector(it["world"]))
    return {
        "camera": {
            "lens": cam_data.lens,
            "tilt_deg": a.tilt,
            "distance": best,
            "shift_y": cam_data.shift_y,
        },
        "resolution": [W, H],
        "robot_px": proj_path,
        "items": report_items,
        "cell_px_at_floor": to_px(Vector((1, 0, 0)))[0] - to_px(Vector((0, 0, 0)))[0],
        "wall_cells": n_wall,
    }


def main() -> None:
    """Build, then render either probe frames or the full sequence."""
    a = args()
    if a.assets:
        global PBR, HDRI
        PBR = Path(a.assets) / "pbr"
        HDRI = Path(a.assets) / "hdri/storeroom_2k.hdr"
    S = json.loads(Path(a.scene).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = build(S, a)
    sc = bpy.context.scene
    frames = [int(f) for f in a.probe.split(",") if f != ""] or list(range(S["frames"]))
    t0 = time.time()
    for f in frames:
        sc.frame_set(f + 1)
        sc.render.filepath = str(out / f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    rep.update(
        {
            "samples": a.samples,
            "rendered_frames": frames,
            "seconds": round(time.time() - t0, 1),
            "blender": bpy.app.version_string,
            "device": a.device,
            "gpus": [
                d.name
                for d in bpy.context.preferences.addons["cycles"].preferences.devices
                if d.use
            ],
        }
    )
    (out / "render_report.json").write_text(json.dumps(rep, indent=1))
    print("G45_DONE", len(frames), rep["seconds"])


if __name__ == "__main__":
    main()
