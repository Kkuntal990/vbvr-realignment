"""G-45 training design: the eval "Archive access-card courier" (card ``G-45-S1``).

The eval clip was a standalone scene, not a card or review builder:
``vbvr-realignment/scripts/g45_rerender/scene.py`` (2026-09-24; r2 meta: Cycles, lens 50,
tilt 11 deg, framing distance about 18.2). Its construction is copied here and fed from the
task record instead of a pixel-recovered ``scene.json``.

Kept from the eval design: light polished-concrete archive floor with a faint grout grid on
the cell lines; one charcoal powder-coated cabinet block (0.46 high) per wall cell with a dark
steel top and paper label holders on some tops; archive shelf units around the maze; round
green courier robot (0.62 cell: drive skirt, bumper ring, deck, front sensor bar, lidar
dome, status light) driving the record's per-frame centroids with yaw along the route and
carrying a half-size copy of the fetched key on its deck from the pickup frame; key fobs =
coloured diamond plastic tags (diagonal 0.70 cell) with a grommet, split ring and a brass key
lying into an open corridor; doors = colour-enamelled hollow square portal frames over the
door cell with matching threshold tape and a dark card reader; the big soft overhead panel
(2000 W), a weak angled sun and an HDRI fill; near-overhead camera tilted 11 deg north,
framed by the eval's search on the 11 x 11 playable area plus a sliver of outer wall;
Standard view transform, exposure 0; colours from the eval ``PAINT`` table.

Deviations from the eval card (each for a stated reason):

* **No printed codes or sign (plan D5; r2 flags on all 5 bench clips,
  "render_extra_cue").** The eval printed room numbers (B-07, B-12, B-19) on the key tags
  and an "ARCHIVE ACCESS - LEVEL B2" sign on the top wall; neither exists in the source or
  the prompt. Both are dropped; the tags keep their plain inset face.
* **Robot rides 3 cm higher** (skirt bottom 0.06 instead of 0.03). The route passes over a
  non-target key's cell in 120 of 600 non-target keys on the 200 staged clips; at the eval
  height the skirt went through the 4-5 cm key tag. Now the tag passes under the skirt.
* **Door frames 0.84 cell outer, 0.08 rails (eval 0.80 / 0.085).** The eval opening (0.63)
  was narrower than the robot's bumper (0.656), so the robot clipped the posts whenever it
  drove through a frame (every clip ends inside the target frame; 116 non-target doors are
  on a route in the staged 200). Opening is now 0.68.
* **Card reader mounted on a post's outer face toward a wall cell** (the eval box floated
  beside a post, in the passage of a robot crossing the frame sideways); no reader when the
  door cell has no wall neighbour.
* **Brass key lies into an open neighbour that holds no other item** when there is one (the
  eval took the first open neighbour, which could put the key under another frame's tape).
* **Materials from the shared asset bundle.** The cluster asset tar has Concrete034 (floor,
  used as in the eval) but not Metal032 / Metal046A (cabinet body / top) or the storeroom
  HDRI. Cabinets use matte Principled materials at the eval textures' mean albedo times the
  eval tint (body (0.0154, 0.0199, 0.0250), rough 0.37; top (0.0108, 0.0114, 0.0124), rough
  0.20, values computed from the texture files); the HDRI fill is ``art_studio_2k`` at the
  eval strength 0.35 when ``storeroom_2k`` is absent. The overhead panel dominates both.
* **One matte, unclipped paint per colour (v2).** The bulk1 pilot failed 22 / 200 clips on
  the same-paint identity check (red or blue key tag vs its door, chromaticity 0.035-0.062
  apart). v1 painted the tag (plastic; inset face at 0.92 albedo) and the frame (enamel)
  as separate rough-0.55, specular-0.25 materials at the eval ``PAINT`` albedo, and the
  panel drove the dominant channel past 255: red tags rendered (254, 62, 58), red lintel
  tops (255, 78, 74). With that channel clipped, every difference in light or in the
  specular white (sun and panel highlights, which change over the image) moved only the
  two small channels, i.e. the hue. Tag, tag face and frame now share one matte paint
  (``ID_PAINT_ROUGH``, ``ID_PAINT_SPEC``) at ``ID_PAINT_SCALE`` x the eval albedo, so no
  channel clips and displayed chromaticity follows the albedo.
* **Overhead panel ``PANEL_DISTANCE`` x farther (v2).** The 16-unit panel 11 units above
  the maze lit its corners at about 0.6 of its centre. It now stands at 5x the distance
  along the same direction from the maze centre, with 5x the size and 25x the power: from
  the centre it has the same direction, angular size and radiance (same soft shadows), and
  over the maze the irradiance is near-uniform.
* **Cost** (eval 450-1,867 s per clip): all repeated geometry (up to 98 cabinet blocks and
  tops, labels, 24 grout lines, 24 shelf units) is merged into one mesh per material and
  built through the data API instead of ~600 ``bpy.ops`` primitives with bevel modifiers;
  the sub-pixel bevels (0.003-0.012 at 512^2: < 0.5 px) are dropped, the robot shell keeps
  its rounded edge. Every frame of this family differs (the robot moves every frame), so
  the per-frame render is the cost; repeated states (start and end holds) are cached by
  ``state_key``. Measured on g45-probe1 (512^2, 32 spp, 8 clips of 45-117 frames): build
  0.16-0.48 s, 0.14-0.29 s per frame including the mask pass (A10 0.21-0.29, RTX 3090
  0.14-0.21), 9.7-18.8 s per clip. The eval clips were rendered at 1024^2, 32 spp on
  Cycles METAL (r2 meta), every frame re-rendered, scene built from bpy.ops primitives;
  the split of that cost between resolution, device and build was not measured.

Nuisance variation (seeded): panel energy +-10 %, sun heading +-8 deg and energy +-15 %,
camera tilt 11 +- 0.6 deg (framing re-solved), which wall tops carry label holders.
"""

