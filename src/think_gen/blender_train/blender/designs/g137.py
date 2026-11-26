"""G-137 training design (new, no eval card): a screen-printing proof under a registration laser.

Concepts considered (plan section 6.3; the seed was "printmaking overlays"):

1. **Screen-print proof on a printing table (chosen).** A proof sheet of printmaking paper
   lies on the print bed; the two source shapes are two layers of transparent ink printed
   one over the other (``shape_a`` first, as the source draws it), so where they overlap
   the inks multiply into a darker third colour, exactly the physics of overprinting
   transparent inks. Nothing moves: the outline is the red line of a registration laser on
   a tripod at the back of the table, present (dark) from frame 0 and fading in as the
   source's line does. Physically plausible: printed ink cannot move or deform, and a laser
   projector can draw any closed outline on the paper.
2. **Coloured acetate overlays on a light table** (literal "printmaking overlays": colour
   separations on film). Rejected by the separation rule: two translucent cut sheets
   overlapping on a flat surface is the Out-of-Domain G-250 design (acrylic circle templates
   on paper, "Quilting template overlap").
3. **Two coloured stage-light pools overlapping on a floor.** Physically fine (additive
   light), but it is the Out-of-Domain G-136 design ("Two-gobo stage lighting check") and
   the overlap of light is additive (brighter), not the source's darker overlap. Rejected.

Separation check (cards.json, Out-of-Domain): G-136 (workshop bench, LEGO bricks inside two
taped loops), G-250 (translucent acrylic circle templates on beige paper, red fill), O-2
(artist pigment mixing in jars), O-11 (painting studio canvases), G-140 (hanging canvas),
G-221 (framed canvas painting). This design uses its own place (a screen-printing table:
grey print bed, raised screen with hinge clamps, squeegee, ink tubs, palette knife, paper
stack, masking tape, tripod laser) and its own task objects (ink layers on a paper proof);
no eval environment or kit.

Geometry: the two shapes are printed as the record draws them, up to one similarity per
clip: the bounding box of their union is centred on the proof and scaled to ``UNION_WORLD``
world units (x right, canvas y down -> world y back), so every vertex, the intersection and
the line are the record's. A fixed canvas-to-paper scale was rejected: the smallest
intersection is 64.6 px long (of 1,024), under the 24 px verifier floor at any framing that
also shows the table; relative to the union of the two shapes it is never under 13.6 %
(10,000 clips), so the per-clip scale keeps every intersection about 30 px or more at 512^2
(g137-probe2/3 framing: the camera holds the whole print bed and its props).

Probe history: probe 1 framed the proof alone (8/8, but the shop barely showed) and
declared colour identity (relabel control blind on 3 of 8 near-hue pairs); probe 2 widened
the framing to the bed, added ink mottle and a paper stack; probe 3 replaced a balled rag
(read as a pebble) by a masking-tape roll. The ink colour is the parameter colour at a constant ink density
``INK_ALPHA`` on white paper (the source's per-shape alpha is random and not in the
parameters, see the adapter); the overlap is the product of the two inks in linear light.
No colour identity is declared: colour is not task state (random parameter colours), the
overlap is darker than both inks by construction, and the verifier's relabel control was
blind on near-hue ink pairs in g137-probe1 (3 of 8 clips).

Timing: the laser line is hidden through frame 6 and fades in linearly to full on frame 23
(record states ``alpha``), then holds; first frame is answer-blind (no line anywhere).
"""

from __future__ import annotations

import json
import math

