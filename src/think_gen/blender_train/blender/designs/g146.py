"""G-146 training design (new, no bench samples): greeting-card envelopes on a mail-room
sorting table, the square ones flagged by their light-guide bays.

**Task.** 3-5 coloured axis-aligned squares and rectangles (65-389 source px a side, 1-5
squares); a red circle grows round every square (frames 5-30) and stays.

**Three candidate concepts** (plan 6.3, step 2):

1. *Pastry cut-outs on a baking sheet* (the Appendix B seed, setting S23). Rejected on the
   separation rule: the Out-of-Domain G-248 eval design is iced biscuits seen from above
   with a red circle drawn round the one that fails a shape predicate - the same task frame
   on the same object class - and O-58 / O-59 / O-60 are shaped iced shortbread on a bakery
   counter (``iced_shortbread``), with G-161 / G-193 (``bakeware``) and O-9 (cookie
   photographs) also in bakeries. Training on circled pastry shapes would make that part of
   the Out-of-Domain bench visually seen. (A cut-out is also a flat slab that reads as an
   extruded polygon at 512^2.)
2. *Glazed tile samples in a tile showroom.* Rejected: tiles are flat slabs (the G-4 design
   rejected them for that reason), G-40 already uses cement tiles, and nothing in a
   showroom marks a tile.
3. *Coloured greeting-card envelopes on a mail-room sorting table* (chosen). Envelopes are
   made square or oblong in every size from gift-card minis (6.5 cm) to large catalogue
   envelopes (39 cm) and in every paper colour of the source palette; whether an envelope
   is square is a real sorting question (square letters cannot go through letter-sorting
   machines and are pulled out for hand processing and a surcharge). An envelope seen from
   above is unmistakable: V-shaped back flap, bottom flap and its seams, paper edge. Each
   envelope lies in its own bay of a light-guided sorting table - a frosted light-guide
   strip inlaid in the top, round every envelope and identical (unlit) from frame 0 - and
   the bays of the square envelopes light red. Nothing moves; the mark is a light coming on.

Chosen: 3. **Separation check** against the 50 Out-of-Domain cards (``cards.json``): no
card uses envelopes, mail, a post room or a sorting table; the shape-predicate near twins
G-248 (iced biscuits), G-168 (picture frames), G-140 (canvas), G-136 (gobos) and G-167
(ventilation baffle) share neither kit nor environment. Training siblings: G-143 (seed
trays in aluminium pick-to-light frames, greenhouse) and G-4 (gemstones in light-guide rings,
velvet tray) use the same kind of mark on unrelated objects and rooms.

**Camera: steep oblique (75 deg), perspective.** The predicate is width = height, and
rectangles come within 1.5 % of square (65 x 66 px). The owner's standard is an oblique
camera; at 75 deg the table plane is foreshortened by sin 75 = 0.966, i.e. a square reads at
most 3.5 % short in depth (a 60 deg view would make it 13 % short and turn 1.1 oblongs into
apparent squares), while the camera still sees the envelopes' paper edges, the props in the
round and the pigeonhole case on the back wall. Rectangles within 3 px of square (128 clips,
flagged ``near_square_rectangle``) are below a pixel at 512^2 in any view.

**Scene.** A post-room sorting table (green-grey linoleum, aluminium edge) against a
plaster wall that carries the classic wooden pigeonhole sorting case, letters standing in
its cells. Each envelope (record colour, mottled matte paper) lies face down: body with
rounded paper edge, bottom flap and the V-shaped top flap as layered paper, a glossy gum
strip along the flap and shadow lines at the seams; a key light from the front left rakes
across the layers. Round each envelope, ``BAY_GAP`` px out, a ``BAY_W`` px frosted
light-guide strip with rounded corners sits flush in the top between two thin anodised
edges; bays are at least 39 - 2 x 13 = 13 px apart. Context props, placed per clip by a
layout solver on the free table (never inside a bay's clearance, never over a bay on
screen), all round or long so none reads as another square or oblong envelope: a postal
scale with a round pan, a self-inking date stamp on a round ink pad, a rubber-band ball, a
mug of pens, a twine spool and a brass letter opener. One softbox overhead (hidden from the
camera) plus the key light, the art-studio HDRI at low strength, Standard view at
``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (1 mm at 1 unit = 10 cm); canvas up = world +y
(away from the camera). Envelope footprints are the record's exact w x h at the record's centre. The
lit bays: one glowing overlay per square, on from frame 5 (``adapters.g146.RING_START``),
its brightness following the share the source circle has grown (1/26 on frame 5, full from
frame 30, ``adapters.g146.ring_scale``). Squares are the record's (D6 re-solve: the 49
equal-sided shapes the source types ``rectangle`` light too; see the adapter).

Entities: ``shape_i`` -> envelope i; ``ring_i`` -> the lit overlay of square i's bay (exists
only from frame 5). Anchors (from the record): the envelope centre on its top flap, and the
middle of the bay strip's near (bottom) side.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-146"
VERSION = "g146-v3"
# Copied from ``adapters/g146.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g146.py`` asserts the copies agree.
RING_START, RING_FULL = 5, 30
S = 0.01  # world units per source px (1 unit = 10 cm)
EXPOSURE_EV = -0.9
CAM_ELEV = 75.0
CAM_LENS = 40.0
FRAME_MARGIN = 0.04
BACK_FIT_COST = 1.3  # include the pigeonhole case if the framing grows at most this much
BAY_GAP, BAY_W = 6.0, 7.0  # source px: envelope edge -> strip, strip width
BAY_EDGE = 0.9  # source px of anodised edge either side of the strip
BAY_CORNER = 5.0  # inner corner radius (source px)
ENV_T = 0.024  # envelope (with card) thickness
FLAP_T = 0.0012
SEAM_W = 0.022  # shadow line along a flap edge
GUM_W = 0.035  # glossy gum strip inside the top flap's edges
LIT_BASE = (96, 14, 10)
LIT_RED = (255, 26, 14)
LIT_EMISSION = 6.0
DIFFUSER = (178, 182, 180)  # frosted, grey-tinted: a fitted strip, not a drawn line
TABLE_X, TABLE_Y0, TABLE_Y1 = 8.6, -7.8, 6.6  # canvas spans +-5.12 world units
WALL_Y = 7.4
CASE_W, CASE_H, CASE_D = 9.0, 3.4, 0.8  # pigeonhole case on the back of the table
PROP_CLEAR = 0.18
PROMPT_RULES = [
    (
        "The scene shows axis-aligned squares and rectangles.",
        "The mail-room sorting table shows square and rectangular envelopes, each lying "
        "parallel to the table edges in its own light-guide bay.",
    ),
    (
        "First identify all squares, then draw one red circle around each square.",
        "First identify all square envelopes, then light the red bay around each square envelope.",
    ),
    ("Do not circle any rectangles.", "Do not light the bay of any rectangular envelope."),
    (
        "Show the complete circling process step by step.",
        "Show the complete marking process step by step.",
    ),
]


def ring_scale(f: int) -> float:
    """Share of its full radius the source circle has grown to on frame ``f`` (adapter copy)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def rounded_rect(hw: float, hh: float, rad: float, n: int = 6) -> list[tuple[float, float]]:
    """Counter-clockwise outline of a rectangle (half sizes hw, hh) with corner radius rad."""
    pts = []
    for cx, cy, a0 in ((hw - rad, hh - rad, 0), (-hw + rad, hh - rad, 90),
                       (-hw + rad, -hh + rad, 180), (hw - rad, -hh + rad, 270)):  # fmt: skip
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


