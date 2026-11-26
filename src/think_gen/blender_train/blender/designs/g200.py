"""G-200 training design (new, no bench samples): pop bumpers on a pinball playfield.

**Task.** 4-6 numbers (1-99) at free positions (>= 150 px apart); a red circle grows round
the largest from frame 8 to 27 and stays.

**Three candidate concepts** (plan 6.3, step 2; Appendix B seed "price tags or a
scoreboard"):

1. *Point values on the pop bumpers of a pinball machine* (the scoreboard seed, chosen). A
   pinball playfield is a real board on which round scoring targets stand at free
   positions; each pop bumper carries its point value printed on its cap and a translucent
   skirt round its foot that a lamp inside the bumper lights, all unlit from frame 0. The
   bumper with the largest value has its skirt lit red, brightening as the source circle
   grows: a lamp coming on, nothing has to move, and lit bumpers that score more are how
   pinball machines signal value. Numbers stay printed values, colours become the bumper
   bodies.
2. *Price tags on goods at a market stall*. Rejected: nothing physical draws a circle that
   grows from a point round one tag (a marker draws an arc, the source an expanding ring),
   and a mark that "appears" round the dearest item has no carrier present on every
   candidate from frame 0, so it would reveal itself as an added cue.
3. *A sports scoreboard* (the other half of the seed). Rejected: a scoreboard prints its
   numbers on a fixed grid, but the source places 4-6 numbers at free positions anywhere in
   a 664 px square, and scoreboard digits light themselves, so the circle has no physical
   counterpart either.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards (``cards.json``): the
near twin G-160 (largest value: parcel scales with displays on a ``warehouse_floor``,
``cartons`` kit) and the other selection/game twins O-27 (air-hockey targets on a workshop
bench), G-222 (rubber balls), G-219 (mugs), G-147 (cutlery tray), O-33 (counted lights):
none uses a pinball playfield, pop bumpers or an arcade cabinet.

**Scene.** An arcade: a widebody pinball machine with its glass off for service, seen from
the player's end. Painted playfield (navy with a lighter painted field round the bumpers),
chrome side rails and wire guides, three top rollover lanes with star rollovers and rubber
posts, a ball resting in a saucer kicker at the upper left, unlit coloured lamp inserts in
an arrow below the bumpers, two slingshots (rubber-ringed posts, white rubber band, steel
kicker arm, small printed plastic), the cabinet's side walls with steel side armour, and
the backbox (speaker grille, blank dot-matrix display, abstract backglass art without
lettering) above the far end; neighbouring cabinets and a
carpeted floor beyond. Lamps: dim studio HDRI, warm GI bulbs along the side rails and one
softbox centred over the bumpers; Standard view at ``EXPOSURE_EV``. No hands, no people.
The camera is the same for every clip (g200-probe2 on): ``CAM_ELEV`` from the player's end,
fitted to the playfield from the slingshots to the back arch, wall to wall; the bumper field
always lies inside it. (g200-probe1 fitted the camera to the bumpers alone: large numbers,
but a blue surface that did not read as a pinball machine.)

**Mapping.** 1 source px = ``S`` world units (0.55 mm; the 1024 px canvas is a 56 cm wide
playfield). Each number is one bumper at its record position: black base, translucent
white skirt (the mark carrier), body moulded in the number's colour (near-black lifted to
``MIN_CHANNEL``), chrome kicker ring on three rods, white cap with the value printed in
black. Digits are set at one height for every bumper (``DIGIT_H``) with Blender's built-in
font, narrowed if needed to fit the cap. Skirts are ``SKIRT_R`` (72 px) so two bumpers at the
150 px minimum spacing never touch; the source circle's radius (150 px) therefore does not
carry over, only its timing: the target skirt's red lamp ramps linearly from frame 8 (1/20)
to full on frame 27, exactly the share the source circle has grown (``adapters.g200``), and
stays on.

Entities: ``number_i`` -> bumper i (anchor: its cap centre); ``ring`` -> the lit red band on
the target skirt (exists from frame 8 only; anchor: a point of the band the camera sees,
chosen by ray cast among eight compass points - a bumper in front hides the near side of
the band when two stand in line with the camera). Colour carries no task information (the
prompt names none), so no colour-identity pairs are declared.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-200"
VERSION = "g200-v4"
# Copied from ``adapters/g200.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g200.py`` asserts the copies agree.
RING_START, RING_FULL = 8, 27
S = 0.0055  # world units (10 cm) per source px
EXPOSURE_EV = -1.0
BASE_R, BASE_H = 0.30, 0.015
SKIRT_R, SKIRT_T = 0.395, 0.02
BODY_R, BODY_TOP = 0.275, 0.265
CAP_R, CAP_TOP = 0.30, 0.30
GLOW_IN, GLOW_OUT = 0.305, 0.385
DIGIT_H = 0.26  # printed digit height on the cap
DIGIT_MAX_W = 0.44
MIN_CHANNEL = 45
LED_RED = (255, 30, 22)
GLOW_EMISSION = 9.0
GLOW_LIGHT_W = 2.5
PF_W = 5.9  # playfield width (widebody, 59 cm)
PF_Y0, PF_Y1 = -5.6, 4.4  # playfield front (flippers) and back (arch)
CAB_H = 0.75  # cabinet side wall height above the playfield
CAM_ELEV = 58.0
CAM_LENS = 45.0
FRAME_MARGIN = 0.04
VIEW_Y0, VIEW_Y1 = -3.5, PF_Y1 - 0.2  # fixed framing: slingshots to the back arch
PROMPT_RULES = [
    ("There are multiple numbers on the screen",
     "There are multiple numbers on the pop bumpers of a pinball machine"),
    ("circle the one with the largest value",
     "light up the ring around the bumper with the largest value"),
]  # fmt: skip


def ring_scale(f: int) -> float:
    """Share of its full radius the source circle has grown to on frame ``f`` (adapter copy)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> playfield xy (canvas up = away from the player, world +y)."""
    return (x - 512.0) * S, (512.0 - y) * S


def body_paint(rgb) -> tuple[int, int, int]:  # noqa: ANN001
    """Record colour as moulded plastic; near-black lifted to ``MIN_CHANNEL`` (hue kept)."""
    top = max(rgb)
    if top >= MIN_CHANNEL:
        return tuple(int(v) for v in rgb)  # type: ignore[return-value]
    if top == 0:
        return (MIN_CHANNEL,) * 3
    k = MIN_CHANNEL / top
    return tuple(min(255, round(v * k)) for v in rgb)  # type: ignore[return-value]


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("pinball")
    m = st.mats()
    scene = bpy.context.scene
    numbers = [e for e in rec.entities if e.kind == "number"]
    ring_e = rec.entity("ring")
    target_id = ring_e.attrs["target"]
    hw = PF_W / 2

    # ---------------------------------------------------------------- arcade room
    carpet = b.pbr("Fabric049", (46, 40, 70), 2.5)
    b.box("Arcade carpet", (0, 0, -9.2), (80, 80, 0.2), carpet, bevel=0)
    wall = b.mat("Arcade wall paint", (40, 36, 52), 0.8, noise=0.1)
    b.box("Arcade back wall", (0, 14.0, 5.0), (80, 0.3, 30), wall, bevel=0)
    cab_black = b.mat("Cabinet black", (22, 22, 26), 0.45)
    cab_art = b.mat("Cabinet side art", (120, 36, 60), 0.5)
    for side in (-1, 1):  # neighbouring machines, beyond the frame edges
        x = side * 7.4
        b.box("Neighbour cabinet", (x, -0.5, -4.6), (6.4, 11.0, 9.2), cab_art, bevel=0.05)
        b.box("Neighbour playfield glass", (x, -0.5, 0.02), (5.9, 10.6, 0.04),
              b.mat("Neighbour glass", (30, 40, 60), 0.08, 0.3), bevel=0)  # fmt: skip
        b.box("Neighbour backbox", (x, 5.6, 3.2), (6.4, 1.6, 6.4), cab_black, bevel=0.05)
        b.box("Neighbour backglass", (x, 4.79, 3.6), (5.6, 0.02, 4.0),
              b.mat(f"Neighbour backglass {side}", (180, 60, 140) if side < 0 else (40, 120, 190),
                    0.3, emission=0.6), bevel=0)  # fmt: skip

    # ---------------------------------------------------------------- cabinet + playfield
    navy = b.mat("Playfield navy paint", (24, 40, 92), 0.32, noise=0.05)
    b.box("Playfield", (0, (PF_Y0 + PF_Y1) / 2, -0.06), (PF_W, PF_Y1 - PF_Y0, 0.12), navy,
          bevel=0)  # fmt: skip
    b.cyl("Art panel field", (0, 0, 0.0002), 2.6, 0.0008,
          b.mat("Playfield field paint", (34, 56, 120), 0.32, noise=0.05), vertices=96)  # fmt: skip
    gi_bulb = b.mat("GI bulb warm", (255, 214, 150), 0.3, emission=4.0)
    for side in (-1, 1):
        b.box("Cabinet side wall", (side * (hw + 0.12), (PF_Y0 + PF_Y1) / 2, -4.2 + CAB_H / 2),
              (0.24, PF_Y1 - PF_Y0 + 0.4, 8.4 + CAB_H), cab_art, bevel=0.03)  # fmt: skip
        b.box("Side armour", (side * (hw + 0.13), (PF_Y0 + PF_Y1) / 2, CAB_H + 0.02),
              (0.3, PF_Y1 - PF_Y0 + 0.4, 0.05), m["steel"], bevel=0.01)  # fmt: skip
        b.box("Playfield side rail", (side * (hw - 0.03), (PF_Y0 + PF_Y1) / 2, 0.12),
              (0.06, PF_Y1 - PF_Y0, 0.24), m["chrome"], bevel=0.01)  # fmt: skip
        for k in range(9):  # warm GI bulbs along the rails
            y = PF_Y0 + 0.8 + k * (PF_Y1 - PF_Y0 - 1.6) / 8
            b.sphere("GI bulb", (side * (hw - 0.12), y, 0.1), 0.035, gi_bulb)
    b.box("Lockdown bar", (0, PF_Y0 - 0.2, CAB_H + 0.04), (PF_W + 0.5, 0.4, 0.1), m["steel"],
          bevel=0.03)  # fmt: skip
    # Back arch and top rollover lanes (behind the bumper field).
    arch = b.mat("Arch guide steel", (190, 196, 200), 0.25, 0.85)
    pts = [(2.7 * math.cos(a), PF_Y1 - 2.7 + 2.55 * math.sin(a), 0.1)
           for a in [math.radians(d) for d in range(0, 181, 6)]]  # fmt: skip
    b.tube("Back arch guide", pts, 0.05, arch)
    rubber_w = b.mat("White rubber", (232, 232, 226), 0.7)
    post = b.mat("Post plastic yellow", (236, 196, 40), 0.35)
    star = b.mat("Star rollover", (236, 236, 236), 0.3, 0.2)
    lane_y = PF_Y1 - 1.25
    for k, x in enumerate((-1.05, -0.35, 0.35, 1.05)):
        b.box("Lane guide", (x, lane_y, 0.09), (0.06, 0.7, 0.18), m["chrome"], bevel=0.01)
        b.cyl("Lane post", (x, lane_y - 0.38, 0.15), 0.045, 0.3, post, vertices=16)
        b.torus("Post rubber", (x, lane_y - 0.38, 0.17), 0.06, 0.022, rubber_w)
    for x in (-0.7, 0.0, 0.7):
        b.cyl("Star rollover", (x, lane_y - 0.05, 0.01), 0.1, 0.02, star, vertices=10)
    # Saucer kicker with a resting ball (upper left, outside the bumper field).
    sx, sy = -2.35, 2.75
    K.annulus("Saucer rim", 0.17, 0.24, -0.01, 0.02, m["chrome"]).location = (sx, sy, 0)
    b.cyl("Saucer cup", (sx, sy, -0.03), 0.17, 0.06, m["black"], vertices=32)
    b.sphere("Steel ball", (sx, sy, 0.1), 0.135, m["chrome"])
    # Unlit lamp inserts in an arrow below the bumper field, and the slingshots.
    for k, col in enumerate(((220, 40, 40), (240, 170, 30), (40, 170, 90), (60, 120, 230))):
        ins = b.mat(f"Lamp insert {k}", col, 0.2, transmission=0.3)
        b.cyl("Lamp insert", (0, -2.95 - 0.34 * k, 0.0005), 0.11, 0.002, ins, vertices=24)
    arrow = b.mat("Arrow insert", (240, 240, 230), 0.2, transmission=0.3)
    K.prism("Arrow insert", [(-0.22, -4.35), (0.22, -4.35), (0.0, -4.0)], 0.0, 0.002, arrow)
    sling_cover = b.mat("Slingshot plastic", (228, 218, 198), 0.3, transmission=0.3)
    sling_print = b.mat("Slingshot plastic print", (196, 52, 60), 0.35)
    for side in (-1, 1):
        # Slingshot: three rubber-ringed posts, a white rubber band round them, the steel
        # kicker plate behind the long edge and a small printed plastic cover on top.
        tri = [(side * 1.3, -3.5), (side * 1.9, -2.6), (side * 1.9, -4.0)]
        for px, py in tri:
            b.cyl("Slingshot post", (px, py, 0.13), 0.04, 0.26, post, vertices=16)
            b.torus("Post rubber", (px, py, 0.1), 0.065, 0.024, rubber_w)
        out = []
        cx_, cy_ = sum(q[0] for q in tri) / 3, sum(q[1] for q in tri) / 3
        for px, py in tri:  # band runs just outside the posts
            dx, dy = px - cx_, py - cy_
            d = math.hypot(dx, dy)
            out.append((px + 0.07 * dx / d, py + 0.07 * dy / d, 0.1))
        b.tube("Slingshot rubber", out + out[:1], 0.028, rubber_w)
        (ax_, ay_), (bx_, by_) = tri[0], tri[1]  # the kicking (inner long) edge
        arm = b.box("Slingshot kicker arm", ((ax_ + bx_) / 2 - side * 0.05, (ay_ + by_) / 2 + 0.03,
                    0.05), (0.05, math.hypot(bx_ - ax_, by_ - ay_) - 0.2, 0.1), m["steel"],
                    bevel=0.01)  # fmt: skip
        arm.rotation_euler.z = math.atan2(by_ - ay_, bx_ - ax_) - math.pi / 2
        inset = [(cx_ + 0.62 * (px - cx_), cy_ + 0.62 * (py - cy_)) for px, py in tri]
        K.prism("Slingshot plastic", inset, 0.27, 0.29, sling_cover)
        stripe = [(cx_ + 0.45 * (px - cx_), cy_ + 0.45 * (py - cy_)) for px, py in tri]
        K.prism("Slingshot plastic print", stripe, 0.29, 0.292, sling_print)
        fl = b.root("Flipper", (side * 1.15, PF_Y0 + 0.9, 0.0))
        fl.rotation_euler.z = math.radians(-side * 28)
        b.box("Flipper bat", (-side * 0.45, 0, 0.1), (0.95, 0.16, 0.2), m["white"], fl,
              bevel=0.06)  # fmt: skip
        b.box("Flipper rubber", (-side * 0.45, 0, 0.1), (0.98, 0.19, 0.12), m["red"], fl,
              bevel=0.05)  # fmt: skip
    # Backbox at the far end: speaker panel with a blank dot-matrix display, backglass art.
    bb_y = PF_Y1 + 1.0
    b.box("Backbox", (0, bb_y + 0.8, 3.6), (PF_W + 0.5, 1.6, 7.2), cab_black, bevel=0.05)
    b.box("Speaker panel", (0, bb_y - 0.02, 0.9), (PF_W + 0.3, 0.06, 1.6),
          b.mat("Speaker panel black", (18, 18, 20), 0.6), bevel=0.02)  # fmt: skip
    for side in (-1, 1):
        b.cyl("Speaker grille", (side * 2.1, bb_y - 0.06, 0.9), 0.5, 0.03,
              b.mat("Speaker grille mesh", (40, 40, 44), 0.7, 0.4, noise=0.4),
              axis="Y")  # fmt: skip
    b.box("Dot-matrix display", (0, bb_y - 0.06, 0.9), (2.6, 0.03, 0.75),
          b.mat("DMD dark glass", (60, 22, 10), 0.15, emission=0.15), bevel=0.01)  # fmt: skip
    art = b.mat("Backglass art", (190, 70, 150), 0.25, emission=0.5)
    b.box("Backglass", (0, bb_y - 0.04, 4.4), (PF_W - 0.1, 0.03, 4.8), art, bevel=0)
    b.cyl("Backglass art disc", (-1.0, bb_y - 0.07, 4.8), 1.3, 0.02,
          b.mat("Backglass art disc", (250, 200, 60), 0.25, emission=0.7), axis="Y")  # fmt: skip
    b.cyl("Backglass art disc", (1.6, bb_y - 0.07, 3.4), 0.9, 0.02,
          b.mat("Backglass art disc 2", (60, 200, 230), 0.25, emission=0.7), axis="Y")  # fmt: skip

    # ---------------------------------------------------------------- bumpers
    base_mat = b.mat("Bumper base black", (24, 24, 26), 0.5)
    skirt_mat = b.mat("Bumper skirt translucent", (236, 236, 232), 0.35, transmission=0.25)
    cap_mat = b.mat("Bumper cap white", (240, 240, 236), 0.3)
    ink = b.mat("Cap print ink", (18, 18, 22), 0.6)
    bumpers, tops, centres = {}, {}, {}
    widths = []
    for i, e in enumerate(numbers):
        cx, cy = xy(*e.attrs["center"])
        centres[e.id] = (cx, cy)
        root = b.root(f"Pop bumper {i}", (cx, cy, 0))
        b.cyl("Bumper base", (0, 0, BASE_H / 2), BASE_R, BASE_H, base_mat, root, vertices=48)
        b.cyl("Bumper skirt", (0, 0, BASE_H + SKIRT_T / 2), SKIRT_R, SKIRT_T, skirt_mat, root,
              vertices=64)  # fmt: skip
        body = b.mat(f"Bumper body {i} {tuple(e.color)}", body_paint(e.color), 0.3)
        b.cyl("Bumper body", (0, 0, (BASE_H + SKIRT_T + BODY_TOP) / 2), BODY_R,
              BODY_TOP - BASE_H - SKIRT_T, body, root, vertices=48)  # fmt: skip
        b.torus("Kicker ring", (0, 0, 0.085), 0.29, 0.012, m["chrome"], root)
        for k in range(3):
            a = math.radians(90 + 120 * k)
            b.cyl("Kicker rod", (0.29 * math.cos(a), 0.29 * math.sin(a), 0.06), 0.009, 0.05,
                  m["chrome"], root, vertices=8)  # fmt: skip
        b.lathe("Bumper cap", [(BODY_TOP, 0.0), (BODY_TOP, CAP_R - 0.008),
                               (BODY_TOP + 0.008, CAP_R),
                               (CAP_TOP - 0.008, CAP_R), (CAP_TOP, CAP_R - 0.012),
                               (CAP_TOP, 0.0)], cap_mat, root, n=64)  # fmt: skip
        t = b.text(f"Cap value {i}", str(e.attrs["value"]), (cx, cy, CAP_TOP + 0.0015), 0.2, ink)
        t.data.align_y = "CENTER"
        t.data.extrude = 0.0005
        bpy.context.view_layer.update()
        for _ in range(3):  # fit the printed digits: one height, width capped to the cap
            ev = t.evaluated_get(bpy.context.evaluated_depsgraph_get())
            pts = [t.matrix_world @ Vector(c) for c in ev.bound_box]
            w = max(p.x for p in pts) - min(p.x for p in pts)
            h = max(p.y for p in pts) - min(p.y for p in pts)
            t.data.size *= min(DIGIT_H / max(h, 1e-6), DIGIT_MAX_W / max(w, 1e-6))
            bpy.context.view_layer.update()
        ev = t.evaluated_get(bpy.context.evaluated_depsgraph_get())
        pts = [t.matrix_world @ Vector(c) for c in ev.bound_box]
        t.location.x += cx - (max(p.x for p in pts) + min(p.x for p in pts)) / 2
        t.location.y += cy - (max(p.y for p in pts) + min(p.y for p in pts)) / 2
        widths.append(round(max(p.x for p in pts) - min(p.x for p in pts), 3))
        t.parent = root
        t.location = (t.location.x - cx, t.location.y - cy, t.location.z)
        bumpers[e.id] = root
        tops[e.id] = (cx, cy, CAP_TOP)

    # ---------------------------------------------------------------- the lit skirt
    tcx, tcy = centres[target_id]
    glow_mat = b.mat("Bumper skirt red lamp", LED_RED, 0.5, emission=GLOW_EMISSION)
    glow = K.annulus("Lit skirt band", GLOW_IN, GLOW_OUT, BASE_H + SKIRT_T + 0.0005,
                     BASE_H + SKIRT_T + 0.003, glow_mat, n=72)  # fmt: skip
    glow.location = (tcx, tcy, 0)
    ld = bpy.data.lights.new("Bumper lamp", "POINT")
    ld.color = tuple(v / 255 for v in LED_RED)
    ld.shadow_soft_size = 0.3
    lamp = bpy.data.objects.new("Bumper lamp", ld)
    bpy.context.collection.objects.link(lamp)
    lamp.location = (tcx, tcy - 0.05, 0.12)
    ra.set_visible(glow, False, 1)
    ra.set_visible(glow, True, RING_START + 1)
    bsdf = glow_mat.node_tree.nodes["Principled BSDF"]
    for f in range(rec.frames):
        u = ring_scale(f)
        bsdf.inputs["Emission Strength"].default_value = GLOW_EMISSION * u
        bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f + 1)
        ld.energy = GLOW_LIGHT_W * u
        ld.keyframe_insert("energy", frame=f + 1)
    for idb in (glow_mat.node_tree, ld):
        ad = idb.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Arcade")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.3, 0.3, 0.36, 1)
    bg.inputs["Strength"].default_value = 0.3 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    cxs = [c[0] for c in centres.values()]
    cys = [c[1] for c in centres.values()]
    mx, my = (min(cxs) + max(cxs)) / 2, (min(cys) + max(cys)) / 2
    b.area("Overhead softbox", (mx, my, 9.0), 1100 * (1 + rng.uniform(-0.06, 0.06)), 7.0,
           (mx, my, 0), (1, 0.98, 0.95))  # fmt: skip
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    task_pts = [Vector((cx + SKIRT_R * math.cos(a), cy + SKIRT_R * math.sin(a), z))
                for cx, cy in centres.values() for a in [k * math.tau / 24 for k in range(24)]
                for z in (0.0, CAP_TOP)]  # fmt: skip
    # One framing for every clip: the playfield from the slingshots to the back arch and
    # wall to wall (the bumpers always lie inside it), so the machine reads as a machine.
    view_pts = [Vector((x, y, 0.0)) for x in (-hw, hw) for y in (VIEW_Y0, VIEW_Y1)]
    fit_pts = task_pts + view_pts
    lo_c = Vector([min(q[k] for q in view_pts) for k in range(3)])
    hi_c = Vector([max(q[k] for q in view_pts) for k in range(3)])
    tgt = (lo_c + hi_c) / 2
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()

    def fits(dist: float) -> bool:
        cam.location = tgt + direction * dist
        bpy.context.view_layer.update()
        for q in fit_pts:
            v = world_to_camera_view(scene, cam, q)
            if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                    FRAME_MARGIN and v.z > 0):  # fmt: skip
                return False
        return True

    lo, hi = 2.0, 80.0
    assert fits(hi), "bumpers do not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    scene.frame_set(RING_FULL + 1)  # the band exists (is in the depsgraph) from frame 8
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation.copy()
    zr = BASE_H + SKIRT_T + 0.003
    rmid = (GLOW_IN + GLOW_OUT) / 2
    ring_pt = None
    for deg in (-90, -60, -120, -30, -150, 0, 180, 30, 150):  # camera side first
        a = math.radians(deg)
        p = Vector((tcx + rmid * math.cos(a), tcy + rmid * math.sin(a), zr))
        ray = (p - eye).normalized()
        hit, loc, _, _, ob, _ = scene.ray_cast(dg, eye, ray, distance=(p - eye).length + 0.01)
        seen = hit and ob is not None and ob.name.startswith("Lit skirt band")
        if seen and (loc - p).length < 0.05:
            ring_pt = tuple(p)
            break
    scene.frame_set(1)
    if ring_pt is None:
        raise ValueError(f"{rec.clip_id}: the lit skirt band is hidden from the camera")

    def bumper_anchor(eid: str):
        point = tops[eid]
        return lambda f: point

    anchors = {eid: bumper_anchor(eid) for eid in bumpers}
    anchors["ring"] = lambda f: ring_pt

    def key(f: int) -> str:
        return "lit:%.4f" % ring_scale(f) if f >= RING_START else "off"

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in bumpers.items()}, "ring": [glow]},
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
            "values": [int(e.attrs["value"]) for e in numbers],
            "printed_widths": widths,
            "ring_anchor_world": [round(v, 4) for v in ring_pt],
        },
        state_key=key,
    )