try:
    import bpy
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
except ImportError:  # outside Blender: tests import the pure helpers and constants
    bpy = None

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-137"
VERSION = "g137-v1"
UNION_WORLD = 8.6  # world size of the larger side of the two shapes' union
SHEET = 10.4  # proof sheet side
BED = (16.0, 12.6, 0.14)  # print bed (w, d, h) on the table
PAPER_Z = BED[2] + 0.02  # top of the paper
INK_DZ = 0.0025  # ink film steps: shape_a, shape_b, overlap
LINE_R = 0.05  # laser line half-width (world); source 7 px = 0.062 full width
LINE_Z = PAPER_Z + 4 * INK_DZ + 0.004
INK_ALPHA = 0.62
PAPER_RGB = (246, 244, 236)
LASER_RGB = (255, 24, 12)
LASER_EMISSION = 7.0
EXPOSURE_EV = -1.0
CAM_ELEV, CAM_AZIM, CAM_LENS = 58.0, -8.0, 50.0
FRAME_MARGIN = 0.03
# The camera contains the proof and the props on the bed (probe 1 framed the proof alone:
# too little of the print shop showed).
FIT_BOX = (-7.0, 7.0, -5.9, 6.9)  # world x0, x1, y0, y1
PROMPT_RULES = [
    (
        "The scene shows two translucent shapes that partially overlap.",
        "A screen-printing proof lies on the print bed: two shapes printed in translucent "
        "inks partially overlap on the paper.",
    ),
    (
        "with a red line.",
        "with the red line of the registration laser beside the table.",
    ),
]


def lin(v: float) -> float:
    """sRGB channel (0-255) -> linear (0-1)."""
    c = v / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb(v: float) -> int:
    """Linear (0-1) -> sRGB channel (0-255)."""
    c = 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
    return int(round(max(0.0, min(1.0, c)) * 255))


def ink(color: tuple) -> tuple[int, int, int]:
    """Displayed colour of a transparent ink of ``color`` at INK_ALPHA on white paper."""
    return tuple(int(round(255 + INK_ALPHA * (c - 255))) for c in color)  # type: ignore[return-value]


def overprint(a: tuple, b_: tuple) -> tuple[int, int, int]:
    """Two transparent inks over each other: the product of their transmittances."""
    return tuple(srgb(lin(x) * lin(y)) for x, y in zip(a, b_))  # type: ignore[return-value]


def on_paper(rgb: tuple) -> tuple[int, int, int]:
    """An ink film seen on the cream proof paper (paper reflectance x ink)."""
    return tuple(srgb(lin(x) * lin(p) / lin(255)) for x, p in zip(rgb, PAPER_RGB))  # type: ignore[return-value]


def canvas_points(e) -> list[tuple[float, float]]:  # noqa: ANN001
    """Canvas outline of a record polygon entity."""
    s = e.track[0]
    return [(s["x"] + px, s["y"] + py) for px, py in e.geom.params["points"]]


def placement(rec: TaskRecord) -> tuple[float, float, float]:
    """(centre x, centre y, world units per px): the shapes' union centred and scaled."""
    pts = canvas_points(rec.entity("shape_a")) + canvas_points(rec.entity("shape_b"))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, UNION_WORLD / span


def world_xy(x: float, y: float, place: tuple[float, float, float]) -> tuple[float, float]:
    """Canvas px -> world xy on the proof (union centre at the origin)."""
    cx, cy, s = place
    return ((x - cx) * s, (cy - y) * s)


def entity_points(e, place) -> list[tuple[float, float]]:  # noqa: ANN001
    """World outline of a record polygon entity."""
    return [world_xy(x, y, place) for x, y in canvas_points(e)]


def film(name: str, pts: list[tuple[float, float]], z0: float, z1: float, material):  # noqa: ANN001, ANN201
    """A flat closed film (convex outline, any winding), top face up."""
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))  # fmt: skip
    if area < 0:
        pts = pts[::-1]
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return b.mesh(name, verts, faces, material)


def ink_material(name: str, rgb: tuple):  # noqa: ANN201
    """Matte printed ink: faint mottle where the squeegee laid it down unevenly (up to 6 %
    darker) and the tooth of the screen mesh (unique name per colour)."""
    m = b.mat(f"{name} {tuple(rgb)}", tuple(rgb), 0.58, noise=0.05)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 9.0
    tex.inputs["Detail"].default_value = 4.0
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = b.rgba(tuple(int(v * 0.94) for v in rgb))
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = b.rgba(tuple(rgb))
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return m