def band(name, inner, outer, z, material, parent=None):  # noqa: ANN001, ANN201
    """A flat closed band between two loops with the same vertex count (z-up faces)."""
    import render_designs as b

    n = len(inner)
    verts = [(x, y, z) for x, y in inner] + [(x, y, z) for x, y in outer]
    faces = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    return b.mesh(name, verts, faces, material, parent)


def bay_loops(hw: float, hh: float, gap: float, width: float):  # noqa: ANN201
    """Inner and outer loops (world units) of the bay strip round an envelope."""
    r_in = BAY_CORNER * S
    inner = rounded_rect(hw + gap, hh + gap, r_in)
    outer = rounded_rect(hw + gap + width, hh + gap + width, r_in + width)
    return inner, outer


def flat_poly(name, pts, z0, z1, material, parent=None):  # noqa: ANN001, ANN201
    """A thin flat prism (paper layer) over the convex polygon ``pts``."""
    import kits as K

    return K.prism(name, pts, z0, z1, material, parent)


def flap_depth(w: float, h: float) -> float:
    """Depth of the V top flap: about half the height, never steeper than a 78 deg point."""
    return min(0.5 * h, 0.62 * w)


def envelope(name: str, w: float, h: float, paper, seam, gum, parent):  # noqa: ANN001, ANN201
    """A face-down envelope: body, bottom flap and V top flap with gum strip and seam shadows."""
    import render_designs as b

    root = b.root(name, parent=parent)
    hw, hh = w / 2, h / 2
    b.box(f"{name} body", (0, 0, ENV_T / 2), (w, h, ENV_T), paper, root,
          bevel=min(0.008, 0.3 * ENV_T))  # fmt: skip
    z = ENV_T
    # Bottom flap: from the bottom edge to just above the middle (narrow top).
    top_y = 0.06 * h
    bottom = [(-hw, -hh), (hw, -hh), (0.16 * w, top_y), (-0.16 * w, top_y)]
    flat_poly(f"{name} bottom flap", bottom, z, z + FLAP_T, paper, root)
    for p0, p1 in ((bottom[1], bottom[2]), (bottom[3], bottom[0]), (bottom[2], bottom[3])):
        _seam(f"{name} seam", p0, p1, z + 0.0002, seam, root)
    # Top flap: the V from the top edge, its point overlapping the bottom flap.
    tip = (0.0, hh - flap_depth(w, h))
    flat_poly(f"{name} top flap", [(-hw, hh), tip, (hw, hh)], z + FLAP_T, z + 2 * FLAP_T, paper,
              root)  # fmt: skip
    for p0 in ((-hw, hh), (hw, hh)):
        _seam(f"{name} flap edge", p0, tip, z + FLAP_T + 0.0002, seam, root)
    # Gum strip: a glossy band just inside the flap's two lower edges.
    gum_pts_l = [(-hw * 0.96, hh - 0.01), tip, (tip[0], tip[1] + GUM_W * 1.6),
                 (-hw * 0.96 + GUM_W * 1.2, hh - 0.01)]  # fmt: skip
    gum_pts_r = [(-x, y) for x, y in reversed(gum_pts_l)]
    flat_poly(f"{name} gum strip", gum_pts_l, z + 2 * FLAP_T, z + 2 * FLAP_T + 0.0003, gum, root)
    flat_poly(f"{name} gum strip", gum_pts_r, z + 2 * FLAP_T, z + 2 * FLAP_T + 0.0003, gum, root)
    return root, z + 2 * FLAP_T


