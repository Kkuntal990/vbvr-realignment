"""G-132 training design (new, no eval card): the missing piece of a stained-glass panel.

Concepts considered (plan section 6.3; seed S20, stained-glass assembly bench):

1. **Stained-glass repair bench (chosen).** A leaded glass medallion (the source's base
   shape: round, hexagonal or pentagonal) lies on its paper pattern at the back of a
   glazier's bench with its centre piece missing: an empty cut-out lined with lead came,
   through which the white pattern paper shows (the source's empty, outlined hole). In
   front, a glazier's light box holds four cut glass pieces of the cut-out's shape, each
   with a copper-foiled edge, each on its own frosted window inside a red ring lamp. Nothing
   moves: the answer is shown by the answer window's ring lamp lighting up. Physically
   plausible: glass pieces lie still on a flat lit surface; a piece the size of the gap
   would fill it exactly.
2. **Glazed ceramic tile inlay** (S07: a tiled trivet with one missing tile, four loose
   tiles). Plausible, but the panel would be one more tile-on-bench scene; the stained-glass
   lead came, copper foil and the bright pattern paper read the hole and the piece
   outlines more crisply than grout lines. Not chosen.
3. **Wooden inset puzzle board with four wooden pieces.** Rejected: a wooden shape board
   with loose shaped pieces is the Out-of-Domain O-46 "shape sorter" scene class (shaped
   cakes into marked destinations) and the child's-toy reading invites a "push the piece
   in" motion the source never shows.

Separation check (cards.json, Out-of-Domain): O-46 (shaped cakes and marked destinations),
G-168 (picture-frame glazing order, workshop bench, glazed frames), G-189 (LEGO brick
alignment), G-248 (iced biscuit silhouettes), O-56 (steel food moulds), G-174 (ceramic
bowls). None stages leaded glass, copper-foiled pieces or a light box; this design uses no
eval environment or kit. In-Domain sibling for the task (O-21, LEGO puzzle) is not reused.

Geometry and sizes. The source draws the puzzle and the choices at different scales: the
puzzle is a copy zoomed by ``base_size / 165`` (adapter docstring), so on screen the hole
and its exact piece differ in size, and ``base_size`` is a display zoom only. A physical
gap and its piece must be the same size, so here one scale serves both: every piece and the
hole get circumradius ``K_SIZE * size`` (the parameter itself; the source's drawn radius
``1.426 size - 44.8`` is this plus a constant offset, which keeps order and equality and
shrinks ratios so that the smallest piece, size 40, still spans ~30 px at 512^2). The panel
always has circumradius ``PANEL_R`` (the source's constant 165 in candidate scale). Shape
classes, orientations (triangle pointing right, square axis-aligned, pentagon and hexagon
vertex up), left-to-right slot order and the answer slot are the record's.

Mark: the source's red circle around the answer is a red ring lamp around each of the four
windows, present and unlit from frame 0 (answer-blind first frame); the answer's lamp is
switched on at frame 6 and brightens linearly to full at frame 29 (the source ring grows
over the same frames), then holds. Colour is not task state (the source picks candidate
colours at random, and the raw prompt says not to use them): glass colours follow the
parameters, near-black glass lifted to ``DARK_FLOOR``, and no colour identity is declared.

Not staged: the grey choice cards and the separator rule (diagram furniture).

Probe history: probe 1 (8/8) rendered opaque glass that read as enamel and left the lower
third of the frame empty bench; probe 2 made the glass partly translucent (the copper foil
is a rim, so the lit windows glow through the pieces) and framed the sheet-glass rack in.
"""

from __future__ import annotations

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