from __future__ import annotations

import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-45"
VERSION = "g45-v2"
G = 13
PAINT = {
    "red": (0.80, 0.020, 0.015),
    "yellow": (0.95, 0.80, 0.010),
    "blue": (0.025, 0.022, 0.85),
    "green": (0.030, 0.60, 0.035),
}
# Key-tag / door identity paint (v2, see the module docstring): the eval paint at this
# albedo scale, matte, one material per colour for tag, tag face and door frame.
ID_PAINT_SCALE = 0.6
ID_PAINT_ROUGH = 0.8
ID_PAINT_SPEC = 0.05
# Overhead panel moved this many times farther from the maze centre along its own direction,
# with this factor on its size and its square on its power (v2, see the module docstring).
PANEL_DISTANCE = 5.0
WALL_H = 0.46
DOOR_H = 0.58
DOOR_OUTER = 0.84
DOOR_RAIL = 0.08
ROBOT_R = 0.31
ROBOT_LIFT = 0.03
FOB_DIAG = 0.70
TILT_DEG = 11.0
EXPOSURE_EV = 0.0
WALL_BODY = ((0.0154, 0.0199, 0.0250), 0.37)
WALL_TOP = ((0.0108, 0.0114, 0.0124), 0.20)
PROMPT_RULES = [
    ("a green circular agent", "a green round robot"),
    ("colored diamond-shaped keys", "colored diamond-shaped key tags"),
    ("colored hollow rectangular doors", "colored hollow square door frames"),
    (" key and then", " key tag and then"),
    (" door, showing", " door frame, showing"),
]
STEPS = {"s": (1, 0), "e": (0, 1), "w": (0, -1), "n": (-1, 0)}  # (drow, dcol)


# ---------------------------------------------------------------- materials
def principled(name: str, rgb: tuple, rough: float = 0.5, metal: float = 0.0,
               coat: float = 0.0, spec: float = 0.5) -> bpy.types.Material:  # fmt: skip
    """Principled BSDF with a small roughness variation (eval ``principled``)."""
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


