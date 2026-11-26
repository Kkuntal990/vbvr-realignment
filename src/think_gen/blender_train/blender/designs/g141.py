"""G-141 training design (new, no bench samples): die-cut gaskets on a ring-light fixture.

**Task.** Four regular polygons (3-9 sides, one vertex up, circumradius 41-82 source px) in
a row; a circle grows round the one with the most sides from frame 8 to 19 and stays.

**Three candidate concepts** (plan 6.3, step 2):

1. *Die-cut silicone gaskets on a four-station inspection fixture* (setting S21, the
   Appendix B seed). Flat gaskets with a centre bore and a moulded sealing bead lie on the
   stages of a machined fixture plate in a gasket shop's QC corner; every stage sits inside
   its own low-angle LED ring light (a real machine-vision fixture), all unlit from frame 0;
   the ring round the gasket with the most sides switches on red. Gaskets are die-cut to
   any regular outline, so 3-9 sides are all real parts; nothing moves, and the circle
   becomes a lamp that comes on: physically sound.
2. *Road-sign blanks in a sign shop* (the other Appendix B seed). Aluminium blanks cut as
   regular polygons. Rejected: heptagonal and nonagonal signs do not exist, so 3,183 of
   10,000 clips would show an object that is not a real sign; signs need rounded corners
   that blur the vertex count; and sign kits are already the Out-of-Domain designs of
   G-169, G-206 (``signs``) and G-212 (``traffic_signs``), the separation rule's near
   twins for a polygon predicate.
3. *Polygon cookie cutters on a pastry board*. Rejected: the pastry/bakery settings belong
   to G-146 (S23) and to Out-of-Domain cards (G-248 iced biscuits, O-58-O-60 shortbread,
   G-161/G-193 bakeware), and a cutter outline is a thin strip whose side count is far
   harder to read at 512^2 than a solid gasket.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards (``cards.json``), in
particular the polygon-predicate near twins G-167 (ventilation baffle, ``blocks``), G-206
(birdhouse profile, ``signs``), G-212 (``traffic_signs``), G-248 (iced biscuits), G-136
(gobos), G-140 (canvas): no Out-of-Domain card uses a gasket kit, a QC fixture or this
room.

**Scene.** A gasket die-cutting shop's inspection bench: dark rubber inspection mat on a
steel-framed bench, a black anodised four-station fixture plate with four identical red
LED ring lights (black housing, frosted diffuser, four cap screws, rear cable gland, cables
to a controller box), one silicone gasket per stage in the clip's order, sizes and colours.
Context (outside the fixture, never between camera and fixture): dial caliper, clipboard
with an inspection sheet, a roll of silicone sheet stock, a hollow-punch set in a wooden
block, the ring-light controller; behind the bench a block wall with a pegboard of punches
and shears and a parts shelf. One softbox centred over the fixture, Standard view at
``EXPOSURE_EV`` (colour carries no task information here, but the pastel silicone must not
wash out).

**Mapping.** 1 source px = ``S`` world units (1 mm at 1 unit = 10 cm); the gasket outline is
the record's polygon exactly (vertex up = away from the camera). The ring light is the
same fixed size on every stage (inner radius > the largest gasket, so no gasket touches
it); the source circle's radius therefore does not carry over, only its timing: the
target ring's diffuser and its light ramp linearly from frame 8 (1/12) to full on frame 19,
exactly the share the source circle has grown (``adapters.g141.ring_scale``), and stay on.

Entities: ``shape_i`` -> gasket i; ``ring`` -> the lit diffuser of the target ring, a
separate glowing band that exists only from frame 8 (the unlit diffusers of all four rings
are identical props from frame 0, so the first frame does not show the answer). Anchors:
a point on each gasket's flat face in front of the bore, and the near point of the lit
band, both from the record geometry.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-141"
VERSION = "g141-v2"
# Timing copied from ``adapters/g141.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g141.py`` asserts the two agree.
RING_START, RING_FULL = 8, 19
S = 0.01  # world units per source px
EXPOSURE_EV = -1.0
PLATE_T = 0.12  # fixture plate thickness (top at z = PLATE_T)
STAGE_R, STAGE_T = 0.84, 0.012  # stage disc under each gasket
GASKET_T = 0.035
BORE = 0.32  # bore radius as a share of the gasket's apothem
BEAD = (0.80, 0.83, 0.86)  # sealing bead: inner edge, crest, outer edge (share of outline)
BEAD_H = 0.008
RING_IN, RING_OUT, RING_H = 0.87, 0.98, 0.11  # ring-light housing (world units)
DIFF_IN, DIFF_OUT = 0.885, 0.965  # frosted diffuser band on the housing top
LED_RED = (255, 36, 24)
GLOW_EMISSION = 9.0
GLOW_LIGHT_W = 1.6
CAM_ELEV = 58.0  # degrees
CAM_TARGET_Y = 0.9  # aim behind the row: the row sits low in frame, the wall shows above
CAM_LENS = 50.0
FRAME_MARGIN = 0.07
PROMPT_RULES = [
    (
        "Circle the shape with the most sides",
        "Light the ring around the gasket with the most sides",
    ),
    (
        "among several shapes placed side by side",
        "among several die-cut gaskets placed side by side on an inspection fixture",
    ),
]


def ring_scale(f: int) -> float:
    """Share of its full radius the source circle has grown to on frame ``f`` (adapter copy)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