FAMILY = "G-132"
VERSION = "g132-v1"
K_SIZE = 0.0145  # world circumradius per size unit (size 40 -> 0.58, 90 -> 1.305)
PANEL_R = 2.2
PANEL_Y = 2.55
ROW_Y = -2.35
PITCH = 3.05
PORT_R = 1.36
RING_R, RING_TUBE = 1.44, 0.055
BOX = (13.0, 3.6, 0.5)  # light box (w, d, h)
PAPER_Z = 0.012
GLASS_T = 0.07
CAME_R = 0.06
FOIL = 0.035
DARK_FLOOR = 40
GLASS_TRANSMISSION = 0.55  # probe 1: opaque glass read as enamel or plastic
MARK_ON, MARK_FULL = 6, 29
LAMP_EMISSION = 9.0
EXPOSURE_EV = -1.0
CAM_ELEV, CAM_AZIM, CAM_LENS = 56.0, 6.0, 50.0
FRAME_MARGIN = 0.04
SIDES = {"triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6}
PHASE = {"triangle": 0.0, "square": 45.0, "pentagon": 90.0, "hexagon": 90.0}
PROMPT_RULES = [
    (
        "The scene has two separated areas: a top PUZZLE area and a bottom CHOICES area.",
        "A stained-glass workbench has two separated areas: a back PUZZLE area with a leaded "
        "glass panel on its paper pattern, and a front CHOICES area on a light box.",
    ),
    (
        "In the PUZZLE area, the center shape has a missing cut-out.",
        "In the PUZZLE area, the glass panel has a missing cut-out in its centre.",
    ),
    (
        "In the CHOICES area, there are 4 candidate pieces.",
        "In the CHOICES area, there are 4 candidate glass pieces, each on its own window "
        "inside an unlit red ring lamp.",
    ),
    (
        "Circle the correct option with a red circle",
        "Circle the correct option by lighting its red ring lamp",
    ),
]


def outline(shape: str, r: float, cx: float = 0.0, cy: float = 0.0, n_round: int = 72):
    """World outline (counter-clockwise, y back) of circumradius ``r``.

    Canvas angles are measured with y up, so a canvas vertex at ``PHASE`` degrees maps to the
    same angle in world xy (world y = canvas up).
    """
    if shape == "circle":
        return [(cx + r * math.cos(math.tau * k / n_round), cy + r * math.sin(math.tau * k / n_round))
                for k in range(n_round)]  # fmt: skip
    n, ph = SIDES[shape], math.radians(PHASE[shape])
    return [(cx + r * math.cos(ph + math.tau * k / n), cy + r * math.sin(ph + math.tau * k / n))
            for k in range(n)]  # fmt: skip


def offset_r(shape: str, r: float, d: float) -> float:
    """Circumradius of the outline whose edges lie ``d`` outside those of radius ``r``."""
    if shape == "circle":
        return r + d
    return r + d / math.cos(math.pi / SIDES[shape])


def boundary_dist(shape: str, r: float, theta: float) -> float:
    """Distance from the centre to the outline of radius ``r`` along direction ``theta``."""
    if shape == "circle":
        return r
    n, ph = SIDES[shape], math.radians(PHASE[shape])
    sector = math.tau / n
    u = (theta - ph) % sector - sector / 2
    return r * math.cos(math.pi / n) / math.cos(u)


def prism(name: str, pts: list, z0: float, z1: float, material, parent=None):  # noqa: ANN001, ANN201
    """Closed extrusion of a counter-clockwise outline, normals outward."""
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = b.mesh(name, verts, faces, material, parent)
    return ob


def slab_with_hole(name: str, outer: list, inner: list, z0: float, t: float, material):  # noqa: ANN001, ANN201
    """A flat slab with a through-hole: a filled 2-D curve (inner spline = hole), extruded."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = t / 2
    for loop in (outer, inner):
        sp = cu.splines.new("POLY")
        sp.points.add(len(loop) - 1)
        for p, (x, y) in zip(sp.points, loop):
            p.co = (x, y, 0.0, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    ob.location = (0, 0, z0 + t / 2)
    ob.data.materials.append(material)
    return ob


def came(name: str, loop: list, z: float, material, parent=None):  # noqa: ANN001, ANN201
    """Lead came along a closed outline: a rounded bead on top of the glass edge."""
    ob = b.tube(name, [(x, y, z) for x, y in loop] + [(loop[0][0], loop[0][1], z)], CAME_R,
                material, parent)  # fmt: skip
    ob.data.splines[0].use_cyclic_u = True
    return ob


def glass(name: str, rgb: tuple):  # noqa: ANN201
    """Cathedral sheet glass: the parameter colour, partly translucent (it glows over the lit
    windows and lets the pattern paper show through the panel), faint hammered texture."""
    rgb = tuple(int(v) for v in rgb)
    if max(rgb) < DARK_FLOOR:
        rgb = tuple(v + DARK_FLOOR - max(rgb) for v in rgb)
    m = b.mat(f"{name} {rgb}", rgb, 0.22, transmission=GLASS_TRANSMISSION, noise=0.12)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Specular IOR Level"].default_value = 0.35
    bs.inputs["Coat Weight"].default_value = 0.25
    bs.inputs["IOR"].default_value = 1.52
    return m


def set_visible(ob, on: bool, frame: int) -> None:  # noqa: ANN001
    """Keyed render/viewport visibility from ``frame`` (1-based) on."""
    ob.hide_render = not on
    ob.hide_viewport = not on
    ob.keyframe_insert("hide_render", frame=frame)
    ob.keyframe_insert("hide_viewport", frame=frame)


def lamp_strength(f: int) -> float:
    """Emission of the answer's ring lamp on frame ``f`` (0-based)."""
    if f < MARK_ON:
        return 0.0
    return LAMP_EMISSION * (min(f, MARK_FULL) - MARK_ON) / (MARK_FULL - MARK_ON)


def panel(rec: TaskRecord, m: dict) -> tuple:
    """The leaded panel with its empty centre on the pattern paper; returns (root, gap patch)."""
    base, gap = rec.entity("base"), rec.entity("gap")
    bshape, gshape = base.attrs["shape"], gap.attrs["shape"]
    rg = K_SIZE * gap.attrs["size"]
    root = b.root("Leaded glass panel", (0, PANEL_Y, 0))
    paper = b.mat("Glazier pattern paper", (240, 238, 230), 0.9, noise=0.06)
    b.box("Pattern paper", (0, PANEL_Y, PAPER_Z / 2), (6.4, 6.0, PAPER_Z), paper, bevel=0)
    ink = b.mat("Pattern pencil line", (52, 52, 56), 0.8)
    outer_line = outline(bshape, offset_r(bshape, PANEL_R, 0.22), 0, PANEL_Y)
    b.tube("Pattern outline", [(x, y, PAPER_Z + 0.002) for x, y in outer_line]
           + [(outer_line[0][0], outer_line[0][1], PAPER_Z + 0.002)], 0.012, ink)  # fmt: skip
    # The cut-out as the paper shows it through the gap (the "gap" entity's mask).
    patch = prism("Pattern paper under the missing piece", outline(gshape, rg, 0, PANEL_Y),
                  PAPER_Z + 0.0005, PAPER_Z + 0.002, paper)  # fmt: skip
    gl = glass("Panel glass", base.color)
    z0 = PAPER_Z + 0.004
    slab = slab_with_hole("Panel glass", outline(bshape, PANEL_R), outline(gshape, rg), z0,
                          GLASS_T, gl)  # fmt: skip
    slab.parent = root
    lead = b.mat("Lead came", (74, 76, 80), 0.45, 0.35, noise=0.1)
    zt = z0 + GLASS_T
    came("Outer lead came", outline(bshape, offset_r(bshape, PANEL_R, CAME_R * 0.4)), zt, lead,
         root)  # fmt: skip
    came("Gap lead came", outline(gshape, offset_r(gshape, rg, CAME_R)), zt, lead, root)
    # Radial cames from the gap to the rim: the panel is several pieces of one glass colour.
    if bshape == "circle":
        angles = [math.radians(90 + 45 * k) for k in range(8)]
    else:
        angles = [math.radians(PHASE[bshape]) + math.tau * k / SIDES[bshape]
                  for k in range(SIDES[bshape])]  # fmt: skip
    for th in angles:
        r0 = boundary_dist(gshape, offset_r(gshape, rg, CAME_R), th)
        r1 = boundary_dist(bshape, PANEL_R, th)
        b.tube("Radial lead came", [(r0 * math.cos(th), r0 * math.sin(th), zt),
                                    (r1 * math.cos(th), r1 * math.sin(th), zt)],
               CAME_R * 0.85, lead, root)  # fmt: skip
    # Solder joints where the radial cames meet the rim.
    solder = b.mat("Solder joint", (168, 170, 166), 0.3, 0.8)
    for th in angles:
        r1 = boundary_dist(bshape, PANEL_R, th)
        b.sphere("Solder joint", (r1 * math.cos(th), r1 * math.sin(th), zt + 0.01), 0.09, solder,
                 root, scale=(1, 1, 0.45))  # fmt: skip
    return root, patch


def piece(i: int, e, m: dict, z: float):  # noqa: ANN001, ANN201
    """One cut, copper-foiled glass piece lying on light-box window ``i``."""
    x = (i - 1.5) * PITCH
    r = K_SIZE * e.attrs["size"]
    shape = e.attrs["shape"]
    root = b.root(f"Cut glass piece {i}", (x, ROW_Y, z))
    foil = b.mat("Copper foil", (176, 104, 58), 0.35, 0.85)
    r_in = max(r - FOIL, r * 0.8)
    # The foil is a rim around the edge only, so the lit window shows through the glass.
    rim = slab_with_hole("Copper foil edge", outline(shape, r), outline(shape, r_in), 0.001,
                         GLASS_T, foil)  # fmt: skip
    rim.parent = root
    prism("Cut glass", outline(shape, r_in), 0.002, GLASS_T + 0.004, glass("Cut glass", e.color),
          root)  # fmt: skip
    return root


def light_box(m: dict, ans: int) -> tuple:
    """The glazier's light box with four windows and four ring lamps; returns (glow, top z)."""
    wood = m["walnut"]
    w, d, h = BOX
    b.box("Light box case", (0, ROW_Y, h / 2), (w, d, h), wood, bevel=0.05)
    top = b.mat("Light box top", (232, 230, 222), 0.55)
    b.box("Light box top panel", (0, ROW_Y, h + 0.01), (w - 0.3, d - 0.3, 0.02), top, bevel=0.005)
    window = b.mat("Frosted lit window", (248, 246, 238), 0.4, emission=1.2)
    ring_off = b.mat("Ring lamp lens", (96, 22, 20), 0.3)
    zt = h + 0.02
    for i in range(4):
        x = (i - 1.5) * PITCH
        b.cyl("Frosted window", (x, ROW_Y, zt + 0.0045), PORT_R, 0.008, window, vertices=72)
        b.torus("Ring lamp", (x, ROW_Y, zt + 0.02), RING_R, RING_TUBE, ring_off)
    b.box("Light box switch", (w / 2 - 0.5, ROW_Y - d / 2 - 0.02, h / 2), (0.35, 0.06, 0.2),
          m["black_ptd"], bevel=0.02)  # fmt: skip
    # The answer's lamp as lit: present only from MARK_ON, brightening to MARK_FULL.
    lit = bpy.data.materials.new("Ring lamp lit")
    lit.use_nodes = True
    bs = lit.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = b.rgba((150, 24, 20))
    bs.inputs["Roughness"].default_value = 0.3
    bs.inputs["Emission Color"].default_value = b.rgba((255, 30, 18))
    for f in range(MARK_ON, MARK_FULL + 1):
        bs.inputs["Emission Strength"].default_value = lamp_strength(f)
        bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=f + 1)
    x = (ans - 1.5) * PITCH
    glow = b.torus("Ring lamp lit", (x, ROW_Y, zt + 0.02), RING_R, RING_TUBE * 1.08, lit)
    set_visible(glow, False, 1)
    set_visible(glow, True, MARK_ON + 1)
    return glow, zt + 0.008


