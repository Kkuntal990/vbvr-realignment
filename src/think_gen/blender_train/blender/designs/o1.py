"""O-1 training design (new): two coloured globe lamps feeding a light-mixing lamp house.

Scene. A physics demonstration bench in a darkened lecture prep room. On the bench stands a
black powder-coated lamp house (a light-mixing box): its front panel carries a white
enamelled bezel around a smoked-acrylic window (the "mixing zone"), with corner screws, a
carry handle, louvred vents and rubber feet. On each side of the box a frosted coloured
globe lamp is screwed into a bakelite socket with a brass collar, held on a steel bracket
beside a flanged port in the box wall, its cable running down to a dimmer pack on the
bench. Inside the box a motorised iris shutter behind each port opens step by step; the box
is an integrating chamber, so the window fills evenly with the mixture of both lamps'
light. Around it: the dimmer pack, a lab notebook and pencil, a coiled extension lead and a
closed carton of spare lamps; a blackout curtain behind the bench. Front perspective camera
a little above the bench; Standard view.

Three concepts considered (physical plausibility first):

1. **Two gelled spotlights on stands lighting a framed screen** (the seed's "lamps on a
   screen"). The source shows both lights lit from frame 0 while the zone is still black.
   A spotlight aimed at the screen lights it as soon as it is on; gating it with a douser
   or louvre shutter also hides its lens, and dimming it from zero leaves the first frame
   without lit lamps. It is also O-16's object class (theatre spotlights). Rejected.
2. **Two torches with coloured cellophane on a white card.** Same contradiction (the card
   is lit when the torch is on; a torch switches, it does not fade), and an unlit torch's
   cellophane is unreadable. Rejected.
3. **Globe lamps feeding a light-mixing lamp house - chosen.** A bare globe lamp glows in
   every direction, so it is seen lit from frame 0 while its light reaches the window only
   through the port shutter; an integrating box turns a shutter opening into an even,
   gradual brightening of the window. Every visible fact of the source holds physically:
   lamps constant, zone black at first and filling uniformly, white border, black
   surroundings. The lamps sit behind the plane of the front panel, so they cannot light
   the window from outside.

**How the copied result is shown (task rule, stated, not physics):** the window's emission
on each frame is the record's fill colour (``result * t`` in sRGB, ``t`` the source ramp),
copied from ``parameters.result``; light adds in linear radiance, which would give a darker,
differently hued mixture (checked by ``scripts/blender_train/o1_mix_check.py``: rendered
window against the rule and against the physical sum). Each globe emits its own source
colour at the source's lamp level (gain 0.85, hotter at the centre), so each globe shows
its source light as the generator draws it (a "black/dark" light, max channel under 50,
glows faintly), and a point light inside each throws its coloured spill on the bench and
the box sides.

Sibling distinction: O-16 (In-Domain sibling) is coloured spotlight pools moving on a
theatre stage, top-down; here nothing moves, the objects are lamps and a lamp house on a
lab bench, seen from the front. Separation rule (Out-of-Domain cards compared): O-2 (paint
dollops on palette paper with a bordered mixing rectangle and a palette knife - the near
twin: no paint, paper, palette or knife here), G-136 (taped loops and LEGO on a bench),
O-54 (water-level interlock), G-273 (glass density tanks), O-11 (painting studio); none
uses lamps or a lamp house. O-37 (In-Domain footlights on a service rail) is a row of
stage lamps, not globe lamps on a box.
"""

from __future__ import annotations

import json
import math