def pbr_floor(ctx: DesignContext) -> bpy.types.Material:
    """Eval floor: Concrete034 x (1.08, 1.07, 1.04), scale 0.45, rough x0.7, contrast 0.45."""
    tint, scale, rough_mul, contrast = (1.08, 1.07, 1.04), 0.45, 0.7, 0.45
    folder = ctx.assets / "pbr" / "Concrete034"
    m = bpy.data.materials.new("light polished concrete")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    color = next(iter(sorted(folder.glob("*_Color.jpg"))), None)
    if color is None:  # flat fallback at the texture's mean albedo blended as in the eval
        g = (1 - contrast) * 0.6 + contrast * 0.48
        bs.inputs["Base Color"].default_value = (g * tint[0], g * tint[1], g * tint[2], 1)
        bs.inputs["Roughness"].default_value = 0.5
        return m
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])

    def tex(kind: str, colour: bool):  # noqa: ANN202
        f = next(iter(sorted(folder.glob(f"*_{kind}.jpg"))), None)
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
class Boxes:
    """Many axis-aligned (optionally z-rotated) boxes collected into one mesh object."""

    def __init__(self) -> None:
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []

    def add(self, loc: tuple, size: tuple, rot_z: float = 0.0) -> None:
        """Append a box centred at ``loc`` with full extents ``size``."""
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(rot_z), math.sin(rot_z)
        i = len(self.verts)
        for dz in (-hz, hz):
            for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
                self.verts.append((loc[0] + dx * c - dy * s, loc[1] + dx * s + dy * c, loc[2] + dz))
        self.faces += [
            (i, i + 3, i + 2, i + 1),
            (i + 4, i + 5, i + 6, i + 7),
            (i, i + 1, i + 5, i + 4),
            (i + 1, i + 2, i + 6, i + 5),
            (i + 2, i + 3, i + 7, i + 6),
            (i + 3, i, i + 4, i + 7),
        ]

    def build(self, name: str, mat: bpy.types.Material, parent=None):  # noqa: ANN001, ANN201
        """Create the mesh object (or None if empty)."""
        if not self.verts:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.update()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return link(ob, parent)


def link(o: bpy.types.Object, parent: bpy.types.Object | None) -> bpy.types.Object:
    """Parent without an inverse offset (children are authored in parent space)."""
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse.identity()
    return o


def box(name: str, loc: tuple, size: tuple, mat, parent=None, rot_z: float = 0.0):  # noqa: ANN001, ANN201
    """A single box object."""
    bx = Boxes()
    bx.add(loc, size, rot_z)
    return bx.build(name, mat, parent)


def cyl(name: str, loc: tuple, r: float, depth: float, mat, parent=None, verts: int = 40,
        bevel: float = 0.0):  # noqa: ANN001, ANN201  # fmt: skip
    """Cylinder along Z centred at ``loc``."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc)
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


def torus(name: str, loc: tuple, big: float, small: float, mat, parent=None):  # noqa: ANN001, ANN201
    """Torus in the local XY plane."""
    bpy.ops.mesh.primitive_torus_add(major_radius=big, minor_radius=small, location=loc,
                                     major_segments=32, minor_segments=10)  # fmt: skip
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return link(o, parent)


def sphere(name: str, loc: tuple, r: float, mat, parent=None, scale=(1, 1, 1)):  # noqa: ANN001, ANN201
    """UV sphere."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=12)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return link(o, parent)


def empty(name: str, loc=(0, 0, 0)) -> bpy.types.Object:  # noqa: ANN001
    """Plain empty used as a rig root."""
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- props
def key_fob(name: str, colour: str, M: dict, heading: float) -> tuple:
    """Diamond key tag + grommet + split ring + brass key (eval ``key_fob``, no number).

    Returns ``(root, identity parts)``.
    """
    root = empty(name)
    root.rotation_euler = (0, 0, heading)
    side = FOB_DIAG / math.sqrt(2)
    fob = box("diamond key fob", (0, 0, 0.022), (side, side, 0.038), M[colour + "_fob"], root,
              rot_z=math.pi / 4)  # fmt: skip
    face = box("fob inset face", (0, 0, 0.0415), (side * 0.80, side * 0.80, 0.002),
               M[colour + "_fob_face"], root, rot_z=math.pi / 4)  # fmt: skip
    tip = FOB_DIAG / 2
    torus("fob grommet", (tip - 0.075, 0, 0.044), 0.028, 0.008, M["brass"], root)
    torus("split key ring", (tip + 0.01, 0, 0.012), 0.055, 0.009, M["steel"], root)
    bow = tip + 0.12
    cyl("key bow", (bow, 0, 0.010), 0.068, 0.014, M["brass"], root)
    cyl("key bow hole", (bow - 0.025, 0, 0.012), 0.016, 0.016, M["floor_shadow"], root, verts=16)
    brass = Boxes()
    brass.add((bow + 0.08, 0, 0.010), (0.04, 0.07, 0.013))
    brass.add((bow + 0.19, 0, 0.009), (0.20, 0.045, 0.012))
    for i, t in enumerate([0.12, 0.155, 0.19, 0.225, 0.26]):
        brass.add((bow + t, -0.030, 0.009), (0.02, 0.02 + 0.01 * (i % 2), 0.010))
    brass.build("brass key blade", M["brass"], root)
    return root, [fob, face]


