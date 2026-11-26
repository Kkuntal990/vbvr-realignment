"""G-11 training design (new, no bench samples): a gift box on a dispatch-room conveyor crossing.

Task: one object leaves the frame in the stated direction (up / down / left / right) and
returns along the same path to the centre (``adapters/g11.py``). The source moves it at a
constant 19-22.5 canvas px per frame straight out, reverses it off-screen at frame 31 and
holds it at the centre from frame 62 to 79; 10 shape classes, any colour.

Concept choice (plan 6.3: three candidates, physical plausibility first).

1. **Museum cart behind a partition** (the S18 seed). A padded artefact cart in a museum
   storage aisle rolls out of view and back. Rejected: the source exits in four directions,
   and a castor cart needs a pusher (no people) or a motor and cannot move sideways without
   turning; a partition inside the frame would hide the object before the source's object
   reaches the frame edge, so the hidden frames could not match the record.
2. **Camera drone carrying a shaped sign** in a test hall. A multirotor translates in any
   direction without turning and hovers at the centre. Rejected: the object identity (shape
   and colour) would have to ride on a payload the drone dwarfs, and a 0.4 m/s instant
   start and stop at the source's hold is a hard brake for a hovering drone.
3. **Gift box on a roller-conveyor crossing in an online shop's dispatch room** (chosen).
   A four-way crossing (powered rollers on four arms, a right-angle transfer with pop-up
   belts in the middle) is how parcels are sent to one of four packing stations and called
   back: the box is supported by the rollers, moved by them at a constant belt speed
   (0.36 m/s at this scale, a normal conveyor speed), reversed off-screen and stopped at the
   transfer. Gift boxes come in every one of the ten outlines (round hat box, square,
   oblong, triangular, diamond, pentagonal, hexagonal, heptagonal, octagonal and star
   boxes) and in any wrapping colour, so shape and colour identity are the box's own:
   lid with overhang, satin ribbon crossed over the lid and a bow.

Sibling distinction (G-21: velvet theatre curtain dropping in front of glazed ceramics on a
stage; G-36: a black flag on a motorised slider wiping across candles in a product-photo
studio): different object class (paper gift box vs ceramics / wax), mechanism (conveyor vs
curtain / slider), setting (dispatch room seen from the ceiling vs theatre / studio table)
and task geometry (one object leaving the frame, no occluder). Separation rule: checked
against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``); the nearest are G-135 and
G-160 (brown parcel cartons on a warehouse floor), O-22 (gantry pick-up) and O-27 (air-hockey
puck). None uses a roller-conveyor crossing, a dispatch room or shaped gift boxes.

Scene: the crossing (zinc-plated rollers on 40 mm pitch, steel side channels, legs, corner
posts with a photo-eye pair, pop-up belts in the transfer) on a concrete floor; four packing
benches in the quadrants between the arms with purposeful props (ribbon spools and
scissors, a kraft-paper roll stand and flat cartons, a tape gun and tissue paper, a label
printer and order clipboard), all neutral colours. One ceiling softbox centred over the
crossing, art-studio HDRI at low strength, matte paper paints, Standard view at
``EXPOSURE_EV`` (port lessons: AgX and side lights split one paint into two).

Geometry and camera (``ELEVATION`` 78 deg, 85 mm, from in front): a ceiling view. At 45-60
deg the far arm compresses the source's uniform speed so much that a box following the
record would visibly speed up by 1.5x on the "up" exit; at 78 deg the box stays within 12 %
of a constant world speed on the up / down arms and exactly constant on left / right, while
box sides, bench props and the conveyor's depth still read in 3-D. The record's canvas
position is mapped to the lid-top centre by casting the camera ray through that canvas
pixel onto the lid plane (:func:`lid_point`), so the projected box follows the source track
on every frame and the anchor is that same mapping (independent of the animation). The lid
outline is the record's shape scaled by ``S`` = metres per canvas px on the lid plane at the
centre (box 9-21 cm across, 31 cm for the largest oblong).

Deviations from the source (each forced by physics): the source starts at full speed on
frame 1 and stops dead on frame 62; the box eases in over ``EASE`` frames and out over the
last ``EASE`` frames before 62 (cubic, matching position and speed at the join; at most
a lag of under 15 canvas px on frames 1-4 and 58-61, none on a key frame).
The box is a rigid 3-D object, so near the bottom edge it is slightly larger and near the
top slightly smaller than the flat source shape, and its base and lid project up to ~20
canvas px apart at the frame edge; it may therefore cross the frame edge up to one frame
before or after the flat shape. The build refuses a clip (raises) when, on any frame that
is more than one frame of motion from a crossing and that the record marks fully inside or
fully off-canvas, the projected box is not (0 of 10,000 clips refused, checked on the cluster).
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/g11.py`` by path (the ``adapters`` package imports pyarrow, which Blender's
    Python does not have)."""
    name = "think_gen.blender_train.adapters.g11"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "g11.py"
    spec = importlib.util.spec_from_file_location("think_gen_blender_train_g11_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rec_g11 = _load_adapter()
FAMILY = "G-11"
VERSION = "g11-v1"

RES = 1024  # projection maths runs at the source canvas resolution
SENSOR = 36.0
ELEVATION, LENS = 78.0, 85.0
FRAME_W = 1.15  # metres spanned by the canvas width on the conveyor plane at the centre
EXPOSURE_EV = -1.0
HDRI_STRENGTH = 0.15
SOFTBOX_W, SOFTBOX_H, SOFTBOX_SIZE = 90.0, 2.1, 1.3
PAINT_SPECULAR = 0.15
EASE = 5
BOX_H = 0.42  # box height, of its size
LID_SKIRT = 0.28  # lid skirt depth, of the box height
BODY_INSET = 0.955  # body outline, of the lid outline
RIBBON_W = 0.11  # of the size
CW = 0.40  # clear width between the side channels
ROLLER_R, ROLLER_PITCH = 0.015, 0.04
ARM_L = 1.35
FLOOR_Z = -0.78
BENCH_Z = 0.07  # packing bench top above the roller tops
RIBBON_RGB = (238, 230, 212)
PROMPT_RULES = [
    ("There is an object in the center.",
     "There is a gift box in the center of a roller-conveyor crossing."),
    ("Move the object", "Move the box"),
]  # fmt: skip


# ----------------------------------------------------------------------------- camera
def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _norm(a):
    n = math.sqrt(sum(v * v for v in a))
    return [v / n for v in a]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def camera_spec(distance: float | None = None) -> tuple[list, list, float]:
    """(location, target, lens): camera in front of the crossing at ``ELEVATION``."""
    d = distance if distance is not None else FRAME_W * LENS / SENSOR
    el = math.radians(ELEVATION)
    return [0.0, -d * math.cos(el), d * math.sin(el)], [0.0, 0.0, 0.0], LENS


def basis(cam: tuple) -> tuple[list, list, list]:
    """Camera axes (x right, y up, z back) as Blender's track quaternion (-Z, up Y) builds."""
    loc, target, _ = cam
    z = [-v for v in _norm(_sub(target, loc))]
    up = [0.0, 0.0, 1.0]
    y = _norm([u - _dot(up, z) * zz for u, zz in zip(up, z)])
    x = _cross(y, z)
    return x, y, z


def project(p, cam: tuple) -> tuple[float, float]:
    """World point -> pixel at ``RES`` (x right, y down)."""
    loc, _, lens = cam
    x, y, z = basis(cam)
    v = _sub(p, loc)
    qx, qy, qz = _dot(v, x), _dot(v, y), _dot(v, z)
    k = lens / SENSOR * RES
    return RES / 2 + k * qx / -qz, RES / 2 - k * qy / -qz


def unproject(u: float, v: float, z0: float, cam: tuple) -> list[float]:
    """The point on the plane ``z = z0`` that projects to pixel ``(u, v)`` at ``RES``."""
    loc, _, lens = cam
    x, y, z = basis(cam)
    k = lens / SENSOR * RES
    a, b = (u - RES / 2) / k, -(v - RES / 2) / k
    d = [a * xx + b * yy - zz for xx, yy, zz in zip(x, y, z)]
    t = (z0 - loc[2]) / d[2]
    return [loc[i] + t * d[i] for i in range(3)]


def plane_scale(z0: float, cam: tuple) -> float:
    """Metres per canvas px on the plane ``z = z0`` at the canvas centre (horizontal)."""
    a = unproject(RES / 2 - 50, RES / 2, z0, cam)
    b = unproject(RES / 2 + 50, RES / 2, z0, cam)
    return math.dist(a, b) / 100


def box_dims(size: float, cam: tuple) -> tuple[float, float]:
    """(S, H): metres per canvas px on the lid plane, and the box height (lid top)."""
    h = 0.0
    s = plane_scale(0.0, cam)
    for _ in range(4):
        h = BOX_H * size * s
        s = plane_scale(h, cam)
    return s, h


def lid_point(x: float, y: float, h: float, cam: tuple) -> list[float]:
    """World lid-top centre for the record's canvas position ``(x, y)``."""
    return unproject(x, y, h, cam)


def eased_track(rec: TaskRecord) -> list[tuple[float, float]]:
    """Canvas positions the box follows: the record, eased in at the start and out at 62.

    Cubic Hermite joins: from rest at the centre to the record's position and speed at frame
    ``EASE``, and from the record's position and speed at ``BACK - EASE`` to rest at the
    centre on ``BACK``.
    """
    e = rec.entity("object")
    pts = [(s["x"], s["y"]) for s in e.track]
    back = rec_g11.BACK
    cx, cy = pts[0]
    for f0, f1, start in ((0, EASE, True), (back - EASE, back, False)):
        p0, p1 = pts[f0], pts[f1]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        n = f1 - f0
        for f in range(f0 + 1, f1):
            u = (f - f0) / n
            # start: velocity 0 at u=0, (dx,dy)/n per frame at u=1; end: mirror
            w = -(u**3) + 2 * u * u if start else u + u * u - u**3
            pts[f] = (p0[0] + dx * w, p0[1] + dy * w)
    pts[0] = (cx, cy)
    return pts


def box_corners(outline: list[tuple[float, float]], h: float) -> list[tuple[float, float, float]]:
    """Silhouette points of the box at its root (lid outline at the base and the top)."""
    return [(x, y, z) for x, y in outline for z in (0.0, h)]


def frame_state(points: list, cam: tuple) -> str:
    """in / partial / off of a set of world points' projected bbox against the frame."""
    uv = [project(p, cam) for p in points]
    us, vs = [p[0] for p in uv], [p[1] for p in uv]
    if max(us) <= 0 or min(us) >= RES or max(vs) <= 0 or min(vs) >= RES:
        return "off"
    if min(us) >= 0 and max(us) <= RES and min(vs) >= 0 and max(vs) <= RES:
        return "in"
    return "partial"


def check_visibility(rec: TaskRecord, outline: list, h: float, cam: tuple) -> list[str]:
    """Frames whose natural in/off state differs from the record's, one frame of motion apart.

    The record's state is taken as ambiguous when moving the shape by one frame of motion
    (``speed``) changes it: the box's base and lid project up to ~20 canvas px apart at the
    frame edge (perspective), so the box may lag or lead the flat source shape across the
    edge by under one frame. Every other frame must agree (fully inside / fully off).
    """
    vis = rec_g11.visibility(rec, margin=rec_g11.speed(rec.entity("object").attrs["size"]))
    bad = []
    for f, s in enumerate(rec.entity("object").track):
        if vis[f] not in ("in", "off"):
            continue
        c = lid_point(s["x"], s["y"], h, cam)
        pts = [(c[0] + x, c[1] + y, z) for x, y, z in box_corners(outline, h)]
        got = frame_state(pts, cam)
        if got != vis[f]:
            bad.append(f"frame {f}: box {got}, record {vis[f]}")
    return bad


def world_outline(kind: str, size: float, s: float) -> list[tuple[float, float]]:
    """Lid outline in metres (x right, y away from the camera), counter-clockwise."""
    pts = rec_g11.shape_points(kind, size)
    if pts is None:
        r = size / 2
        pts = [
            (r * math.cos(t), r * math.sin(t)) for t in (2 * math.pi * k / 96 for k in range(96))
        ]
    out = [(x * s, -y * s) for x, y in pts]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(out, out[1:] + out[:1]))
    return out if area > 0 else out[::-1]