import bpy
import render_designs as b
import stage as st
from kits import annulus
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, constant_keys, jitter
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-1"
VERSION = "o1-v3"
S = 0.006  # world units (dm) per canvas px: the 250 px zone is a 15 cm window
WIN_C = 1.1  # window centre height above the bench (z); canvas y = 512 maps here
BOX_HALF_W, BOX_HALF_D, BOX_H = 1.3, 0.8, 2.15
FEET = 0.05
BEZEL_OUT, BEZEL_IN = 0.75, 0.675  # half sizes of the white bezel (outer, inner)
LAMP_R = 0.5  # frosted globe radius (a G100 globe)
# Globe emission = lin(light colour) * LAMP_GAIN, from HOT x at the centre facing the camera
# to (2 - HOT) x at the rim (a lit frosted globe has a hot centre). The gain puts the globe
# at the source's own lamp level (the generator draws a light at 0.926 of its colour) so a
# globe stays as far from the window's mixture as the record says: o1-probe2 used 2.2 to
# make the globes look brighter and three of eight clips failed identity (a globe within
# 15-23 RGB of the mixture when the other light is dark); over all 10,000 parameter sets
# gain 1.0 leaves 46 lamp / window pairs under 25 RGB that the record keeps apart, 0.85
# none. "Lit" comes from the hot centre, the spill and the dark room, not from the gain.
LAMP_GAIN = 0.85
HOT = 1.15
SPILL_W = 450.0  # point light inside a globe, per unit of linear colour (max channel)
ELEVATION = 14.0
LENS = 45.0
PROMPT_RULES = [
    ("two colored light sources", "two colored lamps"),
    ("mixing zone", "mixing window"),
]


def front(q: tuple[float, float]) -> tuple[float, float]:
    """Canvas px -> (x, z) on the box's front plane."""
    return ((q[0] - 512) * S, WIN_C + (512 - q[1]) * S)


def lin(c: list[int]) -> tuple[float, float, float]:
    """sRGB 0-255 -> linear 0-1."""
    out = []
    for v in c[:3]:
        v = v / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def natural_prompt(text: str) -> str:
    """v8 prompt with the design's vocabulary (every rule must match; RGB fields untouched)."""
    for old, new in PROMPT_RULES:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


def _clear(mat) -> tuple:
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    for n in list(nodes):
        if n.type != "OUTPUT_MATERIAL":
            nodes.remove(n)
    return mat.node_tree.nodes, mat.node_tree.links, out


def globe_material(name: str, light: list[int]):
    """Frosted coloured glass lit from inside: emission of the light colour plus a sheen."""
    mat = bpy.data.materials.new(name)
    nodes, links, out = _clear(mat)
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*[v * LAMP_GAIN for v in lin(light)], 1.0)
    facing = nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    hot = nodes.new("ShaderNodeMapRange")
    hot.clamp = True
    hot.inputs["From Min"].default_value = 0.0
    hot.inputs["From Max"].default_value = 1.0
    hot.inputs["To Min"].default_value = HOT
    hot.inputs["To Max"].default_value = 2.0 - HOT
    links.new(facing.outputs["Facing"], hot.inputs["Value"])
    links.new(hot.outputs["Result"], emit.inputs["Strength"])
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.35
    gloss.inputs["Color"].default_value = (0.04, 0.04, 0.04, 1.0)
    add = nodes.new("ShaderNodeAddShader")
    links.new(emit.outputs[0], add.inputs[0])
    links.new(gloss.outputs[0], add.inputs[1])
    links.new(add.outputs[0], out.inputs["Surface"])
    return mat


def window_material(rec: TaskRecord):
    """Smoked acrylic in front of the integrating box: dark gloss plus the keyed fill light."""
    mat = bpy.data.materials.new("O-1 lamp house window")
    nodes, links, out = _clear(mat)
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    fill = rec.entity("zone_fill")
    for f in range(rec.frames):
        c = fill.state(f).get("color", list(fill.color))
        emit.inputs["Color"].default_value = (*lin(c), 1.0)
        emit.inputs["Color"].keyframe_insert("default_value", frame=f + 1)
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.08
    gloss.inputs["Color"].default_value = (0.05, 0.05, 0.055, 1.0)
    add = nodes.new("ShaderNodeAddShader")
    links.new(emit.outputs[0], add.inputs[0])
    links.new(gloss.outputs[0], add.inputs[1])
    links.new(add.outputs[0], out.inputs["Surface"])
    ad = mat.node_tree.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    return mat