def block_wall():  # noqa: ANN201 - Blender material
    """Painted concrete-block wall: a procedural brick pattern (40 x 20 cm blocks, half bond)
    instead of ~200 joint objects (build time)."""
    import render_designs as b

    m = b.mat("Painted block wall", (176, 182, 172), 0.85, noise=0.25)
    n, links = m.node_tree.nodes, m.node_tree.links
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    comb = n.new("ShaderNodeCombineXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    links.new(sep.outputs["X"], comb.inputs["X"])
    links.new(sep.outputs["Z"], comb.inputs["Y"])
    brick = n.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 0.25  # one block = 4 x 2 units
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 0.5
    brick.inputs["Mortar Size"].default_value = 0.008
    brick.inputs["Color1"].default_value = b.rgba((178, 184, 174))
    brick.inputs["Color2"].default_value = b.rgba((170, 176, 166))
    brick.inputs["Mortar"].default_value = b.rgba((140, 144, 136))
    links.new(comb.outputs["Vector"], brick.inputs["Vector"])
    links.new(brick.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    return m


def pegboard_mat():  # noqa: ANN201 - Blender material
    """Hardboard pegboard: a dot grid of dark holes as a procedural texture."""
    import render_designs as b

    m = b.mat("Pegboard hardboard", (204, 186, 150), 0.75)
    n, links = m.node_tree.nodes, m.node_tree.links
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    comb = n.new("ShaderNodeCombineXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    links.new(sep.outputs["X"], comb.inputs["X"])
    links.new(sep.outputs["Z"], comb.inputs["Y"])
    vor = n.new("ShaderNodeTexVoronoi")
    vor.voronoi_dimensions = "2D"
    vor.inputs["Scale"].default_value = 4.0  # 2.5 cm hole pitch
    vor.inputs["Randomness"].default_value = 0.0
    links.new(comb.outputs["Vector"], vor.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = b.rgba((30, 26, 22))
    ramp.color_ramp.elements[1].position = 0.12
    ramp.color_ramp.elements[1].color = b.rgba((204, 186, 150))
    links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    return m


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def boundary_r(n: int, r: float, theta: float) -> float:
    """Radius of a regular n-gon (circumradius r, a vertex at +y) along world angle theta."""
    step = 2 * math.pi / n
    phi = abs((theta - math.pi / 2 + step / 2) % step - step / 2)
    return r * math.cos(math.pi / n) / math.cos(math.pi / n - phi)


def gasket_angles(n: int) -> list[float]:
    """Sample angles: every vertex plus a fine uniform set (straight edges stay straight)."""
    verts = [math.pi / 2 + 2 * math.pi * k / n for k in range(n)]
    fine = [2 * math.pi * k / 120 for k in range(120)]
    out = sorted({round(a % (2 * math.pi), 6) for a in verts + fine})
    return out


def band_mesh(name, angles, rings, material, parent=None, closed_faces=True):  # noqa: ANN001, ANN201
    """Quads between consecutive loops ``rings`` = [(radius_fn, z), ...] over ``angles``."""
    import render_designs as b

    m = len(angles)
    verts = []
    for rf, z in rings:
        for a in angles:
            r = rf(a)
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = []
    for i in range(len(rings) - 1):
        for j in range(m):
            k = (j + 1) % m
            faces.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
    ob = b.mesh(name, verts, faces, material, parent)
    return ob


def gasket(name: str, n: int, r: float, material, parent):  # noqa: ANN001, ANN201
    """A die-cut gasket: polygon outline, round bore, flat faces and a raised sealing bead."""
    import render_designs as b

    apothem = r * math.cos(math.pi / n)
    rb = BORE * apothem
    t = GASKET_T
    angles = gasket_angles(n)

    def outer(k: float):
        return lambda a: k * boundary_r(n, r, a)

    def bore(_a: float) -> float:
        return rb

    root = b.root(name, parent=parent)
    # Closed loop of the cross-section, walked around once: bottom bore -> bottom outer ->
    # top outer -> bead -> top bore -> back to bottom bore.
    loops = [
        (bore, 0.0),
        (outer(1.0), 0.0),
        (outer(1.0), t),
        (outer(BEAD[2]), t),
        (outer(BEAD[1]), t + BEAD_H),
        (outer(BEAD[0]), t),
        (bore, t),
        (bore, 0.0),
    ]
    body = band_mesh(f"{name} silicone body", angles, loops, material, root)
    for p in body.data.polygons:
        p.use_smooth = False
    return root, t + BEAD_H, apothem


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - Blender types
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("props")
    m = st.mats()
    shapes = [e for e in rec.entities if e.kind == "polygon"]
    ring_e = rec.entity("ring")
    target_id = ring_e.attrs["target"]

    # ---------------------------------------------------------------- room and bench
    floor = b.pbr("Concrete033", (128, 126, 120), 0.5)
    b.box("Shop floor", (0, 0, -7.6), (60, 60, 0.2), floor, bevel=0)
    wall_y = 5.6
    b.box("Block wall", (0, wall_y + 0.15, 3.0), (60, 0.3, 21.5), block_wall(), bevel=0)
    steel = m["steel"]
    frame_paint = b.mat("Bench frame grey", (70, 74, 78), 0.5, 0.3)
    b.box("Bench top", (0, 0, -0.25), (17.0, 9.6, 0.5), b.mat("Bench laminate", (92, 96, 98), 0.6),
          bevel=0.03)  # fmt: skip
    mat_rubber = b.pbr("Rubber004", (52, 58, 56), 2.0)
    b.box("Inspection mat", (0, -0.2, 0.012), (15.6, 8.4, 0.024), mat_rubber, bevel=0.01)
    for x in (-8.1, 8.1):
        for y in (-4.4, 4.4):
            b.box("Bench leg", (x, y, -3.9), (0.4, 0.4, 7.3), frame_paint, bevel=0.02)
    b.box("Bench rail", (0, 4.4, -6.6), (16.2, 0.25, 0.25), frame_paint, bevel=0.01)
    b.box("Bench rail", (0, -4.4, -6.6), (16.2, 0.25, 0.25), frame_paint, bevel=0.01)
    z_mat = 0.024

    # ---------------------------------------------------------------- fixture plate
    centres = [xy(e.track[0]["x"], e.track[0]["y"]) for e in shapes]
    xs = [c[0] for c in centres]
    px0, px1 = min(xs) - RING_OUT - 0.25, max(xs) + RING_OUT + 0.25
    py0, py1 = -RING_OUT - 0.3, RING_OUT + 0.45
    anod = b.mat("Black anodised aluminium", (30, 31, 33), 0.42, 0.6)
    b.box("Fixture plate", ((px0 + px1) / 2, (py0 + py1) / 2, z_mat + PLATE_T / 2),
                  (px1 - px0, py1 - py0, PLATE_T), anod, bevel=0.015)  # fmt: skip
    z_plate = z_mat + PLATE_T
    for x in (px0 + 0.18, px1 - 0.18):
        for y in (py0 + 0.18, py1 - 0.18):
            b.cyl("Plate cap screw", (x, y, z_plate + 0.008), 0.05, 0.016, steel, vertices=16)
    stage_mat = b.mat("Stage anodised grey", (44, 45, 47), 0.55, 0.3)
    housing = b.mat("Ring light housing", (24, 25, 27), 0.38, 0.55)
    diffuser = b.mat("Ring diffuser frosted", (214, 214, 208), 0.55)
    cable_mat = b.mat("Ring light cable", (18, 18, 20), 0.6)
    z_stage = z_plate + STAGE_T
    gaskets, glow_ob, glow_mat, glow_light = {}, None, None, None
    target_xy, target_apothem = None, None
    gasket_tops = {}
    for i, (e, (cx, cy)) in enumerate(zip(shapes, centres)):
        b.cyl(f"Stage disc {i}", (cx, cy, z_plate + STAGE_T / 2), STAGE_R, STAGE_T, stage_mat,
              vertices=64)  # fmt: skip
        h = K.annulus(f"Ring light housing {i}", RING_IN, RING_OUT, z_plate, z_plate + RING_H,
                      housing, n=72)  # fmt: skip
        h.location = (cx, cy, 0)
        d = K.annulus(f"Ring light diffuser {i}", DIFF_IN, DIFF_OUT, z_plate + RING_H,
                      z_plate + RING_H + 0.006, diffuser, n=72)  # fmt: skip
        d.location = (cx, cy, 0)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            r = (RING_IN + RING_OUT) / 2
            b.cyl("Ring cap screw", (cx + r * math.cos(a) * 1.0, cy + r * math.sin(a),
                  z_plate + RING_H + 0.004), 0.022, 0.012, steel, vertices=12)  # fmt: skip
        b.cyl("Cable gland", (cx, cy + RING_OUT + 0.04, z_plate + 0.05), 0.045, 0.12, housing,
              axis="Y", vertices=16)  # fmt: skip
        lane = py1 + 0.5 + 0.09 * i  # cables run back off the plate, then right in a bundle
        b.tube("Ring light cable", [(cx, cy + RING_OUT + 0.1, z_plate + 0.05),
               (cx, py1 + 0.12, z_plate + 0.02), (cx, py1 + 0.3, z_mat + 0.03),
               (cx + 0.2, lane, z_mat + 0.03), (4.3, lane, z_mat + 0.03),
               (4.5, 3.0, z_mat + 0.25)], 0.028, cable_mat)  # fmt: skip
        n = int(e.attrs["num_edges"])
        r = float(e.attrs["size"]) * S
        silicone = b.mat(f"Silicone gasket {i} {tuple(e.color)}", tuple(e.color), 0.5, noise=0.12)
        root, top, apothem = gasket(f"Gasket {i}", n, r, silicone, None)
        root.location = (cx, cy, z_stage)
        gaskets[e.id] = root
        gasket_tops[e.id] = (cx, cy, z_stage + GASKET_T, apothem)
        if e.id == target_id:
            target_xy, target_apothem = (cx, cy), apothem
            glow_mat = b.mat("Ring LED glow lit", LED_RED, 0.5, emission=GLOW_EMISSION)
            glow_ob = K.annulus("Ring LED glow", DIFF_IN + 0.004, DIFF_OUT - 0.004,
                                z_plate + RING_H + 0.0065, z_plate + RING_H + 0.009, glow_mat,
                                n=72)  # fmt: skip
            glow_ob.location = (cx, cy, 0)
            ld = bpy.data.lights.new("Ring LED light", "POINT")
            ld.color = tuple(v / 255 for v in LED_RED)
            ld.shadow_soft_size = 0.6
            glow_light = bpy.data.objects.new("Ring LED light", ld)
            bpy.context.collection.objects.link(glow_light)
            glow_light.location = (cx, cy, z_plate + 0.45)
    assert glow_ob is not None and target_xy is not None

    # The lit band exists only from the ring's first frame; brightness follows the source
    # circle's growth share (1/12 on frame 8, full from frame 19).
    ra.set_visible(glow_ob, False, 1)
    ra.set_visible(glow_ob, True, RING_START + 1)
    bsdf = glow_mat.node_tree.nodes["Principled BSDF"]
    for f in range(rec.frames):
        u = ring_scale(f)
        bsdf.inputs["Emission Strength"].default_value = GLOW_EMISSION * max(u, 0.0)
        bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f + 1)
        glow_light.data.energy = GLOW_LIGHT_W * u
        glow_light.data.keyframe_insert("energy", frame=f + 1)
    for idb in (glow_mat.node_tree, glow_light.data):
        ad = idb.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- context props
    # Front band (y < -1.6): low, flat props only, so nothing stands between camera and
    # fixture. Back band (y > 1.8): taller props, which the camera sees above the row.
    cal = b.root("Dial caliper")
    cal.location = (4.4 + rng.uniform(-0.3, 0.3), -2.7 + rng.uniform(-0.2, 0.2), z_mat)
    cal.rotation_euler.z = math.radians(rng.uniform(-14, 4))
    b.box("Caliper beam", (0, 0, 0.03), (2.6, 0.2, 0.05), steel, cal, bevel=0.01)
    b.box("Caliper fixed jaw", (-1.25, -0.35, 0.03), (0.12, 0.55, 0.05), steel, cal, bevel=0.01)
    b.box("Caliper slider", (-0.55, -0.05, 0.05), (0.55, 0.36, 0.09), steel, cal, bevel=0.015)
    b.box("Caliper moving jaw", (-0.78, -0.38, 0.03), (0.12, 0.5, 0.05), steel, cal, bevel=0.01)
    b.cyl("Caliper dial bezel", (-0.5, -0.02, 0.11), 0.19, 0.04, steel, cal)
    b.cyl("Caliper dial face", (-0.5, -0.02, 0.132), 0.16, 0.006, m["white"], cal)
    b.box("Caliper dial needle", (-0.45, -0.02, 0.138), (0.12, 0.012, 0.004), m["red"], cal,
          bevel=0)  # fmt: skip
    clip = b.root("Inspection clipboard")
    clip.location = (-4.6 + rng.uniform(-0.3, 0.3), -2.8 + rng.uniform(-0.15, 0.15), z_mat)
    clip.rotation_euler.z = math.radians(rng.uniform(-8, 10))
    b.box("Clipboard board", (0, 0, 0.015), (1.7, 2.3, 0.03), m["kraft"], clip, bevel=0.01)
    b.box("Inspection sheet", (0, -0.08, 0.034), (1.5, 1.95, 0.004), m["paperwhite"], clip,
          bevel=0)  # fmt: skip
    for k in range(9):  # ruled table lines (no legible text)
        b.box("Sheet rule", (0, 0.62 - k * 0.19, 0.037), (1.3, 0.012, 0.001),
              b.mat("Print grey", (120, 120, 120), 0.9), clip, bevel=0)  # fmt: skip
    b.box("Clipboard clip", (0, 1.05, 0.06), (0.8, 0.18, 0.06), steel, clip, bevel=0.015)
    pen = b.cyl("Marker pen", (0.95, -0.4, 0.05), 0.04, 1.1, b.mat("Pen barrel", (30, 70, 150),
                0.35), clip, axis="Y")  # fmt: skip
    pen.rotation_euler.z = math.radians(8)
    stock = b.mat("Sheet stock silicone", (196, 120, 92), 0.5, noise=0.1)
    roll = b.cyl("Silicone sheet roll", (-5.6, 3.1, z_mat + 0.42), 0.4, 3.0, stock, axis="X")
    roll.rotation_euler.z = math.radians(rng.uniform(-10, 10))
    b.cyl(
        "Roll core", (-5.6, 3.1, z_mat + 0.42), 0.12, 3.04, m["kraft"], axis="X"
    ).rotation_euler.z = roll.rotation_euler.z
    blk = b.root("Hollow punch set")
    blk.location = (-1.6 + rng.uniform(-0.3, 0.3), 3.55, z_mat)
    b.box("Punch block", (0, 0, 0.2), (2.0, 0.7, 0.4), m["maple"], blk, bevel=0.03)
    for k in range(7):
        rr = 0.05 + 0.012 * k
        b.cyl("Hollow punch", (-0.8 + k * 0.27, 0.0, 0.62), rr, 0.6, steel, blk, vertices=20)
        b.cyl("Punch head", (-0.8 + k * 0.27, 0.0, 0.95), rr * 1.2, 0.08, steel, blk, vertices=20)
    ctl = b.root("Ring light controller")
    ctl.location = (5.25, 3.0, z_mat)
    b.box("Controller case", (0, 0, 0.32), (1.5, 1.0, 0.64), m["black_ptd"], ctl, bevel=0.04)
    for k in range(4):
        b.cyl("Controller knob", (-0.52 + k * 0.35, -0.51, 0.38), 0.08, 0.07, m["steel"], ctl,
              axis="Y")  # fmt: skip
        b.cyl("Channel lamp", (-0.52 + k * 0.35, -0.51, 0.55), 0.03, 0.02,
              b.mat("Channel lamp off", (60, 30, 28), 0.3), ctl, axis="Y")  # fmt: skip
    # Wall: pegboard with punches and shears, and a parts shelf.
    peg = wall_y - 0.06
    b.box("Pegboard panel", (-2.0, peg, 1.7), (8.0, 0.06, 2.6), pegboard_mat(), bevel=0)
    b.box("Pegboard frame", (-2.0, peg + 0.02, 1.7), (8.2, 0.04, 2.8), m["walnut"], bevel=0.01)
    for k, x in enumerate((-5.2, -4.5, -3.8, -3.1)):
        b.cyl("Peg hook", (x, peg - 0.15, 2.5), 0.02, 0.3, steel, axis="Y")
        b.cyl("Hung punch", (x, peg - 0.25, 2.0), 0.05 + 0.01 * k, 0.9, steel)
    b.box("Shear blade", (-0.6, peg - 0.08, 1.9), (0.22, 0.04, 1.2), steel, bevel=0.01)
    b.box("Shear handle", (-0.6, peg - 0.08, 1.05), (0.34, 0.06, 0.5), m["red"], bevel=0.04)
    b.box("Steel rule", (0.6, peg - 0.06, 1.7), (0.12, 0.02, 2.2), steel, bevel=0)
    b.box("Parts shelf", (5.6, wall_y - 0.5, 1.1), (5.0, 0.9, 0.08), steel, bevel=0.01)
    for k in range(4):
        b.box("Parts bin", (3.8 + k * 1.2, wall_y - 0.55, 1.5), (1.0, 0.8, 0.7),
              b.mat("Parts bin grey", (96, 104, 112), 0.55), bevel=0.04)  # fmt: skip
    b.box("Wall socket strip", (-7.0, wall_y - 0.05, 0.6), (2.2, 0.08, 0.3), m["white"],
          bevel=0.02)  # fmt: skip

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Shop environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.44, 0.46, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    # One softbox, centred over the fixture, pointing straight down (port lesson).
    b.area("Overhead softbox", (0, 0, 10.0), 1500 * (1 + rng.uniform(-0.06, 0.06)), 9.0,
           (0, 0, 0), (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # Camera: oblique from the front, fitted to every ring light (the task envelope).
    target = Vector((0.0, CAM_TARGET_Y, z_plate))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 15), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    pts = []
    for cx, cy in centres:
        for k in range(36):
            a = 2 * math.pi * k / 36
            pts.append(Vector((cx + RING_OUT * math.cos(a), cy + RING_OUT * math.sin(a),
                               z_plate + RING_H)))  # fmt: skip
    pts += [Vector((x, y, z_plate)) for x in (px0, px1) for y in (py0, py1)]
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                    FRAME_MARGIN and v.z > 0):  # fmt: skip
                return False
        return True

    lo, hi = 3.0, 60.0
    assert fits(hi), "fixture does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    def gasket_anchor(eid: str):
        cx, cy, z, ap = gasket_tops[eid]
        point = (cx, cy - 0.58 * ap, z)  # flat face between bore and bead, camera side
        return lambda f: point

    tcx, tcy = target_xy
    ring_pt = (tcx, tcy - (DIFF_IN + DIFF_OUT) / 2, z_plate + RING_H + 0.009)
    anchors = {eid: gasket_anchor(eid) for eid in gaskets}
    anchors["ring"] = lambda f: ring_pt

    def key(f: int) -> str:
        return "lit:%.4f" % ring_scale(f) if f >= RING_START else "off"

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in gaskets.items()}, "ring": [glow_ob]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "target": target_id,
            "target_apothem": round(target_apothem, 4),
            "num_edges": [int(e.attrs["num_edges"]) for e in shapes],
        },
        state_key=key,
    )
