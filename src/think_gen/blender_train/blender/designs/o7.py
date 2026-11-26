"""O-7 training design (new, no bench sample): shaped light-box signs on a sign-maker's
test wall; the answer sign's LED controller fades it from the source to the target colour.

Concept (three candidates, chosen by whether the object can physically change colour in
place, smoothly, to any of the 400 source colours, without an actor):

1. **Chosen - RGB light-box signs on a sign workshop's test wall.** Each symbol is a
   channel-letter style light box (opal acrylic face, black trim cap round the face, black
   aluminium return, power cable to a raceway) screwed to a charcoal test panel; a bench
   below holds the RGB controller, power supply, LED-strip reel, acrylic offcuts, cutting
   mat and soldering station. An LED face is the one everyday object whose colour can move
   linearly from any RGB to any other while it stays put, which is exactly the source
   motion (``u = (f - 15) / 29``). The answer sign hangs on the wall from frame 0 but is
   switched off (a blank white face, the source's "?" placeholder); it lights in C's colour
   on frame 15 (the source's copy step) and fades to the target by 44.
2. Enamel-painted plywood cut-outs on a sign-painter's bench - rejected: repainting in place
   needs a painter or a spray gun (no people or hands), and paint cannot fade linearly
   between two colours while the piece stays put.
3. Wool-felt shapes in dye baths - rejected: dye only darkens (00001942 goes from brown
   (153, 112, 30) to pale orchid (221, 160, 221)), and dipping moves the piece, which the
   source holds still.

Separation and siblings: no Out-of-Domain card uses light boxes or a sign workshop. Checked
against O-11 (painting-studio canvases on a wall, the colour twin), O-2 (artist's pigment
mixing), G-136 (two-gobo stage lighting), O-9 (cookie photos on a bakery tablet), O-5 /
O-58..O-61 (wooden toys, iced shortbread). The In-Domain siblings each have their own
scene: O-10 pastry cutters, O-12 spice grinders, O-13 leather cutting dies, O-14 projected
tailoring patterns; O-8 (this programme's other new design) is a machine-shop bench.

Geometry: source canvas -> wall plane at ``S`` dm per px (signs 37.5 cm across), centres at
the source positions; outlines, holes (the star's empty pentagon) and the face inset come
from the record (``scene["profiles"]``, adapter ``o7.profile``). The source's black arrows
are white vinyl arrows on the charcoal panel. The "?" glyph is not staged (the unlit sign is
the placeholder).

Colour: the lit faces are pure emission at the record colour with strength ``2 ** -EV``
under the Standard view at ``EV``, so displayed colour equals the source sRGB exactly and
does not depend on the room light (the ports' AgX / side-light lesson); A and C, B and D
share their paint. Clips whose two colours are < 25 RGB apart (42 of 10,000,
``near_identical_colors``) are refused: the change is not legible.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import render_designs as b
import stage as st
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils import geometry as mg
from review_objects import surface

from think_gen.blender_train.blender.common import (
    Built,
    DesignContext,
    constant_keys,
    jitter,
    phrase_map,
)
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-7"
VERSION = "o7-v1"
S = 0.025  # world units (dm) per source px
Z0 = 21.0  # wall height of the source canvas centre
EV = -1.0
GAIN = 2.0**-EV  # emission strength that displays the record colour exactly
PANEL_Y = -0.18  # front face of the test panel
RETURN = 0.5  # light-box depth
FACE_Y = PANEL_Y - RETURN - 0.012
BENCH_TOP = 9.0
MIN_LEGIBLE_RGB = 25.0
ARROW_BOLD = 2.5
PROMPT_RULES = [
    (
        "with two rows of shapes and arrows.",
        "with two rows of shaped light-box signs and arrows on a sign-maker's test wall.",
    ),
    (" changes color.", " sign changes color."),
    (" starts with the same source color.", " sign starts with the same source color."),
    ("the answer shape on the right is the bottom row's shape", "the answer sign on the right "
     "is the bottom row's sign"),
]  # fmt: skip


def lin(c: list[int] | tuple[int, ...]) -> tuple[float, float, float, float]:
    """sRGB 0-255 -> linear RGBA."""
    return b.rgba(tuple(int(v) for v in c))


def to_wall(x_src: float, y_src: float) -> tuple[float, float]:
    """Source canvas px -> wall (x, z)."""
    return (x_src - 512) * S, Z0 + (512 - y_src) * S


def local(pts: list[list[float]]) -> list[tuple[float, float]]:
    """Centre-relative source px (y down) -> wall-plane offsets (x, z)."""
    return [(x * S, -y * S) for x, y in pts]


def slab(name: str, region: dict, cx: float, cz: float, y_back: float, y_front: float,
         material, parent=None):  # fmt: skip
    """A closed prism of ``region`` (outer + holes, wall offsets) between two wall depths."""
    loops = [local(region["outer"])] + [local(h) for h in region.get("holes", [])]
    loops = [lp for lp in loops if len(lp) >= 3]
    flat = [p for lp in loops for p in lp]
    tris = mg.tessellate_polygon([[Vector((x, z, 0.0)) for x, z in lp] for lp in loops])
    n = len(flat)
    verts = [(cx + x, y_back, cz + z) for x, z in flat]
    verts += [(cx + x, y_front, cz + z) for x, z in flat]
    faces = [(c, bb, a) for a, bb, c in tris] + [(a + n, bb + n, c + n) for a, bb, c in tris]
    o = 0
    for lp in loops:
        m = len(lp)
        faces += [(o + i, o + (i + 1) % m, o + (i + 1) % m + n, o + i + n) for i in range(m)]
        o += m
    ob = b.mesh(name, verts, faces, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def emission_material(name: str, colors: list[list[int]] | list[int]):
    """Pure emission; ``colors`` is one colour or one per frame (keyed)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for node in list(nt.nodes):
        nt.nodes.remove(node)
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    em.inputs["Strength"].default_value = GAIN
    if colors and isinstance(colors[0], (list, tuple)):
        # One key per frame, held (constant): the record colour is exact on every frame.
        for f, c in enumerate(colors):
            em.inputs["Color"].default_value = lin(c)
            em.inputs["Color"].keyframe_insert("default_value", frame=f + 1)
        for fc in nt.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
    else:
        em.inputs["Color"].default_value = lin(colors)  # type: ignore[arg-type]
    return m