# ----------------------------------------------------------------------------- objects


def lamp_house(m: dict) -> dict:
    """The light-mixing box; returns its window and bezel objects."""
    shell = b.mat("O-1 black powder-coated steel", (30, 31, 33), 0.55, noise=0.08)
    enamel = b.mat("O-1 white enamel bezel", (236, 234, 226), 0.3)
    y0 = -BOX_HALF_D
    b.box(
        "Lamp house body",
        (0, 0, FEET + BOX_H / 2),
        (2 * BOX_HALF_W, 2 * BOX_HALF_D, BOX_H),
        shell,
        bevel=0.04,
    )
    b.box(
        "Lamp house front panel",
        (0, y0 - 0.012, FEET + BOX_H / 2),
        (2 * BOX_HALF_W - 0.12, 0.024, BOX_H - 0.12),
        shell,
        bevel=0.01,
    )
    # White bezel: four bars around the window, proud of the panel.
    t = BEZEL_OUT - BEZEL_IN
    yb = y0 - 0.034
    bars = []
    for cx, cz, w, h in (
        (0, BEZEL_OUT - t / 2, 2 * BEZEL_OUT, t),
        (0, -BEZEL_OUT + t / 2, 2 * BEZEL_OUT, t),
        (BEZEL_OUT - t / 2, 0, t, 2 * BEZEL_IN),
        (-BEZEL_OUT + t / 2, 0, t, 2 * BEZEL_IN),
    ):
        bars.append(
            b.box("Window bezel bar", (cx, yb, WIN_C + cz), (w, 0.024, h), enamel, bevel=0.006)
        )
    window = b.mesh(
        "Smoked acrylic mixing window",
        [
            (-BEZEL_IN, yb + 0.006, WIN_C - BEZEL_IN),
            (BEZEL_IN, yb + 0.006, WIN_C - BEZEL_IN),
            (BEZEL_IN, yb + 0.006, WIN_C + BEZEL_IN),
            (-BEZEL_IN, yb + 0.006, WIN_C + BEZEL_IN),
        ],
        [[0, 1, 2, 3]],
        None,
    )
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (BOX_HALF_W - 0.14), FEET + BOX_H / 2 + sz * (BOX_H / 2 - 0.14)
            b.cyl(
                "Front panel screw",
                (x, y0 - 0.026, z),
                0.03,
                0.012,
                m["steel"],
                axis="Y",
                vertices=16,
            )
        # Flanged port in each side wall, dark inside (the shutter behind it).
        b.cyl(
            "Side port flange", (sx * (BOX_HALF_W + 0.01), 0, WIN_C), 0.42, 0.03, m["alu"], axis="X"
        )
        b.cyl(
            "Side port opening",
            (sx * (BOX_HALF_W + 0.022), 0, WIN_C),
            0.34,
            0.01,
            b.mat("O-1 port interior", (8, 8, 9), 0.9),
            axis="X",
        )
        for x in (-0.9, 0.9):
            b.cyl("Rubber foot", (x, sx * 0.55, FEET / 2), 0.09, FEET, m["black"], vertices=16)
    for sx in (-1, 1):
        # Light-tight collar from each side port out towards its globe, so the light path
        # from lamp to box reads from the front.
        collar = annulus("Side port collar", 0.36, 0.42, 0.0, 0.14, shell, n=48)
        collar.rotation_euler.y = sx * math.pi / 2
        collar.location = (sx * BOX_HALF_W, 0.0, WIN_C)
    for i in range(7):
        b.box(
            "Vent louvre",
            (-0.6 + 0.2 * i, 0.2, FEET + BOX_H + 0.008),
            (0.12, 0.7, 0.016),
            m["black_ptd"],
            bevel=0.004,
        )
    for sx in (-1, 1):
        b.box(
            "Handle post",
            (sx * 0.55, -0.2, FEET + BOX_H + 0.12),
            (0.06, 0.06, 0.24),
            m["steel"],
            bevel=0.01,
        )
    b.cyl("Carry handle grip", (0, -0.2, FEET + BOX_H + 0.25), 0.045, 1.16, m["black"], axis="X")
    return {"window": window, "bezel": bars}


