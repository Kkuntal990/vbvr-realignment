"""G-6 training design: printed party balloons on a balloon-decorator's sizing board.

New design (no bench samples, no eval card). The task: one shape is resized until it
matches the reference shape in the other panel; only its size changes, linearly over
frames 5-24 (``adapters/g6.py``).

Concept choice (plan 6.3: three candidates, reject any object that cannot physically do the
motion). The source motion is a uniform, continuous resize of a flat coloured shape in
either direction, by a factor of 1.2-4.0, over ten shape classes (circle, triangle,
rounded square, square drawn as "diamond", pentagon, hexagon, heptagon, octagon, five-point
star, plus-cross) and 100 colours.

1. **Printed latex balloons on an inflator (chosen).** A balloon decorator sizes balloons
   to match a reference: each balloon is printed with the emblem (the shape, in the
   record's colour) and mounted neck-first on an outlet of a sizing board; the working
   balloon's outlet is fed by an electric inflator that inflates it or lets air out
   through the valve. Latex stretches nearly uniformly, so a printed emblem keeps its
   shape and scales with the balloon (balloon printers rely on exactly this); a factor of
   4 in diameter is within a latex party balloon's range; both directions are real
   (inflate / deflate); the neck is held by the outlet, so the balloon grows away from the
   board, along the camera axis. Every one of the ten shape classes is a printable emblem.
2. **Scissor-linkage expanding rings (Hoberman type) in a kinetic-design workshop,
   rejected.** A ring of angulated scissor bars expands and contracts while staying
   geometrically similar, and generalised angulated elements can follow any polygon,
   including a star or a cross - but the ring is a lattice with a hole: the source's
   solid shape class is not preserved, and at the smallest sizes (39 px circumradius, about
   17 px at 512^2) the bars would be 1-2 px wide and unreadable.
3. **Dough cut-outs proofing in a cabinet, rejected.** Cookie-cutter dough shapes do grow
   while keeping their outline, but dough cannot shrink (half of the clips shrink), proofing
   grows linear size by about 1.3x, not up to 4x, and a bakery setting with cut shapes
   sits next to the Out-of-Domain bakery designs (G-161 cake tins, G-193 piped medallions,
   O-9 cookie photos). A projected gobo resized by a zoom profile spot (any shape, both
   ways) was also considered and dropped: a light patch is not an object, and the
   Out-of-Domain G-136 card is a two-gobo stage-lighting check.

Separation rule: checked against the 50 Out-of-Domain cards - no card uses balloons, an
inflator or a decorator's workshop; the resizing near-twins O-9 (cookie photographs on a
bakery tablet), G-161 / G-193 (bakery bench, bakeware), O-65 (plush animals on a bakery
bench), G-168 (picture frames on a workshop bench) and G-136 (stage gobos) use other
environments and kits. Siblings: none named in Appendix B.

Scene: a plywood sizing board in a maple frame (the source's panel frame) leaning back
``TILT`` deg at the back of a balloon-decorating bench, split by a maple batten (the
source's divider) into two bays; in each bay a brass inflation outlet holds a white latex
balloon by its neck, the emblem printed on the face toward the camera. Context, all outside
the board: an electric twin-nozzle balloon inflator (gauge, rocker switch, vents, cord)
whose hose runs to the board, curling-ribbon spools, a packet of uninflated balloons,
scissors, a helium cylinder with its regulator beside the bench, a pegboard of ribbon reels
on the wall. One softbox in front of the board, Standard view at ``EXPOSURE_EV``.

Geometry: a shape of size ``s`` px is printed at ``s * S`` world units per px; its balloon
has radius ``K_BALLOON * rmax * s * S``, where ``rmax`` is the farthest point of the unit
outline (1.0 for most shapes, 1.315 for the rounded square, 1.013 for the cross), so every
emblem reaches the same 1/K of the balloon face (g6-probe2: with K relative to the nominal
size the rounded square's corners wrapped to the balloon's limb). The bay centres sit
``SPREAD`` x the source's 220 px panel offset from the board centre, so two of the largest
balloons never touch; only the offsets are spread, sizes keep ``S``. The record's
per-frame ``scale`` drives the balloon radius. The camera looks
along the board normal from ``CAM_DIST``, so a balloon that grows towards the camera stays
centred on its outlet. The emblem decal is the record's unit outline projected onto the
balloon's front hemisphere along the board normal, so its silhouette is the source shape.
The neck, outlet and hose keep their size; only the balloon body (with its print) grows.
Balloon cues (g6-probe2 read as white balls): a glossy coated latex with a little
subsurface glow, a curling ribbon hanging from the reference balloon's tied neck, and the
working balloon's clear air hose running over the board from the inflator to its outlet.
The decal is dense (24 rings, edge steps <= 0.035) and lifted 0.6 % off the body:
g6-probe2's coarse decal (6 points per edge) cut into the sphere and tore at its edges.
Anchors: the emblem centre (front pole) computed from the record's size, not from the
keyframes.
"""