def laser_material(alpha_by_frame: list[float]):  # noqa: ANN201
    """Red laser light on paper: emission mixed with transparency, keyed per frame."""
    m = bpy.data.materials.new("Registration laser line")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = b.rgba(LASER_RGB)
    emit.inputs["Strength"].default_value = LASER_EMISSION
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(emit.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    for f, a in enumerate(alpha_by_frame):
        mix.inputs[0].default_value = float(a)
        mix.inputs[0].keyframe_insert("default_value", frame=f + 1)
    return m


def set_visible(ob, on: bool, frame: int) -> None:  # noqa: ANN001
    """Keyed render/viewport visibility from ``frame`` (1-based) on."""
    ob.hide_render = not on
    ob.hide_viewport = not on
    ob.keyframe_insert("hide_render", frame=frame)
    ob.keyframe_insert("hide_viewport", frame=frame)


def laser_line(pts: list[tuple[float, float]], alphas: list[float], visible: list[bool]):  # noqa: ANN201
    """A closed flat ribbon of laser light along the outline (curve with a flat bevel)."""
    cu = bpy.data.curves.new("Registration laser outline", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 1
    cu.bevel_depth = LINE_R
    cu.bevel_resolution = 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y) in zip(sp.points, pts):
        p.co = (x, y, 0.0, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new("Registration laser outline", cu)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(laser_material(alphas))
    # A flat ribbon of light on the paper, not a rod: the round bevel is squashed in z.
    ob.location = (0.0, 0.0, LINE_Z)
    ob.scale = (1.0, 1.0, 0.12)
    prev = None
    for f, v in enumerate(visible):
        if v != prev:
            set_visible(ob, v, f + 1)
            prev = v
    return ob


def print_table(m: dict, rng) -> list:  # noqa: ANN001
    """Room, table, print bed, proof paper and the screen-printing props.

    Props sit outside the image area (|x|, |y| <= 4.6 world units) and its line of sight.
    """
    st.room(m, "ply", (204, 198, 186), 9.5, -14.0, 22.0, floor_z=-st.TABLE_H)
    st.bench(m, size=(23.0, 15.0), top="walnut", frame="walnut")
    bed = b.mat("Print bed laminate", (88, 92, 96), 0.55, noise=0.05)
    b.box("Print bed", (0, 0.2, BED[2] / 2), BED, bed, bevel=0.03)
    paper = b.mat("Proof paper", PAPER_RGB, 0.9, noise=0.08)
    b.box("Proof sheet", (0, 0, BED[2] + 0.01), (SHEET, SHEET, 0.02), paper, bevel=0.004)
    tape = b.mat("Masking tape", (214, 196, 150), 0.8, noise=0.1)
    for sx in (-1, 1):
        b.box("Masking tape tab", (sx * (SHEET / 2 - 0.15), -SHEET / 2 + 0.25, PAPER_Z + 0.003),
              (0.9, 0.32, 0.01), tape, bevel=0.002)  # fmt: skip
    # Raised screen on hinge clamps along the back edge of the bed.
    wood = m["maple"]
    hinge_y = 0.2 + BED[2] / 2 + BED[1] / 2 - 0.3
    frame = b.root("Raised printing screen")
    fw, fh, bar = 12.0, 9.6, 0.42
    for x, y, w, h in ((0, bar / 2, fw, bar), (0, fh - bar / 2, fw, bar),
                       (-fw / 2 + bar / 2, fh / 2, bar, fh), (fw / 2 - bar / 2, fh / 2, bar, fh)):
        b.box("Screen frame bar", (x, y, 0), (w, h, 0.32), wood, frame, bevel=0.02)  # fmt: skip
    mesh_mat = b.mat("Screen mesh with stencil", (190, 176, 96), 0.7, noise=0.05)
    b.box("Screen mesh", (0, fh / 2, 0.12), (fw - 2 * bar, fh - 2 * bar, 0.01), mesh_mat, frame,
          bevel=0)  # fmt: skip
    frame.location = (0, hinge_y, BED[2] + 0.2)
    frame.rotation_euler = (math.radians(72), 0, 0)
    for sx in (-3.6, 3.6):
        b.box("Hinge clamp body", (sx, hinge_y - 0.1, BED[2] + 0.22), (0.9, 0.6, 0.36),
              m["black_ptd"], bevel=0.04)  # fmt: skip
        b.cyl("Hinge clamp knob", (sx, hinge_y - 0.5, BED[2] + 0.32), 0.16, 0.3, m["black"],
              axis="Y")  # fmt: skip
    # Squeegee on its side, right of the proof.
    sq = b.root("Squeegee", (6.25, 0.6, BED[2]))
    b.box("Squeegee handle", (0, 0, 0.32), (0.34, 6.6, 0.64), wood, sq, bevel=0.06)
    b.box("Squeegee rubber blade", (0.3, 0, 0.18), (0.26, 6.6, 0.36),
          b.mat("Squeegee rubber", (46, 118, 84), 0.6), sq, bevel=0.01)  # fmt: skip
    sq.rotation_euler.z = math.radians(rng.uniform(-3, 3))
    # Two capped ink tubs, a palette knife and a rag, left of the proof.
    for i, (x, y) in enumerate(((-6.45, 3.6), (-6.7, 2.0))):
        b.cyl("Ink tub", (x, y, BED[2] + 0.45), 0.62, 0.9, m["white"])
        b.cyl("Ink tub lid", (x, y, BED[2] + 0.95), 0.66, 0.12, m["black_ptd"])
    knife = b.root("Palette knife", (-6.2, -1.4, BED[2] + 0.02))
    b.box("Palette knife blade", (0, 0.9, 0.01), (0.42, 2.0, 0.015), m["steel"], knife, bevel=0.01)
    b.box("Palette knife handle", (0, -0.6, 0.08), (0.3, 1.3, 0.18), wood, knife, bevel=0.05)
    knife.rotation_euler.z = math.radians(25)
    # A roll of masking tape (probe 2: a balled rag read as a pebble).
    import kits as K

    roll = b.root("Masking tape roll", (6.5, -4.3, BED[2]))
    K.annulus("Masking tape winding", 0.42, 0.68, 0.0, 0.36, tape, roll)
    K.annulus("Tape roll cardboard core", 0.36, 0.42, 0.0, 0.37, m["kraft"], roll)
    # A stack of blank proof paper waiting to be printed (front left).
    for k in range(5):
        st.a.paper((-6.35 + 0.03 * k, -4.5 + 0.02 * k, BED[2] + 0.004 * k), (1.9, 2.5), paper,
                   angle=0.04 * k - 0.08)  # fmt: skip
    # Tripod registration laser at the back-left corner, aimed at the proof.
    lz = 2.4
    tri = b.root("Registration laser tripod", (-6.6, 6.0, BED[2]))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        foot = (0.9 * math.cos(a), 0.9 * math.sin(a), 0.0)
        b.tube("Tripod leg", [foot, (0, 0, lz - 0.3)], 0.04, m["black_ptd"], tri)
    head = b.root("Registration laser head", (0, 0, lz), tri)
    b.box("Laser housing", (0, 0, 0), (0.8, 0.55, 0.5), m["black_ptd"], head, bevel=0.06)
    b.cyl("Laser lens", (0.42, 0, -0.05), 0.12, 0.08, b.mat("Laser lens glass", (120, 20, 18), 0.1),
          head, axis="X")  # fmt: skip
    head.rotation_euler = (0, math.radians(28), math.radians(-40))
    return []


def fit_camera(target: Vector, points: list[tuple[float, float, float]]):  # noqa: ANN201
    """Perspective camera at CAM_ELEV / CAM_AZIM framing ``points`` as tightly as the margin
    allows: the target is panned until the points' projected box is centred, and the camera
    is moved back along its view direction until they all fit."""
    el, az = math.radians(CAM_ELEV), math.radians(CAM_AZIM)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    target = Vector(target)
    cam = b.camera(target + d * 20, target, CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene

    def project() -> list:
        bpy.context.view_layer.update()
        return [world_to_camera_view(scene, cam, Vector(p)) for p in points]

    dist = 20.0
    for _ in range(6):
        lo, hi = 3.0, 80.0
        for _ in range(26):
            mid = (lo + hi) / 2
            cam.location = target + d * mid
            ok = all(
                FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 - FRAME_MARGIN
                and v.z > 0
                for v in project()
            )
            lo, hi = (lo, mid) if ok else (mid, hi)
        dist = hi
        cam.location = target + d * dist
        vs = project()
        cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2 - 0.5
        cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2 - 0.5
        width = dist * cam.data.sensor_width / cam.data.lens
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        # Pan in the ground plane so the camera keeps its angles.
        shift = right * (cx * width) + up * (cy * width)
        shift.z = 0.0
        target = target + shift
        cam.location = target + d * dist
    bpy.context.view_layer.update()
    return cam


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the proof, the inks and the laser line for one record."""
    rng = ctx.rng("g137")
    m = st.mats()
    print_table(m, rng)
    a, bb, ov, line = (rec.entity(i) for i in ("shape_a", "shape_b", "overlap", "outline"))
    place = placement(rec)
    ta, tb = ink(a.color), ink(bb.color)
    to = overprint(ta, tb)
    cols = {"shape_a": on_paper(ta), "shape_b": on_paper(tb), "overlap": on_paper(to)}
    objs = {}
    for k, (e, z) in enumerate(((a, 0), (bb, 1), (ov, 2))):
        z0 = PAPER_Z + 0.001 + INK_DZ * z  # never coplanar with the paper top
        objs[e.id] = film(f"Printed ink {e.id}", entity_points(e, place), z0, z0 + INK_DZ * 0.6,
                          ink_material(f"Transparent ink {k}", cols[e.id]))  # fmt: skip
    alphas = [float(s.get("alpha", 0.0)) for s in line.track]
    vis = [bool(s.get("visible", True)) for s in line.track]
    laser = laser_line(entity_points(line, place), alphas, vis)
    for ob in list(objs.values()) + [laser]:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    mat_ad = laser.data.materials[0].node_tree.animation_data
    if mat_ad and mat_ad.action:
        for fc in mat_ad.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
    # Lighting: studio HDRI, one softbox centred over the proof pointing straight down.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.5, 0.08))
    b.area("Close-up softbox", (0, 0, 12), jitter(rng, 1400, 0.08), 13, (0, 0, 0),
           (1, 0.97, 0.92))  # fmt: skip
    box = bpy.data.objects["Close-up softbox"]
    box.rotation_euler = (0.0, 0.0, 0.0)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    pts = [(x, y, PAPER_Z) for x in FIT_BOX[:2] for y in FIT_BOX[2:]]
    cam = fit_camera(Vector((0.0, 0.25, 0.0)), pts)

    def anchor(xy: list[float], z: float):  # noqa: ANN202
        wx, wy = world_xy(xy[0], xy[1], place)
        return lambda f: (wx, wy, z)

    ix, iy = line.track[0]["x"], line.track[0]["y"]
    first = line.geom.params["points"][0]
    anchors = {
        "shape_a": anchor(a.attrs["anchor"], PAPER_Z + INK_DZ * 0.6),
        "shape_b": anchor(bb.attrs["anchor"], PAPER_Z + INK_DZ * 1.6),
        "overlap": anchor(ov.attrs["anchor"], PAPER_Z + INK_DZ * 2.6),
        "outline": anchor([ix + first[0], iy + first[1]], LINE_Z),
    }

    def state_key(f: int) -> str:
        s = line.state(f)
        return json.dumps([bool(s.get("visible", True)), round(float(s.get("alpha", 0)), 4)])

    return Built(
        camera=cam,
        entity_objects={**{k: [v] for k, v in objs.items()}, "outline": [laser]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            # Colour is not task state: the record's colours are random and the overlap is
            # darker than both inks by construction (product of transmittances). The
            # relabel control was blind on near-hue ink pairs (g137-probe1: 3 of 8), so no
            # colour identity is declared.
            "identity_entities": [],
            "ink_rgb": {k: list(v) for k, v in cols.items()},
            "ink_alpha": INK_ALPHA,
            "units_per_px": round(place[2], 6),
            "union_centre_px": [round(place[0], 2), round(place[1], 2)],
            "camera": {"elevation": CAM_ELEV, "azimuth": CAM_AZIM, "lens": CAM_LENS},
        },
        state_key=state_key,
    )