def globe_lamp(name: str, side: int, light: list[int], m: dict):
    """A frosted globe lamp in a bakelite socket on a steel bracket; returns the globe."""
    cx = side * 327.5 * S  # source light centres at canvas x 184 / 839
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=64, ring_count=32, radius=LAMP_R, location=(cx, 0.0, WIN_C)
    )
    globe = bpy.context.object
    for p in globe.data.polygons:
        p.use_smooth = True
    b.finish(globe, f"{name} frosted globe", globe_material(f"O-1 globe {name}", light))
    globe.visible_shadow = False
    glass = b.mat("O-1 lamp neck glass", (200, 200, 196), 0.2, transmission=0.6)
    neck = b.cyl(
        f"{name} globe neck", (cx + side * (LAMP_R + 0.06), 0, WIN_C), 0.17, 0.2, glass, axis="X"
    )
    neck.visible_shadow = False
    b.cyl(
        f"{name} brass screw base",
        (cx + side * (LAMP_R + 0.2), 0, WIN_C),
        0.14,
        0.14,
        m["brass"],
        axis="X",
    )
    bakelite = b.mat("O-1 bakelite socket", (34, 26, 22), 0.35)
    xs = cx + side * (LAMP_R + 0.45)
    b.cyl(f"{name} bakelite socket", (xs, 0, WIN_C), 0.19, 0.38, bakelite, axis="X")
    b.cyl(f"{name} socket switch knob", (xs, 0, WIN_C + 0.22), 0.04, 0.08, m["brass"])
    # Bracket: down from the socket, then along the bench side of the box wall.
    zb = WIN_C - LAMP_R - 0.14
    b.box(
        f"{name} socket bracket",
        (xs, 0, (WIN_C - 0.19 + zb) / 2),
        (0.06, 0.16, WIN_C - 0.19 - zb),
        m["steel"],
        bevel=0.008,
    )
    x_in = side * BOX_HALF_W
    b.box(
        f"{name} bracket arm",
        ((xs + x_in) / 2, 0, zb),
        (abs(xs - x_in), 0.16, 0.05),
        m["steel"],
        bevel=0.008,
    )
    # Cable from the socket's outer end down to the bench and back towards the dimmer.
    xe = xs + side * 0.19
    b.tube(
        f"{name} lamp cable",
        [
            (xe, 0, WIN_C),
            (xe + side * 0.25, 0.05, WIN_C - 0.3),
            (xe + side * 0.35, 0.3, 0.03),
            (xe + side * 0.2, 1.6, 0.03),
            (side * 1.0, 2.4, 0.03),
        ],
        0.03,
        m["black"],
    )
    # Spill: a small coloured light inside the globe (the globe casts no shadow of it).
    c = lin(light)
    peak = max(c)
    if peak > 1e-4:
        dat = bpy.data.lights.new(f"{name} globe spill", "POINT")
        dat.color = tuple(v / peak for v in c)
        dat.energy = SPILL_W * peak
        dat.shadow_soft_size = LAMP_R * 0.8
        ob = bpy.data.objects.new(f"{name} globe spill", dat)
        bpy.context.collection.objects.link(ob)
        ob.location = (cx, 0.0, WIN_C)
    return globe


def curtain(y: float, m: dict) -> None:
    """Blackout curtain behind the bench: a pleated drape from a rail."""
    cloth = b.mat("O-1 blackout curtain", (22, 22, 26), 0.95, noise=0.2)
    n, w, h, z0 = 160, 16.0, 9.0, -st.TABLE_H
    verts, faces = [], []
    for j, z in enumerate((z0, z0 + h)):
        for i in range(n + 1):
            x = -w / 2 + w * i / n
            verts.append((x, y + 0.12 * math.sin(i * 0.9), z))
    for i in range(n):
        faces.append((i, i + 1, n + 2 + i, n + 1 + i))
    b.mesh("Blackout curtain", verts, faces, cloth)
    b.cyl("Curtain rail", (0, y - 0.1, z0 + h + 0.05), 0.05, w, m["steel"], axis="X")