def fit_camera(points: list[tuple[float, float, float]], direction: Vector, lens: float,
               fill: float):  # fmt: skip
    """Perspective camera along ``direction`` that frames every point with a margin."""
    scene = bpy.context.scene
    target = sum((Vector(p) for p in points), Vector()) / len(points)
    cam = b.camera(tuple(target + direction * 40), tuple(target), lens)
    cam.data.sensor_width = 36
    cam.data.clip_end = 2000
    margin = (1 - fill) / 2

    def ok(dist: float) -> bool:
        cam.location = target + direction * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        for p in points:
            q = world_to_camera_view(scene, cam, Vector(p))
            if q.z <= 0 or not (margin <= q.x <= 1 - margin and margin <= q.y <= 1 - margin):
                return False
        return True

    lo, hi = 1.0, 400.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    ok(hi)
    return cam


def room(m: dict, rng) -> None:
    """Brick workshop wall, charcoal test panel, raceways, bench and its props."""
    brick = b.pbr("Bricks031", (148, 84, 64), 0.09)
    b.box("Workshop brick wall", (0, 0.35, 20), (90, 0.7, 44), brick, bevel=0)
    tint = [int(jitter(rng, c, 0.05)) for c in (60, 62, 65)]
    panel = surface("Charcoal painted test panel", tuple(tint), 0.92, 30, 0.02)
    b.box("Sign test panel", (0, PANEL_Y / 2, 21.0), (26.0, abs(PANEL_Y), 23.6), panel, bevel=0.02)
    for x in (-12.6, 12.6):
        for z in (9.6, 32.4):
            b.cyl("Panel fixing screw", (x, PANEL_Y - 0.02, z), 0.12, 0.06, m["steel"], axis="Y")
    alu = m["alu"]
    b.box("Ceiling cable raceway", (0, PANEL_Y - 0.35, 31.4), (25.0, 0.7, 0.6), alu, bevel=0.05)
    b.box("Bench cable raceway", (0, PANEL_Y - 0.35, 11.2), (25.0, 0.7, 0.6), alu, bevel=0.05)
    # Workbench: thick plywood top on a black steel frame.
    top = b.pbr("Wood051", (178, 140, 96), 0.12)
    b.box("Sign workshop bench top", (0, -4.0, BENCH_TOP - 0.25), (30.0, 7.6, 0.5), top,
          bevel=0.04)  # fmt: skip
    for x in (-14.2, 14.2):
        for y in (-0.8, -7.3):
            b.box("Bench steel leg", (x, y, BENCH_TOP / 2 - 0.25), (0.5, 0.5, BENCH_TOP - 0.5),
                  m["black_ptd"], bevel=0.03)  # fmt: skip
    b.box("Bench front rail", (0, -7.55, BENCH_TOP - 0.9), (29.0, 0.12, 0.7), m["black_ptd"],
          bevel=0.02)  # fmt: skip
    b.box("Workshop concrete floor", (0, -10, -0.1), (90, 40, 0.2), m["concrete"], bevel=0)


