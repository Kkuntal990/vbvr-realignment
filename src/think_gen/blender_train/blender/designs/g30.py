"""G-30 training design (new, no eval design): a chart laid out on a gift-wrapping counter.

The source is a bare chart (bar, horizontal bar, scatter, line, area or pie; 3-8 items in
a fixed 8-colour palette; no text at all) and a red border that appears on frame 24
around the item holding the max or min. Every chart type needs a real object that can
hold the item's colour and its size or position, laid out where such things are laid out.

Concept selection (plan 6.3; seed "sibling of G-29"):

1. **Gift-wrapping counter (chosen).** A shop counter covered with kraft wrapping paper.
   Bars are satin ribbons pulled off their spools to a length (vertical bars run away from
   a row of spools, horizontal bars to the right of a stack of spools), scatter points are
   gift bows, a line chart is bows joined by a ribbon garland, an area chart is a sheet of
   tissue paper trimmed along a corded edge with bows on its corners, and a pie is a
   pleated paper rosette whose folds are dyed per segment. The red border is a red satin
   cord laid around the answer (around a ribbon, a bow, or along a rosette segment). Every
   object rests flat on the counter and nothing moves, so there is no physics to fake;
   ribbon length and bow position carry the value exactly, colour is dyed into ribbon and
   paper. Chosen.
2. Laboratory bench: coloured liquids in test tubes (bars), Petri dishes (points),
   a sectored culture plate (pie). Rejected: horizontal bars would be liquid columns in
   horizontal tubes, which a liquid cannot hold (it pools along the tube); the line and
   area charts have no lab object at all; and the Out-of-Domain G-273 (glass tanks of
   liquid) is a near twin.
3. Modelling-clay table: rolled clay snakes (bars), clay balls (points), a clay pie cut
   into wedges. Physically possible, but each item would be a soft extruded polygon - the
   "coloured extruded polygon" the owner rejects - and the clay pie reads as G-29's cake.

Sibling distinction: G-29 (In-Domain) is LEGO-brick bars on a white poster, a frosted layer
cake and map pins on a corkboard; G-27 (new) is a printed table on an office clipboard.
Here: ribbons, spools, gift bows, tissue paper, a paper rosette, kraft paper, wrapping
props. Separation rule: checked against all 50 Out-of-Domain cards (cards.json), in
particular G-160 (parcel scales), G-218 (cheesecake angle), G-54 (buttons joined by thread
on a sewing table), O-43 (craft shapes), G-202 (braided rope), G-240 (leather on a cutting
mat) and G-136 (LEGO gobos): none uses a gift-wrapping counter, ribbon spools, bows or a
paper rosette.

Deviations from the source drawing (each recorded):

* **Bars at their values.** The source draws the minimum bar with a guard (vertical +29 px,
  horizontal 35 px long), so in 500 clips another bar looks shorter than the minimum. Here
  a vertical ribbon is ``70 + 575 t`` px long (the source's own scale, t = 0 included) and
  a horizontal one ``HBAR_BASE + (689 - HBAR_BASE) t`` (the source maps t = 0 to zero
  length); order and extremes are exactly the values'.
* **Palette as dyes.** The record colours select a matte dye per palette colour (``DYE``):
  the two oranges (255, 140, 0) and (255, 165, 0) are 25 RGB apart and render closer
  still, so orange is dyed amber and dark orange a deep orange; every other colour keeps
  its hue.
* **Bows are larger than the dots** (radius ``SCATTER_BOW`` / ``LINE_BOW`` px against 20 /
  16), still inside the red square the source draws around a point. A bow is seven outer
  and five inner satin loops rolled open towards the camera (g30-probe1's upright loops read
  as gear teeth from above), a knot loop and two notched tails.
* **The red cord rests on what it crosses.** The source's square around a scatter point
  overlaps the neighbouring dot; the cord is lifted over a neighbouring bow's loops instead
  of passing through them, and over the rosette's centre card.
* Ribbon ends are V-cut at most 30 % of the visible length, so even the shortest ribbon
  stays a ribbon (and its verifier anchor, below the notch, stays on it; g30-probe1).
* Axes are black grosgrain ribbon taped along the source axes, without arrowheads; the
  pie's black edges are the rosette's folds.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import stage as st
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-30"
VERSION = "g30-v2"
S = 12 / 1024  # world units per canvas px (the eval chart scale)
EXPOSURE_EV = -1.0
DYE_SPECULAR = 0.12
HBAR_BASE = 36.0  # px of ribbon a horizontal bar keeps at t = 0
HBAR_X0_PX = 154.0  # left end of the horizontal bars (source)
SCATTER_BOW, LINE_BOW = 36.0, 30.0  # bow radius, canvas px
COUNTER_Z = 0.0
KRAFT_Z = 0.01
DYE = {
    (70, 130, 180): (48, 98, 160),  # steel blue
    (135, 206, 235): (118, 186, 226),  # sky blue
    (255, 140, 0): (222, 86, 12),  # dark orange -> deep orange
    (32, 178, 170): (24, 152, 140),  # light sea green
    (255, 20, 147): (214, 30, 118),  # deep pink
    (50, 205, 50): (58, 170, 52),  # lime green
    (255, 165, 0): (236, 178, 24),  # orange -> amber
    (138, 43, 226): (112, 50, 190),  # blue violet
}
# Scene sentences name the objects only: v8 removed the chart-type words ("a horizontal bar
# chart"), so no sentence says vertical / horizontal / line / area / pie.
SCENE = {
    "bars": "The scene shows a chart laid out on a gift-wrapping counter, each bar a satin "
    "ribbon pulled from its spool.",
    "points": "The scene shows a chart laid out on a gift-wrapping counter, each point a "
    "gift bow.",
    "pie": "The scene shows a chart made as a pleated paper rosette on a gift-wrapping "
    "counter.",
}
PROMPT_RULES = {
    "bar": [("The scene shows a chart.", SCENE["bars"]),
            ("around the corresponding bar", "around the corresponding ribbon")],
    "horizontal_bar": [("The scene shows a chart.", SCENE["bars"]),
                       ("around the corresponding bar", "around the corresponding ribbon")],
    "scatter": [("The scene shows a chart.", SCENE["points"]),
                ("around the corresponding point", "around the corresponding bow")],
    "line": [("The scene shows a chart.", SCENE["points"]),
             ("around the corresponding point", "around the corresponding bow")],
    "area": [("The scene shows a chart.", SCENE["points"]),
             ("around the corresponding point", "around the corresponding bow")],
    "pie": [("The scene shows a chart.", SCENE["pie"]),
            ("draw a red rectangular border around the corresponding segment",
             "draw a red border around the corresponding segment")],
}  # fmt: skip


def xy(u: float, v: float) -> tuple[float, float]:
    """Canvas px -> world XY (counter plane), canvas centre at the origin."""
    return ((u - 512) * S, (512 - v) * S)


def dye(rgb) -> tuple[int, int, int]:
    """The dye for a record colour (palette colours remapped, others kept)."""
    return DYE.get(tuple(int(c) for c in rgb), tuple(int(c) for c in rgb))


def paint(name: str, rgb, rough: float = 0.5, spec: float = DYE_SPECULAR, ribs: float = 0.0,
          crinkle: float = 0.0):  # fmt: skip
    """Matte dyed material; ``ribs`` adds a grosgrain/satin weave, ``crinkle`` paper creases."""
    m = b.mat(name, tuple(rgb), rough)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bs = nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = spec
    if ribs or crinkle:
        if ribs:
            tex = nodes.new("ShaderNodeTexWave")
            tex.inputs["Scale"].default_value = 160.0
            tex.inputs["Distortion"].default_value = 0.6
            out = tex.outputs["Fac"]
        else:
            tex = nodes.new("ShaderNodeTexNoise")
            tex.inputs["Scale"].default_value = 9.0
            tex.inputs["Detail"].default_value = 6.0
            tex.inputs["Distortion"].default_value = 2.0
            out = tex.outputs["Fac"]
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = ribs or crinkle
        bump.inputs["Distance"].default_value = 0.01
        links.new(out, bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def strip(name: str, pts2d: list, z: float, mat):
    """A flat polygon (world XY points) at height ``z``."""
    return b.mesh(name, [(x, y, z) for x, y in pts2d], [tuple(range(len(pts2d)))], mat)


def ribbon_bar(name: str, u0: float, v0: float, u1: float, v1: float, direction: str, z: float,
               mat, notch: float):  # fmt: skip
    """A flat satin ribbon over the canvas box, its free end cut in a V ``notch`` px deep."""
    if direction == "up":  # free end at v0 (top)
        pts = [(u0, v1), (u1, v1), (u1, v0), ((u0 + u1) / 2, v0 + notch), (u0, v0)]
    else:  # "right": free end at u1
        pts = [(u0, v0), (u1, v0), (u1 - notch, (v0 + v1) / 2), (u1, v1), (u0, v1)]
    return strip(name, [xy(*q) for q in pts], z, mat)


def spool(name: str, centre: tuple, axis: str, length: float, radius: float, ribbon_mat,
          flange_mat, core_mat) -> list:  # fmt: skip
    """A ribbon spool lying on its side: two flanges, a core and the wound ribbon."""
    cx, cy, cz = centre
    obs = []
    flange_t = 0.045
    d = (1, 0) if axis == "X" else (0, 1)
    for s in (-1, 1):
        off = s * (length / 2 + flange_t / 2)
        obs.append(b.cyl(f"{name} flange", (cx + d[0] * off, cy + d[1] * off, cz), radius,
                         flange_t, flange_mat, axis=axis, vertices=40))  # fmt: skip
    obs.append(b.cyl(f"{name} wound ribbon", (cx, cy, cz), radius * 0.86, length, ribbon_mat,
                     axis=axis, vertices=40))  # fmt: skip
    for s in (-1, 1):
        off = s * (length / 2 + flange_t + 0.01)
        obs.append(b.cyl(f"{name} core", (cx + d[0] * off, cy + d[1] * off, cz), radius * 0.3,
                         0.02, core_mat, axis=axis, vertices=24))  # fmt: skip
    return obs


def loop_band(name: str, centre, yaw: float, length: float, height: float, width: float,
              rise: float, roll: float, mat):  # fmt: skip
    """One ribbon loop of a bow: a closed satin band pinched at the knot, its long axis
    pointing outward along ``yaw`` and rising ``rise`` (rad); the loop plane is rolled
    ``roll`` (rad) from vertical so its opening shows from above."""
    cx, cy, cz = centre
    n = 24
    radial = Vector((math.cos(yaw), math.sin(yaw), 0))
    z = Vector((0, 0, 1))
    side = radial.cross(z).normalized()
    axis = radial * math.cos(rise) + z * math.sin(rise)  # loop length direction
    up = (z * math.cos(roll) + side * math.sin(roll)).normalized()
    lift = (up - axis * up.dot(axis)).normalized()  # loop opening direction
    band = axis.cross(lift).normalized()  # band width direction
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = (1 - math.cos(a)) / 2  # 0 at the knot, 1 at the far end
        q = Vector((cx, cy, cz)) + axis * (length * r) + lift * (height * 0.5 * math.sin(a))
        for sgn in (-1, 1):
            verts.append(tuple(q + band * (sgn * width / 2)))
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    ob = b.mesh(name, verts, faces, mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def gift_bow(name: str, centre, radius: float, mat, rng) -> list:
    """A pull gift bow: two tiers of satin loops round a knot loop, and two notched tails."""
    cx, cy, cz = centre
    obs = []
    spin = rng.uniform(0, 2 * math.pi)
    for tier, (count, length, rise, roll) in enumerate(
        ((7, radius * 0.95, math.radians(12), math.radians(62)),
         (5, radius * 0.62, math.radians(38), math.radians(40)))
    ):  # fmt: skip
        for k in range(count):
            yaw = spin + 2 * math.pi * k / count + (math.pi / count if tier else 0)
            sgn = 1 if k % 2 else -1
            obs.append(loop_band(f"{name} loop", (cx, cy, cz + 0.02 + 0.03 * tier), yaw, length,
                                 radius * 0.55, radius * 0.3, rise, sgn * roll, mat))  # fmt: skip
    obs.append(b.torus(f"{name} knot", (cx, cy, cz + radius * 0.3), radius * 0.15,
                       radius * 0.08, mat))  # fmt: skip
    for dyaw in (math.radians(200), math.radians(245)):
        yaw = spin + dyaw
        u = (math.cos(yaw), math.sin(yaw))
        n = (-u[1], u[0])
        w, ln = radius * 0.17, radius * 0.9
        tip = (cx + u[0] * ln, cy + u[1] * ln)
        pts = [(cx + n[0] * w, cy + n[1] * w), (tip[0] + n[0] * w, tip[1] + n[1] * w),
               (tip[0] - u[0] * w * 1.2, tip[1] - u[1] * w * 1.2),
               (tip[0] - n[0] * w, tip[1] - n[1] * w), (cx - n[0] * w, cy - n[1] * w)]  # fmt: skip
        obs.append(strip(f"{name} tail", pts, cz - 0.01, mat))
    return obs


def rosette(rec: TaskRecord, mats: dict, z: float) -> tuple[dict, list]:
    """A pleated paper rosette: one accordion-folded fan per pie segment."""
    cxp, cyp = rec.scene["pie_center"]
    R = rec.scene["pie_radius"] * S
    cx, cy = xy(cxp, cyp)
    r_in = 0.055 * R
    h = 0.07  # pleat height
    parts = {}
    for d in rec.scene["data"]:
        a0, a1 = d["angles"]  # degrees clockwise from 12 o'clock
        n_fold = max(2, int(round((a1 - a0) / 4.0)) * 2)
        angs = np.linspace(a0, a1, n_fold + 1)
        verts, faces = [], []
        rings = (r_in, 0.5 * R, R)
        for i, a in enumerate(angs):
            w = math.radians(90 - a)  # world angle, ccw from +x
            zz = z + (h if i % 2 else 0.0)
            for rr in rings:
                lift = zz if rr > r_in else z + h * 0.5
                verts.append((cx + rr * math.cos(w), cy + rr * math.sin(w), lift))
        m = len(rings)
        for i in range(n_fold):
            for j in range(m - 1):
                faces.append((i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j))
        ob = b.mesh(f"Rosette fan {d['index']}", verts, faces, mats[d["index"]])
        for poly in ob.data.polygons:
            poly.use_smooth = False
        parts[d["index"]] = ob
    return parts, [cx, cy]


def counter_props(bounds: tuple, m: dict, rng) -> None:
    """Gift-wrap context just outside the chart: paper rolls, scissors, tape, a wrapped gift."""
    x0, y0, x1, y1 = bounds
    # Two rolls of wrapping paper along the far edge.
    for k, (rgb, stripe) in enumerate((((190, 40, 48), (238, 228, 200)),
                                       ((40, 96, 70), (226, 196, 90)))):  # fmt: skip
        y = y1 + 0.95 + 0.95 * k
        rx = (x0 + x1) / 2 + rng.uniform(-1, 1)
        roll = b.cyl("Wrapping paper roll", (rx, y, 0.45), 0.45, 9.0,
                     b.mat(f"Wrapping paper {k}", rgb, 0.6), axis="X", vertices=40)  # fmt: skip
        roll.rotation_euler.z = math.radians(rng.uniform(-4, 4))
        for s in np.linspace(-4.2, 4.2, 15):
            b.cyl("Wrapping paper print band", (roll.location.x + s, y, 0.45), 0.452, 0.1,
                  b.mat(f"Wrapping print {k}", stripe, 0.6), axis="X", vertices=40)  # fmt: skip
        b.cyl("Wrapping roll core", (roll.location.x - 4.52, y, 0.45), 0.16, 0.06,
              m["kraft"], axis="X")  # fmt: skip
    # Scissors, right.
    sx, sy = x1 + 0.75, (y0 + y1) / 2 - 0.5
    blade = m["steel"]
    for s in (-1, 1):
        bl = b.box("Scissor blade", (sx, sy + 1.0, 0.04), (0.22, 2.6, 0.03), blade, bevel=0.01)
        bl.rotation_euler.z = math.radians(s * 6)
        b.torus("Scissor handle", (sx + s * 0.32, sy - 0.65, 0.05), 0.3, 0.07,
                b.mat("Scissor handle red", (176, 30, 34), 0.45))  # fmt: skip
    # Tape dispenser, right-front.
    tx, ty = x1 + 0.85, y0 + 1.4
    disp = b.box("Tape dispenser body", (tx, ty, 0.35), (1.0, 2.2, 0.7), m["black_ptd"], bevel=0.2)
    disp.rotation_euler.z = math.radians(rng.uniform(-10, 10))
    b.cyl("Tape roll", (tx, ty + 0.2, 0.62), 0.42, 0.28, b.mat("Clear tape", (214, 206, 170),
          0.2, transmission=0.4), axis="X")  # fmt: skip
    # A wrapped gift, far left corner.
    gx, gy = x0 - 1.0, y1 + 0.7
    box = b.box("Wrapped gift box", (gx, gy, 0.6), (2.0, 1.6, 1.2), b.mat("Gift paper navy",
                (36, 48, 92), 0.55), bevel=0.04)  # fmt: skip
    box.rotation_euler.z = math.radians(rng.uniform(-12, 12))
    gold = b.mat("Gift ribbon gold", (204, 160, 60), 0.4)
    b.box("Gift ribbon band", (gx, gy, 1.21), (0.18, 1.62, 0.02), gold, bevel=0.0)
    b.box("Gift ribbon band", (gx, gy, 1.21), (2.02, 0.18, 0.02), gold, bevel=0.0)


def red_cord(name: str, path_px: list, closed: bool, z: float, mat, rec: TaskRecord,
             drape: list | None = None) -> list:  # fmt: skip
    """The red satin cord laid along a canvas path; hidden until the record's mark appears.

    ``drape`` lists bows ``(u, v, radius_px, height)`` the cord may cross: where it does, it
    rests on the bow's loops instead of passing through them.
    """
    loop = list(path_px) + ([path_px[0]] if closed else [])
    pts = []
    for (u0, v0), (u1, v1) in zip(loop, loop[1:]):
        n = max(1, int(math.dist((u0, v0), (u1, v1)) / 4))
        for i in range(n):
            u, v = u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * i / n
            lift = 0.0
            for bu, bv, br, bh in drape or []:
                d = math.dist((u, v), (bu, bv)) / (br + 9)
                if d < 1:
                    lift = max(lift, bh * (1 - d * d) ** 0.5)
            pts.append((*xy(u, v), z + lift))
    pts.append(pts[0] if closed else (*xy(*loop[-1]), z))
    ob = b.tube(name, pts, 0.085, mat)
    for f, s in enumerate(rec.entity("mark").track):
        ob.hide_render = ob.hide_viewport = not s.get("visible", True)
        ob.keyframe_insert("hide_render", frame=f + 1)
        ob.keyframe_insert("hide_viewport", frame=f + 1)
    return [ob]


def rect_path(u0: float, v0: float, u1: float, v1: float) -> list:
    """Corners of a rectangle."""
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: C901
    """Build the gift-wrapping counter scene for one record."""
    rng = ctx.rng("g30")
    m = st.mats()
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    chart = rec.scene["chart_type"]
    data = rec.scene["data"]
    b.box("Shop counter", (0, 0, -0.2), (60, 60, 0.4), m["maple"], bevel=0.0)
    dyes = {d["index"]: dye(d["color"]) for d in data}
    entity_objects: dict[str, list] = {}
    identity: dict[str, list] = {}
    anchors = {}
    red = paint("Red satin cord", (200, 16, 22), 0.4, 0.2)
    z_item = KRAFT_Z + 0.004
    lo = [1e9, 1e9]
    hi = [-1e9, -1e9]

    def grow(u: float, v: float) -> None:
        lo[0], lo[1] = min(lo[0], u), min(lo[1], v)
        hi[0], hi[1] = max(hi[0], u), max(hi[1], v)

    if chart != "pie":
        black = paint("Black grosgrain axis ribbon", (22, 22, 24), 0.7, 0.1, ribs=0.15)
        strip("Axis ribbon y", [xy(147, 168), xy(157, 168), xy(157, 876), xy(147, 876)],
              z_item, black)  # fmt: skip
        strip("Axis ribbon x", [xy(147, 866), xy(872, 866), xy(872, 876), xy(147, 876)],
              z_item + 0.001, black)  # fmt: skip
        grow(140, 160)
        grow(880, 880)
    if chart in ("bar", "horizontal_bar"):
        flange = b.mat("Spool white plastic", (232, 230, 224), 0.4)
        core = b.mat("Spool core card", (150, 120, 84), 0.8)
        for d in data:
            k = d["index"]
            rib = paint(f"Satin ribbon dye {dyes[k]}", dyes[k], 0.42, ribs=0.05)
            u0, v0, u1, v1 = d["bbox"]
            if chart == "bar":
                top = d["true_top"]
                w = u1 - u0
                rad = min(max(0.55 * w, 24.0), 52.0)
                sv = 871 + rad + 6  # spool centre just in front of the x axis
                notch = min(0.35 * w, 0.3 * (871 - top))
                ob = ribbon_bar(f"Ribbon {k}", u0, top, u1, sv, "up", z_item + 0.002, rib, notch)
                sp = spool(f"Ribbon spool {k}", (*xy((u0 + u1) / 2, sv), rad * S), "X", w * S,
                           rad * S, rib, flange, core)  # fmt: skip
                mark_box = (u0, top, u1, 871)
                anchor = xy((u0 + u1) / 2, 871 - 0.35 * (871 - top))  # below the V notch
                grow(u0, top)
                grow(u1, sv + rad)
            else:
                right = HBAR_X0_PX + HBAR_BASE + (689.0 - HBAR_BASE) * d["t"]
                hgt = v1 - v0
                rad = min(max(0.55 * hgt, 24.0), 52.0)
                su = 152 - rad - 8
                notch = min(0.35 * hgt, 0.3 * (right - HBAR_X0_PX))
                ob = ribbon_bar(f"Ribbon {k}", su, v0, right, v1, "right", z_item + 0.002, rib,
                                notch)  # fmt: skip
                sp = spool(f"Ribbon spool {k}", (*xy(su, (v0 + v1) / 2), rad * S), "Y", hgt * S,
                           rad * S, rib, flange, core)  # fmt: skip
                mark_box = (HBAR_X0_PX, v0, right, v1)
                anchor = xy(HBAR_X0_PX + 0.35 * (right - HBAR_X0_PX), (v0 + v1) / 2)
                grow(su - rad, v0)
                grow(right, v1)
            eid = f"bar_{k}"
            entity_objects[eid] = [ob, *sp]
            identity[eid] = [ob]
            anchors[eid] = _const((*anchor, z_item + 0.002))
            if k == rec.answer["target_index"]:
                mark = red_cord("Red satin cord answer border", rect_path(*mark_box), True,
                                z_item + 0.09, red, rec)  # fmt: skip
                top_mid = ((mark_box[0] + mark_box[2]) / 2, mark_box[1])
                mark_anchor = (*xy(*top_mid), z_item + 0.09)
    elif chart in ("scatter", "line", "area"):
        bow_r = SCATTER_BOW if chart == "scatter" else LINE_BOW
        centres = [d["center"] for d in data]
        if chart == "area":
            tissue = paint("Steel-blue tissue paper", dye((70, 130, 180)), 0.8, 0.1, crinkle=0.2)
            pts = [(centres[0][0], 871)] + [tuple(c) for c in centres] + [(centres[-1][0], 871)]
            strip("Tissue paper sheet", [xy(*q) for q in pts], z_item + 0.001, tissue)
            cord = paint("Black cotton cord", (26, 26, 28), 0.7, 0.1)
            b.tube("Tissue edge cord", [(*xy(*c), z_item + 0.03) for c in centres], 0.03, cord)
        if chart == "line":
            garland = paint("Steel-blue garland ribbon", dye((70, 130, 180)), 0.42, ribs=0.05)
            path = [xy(*c) for c in centres]
            b.ribbon("Garland ribbon", path, 9 * S, z_item + 0.01, garland)
        for d in data:
            k = d["index"]
            cu, cv = d["center"]
            mat = paint(f"Bow satin dye {dyes[k]}", dyes[k], 0.42, ribs=0.04)
            parts = gift_bow(f"Gift bow {k}", (*xy(cu, cv), z_item + 0.02), bow_r * S, mat, rng)
            eid = f"point_{k}"
            entity_objects[eid] = parts
            identity[eid] = parts
            anchors[eid] = _const((*xy(cu, cv), z_item + bow_r * S * 0.35))
            grow(cu - bow_r, cv - bow_r)
            grow(cu + bow_r, cv + bow_r)
        mk = rec.entity("mark")
        s0 = mk.track[0]
        path = [(s0["x"] + q[0], s0["y"] + q[1]) for q in mk.geom.params["points"]]
        others = [(d["center"][0], d["center"][1], bow_r * 1.15, bow_r * S * 0.7) for d in data
                  if d["index"] != rec.answer["target_index"]]  # fmt: skip
        mark = red_cord("Red satin cord answer border", path, True, z_item + 0.09, red, rec,
                        drape=others)  # fmt: skip
        # top edge midpoint: neighbours are >= 74 px away in x, so the cord is never lifted here
        mark_anchor = (*xy((path[0][0] + path[1][0]) / 2, path[0][1]), z_item + 0.09)
        for u, v in path:
            grow(u, v)
    else:  # pie
        mats = {d["index"]: paint(f"Rosette paper dye {dyes[d['index']]}", dyes[d["index"]],
                                  0.75, 0.1) for d in data}  # fmt: skip
        fans, (cx, cy) = rosette(rec, mats, z_item)
        R = rec.scene["pie_radius"]
        b.cyl("Rosette centre card", (cx, cy, z_item + 0.09), 0.055 * R * S * 1.25, 0.04,
              b.mat("Rosette centre card gold", (204, 168, 84), 0.5, 0.4), vertices=48)  # fmt: skip
        for d in data:
            k = d["index"]
            a = math.radians(90 - (d["angles"][0] + d["angles"][1]) / 2)
            rr = 0.62 * R * S
            entity_objects[f"wedge_{k}"] = [fans[k]]
            identity[f"wedge_{k}"] = [fans[k]]
            anchors[f"wedge_{k}"] = _const((cx + rr * math.cos(a), cy + rr * math.sin(a),
                                            z_item + 0.035))  # fmt: skip
        mk = rec.entity("mark")
        s0 = mk.track[0]
        path = [(s0["x"] + q[0], s0["y"] + q[1]) for q in mk.geom.params["points"]]
        card_r = 0.055 * R * 1.25  # px; the cord rests on the centre card where it crosses it
        mark = red_cord("Red satin cord answer border", path, True, z_item + 0.16, red, rec,
                        drape=[(512.0, 512.0, card_r, 0.05)])  # fmt: skip
        a0, a1 = rec.scene["data"][rec.answer["target_index"]]["angles"]
        am = math.radians(90 - (a0 + a1) / 2)
        mark_anchor = (cx + R * S * math.cos(am), cy + R * S * math.sin(am), z_item + 0.16)
        grow(512 - R, 512 - R)
        grow(512 + R, 512 + R)
    entity_objects["mark"] = mark
    anchors["mark"] = _const(mark_anchor)
    # Kraft wrapping paper under the chart, the maple counter round it, context props just
    # outside the chart, then the camera over the chart.
    (wx0, wy1), (wx1, wy0) = xy(lo[0], lo[1]), xy(hi[0], hi[1])
    kraft = paint("Kraft wrapping paper", (176, 136, 92), 0.85, 0.1, crinkle=0.12)
    kw, kh = wx1 - wx0 + 0.9, wy1 - wy0 + 0.9
    sheet = b.box("Kraft paper sheet", ((wx0 + wx1) / 2, (wy0 + wy1) / 2, KRAFT_Z / 2),
                  (kw, kh, KRAFT_Z), kraft, bevel=0.0)  # fmt: skip
    sheet.rotation_euler.z = math.radians(rng.uniform(-1.2, 1.2))
    counter_props((wx0, wy0, wx1, wy1), m, rng)
    cxw, cyw = (wx0 + wx1) / 2, (wy0 + wy1) / 2
    span = max(wx1 - wx0, wy1 - wy0) + 1.2
    tilt = math.radians(26 + rng.uniform(-1.0, 1.0))
    half_fov = math.atan(18 / 50)
    dist = jitter(rng, (span / 2) / math.tan(half_fov) * 1.06, 0.015)
    target = (cxw, cyw - 0.25, 0.0)
    loc = (target[0], target[1] - dist * math.sin(tilt), dist * math.cos(tilt))
    cam = b.camera(loc, target, 50)
    cam.data.clip_end = 500
    b.studio("art_studio_2k.hdr", jitter(rng, 0.55, 0.1))
    b.area("Close-up softbox", (cxw, cyw, 14), jitter(rng, 1500, 0.1), 14, (cxw, cyw, 0),
           (1, 0.97, 0.92))  # fmt: skip
    rev = next(f for f, s in enumerate(rec.entity("mark").track) if s.get("visible", True))
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES[chart]),
        identity_objects=identity,
        audit={
            "identity_entities": [e for e in identity],
            "view_transform": scene.view_settings.view_transform,
            "exposure_ev": EXPOSURE_EV,
            "chart_type": chart,
            "camera_tilt_deg": round(math.degrees(tilt), 2),
            "scene_revision": VERSION,
            "dyes": {str(k): list(v) for k, v in dyes.items()},
        },
        state_key=lambda f: "marked" if f >= rev else "plain",
    )


def _const(q):
    q = tuple(float(v) for v in q)
    return lambda f: q