def prop_dimmer(at, yaw, m):
    root = b.root("Lamp dimmer pack", (*at, 0.0))
    root.rotation_euler.z = yaw
    b.box("Dimmer case", (0, 0, 0.3), (1.5, 1.0, 0.6), m["cream_ptd"], root, bevel=0.04)
    b.box(
        "Dimmer front plate", (0, -0.505, 0.3), (1.36, 0.01, 0.48), m["black_ptd"], root, bevel=0.0
    )
    for x in (-0.38, 0.38):
        b.cyl("Dimmer knob", (x, -0.56, 0.32), 0.13, 0.1, m["black"], root, axis="Y")
        b.box(
            "Dimmer knob pointer",
            (x, -0.615, 0.4),
            (0.02, 0.01, 0.08),
            m["paperwhite"],
            root,
            bevel=0,
        )
    b.box("Dimmer mains switch", (0, -0.52, 0.12), (0.12, 0.04, 0.08), m["red"], root, bevel=0.01)
    for x in (-0.6, 0.6):
        b.box("Dimmer foot", (x, 0, 0.01), (0.12, 0.8, 0.02), m["black"], root, bevel=0)
    return root


def prop_notebook(at, yaw, m):
    root = b.root("Lab notebook and pencil", (*at, 0.0))
    root.rotation_euler.z = yaw
    cover = b.mat("O-1 notebook cover", (96, 40, 34), 0.6)
    b.box("Notebook cover", (0, 0, 0.035), (1.5, 2.05, 0.07), cover, root, bevel=0.012)
    b.box("Notebook page block", (0.02, 0, 0.04), (1.44, 2.0, 0.06), m["paperwhite"], root, bevel=0)
    b.box("Notebook elastic band", (0.45, 0, 0.072), (0.04, 2.07, 0.006), m["black"], root, bevel=0)
    pencil = b.mat("O-1 pencil lacquer", (214, 168, 36), 0.4)
    p = b.cyl("Pencil body", (-0.15, -0.2, 0.11), 0.03, 1.4, pencil, root, axis="X", vertices=6)
    p.rotation_euler.z = 0.5
    return root


def prop_cable_reel(at, m):
    root = b.root("Coiled extension lead", (*at, 0.0))
    for i in range(5):
        b.torus(
            "Coiled lead turn", (0, 0, 0.04 + 0.05 * i), 0.42 - 0.01 * i, 0.035, m["black"], root
        )
    b.box(
        "Extension socket block", (0.75, 0.1, 0.09), (0.5, 0.26, 0.18), m["white"], root, bevel=0.03
    )
    return root


def prop_lamp_carton(at, yaw, m):
    root = b.root("Carton of spare lamps", (*at, 0.0))
    root.rotation_euler.z = yaw
    b.box("Lamp carton", (0, 0, 0.6), (1.2, 1.2, 1.2), m["kraft"], root, bevel=0.015)
    b.box("Carton tape strip", (0, 0, 1.202), (0.25, 1.21, 0.004), m["card"], root, bevel=0)
    return root