def _seam(name, p0, p1, z, material, parent):  # noqa: ANN001, ANN202
    """A dark strip along a paper edge (the shadow line of a seam), on the lower layer."""
    import render_designs as b

    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    ob = b.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, z), (length, SEAM_W, 0.0004), material,
               parent, bevel=0)  # fmt: skip
    ob.rotation_euler.z = math.atan2(y1 - y0, x1 - x0)
    return ob


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    import v2_assets as va
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("props")
    m = st.mats()
    shapes = [e for e in rec.entities if e.kind in ("square", "rectangle")]
    rings = [e for e in rec.entities if e.kind == "answer_ring"]
    steel, brass = m["steel"], m["brass"]

    # ---------------------------------------------------------------- room, table, wall
    b.box("Post room floor", (0, 0, -7.4), (60, 60, 0.2), b.pbr("Concrete034", (130, 128, 122),
          0.6), bevel=0)  # fmt: skip
    plaster = va.surface("Post room plaster", (204, 198, 184), 0.92, 40, 0.06)
    b.box("Post room wall", (0, WALL_Y + 0.2, 4.0), (60, 0.4, 24), plaster, bevel=0)
    b.box("Wall skirting", (0, WALL_Y - 0.02, -6.9), (60, 0.06, 0.6), m["walnut"], bevel=0.01)
    lino = va.surface("Sorting table linoleum", (122, 136, 124), 0.8, 30, 0.05)
    cy_t = (TABLE_Y0 + TABLE_Y1) / 2
    b.box("Sorting table top", (0, cy_t, -0.2), (2 * TABLE_X, TABLE_Y1 - TABLE_Y0, 0.4), lino,
          bevel=0.01)  # fmt: skip
    b.box("Table aluminium edge", (0, TABLE_Y0 - 0.02, -0.2), (2 * TABLE_X + 0.08, 0.05, 0.44),
          m["alu"], bevel=0.01)  # fmt: skip
    for x in (-TABLE_X + 0.3, TABLE_X - 0.3):
        for y in (TABLE_Y0 + 0.3, TABLE_Y1 - 0.3):
            b.box("Table leg", (x, y, -3.8), (0.4, 0.4, 7.2), m["steel"], bevel=0.02)
    # Pigeonhole sorting case on the back of the table, letters standing in some cells.
    oak = m["maple"]
    case_y = TABLE_Y1 - CASE_D / 2 - 0.05
    cols, rows = 9, 4
    cw, ch = CASE_W / cols, CASE_H / rows
    b.box("Sorting case back", (0, case_y + CASE_D / 2 - 0.03, CASE_H / 2), (CASE_W, 0.06,
          CASE_H), oak, bevel=0.01)  # fmt: skip
    for c in range(cols + 1):
        b.box("Sorting case divider", (-CASE_W / 2 + c * cw, case_y, CASE_H / 2), (0.05, CASE_D,
              CASE_H), oak, bevel=0.005)  # fmt: skip
    for r in range(rows + 1):
        b.box("Sorting case shelf", (0, case_y, r * ch), (CASE_W, CASE_D, 0.05), oak, bevel=0.005)
    letter = b.mat("Letters in pigeonholes", (236, 232, 220), 0.85)
    for c in range(cols):
        for r in range(rows):
            n = rng.choice((0, 0, 1, 2, 3))
            for k in range(n):
                b.box("Letter in pigeonhole", (-CASE_W / 2 + (c + 0.5) * cw + rng.uniform(-0.1,
                      0.1), case_y - 0.05 + 0.06 * k, r * ch + 0.03 + 0.28), (cw * 0.7, 0.015,
                      0.55), letter, bevel=0)  # fmt: skip

    # ---------------------------------------------------------------- envelopes and bays
    diffuser = b.mat("Light guide diffuser (off)", DIFFUSER, 0.5)
    anod = b.mat("Light guide anodised edge", (58, 60, 64), 0.45, 0.6)
    lit_mat = b.mat("Light guide lit", LIT_BASE, 0.5)
    bs = lit_mat.node_tree.nodes["Principled BSDF"]
    bs.inputs["Emission Color"].default_value = b.rgba(LIT_RED)
    env_roots, env_tops, bay_geo = {}, {}, {}
    for i, e in enumerate(shapes):
        cx, cy = xy(e.track[0]["x"], e.track[0]["y"])
        w, h = float(e.geom.params["w"]) * S, float(e.geom.params["h"]) * S
        col = tuple(int(v) for v in e.color)
        paper = va.surface(f"Envelope paper {i} {col}", col, 0.86, 140, 0.05)
        seam = b.mat(f"Envelope seam {i}", tuple(int(v * 0.5) for v in col), 0.9)
        gum = b.mat(f"Envelope gum {i}", tuple(min(255, int(v * 0.92 + 8)) for v in col), 0.32)
        root, top = envelope(f"Envelope {i}", w, h, paper, seam, gum, None)
        root.location = (cx, cy, 0.0)
        env_roots[e.id] = root
        env_tops[e.id] = (cx, cy, top)
        inner, outer = bay_loops(w / 2, h / 2, BAY_GAP * S, BAY_W * S)
        bay = b.root(f"Light-guide bay {i}", (cx, cy, 0.0))
        band(f"Bay diffuser {i}", inner, outer, 0.0006, diffuser, bay)
        e_in0, e_in1 = bay_loops(w / 2, h / 2, (BAY_GAP - BAY_EDGE) * S, BAY_EDGE * S)
        band(f"Bay inner edge {i}", e_in0, e_in1, 0.0007, anod, bay)
        e_out0, e_out1 = bay_loops(w / 2, h / 2, (BAY_GAP + BAY_W) * S, BAY_EDGE * S)
        band(f"Bay outer edge {i}", e_out0, e_out1, 0.0007, anod, bay)
        bay_geo[e.id] = (cx, cy, w, h)

    # Lit overlays (one per square), visible from the ring's first frame.
    lit = {}
    for r in rings:
        cx, cy, w, h = bay_geo[r.attrs["target"]]
        inner, outer = bay_loops(w / 2, h / 2, BAY_GAP * S, BAY_W * S)
        ob = band(f"Bay lit {r.id}", inner, outer, 0.0012, lit_mat)
        ob.location = (cx, cy, 0.0)
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, RING_START + 1)
        lit[r.id] = ob
    for f in range(rec.frames):
        bs.inputs["Emission Strength"].default_value = LIT_EMISSION * ring_scale(f)
        bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=f + 1)
    for idb in [lit_mat.node_tree, *lit.values()]:
        ad = idb.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- light
    world = bpy.data.worlds.new("Post room environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.44, 0.45, 0.46, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    b.area("Overhead softbox", (0.0, 0.0, 12.0), 1100 * (1 + rng.uniform(-0.06, 0.06)), 10.0,
           (0, 0, 0), (1, 0.98, 0.95))  # fmt: skip
    b.area("Key light", (-8.0, -9.0, 8.0), 900 * (1 + rng.uniform(-0.06, 0.06)), 4.0,
           (0, 0, 0), (1, 0.96, 0.9))  # fmt: skip
    for name in ("Overhead softbox", "Key light"):
        bpy.data.objects[name].visible_camera = False
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # ---------------------------------------------------------------- camera (fitted)
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0, -20, 20), (0, 0, 0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene
    reach = (BAY_GAP + BAY_W) * S
    bay_rects = [(cx - w / 2 - reach, cy - h / 2 - reach, cx + w / 2 + reach, cy + h / 2 + reach)
                 for cx, cy, w, h in bay_geo.values()]  # fmt: skip
    task_pts = [Vector((x, y, 0.0)) for r in bay_rects for x in (r[0], r[2]) for y in (r[1], r[3])]
    back_pts = [Vector((dx, case_y - CASE_D / 2, CASE_H)) for dx in (-2.0, 2.0)]

    def fit(points: list) -> tuple[float, Vector]:
        lo_c = Vector([min(q[k] for q in points) for k in range(3)])
        hi_c = Vector([max(q[k] for q in points) for k in range(3)])
        tgt = (lo_c + hi_c) / 2
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()

        def fits(dist: float) -> bool:
            cam.location = tgt + direction * dist
            bpy.context.view_layer.update()
            for q in points:
                v = world_to_camera_view(scene, cam, q)
                if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                        FRAME_MARGIN and v.z > 0):  # fmt: skip
                    return False
            return True

        lo, hi = 2.0, 90.0
        assert fits(hi), "envelopes do not fit the frame"
        for _ in range(40):
            md = (lo + hi) / 2
            lo, hi = (lo, md) if fits(md) else (md, hi)
        return hi, tgt

    d_task, t_task = fit(task_pts)
    d_all, t_all = fit(task_pts + back_pts)
    with_back = d_all <= BACK_FIT_COST * d_task
    dist, aim = (d_all, t_all) if with_back else (d_task, t_task)
    cam.location = aim + direction * dist
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- props (layout solver)
    def screen_box(corners: list) -> tuple[float, float, float, float]:
        vs = [world_to_camera_view(scene, cam, Vector(c)) for c in corners]
        return (min(v.x for v in vs), min(v.y for v in vs), max(v.x for v in vs),
                max(v.y for v in vs))  # fmt: skip

    bay_screens = [
        screen_box([(x, y, z) for x in (r[0], r[2]) for y in (r[1], r[3]) for z in (0.0, ENV_T)])
        for r in bay_rects
    ]

    def overlaps(r1, r2, pad=0.0) -> bool:  # noqa: ANN001
        return not (r1[2] + pad <= r2[0] or r2[2] + pad <= r1[0] or r1[3] + pad <= r2[1]
                    or r2[3] + pad <= r1[1])  # fmt: skip

    placed: list[tuple[float, float, float, float]] = []
    props_used = []

    def place(name: str, half_xy: tuple[float, float], height: float, builder) -> None:  # noqa: ANN001
        cands = [(x * 0.25, y * 0.25) for x in range(-32, 33) for y in range(-30, 24)]
        rng.shuffle(cands)
        for px, py in cands:
            fp = (px - half_xy[0], py - half_xy[1], px + half_xy[0], py + half_xy[1])
            if abs(px) + half_xy[0] > TABLE_X - 0.2 or fp[1] < TABLE_Y0 + 0.15:
                continue
            if fp[3] > case_y - CASE_D / 2 - 0.1:
                continue
            if any(overlaps(fp, r, PROP_CLEAR) for r in bay_rects + placed):
                continue
            sb = screen_box([(x, y, z) for x in (fp[0], fp[2]) for y in (fp[1], fp[3])
                             for z in (0.0, height)])  # fmt: skip
            if not (0.02 <= sb[0] and sb[2] <= 0.98 and 0.02 <= sb[1] and sb[3] <= 0.98):
                continue
            if any(overlaps(sb, t, 0.006) for t in bay_screens):
                continue
            placed.append(fp)
            builder(px, py)
            props_used.append(name)
            return

    def postal_scale(px: float, py: float) -> None:
        r = b.root("Postal scale", (px, py, 0))
        b.lathe("Scale body", [(0.0, 0.5), (0.04, 0.52), (0.16, 0.46), (0.18, 0.2)],
                b.mat("Scale body cream", (226, 220, 204), 0.4), r)  # fmt: skip
        b.cyl("Scale column", (0, 0, 0.26), 0.07, 0.18, steel, r, vertices=16)
        b.cyl("Scale pan", (0, 0, 0.36), 0.46, 0.03, steel, r, vertices=48)
        b.torus("Scale pan rim", (0, 0, 0.38), 0.46, 0.012, steel, r)
        b.box("Scale display", (0, -0.43, 0.1), (0.36, 0.06, 0.12), m["black_ptd"], r, bevel=0.01)

    def date_stamp(px: float, py: float) -> None:
        r = b.root("Date stamp and ink pad", (px, py, 0))
        b.cyl("Ink pad tin", (-0.3, 0, 0.04), 0.3, 0.08, m["black_ptd"], r, vertices=32)
        b.cyl("Ink pad felt", (-0.3, 0, 0.082), 0.25, 0.006, b.mat("Ink felt blue-black",
              (30, 34, 52), 0.9), r, vertices=32)  # fmt: skip
        b.cyl("Stamp base", (0.3, 0, 0.06), 0.17, 0.12, m["black_ptd"], r, vertices=24)
        b.cyl("Stamp band wheel", (0.3, 0, 0.17), 0.12, 0.1, steel, r, axis="X", vertices=20)
        b.lathe("Stamp handle", [(0.0, 0.05), (0.06, 0.06), (0.2, 0.1), (0.27, 0.05),
                (0.29, 0.0)], m["maple"], r, center=(0.3, 0, 0.22))  # fmt: skip

    def band_ball(px: float, py: float) -> None:
        r = b.root("Rubber band ball", (px, py, 0))
        rubber = va.surface("Rubber bands", (176, 112, 70), 0.6, 60, 0.4)
        b.sphere("Band ball", (0, 0, 0.24), 0.24, rubber, r)
        for k in range(4):
            t = b.torus("Rubber band", (0, 0, 0.24), 0.245, 0.014,
                        b.mat("Rubber band tan", (196, 150, 96), 0.6), r)  # fmt: skip
            t.rotation_euler = (rng.uniform(0, 3.1), rng.uniform(0, 3.1), 0)

    def pen_mug(px: float, py: float) -> None:
        r = b.root("Mug of pens", (px, py, 0))
        b.lathe("Mug", [(0.0, 0.24), (0.02, 0.25), (0.62, 0.25), (0.63, 0.23)],
                b.mat("Mug glaze", (52, 78, 112), 0.3), r)  # fmt: skip
        b.tube("Mug handle", [(0.24, 0, 0.5), (0.4, 0, 0.45), (0.42, 0, 0.25), (0.24, 0, 0.18)],
               0.03, b.mat("Mug glaze", (52, 78, 112), 0.3), r)  # fmt: skip
        for k in range(4):
            a = k * 1.6
            pen = b.cyl("Pen", (0.07 * math.cos(a), 0.07 * math.sin(a), 0.8), 0.03, 0.6,
                        b.mat(f"Pen barrel {k}", (30 + 60 * k, 40, 60), 0.4), r)  # fmt: skip
            pen.rotation_euler = (0.12 * math.cos(a), 0.12 * math.sin(a), 0)

    def twine_spool(px: float, py: float) -> None:
        r = b.root("Twine spool", (px, py, 0))
        b.cyl("Spool flange", (0, 0, 0.02), 0.26, 0.04, m["maple"], r, vertices=32)
        b.cyl("Twine", (0, 0, 0.2), 0.21, 0.32, va.surface("Jute twine", (178, 146, 98), 0.9,
              90, 0.5), r, vertices=32)  # fmt: skip
        b.cyl("Spool flange", (0, 0, 0.38), 0.26, 0.04, m["maple"], r, vertices=32)

    def letter_opener(px: float, py: float) -> None:
        r = b.root("Letter opener", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.6, 0.6)
        b.box("Opener blade", (0.35, 0, 0.008), (1.0, 0.09, 0.012), brass, r, bevel=0.004)
        b.cyl("Opener grip", (-0.35, 0, 0.03), 0.045, 0.5, b.mat("Opener horn grip",
              (60, 40, 30), 0.4), r, axis="X", vertices=16)  # fmt: skip

    place("postal_scale", (0.55, 0.55), 0.4, postal_scale)
    place("date_stamp", (0.62, 0.32), 0.52, date_stamp)
    place("pen_mug", (0.45, 0.3), 1.1, pen_mug)
    place("rubber_band_ball", (0.27, 0.27), 0.5, band_ball)
    place("twine_spool", (0.28, 0.28), 0.42, twine_spool)
    place("letter_opener", (0.65, 0.3), 0.06, letter_opener)

    # ---------------------------------------------------------------- anchors
    def env_anchor(eid: str):  # noqa: ANN202
        point = env_tops[eid]
        return lambda f: point

    def ring_anchor(r):  # noqa: ANN001, ANN202
        cx, cy, w, h = bay_geo[r.attrs["target"]]
        point = (cx, cy - h / 2 - (BAY_GAP + BAY_W / 2) * S, 0.0012)
        return lambda f: point

    anchors = {eid: env_anchor(eid) for eid in env_roots}
    anchors.update({r.id: ring_anchor(r) for r in rings})

    def key(f: int) -> str:
        return "lit:%.4f" % ring_scale(f) if f >= RING_START else "off"

    return Built(
        camera=cam,
        entity_objects={
            **{eid: [r] for eid, r in env_roots.items()},
            **{rid: [ob] for rid, ob in lit.items()},
        },
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(dist, 3),
            "framing_includes_case": with_back,
            "squares": [r.attrs["target"] for r in rings],
            "props": props_used,
        },
        state_key=key,
    )