def ray_extent(outline: list[tuple[float, float]], dx: float, dy: float, off: float) -> float:
    """Distance from the centre line offset by ``off`` to the outline along (dx, dy)."""
    px, py = -dy * off, dx * off
    best = None
    n = len(outline)
    for i in range(n):
        ax, ay = outline[i]
        bx, by = outline[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = ((ax - px) * ey - (ay - py) * ex) / den
        u = ((ax - px) * dy - (ay - py) * dx) / den
        if t > 0 and 0 <= u <= 1:
            best = t if best is None else min(best, t)
    return best or 0.0


# ------------------------------------------------------------------------------- Blender
def _paint(name: str, rgb, rough: float = 0.62):
    import render_designs as b

    m = b.mat(name, tuple(int(v) for v in rgb), rough)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = PAINT_SPECULAR
    return m


def _prism(name: str, outline, z0: float, z1: float, material, parent=None, bevel: float = 0.0):
    """A closed prism over a star-shaped outline (fan caps from the centroid)."""
    import bmesh
    import render_designs as b

    n = len(outline)
    cx = sum(p[0] for p in outline) / n
    cy = sum(p[1] for p in outline) / n
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    verts += [(cx, cy, z0), (cx, cy, z1)]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [(2 * n, (i + 1) % n, i) for i in range(n)]
    faces += [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    ob = b.mesh(name, verts, faces, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    if bevel:
        mod = ob.modifiers.new("Folded edges", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return ob


def _gift_box(kind: str, size: float, s: float, h: float, rgb) -> tuple:
    """A lidded gift box at the origin. Returns (root, all parts, paper parts, outline)."""
    import render_designs as b

    root = b.root("Gift box")
    outline = world_outline(kind, size, s)
    paper = _paint(f"Gift wrap paper {tuple(rgb)}", rgb, 0.68)
    satin = b.mat("Cream satin ribbon", RIBBON_RGB, 0.32)
    skirt = LID_SKIRT * h
    body = _prism("Gift box body", [(x * BODY_INSET, y * BODY_INSET) for x, y in outline], 0.0,
                  h - 0.4 * skirt, paper, root, bevel=0.0012)  # fmt: skip
    lid = _prism("Gift box lid", outline, h - skirt, h, paper, root, bevel=0.0015)
    parts = [body, lid]
    w = RIBBON_W * size * s
    t = 0.0016
    for dx, dy in ((1, 0), (0, 1)):
        reach = []
        for sign in (1, -1):
            reach.append(
                min(ray_extent(outline, sign * dx, sign * dy, o) for o in (-w / 2, 0, w / 2))
            )
        a, c = reach[1], reach[0]
        mid = (c - a) / 2
        length = a + c
        if dx:
            loc, dims = (mid, 0.0, h + t / 2), (length, w, t)
        else:
            loc, dims = (0.0, mid, h + t / 2), (w, length, t)
        parts.append(b.box("Satin ribbon band", loc, dims, satin, root, bevel=0))
        for sign, r in ((1, c), (-1, a)):  # ribbon down the lid skirt at both ends
            ex, ey = sign * dx * (r + t / 2), sign * dy * (r + t / 2)
            sd = (t, w, skirt) if dx else (w, t, skirt)
            parts.append(b.box("Satin ribbon drop", (ex, ey, h - skirt / 2), sd, satin, root,
                               bevel=0))  # fmt: skip
    # Bow: two flattened loops along x, a knot and two tails.
    loop_r = 0.16 * size * s
    for sign in (1, -1):
        lp = b.torus("Ribbon bow loop", (sign * loop_r * 0.95, 0.0, h + loop_r * 0.35), loop_r,
                     w * 0.22, satin, root)  # fmt: skip
        lp.scale = (1.0, 0.42, 0.55)
        lp.rotation_euler = (0.0, math.radians(-sign * 18), 0.0)
        parts.append(lp)
        tail = b.box("Ribbon bow tail", (sign * loop_r * 0.5, -loop_r * 0.75, h + t * 2),
                     (w * 0.8, loop_r * 1.3, t), satin, root, bevel=0)  # fmt: skip
        tail.rotation_euler.z = math.radians(sign * 25)
        parts.append(tail)
    parts.append(b.sphere("Ribbon bow knot", (0.0, 0.0, h + w * 0.35), w * 0.55, satin, root,
                          scale=(1.0, 0.8, 0.6)))  # fmt: skip
    return root, parts, [body, lid], outline


def _conveyor(m: dict) -> None:
    """Four-way roller crossing: rollers, transfer belts, side channels, legs, corner posts."""
    import render_designs as b

    zinc = b.mat("Zinc-plated roller", (176, 180, 184), 0.32, 0.85)
    axle = b.mat("Roller axle steel", (110, 114, 118), 0.4, 0.8)
    chan = b.mat("Conveyor frame grey", (96, 104, 112), 0.45, 0.55)
    belt = b.mat("Transfer belt rubber", (40, 42, 44), 0.75)
    half = CW / 2
    zr = -ROLLER_R  # roller axis: roller tops at z = 0
    # Arm rollers.
    n = int((ARM_L - half) / ROLLER_PITCH)
    for i in range(n):
        o = half + ROLLER_PITCH * (i + 0.5)
        for sgn in (1, -1):
            b.cyl("Conveyor roller", (sgn * o, 0.0, zr), ROLLER_R, CW - 0.008, zinc, axis="Y")
            b.cyl("Conveyor roller", (0.0, sgn * o, zr), ROLLER_R, CW - 0.008, zinc, axis="X")
    # Transfer: rollers across (x travel) with pop-up belts in the gaps (y travel).
    k = int(CW / ROLLER_PITCH)
    for i in range(k):
        x = -half + ROLLER_PITCH * (i + 0.5)
        b.cyl("Transfer roller", (x, 0.0, zr), ROLLER_R, CW - 0.008, zinc, axis="Y")
    for i in range(1, k, 2):
        x = -half + ROLLER_PITCH * i
        b.box("Transfer pop-up belt", (x, 0.0, -0.004), (0.012, CW - 0.02, 0.008), belt, bevel=0)
    # Side channels along every arm (both sides) and the end axle studs.
    for sgn in (1, -1):
        for side in (1, -1):
            cx = sgn * (half + ARM_L) / 2
            b.box("Side channel", (cx, side * (half + 0.018), -0.022), (ARM_L - half, 0.036, 0.06),
                  chan, bevel=0.003)  # fmt: skip
            b.box("Side channel", (side * (half + 0.018), cx, -0.022), (0.036, ARM_L - half, 0.06),
                  chan, bevel=0.003)  # fmt: skip
            for i in range(0, n, 3):
                o = sgn * (half + ROLLER_PITCH * (i + 0.5))
                b.cyl("Axle nut", (o, side * (half + 0.037), zr), 0.006, 0.004, axle, axis="Y")
                b.cyl("Axle nut", (side * (half + 0.037), o, zr), 0.006, 0.004, axle, axis="X")
    # Corner posts with a photo-eye pair across the transfer.
    for sx in (1, -1):
        for sy in (1, -1):
            b.box("Transfer corner post", (sx * (half + 0.018), sy * (half + 0.018), -0.02),
                  (0.04, 0.04, 0.07), chan, bevel=0.004)  # fmt: skip
    eye = b.mat("Photo-eye housing", (196, 160, 40), 0.5)
    lens_m = b.mat("Photo-eye lens", (30, 34, 40), 0.1)
    b.box("Photo-eye sensor", (-(half + 0.02), half + 0.02, 0.035), (0.028, 0.03, 0.04), eye,
          bevel=0.003)  # fmt: skip
    b.cyl("Photo-eye lens", (-(half + 0.004), half + 0.02, 0.04), 0.006, 0.004, lens_m, axis="X")
    b.box("Photo-eye reflector", (half + 0.02, half + 0.02, 0.035), (0.01, 0.03, 0.04),
          b.mat("Reflector red", (150, 40, 36), 0.3), bevel=0.002)  # fmt: skip
    # Legs and floor.
    for sgn in (1, -1):
        for d in (0.6, 1.2):
            for side in (1, -1):
                b.box("Conveyor leg", (sgn * d, side * (half + 0.018), (FLOOR_Z - 0.05) / 2),
                      (0.035, 0.035, -FLOOR_Z - 0.05), chan, bevel=0.002)  # fmt: skip
                b.box("Conveyor leg", (side * (half + 0.018), sgn * d, (FLOOR_Z - 0.05) / 2),
                      (0.035, 0.035, -FLOOR_Z - 0.05), chan, bevel=0.002)  # fmt: skip
    concrete = b.pbr("Concrete034", (150, 150, 143), 1.2)
    b.box("Dispatch room floor", (0, 0, FLOOR_Z - 0.01), (8, 8, 0.02), concrete, bevel=0)
    yellow = b.mat("Floor safety line", (206, 172, 52), 0.6)
    for sx in (1, -1):
        b.box("Floor safety line", (sx * (half + 0.11), 0, FLOOR_Z + 0.001), (0.05, 6, 0.002),
              yellow, bevel=0)  # fmt: skip


def _bench(name: str, cx: float, cy: float, w: float, d: float, m: dict) -> float:
    """A packing bench top (z of its surface) on steel legs."""
    import render_designs as b

    top = b.pbr("Wood051", (176, 140, 98), 1.0)
    steel = b.mat("Bench frame grey", (120, 124, 128), 0.45, 0.6)
    z = BENCH_Z
    b.box(f"{name} top", (cx, cy, z - 0.015), (w, d, 0.03), top, bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(f"{name} leg", (cx + sx * (w / 2 - 0.04), cy + sy * (d / 2 - 0.04),
                                  (z - 0.03 + FLOOR_Z) / 2), (0.035, 0.035, z - 0.03 - FLOOR_Z),
                  steel, bevel=0.002)  # fmt: skip
    return z


def _props(m: dict, rng) -> list[str]:
    """Packing-bench props in the four quadrants, outside the arms and the box's path."""
    import render_designs as b
    import v2_assets as a

    half = CW / 2 + 0.05
    w, d = 0.9, 0.9
    names = []
    for qx in (1, -1):
        for qy in (1, -1):
            _bench(f"Packing bench {qx}{qy}", qx * (half + w / 2), qy * (half + d / 2), w, d, m)
    z = BENCH_Z
    # Upper right: ribbon spools and scissors.
    for i, col in enumerate(((150, 150, 154), (226, 220, 204), (52, 52, 56))):
        x, y = half + 0.08 + 0.075 * i, half + 0.1 + 0.02 * (i % 2)
        sp = b.root("Ribbon spool", (x, y, z))
        b.cyl("Spool flange", (0, 0, 0.002), 0.032, 0.004, m["white"], sp)
        b.cyl("Spool ribbon", (0, 0, 0.014), 0.026, 0.02, b.mat(f"Spool ribbon {i}", col, 0.35), sp)
        b.cyl("Spool flange", (0, 0, 0.026), 0.032, 0.004, m["white"], sp)
        b.cyl("Spool core", (0, 0, 0.014), 0.008, 0.03, m["kraft"], sp)
    sc = b.root("Packing scissors", (half + 0.15, half + 0.24, z))
    sc.rotation_euler.z = math.radians(30 + rng.uniform(-8, 8))
    for sgn in (1, -1):
        bl = b.box("Scissor blade", (0.05, sgn * 0.004, 0.003), (0.1, 0.008, 0.002), m["steel"], sc,
                   bevel=0.001)  # fmt: skip
        bl.rotation_euler.z = math.radians(sgn * 6)
        b.torus("Scissor handle", (-0.025, sgn * 0.018, 0.004), 0.014, 0.004, m["black"], sc)
    names += ["ribbon_spools", "scissors"]
    # Upper left: kraft paper roll on a stand, flat cartons.
    kx, ky = -(half + 0.2), half + 0.12
    b.cyl("Kraft paper roll", (kx, ky, z + 0.06), 0.045, 0.42, m["kraft"], axis="X")
    for sgn in (1, -1):
        b.box("Roll stand cheek", (kx + sgn * 0.23, ky, z + 0.04), (0.012, 0.09, 0.08), m["steel"],
              bevel=0.002)  # fmt: skip
    b.box(
        "Roll cutter bar", (kx, ky - 0.06, z + 0.03), (0.44, 0.012, 0.01), m["steel"], bevel=0.001
    )
    b.box("Torn kraft sheet", (kx, ky - 0.11, z + 0.002), (0.4, 0.1, 0.002), m["kraft"], bevel=0)
    flat = a.surface("Flat carton board", (176, 140, 96), 0.85, 120, 0.05)
    for i in range(4):
        cb = b.box("Flat carton", (-(half + 0.17), half + 0.3, z + 0.003 + 0.005 * i),
                   (0.26, 0.2, 0.004), flat, bevel=0.001)  # fmt: skip
        cb.rotation_euler.z = math.radians(3 * i - 4)
    names += ["kraft_paper_roll", "flat_cartons"]
    # Lower left: tape gun and tissue paper.
    tg = b.root("Tape gun", (-(half + 0.14), -(half + 0.12), z))
    tg.rotation_euler.z = math.radians(-20 + rng.uniform(-6, 6))
    b.cyl("Tape roll", (0, 0, 0.03), 0.04, 0.05, b.mat("Clear tape", (196, 168, 120), 0.25), tg,
          axis="Y")  # fmt: skip
    b.cyl("Tape core", (0, 0, 0.03), 0.019, 0.052, m["kraft"], tg, axis="Y")
    b.box("Tape gun frame", (0.04, 0, 0.02), (0.1, 0.012, 0.03), m["black"], tg, bevel=0.003)
    b.box("Tape gun handle", (0.06, 0, -0.0), (0.03, 0.02, 0.06), m["black"], tg, bevel=0.006)
    b.box("Tape gun blade", (0.085, 0, 0.045), (0.01, 0.05, 0.004), m["steel"], tg, bevel=0)
    tissue = b.mat("White tissue paper", (240, 240, 236), 0.9)
    for i in range(5):
        ts = b.box("Tissue sheet", (-(half + 0.3), -(half + 0.25), z + 0.002 + 0.002 * i),
                   (0.3, 0.22, 0.0015), tissue, bevel=0)  # fmt: skip
        ts.rotation_euler.z = math.radians(rng.uniform(-6, 6))
    names += ["tape_gun", "tissue_paper"]
    # Lower right: label printer, label roll and a clipboard with order sheets.
    lp = b.root("Label printer", (half + 0.14, -(half + 0.14), z))
    body = b.mat("Printer body", (210, 212, 214), 0.45)
    b.box("Printer body", (0, 0, 0.04), (0.11, 0.16, 0.08), body, lp, bevel=0.012)
    b.box("Printer lid seam", (0, 0.02, 0.0805), (0.1, 0.002, 0.001), m["black"], lp, bevel=0)
    b.box("Printed label", (0, -0.09, 0.03), (0.07, 0.03, 0.001), m["white"], lp, bevel=0)
    b.cyl("Printer button", (0.03, 0.05, 0.081), 0.006, 0.003, m["black"], lp)
    b.cyl("Spare label roll", (half + 0.32, -(half + 0.12), z + 0.02), 0.04, 0.04, m["white"])
    b.cyl("Label roll core", (half + 0.32, -(half + 0.12), z + 0.021), 0.013, 0.041, m["kraft"])
    cb = b.root("Order clipboard", (half + 0.26, -(half + 0.32), z))
    cb.rotation_euler.z = math.radians(8 + rng.uniform(-5, 5))
    b.box("Clipboard", (0, 0, 0.003), (0.23, 0.32, 0.005), m["kraft"], cb, bevel=0.003)
    b.box("Order sheet", (0, -0.01, 0.006), (0.21, 0.28, 0.001), m["white"], cb, bevel=0)
    b.box("Clipboard clip", (0, 0.15, 0.01), (0.09, 0.03, 0.012), m["steel"], cb, bevel=0.002)
    for k in range(6):
        b.box("Order line", (-0.02, 0.08 - 0.035 * k, 0.0065), (0.14 - 0.03 * (k % 2), 0.004,
              0.0003), m["black"], cb, bevel=0)  # fmt: skip
    names += ["label_printer", "order_clipboard"]
    return names


def build(rec: TaskRecord, ctx):  # noqa: C901 - one scene, built in order
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import stage as st

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g11")
    m = st.mats()
    e = rec.entity("object")
    kind, size = e.attrs["shape"], e.attrs["size"]
    cam = camera_spec()
    s, h = box_dims(size, cam)

    _conveyor(m)
    prop_names = _props(m, rng)
    root, parts, paper, outline = _gift_box(kind, size, s, h, e.color)

    bad = check_visibility(rec, outline, h, cam)
    if bad:
        raise RuntimeError(f"box visibility differs from the record: {bad[:6]} ({len(bad)} in all)")

    track = eased_track(rec)
    for f, (x, y) in enumerate(track):
        c = lid_point(x, y, h, cam)
        root.location = (c[0], c[1], 0.0)
        root.keyframe_insert("location", frame=f + 1)
    for fc in root.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"

    # Light: dim studio HDRI, one ceiling softbox centred over the crossing.
    world = bpy.data.worlds.new("Dispatch room ambient")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = HDRI_STRENGTH * (1 + rng.uniform(-0.1, 0.1))
    hdri = Path(ctx.assets) / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    light = bpy.data.lights.new("Ceiling softbox", "AREA")
    light.shape, light.size = "SQUARE", SOFTBOX_SIZE
    light.energy = SOFTBOX_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.98, 0.95)
    lob = bpy.data.objects.new("Ceiling softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = (0.0, 0.0, SOFTBOX_H)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    loc, target, lens = cam
    cam_ob = b.camera(tuple(loc), tuple(target), lens)
    cam_ob.data.type = "PERSP"
    cam_ob.data.lens = lens
    cam_ob.data.sensor_width = SENSOR
    cam_ob.data.sensor_fit = "HORIZONTAL"
    cam_ob.data.clip_start, cam_ob.data.clip_end = 0.05, 50.0
    bpy.context.view_layer.update()

    obj = rec.entity("object")

    def anchor(f: int) -> tuple[float, float, float]:
        st_ = obj.track[f]
        return tuple(lid_point(st_["x"], st_["y"], h, cam))

    def key(f: int) -> str:
        if f == 0 or f >= rec_g11.BACK:
            return "centre"
        x, y = track[f]
        return f"{x:.2f},{y:.2f}"

    return Built(
        camera=cam_ob,
        entity_objects={"object": [root]},
        anchors={"object": anchor},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"object": paper},
        audit={
            "identity_entities": ["object"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_spec": {
                "location": loc,
                "target": target,
                "lens": lens,
                "elevation": ELEVATION,
            },  # fmt: skip
            "lid_scale_m_per_px": round(s, 6),
            "box_height_m": round(h, 4),
            "shape": kind,
            "props": prop_names,
        },
        state_key=key,
    )