def fit_camera(cam, target: Vector, direction: Vector, pts: list, margin: float) -> None:
    """Move the camera along ``direction`` until every point projects inside the margin."""
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene

    def inside(dist: float) -> bool:
        cam.location = target + direction * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if v.z <= 0 or not (margin <= v.x <= 1 - margin and margin <= v.y <= 1 - margin):
                return False
        return True

    lo, hi = 2.0, 80.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if inside(mid):
            hi = mid
        else:
            lo = mid
    inside(hi)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    rng = ctx.rng("o1")
    scene = bpy.context.scene
    m = st.mats()
    st.room(m, "tile", (48, 48, 52), 9.0, None, 20.0, False)
    st.bench(m, size=(13.0, 7.0), top="maple", frame="walnut")
    curtain(3.9, m)
    house = lamp_house(m)
    house["window"].data.materials.append(window_material(rec))
    lamps = {}
    for eid, side in (("lamp_left", -1), ("lamp_right", 1)):
        light = rec.entity(eid).attrs["light"]
        lamps[eid] = globe_lamp(eid, side, light, m)

    # Props on the bench, clear of the lamps, cables and the box (fixed slots, jittered).
    prop_dimmer((-0.6 + rng.uniform(-0.2, 0.2), 2.2), rng.uniform(-0.2, 0.2), m)
    prop_notebook((4.2 + rng.uniform(-0.2, 0.2), -1.4), rng.uniform(-0.4, 0.4), m)
    prop_cable_reel((-4.3 + rng.uniform(-0.2, 0.2), -1.2), m)
    prop_lamp_carton((4.4, 1.7 + rng.uniform(-0.2, 0.2)), rng.uniform(-0.3, 0.3), m)

    # A darkened room: dim studio, one softbox over the bench in front of the box.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.07, 0.1))
    b.area("Close-up softbox", (0.0, -2.5, 7.5), jitter(rng, 300.0, 0.1), 4.0, (0, -0.8, 1.1))
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # Camera: front, a little above the bench; lamps, box and a strip of bench in frame.
    az = math.radians(-90.0 + rng.uniform(-5.0, 5.0))
    el = math.radians(ELEVATION + rng.uniform(-2.0, 2.0))
    target = Vector((0.0, 0.0, WIN_C * 0.92))
    direction = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    cam = b.camera(tuple(target + direction * 10.0), tuple(target), LENS)
    cam.data.sensor_width = 36.0
    reach = 327.5 * S + LAMP_R + 0.85
    pts = [Vector((sx * reach, 0.0, z)) for sx in (-1, 1) for z in (0.0, FEET + BOX_H + 0.45)]
    pts += [Vector((sx * reach, -1.6, 0.0)) for sx in (-1, 1)]
    fit_camera(cam, target, direction, pts, 0.03)
    constant_keys()

    yb = -BOX_HALF_D - 0.034
    lamp_xy = {"lamp_left": -327.5 * S, "lamp_right": 327.5 * S}
    anchors = {eid: (lambda f, x=x: (x, -LAMP_R * 0.6, WIN_C)) for eid, x in lamp_xy.items()}
    anchors["zone_fill"] = lambda f: (0.0, yb + 0.006, WIN_C)
    t = BEZEL_OUT - BEZEL_IN
    anchors["zone_border"] = lambda f: (0.0, yb - 0.012, WIN_C + BEZEL_OUT - t / 2)
    fill = rec.entity("zone_fill")
    return Built(
        camera=cam,
        entity_objects={
            "zone_fill": [house["window"]],
            "lamp_left": [lamps["lamp_left"]],
            "lamp_right": [lamps["lamp_right"]],
            "zone_border": house["bezel"],
        },
        anchors=anchors,
        prompt=natural_prompt(rec.prompt),
        # Only the window's fill changes between frames.
        state_key=lambda f: json.dumps(fill.state(f).get("color")),
        audit={
            "identity_entities": ["lamp_left", "lamp_right", "zone_fill"],
            # 251 / 10,000 clips have two lights under 25 RGB apart (G-9 / G-51 precedent):
            # a pair the record puts that close cannot be asked to render further apart.
            "identity_record_sep": True,
            "view_transform": "Standard",
            "result_rgb_copied": list(rec.answer["result"]),
            "lamp_gain": LAMP_GAIN,
            "lights": {e: rec.entity(e).attrs["light"] for e in ("lamp_left", "lamp_right")},
        },
    )