from __future__ import annotations

import json
import math

from think_gen.blender_train.record import Entity, TaskRecord

FAMILY = "G-6"
VERSION = "g6-v2"
S = 3.6 / 1024  # world units per canvas px of shape size (1 unit ~ 17 cm)
SPREAD = 310 / 220  # bay centres: source panel offset (220 px) x SPREAD
K_BALLOON = 1.45  # balloon radius / farthest emblem point
TILT = 12.0  # deg the board leans back; the camera looks along its normal
BOARD_HALF = 2.24  # board half-size (units), frame outside: 310 + 297 + 30 px x S
BOARD_FOOT = (0.78, 0.06)  # (y, z) of the board's bottom edge on the bench
OUTLET_LEN = 0.13  # brass outlet length along the board normal
NECK_LEN = 0.07  # latex neck between outlet and balloon body
CAM_DIST = 21.0
CAM_LENS = 120
CAM_DROP = 0.3  # camera target below the board centre (shows the bench props)
EXPOSURE_EV = -1.0
LATEX_RGB = (240, 238, 232)
INK_ROUGHNESS = 0.85
DECAL_LIFT = 1.006  # decal radius over the body's unit sphere
DECAL_RINGS, DECAL_STEP = 24, 0.035
HOSE_OUT = 0.045  # hose and ribbon run this far in front of the board face
PROMPT_RULES = [
    (" object so its size matches", " printed balloon so its size matches"),
    ("reference object", "reference balloon"),
]


def basis() -> tuple[tuple, tuple, tuple, tuple]:
    """Board centre, right, up (along the board) and normal (towards the camera)."""
    t = math.radians(TILT)
    ex = (1.0, 0.0, 0.0)
    ev = (0.0, math.sin(t), math.cos(t))
    n = (0.0, -math.cos(t), math.sin(t))
    y0, z0 = BOARD_FOOT
    centre = (0.0, y0 + BOARD_HALF * ev[1], z0 + BOARD_HALF * ev[2])
    return centre, ex, ev, n


def board_point(u: float, v: float, out: float = 0.0) -> tuple[float, float, float]:
    """Board coordinates (units right / up from the board centre, out along the normal)."""
    c, ex, ev, n = basis()
    return tuple(c[i] + u * ex[i] + v * ev[i] + out * n[i] for i in range(3))  # type: ignore[return-value]


def board_uv(x: float, y: float) -> tuple[float, float]:
    """Canvas px of a shape centre -> board (u, v) of its outlet."""
    return (x - 512.0) * S * SPREAD, (512.0 - y) * S * SPREAD


def on_board(x: float, y: float, out: float = 0.0) -> tuple[float, float, float]:
    """Canvas px (x, y) -> world point on the board face, ``out`` units along the normal."""
    return board_point(*board_uv(x, y), out)


