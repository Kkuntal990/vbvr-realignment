"""G-19 training design: a chocolatier's packing robot sorts chocolates by size (new design).

Task (``adapters/g19.py``): 2-4 objects of one shape class and different sizes are moved into
a row (left to right) or a column (top to bottom) ordered by size. Seed concept: a
confectioner's counter (plan Appendix B, setting S09).

Concepts considered (owner rule: reject any object that cannot physically do the motion).
The source slides every object at once on a straight line; in 5,323 of 10,000 clips two
objects overlap part-way, which solid objects on one surface cannot do. So the question
for every concept is what supports, moves and stops several solid objects without letting
them pass through each other.

1. **Chocolatier's marble slab with a SCARA pick-and-place arm (chosen).** Moulded
   chocolates of one mould shape in graduated sizes (3-17 cm), each with a coloured
   cocoa-butter top, a dark-chocolate bevel and foot, and on the larger ones a gold-leaf
   flake. A compact SCARA robot behind the slab lifts one chocolate at a time with a soft
   vacuum cup (the standard way chocolates are handled on packing lines), carries it above
   the others on the source's straight route and sets it down at the source's target.
   Chocolates are rigid and light, rest on the slab, are held by suction and stop where
   they are put down. Cost: the moves are sequential, not simultaneous (the G-3 port made
   the same change for the same reason); start state, routes and end state are the source's.
2. Iced sugar cookies cut with a nested cutter set on a bakery tray: graduated sizes are
   natural, but the cookies need the same mover, and iced shortbread / iced biscuits on a
   bakery counter are the Out-of-Domain O-58/O-59/O-60 and G-248 kits (separation rule).
3. A Montessori seriation set (graduated painted wooden insets) on a classroom mat: the
   task is literally seriation, but the only credible mover is a child's hand (no people
   or hands), and wooden toy silhouettes are the Out-of-Domain O-5 kit.

Separation rule, checked against the Out-of-Domain cards in ``vendor_eval_r2/cards.json``:
G-161 (cake tins on a bakery bench), G-174 (ceramic prep bowls on a kitchen counter with a
gantry), G-193 (piped confectionery medallions, bakery bench), O-46 (shaped cakes on a
maple bench), O-58/O-59/O-60 (iced shortbread, bakery kitchen), G-248 (iced biscuits),
O-65 (plush animal sizing), O-9 (cookie photographs). None uses a marble tempering slab,
moulded chocolates or a SCARA arm. Sibling distinction from the In-Domain size sort G-3
(enamel tins, maple bakery counter, overhead gantry): different object class, surface,
setting and mechanism.

Construction:

* **Camera: orthographic at 60 deg elevation**, from the front. Orthographic because the
  task is a size comparison: under perspective a chocolate further back looks smaller,
  which would confound "largest to smallest". "Top to bottom" in the prompt is image top
  to bottom, which here is the back of the slab to the front.
* **Framing solver** (:func:`framing`): the frame must contain every chocolate at its
  start, target and any parking spot, and the smallest chocolate must span at least
  ``MIN_SPAN_PX`` px at 512^2 (verifier floor 24). Among three nested boxes - (1) slab,
  props and the robot base, (2) the slab, (3) the chocolates only - the largest that keeps
  that floor is used. ``E / min size <= 17.5`` over all 10,000 clips guarantees box 3 does.
* **Motion** from :func:`adapters.g19.timeline`: the plan (:func:`adapters.g19.plan`) moves
  one chocolate at a time in the order with the least empty travel that never sets a
  chocolate down on another; when every order would, one (or two) is parked on the nearest
  free spot first. Each move is a lift-travel-lower arch of the vacuum cup; the carried
  chocolate's bottom clears every chocolate it passes over (checked per frame). The arm's
  joint angles come from closed-form SCARA inverse kinematics on the cup position.
* **Coverage** (offline, all 10,000 clips): plan and timeline succeed on 10,000; 523 clips
  park one chocolate first (one clip parks two); the shortest arch is 3 frames (1 clip),
  usually 5-8. The design refuses no clip. Framing on the 200 staged clips: slab, props
  and arm base 87, slab 62, chocolates only 51 (smallest chocolate 27-56 px).
* **Key frames** are the first and last frame (the record has no events): the arm rests
  behind the slab there, so it hides nothing; mid-clip states differ from the record's
  simultaneous slide by design. Anchors are the record's own start / end positions.
* **Colour**: the record's colour names select the generator's RGB, painted on the
  cocoa-butter top at ``PAINT_GAIN`` albedo (Standard view, ``EXPOSURE_EV``; G-5 / O-12
  lessons: AgX and bright paints merged colours). One softbox centred over the slab,
  straight down. The top is the declared colour-carrying part.
* **The coloured top has no specular layer** (``PAINT_SPEC = 0``: a satin, velvet-sprayed
  cocoa-butter finish; the dark-chocolate shell keeps its gloss). In g19-v2 (specular 0.2)
  the flat top mirrored the area lights (overhead softbox, studio window and fill), which
  sit at finite distance, so the white a top picked up depended on WHERE it stood: 26-67
  sRGB levels in the zero channels over the slab, rising to the front and right. A paint
  with a zero channel (12 of the 16) then changed hue with position, and 14 of the 200
  pilot clips (bulk3) failed the same-paint check (gaps to 0.108), one more with maroon
  pulled to within 18.7 RGB of brown. Size was not the cause: one position-only field
  explains 90 % of the white over 70k top pixels (g19-probe4, 16 clips); per-top sd
  11.3 -> 2.5 levels after it. A diffuse-only top keeps the albedo's chromaticity under
  any white light: same 16 clips, same-paint gap 0.151 max -> 0.020 max (g19-probe5),
  the residual being one 8-bit level in maroon's zero channels on a small top's rim.
* Props, all outside the chocolates' area (canvas square), low and neutral: offset spatula
  and thermometer on the slab's margin; polycarbonate bonbon mould, tempering bowl, empty
  praline box and a dish of cocoa beans on the steel bench.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import bpy
import render_designs as b
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs.g22 import loft
from think_gen.blender_train.record import TaskRecord


def _adapter(name: str):
    """``adapters/<name>.py`` loaded by path (see ``designs/g22._adapter``)."""
    path = Path(__file__).parents[2] / "adapters" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"blender_train_{name}_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = _adapter("g19")
FAMILY = "G-19"
VERSION = "g19-v3"
EL = math.radians(60.0)
MIN_SPAN_PX = 27.0
MARGIN = 0.04  # of the frame, each side, around the content box
EXPOSURE_EV = -1.0
PAINT_GAIN = 0.88
PAINT_SPEC = 0.0  # no specular on the coloured top (module docstring, "no specular layer")
SLAB = 6.8  # half-size of the marble slab (canvas is +-6)
SLAB_T = 0.35
CUP_H = 0.35
SHAFT = 6.4


# --------------------------------------------------------------------------- materials
def matte(name: str, rgb, rough: float, spec: float, metal: float = 0.0, noise: float = 0.0):
    """A Principled material with an explicit specular level."""
    m = b.mat(name, tuple(int(v) for v in rgb), rough, metal, noise=noise)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = spec
    return m


def paint(rgb: tuple[int, int, int]):
    """Satin coloured cocoa butter for one colour (unique name per colour), diffuse only so
    its hue does not depend on where the chocolate stands under the lights."""
    c = tuple(round(v * PAINT_GAIN) for v in rgb)
    return matte(f"Coloured cocoa butter {tuple(rgb)}", c, 0.42, PAINT_SPEC)


# --------------------------------------------------------------------------- chocolates
def local_outline(e) -> list[tuple[float, float]]:
    """Drawn outline (outer edge, not the record's fill geometry) in world units around the
    object's own centre (y up)."""
    pts = A.outline(e.attrs["shape"], e.attrs["size"])
    if pts is None:
        r = e.attrs["size"] / 2 * A.WORLD
        return [(r * math.cos(2 * math.pi * k / 64), r * math.sin(2 * math.pi * k / 64))
                for k in range(64)]  # fmt: skip
    return [(px * A.WORLD, -py * A.WORLD) for px, py in pts]


def centroid(poly: list[tuple[float, float]]) -> tuple[float, float]:
    """Area centroid of a simple polygon."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return (cx / (3 * a), cy / (3 * a))


def scaled(poly: list, c: tuple, k: float) -> list:
    """``poly`` scaled by ``k`` about ``c`` (keeps vertex count: rings of one loft)."""
    return [(c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k) for x, y in poly]


def chocolate(e, choc_mat, top_mat, gold):
    """One moulded chocolate; returns (root, coloured top). Origin at its footprint centre."""
    root = b.root(f"Moulded chocolate {e.id}")
    poly = local_outline(e)
    if sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    s_u = e.attrs["size"] * A.WORLD
    t = A.thickness(e.attrs["size"])
    c = centroid(poly)
    bevel = min(0.06, 0.05 * s_u + 0.02)
    k_top = 1 - 2 * bevel / s_u
    rings = [
        (scaled(poly, c, 1 + 0.03 / s_u), 0.0),
        (scaled(poly, c, 1 + 0.03 / s_u), 0.03),
        (poly, 0.045),
        (poly, t - bevel),
        (scaled(poly, c, k_top), t),
    ]
    loft(f"Chocolate shell {e.id}", rings, choc_mat, root)
    k_cap = k_top - 0.02 / s_u
    top = loft(
        f"Cocoa-butter top {e.id}",
        [(scaled(poly, c, k_cap), t - 0.004), (scaled(poly, c, k_cap * 0.985), t + 0.012)],
        top_mat,
        root,
    )
    if s_u >= 1.0:  # a gold-leaf flake on the larger pieces
        fx, fy, r = c[0] + 0.12 * s_u, c[1] + 0.10 * s_u, 0.07 * s_u
        flake = [(fx + r * (0.8 + 0.3 * math.sin(3 * k)) * math.cos(k * math.pi / 3),
                  fy + r * (0.8 + 0.3 * math.cos(2 * k)) * math.sin(k * math.pi / 3))
                 for k in range(6)]  # fmt: skip
        loft(f"Gold leaf flake {e.id}", [(flake, t + 0.012), (flake, t + 0.017)], gold, root)
    return root, top


# --------------------------------------------------------------------------- SCARA arm
def capsule(name: str, length: float, width: float, z0: float, z1: float, mat, parent):
    """A rounded link along local +x from 0 to ``length``."""
    h = z1 - z0
    b.box(name, (length / 2, 0, (z0 + z1) / 2), (length, width, h), mat, parent, bevel=0.06)
    for x in (0.0, length):
        b.cyl(name + " end", (x, 0, (z0 + z1) / 2), width / 2, h, mat, parent, vertices=40)


def scara(m: dict):
    """The arm: returns (link-1 pivot, link-2 pivot, quill) empties to animate."""
    white, grey, steel, rubber, hose = m["white"], m["grey"], m["steel"], m["rubber"], m["hose"]
    bx, by = A.BASE_XY
    b.box("SCARA mounting plate", (bx, by, -0.12), (2.8, 2.8, 0.2), steel, bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("Mounting bolt", (bx + sx * 1.15, by + sy * 1.15, 0.0), 0.09, 0.08, steel)
    b.cyl("SCARA base column", (bx, by, 1.8), 1.0, 3.8, white, vertices=48)
    b.box("Base cable connector", (bx, by + 1.0, 0.6), (0.9, 0.4, 0.7), grey, bevel=0.04)
    cable = [(bx, by + 1.2, 0.5), (bx + 0.4, by + 2.4, 0.1), (bx + 1.5, by + 4.0, 0.06)]
    b.tube("Base cable", cable, 0.14, rubber)
    b.cyl("Joint 1 cap", (bx, by, 3.85), 1.15, 0.3, grey, vertices=48)
    j1 = b.root("SCARA joint 1", (bx, by, 0.0))
    capsule("SCARA link 1", A.L1, 1.6, 4.0, 4.75, white, j1)
    j2 = b.root("SCARA joint 2", (A.L1, 0.0, 0.0), j1)
    b.cyl("Joint 2 housing", (0, 0, 4.95), 0.82, 0.42, grey, j2, vertices=40)
    capsule("SCARA link 2", A.L2, 1.2, 5.1, 5.65, white, j2)
    b.box("Quill motor cover", (A.L2, 0, 6.05), (1.05, 1.05, 0.8), grey, j2, bevel=0.08)
    b.tube("Vacuum hose", [(A.L2 - 0.3, 0.45, 6.2), (A.L2 * 0.6, 0.75, 6.4),
                           (A.L2 * 0.2, 0.5, 5.8)], 0.07, hose, j2)  # fmt: skip
    quill = b.root("SCARA quill", (A.L2, 0.0, 0.0), j2)
    b.cyl("Ball-screw spline shaft", (0, 0, CUP_H + SHAFT / 2), 0.14, SHAFT, steel, quill)
    b.cyl("Vacuum cup stem", (0, 0, CUP_H - 0.06), 0.13, 0.14, steel, quill)
    for k, z in enumerate((0.2, 0.12)):
        b.torus("Vacuum cup bellows", (0, 0, z), 0.2 + 0.03 * k, 0.055, rubber, quill)
    b.lathe("Vacuum cup lip", [(0.0, 0.33), (0.05, 0.3), (0.09, 0.16), (0.09, 0.0)], rubber,
            quill)  # fmt: skip
    return j1, j2, quill


# --------------------------------------------------------------------------- props
def props(m: dict, rng) -> list[tuple[float, float, float, float]]:
    """Context props; returns their world boxes (x0, x1, y0, y1)."""
    steel, wood, glass = m["steel"], m["wood"], m["polycarb"]
    choc, kraft = m["chocolate"], m["kraft"]
    jx = rng.uniform(-0.3, 0.3)
    # Offset spatula and thermometer on the slab margin (outside the canvas square).
    b.box("Offset spatula blade", (-2.3 + jx, -6.42, 0.012), (3.4, 0.42, 0.02), steel, bevel=0.0)
    b.box("Offset spatula handle", (0.25 + jx, -6.42, 0.1), (1.7, 0.3, 0.2), wood, bevel=0.06)
    b.cyl("Glass chocolate thermometer", (6.42, -1.5 + jx, 0.08), 0.07, 4.2, glass, axis="Y")
    b.cyl("Thermometer bulb", (6.42, -3.65 + jx, 0.08), 0.09, 0.2, m["red"], axis="Y")
    # Polycarbonate bonbon mould on the bench, left.
    b.box("Polycarbonate bonbon mould", (-9.2, 1.5, -0.12), (2.8, 5.6, 0.45), glass, bevel=0.04)
    for i in range(2):
        for j in range(6):
            b.sphere("Mould cavity", (-9.85 + 1.3 * i, -0.6 + 0.84 * j, 0.06), 0.33, m["cavity"],
                     scale=(1, 1, 0.45))  # fmt: skip
    # Tempering bowl with melted chocolate, left back.
    b.lathe("Tempering bowl", [(-0.35, 0.0), (-0.35, 0.9), (0.4, 1.45), (0.75, 1.6),
            (0.78, 1.5), (-0.25, 0.8)], steel, center=(-9.0, 6.8, 0))  # fmt: skip
    b.cyl("Melted chocolate", (-9.0, 6.8, 0.45), 1.35, 0.06, choc, vertices=48)
    sp = b.box("Silicone spatula", (-8.2, 7.6, 1.0), (0.2, 2.6, 0.12), m["grey"], bevel=0.04)
    sp.rotation_euler.x = math.radians(35)
    # Empty praline box with dividers, right.
    px, py = 9.2, 2.0
    b.box("Praline box base", (px, py, -0.3), (3.0, 4.2, 0.1), kraft, bevel=0.0)
    for sx in (-1, 1):
        b.box("Praline box wall", (px + sx * 1.45, py, 0.0), (0.1, 4.2, 0.55), kraft, bevel=0.0)
        b.box("Praline box wall", (px, py + sx * 2.05, 0.0), (3.0, 0.1, 0.55), kraft, bevel=0.0)
    for k in (-1, 0, 1):
        b.box("Praline box divider", (px, py + k * 1.0, -0.05), (2.9, 0.05, 0.42), kraft, bevel=0.0)
    b.box("Praline box divider", (px, py, -0.05), (0.05, 4.1, 0.42), kraft, bevel=0.0)
    # Dish of cocoa beans, right front.
    b.lathe("Bean dish", [(-0.35, 0.0), (-0.35, 0.8), (-0.05, 1.2), (-0.1, 1.1), (-0.3, 0.7)],
            m["ceramic"], center=(8.8, -4.2, 0))  # fmt: skip
    for k in range(11):
        a = k * 2.4
        r = 0.25 + 0.55 * ((k * 7) % 11) / 11
        bean = b.sphere("Cocoa bean", (8.8 + r * math.cos(a), -4.2 + r * math.sin(a), -0.05),
                        0.22, m["bean"], scale=(1.4, 0.8, 0.55))  # fmt: skip
        bean.rotation_euler.z = a
    return [(-11, -7.4, -2, 9), (7.4, 11, -6, 4.5)]


# --------------------------------------------------------------------------- camera
def project(p: tuple[float, float, float]) -> tuple[float, float]:
    """Image-plane coordinates (u right, v up) of a world point for the oblique view."""
    return (p[0], p[1] * math.sin(EL) + p[2] * math.cos(EL))


def framing(rec: TaskRecord, tl: dict) -> dict:
    """Ortho scale and look-at point: the largest of three nested content boxes whose
    smallest chocolate still spans ``MIN_SPAN_PX`` px (see module docstring)."""
    pts = []
    spans = []
    for e in A.objects(rec.entities):
        poly = local_outline(e)
        t = A.thickness(e.attrs["size"])
        xs = [x for x, _ in poly]
        spans.append(max(xs) - min(xs))
        for x, y, _z in tl["objects"][e.id]:
            if _z != 0.0:
                continue
            for px, py in poly:
                pts += [(x + px, y + py, 0.0), (x + px, y + py, t)]
    w_cap = min(spans) * 512 / MIN_SPAN_PX
    bx, by = A.BASE_XY
    slab = [(sx * SLAB, sy * SLAB, 0.0) for sx in (-1, 1) for sy in (-1, 1)]
    base = [(bx + sx * 1.3, by + 1.3, 4.0) for sx in (-1, 1)] + [(-8.2, 0.0, 0.0), (8.2, 0, 0)]
    for name, extra in (("slab_and_arm", slab + base), ("slab", slab), ("chocolates", [])):
        uv = [project(p) for p in pts + extra]
        u0, u1 = min(u for u, _ in uv), max(u for u, _ in uv)
        v0, v1 = min(v for _, v in uv), max(v for _, v in uv)
        w = max(u1 - u0, v1 - v0) / (1 - 2 * MARGIN)
        if w <= w_cap or name == "chocolates":
            return {"box": name, "ortho_scale": w, "centre": ((u0 + u1) / 2, (v0 + v1) / 2),
                    "smallest_span_px": round(min(spans) * 512 / w, 1)}  # fmt: skip
    raise AssertionError("unreachable")


def camera(fr: dict):
    """Orthographic camera at elevation ``EL`` looking at the framing centre."""
    uc, vc = fr["centre"]
    target = Vector((uc, vc * math.sin(EL), vc * math.cos(EL)))
    d = Vector((0.0, math.cos(EL), -math.sin(EL)))
    cam = b.camera(tuple(target - d * 60), tuple(target), 50)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = fr["ortho_scale"]
    cam.data.clip_end = 300
    return cam


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build, plan and keyframe the scene for one record."""
    rng = ctx.rng("g19")
    tl = A.timeline(rec)
    m = {
        "white": matte("SCARA cast cover", (226, 228, 224), 0.4, 0.4),
        "grey": matte("SCARA joint grey", (70, 74, 80), 0.45, 0.4),
        "steel": b.mat("Satin stainless", (170, 174, 176), 0.3, 0.85),
        "rubber": matte("Vacuum cup rubber", (30, 30, 32), 0.7, 0.2),
        "hose": b.mat("Clear PU hose", (210, 225, 230), 0.15, transmission=0.6),
        "wood": b.pbr("Wood062", (96, 62, 34), 0.6),
        "polycarb": b.mat("Polycarbonate", (225, 232, 236), 0.08, transmission=0.85),
        "cavity": b.mat("Mould cavity shade", (150, 160, 168), 0.1, transmission=0.6),
        "chocolate": matte("Tempered dark chocolate", (64, 38, 26), 0.28, 0.5),
        "kraft": b.mat("Kraft board", (168, 128, 82), 0.85, noise=0.3),
        "ceramic": matte("White ceramic dish", (232, 230, 224), 0.3, 0.5),
        "bean": matte("Cocoa bean husk", (92, 56, 40), 0.7, 0.2, noise=0.3),
        "red": matte("Thermometer red", (190, 30, 30), 0.3, 0.4),
        "gold": b.mat("Gold leaf", (212, 172, 70), 0.3, 1.0),
    }
    marble = b.pbr("Marble012", (226, 224, 218), 0.35)
    # Honed, not polished: the PBR roughness map made the slab mirror the softbox as a
    # bright ellipse across the chocolates (g19-probe2).
    bsdf = marble.node_tree.nodes["Principled BSDF"]
    for link in list(bsdf.inputs["Roughness"].links):
        marble.node_tree.links.remove(link)
    bsdf.inputs["Roughness"].default_value = 0.6
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    b.box("Marble tempering slab", (0, 0, -SLAB_T / 2), (2 * SLAB, 2 * SLAB, SLAB_T), marble,
          bevel=0.04)  # fmt: skip
    b.box("Stainless chocolatier bench", (0, 3.0, -SLAB_T - 0.2), (34, 34, 0.4), m["steel"],
          bevel=0.0)  # fmt: skip
    props(m, rng)
    j1, j2, quill = scara(m)
    elbow = A.park_elbow()
    prev = None
    for f, c in enumerate(tl["cup"]):
        q1, q2 = A.scara_ik(c[0], c[1], elbow)
        if prev is not None:  # keep the joint-1 angle continuous
            q1 += 2 * math.pi * round((prev - q1) / (2 * math.pi))
        prev = q1
        j1.rotation_euler.z = q1
        j2.rotation_euler.z = q2
        quill.location.z = c[2]
        j1.keyframe_insert("rotation_euler", index=2, frame=f + 1)
        j2.keyframe_insert("rotation_euler", index=2, frame=f + 1)
        quill.keyframe_insert("location", index=2, frame=f + 1)
    choc = m["chocolate"]
    entity_objects, identity_objects, anchors = {}, {}, {}
    for e in A.objects(rec.entities):
        root, top = chocolate(e, choc, paint(e.color), m["gold"])
        for f, (x, y, z) in enumerate(tl["objects"][e.id]):
            root.location = (x, y, z)
            root.keyframe_insert("location", frame=f + 1)
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [top]
        t = A.thickness(e.attrs["size"])

        def anchor(f: int, e=e, t=t) -> tuple[float, float, float]:
            # The record's own position (start and end key frames), not the animation.
            s = e.state(f)
            return (*A.world(s["x"], s["y"]), t)

        anchors[e.id] = anchor
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    fr = framing(rec, tl)
    cam = camera(fr)
    b.studio("art_studio_2k.hdr", jitter(rng, 0.65, 0.1))
    b.area("Close-up softbox", (0.0, 0.3, 12.0), jitter(rng, 1500, 0.1), 14, (0.0, 0.3, 0.0))
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    bpy.context.view_layer.update()

    def key(f: int) -> str:
        c = tl["cup"][f]
        objs = [tuple(round(v, 4) for v in tl["objects"][k][f]) for k in tl["objects"]]
        return repr((round(c[0], 4), round(c[1], 4), round(c[2], 4), objs))

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, A.PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=key,
        audit={
            "identity_entities": [e.id for e in A.objects(rec.entities)],
            "framing": fr,
            "moves": tl["moves"],
            "parked": tl["parked"],
            "arch_frames": tl["arch_frames"],
            "timing_note": "sequential pick-and-place over the source routes; start and end "
            "states equal the record, mid-clip states do not (no event key frames)",
        },
    )
