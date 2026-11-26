"""G-163 training design (new, no bench samples): house-number tiles under a layout laser.

**Task.** 5-9 distinct digits (always including 1 and 9) scattered over the canvas; a red
circle grows round digit 1 and round digit 9 from frame 3 (radius ~10 px) to full size on
frame 10 and stays; no other digit is circled.

**Three candidate concepts** (plan 6.3, step 2; Appendix B seed "house-number tiles"):

1. *Hand-painted ceramic house-number tiles laid out on a tile maker's bench under a layout
   laser* (chosen). One glazed tile per digit (a Victorian-style house-number tile: cream
   glaze, rounded glazed edges, a painted cobalt border line with corner dots and the
   numeral), laid out where the source puts its digits on kraft layout paper. The red
   circle is drawn by the workshop's galvo layout laser (the overhead line/template
   projectors used in stone, tile and composite shops), mounted on a wall arm at the back
   of the bench: nothing on the tiles changes, and a projected circle can start small on
   the tile face and widen past its edges exactly as the source circle grows. Nothing moves.
2. *Brass house numerals on a sign shop's display wall, each with an LED halo ring*.
   Rejected: illuminated house numbers light white, a red ring per numeral is not a real
   product, and a ring lamp cannot grow - only the source's timing would carry over (the
   G-141 compromise), not its growth; a head-on wall also reads as a diagram.
3. *Enamel house-number plates in a reclamation yard crate*. Rejected: plates stacked or
   leaning in a crate overlap and hide each other's digits, and the source's free 2-D
   scatter (any two digits >= 191 px apart) has no reason to exist there.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards
(``vendor_eval_r2/cards.json``): the symbol/number near twins G-247 (chalk characters on a
blackboard, ``blackboard``), G-160 (parcel scales, ``warehouse_floor``), G-219 (coffee mugs,
``kitchen_counter``), O-5 / O-58-O-61 (wooden toys, iced shortbread, climbing holds) use no
ceramic tiles, layout paper, laser projector or tile studio. (In-Domain G-41 uses wooden
number tiles on a puzzle board: a different object, material and place.)

**Scene.** A tile maker's studio bench (thick oiled timber top on painted legs) with a sheet
of kraft layout paper, a cream wall behind with a shelf of glaze jars and bisque tiles, and
the layout laser on a steel wall arm above the back of the bench. Context props (placed per
clip by a layout solver on the free bench, never on the paper, never in front of a tile on
screen): glaze jars, a jar of brushes, a stack of blank bisque tiles, a sponge, tile nippers
and an order sheet. Art-studio HDRI plus one softbox centred over the tiles; Standard view at
``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (1 mm at 1 unit = 10 cm), canvas up = world +y
(away from the camera). Each tile (``TILE`` px = 13.6 cm square, a small nuisance rotation)
is centred on its digit's ink box from the record (``attrs["ink_box"]``; the source draws the
glyph ~30 px below its ``position``) and carries its record value as the painted numeral.
The laser circle is centred on the tile and grows on the source's schedule
(``adapters.g163.ring_outer`` with the full radius ``LASER_R``, the stroke from
``ring_width``): ~1 cm on the numeral on frame 3, past the tile corners from frame 9, full
size (clear of the corners by ``LASER_R - TILE / sqrt 2`` px) from frame 10. Its radius is the
design's, not the source glyph's (``r_full`` 89-110 px): any two digits are >= 191 px apart
(Chebyshev), so a ring of ``LASER_R`` never touches a neighbouring tile. The circle lies on the
paper and on the tile face it crosses (vertical projection; the 1 cm step is not visible).

Numerals are DejaVu Sans Mono (bundled with Blender), matte: Blender's default text font
draws "1" as a bare bar that reads as "I", and glossy paint mirrored the softbox grey on
the near tiles (both seen in g163-probe1). The camera (``CAM_ELEV``, perspective) is fitted
to the tiles and full laser circles and also takes in the laser head and the back of the
bench when that costs at most ``BACK_FIT_COST`` in distance, else the laser head alone up to
``LASER_FIT_COST`` (g163-probe1 framed the paper alone and the laser was out of shot;
g163-probe2 still left it out on 1 of 8 clips at a 1.32 bound).

Entities: ``digit_v`` -> tile v (all parts); ``ring_t`` -> the laser circle round tile t (one
mesh per growth frame, absent before frame 3, so the first frame is answer-blind). Anchors
(from the record, not the build): each tile's centre on its glaze, and the front point of
each circle at that frame's radius. Colour carries no task information (all tiles are the
same product; the prompt names no colour except the red mark), so no identity pairs.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/g163.py`` by path (the ``adapters`` package imports pyarrow, which Blender's
    Python does not have)."""
    name = "think_gen.blender_train.adapters.g163"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "g163.py"
    spec = importlib.util.spec_from_file_location("think_gen_blender_train_g163_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ad = _load_adapter()
FAMILY = "G-163"
VERSION = "g163-v3"
S = 0.01  # world units per source px
TILE = 136.0  # tile side (px)
TILE_T = 0.10  # tile thickness (world)
PAPER_Z = 0.004  # top of the layout paper
TILE_ROT = 2.0  # max nuisance rotation (deg)
BORDER_IN, BORDER_W = 0.095, 0.022  # painted border: inset from the edge, line width (world)
NUMERAL_H = 0.80  # numeral height (world) on a 1.36 tile
NUMERAL_FONT = "DejaVuSansMono.woff2"  # bundled with Blender 4.3 (datafiles/fonts)
LASER_R = 108.0  # full laser circle outer radius (px)
LASER_RGB = (255, 28, 18)
LASER_EMISSION = 9.0
LASER_SEG = 160
EXPOSURE_EV = -1.0
CAM_ELEV, CAM_AZIM, CAM_LENS = 50.0, 8.0, 50.0
FRAME_MARGIN = 0.035
BENCH = (-8.6, 8.6, -7.2, 7.4)  # bench top x0, x1, y0, y1 (world)
PAPER = 5.75  # half side of the kraft layout paper (world)
WALL_Y = 8.0
# Take in the back of the bench and the laser head if that costs at most BACK_FIT_COST in
# camera distance, else the laser head alone up to LASER_FIT_COST (else the tiles alone).
BACK_FIT_COST, LASER_FIT_COST = 1.4, 1.6
HEAD = (0.0, 6.45, 2.7)  # layout laser head (world), above the back of the bench
PROMPT_RULES = [
    (
        "The image shows a subset of digits chosen from 1 to 9 placed in different positions.",
        "Ceramic house-number tiles lie on a tile maker's bench; their digits are a subset of "
        "1 to 9, placed in different positions.",
    ),
    (
        "Draw a red circle around digit 1 and digit 9, and around no other digits.",
        "Draw a red laser circle around the tile with digit 1 and the tile with digit 9, and "
        "around no other tiles.",
    ),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def tile_centre(e) -> tuple[float, float]:  # noqa: ANN001 - record entity
    """Canvas centre of a digit's tile: the centre of its record ink box."""
    x0, y0, x1, y1 = e.attrs["ink_box"]
    return (x0 + x1) / 2, (y0 + y1) / 2


def laser_outer(f: int) -> float:
    """Outer radius (px) of the design's laser circle on frame ``f`` (source schedule)."""
    return ad.ring_outer(LASER_R, f)


def inside_tile(px: float, py: float, cx: float, cy: float, rot: float, half: float) -> bool:
    """Whether world point (px, py) lies on a tile centred (cx, cy), rotated ``rot`` rad."""
    c, s = math.cos(-rot), math.sin(-rot)
    dx, dy = px - cx, py - cy
    return abs(dx * c - dy * s) <= half and abs(dx * s + dy * c) <= half


def hdri_world(name: str, strength: float) -> None:
    """Art-studio HDRI as the only ambient light (no side lights: one softbox does the rest)."""
    import bpy
    import render_designs as b

    world = bpy.data.worlds.new(name)
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.5, 0.5, 0.52, 1)
    bg.inputs["Strength"].default_value = strength
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])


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
    digits = [e for e in rec.entities if e.kind == "digit"]
    rings = [e for e in rec.entities if e.kind == "answer_ring"]
    half = TILE * S / 2

    # ---------------------------------------------------------------- studio and bench
    b.box("Studio floor", (0, 0, -7.9), (70, 70, 0.2), b.pbr("Concrete034", (150, 146, 138),
          0.6), bevel=0)  # fmt: skip
    wall = va.surface("Studio wall limewash", (222, 214, 196), 0.9, 6, 0.08)
    b.box("Back wall", (0, WALL_Y + 0.15, 4.0), (70, 0.3, 24.0), wall, bevel=0)
    timber = b.pbr("Wood051", (168, 128, 86), 0.45)
    bx0, bx1, by0, by1 = BENCH
    b.box("Bench top", ((bx0 + bx1) / 2, (by0 + by1) / 2, -0.35), (bx1 - bx0, by1 - by0, 0.7),
          timber, bevel=0.04)  # fmt: skip
    legs = b.mat("Bench leg paint", (58, 72, 70), 0.6)
    for x in (bx0 + 0.6, bx1 - 0.6):
        for y in (by0 + 0.6, by1 - 0.6):
            b.box("Bench leg", (x, y, -4.2), (0.55, 0.55, 7.2), legs, bevel=0.03)
    b.box("Bench stretcher", (0, by1 - 0.6, -6.6), (bx1 - bx0 - 1.2, 0.3, 0.35), legs, bevel=0.02)
    kraft = va.surface("Kraft layout paper", (184, 150, 108), 0.88, 30, 0.04)
    b.box("Kraft layout paper", (0, 0, PAPER_Z / 2), (2 * PAPER, 2 * PAPER, PAPER_Z), kraft,
          bevel=0)  # fmt: skip
    tape = b.mat("Masking tape", (222, 206, 160), 0.8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            t = b.box("Masking tape", (sx * (PAPER - 0.05), sy * (PAPER - 0.05), PAPER_Z + 0.002),
                      (0.75, 0.22, 0.004), tape, bevel=0)  # fmt: skip
            t.rotation_euler.z = math.radians(45 * sx * sy)

    # Shelf of glaze jars and bisque tiles on the wall (behind every tile, z > 2).
    shelf_z = 4.8
    b.box("Wall shelf", (0, WALL_Y - 0.45, shelf_z), (16.0, 0.9, 0.12), timber, bevel=0.02)
    for x in (-6.5, 0.0, 6.5):
        b.box("Shelf bracket", (x, WALL_Y - 0.25, shelf_z - 0.4), (0.08, 0.5, 0.7),
              m["black_ptd"], bevel=0.01)  # fmt: skip
    jar_cols = [(46, 84, 150), (196, 160, 60), (64, 120, 88), (168, 72, 52), (232, 226, 210)]
    for k in range(9):
        x = -7.0 + 1.55 * k + rng.uniform(-0.2, 0.2)
        col = jar_cols[k % len(jar_cols)]
        jar_mat = b.mat(f"Shelf glaze {k}", col, 0.35)
        b.lathe("Shelf glaze jar", [(0, 0.2), (0.02, 0.24), (0.62, 0.24), (0.66, 0.2),
                                    (0.7, 0.2)], m["glassy"],
                center=(x, WALL_Y - 0.45, shelf_z + 0.06))  # fmt: skip
        b.cyl("Shelf glaze fill", (x, WALL_Y - 0.45, shelf_z + 0.3), 0.2, 0.45, jar_mat,
              vertices=20)  # fmt: skip
        b.cyl("Shelf jar lid", (x, WALL_Y - 0.45, shelf_z + 0.76), 0.22, 0.08, m["black_ptd"],
              vertices=20)  # fmt: skip

    # ---------------------------------------------------------------- tiles
    glaze = b.mat("Tile glaze cream", (238, 232, 214), 0.18, noise=0.04)
    clay = b.mat("Tile clay body", (190, 150, 112), 0.85, noise=0.2)
    cobalt = b.mat("Cobalt glaze paint", (24, 42, 104), 0.25)
    numeral_ink = b.mat("Numeral glaze paint", (16, 20, 38), 0.62)
    tiles, tile_info = {}, {}

    def ink_bounds(ob) -> tuple[float, float, float, float]:  # noqa: ANN001 - Blender object
        """Local xy bounds of a text object's evaluated geometry."""
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        vs = [v.co for v in me.vertices]
        out = (min(v.x for v in vs), min(v.y for v in vs), max(v.x for v in vs),
               max(v.y for v in vs))  # fmt: skip
        ev.to_mesh_clear()
        return out

    # A face whose "1" has a flag and a foot: Blender's default text font draws a bare bar
    # that reads as "I" or "l" (g163-probe1).
    font = ra.bundled_font(NUMERAL_FONT)
    if font is None:
        raise ValueError(f"{rec.clip_id}: numeral font {NUMERAL_FONT} not found in Blender")
    for e in digits:
        cx_px, cy_px = tile_centre(e)
        cx, cy = xy(cx_px, cy_px)
        rot = math.radians(rng.uniform(-TILE_ROT, TILE_ROT))
        root = b.root(f"House-number tile {e.attrs['value']}", (cx, cy, PAPER_Z))
        root.rotation_euler.z = rot
        b.box("Tile clay foot", (0, 0, 0.012), (2 * half - 0.03, 2 * half - 0.03, 0.024), clay,
              root, bevel=0.004)  # fmt: skip
        b.box("Tile glazed body", (0, 0, 0.016 + (TILE_T - 0.016) / 2),
              (2 * half, 2 * half, TILE_T - 0.016), glaze, root, bevel=0.018)  # fmt: skip
        top = PAPER_Z + TILE_T
        z = TILE_T + 0.0008
        bi = half - BORDER_IN
        for sx, sy, lx, ly in (
            (0, bi, 2 * bi + BORDER_W, BORDER_W),
            (0, -bi, 2 * bi + BORDER_W, BORDER_W),
            (bi, 0, BORDER_W, 2 * bi),
            (-bi, 0, BORDER_W, 2 * bi),
        ):
            b.box("Painted border line", (sx, sy, z), (lx, ly, 0.0016), cobalt, root, bevel=0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                d = bi - 0.09
                b.cyl("Corner motif", (sx * d, sy * d, z), 0.04, 0.0016, cobalt, root, vertices=16)
                for k in range(4):
                    a = math.radians(45 + 90 * k)
                    b.cyl("Corner petal", (sx * d + 0.065 * math.cos(a), sy * d + 0.065 *
                          math.sin(a), z), 0.022, 0.0016, cobalt, root, vertices=12)  # fmt: skip
        num = b.text(f"Tile numeral {e.attrs['value']}", str(e.attrs["value"]), (0, 0, z), 1.0,
                     numeral_ink, root)  # fmt: skip
        num.data.font = font
        num.data.extrude = 0.0012
        bpy.context.view_layer.update()
        x0, y0, x1, y1 = ink_bounds(num)
        num.data.size = NUMERAL_H / max(y1 - y0, 1e-6)
        bpy.context.view_layer.update()
        x0, y0, x1, y1 = ink_bounds(num)
        num.location = (-(x0 + x1) / 2, -(y0 + y1) / 2, z)
        tiles[e.id] = root
        tile_info[int(e.attrs["value"])] = (cx, cy, rot, top)

    def surface_z(px: float, py: float) -> float:
        for cx, cy, rot, top in tile_info.values():
            if inside_tile(px, py, cx, cy, rot, half - 0.004):
                return top
        return PAPER_Z

    # ---------------------------------------------------------------- the laser circles
    laser = b.mat("Layout laser line", LASER_RGB, 0.5, emission=LASER_EMISSION)
    ring_obs: dict[str, list] = {}
    for e in rings:
        v = int(e.attrs["target"].split("_")[1])
        cx, cy, _, _ = tile_info[v]
        obs = []
        for f in range(ad.RING_START, ad.RING_FULL + 1):
            ro = laser_outer(f) * S
            ri = ro - ad.ring_width(laser_outer(f)) * S
            verts, faces = [], []
            for k in range(LASER_SEG):
                a = 2 * math.pi * k / LASER_SEG
                for r in (ro, ri):
                    px, py = cx + r * math.cos(a), cy + r * math.sin(a)
                    verts.append((px, py, surface_z(px, py) + 0.0035))
            for k in range(LASER_SEG):
                j = (k + 1) % LASER_SEG
                faces.append((2 * k, 2 * j, 2 * j + 1, 2 * k + 1))
            ob = b.mesh(f"Laser circle {v} f{f}", verts, faces, laser)
            last = f == ad.RING_FULL
            ra.set_visible(ob, False, 1)
            ra.set_visible(ob, True, f + 1)
            if not last:
                ra.set_visible(ob, False, f + 2)
            obs.append(ob)
        ring_obs[e.id] = obs

    # The layout laser: a galvo head on a steel wall arm above the back of the bench.
    head = b.root("Layout laser projector", HEAD)
    b.box("Projector housing", (0, 0, 0), (1.1, 0.8, 0.55), m["black_ptd"], head, bevel=0.06)
    b.box("Projector heat sink", (0, 0.1, 0.36), (0.9, 0.5, 0.16), m["alu"], head, bevel=0.02)
    b.cyl("Galvo window", (0, -0.2, -0.29), 0.16, 0.04, m["glass"], head, vertices=24)
    b.cyl("Status lamp", (0.4, -0.41, 0.12), 0.035, 0.02, m["green"], head, axis="Y", vertices=12)
    head.rotation_euler.x = math.radians(-28)
    hx, hy, hz = HEAD
    arm = [(hx, WALL_Y, hz + 0.4), (hx, hy + 0.6, hz + 0.4), (hx, hy + 0.1, hz + 0.25)]
    b.tube("Projector wall arm", arm, 0.07, m["steel"])
    b.box("Arm wall plate", (hx, WALL_Y - 0.02, hz + 0.4), (0.6, 0.04, 0.6), m["steel"], bevel=0.01)
    b.tube("Projector cable", [(hx + 0.45, hy + 0.1, hz + 0.1), (hx + 0.8, hy + 0.8, hz),
           (hx + 1.0, WALL_Y - 0.05, hz - 0.8), (hx + 1.0, WALL_Y - 0.05, -0.2)], 0.03,
           m["black"])  # fmt: skip

    # ---------------------------------------------------------------- light and camera
    hdri_world("Tile studio", 0.55 * (1 + rng.uniform(-0.06, 0.06)))
    b.area("Overhead softbox", (0, 0, 11.0), 2400 * (1 + rng.uniform(-0.06, 0.06)), 9.0,
           (0, 0, 0), (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el, az = math.radians(CAM_ELEV), math.radians(CAM_AZIM)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene
    task_pts = []
    for cx, cy, _, top in tile_info.values():
        for sx in (-1, 1):
            for sy in (-1, 1):
                task_pts.append(Vector((cx + sx * half * 1.05, cy + sy * half * 1.05, top)))
    for e in rings:
        cx, cy, _, _ = tile_info[int(e.attrs["target"].split("_")[1])]
        r = LASER_R * S
        for k in range(16):
            a = 2 * math.pi * k / 16
            task_pts.append(Vector((cx + r * math.cos(a), cy + r * math.sin(a), PAPER_Z)))
    head_pts = [Vector((HEAD[0] + dx, HEAD[1], HEAD[2] + 0.45)) for dx in (-0.7, 0.7)]
    back_pts = head_pts + [Vector((x, by1 - 0.2, 0.0)) for x in (-6.5, 6.5)]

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

        lo, hi = 3.0, 120.0
        assert fits(hi), "tiles do not fit the frame"
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if fits(mid) else (mid, hi)
        return hi, tgt

    d_task, t_task = fit(task_pts)
    # Prefer the laser head and the back of the bench in view; then the head alone.
    with_back = "task"
    dist, target = d_task, t_task
    for name, extra, cost in (("bench_and_laser", back_pts, BACK_FIT_COST),
                              ("laser", head_pts, LASER_FIT_COST)):  # fmt: skip
        d_all, t_all = fit(task_pts + extra)
        if d_all <= cost * d_task:
            with_back, dist, target = name, d_all, t_all
            break
    cam.location = target + direction * dist
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- props (layout solver)
    def screen_box(corners: list) -> tuple[float, float, float, float]:
        vs = [world_to_camera_view(scene, cam, Vector(c)) for c in corners]
        return (min(v.x for v in vs), min(v.y for v in vs), max(v.x for v in vs),
                max(v.y for v in vs))  # fmt: skip

    keep = [screen_box([(cx + sx * half * 1.1, cy + sy * half * 1.1, z) for sx in (-1, 1)
                        for sy in (-1, 1) for z in (PAPER_Z, top)])
            for cx, cy, _, top in tile_info.values()]  # fmt: skip
    for e in rings:
        cx, cy, _, _ = tile_info[int(e.attrs["target"].split("_")[1])]
        r = LASER_R * S + 0.1
        keep.append(screen_box([(cx + sx * r, cy + sy * r, PAPER_Z) for sx in (-1, 1)
                                for sy in (-1, 1)]))  # fmt: skip

    def overlaps(r1, r2, pad=0.0) -> bool:  # noqa: ANN001
        return not (r1[2] + pad <= r2[0] or r2[2] + pad <= r1[0] or r1[3] + pad <= r2[1]
                    or r2[3] + pad <= r1[1])  # fmt: skip

    placed: list[tuple[float, float, float, float]] = []
    props_used = []

    def place(name: str, half_xy: tuple[float, float], height: float, builder) -> None:  # noqa: ANN001
        cands = [(x * 0.4, y * 0.4) for x in range(-21, 22) for y in range(-17, 18)]
        rng.shuffle(cands)
        for px, py in cands:
            fp = (px - half_xy[0], py - half_xy[1], px + half_xy[0], py + half_xy[1])
            if fp[0] < bx0 + 0.25 or fp[2] > bx1 - 0.25 or fp[1] < by0 + 0.25 or fp[3] > by1 - 0.3:
                continue
            if overlaps(fp, (-PAPER, -PAPER, PAPER, PAPER), 0.15):
                continue
            if any(overlaps(fp, r, 0.2) for r in placed):
                continue
            sb = screen_box([(x, y, z) for x in (fp[0], fp[2]) for y in (fp[1], fp[3])
                             for z in (0.0, height)])  # fmt: skip
            if not (0.01 <= sb[0] and sb[2] <= 0.99 and 0.01 <= sb[1] and sb[3] <= 0.99):
                continue
            if any(overlaps(sb, t, 0.008) for t in keep):
                continue
            placed.append(fp)
            builder(px, py)
            props_used.append(name)
            return

    def glaze_jars(px: float, py: float) -> None:
        for k, (dx, dy) in enumerate(((-0.3, 0.0), (0.3, 0.1))):
            col = jar_cols[(k + rng.randrange(5)) % 5]
            b.lathe("Glaze jar", [(0, 0.26), (0.02, 0.3), (0.72, 0.3), (0.78, 0.24), (0.8, 0.24)],
                    m["glassy"], center=(px + dx, py + dy, 0))  # fmt: skip
            b.cyl("Glaze in jar", (px + dx, py + dy, 0.36), 0.26, 0.66,
                  b.mat(f"Glaze slip {k}", col, 0.3), vertices=24)  # fmt: skip
            b.cyl("Glaze jar lid", (px + dx, py + dy, 0.86), 0.28, 0.1, m["white"], vertices=24)
            b.box("Glaze label", (px + dx, py + dy - 0.29, 0.42), (0.3, 0.01, 0.22),
                  m["paperwhite"], bevel=0)  # fmt: skip

    def brush_jar(px: float, py: float) -> None:
        b.lathe("Brush jar", [(0, 0.22), (0.02, 0.25), (0.6, 0.25), (0.62, 0.22)], m["tile"],
                center=(px, py, 0))  # fmt: skip
        for k in range(6):
            a = 2 * math.pi * k / 6
            tip = (px + 0.28 * math.cos(a), py + 0.28 * math.sin(a), 1.35)
            b.tube("Brush handle", [(px + 0.06 * math.cos(a), py + 0.06 * math.sin(a), 0.1), tip],
                   0.025, m["maple"])  # fmt: skip
            b.sphere("Brush ferrule", tip, 0.04, m["steel"], scale=(1, 1, 1.6))

    def bisque_stack(px: float, py: float) -> None:
        bisque = b.mat("Bisque tile", (214, 182, 150), 0.9, noise=0.25)
        for k in range(5):
            jx, jy = rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)
            t = b.box("Blank bisque tile", (px + jx, py + jy, 0.05 + k * 0.1),
                      (2 * half, 2 * half, 0.095), bisque, bevel=0.01)  # fmt: skip
            t.rotation_euler.z = math.radians(rng.uniform(-4, 4))

    def sponge(px: float, py: float) -> None:
        s = va.surface("Natural sponge", (200, 164, 92), 0.95, 40, 0.5)
        b.sphere("Studio sponge", (px, py, 0.12), 0.34, s, scale=(1.2, 0.85, 0.42))

    def nippers(px: float, py: float) -> None:
        r = b.root("Tile nippers", (px, py, 0.04))
        r.rotation_euler.z = rng.uniform(-0.6, 0.6)
        red_grip = b.mat("Nipper grips", (176, 38, 30), 0.55)
        for sgn in (-1, 1):
            b.box("Nipper handle", (-0.35, sgn * 0.09, 0.0), (0.75, 0.07, 0.06), red_grip, r,
                  bevel=0.02)  # fmt: skip
        b.box("Nipper jaw", (0.18, 0.0, 0.0), (0.32, 0.16, 0.06), m["steel"], r, bevel=0.02)
        b.cyl("Nipper pivot", (0.03, 0, 0.035), 0.05, 0.02, m["brass"], r, vertices=12)

    def order_sheet(px: float, py: float) -> None:
        r = b.root("Order sheet", (px, py, 0.002))
        r.rotation_euler.z = rng.uniform(-0.25, 0.25)
        b.box("Clipboard", (0, 0, 0.01), (1.3, 1.75, 0.02), m["kraft"], r, bevel=0.01)
        b.box("Order sheet paper", (0, -0.08, 0.024), (1.15, 1.45, 0.004), m["paperwhite"], r,
              bevel=0)  # fmt: skip
        b.box("Clipboard clip", (0, 0.78, 0.04), (0.5, 0.12, 0.05), m["steel"], r, bevel=0.01)
        for k in range(6):
            b.box("Handwritten line", (-0.05, 0.4 - 0.17 * k, 0.027), (0.8 - 0.1 * (k % 3), 0.02,
                  0.001), m["black"], r, bevel=0)  # fmt: skip

    place("glaze_jars", (0.65, 0.4), 0.95, glaze_jars)
    place("brush_jar", (0.4, 0.4), 1.4, brush_jar)
    place("bisque_stack", (half + 0.08, half + 0.08), 0.55, bisque_stack)
    place("sponge", (0.45, 0.35), 0.3, sponge)
    place("nippers", (0.6, 0.35), 0.1, nippers)
    place("order_sheet", (0.75, 0.95), 0.06, order_sheet)

    # ---------------------------------------------------------------- anchors
    def tile_anchor(eid: str):
        e = rec.entity(eid)
        cx, cy = xy(*tile_centre(e))
        point = (cx, cy, PAPER_Z + TILE_T)
        return lambda f: point

    def ring_anchor(eid: str):
        v = int(rec.entity(eid).attrs["target"].split("_")[1])
        cx, cy = xy(*tile_centre(rec.entity(f"digit_{v}")))

        def fn(f: int) -> tuple[float, float, float]:
            ro = laser_outer(max(f, ad.RING_START))
            rm = (ro - ad.ring_width(ro) / 2) * S
            px, py = cx, cy - rm
            return (px, py, surface_z(px, py) + 0.0035)

        return fn

    anchors = {eid: tile_anchor(eid) for eid in tiles}
    anchors.update({e.id: ring_anchor(e.id) for e in rings})

    def key(f: int) -> str:
        return "ring:%d" % min(max(f, ad.RING_START - 1), ad.RING_FULL)

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in tiles.items()}, **ring_obs},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "tile_px": TILE,
            "laser_r_px": LASER_R,
            "camera_elevation_deg": CAM_ELEV,
            "camera_azimuth_deg": CAM_AZIM,
            "camera_distance": round(dist, 3),
            "framing": with_back,
            "numeral_font": NUMERAL_FONT,
            "targets": [e.attrs["target"] for e in rings],
            "props": props_used,
        },
        state_key=key,
    )