def door_frame(name: str, colour: str, M: dict, loc: Vector, reader: str | None) -> tuple:
    """Hollow square portal frame over a door cell; returns ``(root, identity parts)``."""
    root = empty(name, loc)
    o, t = DOOR_OUTER, DOOR_RAIL
    paint = M[colour + "_door"]
    posts, lintels, tape = Boxes(), Boxes(), Boxes()
    for dx in (-1, 1):
        for dy in (-1, 1):
            posts.add((dx * (o - t) / 2, dy * (o - t) / 2, DOOR_H / 2), (t, t, DOOR_H))
    for s in (-1, 1):
        lintels.add((0, s * (o - t) / 2, DOOR_H - t / 2), (o, t, t))
        lintels.add((s * (o - t) / 2, 0, DOOR_H - t / 2), (t, o - 2 * t, t))
        tape.add((0, s * (o - t) / 2, 0.003), (o, t * 0.9, 0.004))
        tape.add((s * (o - t) / 2, 0, 0.003), (t * 0.9, o - 2 * t, 0.004))
    parts = [
        posts.build("door posts", paint, root),
        lintels.build("door lintels", paint, root),
        tape.build("door threshold tape", paint, root),
    ]
    if reader is not None:
        # On the outer face of a post, toward the wall cell ``reader`` (n/s/e/w).
        dr, dc = STEPS[reader]
        ux, uy = dc, -dr  # world direction of that neighbour
        px = (o - t) / 2 * (ux if ux else 1)
        py = (o - t) / 2 * (uy if uy else -1)
        off = t / 2 + 0.035
        box("card reader", (px + ux * off, py + uy * off, 0.36), (0.07, 0.07, 0.11),
            M["reader"], root)  # fmt: skip
    return root, [parts[1], parts[2]]


def robot(M: dict) -> tuple:
    """Round green courier robot (diameter 0.62 cell); returns (root, socket, shell parts)."""
    root = empty("green courier robot")
    z = ROBOT_LIFT
    cyl("drive skirt", (0, 0, 0.07 + z), ROBOT_R * 0.97, 0.08, M["rubber"], root)
    shell = cyl("green body shell", (0, 0, 0.17 + z), ROBOT_R, 0.19, M["robot_green"], root,
                bevel=0.035)  # fmt: skip
    torus("bumper ring", (0, 0, 0.10 + z), ROBOT_R - 0.004, 0.022, M["rubber"], root)
    deck = cyl("top deck", (0, 0, 0.268 + z), ROBOT_R * 0.80, 0.012, M["robot_green_dark"], root)
    box("front sensor bar", (ROBOT_R * 0.78, 0, 0.23 + z), (0.07, 0.24, 0.05), M["sensor_glass"],
        root)  # fmt: skip
    sphere("lidar dome", (-0.12, 0, 0.29 + z), 0.075, M["sensor_glass"], root, scale=(1, 1, 0.6))
    box("status light", (0.13, 0, 0.276 + z), (0.05, 0.12, 0.008), M["status_led"], root)
    socket = empty("cargo socket")
    link(socket, root)
    socket.location = (0.06, 0.0, 0.276 + z)
    return root, socket, [shell, deck]


