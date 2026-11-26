"""G-162 training design (new, no bench samples): vintage neon clocks on a restorer's bench.

**Task.** 2-5 clock faces (radius 180 source px, 12 ticks, one hour hand each, no numerals)
scattered over the canvas; exactly one hand points to 12 o'clock and a red circle appears
round that clock on frame 5 and stays to the end.

**Three candidate concepts** (plan 6.3, step 2; seed "wall of clocks or compasses", S30):

1. *A wall of clocks in a clock shop* (the seed). Rejected: wall clocks hung on a wall seen
   head-on are the ported O-53 design (wooden wall clock on a classroom wall, head-on
   orthographic camera), so the family would look like O-53 with more clocks; clocks are
   hung in rows, not at the source's free scatter, and nothing on a shop wall can draw a
   red circle round one clock.
2. *Marine compasses on a chart table* (the other seed). Rejected on physics: every compass
   needle aligns with the same magnetic field, so needles pointing in four different
   directions on one table, one of them "north", cannot happen; turning the compass bowls
   instead would change the task from reading a fixed dial to an alignment puzzle.
3. *Vintage neon clocks under restoration on a workbench* (chosen). A 1950s neon clock is a
   wall clock whose dial is ringed by a red neon tube - the red circle is part of the
   object, present (unlit glass) on every clock from frame 0, and switching one clock's
   neon on is exactly "a red circle appears round it". On a restorer's bench the clocks lie
   face up wherever they were put down (the source's free scatter), and each has only its
   hour hand fitted (the minute hand goes on last, after the hour hand is set; the bare
   minute arbor is visible on the hub). Nothing moves, so there is no physics to fake.

Chosen: 3. **Sibling distinction from O-53** (``designs/o53.py``): several metal-cased neon
clocks lying on a timber workbench in a sign/clock workshop, oblique perspective camera,
white dials with printed baton markers only (no numerals, no minute ring), chrome rims and
glass neon tubes, single black baton hands; O-53 is one wooden classroom clock with numerals
and two hands on a plaster wall above a book shelf, head-on orthographic. **Separation
check** against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``): no card uses a
clock, dial, gauge, neon tube or a workshop of this kind; the angle-reading near twins G-218
(cheesecake on a bakery bench) and G-212 (direction signs) share neither environment nor kit.

**Scene.** A neon-sign and clock restorer's bench: thick timber top in front of a painted
brick wall with a rack of straight neon glass tubing, a pegboard of tools and a shelf of
parts boxes. Each clock is a shallow painted steel can (``CASE_R``, colour drawn per clock
from muted vintage enamels, never red) with a rolled chrome lip, a white enamel dial with
the source's 12 printed markers (the four at 12/3/6/9 heavier) and chapter-ring line inside
a black enamel outer band, a clear glass neon tube over that band on four brass clips (the
tube's two ends turn down at 6 o'clock into black electrode boots; unlit it reads as a pale
glass ring on black, lit it glows deep red), and a black baton hour hand on a brass hub. Context props, placed per clip by a layout solver on the free bench (never on a clock,
never in front of one on screen): a neon transformer with ceramic HV posts, a soldering
iron in its coil stand, a solder spool, a multimeter, a parts tray and a screwdriver. Art
studio HDRI plus one softbox centred over the clocks; Standard view at ``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (1.2 mm at 1 unit = 10 cm); canvas up = world
+y (away from the camera), so 12 o'clock on a dial lying face up points away from the
camera. Dial radius, hand length (0.7 r) and direction, tick radii and the red circle's
radius (185-190 px: ``TUBE_R``) come from the record; tick and hand widths are thickened for
legibility at 512^2 (the source's 1 px minor ticks would vanish). The source circle appears
whole on frame 5; its outer radius then creeps from r + 10 to r + 20 px and snaps back on
frame 30, a drawing artefact a glass tube cannot do: the tube simply lights on frame 5
(``adapters.g162.RING_START``) and stays lit, with a red point light inside the rim.

Entities: ``hand_i`` -> hour hand i; ``dial_i`` -> clock body i (case, dial, unlit tube);
``ring`` -> the lit neon glow of the target (exists only from frame 5; every clock's unlit
tube is an identical part of its body from frame 0, so the first frame is answer-blind).
Anchors (from the record, not the build): 0.8 of the way along each hand, the dial centre,
and a point on the target's tube at 4 o'clock.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-162"
VERSION = "g162-v2"
# Copied from ``adapters/g162.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g162.py`` asserts the copies agree.
RING_START = 5
HAND_LEN = 0.7
S = 0.012  # world units per source px (1 unit = 10 cm)
EXPOSURE_EV = -0.8
CASE_R_PX, CASE_WALL_PX = 193.0, 2.0  # outer can radius; wall thickness
TUBE_R_PX, TUBE_THICK_PX = 187.0, 3.6  # neon tube centre radius and tube radius
TICK_IN_PX = 10.0
MAJOR_W_PX, MINOR_W_PX = 6.0, 3.0  # printed marker widths (thicker than the source's 3 / 1)
RIM_LINE_PX = 2.5  # chapter-ring line inside r
HAND_W_PX, HAND_TIP_PX = 9.0, 5.5
CASE_H = 0.42  # can height above the bench (4.2 cm)
DIAL_DROP = 0.11  # dial face below the rolled lip
TUBE_RISE = 0.07  # tube centre above the dial face
GAP_DEG = 14.0  # tube gap at 6 o'clock where the ends turn down
NEON_RED = (255, 24, 12)
NEON_EMISSION = 8.0
NEON_LIGHT_W = 12.0
BAND_PAINT = (24, 24, 26)  # black enamel outer band under the tube
CASE_PAINTS = [(32, 34, 36), (38, 72, 58), (34, 48, 78), (224, 214, 188), (118, 122, 126),
               (60, 92, 96), (140, 118, 82)]  # fmt: skip
CAM_ELEV = 60.0
CAM_LENS = 45.0
FRAME_MARGIN = 0.05
BENCH_Y0, BENCH_Y1 = -9.8, 7.4  # canvas spans +-6.14 world units
WALL_Y = 7.6
BACK_FIT_COST = 1.22
PROP_CLEAR = 0.3
PROMPT_RULES = [
    (
        "The image contains clocks, each with only an hour hand.",
        "The workbench holds vintage neon clocks under restoration, each with only its hour "
        "hand fitted.",
    ),
    ("then draw a red circle around it", "then light the red neon ring around it"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def hand_direction(hour_angle: float) -> tuple[float, float]:
    """World xy unit vector of a hand at ``hour_angle`` (clockwise from 12 o'clock)."""
    a = math.radians(hour_angle)
    return math.sin(a), math.cos(a)


def circle_points(r: float, z: float, n: int = 144) -> list:
    """A closed circle (first point repeated) of radius ``r`` at height ``z``."""
    return [(r * math.cos(math.tau * k / n), r * math.sin(math.tau * k / n), z) for k in
            range(n + 1)]  # fmt: skip


def tube_points(r: float, z: float, gap_deg: float = GAP_DEG, n: int = 96) -> list:
    """Neon tube centre line: a circle of radius ``r`` with a gap centred at 6 o'clock
    (world -y), walked from one end round the top to the other."""
    a0 = math.radians(-90.0 + gap_deg / 2)
    a1 = math.radians(270.0 - gap_deg / 2)
    return [
        (r * math.cos(a0 + (a1 - a0) * k / n), r * math.sin(a0 + (a1 - a0) * k / n), z)
        for k in range(n + 1)
    ]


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

    rng = ctx.rng("props")
    m = st.mats()
    hands = [e for e in rec.entities if e.kind == "hour_hand"]
    hands_by_clock = {int(e.attrs["clock"]): e for e in hands}
    dials = {e.attrs["clock"]: e for e in rec.entities if e.kind == "clock_dial"}
    ring_e = rec.entity("ring")
    target = int(ring_e.attrs["clock"])

    # ---------------------------------------------------------------- room and bench
    b.box("Workshop floor", (0, 0, -8.0), (70, 70, 0.2), b.pbr("Concrete033", (120, 118, 112),
          0.5), bevel=0)  # fmt: skip
    brick = b.pbr("Bricks031", (150, 96, 78), 0.35)
    b.box("Painted brick wall", (0, WALL_Y + 0.2, 4.0), (60, 0.4, 24), brick, bevel=0)
    top_mat = b.pbr("Wood051", (132, 96, 62), 0.45)
    b.box("Bench top", (0, (BENCH_Y0 + BENCH_Y1) / 2, -0.3), (19.0, BENCH_Y1 - BENCH_Y0, 0.6),
          top_mat, bevel=0.04)  # fmt: skip
    leg = b.mat("Bench leg timber", (96, 70, 46), 0.6)
    for x in (-9.0, 9.0):
        for y in (BENCH_Y0 + 0.4, BENCH_Y1 - 0.4):
            b.box("Bench leg", (x, y, -4.2), (0.6, 0.6, 7.6), leg, bevel=0.03)

    # Back wall: tube rack, pegboard of tools, parts shelf (all above the bench, behind it).
    steel = m["steel"]
    rack_y = WALL_Y - 0.25
    for k, z in enumerate((2.0, 2.9)):
        for x in (-6.5, -2.5):
            b.box("Tube rack bracket", (x, rack_y, z), (0.12, 0.5, 0.12), m["black_ptd"],
                  bevel=0.01)  # fmt: skip
        for j in range(7):
            b.cyl("Neon glass tubing", (-4.5, rack_y - 0.12 + 0.04 * (j % 3), z + 0.09 +
                  0.07 * (j // 3)), 0.035, 6.0, b.mat("Clear glass tubing", (214, 222, 222),
                  0.1, transmission=0.6), axis="X", vertices=12)  # fmt: skip
    peg = b.mat("Pegboard hardboard", (196, 176, 140), 0.75)
    b.box("Pegboard panel", (3.6, WALL_Y - 0.03, 2.6), (6.0, 0.06, 2.4), peg, bevel=0)
    for k in range(5):
        x = 1.4 + k * 0.95
        b.cyl("Peg hook", (x, WALL_Y - 0.18, 3.3), 0.02, 0.3, steel, axis="Y")
        b.cyl("Hung screwdriver shaft", (x, WALL_Y - 0.25, 2.7), 0.03, 0.9, steel)
        b.cyl("Hung screwdriver handle", (x, WALL_Y - 0.25, 3.15), 0.07, 0.4,
              b.mat("Tool handle amber", (190, 120, 40), 0.35, transmission=0.2))  # fmt: skip
    b.box("Parts shelf", (0.5, WALL_Y - 0.45, 4.3), (13.0, 0.9, 0.1), m["walnut"], bevel=0.02)
    for k in range(6):
        b.box("Parts box", (-4.6 + k * 1.9, WALL_Y - 0.5, 4.75), (1.4, 0.8, 0.8), m["kraft"],
              bevel=0.03)  # fmt: skip

    # ---------------------------------------------------------------- clocks
    paints = list(CASE_PAINTS)
    rng.shuffle(paints)
    lip_chrome = m["chrome"]
    ink = b.mat("Dial print black", (16, 16, 18), 0.6)
    brass = m["brass"]
    tube_off = b.mat("Neon tube glass (off)", (214, 218, 220), 0.08, transmission=0.5)
    band_mat = b.mat("Dial outer band enamel", BAND_PAINT, 0.35)
    boot = b.mat("Electrode boot rubber", (26, 26, 28), 0.7)
    hand_mat = b.mat("Blued steel hand", (20, 22, 30), 0.35, 0.6)
    z_dial = CASE_H - DIAL_DROP
    clock_roots, hand_roots, centres = {}, {}, {}
    glow_ob, glow_light = None, None
    for i, d in sorted(dials.items()):
        cx, cy = xy(d.track[0]["x"], d.track[0]["y"])
        centres[i] = (cx, cy)
        r = float(d.attrs["radius"]) * S
        case_r = CASE_R_PX * S
        root = b.root(f"Neon clock {i}", (cx, cy, 0))
        paint = b.mat(f"Clock can enamel {i}", paints[i % len(paints)], 0.42)
        K.annulus(f"Clock can wall {i}", case_r - CASE_WALL_PX * S, case_r, 0.0, CASE_H - 0.01,
                  paint, root, n=96)  # fmt: skip
        b.tube(f"Clock can rolled lip {i}", circle_points(case_r - CASE_WALL_PX * S / 2,
               CASE_H - 0.008), 0.016, lip_chrome, root)  # fmt: skip
        tint = tuple(int(v) for v in (rng.uniform(236, 246), rng.uniform(233, 242),
                                       rng.uniform(222, 234)))  # fmt: skip
        b.cyl(f"Clock dial plate {i}", (0, 0, z_dial - 0.006), case_r - CASE_WALL_PX * S, 0.012,
              b.mat(f"Dial enamel {i}", tint, 0.42), root, vertices=96)  # fmt: skip
        b.cyl(f"Clock can back {i}", (0, 0, 0.01), case_r - 0.01, 0.02, paint, root, vertices=64)
        # Black enamel outer band from the dial edge to the can wall: the tube lies over it.
        K.annulus(f"Dial outer band {i}", r, case_r - CASE_WALL_PX * S, z_dial, z_dial + 0.002,
                  band_mat, root, n=96)  # fmt: skip
        # Printed chapter-ring line and the 12 markers (heavier at 12/3/6/9).
        K.annulus(f"Dial chapter line {i}", r - RIM_LINE_PX * S, r, z_dial, z_dial + 0.002, ink,
                  root, n=96)  # fmt: skip
        for k in range(12):
            a = math.radians(90 - 30 * k)
            wpx = MAJOR_W_PX if k % 3 == 0 else MINOR_W_PX
            r0, r1 = r - TICK_IN_PX * S, r - RIM_LINE_PX * S * 0.5
            mk = b.box(f"Dial marker {i}", ((r0 + r1) / 2 * math.cos(a), (r0 + r1) / 2 *
                       math.sin(a), z_dial + 0.001), (r1 - r0, wpx * S, 0.002), ink, root,
                       bevel=0)  # fmt: skip
            mk.rotation_euler.z = a
        # Neon tube on four clips, ends turning down into electrode boots at 6 o'clock.
        tr = TUBE_R_PX * S
        tz = z_dial + TUBE_RISE
        b.tube(f"Neon tube {i}", tube_points(tr, tz), TUBE_THICK_PX * S, tube_off, root)
        for side in (-1, 1):
            a = math.radians(-90 + side * GAP_DEG / 2)
            ex, ey = tr * math.cos(a), tr * math.sin(a)
            b.tube(f"Neon tube end {i}", [(ex, ey, tz), (ex, ey, z_dial + 0.01)],
                   TUBE_THICK_PX * S, tube_off, root)  # fmt: skip
            b.cyl(f"Electrode boot {i}", (ex, ey, z_dial + 0.02), 0.075, 0.05, boot, root,
                  vertices=16)  # fmt: skip
        for k in range(4):
            a = math.radians(45 + 90 * k)
            b.box(f"Tube clip {i}", (tr * math.cos(a), tr * math.sin(a), z_dial + 0.035),
                  (0.03, 0.07, 0.07), brass, root, bevel=0.005).rotation_euler.z = a  # fmt: skip
        clock_roots[f"dial_{i}"] = root
        if i == target:
            glow_mat = b.mat("Neon glow lit", NEON_RED, 0.4, emission=NEON_EMISSION)
            glow_ob = b.tube("Neon glow", [(cx + x, cy + y, z) for x, y, z in
                             tube_points(tr, tz)], TUBE_THICK_PX * S * 1.12, glow_mat)  # fmt: skip
            ld = bpy.data.lights.new("Neon spill light", "POINT")
            ld.color = tuple(v / 255 for v in NEON_RED)
            ld.energy = NEON_LIGHT_W
            ld.shadow_soft_size = 1.2
            glow_light = bpy.data.objects.new("Neon spill light", ld)
            bpy.context.collection.objects.link(glow_light)
            glow_light.location = (cx, cy, tz + 0.5)
    assert glow_ob is not None and glow_light is not None
    for ob in (glow_ob, glow_light):
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, RING_START + 1)
    for ob in (glow_ob, glow_light):
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # Hands: black baton, tapered tip, no tail; brass hub with the bare minute arbor.
    hand_len = {}
    for e in hands:
        i = int(e.attrs["clock"])
        cx, cy = centres[i]
        length = float(e.geom.params["length"]) * S
        hand_len[e.id] = length
        hr = b.root(f"Hour hand {i}", (cx, cy, z_dial + 0.03))
        w0, w1 = HAND_W_PX * S / 2, HAND_TIP_PX * S / 2
        pts = [(-w0, -0.05), (w0, -0.05), (w1, length - 0.09), (0.0, length), (-w1, length - 0.09)]
        K.prism(f"Hour hand blade {i}", pts, 0.0, 0.012, hand_mat, hr)
        b.cyl(f"Hand collet {i}", (0, 0, 0.012), 0.085, 0.016, hand_mat, hr, vertices=24)
        b.cyl(f"Hub nut {i}", (0, 0, 0.03), 0.06, 0.03, brass, hr, vertices=6)
        b.cyl(f"Minute arbor {i}", (0, 0, 0.06), 0.022, 0.05, brass, hr, vertices=12)
        hr.rotation_euler.z = -math.radians(float(e.attrs["hour_angle"]))
        hand_roots[e.id] = hr

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Workshop environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.42, 0.44, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    xs = [c[0] for c in centres.values()]
    ys = [c[1] for c in centres.values()]
    mid = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    b.area("Overhead softbox", (mid[0], mid[1], 11.0), 1700 * (1 + rng.uniform(-0.06, 0.06)),
           9.0, (mid[0], mid[1], 0), (1, 0.97, 0.93))  # fmt: skip
    bpy.data.objects["Overhead softbox"].visible_camera = False
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0, -20, 20), (0, 0, 0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene
    case_r = CASE_R_PX * S
    task_pts = [
        Vector(
            (
                cx + case_r * math.cos(2 * math.pi * k / 36),
                cy + case_r * math.sin(2 * math.pi * k / 36),
                z,
            )
        )  # fmt: skip
        for cx, cy in centres.values()
        for k in range(36)
        for z in (0.0, CASE_H)
    ]
    back_pts = [Vector((mid[0] + dx, WALL_Y - 0.5, 3.0)) for dx in (-2.0, 2.0)]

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

        lo, hi = 3.0, 90.0
        assert fits(hi), "clocks do not fit the frame"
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

    clock_rects = [(cx - case_r, cy - case_r, cx + case_r, cy + case_r)
                   for cx, cy in centres.values()]  # fmt: skip
    clock_screens = [
        screen_box([(x, y, z) for x in (r[0], r[2]) for y in (r[1], r[3]) for z in (0, CASE_H)])
        for r in clock_rects
    ]

    def overlaps(r1, r2, pad=0.0) -> bool:  # noqa: ANN001
        return not (r1[2] + pad <= r2[0] or r2[2] + pad <= r1[0] or r1[3] + pad <= r2[1]
                    or r2[3] + pad <= r1[1])  # fmt: skip

    placed: list[tuple[float, float, float, float]] = []
    props_used = []

    def place(name: str, half: tuple[float, float], height: float, builder) -> None:  # noqa: ANN001
        cands = [(x * 0.5, y * 0.5) for x in range(-17, 18) for y in range(-14, 15)]
        rng.shuffle(cands)
        for px, py in cands:
            fp = (px - half[0], py - half[1], px + half[0], py + half[1])
            if abs(px) + half[0] > 9.2 or fp[1] < BENCH_Y0 + 0.2 or fp[3] > BENCH_Y1 - 0.2:
                continue
            if any(overlaps(fp, r, PROP_CLEAR) for r in clock_rects + placed):
                continue
            sb = screen_box([(x, y, z) for x in (fp[0], fp[2]) for y in (fp[1], fp[3])
                             for z in (0.0, height)])  # fmt: skip
            if not (0.03 <= sb[0] and sb[2] <= 0.97 and 0.03 <= sb[1] and sb[3] <= 0.97):
                continue
            if any(overlaps(sb, t, 0.008) for t in clock_screens):
                continue
            placed.append(fp)
            builder(px, py)
            props_used.append(name)
            return

    def transformer(px: float, py: float) -> None:
        r = b.root("Neon transformer", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.2, 0.2)
        b.box("Transformer case", (0, 0, 0.3), (1.3, 0.75, 0.6), b.mat("Transformer grey",
              (92, 96, 98), 0.5, 0.3), r, bevel=0.03)  # fmt: skip
        b.box("Transformer foot", (0, 0, 0.02), (1.55, 0.8, 0.04), m["black_ptd"], r, bevel=0.01)
        for s in (-1, 1):
            b.cyl("HV insulator", (s * 0.45, 0, 0.66), 0.08, 0.14, b.mat("Ceramic insulator",
                  (232, 228, 214), 0.25), r, vertices=16)  # fmt: skip
            b.cyl("HV terminal", (s * 0.45, 0, 0.75), 0.03, 0.06, brass, r, vertices=8)

    def soldering_station(px: float, py: float) -> None:
        r = b.root("Soldering iron stand", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.6, 0.6)
        b.box("Stand base", (0, 0, 0.04), (0.9, 0.55, 0.08), m["black_ptd"], r, bevel=0.02)
        b.cyl("Tip sponge", (-0.25, 0, 0.1), 0.16, 0.04, b.mat("Damp sponge", (196, 170, 60),
              0.9), r, vertices=16)  # fmt: skip
        b.tube("Iron holder coil", [(0.2 + 0.06 * math.cos(t), 0.06 * math.sin(t), 0.1 + 0.02 *
               t) for t in [k * 0.6 for k in range(16)]], 0.012, steel, r)  # fmt: skip
        b.cyl("Iron handle", (0.15, 0, 0.32), 0.05, 0.55, b.mat("Iron grip", (40, 60, 120), 0.5),
              r, axis="X").rotation_euler.y = math.radians(70)  # fmt: skip
        b.cyl("Solder spool", (0.6, 0.45, 0.08), 0.15, 0.14, b.mat("Solder wire", (170, 172,
              170), 0.35, 0.8), r, vertices=20)  # fmt: skip

    def multimeter(px: float, py: float) -> None:
        r = b.root("Multimeter", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.4, 0.4)
        b.box("Meter holster", (0, 0, 0.09), (0.75, 1.3, 0.18), b.mat("Meter holster yellow",
              (214, 168, 40), 0.55), r, bevel=0.05)  # fmt: skip
        b.box("Meter face", (0, 0.05, 0.185), (0.58, 1.05, 0.012), m["black_ptd"], r, bevel=0.01)
        b.box("Meter display", (0, 0.32, 0.195), (0.44, 0.24, 0.006), b.mat("LCD grey",
              (150, 160, 140), 0.3), r, bevel=0)  # fmt: skip
        b.cyl("Meter dial", (0, -0.1, 0.205), 0.14, 0.03, m["black"], r, vertices=24)

    def parts_tray(px: float, py: float) -> None:
        r = b.root("Parts tray", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.3, 0.3)
        b.box("Tray floor", (0, 0, 0.01), (1.0, 0.7, 0.02), m["alu"], r, bevel=0.005)
        for (x, y, w, h) in ((0, 0.34, 1.0, 0.03), (0, -0.34, 1.0, 0.03), (0.49, 0, 0.03, 0.7),
                             (-0.49, 0, 0.03, 0.7)):  # fmt: skip
            b.box("Tray rim", (x, y, 0.05), (w, h, 0.1), m["alu"], r, bevel=0.005)
        for k in range(9):
            b.cyl("Loose screw", (rng.uniform(-0.38, 0.38), rng.uniform(-0.25, 0.25), 0.03),
                  0.018, 0.06, steel, r, axis="X", vertices=8)  # fmt: skip

    def screwdriver(px: float, py: float) -> None:
        r = b.root("Screwdriver", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.5, 0.5)
        b.cyl("Screwdriver handle", (-0.35, 0, 0.06), 0.06, 0.5, b.mat("Handle red-brown",
              (120, 52, 36), 0.4), r, axis="X")  # fmt: skip
        b.cyl("Screwdriver shaft", (0.2, 0, 0.06), 0.016, 0.6, steel, r, axis="X")

    place("transformer", (0.8, 0.45), 0.85, transformer)
    place("soldering_station", (0.8, 0.7), 0.6, soldering_station)
    place("multimeter", (0.45, 0.7), 0.25, multimeter)
    place("parts_tray", (0.55, 0.4), 0.12, parts_tray)
    place("screwdriver", (0.65, 0.3), 0.12, screwdriver)

    # ---------------------------------------------------------------- hand visibility
    dg = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation.copy()
    for e in hands:
        i = int(e.attrs["clock"])
        cx, cy = centres[i]
        ux, uy = hand_direction(float(e.attrs["hour_angle"]))
        p = Vector((cx + 0.6 * hand_len[e.id] * ux, cy + 0.6 * hand_len[e.id] * uy,
                    z_dial + 0.036))  # fmt: skip
        ray = (p - eye).normalized()
        hit, _, _, _, ob, _ = scene.ray_cast(dg, eye, ray, distance=(p - eye).length + 0.05)
        if not (hit and ob is not None and ob.name.startswith("Hour hand")):
            raise ValueError(f"{rec.clip_id}: {e.id} hidden from the camera ({ob and ob.name})")

    # ---------------------------------------------------------------- anchors
    def hand_anchor(e):  # noqa: ANN001, ANN202
        i = int(e.attrs["clock"])
        cx, cy = centres[i]
        ux, uy = hand_direction(float(e.attrs["hour_angle"]))
        length = float(e.geom.params["length"]) * S
        point = (cx + 0.8 * length * ux, cy + 0.8 * length * uy, z_dial + 0.042)
        return lambda f: point

    def dial_anchor(i: int):  # noqa: ANN202
        # On the bare dial half way out, opposite the hand (the hand has no tail).
        cx, cy = centres[i]
        ux, uy = hand_direction(float(hands_by_clock[i].attrs["hour_angle"]))
        rr = 0.5 * float(dials[i].attrs["radius"]) * S
        point = (cx - rr * ux, cy - rr * uy, z_dial + 0.001)
        return lambda f: point

    tcx, tcy = centres[target]
    a4 = math.radians(-30.0)  # 4 o'clock on the dial (world angle from +x)
    tr = TUBE_R_PX * S
    ring_pt = (tcx + tr * math.cos(a4), tcy + tr * math.sin(a4), z_dial + TUBE_RISE)
    anchors = {e.id: hand_anchor(e) for e in hands}
    anchors.update({f"dial_{i}": dial_anchor(i) for i in dials})
    anchors["ring"] = lambda f: ring_pt

    def key(f: int) -> str:
        return "lit" if f >= RING_START else "off"

    return Built(
        camera=cam,
        entity_objects={
            **{eid: [r] for eid, r in hand_roots.items()},
            **{eid: [r] for eid, r in clock_roots.items()},
            "ring": [glow_ob],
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
            "framing_includes_wall": with_back,
            "target_clock": target,
            "hour_angles": [round(float(e.attrs["hour_angle"]), 3) for e in hands],
            "props": props_used,
        },
        state_key=key,
    )