def studio_props(m: dict, rng) -> None:  # noqa: ANN001
    """Glazier's tools and a glass rack, outside the panel and the light box."""
    # Soldering iron in its coil stand (right).
    sx, sy = 7.4, 2.0
    b.box("Iron stand base", (sx, sy, 0.06), (1.4, 1.0, 0.12), m["iron"], bevel=0.03)
    coil = [(sx + 0.18 * math.cos(t) , sy - 0.2 + t * 0.075, 0.55 + 0.18 * math.sin(t))
            for t in [k * 0.35 for k in range(36)]]  # fmt: skip
    b.tube("Iron stand coil", coil, 0.025, m["steel"])
    b.cyl("Soldering iron handle", (sx - 0.1, sy - 1.3, 0.42), 0.16, 1.5, m["black"], axis="Y")
    b.cyl("Soldering iron shaft", (sx - 0.1, sy + 0.4, 0.5), 0.07, 1.9, m["steel"], axis="Y")
    b.tube("Soldering iron cable", [(sx - 0.1, sy - 2.05, 0.42), (sx + 0.4, sy - 2.6, 0.1),
                                     (sx + 1.6, sy - 3.0, 0.05)], 0.05, m["black"])  # fmt: skip
    # Copper foil tape roll and a solder spool (right, front).
    b.cyl("Copper foil roll", (6.9, -1.0, 0.12), 0.55, 0.24, m["copper"])
    b.cyl("Foil roll core", (6.9, -1.0, 0.125), 0.3, 0.26, m["kraft"])
    b.cyl("Solder spool", (7.6, -3.0, 0.3), 0.42, 0.6, b.mat("Solder wire", (170, 172, 170), 0.3, 0.8))
    b.cyl("Solder spool flange", (7.6, -3.0, 0.62), 0.6, 0.05, m["black_ptd"])
    # Glass cutter, grozing pliers and a flux bottle (left).
    cut = b.root("Pistol-grip glass cutter", (-7.2, 1.0, 0.0))
    b.cyl("Cutter grip", (0, 0, 0.2), 0.2, 1.4, b.mat("Cutter grip", (40, 92, 160), 0.5), cut,
          axis="Y")  # fmt: skip
    b.cyl("Cutter head", (0, 0.95, 0.15), 0.08, 0.5, m["steel"], cut, axis="Y")
    b.cyl("Cutter wheel", (0, 1.22, 0.08), 0.07, 0.03, m["steel"], cut, axis="X")
    cut.rotation_euler.z = math.radians(rng.uniform(-30, -10))
    pl = b.root("Grozing pliers", (-7.0, 3.6, 0.06))
    for side in (-1, 1):
        b.box("Plier handle", (side * 0.18, -0.6, 0), (0.16, 1.6, 0.12),
              b.mat("Plier grip", (190, 40, 36), 0.6), pl, bevel=0.05)  # fmt: skip
        b.box("Plier jaw", (side * 0.06, 0.55, 0), (0.12, 0.7, 0.1), m["iron"], pl, bevel=0.03)
    pl.rotation_euler.z = math.radians(rng.uniform(15, 35))
    b.cyl("Flux bottle", (-7.6, -1.6, 0.45), 0.32, 0.9, b.mat("Flux bottle", (226, 220, 196), 0.3))
    b.cyl("Flux brush handle", (-7.6, -1.6, 1.15), 0.04, 0.8, m["maple"])
    # Rack of standing sheet glass at the back.
    rack = b.root("Sheet glass rack", (0.0, 7.4, 0.0))
    b.box("Rack base", (0, 0, 0.15), (9.0, 1.4, 0.3), m["walnut"], rack, bevel=0.03)
    for k in range(7):
        b.box("Rack divider", (-4.2 + k * 1.4, 0, 1.3), (0.1, 1.2, 2.3), m["walnut"], rack, bevel=0.01)
    tints = [(120, 30, 40), (40, 90, 150), (190, 150, 40), (60, 120, 70), (140, 70, 140),
             (220, 210, 190)]  # fmt: skip
    for k, c in enumerate(tints):
        sheet = b.mat(f"Rack sheet glass {k}", c, 0.08, transmission=0.6)
        b.box("Rack glass sheet", (-3.5 + k * 1.4, 0.1 * (k % 2), 1.55), (0.03, 1.0, 2.6),
              sheet, rack, bevel=0)  # fmt: skip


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
    """Build the bench, panel, light box and pieces for one record."""
    rng = ctx.rng("g132")
    m = st.mats()
    st.room(m, "ply", (206, 200, 188), 9.5, -14.0, 22.0, floor_z=-st.TABLE_H)
    st.bench(m, size=(23.0, 15.0), top="maple", frame="walnut")
    root, patch = panel(rec, m)
    mark = rec.entity("mark")
    ans = int(mark.attrs["target"].split("_")[1])
    glow, zt = light_box(m, ans)
    cands = [rec.entity(f"cand_{i}") for i in range(4)]
    pieces = [piece(i, e, m, zt) for i, e in enumerate(cands)]
    studio_props(m, rng)
    b.studio("art_studio_2k.hdr", jitter(rng, 0.5, 0.08))
    b.area("Close-up softbox", (0, 0, 12), jitter(rng, 1400, 0.08), 14, (0, 0, 0),
           (1, 0.97, 0.92))  # fmt: skip
    bpy.data.objects["Close-up softbox"].rotation_euler = (0.0, 0.0, 0.0)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    lit = bpy.data.materials["Ring lamp lit"].node_tree.animation_data
    if lit and lit.action:
        for fc in lit.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
    w, d = BOX[0] / 2, BOX[1] / 2
    pts = [(sx * w, ROW_Y + sy * d, 0.0) for sx in (-1, 1) for sy in (-1, 1)]
    pts += [(sx * (PANEL_R + 0.3), PANEL_Y + sy * (PANEL_R + 0.3), 0.0) for sx in (-1, 1)
            for sy in (-1, 1)]  # fmt: skip
    # The sheet-glass rack's top edge too: probe 1 framed the light box alone and left the
    # lower third of the frame empty bench.
    pts += [(sx * 4.6, 7.4, 2.9) for sx in (-1, 1)]
    cam = fit_camera(Vector((0.0, 0.2, 0.0)), pts)
    gshape, rg = rec.entity("gap").attrs["shape"], K_SIZE * rec.entity("gap").attrs["size"]
    # Base anchor: on the glass, halfway between the gap came and the rim, towards the back.
    th = math.radians(90.0)
    rb = (boundary_dist(gshape, offset_r(gshape, rg, 2 * CAME_R), th)
          + boundary_dist(rec.entity("base").attrs["shape"], PANEL_R, th)) / 2  # fmt: skip
    zg = PAPER_Z + 0.004 + GLASS_T
    anchors = {
        "base": lambda f: (0.0, PANEL_Y + rb, zg),
        "gap": lambda f: (0.0, PANEL_Y, PAPER_Z + 0.002),
        "mark": lambda f: ((ans - 1.5) * PITCH, ROW_Y - RING_R, zt + 0.02),
    }
    for i in range(4):
        anchors[f"cand_{i}"] = (lambda x: lambda f: (x, ROW_Y, zt + GLASS_T))((i - 1.5) * PITCH)
    ents = {"base": [root], "gap": [patch], "mark": [glow]}
    ents.update({f"cand_{i}": [p] for i, p in enumerate(pieces)})

    def state_key(f: int) -> str:
        return f"lamp {round(lamp_strength(f), 4)} {f >= MARK_ON}"

    return Built(
        camera=cam,
        entity_objects=ents,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],  # colour is not task state (see docstring)
            "k_size": K_SIZE,
            "panel_r": PANEL_R,
            "answer_slot": ans,
            "gap_r": round(rg, 4),
            "piece_r": [round(K_SIZE * e.attrs["size"], 4) for e in cands],
            "camera": {"elevation": CAM_ELEV, "azimuth": CAM_AZIM, "lens": CAM_LENS},
        },
        state_key=state_key,
    )
