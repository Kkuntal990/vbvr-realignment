"""O-8 training design (new, no bench sample): laser-cut steel parts on four motorised
rotary indexing tables on a machine-shop bench; the answer table's part turns under servo
drive.

Concept (three candidates, chosen by whether the object can physically turn in its own
plane about the shape's bounding-box centre by any of the 46 source angles, carrying the
source's orientation dot, with something credible starting and stopping it):

1. **Chosen - rotary indexing tables in a machine shop.** Each symbol is a powder-coated
   laser-cut steel blank lying centred on the steel platter of a servo-driven rotary table
   (cast-iron body, T-slotted platter, servo motor with cable); a black-oxide **locating
   pin** stands in the platter at the source's marker-dot position and goes through (or
   beside) the blank, so it turns with it exactly as the dot does - including where the dot
   lies outside the outline (triangle, kite, heart, star, chevron, minus, diamond). The
   platter carries the part, so the turn is about the bounding-box centre even where that
   point is outside the material (L-shape, chevron). The answer station is closed by a
   sliding grey hammertone sheet-steel guard with a white stencil panel "?" (the source's
   "?" placeholder; grey because any paint could match the blanks); the guard slides
   off along its rails over frames 8-11 and the copy of C stands revealed at rotation 0 on
   frame 12 (the source's copy step); the servo then turns it at a constant rate,
   ``R * (f - 12) / 47``, and stops on frame 59. Props: steel fabrication bench, painted
   stencil arrows between the stations, red tool chest, digital caliper, blue parts bin
   with spare blanks, spray can, chip brush, pegboard wall with spanners.
2. Shaped cake or biscuit plaques on decorating turntables - rejected: it is the
   Out-of-Domain O-85 kit (cake-decorating turntables, the rotation twin), and a bakery
   would repeat the O-10 / O-12 sibling look.
3. Painted plywood cut-outs on wall-mounted motor hubs - rejected: an in-plane spin needs a
   hub at the bounding-box centre, which lies outside the material for L-shape and chevron,
   and the eight symbols whose dot falls outside the outline would need the dot floating
   on the wall.

Separation and siblings: no Out-of-Domain card uses machine tools or rotary tables.
Checked against O-85 (cake turntables; release frames show shaped plaques on a wooden floor
with curved-arrow labels), O-6 (a purple metal bracket pivoting on a dark mat), G-212
(roundabout signs), G-218 (cheesecake angles), O-9 / O-11 (cookie photos, painting studio).
In-Domain siblings: O-10 pastry cutters, O-12 spice grinders, O-13 leather dies, O-14
projected tailoring patterns, O-7 (this programme's other new design) a sign workshop wall;
rotation siblings O-44 (wooden pipe puzzle), O-55 (wooden block sculpture), G-25 (tool
shadow board) are other kits.

Geometry: source canvas -> bench plane at ``S`` dm per px (blanks 16 cm, platters 30 cm,
stations at the source centres). The pin is the source dot (radius 12 px, at (-56, -56)
before rotation, ``scene["dot_at"]``). Colour carries no task identity here (all four
blanks share one paint), so no entity is declared for the colour check; the blanks keep
the source colour as their powder coat.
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

FAMILY = "O-8"
VERSION = "o8-v2"
S = 0.01  # world units (dm) per source px
EV = -1.0
BODY_TOP = 0.86  # rotary-table body top (platter root height)
PLATTER_R, PLATTER_H = 1.5, 0.16
PART_Z0, PART_Z1 = PLATTER_H + 0.004, PLATTER_H + 0.064  # 6 mm blank on the platter
PIN_TOP = PART_Z1 + 0.05
COVER = 3.3  # guard footprint
COVER_H = 0.5
GUARD_Z = BODY_TOP + 0.02  # guard rim: clears the right-hand servo motor it slides over
SLIDE = 3.75  # guard travel to the right
SLIDE_FRAMES = (8, 12)  # moving on 8-11, parked from 12
ARROW_BOLD = 2.5
FILL = 0.86  # o8-probe1 at 0.92 cut the shop context to the frame edges
PROMPT_RULES = [
    (
        "using simple shapes.",
        "using shaped steel parts on four rotary tables on a machine-shop bench.",
    ),
    (
        "A and C are the original shapes, B shows shape A after a rotation",
        "A and C are the original parts, B shows part A after a rotation",
    ),
    ("Generate the missing shape at the ? position", "Generate the missing part at the ? position"),
]


def to_bench(x_src: float, y_src: float) -> tuple[float, float]:
    """Source canvas px -> bench (x, y)."""
    return (x_src - 512) * S, (512 - y_src) * S


def local(pts: list[list[float]]) -> list[tuple[float, float]]:
    """Centre-relative source px (y down) -> bench-plane offsets (x, y)."""
    return [(x * S, -y * S) for x, y in pts]


def prism(name: str, loops: list[list[tuple[float, float]]], z0: float, z1: float, top,
          side=None, parent=None):  # fmt: skip
    """A closed prism of ``loops`` (outer + holes, plane offsets); ``side`` paints its walls."""
    loops = [lp for lp in loops if len(lp) >= 3]
    flat = [p for lp in loops for p in lp]
    tris = mg.tessellate_polygon([[Vector((x, y, 0.0)) for x, y in lp] for lp in loops])
    n = len(flat)
    verts = [(x, y, z0) for x, y in flat] + [(x, y, z1) for x, y in flat]
    faces = [(c, bb, a) for a, bb, c in tris] + [(a + n, bb + n, c + n) for a, bb, c in tris]
    o = 0
    for lp in loops:
        m = len(lp)
        faces += [(o + i, o + (i + 1) % m, o + (i + 1) % m + n, o + i + n) for i in range(m)]
        o += m
    ob = b.mesh(name, verts, faces, top, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if side is not None:
        ob.data.materials.append(side)
        for face in bm.faces:
            face.material_index = 1 if abs(face.normal.z) < 0.5 else 0
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def smooth(u: float) -> float:
    """Smoothstep on [0, 1]."""
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def cover_offset(f: int) -> float:
    """Guard travel (world x) on frame ``f``: closed to 7, sliding 8-11, parked from 12."""
    a, z = SLIDE_FRAMES
    return SLIDE * smooth((f - (a - 1)) / (z - (a - 1)))


def fit_camera(points: list[tuple[float, float, float]], direction: Vector, lens: float,
               fill: float):  # fmt: skip
    """Perspective camera along ``direction`` that frames every point with a margin."""
    scene = bpy.context.scene
    target = sum((Vector(p) for p in points), Vector()) / len(points)
    cam = b.camera(tuple(target + direction * 30), tuple(target), lens)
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


def shop(m: dict, rng) -> None:
    """Steel fabrication bench, floor, back wall with pegboard, and context props."""
    # Procedural ground steel (the asset set's only metal texture, Metal007, is bumpy gold).
    steel_top = surface("Ground steel bench plate", (112, 116, 120), 0.42, 22, 0.03, 0.6)
    b.box("Steel fabrication bench top", (0.8, 0, -0.25), (16.0, 12.4, 0.5), steel_top, bevel=0.06)
    for x in (-6.9, 8.5):
        for y in (-5.9, 5.9):
            b.box("Bench square-tube leg", (x, y, -4.8), (0.5, 0.5, 8.6), m["black_ptd"],
                  bevel=0.03)  # fmt: skip
    b.box("Workshop concrete floor", (0, 0, -9.2), (80, 80, 0.2), b.pbr("Concrete048",
          (140, 138, 132), 0.06), bevel=0)  # fmt: skip
    wall = surface("Painted block wall", (196, 198, 192), 0.9, 12, 0.04)
    b.box("Machine shop back wall", (0, 9.0, 2.0), (60, 0.4, 30), wall, bevel=0)
    peg = surface("Pegboard tool panel", (178, 150, 112), 0.85, 160, 0.06)
    b.box("Pegboard tool panel", (0, 8.7, 4.2), (14.0, 0.12, 6.0), peg, bevel=0.02)
    for k, (x, ln) in enumerate([(-5.2, 1.6), (-4.4, 1.9), (-3.6, 2.2), (3.4, 1.4), (4.2, 1.7)]):
        b.cyl("Pegboard hook", (x, 8.5, 5.6), 0.04, 0.4, m["steel"], axis="Y")
        b.box("Combination spanner", (x, 8.55, 5.5 - ln / 2), (0.22, 0.05, ln), m["chrome"],
              bevel=0.02)  # fmt: skip
    # Red tool chest, back left.
    chest = b.root("Machinist tool chest", (-5.6, 5.1, 0))
    red = b.mat("Tool chest red enamel", (168, 30, 28), 0.35)
    b.box("Tool chest body", (0, 0, 0.9), (2.4, 1.6, 1.8), red, chest, bevel=0.04)
    for k in range(4):
        z = 0.3 + k * 0.42
        b.box("Tool chest drawer pull", (0, -0.82, z), (1.6, 0.06, 0.06), m["chrome"], chest,
              bevel=0.01)  # fmt: skip
        b.box("Drawer seam", (0, -0.805, z + 0.2), (2.3, 0.02, 0.015), m["black"], chest, bevel=0)
    # Blue parts bin with spare blanks, back right.
    binr = b.root("Parts bin with spare blanks", (6.4, 4.6, 0))
    blue = b.mat("Blue polypropylene bin", (36, 82, 160), 0.45)
    b.box("Parts bin floor", (0, 0, 0.05), (2.0, 1.4, 0.1), blue, binr, bevel=0.02)
    for dx, dy, w, d in ((0, 0.68, 2.0, 0.08), (0, -0.68, 2.0, 0.08), (0.96, 0, 0.08, 1.4),
                         (-0.96, 0, 0.08, 1.4)):  # fmt: skip
        b.box("Parts bin wall", (dx, dy, 0.45), (w, d, 0.9), blue, binr, bevel=0.02)
    for k in range(3):
        blank = b.box("Spare steel blank", (0.1 * k - 0.1, 0.05 * k, 0.15 + 0.07 * k),
                      (1.2, 0.9, 0.05), m["steel"], binr, bevel=0.01)  # fmt: skip
        blank.rotation_euler.z = math.radians(rng.uniform(-15, 15))
    # Digital caliper, front left.
    cal = b.root("Digital caliper", (-4.2, -5.0, 0.0))
    cal.rotation_euler.z = math.radians(8)
    b.box("Caliper beam", (0, 0, 0.04), (3.0, 0.32, 0.06), m["steel"], cal, bevel=0.01)
    b.box("Caliper fixed jaw", (-1.4, 0.45, 0.04), (0.2, 0.7, 0.06), m["steel"], cal, bevel=0.01)
    b.box("Caliper slide jaw", (-0.5, 0.45, 0.05), (0.22, 0.7, 0.08), m["steel"], cal,
          bevel=0.01)  # fmt: skip
    b.box("Caliper readout body", (-0.2, -0.05, 0.1), (0.9, 0.5, 0.12), m["black_ptd"], cal,
          bevel=0.03)  # fmt: skip
    lcd = b.mat("Caliper LCD", (150, 160, 140), 0.3)
    b.box("Caliper LCD window", (-0.2, -0.05, 0.165), (0.55, 0.28, 0.01), lcd, cal, bevel=0)
    # Spray can and chip brush, front right.
    b.cyl("Cutting fluid spray can", (6.2, -5.2, 0.6), 0.32, 1.2,
          b.mat("Spray can blue", (40, 70, 150), 0.35, 0.4))  # fmt: skip
    b.cyl("Spray can cap", (6.2, -5.2, 1.3), 0.26, 0.2, m["white"])
    brush = b.root("Chip brush", (0.4, -5.3, 0.0))
    brush.rotation_euler.z = math.radians(-12)
    b.box("Chip brush handle", (0, 0, 0.08), (1.5, 0.22, 0.14), m["maple"], brush, bevel=0.03)
    b.box("Chip brush bristles", (1.0, 0, 0.1), (0.6, 0.5, 0.18),
          b.mat("Natural bristle", (196, 164, 112), 0.9, noise=0.4), brush, bevel=0.02)  # fmt: skip


def rotary_table(name: str, cx: float, cy: float, side: str, m: dict, iron, cable):
    """Static body of one rotary table; returns the platter root (rotates about z).

    ``side`` ("back", "left" or "right") is where the servo motor sits: away from the
    arrows, the other stations and the answer guard's rails.
    """
    b.box(name + " base", (cx, cy, 0.12), (3.5, 3.3, 0.24), iron, bevel=0.05)
    b.cyl(name + " body", (cx, cy, 0.24 + (BODY_TOP - 0.24) / 2), 1.62, BODY_TOP - 0.24, iron,
          vertices=64)  # fmt: skip
    for sx in (-1.45, 1.45):
        for sy in (-1.35, 1.35):
            b.cyl(name + " hold-down bolt", (cx + sx, cy + sy, 0.27), 0.09, 0.06, m["steel"],
                  vertices=12)  # fmt: skip
    ux, uy = {"back": (0, 1), "left": (-1, 0), "right": (1, 0)}[side]
    axis = "Y" if uy else "X"

    def at(d: float, z: float) -> tuple[float, float, float]:
        return (cx + ux * d, cy + uy * d, z)

    gear = (0.5, 0.8) if uy else (0.8, 0.5)
    b.box(name + " worm gear housing", at(1.62 + 0.25, 0.55), (*gear[::-1], 0.6), iron,
          bevel=0.04)  # fmt: skip
    b.cyl(name + " servo motor", at(1.62 + 0.5 + 0.6, 0.55), 0.3, 1.2, m["black_ptd"],
          axis=axis)  # fmt: skip
    b.cyl(name + " servo end cap", at(1.62 + 1.7 + 0.08, 0.55), 0.26, 0.16, m["alu"], axis=axis)
    e0, e1 = at(1.62 + 1.75, 0.55), at(1.62 + 2.3, 0.04)
    # The cable runs over the bench to its edge (x -7.0..8.6, y -6..6) and drops off there.
    far = (min(max(e1[0] + ux * 2.0, -7.0), 8.6), min(max(e1[1] + uy * 2.0, -6.0), 6.0), 0.04)
    b.tube(name + " servo cable", [e0, e1, far], 0.06, cable)
    slot_mat = b.mat("T-slot shadow", (58, 60, 62), 0.6, 0.5)
    plat = b.root(name + " platter")
    plat.location = (cx, cy, BODY_TOP)
    b.cyl(name + " T-slot platter", (0, 0, PLATTER_H / 2), PLATTER_R, PLATTER_H, m["steel"], plat,
          vertices=96)  # fmt: skip
    for k in range(4):
        a = math.radians(45 + 90 * k)
        slot = b.box(name + " T-slot", (0.85 * math.cos(a), 0.85 * math.sin(a), PLATTER_H),
                     (1.1, 0.07, 0.006), slot_mat, plat, bevel=0)  # fmt: skip
        slot.rotation_euler.z = a
    b.torus(name + " platter rim", (0, 0, PLATTER_H - 0.01), PLATTER_R - 0.01, 0.02, m["chrome"],
            plat)  # fmt: skip
    return plat


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the machine-shop scene for one record."""
    rng = ctx.rng("o8")
    m = st.mats()
    shop(m, rng)
    iron = b.mat("Machine grey cast iron", (84, 96, 92), 0.55, 0.2, noise=0.2)
    cable = b.mat("Servo cable", (28, 28, 30), 0.6)
    paint = b.mat(f"Powder-coated steel blank {tuple(rec.entity('cell_A').color)}",
                  tuple(rec.entity("cell_A").color), 0.55)  # fmt: skip
    edge = b.mat("Laser-cut edge oxide", (40, 40, 42), 0.5, 0.6)
    pin_mat = b.mat("Black-oxide locating pin", (22, 22, 24), 0.32, 0.8)
    dot_x, dot_y = rec.scene["dot_at"]
    dot_r = float(rec.scene["dot_r"]) * S
    cells = [e for e in rec.entities if e.kind == "analogy_shape"]
    parts: dict[str, list] = {}
    anchors = {}
    fit: list[tuple[float, float, float]] = []
    platters = {}
    for e in cells:
        row = e.attrs["row"]
        outline = rec.scene["outlines"][str(row)]
        cx, cy = to_bench(e.track[0]["x"], e.track[0]["y"])
        side = {"cell_A": "back", "cell_B": "back", "cell_C": "left", "cell_D": "right"}[e.id]
        plat = rotary_table(f"Rotary table {e.id[-1]}", cx, cy, side, m, iron, cable)
        platters[e.id] = plat
        part = prism("Powder-coated laser-cut steel blank", [local(outline)], PART_Z0, PART_Z1,
                     paint, edge, plat)  # fmt: skip
        pin = b.cyl("Black-oxide locating pin", (dot_x * S, -dot_y * S, PLATTER_H + (PIN_TOP -
                    PLATTER_H) / 2), dot_r, PIN_TOP - PLATTER_H, pin_mat, plat)  # fmt: skip
        parts[e.id] = [part, pin]
        for f in range(rec.frames):
            plat.rotation_euler.z = math.radians(e.track[f].get("angle", 0.0))
            plat.keyframe_insert("rotation_euler", frame=f + 1)
        fit += [
            (cx + PLATTER_R * math.cos(a), cy + PLATTER_R * math.sin(a), BODY_TOP + PLATTER_H)
            for a in (math.radians(15 * k) for k in range(24))
        ]

        def anchor_fn(eid: str = e.id, ox: float = cx, oy: float = cy, pts=outline):
            ent = rec.entity(eid)

            def fn(f: int) -> tuple[float, float, float]:
                a = math.radians(ent.track[min(f, rec.frames - 1)].get("angle", 0.0))
                c, s = math.cos(a), math.sin(a)
                # raster convention: local y down, CCW on screen by the record angle
                rot = [(x * c + y * s, -x * s + y * c) for x, y in pts]
                rx, ry = max(rot, key=lambda q: (q[0], -abs(q[1])))
                return (ox + rx * S, oy - ry * S, BODY_TOP + PART_Z1)

            return fn

        anchors[e.id] = anchor_fn()
    # The answer station's sliding guard and its rails.
    d = rec.entity("cell_D")
    dx, dy = to_bench(d.track[0]["x"], d.track[0]["y"])
    # Neutral hammertone guard: a coloured guard could match the blanks' paint (all 400).
    yellow = b.mat("Grey hammertone guard paint", (150, 158, 166), 0.5, 0.3, noise=0.15)
    label = b.mat("White stencil panel", (232, 230, 222), 0.7)
    guard = b.root("Sliding station guard")
    t = 0.05
    b.box("Guard top plate", (0, 0, COVER_H - t / 2), (COVER, COVER, t), yellow, guard, bevel=0.02)
    h = COVER / 2 - t / 2
    for sx, sy, w, dd in ((0, h, COVER, t), (0, -h, COVER, t), (h, 0, t, COVER), (-h, 0, t, COVER)):
        b.box("Guard side wall", (sx, sy, COVER_H / 2), (w, dd, COVER_H), yellow, guard, bevel=0.01)
    b.box("Guard stencil panel", (0, 0, COVER_H + 0.002), (1.7, 1.7, 0.004), label, guard, bevel=0)
    b.text("Stencilled question mark", "?", (0, -0.1, COVER_H + 0.006), 1.4, m["black"], guard)
    for f in range(rec.frames):
        guard.location = (dx + cover_offset(f), dy, GUARD_Z)
        guard.keyframe_insert("location", frame=f + 1)
    for side in (-1, 1):
        ry = dy + side * (COVER / 2 + 0.12)
        b.box("Guard slide rail", (dx + SLIDE / 2 + 0.3, ry, GUARD_Z - 0.05),
              (COVER + SLIDE + 0.8, 0.12, 0.1), m["steel"], bevel=0.02)  # fmt: skip
        for px in (dx - COVER / 2 - 0.05, dx + SLIDE + COVER / 2 + 0.6):
            b.box("Guard rail post", (px, ry, (GUARD_Z - 0.1) / 2), (0.16, 0.16, GUARD_Z - 0.1),
                  m["steel"], bevel=0.02)  # fmt: skip
    # Painted stencil arrows on the bench between the stations.
    blk = b.mat("Black stencil paint", (20, 20, 20), 0.8)
    for y in (256, 768):
        arrow = rec.entity(f"arrow_{y}")
        ax, ay = to_bench(arrow.track[0]["x"], arrow.track[0]["y"])
        pts = [(ax + x * S, ay - yy * ARROW_BOLD * S) for x, yy in arrow.geom.params["points"]]
        prism("Painted stencil arrow", [pts], 0.0005, 0.003, blk)
    # Light: studio HDRI, an overhead shop softbox and a low fill.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.6, 0.1))
    b.area("Machine shop overhead softbox", (0, -4, 16), jitter(rng, 1900, 0.1), 10, (0, 0, 0),
           (0.96, 0.98, 1.0))  # fmt: skip
    b.area("Bench fill light", (-9, -8, 6), jitter(rng, 300, 0.1), 6, (0, 0, 0), (1, 0.95, 0.88))
    constant_keys()
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EV
    az = math.radians(-10 + rng.uniform(-2, 2))
    el = math.radians(57)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    fit += [(x, -5.0, 0.0) for x in (-4.0, 3.5)]
    cam = fit_camera(fit, direction, 50, FILL)
    turn = [round(d.track[f].get("angle", 0.0), 3) for f in range(rec.frames)]

    def state_key(f: int) -> str:
        return f"{turn[f]}/{round(cover_offset(f), 4)}"

    ids = [e.id for e in cells]
    return Built(
        camera=cam,
        entity_objects={k: parts[k] for k in ids},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        state_key=state_key,
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EV,
            "scale_dm_per_px": S,
            "camera_elevation": 57,
            "guard_slide_frames": list(SLIDE_FRAMES),
        },
    )