def rmax(points: list[tuple[float, float]]) -> float:
    """Farthest point of a unit outline from its centre."""
    return max(math.hypot(x, y) for x, y in points)


def radius(size_px: float, r_unit: float = 1.0) -> float:
    """Balloon radius (units) for a shape of size ``size_px`` whose outline reaches ``r_unit``."""
    return K_BALLOON * r_unit * size_px * S


def front_pole(x: float, y: float, size_px: float, r_unit: float = 1.0) -> tuple:
    """Emblem centre: the balloon's front pole (record geometry, not keyframes)."""
    return on_board(x, y, OUTLET_LEN + NECK_LEN + 2 * radius(size_px, r_unit) * DECAL_LIFT)


def unit_points(e: Entity) -> list[tuple[float, float]]:
    """The record's unit outline of a shape entity (canvas orientation, y down).

    Read from the record, not imported from ``adapters.g6``: the adapters package imports
    pyarrow, which Blender's Python does not have.
    """
    if e.geom.type == "circle":
        r = float(e.geom.params["r"])
        return [(r * math.cos(2 * math.pi * k / 96), -r * math.sin(2 * math.pi * k / 96))
                for k in range(96)]  # fmt: skip
    return [(float(x), float(y)) for x, y in e.geom.params["points"]]


def decal_mesh(
    points: list[tuple[float, float]], rings: int = DECAL_RINGS, step: float = DECAL_STEP
) -> tuple[list, list]:
    """Unit-sphere decal: the unit outline scaled to reach 1/K, projected onto the front (-Y).

    In the balloon body's frame the body is the unit sphere; the emblem point ``p`` of the
    unit outline lies at ``p / (K * rmax)`` (world: ``p * size * S``).
    """
    k_scale = 1.0 / (K_BALLOON * rmax(points))
    outline = [(x * k_scale, -y * k_scale) for x, y in points]  # canvas y down -> local z up
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    if area < 0:  # counter-clockwise as seen from the front, so faces point at the camera
        outline.reverse()
    dense: list[tuple[float, float]] = []
    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        k = max(1, math.ceil(math.dist(a, b) / step))
        for j in range(k):
            t = j / k
            dense.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    m = len(dense)
    verts = [(0.0, -DECAL_LIFT, 0.0)]

    def lift(a: float, c: float) -> tuple[float, float, float]:
        return (a * DECAL_LIFT, -math.sqrt(max(1.0 - a * a - c * c, 0.0)) * DECAL_LIFT,
                c * DECAL_LIFT)  # fmt: skip

    for r in range(1, rings + 1):
        f = r / rings
        verts.extend(lift(px * f, pz * f) for px, pz in dense)
    faces = []
    for j in range(m):
        faces.append((0, 1 + j, 1 + (j + 1) % m))
    for r in range(1, rings):
        o0, o1 = 1 + (r - 1) * m, 1 + r * m
        for j in range(m):
            j2 = (j + 1) % m
            faces.append((o0 + j, o1 + j, o1 + j2, o0 + j2))
    return verts, faces