def materials(ctx: DesignContext) -> dict:
    """The eval material set (cabinets as flat Principled, see the module docstring)."""
    M = {
        "floor": pbr_floor(ctx),
        "wall": principled("charcoal powder-coated cabinet", WALL_BODY[0], WALL_BODY[1]),
        "wall_top": principled("cabinet top brushed steel", WALL_TOP[0], WALL_TOP[1]),
        "label": principled("archive label card", (0.80, 0.78, 0.70), 0.7),
        "label_ink": principled("label ink", (0.02, 0.02, 0.02), 0.6),
        "rubber": principled("black rubber", (0.018, 0.018, 0.02), 0.8),
        "steel": principled("key ring steel", (0.75, 0.76, 0.78), 0.25, 1.0),
        "brass": principled("key brass", (0.42, 0.29, 0.09), 0.38, 1.0),
        "floor_shadow": principled("floor grey", (0.35, 0.35, 0.34), 0.7),
        "reader": principled("card reader housing", (0.03, 0.03, 0.035), 0.4),
        "robot_green": principled("courier green paint", PAINT["green"], 0.5, 0.0, 0.0, 0.3),
        "robot_green_dark": principled(
            "courier deck green", tuple(c * 0.75 for c in PAINT["green"]), 0.5
        ),
        "sensor_glass": principled("smoked sensor glass", (0.015, 0.02, 0.025), 0.12, 0.2, 1.0),
        "status_led": principled("status led", (0.9, 0.95, 1.0), 0.3),
        "grout": principled("floor seam", (0.42, 0.42, 0.40), 0.8),
    }
    led = M["status_led"].node_tree.nodes["Principled BSDF"]
    led.inputs["Emission Color"].default_value = (0.7, 0.9, 1.0, 1)
    led.inputs["Emission Strength"].default_value = 3.0
    for c in ("red", "yellow", "blue"):
        # One matte paint per colour on every part that carries it (v2).
        paint = principled(
            f"{c} matte identity paint",
            tuple(v * ID_PAINT_SCALE for v in PAINT[c]),
            ID_PAINT_ROUGH,
            0.0,
            0.0,
            ID_PAINT_SPEC,
        )
        M[c + "_fob"] = M[c + "_fob_face"] = M[c + "_door"] = paint
    return M


# ---------------------------------------------------------------- scene
def cw(rc, z: float = 0.0) -> Vector:  # noqa: ANN001
    """World point of the centre of cell ``(row, col)``."""
    return Vector((rc[1] + 0.5 - G / 2, G / 2 - rc[0] - 0.5, z))


def wpx(x: float, y: float, cell_px: float, z: float = 0.0) -> Vector:
    """World point of canvas pixel ``(x, y)``."""
    return Vector((x / cell_px - G / 2, G / 2 - y / cell_px, z))


def frame_camera(tilt_deg: float) -> tuple:
    """The eval framing search: closest distance that keeps the playable area in frame."""
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam_data.sensor_width = 36
    cam = bpy.data.objects.new("camera", cam_data)
    sc.collection.objects.link(cam)
    tilt = math.radians(tilt_deg)
    half = G / 2 - 1 + 0.42
    corners = [Vector((sx * half, sy * half, z)) for sx in (-1, 1) for sy in (-1, 1)
               for z in (0.0, WALL_H)]  # fmt: skip
    for dist in [8 + 0.05 * i for i in range(600)]:
        cam.location = (0, -dist * math.sin(tilt), dist * math.cos(tilt))
        cam.rotation_euler = (tilt, 0, 0)
        cam_data.shift_y = 0
        bpy.context.view_layer.update()
        ys = [world_to_camera_view(sc, cam, v).y for v in corners]
        cam_data.shift_y = (min(ys) + max(ys) - 1) / 2
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, v) for v in corners]
        lo = min(min(q.x for q in pr), min(q.y for q in pr))
        hi = max(max(q.x for q in pr), max(q.y for q in pr))
        if lo >= 0.004 and hi <= 0.996:
            return cam, dist
    raise RuntimeError("camera framing failed")


def yaws_of(path: list[tuple[float, float]]) -> list[float]:
    """Eval robot heading: toward the next distinct position (else from the previous one)."""
    yaw, out = 0.0, []
    for i, p in enumerate(path):
        nxt = next((path[j] for j in range(i + 1, len(path)) if math.dist(path[j], p) > 1), None)
        prv = next((path[j] for j in range(i - 1, -1, -1) if math.dist(path[j], p) > 1), None)
        if nxt is not None:
            yaw = math.atan2(-(nxt[1] - p[1]), nxt[0] - p[0])
        elif prv is not None:
            yaw = math.atan2(-(p[1] - prv[1]), p[0] - prv[0])
        out.append(yaw)
    for i in range(1, len(out)):
        while out[i] - out[i - 1] > math.pi:
            out[i] -= 2 * math.pi
        while out[i] - out[i - 1] < -math.pi:
            out[i] += 2 * math.pi
    return out