def controller(m: dict) -> None:
    """RGB LED controller (the colour fade's mechanism) with its cable to the raceway."""
    x, y, z = 7.6, -3.2, BENCH_TOP
    b.box("RGB LED controller housing", (x, y, z + 0.35), (2.6, 1.6, 0.7), m["black_ptd"],
          bevel=0.08)  # fmt: skip
    screen = b.mat("Controller display glass", (34, 52, 44), 0.2, emission=0.6)
    b.box("Controller display", (x - 0.45, y - 0.81, z + 0.42), (1.1, 0.04, 0.36), screen,
          bevel=0.01)  # fmt: skip
    for dx in (0.45, 0.95):
        b.cyl("Controller dial knob", (dx + x, y - 0.86, z + 0.42), 0.17, 0.14, m["steel"],
              axis="Y")  # fmt: skip
    led = b.mat("Controller power LED", (60, 230, 90), 0.3, emission=8)
    b.sphere("Controller power LED", (x - 1.1, y - 0.81, z + 0.18), 0.05, led)
    b.tube("Controller output cable", [(x, y + 0.8, z + 0.35), (x, -0.9, z + 0.6),
                                       (x, PANEL_Y - 0.4, 10.9)], 0.06, m["black"])  # fmt: skip


def bench_props(m: dict, rng) -> None:
    """Context props on the bench, all outside the sign area."""
    # LED power supply with cooling slots.
    x, y = -8.8, -2.6
    b.box("LED power supply", (x, y, BENCH_TOP + 0.45), (3.2, 1.5, 0.9), m["alu"], bevel=0.05)
    for k in range(7):
        b.box("Power supply vent slot", (x - 1.2 + k * 0.4, y - 0.76, BENCH_TOP + 0.5),
              (0.14, 0.02, 0.55), m["black"], bevel=0)  # fmt: skip
    b.tube("Power supply lead", [(x + 1.6, y, BENCH_TOP + 0.4), (x + 3.0, -1.0, BENCH_TOP + 0.1),
                                 (x + 3.2, PANEL_Y - 0.4, 10.9)], 0.07, m["black"])  # fmt: skip
    # Reel of LED strip.
    rx, ry = 12.0, -5.2
    for dz in (0.05, 0.75):
        b.cyl("LED strip reel flange", (rx, ry, BENCH_TOP + dz), 1.2, 0.06,
              m["white"], vertices=48)  # fmt: skip
    b.cyl("Wound LED strip", (rx, ry, BENCH_TOP + 0.4), 0.95, 0.64,
          b.mat("LED strip tape", (238, 236, 226), 0.4), vertices=48)  # fmt: skip
    b.cyl("Reel hub", (rx, ry, BENCH_TOP + 0.4), 0.3, 0.8, m["black"])
    # Opal and smoked acrylic offcuts.
    for k, (col, dz) in enumerate((((232, 232, 228), 0.03), ((70, 72, 76), 0.09),
                                   ((232, 232, 228), 0.15))):  # fmt: skip
        sheet = b.box("Acrylic offcut", (-3.4 + 0.25 * k, -5.4 - 0.1 * k, BENCH_TOP + dz),
                      (4.2 - 0.6 * k, 2.6 - 0.3 * k, 0.05),
                      b.mat(f"Acrylic sheet {col}", col, 0.15), bevel=0.01)  # fmt: skip
        sheet.rotation_euler.z = math.radians(rng.uniform(-9, 9))
    # Cutting mat, steel ruler and utility knife.
    b.box("Self-healing cutting mat", (2.6, -4.6, BENCH_TOP + 0.02), (6.0, 4.2, 0.04),
          b.mat("Cutting mat green", (52, 98, 74), 0.85), bevel=0.01)  # fmt: skip
    b.box("Steel rule", (2.4, -4.0, BENCH_TOP + 0.06), (5.4, 0.35, 0.03), m["steel"], bevel=0.005)
    knife = b.root("Utility knife", (3.6, -5.6, BENCH_TOP + 0.12))
    knife.rotation_euler.z = math.radians(25)
    b.box("Utility knife handle", (0, 0, 0), (1.5, 0.32, 0.18),
          b.mat("Knife handle yellow", (226, 182, 38), 0.5), knife, bevel=0.04)  # fmt: skip
    b.box("Utility knife blade", (0.95, 0, 0), (0.45, 0.2, 0.03), m["steel"], knife, bevel=0)
    # Soldering station.
    sx, sy = -12.6, -5.0
    b.box("Soldering station base", (sx, sy, BENCH_TOP + 0.4), (1.8, 1.4, 0.8), m["black_ptd"],
          bevel=0.06)  # fmt: skip
    b.cyl("Soldering temperature knob", (sx, sy - 0.75, BENCH_TOP + 0.4), 0.22, 0.14,
          m["red"], axis="Y")  # fmt: skip
    b.torus("Soldering iron holder coil", (sx + 1.6, sy + 0.2, BENCH_TOP + 0.6), 0.35, 0.05,
            m["steel"])  # fmt: skip
    b.cyl("Soldering iron", (sx + 1.6, sy + 0.2, BENCH_TOP + 0.65), 0.12, 1.6, m["black"],
          axis="Y")  # fmt: skip


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the sign-wall scene for one record."""
    gap = float(rec.scene["color_gap"])
    if gap < MIN_LEGIBLE_RGB:
        raise ValueError(
            f"{rec.clip_id}: source and target colours {gap:.1f} RGB apart (near_identical_colors)"
        )
    rng = ctx.rng("o7")
    m = st.mats()
    room(m, rng)
    controller(m)
    bench_props(m, rng)
    black = b.mat("Black anodised sign return", (24, 24, 26), 0.45, 0.4)
    trim = b.mat("Black sign trim cap", (14, 14, 15), 0.4)
    opal = b.mat("Unlit opal acrylic face", (236, 236, 232), 0.28)
    cable = b.mat("Sign power cable", (30, 30, 32), 0.6)
    vinyl = b.mat("White vinyl arrow decal", (232, 230, 224), 0.6)
    cells = [e for e in rec.entities if e.kind == "analogy_shape"]
    faces: dict[str, list] = {}
    anchors: dict[str, tuple[float, float]] = {}
    fit: list[tuple[float, float, float]] = []
    d_colors: list[list[int]] = []
    for e in cells:
        row = e.attrs["row"]
        prof = rec.scene["profiles"][str(row)]
        s0 = e.track[-1]
        cx, cz = to_wall(s0["x"], s0["y"])
        root = b.root(f"Light-box sign {e.id}")
        for region in prof["body"]:
            slab("Light-box return", region, cx, cz, PANEL_Y, PANEL_Y - RETURN, black, root)
            fit += [(cx + x, PANEL_Y - RETURN, cz + z) for x, z in local(region["outer"])]
        # Trim cap: the outline band in front of the return, round the face.
        for region in prof["body"]:
            slab("Light-box trim cap", region, cx, cz, PANEL_Y - RETURN,
                 PANEL_Y - RETURN - 0.008, trim, root)  # fmt: skip
        if e.id == "cell_D":
            colors = [list(s.get("color", e.color)) for s in e.track]
            d_colors = colors
            lit_mat = emission_material(f"Lit face {e.id}", colors)
        else:
            lit_mat = emission_material(f"Lit face {e.id} {tuple(e.color)}", list(e.color))
        lit = []
        for region in prof["face"]:
            lit.append(slab("Lit acrylic sign face", region, cx, cz, PANEL_Y - RETURN,
                            FACE_Y, lit_mat, root))  # fmt: skip
        shown = [f for f, s in enumerate(e.track) if s.get("visible", True)]
        if shown[0] > 0:
            unlit = [
                slab("Unlit opal sign face", region, cx, cz, PANEL_Y - RETURN, FACE_Y, opal, root)
                for region in prof["face"]
            ]
            for f in sorted({0, shown[0]}):
                on = f >= shown[0]
                for ob in lit:
                    ob.hide_render = ob.hide_viewport = not on
                    ob.keyframe_insert("hide_render", frame=f + 1)
                    ob.keyframe_insert("hide_viewport", frame=f + 1)
                for ob in unlit:
                    ob.hide_render = ob.hide_viewport = on
                    ob.keyframe_insert("hide_render", frame=f + 1)
                    ob.keyframe_insert("hide_viewport", frame=f + 1)
        faces[e.id] = lit
        # Anchor: the right-most vertex of the face (a rightward shift leaves the sign).
        pts = [p for region in prof["face"] for p in region["outer"]]
        ax, ay = max(pts, key=lambda q: (q[0], -abs(q[1])))
        anchors[e.id] = (cx + ax * S, cz - ay * S)
        # Power cable from the sign's top (top row) or bottom (bottom row) to a raceway.
        outer = prof["body"][0]["outer"]
        if row == 0:
            px, py = min(outer, key=lambda q: (q[1], abs(q[0])))
            end_z = 31.1
        else:
            px, py = max(outer, key=lambda q: (q[1], -abs(q[0])))
            end_z = 11.5
        x0, z0 = cx + px * S, cz - py * S
        b.tube("Sign power cable", [(x0, PANEL_Y - 0.25, z0), (x0, PANEL_Y - 0.25, end_z)], 0.045,
               cable)  # fmt: skip
    for row in (0, 1):
        arrow = next(e for e in rec.entities if e.id == f"arrow_{256 if row == 0 else 768}")
        ax_, az_ = to_wall(arrow.track[0]["x"], arrow.track[0]["y"])
        # The source's 3 px arrow would be 1.5 px at 512^2: cut 2.5x as thick (same length).
        bold = [[x, y * ARROW_BOLD] for x, y in arrow.geom.params["points"]]
        slab("White vinyl arrow decal", {"outer": bold}, ax_, az_, PANEL_Y - 0.001,
             PANEL_Y - 0.006, vinyl)  # fmt: skip
    # Room light: studio HDRI plus a ceiling softbox over the bench, aimed at the wall.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.55, 0.1))
    b.area("Workshop ceiling softbox", (0, -16, 33), jitter(rng, 2600, 0.1), 14, (0, 0, 18),
           (1, 0.97, 0.92))  # fmt: skip
    b.area("Bench task light", (-6, -9, 20), jitter(rng, 500, 0.1), 5, (0, -3, BENCH_TOP),
           (1, 0.95, 0.88))  # fmt: skip
    constant_keys()
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EV
    # Camera: oblique from the bench side, framing every sign plus the bench top.
    az = math.radians(15 + rng.uniform(-2, 2))
    el = math.radians(9)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    fit += [(x, -4.5, BENCH_TOP + 0.2) for x in (-7.0, 7.0)]
    cam = fit_camera(fit, direction, 50, 0.92)

    def anchor(eid: str):
        x, z = anchors[eid]
        return lambda f: (x, FACE_Y, z)

    def state_key(f: int) -> str:
        on = f >= next(
            k for k, s in enumerate(rec.entity("cell_D").track) if s.get("visible", True)
        )
        return f"{on}/{d_colors[f] if on else ''}"

    ids = [e.id for e in cells]
    return Built(
        camera=cam,
        entity_objects={k: faces[k] for k in ids},
        anchors={k: anchor(k) for k in ids},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={k: list(faces[k]) for k in ids},
        state_key=state_key,
        audit={
            "identity_entities": ids,
            "view_transform": "Standard",
            "exposure_ev": EV,
            "emission_gain": GAIN,
            "scale_dm_per_px": S,
            "color_gap_rgb": gap,
        },
    )