def layout_sides(rec: TaskRecord) -> dict[str, tuple[float, float]]:
    """Canvas centre of each task entity."""
    return {e.id: (e.state(0)["x"], e.state(0)["y"]) for e in rec.entities if e.role == "task"}


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import stage as st

    from think_gen.blender_train.blender.common import Built, phrase_map

    m = st.mats()
    rng = ctx.rng("light")
    t = math.radians(TILT)
    centre, ex, ev, n = basis()
    frames = rec.frames
    shape = rec.scene["shape"]
    H = BOARD_HALF

    def set_inputs(mat, **values) -> None:  # noqa: ANN001
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        for name, value in values.items():
            key = name.replace("_", " ")
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = value

    # ------------------------------------------------------------------ room and bench
    plaster = b.mat("Workshop wall plaster", (206, 200, 188), 0.92, noise=0.06)
    b.box("Workshop back wall", (0, 3.5, 3.5), (24, 0.2, 14), plaster, bevel=0)
    b.box("Workshop floor", (0, 0, -5.45), (24, 24, 0.1), m["concrete"], bevel=0)
    b.box("Decorating bench top", (0, -0.5, -0.13), (10.5, 4.9, 0.26), m["maple"], bevel=0.03)
    for x in (-4.9, 4.9):
        for y in (-2.65, 1.65):
            b.box("Bench leg", (x, y, -2.8), (0.28, 0.28, 5.2), m["walnut"], bevel=0.02)
    b.box("Bench front apron", (0, -2.85, -0.55), (9.6, 0.1, 0.55), m["walnut"], bevel=0.01)

    # ------------------------------------------------------------------ sizing board
    board_root = b.root("Balloon sizing board")
    board_root.location = centre
    board_root.rotation_euler = (-t, 0.0, 0.0)
    ply = b.mat("Painted plywood sizing board", (86, 98, 108), 0.8, noise=0.05)
    b.box("Sizing board panel", (0, 0.06, 0), (2 * H, 0.1, 2 * H), ply, board_root, bevel=0.01)
    rail = m["maple"]
    fw = 0.1
    for sx in (-1, 1):
        b.box("Board frame stile", (sx * (H + fw / 2), 0.04, 0), (fw, 0.16, 2 * H + 2 * fw),
              rail, board_root, bevel=0.012)  # fmt: skip
        b.box("Board frame rail", (0, 0.04, sx * (H + fw / 2)), (2 * H, 0.16, fw), rail,
              board_root, bevel=0.012)  # fmt: skip
    if rec.scene["layout"] == "vertical":
        b.box("Bay divider batten", (0, -0.01, 0), (2 * H, 0.06, 0.05), rail, board_root,
              bevel=0.008)  # fmt: skip
    else:
        b.box("Bay divider batten", (0, -0.01, 0), (0.05, 0.06, 2 * H), rail, board_root,
              bevel=0.008)  # fmt: skip
    for sx in (-1.5, 1.5):  # kickstand struts behind the board
        b.tube("Board kickstand strut", [(sx, 1.55, 3.0), (sx, 1.85, 0.0)], 0.04, m["walnut"])
    for fx, fz in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
        b.cyl("Board corner screw", (fx * (H - 0.3), -0.002, fz * (H - 0.3)), 0.025, 0.012,
              m["steel"], board_root, axis="Y", vertices=12)  # fmt: skip

    # ------------------------------------------------------------------ balloons
    latex = b.mat("White latex balloon", LATEX_RGB, 0.28)
    set_inputs(latex, Specular_IOR_Level=0.45, Coat_Weight=0.6, Coat_Roughness=0.06,
               Subsurface_Weight=0.15, Subsurface_Scale=0.03)  # fmt: skip
    neck_latex = b.mat("Balloon neck latex", (228, 224, 214), 0.4)
    color = tuple(rec.entity("resizable").color)
    ink = b.mat(f"Balloon print ink {color}", color, INK_ROUGHNESS)
    set_inputs(ink, Specular_IOR_Level=0.08)
    brass = m["brass"]
    pts = unit_points(rec.entity("resizable"))
    r_unit = rmax(pts)
    dverts, dfaces = decal_mesh(pts)

    def balloon(eid: str, x: float, y: float, fed: bool):  # noqa: ANN202
        root = b.root(f"Balloon outlet {eid}")
        root.location = on_board(x, y, 0.0)
        root.rotation_euler = (-t, 0.0, 0.0)
        b.cyl("Brass outlet flange", (0, -0.01, 0), 0.075, 0.02, brass, root, axis="Y")
        b.cyl("Brass inflation outlet", (0, -OUTLET_LEN / 2, 0), 0.026, OUTLET_LEN, brass,
              root, axis="Y")  # fmt: skip
        b.cyl("Outlet valve collar", (0, -0.05, 0), 0.034, 0.03,
              m["black"] if fed else m["steel"], root, axis="Y")  # fmt: skip
        lip = b.lathe("Rolled balloon neck lip", [(0.0, 0.03), (0.012, 0.037), (0.024, 0.031)],
                      neck_latex, root)  # fmt: skip
        lip.rotation_euler.x = math.pi / 2
        lip.location = (0, -OUTLET_LEN + 0.03, 0)
        neck = b.lathe("Latex balloon neck",
                       [(0.0, 0.032), (NECK_LEN * 0.5, 0.034), (NECK_LEN, 0.05)], neck_latex,
                       root)  # fmt: skip
        neck.rotation_euler.x = math.pi / 2
        neck.location = (0, -OUTLET_LEN, 0)
        body = b.root(f"Balloon body pivot {eid}", parent=root)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.0)
        sph = bpy.context.object
        for poly in sph.data.polygons:
            poly.use_smooth = True
        b.finish(sph, f"Printed latex balloon {eid}", latex, body)
        decal = b.mesh(f"Printed balloon emblem {eid}", dverts, dfaces, ink, body)
        for poly in decal.data.polygons:
            poly.use_smooth = True
        e = rec.entity(eid)
        for f in range(frames):
            r = radius(e.state(f)["scale"], r_unit)
            body.location = (0, -(OUTLET_LEN + NECK_LEN + r), 0)
            body.scale = (r, r, r)
            body.keyframe_insert("location", frame=f + 1)
            body.keyframe_insert("scale", frame=f + 1)
        return body, decal

    pos = layout_sides(rec)
    entity_objects: dict = {}
    identity_objects: dict = {}
    anchors: dict = {}
    for eid in ("resizable", "reference"):
        x, y = pos[eid]
        body, decal = balloon(eid, x, y, eid == "resizable")
        entity_objects[eid] = [body]
        identity_objects[eid] = [decal]
        e = rec.entity(eid)
        anchors[eid] = lambda f, x=x, y=y, e=e: front_pole(x, y, e.state(f)["scale"], r_unit)

    # Curling ribbon tied to the reference balloon's neck, draped down the board beside
    # the outlet (it hangs below the balloon, which never changes size).
    ru, rv = board_uv(*pos["reference"])
    r_ref = radius(rec.entity("reference").state(0)["scale"], r_unit)
    drop = min(r_ref + 0.55, rv + H - 0.15)  # never below the board's bottom rail
    curl = []
    for k in range(25):
        q = k / 24
        out = OUTLET_LEN - 0.02 if q < 0.08 else max(HOSE_OUT, OUTLET_LEN - 0.9 * q)
        curl.append(board_point(ru + 0.05 + 0.12 * q + 0.04 * math.sin(q * 14),
                                rv - 0.03 - drop * q, out))  # fmt: skip
    ribbon_mat = b.mat("Gold curling ribbon", (205, 170, 82), 0.25, 0.4)
    b.tube("Curling ribbon on reference balloon", curl, 0.012, ribbon_mat)

    # ------------------------------------------------------------------ inflator + hose
    inflator = b.root("Electric balloon inflator")
    inflator.location = (1.75, -1.3, 0.0)
    shell = b.mat("Inflator charcoal plastic shell", (58, 62, 68), 0.45)
    b.box("Inflator housing", (0, 0, 0.42), (1.1, 0.7, 0.84), shell, inflator, bevel=0.08)
    b.box("Inflator top cap", (0, 0, 0.86), (1.0, 0.62, 0.06), m["black"], inflator,
          bevel=0.02)  # fmt: skip
    for sx in (-0.22, 0.22):
        b.cyl("Inflator twin nozzle", (sx, 0.05, 1.0), 0.04, 0.26, m["chrome"], inflator)
    b.cyl("Inflator pressure gauge bezel", (0.25, -0.36, 0.55), 0.13, 0.04, m["chrome"],
          inflator, axis="Y")  # fmt: skip
    b.cyl("Inflator gauge face", (0.25, -0.385, 0.55), 0.11, 0.01, m["white"], inflator,
          axis="Y")  # fmt: skip
    b.box("Gauge needle", (0.25, -0.392, 0.58), (0.012, 0.004, 0.09), m["red"], inflator,
          bevel=0)  # fmt: skip
    b.box("Inflator rocker switch", (-0.25, -0.37, 0.55), (0.16, 0.05, 0.1), m["red"],
          inflator, bevel=0.01)  # fmt: skip
    for k in range(5):
        b.box("Inflator vent slot", (-0.3 + 0.15 * k, -0.355, 0.25), (0.08, 0.01, 0.2),
              m["black"], inflator, bevel=0)  # fmt: skip
    for sx in (-0.45, 0.45):
        for sy in (-0.25, 0.25):
            b.cyl("Inflator rubber foot", (sx, sy, 0.015), 0.05, 0.03, m["black"], inflator)
    # Clear air hose: inflator nozzle -> board's lower right corner -> along the bottom rail
    # -> up beside the outlet column -> into the working balloon's outlet (behind it).
    hose = b.mat("Clear PVC air hose", (196, 210, 214), 0.2)
    wu, wv = board_uv(*pos["resizable"])
    col = wu - 0.14  # left of the outlet; the reference ribbon hangs on the right
    bottom = -H + 0.14
    path = [(1.53, -1.25, 1.12), (1.53, -1.2, 1.32), (1.6, -0.9, 1.0), (1.75, -0.4, 0.35)]
    path += [board_point(H - 0.22, bottom, HOSE_OUT), board_point(col + 0.12, bottom, HOSE_OUT),
             board_point(col, bottom + 0.12, HOSE_OUT), board_point(col, wv - 0.12, HOSE_OUT),
             board_point(col + 0.1, wv, HOSE_OUT)]  # fmt: skip
    b.tube("Inflator air hose", path, 0.032, hose)
    b.tube("Inflator power cord", [(2.3, -1.2, 0.2), (2.6, -0.8, 0.03), (3.2, 0.4, 0.03)],
           0.02, m["black"])  # fmt: skip

    # ------------------------------------------------------------------ context props
    ribbon_colors = ((196, 196, 200), (205, 170, 82), (238, 236, 230))
    for k, (rx, ry) in enumerate(((-1.45, -1.8), (-0.85, -2.2), (-2.05, -2.3))):
        spool = b.root("Curling ribbon spool")
        spool.location = (rx, ry, 0.0)
        b.cyl("Ribbon spool flange", (0, 0, 0.02), 0.27, 0.04, m["white"], spool)
        b.cyl("Wound curling ribbon", (0, 0, 0.13), 0.23,
              0.18, b.mat(f"Curling ribbon {k}", ribbon_colors[k], 0.25, 0.4), spool)  # fmt: skip
        b.cyl("Ribbon spool flange", (0, 0, 0.24), 0.27, 0.04, m["white"], spool)
        b.cyl("Ribbon spool hub", (0, 0, 0.13), 0.06, 0.26, m["black"], spool)
    packet = b.mat("Balloon packet card", (226, 222, 212), 0.85)
    b.box("Packet of uninflated balloons", (0.15, -2.0, 0.03), (0.95, 0.6, 0.06), packet,
          bevel=0.02)  # fmt: skip
    for k in range(4):
        limp = b.lathe(
            "Uninflated latex balloon",
            [(0.0, 0.0), (0.05, 0.05), (0.22, 0.065), (0.36, 0.05), (0.42, 0.0)],
            b.mat("Uninflated latex", (232, 228, 218), 0.5),
        )
        limp.rotation_euler = (0.0, math.pi / 2, 0.3 + 0.5 * k)
        limp.location = (0.05 + 0.2 * k, -2.45 + 0.06 * k, 0.07)
    shears = b.root("Ribbon scissors")
    shears.location = (0.95, -2.5, 0.02)
    shears.rotation_euler.z = 0.4
    b.box("Scissor blade", (0.25, 0, 0.0), (0.5, 0.05, 0.015), m["steel"], shears, bevel=0.005)
    b.box("Scissor blade", (0.25, 0.04, 0.015), (0.5, 0.05, 0.015), m["steel"], shears,
          bevel=0.005)  # fmt: skip
    for sy in (-0.07, 0.11):
        b.torus("Scissor handle loop", (-0.12, sy, 0.01), 0.08, 0.022, m["red"], shears)
    # Party-size helium canister on the bench, left of the board.
    tank = b.root("Helium canister")
    tank.location = (-2.9, 0.3, 0.0)
    tank_paint = b.mat("Helium canister paint", (150, 160, 168), 0.4, 0.3)
    b.lathe("Helium canister body",
            [(0.0, 0.0), (0.02, 0.55), (2.2, 0.55), (2.5, 0.35), (2.62, 0.11)], tank_paint,
            tank)  # fmt: skip
    b.cyl("Canister foot ring", (0, 0, 0.04), 0.57, 0.08, m["black"], tank)
    b.cyl("Canister valve", (0, 0, 2.72), 0.075, 0.24, m["brass"], tank)
    b.cyl("Canister tilt nozzle", (0.13, 0, 2.82), 0.03, 0.28, m["black"], tank, axis="X")
    b.cyl("Canister valve collar", (0, 0, 2.62), 0.13, 0.06, m["chrome"], tank)
    peg = b.mat("Wall pegboard", (214, 196, 160), 0.75)
    b.box("Ribbon pegboard", (3.3, 3.37, 3.6), (1.4, 0.05, 3.0), peg, bevel=0)
    for k, z in enumerate((4.6, 3.7, 2.8)):
        b.cyl("Pegboard hook", (3.3, 3.25, z + 0.3), 0.015, 0.25, m["steel"], axis="Y")
        b.cyl("Hanging ribbon reel", (3.3, 3.2, z), 0.22, 0.1,
              b.mat(f"Reel ribbon {k}", ribbon_colors[(k + 1) % 3], 0.3, 0.3), axis="Y")  # fmt: skip

    # ------------------------------------------------------------------ camera, light
    target = tuple(centre[i] - CAM_DROP * ev[i] for i in range(3))
    cam = b.camera(tuple(target[i] + CAM_DIST * n[i] for i in range(3)), target, CAM_LENS)
    cam.data.clip_end = 200
    b.studio("art_studio_2k.hdr", 0.55 * (1 + rng.uniform(-0.08, 0.08)))
    soft = tuple(centre[i] + 9.5 * n[i] for i in range(3))
    b.area("Close-up softbox", soft, 1100 * (1 + rng.uniform(-0.08, 0.08)), 7.5, centre,
           (1, 0.97, 0.92))  # fmt: skip
    scene = bpy.context.scene
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    res = rec.entity("resizable")

    def state_key(f: int) -> str:
        return json.dumps(round(res.state(f)["scale"], 3))

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": ["resizable", "reference"],
            "shape": shape,
            "emblem_rmax": round(r_unit, 4),
            "balloon_radius_units": {
                "resizable_from": round(radius(res.state(0)["scale"], r_unit), 4),
                "resizable_to": round(radius(res.state(frames - 1)["scale"], r_unit), 4),
                "reference": round(radius(rec.entity("reference").state(0)["scale"], r_unit), 4),
            },
            "board_tilt_deg": TILT,
            "hdri": "art_studio_2k.hdr",
            "unstaged": ["panel outlines (board frame and batten stand in)"],
        },
        state_key=state_key,
        identity_objects=identity_objects,
    )
