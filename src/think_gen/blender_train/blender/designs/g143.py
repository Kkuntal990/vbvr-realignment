"""G-143 training design (new, no bench samples): seedling trays on a pick-to-light bench.

**Task.** 3-4 coloured boxes, each holding 2-15 black dots; a red circle is drawn round
the box with the most dots (an arc from 3 o'clock, clockwise, frames 17-40).

**Three candidate concepts** (plan 6.3, step 2):

1. *Seed-cell trays of seedlings on a greenhouse dispatch bench* (Appendix B seed "seed
   trays", setting S16). Each box is a moulded plug tray of the box's colour and footprint,
   each dot a germinated seedling standing in one cell of compost, the rest of the cells
   bare; the trays stand in pick-to-light frames (an aluminium channel with an LED strip,
   the light-directed picking used in nurseries and warehouses), all unlit from frame 0,
   and the frame round the tray with the most seedlings lights red, LED by LED, clockwise
   from the middle of its right side, exactly as the source arc grows. Plug trays are cut
   to any number of cells, so every source footprint (150-300 px a side) is a real tray;
   seedlings do not move; the light needs no mover.
2. *Egg cartons on a farm-shop packing table* (the other seed). Rejected: cartons come in
   fixed cup grids (6, 10, 12, 30), so a carton whose cup count follows a free 150-300 px
   footprint, or that holds 15 eggs in a 4 x 4, is not a real product; egg size would have
   to change between cartons to fill the footprints; and the kitchen/counter setting is the
   Out-of-Domain environment of G-147, G-174 and G-219 (``kitchen_counter``).
3. *Cork pin boards with push pins on an office wall*. Rejected: a push-pin head is ~1 cm,
   2-5 px at 512^2, so 15 pins are not countable (the brief's countability rule); enlarging
   the pins makes 15 of them overfill a 150 px board.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards: the counting/selection
near twins G-160 (parcel weighing, ``warehouse_floor``/``cartons``), G-217 (shirt placket,
``tailor_table``), G-147 (cutlery tray, ``kitchen_counter``), O-56 (``steel_food_moulds``)
and O-64/O-65 (``bakery_bench``) use none of a greenhouse, plug trays, seedlings or light
frames.

**Scene.** A greenhouse potting bench (timber slats with drainage gaps on galvanised
bearers) with the trays where the source boxes are; behind it a timber upstand and a potting
shelf of young potted plants, a brick plinth and the glazed greenhouse wall. Context props
are placed per clip by a small layout solver on the free bench (never inside a frame's
clearance, never overlapping a tray on screen): a galvanised watering can, a stack of
terracotta pots, an open bag of compost, a hand trowel and dibber, a spray mister and a
potted plant; spilled compost crumbs between them. Overcast daylight HDRI plus one softbox
centred over the trays; Standard view at ``EXPOSURE_EV``. The camera (54 deg, perspective) is
fitted to the trays' light frames; it also takes in the shelf's front edge when that costs at
most ``BACK_FIT_COST`` in distance (most clips), so the greenhouse shows above the bench.

**Mapping.** 1 source px = ``S`` world units; each tray has the box's exact footprint and
colour (moulded lip, cell grid of ``adapters.g143.CELL`` px cells, compost); every record
dot is a seedling at its record position (a cell centre; the positions are the adapter's
rule, not the source scatter, see the adapter doc), so the seedling count per tray is the
parameter ``dot_count``. Every seedling is ray-cast from the camera after the build and the
clip is refused if one is hidden. The light frame hugs the tray (``FRAME_GAP``, channel
``FRAME_W``; source boxes are >= 30 px apart, so neighbouring frames never touch); its lit
LED segments follow the record's arc angle: the segment of the perimeter between the arc
end of frame f-1 and of frame f (rays from the tray centre) switches on at frame f, from
frame 17 to 40, and everything stays lit.

Entities: ``box_i`` -> tray i (identity part: its plastic); ``ring`` -> the lit LED
segments (none before frame 17). Dots are static scene content (not masked: a seedling is
~12 px at 512^2, under the verifier's 24 px span floor); their number per tray is audited
and ray-cast. Tray colour carries no task information (the prompt never names a colour),
so no colour-identity pairs are declared.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-143"
VERSION = "g143-v3"
# Copied from ``adapters/g143.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g143.py`` asserts the copies agree.
ARC_START, ARC_DONE = 17, 40
ARC_DEG_PER_FRAME, ARC_LAG = 15.0, 3.0
CELL, RIM = 32.0, 10.0
S = 0.01  # world units per source px (1 unit = 10 cm; a 32 px cell is 3.2 cm)
EXPOSURE_EV = -1.0
TRAY_H = 0.42  # tray height
LIP = 0.035  # moulded lip thickness
WALL = 0.018  # cell wall thickness
SOIL_DROP = 0.045  # compost surface below the lip
FRAME_GAP, FRAME_W, FRAME_H = 0.02, 0.11, 0.10
LED_RED = (255, 30, 22)
LED_EMISSION = 10.0
CAM_ELEV = 54.0
CAM_LENS = 50.0
FRAME_MARGIN = 0.06
PROP_CLEAR = 0.25  # world units between a prop footprint and any light frame
LEAF_R, LEAF_X = 0.075, 0.07  # cotyledon radius and offset: a 0.29 wide pair in a 0.32 cell
BENCH_Y0, BENCH_Y1 = -6.2, 5.3  # slatted bench front and back (canvas spans +-4.62)
SLAT_W, SLAT_GAP = 0.6, 0.05
SHELF_Z = 1.55
BACK_FIT_COST = 1.25  # include the back shelf in the framing if it costs at most this much
CRUMBS = 40
PROMPT_RULES = [
    (
        "There are several rectangular boxes on the canvas, each containing some small dots.",
        "There are several seed trays on a greenhouse bench, each standing in its own light "
        "frame and with some seedlings sprouting in its cells.",
    ),
    ("First count the dots in each box", "First count the seedlings in each tray"),
    (
        "then circle the single box with the most dots",
        "then light the frame around the single tray with the most seedlings",
    ),
]


def arc_end(f: int) -> float:
    """End angle (deg, clockwise on screen from 3 o'clock) of the source arc (adapter copy)."""
    if f < ARC_START:
        return 0.0
    if f >= ARC_DONE:
        return 360.0
    return max(1.0, ARC_DEG_PER_FRAME * (f - ARC_START + 1) - ARC_LAG)


def cells(w: float, h: float) -> list[tuple[float, float]]:
    """Cell centres (local source px, y down) of the adapter's seed-cell rule (adapter copy)."""
    cols = int((w - 2 * RIM) // CELL)
    rows = int((h - 2 * RIM) // CELL)
    x0 = -(cols - 1) * CELL / 2
    y0 = -(rows - 1) * CELL / 2
    return [(x0 + c * CELL, y0 + r * CELL) for r in range(rows) for c in range(cols)]


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def perimeter_point(a: float, b: float, deg: float) -> tuple[float, float]:
    """Where the ray from the centre at source angle ``deg`` (clockwise on screen from 3
    o'clock; world direction (cos, -sin)) meets the rectangle of half sizes a, b."""
    t = math.radians(deg)
    dx, dy = math.cos(t), -math.sin(t)
    k = min(a / abs(dx) if abs(dx) > 1e-9 else 1e9, b / abs(dy) if abs(dy) > 1e-9 else 1e9)
    return dx * k, dy * k


def perimeter_path(a: float, b: float, d0: float, d1: float) -> list[tuple[float, float]]:
    """The rectangle's outline between source angles ``d0`` < ``d1`` (corners included)."""
    c = math.degrees(math.atan2(b, a))
    corners = [(c, (a, -b)), (180 - c, (-a, -b)), (180 + c, (-a, b)), (360 - c, (a, b))]
    pts = [perimeter_point(a, b, d0)]
    pts += [p for ang, p in corners if d0 < ang < d1]
    pts.append(perimeter_point(a, b, d1))
    return pts


def linked_copy(src, name: str, loc, rot_z: float = 0.0, scale: float = 1.0):  # noqa: ANN001, ANN201
    """A copy of ``src`` (an empty with mesh/curve children, or one mesh object) that shares its
    data blocks: no bpy.ops call, so hundreds of seedlings and crumbs build in milliseconds
    (g143-probe3 spent 12-19 s per clip building them one operator at a time)."""
    import bpy

    col = bpy.context.collection
    root = bpy.data.objects.new(name, src.data)
    col.objects.link(root)
    root.location = loc
    root.rotation_euler = (src.rotation_euler.x, src.rotation_euler.y, rot_z)
    root.scale = tuple(v * scale for v in src.scale)
    for child in src.children:
        ob = bpy.data.objects.new(child.name, child.data)
        col.objects.link(ob)
        ob.parent = root
        ob.matrix_parent_inverse = child.matrix_parent_inverse.copy()
        ob.location, ob.rotation_euler, ob.scale = child.location, child.rotation_euler, child.scale
    return root


def drop_template(src) -> None:  # noqa: ANN001
    """Remove a template object tree (its data blocks stay, used by the copies)."""
    import bpy

    for ob in [*src.children_recursive, src]:
        bpy.data.objects.remove(ob, do_unlink=True)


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
    boxes = [e for e in rec.entities if e.kind == "box"]
    dots = [e for e in rec.entities if e.kind == "dot"]
    ring_e = rec.entity("ring")
    target_id = ring_e.attrs["target"]

    # ---------------------------------------------------------------- greenhouse and bench
    b.box("Greenhouse floor", (0, 0, -7.7), (70, 70, 0.2), b.pbr("Concrete048", (120, 118, 110),
          0.5), bevel=0)  # fmt: skip
    galv = b.mat("Galvanised steel", (150, 156, 158), 0.45, 0.75, noise=0.15)
    timber = b.pbr("Wood048", (176, 146, 108), 0.5)
    # Slatted potting bench: long timber slats with drainage gaps, on galvanised rails.
    y = BENCH_Y0
    while y < BENCH_Y1 - 0.05:
        w_slat = min(SLAT_W, BENCH_Y1 - y)
        b.box("Bench slat", (0, y + w_slat / 2, -0.09), (15.0, w_slat - SLAT_GAP, 0.18), timber,
              bevel=0.02)  # fmt: skip
        y += w_slat
    for x in (-6.0, -2.0, 2.0, 6.0):
        b.box("Bench bearer", (x, (BENCH_Y0 + BENCH_Y1) / 2, -0.32),
              (0.12, BENCH_Y1 - BENCH_Y0, 0.28), galv, bevel=0.01)  # fmt: skip
    for x in (-7.2, 7.2):
        for yy in (BENCH_Y0 + 0.3, BENCH_Y1 - 0.3):
            b.box("Bench leg", (x, yy, -3.9), (0.3, 0.3, 7.4), galv, bevel=0.02)
    # Back upstand and a potting shelf with young plants (behind every tray, z > 1).
    b.box("Bench upstand", (0, BENCH_Y1 + 0.05, 0.8), (15.0, 0.1, 1.6), timber, bevel=0.02)
    b.box("Potting shelf", (0, BENCH_Y1 - 0.2, SHELF_Z), (15.0, 0.6, 0.08), timber, bevel=0.015)
    for x in (-6.5, -2.2, 2.2, 6.5):
        b.box("Shelf bracket", (x, BENCH_Y1 - 0.05, SHELF_Z - 0.25), (0.06, 0.3, 0.45), galv,
              bevel=0.01)  # fmt: skip
    plant_tpl = va.plant((0.0, 0.0, -50.0), 1.0)
    for x in (-5.6, -2.8, 0.0, 2.8, 5.6):
        linked_copy(plant_tpl, "Potted garden plant",
                    (x + rng.uniform(-0.2, 0.2), BENCH_Y1 - 0.2, SHELF_Z + 0.04),
                    rng.uniform(0, math.tau), 0.55 + 0.1 * rng.random())  # fmt: skip
    brick = b.pbr("Bricks031", (150, 84, 60), 0.2)
    wall_y = BENCH_Y1 + 0.9
    b.box("Brick plinth", (0, wall_y, -3.6), (70, 0.5, 8.4), brick, bevel=0)
    glass = b.mat("Greenhouse glazing", (226, 236, 238), 0.15, emission=1.2)
    b.box("Glazing", (0, wall_y + 0.1, 5.6), (70, 0.05, 10.0), glass, bevel=0)
    for k in range(-5, 6):
        b.box(
            "Glazing bar", (k * 2.4, wall_y - 0.02, 5.6), (0.09, 0.12, 10.0), m["alu"], bevel=0.01
        )
    b.box("Glazing rail", (0, wall_y - 0.02, 0.62), (70, 0.14, 0.1), m["alu"], bevel=0.01)
    b.box("Glazing rail", (0, wall_y - 0.02, 3.6), (70, 0.12, 0.08), m["alu"], bevel=0.01)

    # ---------------------------------------------------------------- trays and seedlings
    soil = va.surface("Seed compost", (46, 34, 26), 0.95, 160, 0.4)
    stem_mat = b.mat("Seedling stem", (176, 196, 120), 0.6)
    leaf_mat = b.mat("Cotyledon green", (104, 178, 58), 0.5, noise=0.15)
    alu = m["alu"]
    diff = b.mat("Light frame diffuser", (222, 222, 216), 0.5)
    led = b.mat("Light frame LED lit", LED_RED, 0.5, emission=LED_EMISSION)
    trays, plastic, frames_rect, tray_rect = {}, {}, [], {}
    for i, e in enumerate(boxes):
        cx, cy = xy(e.track[0]["x"], e.track[0]["y"])
        w, h = e.geom.params["w"] * S, e.geom.params["h"] * S
        tray_rect[e.id] = (cx, cy, w, h)
        col = tuple(e.color)
        pm = b.mat(f"Tray plastic {i} {col}", col, 0.45, noise=0.08)
        root = b.root(f"Seed tray {i}", (cx, cy, 0))
        parts = []
        # Body: four tapered outer walls, a moulded lip, compost, and the cell grid.
        parts.append(b.box("Tray wall", (0, -h / 2 + 0.02, TRAY_H / 2), (w, 0.04, TRAY_H), pm,
                           root, bevel=0.01))  # fmt: skip
        parts.append(b.box("Tray wall", (0, h / 2 - 0.02, TRAY_H / 2), (w, 0.04, TRAY_H), pm,
                           root, bevel=0.01))  # fmt: skip
        parts.append(b.box("Tray wall", (-w / 2 + 0.02, 0, TRAY_H / 2), (0.04, h, TRAY_H), pm,
                           root, bevel=0.01))  # fmt: skip
        parts.append(b.box("Tray wall", (w / 2 - 0.02, 0, TRAY_H / 2), (0.04, h, TRAY_H), pm,
                           root, bevel=0.01))  # fmt: skip
        grid = cells(e.geom.params["w"], e.geom.params["h"])
        gx = sorted({round(px, 3) for px, _ in grid})
        gy = sorted({round(py, 3) for _, py in grid})
        cell = CELL * S
        ix0, ix1 = (gx[0] * S - cell / 2), (gx[-1] * S + cell / 2)
        iy0, iy1 = (-gy[-1] * S - cell / 2), (-gy[0] * S + cell / 2)
        # Lip: the flat moulded rim between the outer edge and the cell block.
        lz = TRAY_H - LIP / 2
        parts.append(b.box("Tray lip", (0, (iy1 + h / 2) / 2, lz), (w, h / 2 - iy1, LIP), pm, root,
                           bevel=0.006))  # fmt: skip
        parts.append(b.box("Tray lip", (0, (iy0 - h / 2) / 2, lz), (w, iy0 + h / 2, LIP), pm, root,
                           bevel=0.006))  # fmt: skip
        parts.append(b.box("Tray lip", ((ix0 - w / 2) / 2, 0, lz), (ix0 + w / 2, iy1 - iy0, LIP),
                           pm, root, bevel=0.006))  # fmt: skip
        parts.append(b.box("Tray lip", ((ix1 + w / 2) / 2, 0, lz), (w / 2 - ix1, iy1 - iy0, LIP),
                           pm, root, bevel=0.006))  # fmt: skip
        b.box("Cell compost", ((ix0 + ix1) / 2, (iy0 + iy1) / 2, (TRAY_H - SOIL_DROP) / 2),
              (ix1 - ix0, iy1 - iy0, TRAY_H - SOIL_DROP), soil, root, bevel=0)  # fmt: skip
        for x in [ix0 + k * cell for k in range(len(gx) + 1)]:
            parts.append(b.box("Cell wall", (x, (iy0 + iy1) / 2, TRAY_H - 0.06),
                               (WALL, iy1 - iy0, 0.12), pm, root, bevel=0))  # fmt: skip
        for y in [iy0 + k * cell for k in range(len(gy) + 1)]:
            parts.append(b.box("Cell wall", ((ix0 + ix1) / 2, y, TRAY_H - 0.06),
                               (ix1 - ix0, WALL, 0.12), pm, root, bevel=0))  # fmt: skip
        trays[e.id] = root
        plastic[e.id] = parts
        # Light frame: aluminium channel with a frosted strip, hugging the tray.
        a = w / 2 + FRAME_GAP + FRAME_W / 2
        bb = h / 2 + FRAME_GAP + FRAME_W / 2
        frames_rect.append((cx - a - FRAME_W / 2, cy - bb - FRAME_W / 2, cx + a + FRAME_W / 2,
                            cy + bb + FRAME_W / 2))  # fmt: skip
        for sx, sy, lx, ly in (
            (0, -bb, 2 * a + FRAME_W, FRAME_W),
            (0, bb, 2 * a + FRAME_W, FRAME_W),
            (-a, 0, FRAME_W, 2 * bb - FRAME_W),
            (a, 0, FRAME_W, 2 * bb - FRAME_W),
        ):
            b.box("Light frame channel", (cx + sx, cy + sy, FRAME_H / 2), (lx, ly, FRAME_H), alu,
                  bevel=0.008)  # fmt: skip
            b.box("Light frame diffuser", (cx + sx, cy + sy, FRAME_H + 0.003),
                  (max(lx - 0.024, 0.02), max(ly - 0.024, 0.02), 0.006), diff, bevel=0)  # fmt: skip
        b.box("Pick-to-light module", (cx + a, cy + bb, FRAME_H + 0.03), (0.14, 0.14, 0.08),
              m["black_ptd"], bevel=0.015)  # fmt: skip
        b.cyl("Pick button", (cx + a, cy + bb, FRAME_H + 0.075), 0.035, 0.012, m["green"],
              vertices=16)  # fmt: skip

    # Seedlings at the record's dot positions (a cotyledon pair on a short stem).
    seedlings: dict[str, list] = {}
    yaw: dict[str, float] = {}
    tpl = b.root("Seedling template", (0.0, 0.0, -50.0))
    b.cyl("Seedling stem", (0, 0, 0.05), 0.014, 0.1, stem_mat, tpl, vertices=8)
    for side in (-1, 1):
        leaf = b.sphere("Cotyledon", (side * LEAF_X, 0, 0.105), LEAF_R, leaf_mat, tpl,
                        scale=(1.0, 0.78, 0.18))  # fmt: skip
        leaf.rotation_euler.y = side * math.radians(-8)
    b.sphere("Seed coat", (0.0, 0.0, 0.012), 0.02, b.mat("Seed coat", (120, 96, 60), 0.6), tpl,
             scale=(1.0, 0.7, 0.5))  # fmt: skip
    for d in dots:
        sx, sy = xy(d.track[0]["x"], d.track[0]["y"])
        yaw[d.id] = rng.uniform(0, math.pi)
        r = linked_copy(tpl, f"Seedling {d.id}", (sx, sy, TRAY_H - SOIL_DROP), yaw[d.id])
        seedlings.setdefault(d.attrs["g1_count_in"], []).append(r)
    drop_template(tpl)

    # ---------------------------------------------------------------- the lit frame
    tcx, tcy, tw, th = tray_rect[target_id]
    a = tw / 2 + FRAME_GAP + FRAME_W / 2
    bb = th / 2 + FRAME_GAP + FRAME_W / 2
    lit = []
    prev = 0.0
    for f in range(ARC_START, ARC_DONE + 1):
        end = arc_end(f)
        path = perimeter_path(a, bb, prev, end)
        seg_root = b.root(f"LED segment f{f}", (tcx, tcy, 0))
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if ln < 1e-4:
                continue
            ob = b.box("LED strip lit", ((x0 + x1) / 2, (y0 + y1) / 2, FRAME_H + 0.0085),
                       (ln + 0.004, FRAME_W - 0.03, 0.004), led, seg_root, bevel=0)  # fmt: skip
            ob.rotation_euler.z = math.atan2(y1 - y0, x1 - x0)
            ra.set_visible(ob, False, 1)
            ra.set_visible(ob, True, f + 1)
            lit.append(ob)
        prev = end
    # ---------------------------------------------------------------- light and camera
    world = bpy.data.worlds.new("Greenhouse daylight")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.55, 0.58, 0.6, 1)
    bg.inputs["Strength"].default_value = 0.5 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "farmland_overcast_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    ux0 = min(r[0] for r in frames_rect)
    uy0 = min(r[1] for r in frames_rect)
    ux1 = max(r[2] for r in frames_rect)
    uy1 = max(r[3] for r in frames_rect)
    b.area("Overhead softbox", ((ux0 + ux1) / 2, (uy0 + uy1) / 2, 10.0),
           1500 * (1 + rng.uniform(-0.06, 0.06)), 10.0, ((ux0 + ux1) / 2, (uy0 + uy1) / 2, 0),
           (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene
    task_pts = [Vector((x, y, z)) for x0, y0, x1, y1 in frames_rect for x in (x0, x1)
                for y in (y0, y1) for z in (0.0, TRAY_H + 0.15)]  # fmt: skip
    # The potting shelf's front edge, so the greenhouse shows above the trays when it costs
    # little zoom (BACK_FIT_COST); otherwise the trays alone set the framing.
    cxm = (ux0 + ux1) / 2
    back_pts = [Vector((cxm + dx, BENCH_Y1 - 0.5, SHELF_Z + 0.5)) for dx in (-2.0, 2.0)]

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

        lo, hi = 3.0, 80.0
        assert fits(hi), "trays do not fit the frame"
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if fits(mid) else (mid, hi)
        return hi, tgt

    d_task, t_task = fit(task_pts)
    d_all, t_all = fit(task_pts + back_pts)
    with_back = d_all <= BACK_FIT_COST * d_task
    hi, target = (d_all, t_all) if with_back else (d_task, t_task)
    cam.location = target + direction * hi
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- props (layout solver)
    def screen_box(corners: list) -> tuple[float, float, float, float]:
        vs = [world_to_camera_view(scene, cam, Vector(c)) for c in corners]
        return (min(v.x for v in vs), min(v.y for v in vs), max(v.x for v in vs),
                max(v.y for v in vs))  # fmt: skip

    tray_screens = [
        screen_box([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (0.0, TRAY_H + 0.15)])
        for x0, y0, x1, y1 in frames_rect
    ]

    def overlaps(r1, r2, pad=0.0) -> bool:  # noqa: ANN001
        return not (r1[2] + pad <= r2[0] or r2[2] + pad <= r1[0] or r1[3] + pad <= r2[1]
                    or r2[3] + pad <= r1[1])  # fmt: skip

    placed: list[tuple[float, float, float, float]] = []
    props_used = []

    def place(name: str, half: tuple[float, float], height: float, builder) -> None:  # noqa: ANN001
        cands = [(x * 0.5, y * 0.5) for x in range(-13, 14) for y in range(-12, 13)]
        rng.shuffle(cands)
        for px, py in cands:
            fp = (px - half[0], py - half[1], px + half[0], py + half[1])
            if (
                abs(px) + half[0] > 7.2
                or py - half[1] < BENCH_Y0 + 0.2
                or py + half[1] > BENCH_Y1 - 0.4
            ):
                continue
            if any(overlaps(fp, r, PROP_CLEAR) for r in frames_rect + placed):
                continue
            sb = screen_box([(x, y, z) for x in (fp[0], fp[2]) for y in (fp[1], fp[3])
                             for z in (0.0, height)])  # fmt: skip
            if not (0.02 <= sb[0] and sb[2] <= 0.98 and 0.02 <= sb[1] and sb[3] <= 0.98):
                continue
            if any(overlaps(sb, t, 0.01) for t in tray_screens):
                continue
            placed.append(fp)
            builder(px, py)
            props_used.append(name)
            return

    def watering_can(px: float, py: float) -> None:
        r = b.root("Watering can", (px, py, 0))
        b.lathe("Can body", [(0, 0.42), (0.02, 0.44), (0.62, 0.42), (0.64, 0.40), (0.66, 0.36)],
                galv, r)  # fmt: skip
        b.tube("Can spout", [(0.35, 0, 0.12), (0.75, 0, 0.5), (0.95, 0, 0.72)], 0.045, galv, r)
        b.cyl("Can rose", (0.97, 0, 0.74), 0.09, 0.05, galv, r, axis="X")
        b.tube("Can handle", [(-0.36, 0, 0.6), (-0.2, 0, 0.88), (0.2, 0, 0.88), (0.3, 0, 0.62)],
               0.03, galv, r)  # fmt: skip

    def pot_stack(px: float, py: float) -> None:
        terra = b.mat("Terracotta", (168, 92, 58), 0.82, noise=0.3)
        for k in range(4):
            b.lathe("Terracotta pot", [(0, 0.18), (0.02, 0.19), (0.34, 0.27), (0.36, 0.27),
                                       (0.36, 0.25)], terra, center=(px, py, k * 0.09))  # fmt: skip

    def compost_bag(px: float, py: float) -> None:
        r = b.root("Compost bag", (px, py, 0))
        b.box("Bag body", (0, 0, 0.28), (1.1, 0.7, 0.56), m["kraft"], r, bevel=0.12)
        b.box("Bag compost", (0, 0, 0.57), (0.9, 0.5, 0.04), soil, r, bevel=0.02)
        b.box("Bag fold", (0, -0.36, 0.5), (1.0, 0.04, 0.16), m["kraft"], r, bevel=0.02)

    def trowel(px: float, py: float) -> None:
        r = b.root("Hand trowel", (px, py, 0))
        r.rotation_euler.z = rng.uniform(-0.5, 0.5)
        b.cyl("Trowel handle", (-0.35, 0, 0.05), 0.05, 0.5, m["maple"], r, axis="X")
        b.box("Trowel blade", (0.15, 0, 0.03), (0.55, 0.26, 0.02), m["steel"], r, bevel=0.01)
        b.cyl("Dibber", (0.0, 0.35, 0.04), 0.035, 0.7, m["maple"], r, axis="X")

    def spray_bottle(px: float, py: float) -> None:
        r = b.root("Spray mister", (px, py, 0))
        b.lathe("Mister bottle", [(0, 0.16), (0.5, 0.16), (0.58, 0.1), (0.62, 0.06)],
                b.mat("Mister plastic", (232, 236, 238), 0.3), r)  # fmt: skip
        b.box("Mister trigger head", (0.05, 0, 0.72), (0.26, 0.1, 0.14), m["green"], r, bevel=0.03)
        b.box("Mister trigger", (0.08, 0, 0.6), (0.05, 0.06, 0.16), m["green"], r, bevel=0.015)

    def potted_plant(px: float, py: float) -> None:
        linked_copy(plant_tpl, "Potted garden plant", (px, py, 0.0), rng.uniform(0, math.tau), 0.7)

    place("watering_can", (1.1, 0.5), 0.95, watering_can)
    place("pot_stack", (0.4, 0.4), 0.6, pot_stack)
    place("compost_bag", (0.6, 0.45), 0.6, compost_bag)
    place("trowel", (0.65, 0.5), 0.1, trowel)
    place("spray_bottle", (0.25, 0.25), 0.8, spray_bottle)
    place("potted_plant", (0.6, 0.6), 1.0, potted_plant)
    # Spilled compost crumbs on the slats, outside every frame and prop.
    soil_crumb = va.surface("Compost crumb", (44, 32, 24), 0.95, 60, 0.3)
    crumb_tpl = b.sphere("Compost crumb", (0.0, 0.0, -50.0), 1.0, soil_crumb, scale=(1, 1, 0.45))
    crumbs = 0
    for _ in range(400):
        if crumbs >= CRUMBS:
            break
        cx_, cy_ = rng.uniform(-7.0, 7.0), rng.uniform(BENCH_Y0 + 0.2, BENCH_Y1 - 0.4)
        if any(r[0] - 0.12 <= cx_ <= r[2] + 0.12 and r[1] - 0.12 <= cy_ <= r[3] + 0.12
               for r in frames_rect + placed):  # fmt: skip
            continue
        rad = rng.uniform(0.02, 0.06)
        linked_copy(crumb_tpl, "Compost crumb", (cx_, cy_, rad * 0.3), rng.uniform(0, 3), rad)
        crumbs += 1
    drop_template(crumb_tpl)
    drop_template(plant_tpl)

    # ---------------------------------------------------------------- seedling visibility
    dg = bpy.context.evaluated_depsgraph_get()
    hidden = []
    eye = cam.matrix_world.translation.copy()
    for d in dots:
        sx, sy = xy(d.track[0]["x"], d.track[0]["y"])
        seen = []
        for side in (-1, 1):  # either cotyledon's upper face seen = the seedling is seen
            c, sn = math.cos(yaw[d.id]), math.sin(yaw[d.id])
            p = Vector((sx + side * LEAF_X * c, sy + side * LEAF_X * sn,
                        TRAY_H - SOIL_DROP + 0.108))  # fmt: skip
            ray = (p - eye).normalized()
            hit, _, _, _, ob, _ = scene.ray_cast(dg, eye, ray, distance=(p - eye).length + 0.05)
            name = ob.name if (hit and ob is not None) else ""
            seen.append(name.startswith(("Cotyledon", "Seedling", "Seed coat")))
        if not any(seen):
            hidden.append(d.id)
    if hidden:
        raise ValueError(f"{rec.clip_id}: seedlings hidden from the camera: {hidden[:4]}")
    counts = {eid: len(v) for eid, v in seedlings.items()}
    for e in boxes:
        if counts.get(e.id, 0) != int(e.attrs["dot_count"]):
            raise ValueError(f"{rec.clip_id}: {e.id} has {counts.get(e.id, 0)} seedlings, "
                             f"record {e.attrs['dot_count']}")  # fmt: skip

    # ---------------------------------------------------------------- anchors
    def tray_anchor(eid: str):
        cx, cy, w, h = tray_rect[eid]
        point = (cx, cy - h / 2 + 0.04, TRAY_H)  # front lip, camera side
        return lambda f: point

    led_pt = perimeter_point(a, bb, 6.0)
    ring_pt = (tcx + led_pt[0], tcy + led_pt[1], FRAME_H + 0.0105)
    anchors = {eid: tray_anchor(eid) for eid in trays}
    anchors["ring"] = lambda f: ring_pt

    def key(f: int) -> str:
        return "arc:%d" % min(max(f, ARC_START - 1), ARC_DONE)

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in trays.items()}, "ring": lit},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=plastic,
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "framing_includes_shelf": with_back,
            "target": target_id,
            "seedlings": counts,
            "props": props_used,
            "lit_segments": len(lit),
        },
        state_key=key,
    )