def open_cell(grid: list[list[int]], r: int, c: int) -> bool:
    """True for an in-bounds open cell."""
    return 0 <= r < G and 0 <= c < G and grid[r][c] == 0


def key_heading(grid: list[list[int]], cell: list[int], occupied: set) -> float:
    """Direction the brass key lies: an open neighbour, preferring one with no item."""
    r, c = cell
    opts = [(1, 0, -math.pi / 2), (0, 1, 0.0), (0, -1, math.pi), (-1, 0, math.pi / 2)]
    free = [o for o in opts if open_cell(grid, r + o[0], c + o[1])]
    clear = [o for o in free if (r + o[0], c + o[1]) not in occupied]
    return (clear or free or opts)[0][2]


def reader_side(grid: list[list[int]], cell: list[int]) -> str | None:
    """A wall-cell side of the door cell for the card reader (eval preference n, s, e, w)."""
    r, c = cell
    for side in ("n", "s", "e", "w"):
        dr, dc = STEPS[side]
        if not open_cell(grid, r + dr, c + dc):
            return side
    return None


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: C901
    """Build the archive maze for one record."""
    rng = ctx.rng("g45")
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE_EV
    tilt = TILT_DEG + rng.uniform(-0.6, 0.6)
    cam, dist = frame_camera(tilt)
    grid = rec.scene["grid"]
    cell_px = rec.scene["cell_px"]
    M = materials(ctx)

    box("archive floor", (0, 0, -0.05), (G + 6, G + 6, 0.1), M["floor"])
    seams = Boxes()
    for i in range(1, G):
        x = i - G / 2
        seams.add((x, 0, 0.0005), (0.012, G - 2, 0.001))
        seams.add((0, x, 0.0005), (G - 2, 0.012, 0.001))
    seams.build("floor seams", M["grout"])

    body, tops, labels, ink = Boxes(), Boxes(), Boxes(), Boxes()
    label_phase = rng.randrange(4)
    n_wall = 0
    for r in range(G):
        for c in range(G):
            if not grid[r][c]:
                continue
            p = cw((r, c))
            body.add((p.x, p.y, WALL_H / 2), (1.0, 1.0, WALL_H))
            tops.add((p.x, p.y, WALL_H + 0.004), (0.96, 0.96, 0.008))
            if (r * 5 + c * 3 + label_phase) % 4 == 0 and 0 < r < G - 1 and 0 < c < G - 1:
                labels.add((p.x, p.y, WALL_H + 0.011), (0.26, 0.11, 0.006))
                ink.add((p.x, p.y + 0.012, WALL_H + 0.0145), (0.18, 0.014, 0.001))
                ink.add((p.x - 0.03, p.y - 0.018, WALL_H + 0.0145), (0.12, 0.012, 0.001))
            n_wall += 1
    body.build("archive cabinet walls", M["wall"])
    tops.build("cabinet tops", M["wall_top"])
    labels.build("label holders", M["label"])
    ink.build("label text lines", M["label_ink"])
    shelves = Boxes()
    for s in (-1, 1):
        for k in range(-5, 6, 2):
            shelves.add((s * (G / 2 + 1.1), k, 0.6), (1.2, 1.9, 1.2))
            shelves.add((k, s * (G / 2 + 1.1), 0.6), (1.9, 1.2, 1.2))
    shelves.build("archive shelf units", M["wall"])

    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors: dict = {}
    occupied = {tuple(e.attrs["cell"]) for e in rec.entities if e.kind in ("key", "door")}
    target_key = None
    for e in rec.entities:
        if e.kind == "door":
            colour = e.id.split("_", 1)[1]
            p = cw(e.attrs["cell"])
            root, parts = door_frame(f"{colour} access doorway", colour, M, p,
                                     reader_side(grid, e.attrs["cell"]))  # fmt: skip
            entity_objects[e.id] = [root]
            identity_objects[e.id] = parts
            y_l = p.y - (DOOR_OUTER - DOOR_RAIL) / 2
            anchors[e.id] = lambda f, q=(p.x, y_l, DOOR_H - DOOR_RAIL / 2): q
        elif e.kind == "key":
            colour = e.id.split("_", 1)[1]
            p = cw(e.attrs["cell"])
            heading = key_heading(grid, e.attrs["cell"], occupied - {tuple(e.attrs["cell"])})
            root, parts = key_fob(f"{colour} key", colour, M, heading)
            root.location = (p.x, p.y, 0.0)
            entity_objects[e.id] = [root]
            identity_objects[e.id] = parts
            anchors[e.id] = lambda f, q=(p.x, p.y, 0.042): q
            if e.attrs.get("target"):
                target_key = (e, root, colour)

    agent = rec.entity("agent")
    path = [(s["x"], s["y"]) for s in agent.track]
    yaws = yaws_of(path)
    root, socket, shell = robot(M)
    for i, (x, y) in enumerate(path):
        root.location = wpx(x, y, cell_px)
        root.rotation_euler = (0, 0, yaws[i])
        root.keyframe_insert("location", frame=i + 1)
        root.keyframe_insert("rotation_euler", frame=i + 1)
    entity_objects["agent"] = [root]
    identity_objects["agent"] = shell
    deck_z = 0.276 + ROBOT_LIFT
    anchors["agent"] = lambda f: tuple(wpx(*path[f], cell_px, deck_z))

    visible_key = [True] * rec.frames
    if target_key is not None:
        e, kroot, colour = target_key
        visible_key = [bool(s.get("visible", True)) for s in e.track]
        pickup = visible_key.index(False) if False in visible_key else None
        if pickup is not None:
            carried, _ = key_fob(f"carried {colour} key", colour, M, 0.0)
            carried.scale = (0.52, 0.52, 0.52)
            link(carried, socket)
            carried.location = (0, 0, 0)
            for ob, before in ((kroot, True), (carried, False)):
                for child in [ob, *ob.children_recursive]:
                    for f, hide in ((1, not before), (pickup + 1, before)):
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

    # Lighting: overhead soft panel, weak angled sun, HDRI fill (eval values, jittered).
    # v2: the eval panel (0, -1, 11), 16 wide, 2000 W, scaled about the maze centre by
    # PANEL_DISTANCE: same direction, angular size and radiance seen from the centre.
    k = PANEL_DISTANCE
    bpy.ops.object.light_add(type="AREA", location=(0, -1.0 * k, 11 * k))
    panel = bpy.context.object
    panel.data.shape = "SQUARE"
    panel.data.size = 16 * k
    panel.data.energy = jitter(rng, 2000, 0.10) * k * k
    panel.rotation_euler = (math.radians(-5), 0, 0)
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 10), rotation=(
        math.radians(28), math.radians(-14), math.radians(20 + rng.uniform(-8, 8))))  # fmt: skip
    sun = bpy.context.object
    sun.data.energy = jitter(rng, 0.9, 0.15)
    sun.data.angle = math.radians(12)
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.35
    hdri = next(
        (ctx.assets / "hdri" / h for h in ("storeroom_2k.hdr", "art_studio_2k.hdr")
         if (ctx.assets / "hdri" / h).exists()), None)  # fmt: skip
    if hdri is not None:
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    bpy.context.view_layer.update()

    def state_key(f: int) -> str:
        x, y = path[f]
        return f"{x:.2f},{y:.2f},{yaws[f]:.3f},{visible_key[f]}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": "G-45-S1",
            "eval_builder": "vbvr-realignment/scripts/g45_rerender/scene.py",
            "camera_distance": round(dist, 3),
            "tilt_deg": round(tilt, 3),
            "wall_cells": n_wall,
            "hdri": hdri.name if hdri is not None else None,
            "identity_entities": list(identity_objects),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "panel_distance": PANEL_DISTANCE,
            "id_paint": [ID_PAINT_SCALE, ID_PAINT_ROUGH, ID_PAINT_SPEC],
        },
        state_key=state_key,
        identity_objects=identity_objects,
    )
