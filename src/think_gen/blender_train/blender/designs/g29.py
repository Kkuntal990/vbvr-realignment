"""G-29 training design: the eval "Physical data charts" (card ``G-29-S1``, ``physical_charts``).

The eval design is per chart type, and the training design keeps each one:

* **bar** - the eval's original scene (``review_dynamics.chart_scene``) unchanged: a white
  exhibit poster standing upright on a maple ledge, each bar a tower of stacked LEGO-style
  bricks in the bar's colour on a support shelf, a red tube rectangle around the answer
  tower, front orthographic camera (bench samples 00000, 00002, 00003);
* **pie** - the r3 cake (``review_chart_props.cake_scene``, bench 00001): a layer cake on
  a gold drum on a slate board, one slice per wedge frosted in the wedge colour with piped
  rosettes, cream-icing percentages and title, a cake server, red icing line tracing the
  answer slice, 18 deg tilted orthographic camera;
* **scatter** - the r3 corkboard (``review_chart_props.pins_scene``, bench 00004): a printed
  chart taped to a framed corkboard, each point a glossy map pin whose head sits on the
  printed point, red marker rectangle on the paper, 30 deg tilted orthographic camera.

Port class S (sample-specific): the eval built all three from the bench sample's source
raster (an ink mask of the printed labels and axes, recovered polygons, a per-sample label
table and asserts). Here everything comes from the task record: bars, wedges and points
from the parameters, and the print (title, axis names, tick labels, category and value
labels, axes, ticks, arrowheads) as Blender text and ink strokes laid out on the record's
label boxes (DejaVu metrics of the source layout); the cake's piped lettering is fitted to
the same boxes.

Deviations from the eval card (each recorded):

* **line charts have no eval design** (the five bench samples hold no line chart; 2,399 of
  10,000 training clips are lines). They use the scatter corkboard: one map pin per point
  and a taut blue string wound from needle to needle under the heads, the record's value
  labels printed above the points, the red marker square on the paper.
* **The pie prompt drops "rectangular"** (eval flag on 00001, owner-visible in r2): the
  source traces the answer wedge, never a rectangle, and so does the cake's red icing line.
* **The minimum bar stands at its value.** The source draws the minimum bar 24 px taller
  than its value (a zero-height guard), so when another bar is within 5 % of the range it
  is drawn shorter than the minimum and the "lowest" bar is visibly the wrong one; the
  record keeps the source geometry for G1 and flags those clips; the tower here is built
  to the value (its label moves down with it).
* **The title is printed whole and centred.** The source mis-centres it (per-title x) and
  long titles run off the left edge.
* **Matte frosting** (specular 0.08): the eval's glossy buttercream brought steelblue and
  skyblue slices within the verifier's same-paint chromaticity tolerance (probe
  ``g29-probe2``: 0.032 apart, identity control wrongly passed).
* **Line value labels 12 px higher** than the source's, so the pin heads do not cover them.
* **Pin heads 0.22 instead of 0.17** (scatter and line) so a pin spans more than the
  verifier's 24 px at 512^2.
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-29"
VERSION = "g29-v1"
CARD = "G-29-S1"
S = 12 / 1024
HEAD_R = 0.22
TITLE_MAX_W = 930.0
FROST_SPECULAR = 0.08
LINE_LABEL_LIFT = 12.0
PRINT_KINDS = ("label", "axis", "arrowhead")
PROMPT_RULES = {
    "bar": [
        (
            "The scene shows a bar chart.",
            "The scene shows a bar chart on a white poster propped upright on a wooden "
            "ledge, each bar a column of stacked coloured plastic bricks.",
        ),
        ("around the corresponding bar", "around the corresponding brick column"),
    ],
    "pie": [
        (
            "The scene shows a pie chart.",
            "The scene shows a pie chart made as a round cake on a dark slate board, each "
            "slice iced a different colour.",
        ),
        (
            "draw a red rectangular border around the corresponding segment",
            "draw a red border around the corresponding cake slice",
        ),
    ],
    "scatter": [
        (
            "The scene shows a scatter chart.",
            "The scene shows a scatter chart on a paper sheet taped to a corkboard, each "
            "point a blue push pin.",
        ),
        ("around the corresponding point", "around the corresponding pin"),
    ],
    "line": [
        (
            "The scene shows a line chart.",
            "The scene shows a line chart on a paper sheet taped to a corkboard, each point a "
            "blue push pin and the line a blue string running from pin to pin.",
        ),
        ("around the corresponding point", "around the corresponding pin"),
    ],
}


# ----------------------------------------------------------------------------- helpers
def xy(q) -> tuple[float, float]:
    """Canvas px -> world (x, y) on the 12-unit chart plane (eval ``review_objects.xy``)."""
    return ((q[0] - 512) * S, (512 - q[1]) * S)


def reveal_frame(rec: TaskRecord) -> int:
    """First 0-based frame on which the answer mark exists."""
    return next(f for f, s in enumerate(rec.entity("mark").track) if s.get("visible", True))


def set_timeline(ob, rec: TaskRecord, api) -> None:
    """Visibility of a mark object, keyed on every frame from the record's mark track."""
    for f, s in enumerate(rec.entity("mark").track):
        api.set_visible(ob, bool(s.get("visible", True)), f + 1)


def _bbox_world(ob) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pts = [ob.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def fit_text(ob, box_px, to_world, axes: tuple[int, int]) -> None:
    """Scale and move a FONT object so its world extent fills the canvas box ``box_px``.

    ``to_world`` maps a canvas point to a world point on the print plane; ``axes`` are the
    two world axes the plane spans (x, y) or (x, z). Width and height are matched by one
    uniform scale (the smaller ratio), the box centres made to coincide.
    """
    x0, y0, x1, y1 = box_px
    a, b_ = Vector(to_world((x0, y0))), Vector(to_world((x1, y1)))
    tw, th = abs(b_[axes[0]] - a[axes[0]]), abs(b_[axes[1]] - a[axes[1]])
    centre = (a + b_) / 2
    for _ in range(3):
        lo, hi = _bbox_world(ob)
        w, h = hi[axes[0]] - lo[axes[0]], hi[axes[1]] - lo[axes[1]]
        ob.data.size *= min(tw / max(w, 1e-6), th / max(h, 1e-6))
    lo, hi = _bbox_world(ob)
    for i in axes:
        ob.location[i] += centre[i] - (lo[i] + hi[i]) / 2


def print_layer(rec: TaskRecord, to_world, plane: str, mat, *, skip=(), shift=None) -> list:
    """Print the record's static ink (text, axes, ticks, arrowheads) onto a flat surface.

    ``to_world(q)`` maps canvas px to a world point on the print surface; ``plane`` is "XY"
    (lying flat) or "XZ" (upright, facing -y). ``skip`` names entity ids left unprinted;
    ``shift`` maps an entity id to a canvas (dx, dy) applied before printing.
    """
    import render_designs as b

    axes = (0, 1) if plane == "XY" else (0, 2)
    made = []
    for e in rec.entities:
        if e.role != "static" or e.kind not in PRINT_KINDS or e.id in skip:
            continue
        dx, dy = (shift or {}).get(e.id, (0.0, 0.0))
        s0 = e.track[0]
        if e.geom.type == "text":
            x0, y0, x1, y1 = e.geom.params["bbox"]
            box = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
            if e.id == "title":
                box = title_box(box)
            ob = b.text(f"Printed {e.id}", e.geom.params["text"], to_world(
                ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)), 0.3, mat, plane=plane)  # fmt: skip
            fit_text(ob, box, to_world, axes)
            made.append(ob)
        elif e.geom.type == "segment":
            L, w = e.geom.params["length"], e.geom.params["width"]
            a = math.radians(s0["angle"])
            p0 = (s0["x"] + dx, s0["y"] + dy)
            p1 = (p0[0] + L * math.cos(a), p0[1] - L * math.sin(a))
            made.append(_stroke(f"Printed {e.id}", p0, p1, w, to_world, plane, mat))
        elif e.geom.type == "poly":
            pts = [to_world((s0["x"] + px + dx, s0["y"] + py + dy))
                   for px, py in e.geom.params["points"]]  # fmt: skip
            made.append(b.mesh(f"Printed {e.id}", pts, [tuple(range(len(pts)))], mat))
    return made


def _stroke(name, p0, p1, width_px, to_world, plane, mat):
    """A flat ink line between two canvas points, ``width_px`` wide."""
    import render_designs as b

    a, c = Vector(to_world(p0)), Vector(to_world(p1))
    d = c - a
    n = Vector((0, 0, 1)) if plane == "XY" else Vector((0, -1, 0))
    side = d.cross(n).normalized() * (width_px * S / 2)
    verts = [a - side, c - side, c + side, a + side]
    return b.mesh(name, [tuple(v) for v in verts], [(0, 1, 2, 3)], mat)


def title_box(box) -> tuple[float, float, float, float]:
    """The title printed whole and centred, at most ``TITLE_MAX_W`` px wide.

    The source mis-centres the title and long titles run off the canvas edge.
    """
    x0, y0, x1, y1 = box
    k = min(1.0, TITLE_MAX_W / (x1 - x0))
    half_w, half_h, cy = (x1 - x0) * k / 2, (y1 - y0) * k / 2, (y0 + y1) / 2
    return (512 - half_w, cy - half_h, 512 + half_w, cy + half_h)


def data_of(rec: TaskRecord) -> list[dict]:
    """Per-item chart data (index order) stored by the adapter."""
    return rec.scene["data"]


# --------------------------------------------------------------------------------- bar
def bar_true_tops(rec: TaskRecord) -> dict[int, float]:
    """Canvas y of each bar's top at its value (the minimum bar without the source guard)."""
    return {d["index"]: d["true_top"] for d in data_of(rec)}


def bar_scene_input(rec: TaskRecord) -> dict:
    """The eval ``chart_scene`` input for a bar record."""
    tops = bar_true_tops(rec)
    objects = []
    for d in data_of(rec):
        x0, _, x1, y1 = d["bbox"]
        top = tops[d["index"]]
        objects.append({
            "center": [(x0 + x1) / 2, (top + y1) / 2],
            "bbox": [x0, top, x1 - x0, y1 - top],
            "rgb": d["color"],
        })  # fmt: skip
    bx, by, bw, bh = objects[rec.answer["target_index"]]["bbox"]
    half = rec.entity("mark").geom.params["width"] / 2
    contour = [[bx - half, by - half], [bx + bw + half, by - half],
               [bx + bw + half, by + bh + half], [bx - half, by + bh + half]]  # fmt: skip
    rev = reveal_frame(rec)
    return {
        "chart_type": "bar",
        "objects": objects,
        "annotation": [[contour] if f >= rev else [] for f in range(rec.frames)],
    }


def bar_extras(rec: TaskRecord, m, api) -> None:
    """Replacement for the eval ``chart_print``: the print from data, not a source raster."""
    import render_designs as b

    ink = b.mat("Printed chart ink", (15, 18, 20), 0.8)
    tops = bar_true_tops(rec)
    shift = {}
    for d in data_of(rec):
        dy = tops[d["index"]] - d["bbox"][1]
        if dy:
            shift[f"value_{d['index']}"] = (0.0, dy)

    def to_world(q):
        x, y = xy(q)
        return (x, -0.65, y)

    print_layer(rec, to_world, "XZ", ink, shift=shift)


# --------------------------------------------------------------------------------- pie
def cake_scene(rec: TaskRecord, m, api):
    """The eval r3 cake (``review_chart_props.cake_scene``) built from the record's wedges."""
    import numpy as np
    import render_designs as b
    import review_chart_props as C
    from review_objects import table

    C._colour_true_film()
    C._key_light(1.6, 42, -40)
    cxp, cyp = rec.scene["pie_center"]
    cx, cy = xy((cxp, cyp))
    R = rec.scene["pie_radius"] * S
    table(m)
    slate = C._material("Slate serving board", (38, 40, 44), 0.62, bump=0.25, bump_scale=3)
    b.box("Slate serving board", (0, 0, 0.06), (12.4, 12.4, 0.12), slate, bevel=0.05)
    top = 0.12
    drum = C._material("Gold foil cake drum", (206, 164, 86), 0.32, metal=0.85, bump=0.1,
                       bump_scale=40)  # fmt: skip
    b.cyl("Gold foil cake drum", (cx, cy, top + 0.015), R + 0.32, 0.03, drum, vertices=128)
    base = top + 0.03
    sponge = C._material("Vanilla sponge crumb", (231, 196, 128), 0.85, bump=0.6, bump_scale=60)
    cake_top = base + 0.95
    slices = {}
    for d in data_of(rec):
        k = d["index"]
        a0w, a1w = 90.0 - d["angles"][1], 90.0 - d["angles"][0]  # world deg, ccw from +x
        rgb = tuple(d["color"])
        frost = C._material(f"Buttercream {rgb}", rgb, 0.45, rings=(cx, cy))
        # Matte sheen (probe g29-probe2): the eval's glossy frosting reflected the warm
        # softbox and pulled steelblue to within 0.032 chromaticity of skyblue, under the
        # verifier's same-paint tolerance; the identity control then passed wrongly.
        frost.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = (
            FROST_SPECULAR
        )
        filling = C._material(f"Buttercream filling {rgb}", rgb, 0.5, sss=0.1)
        pts = C._wedge_pts(cx, cy, R, a0w, a1w, gap=0.03)
        inner = C._wedge_pts(cx, cy, R - 0.06, a0w, a1w, gap=0.03)
        obs = []
        z = base
        for label, height, mat_ in (
            ("sponge", 0.30, sponge), ("filling", 0.07, filling),
            ("sponge", 0.30, sponge), ("filling", 0.07, filling),
        ):  # fmt: skip
            obs.append(C._prism(f"Cake slice {k} {label}", inner, z, z + height, mat_))
            z += height
        topo = C._prism(f"Cake slice {k} frosting top", pts, z, cake_top, frost)
        ring = pts[1:] + [
            (cx + (R - 0.06) * (px - cx) / R, cy + (R - 0.06) * (py - cy) / R)
            for px, py in pts[1:][::-1]
        ]
        side = C._prism(f"Cake slice {k} frosting side", ring, base, z, frost)
        obs += [topo, side]
        rr = R - 0.2
        n = max(3, int(math.radians(a1w - a0w) * rr / 0.2))
        for t in np.linspace(a0w + 2.6, a1w - 2.6, n):
            obs.append(b.sphere(
                f"Cake slice {k} piped rosette",
                (cx + rr * math.cos(math.radians(t)), cy + rr * math.sin(math.radians(t)),
                 cake_top + 0.02), 0.1, frost, scale=(1, 1, 0.75),
            ))  # fmt: skip
        nb = max(3, int(math.radians(a1w - a0w) * (R + 0.03) / 0.19))
        for t in np.linspace(a0w + 1.5, a1w - 1.5, nb):
            obs.append(b.sphere(
                f"Cake slice {k} base border",
                (cx + (R + 0.03) * math.cos(math.radians(t)),
                 cy + (R + 0.03) * math.sin(math.radians(t)), base + 0.07),
                0.095, frost, scale=(1, 1, 0.8),
            ))  # fmt: skip
        slices[k] = dict(objects=obs, top=topo, a0w=a0w, a1w=a1w)
    cream = C._material("Cream-white piping icing", (252, 248, 236), 0.38, bump=0.12,
                        bump_scale=30, emission=0.35)  # fmt: skip
    lettering = []
    for d in data_of(rec):
        e = rec.entity(f"value_{d['index']}")
        x0, y0, x1, y1 = e.geom.params["bbox"]
        _, rep = C._piped_text(f"Piped slice label {d['index']}", e.geom.params["text"],
                               [x0, y0, x1 - x0, y1 - y0], cake_top + 0.005, cream)  # fmt: skip
        lettering.append(rep)
    e = rec.entity("title")
    x0, y0, x1, y1 = title_box(e.geom.params["bbox"])
    _, rep = C._piped_text("Piped title", e.geom.params["text"], [x0, y0, x1 - x0, y1 - y0],
                           top + 0.002, cream)  # fmt: skip
    lettering.append(rep)
    silver = C._material("Stainless cake server", (168, 170, 175), 0.38, metal=1.0)
    blade = b.box("Cake server blade", (4.35, -5.45, top + 0.012), (1.5, 0.62, 0.02), silver,
                  bevel=0.01)  # fmt: skip
    blade.rotation_euler.z = math.radians(8)
    handle = C._material("Walnut server handle", (92, 60, 38), 0.5)
    ob = b.box("Cake server handle", (2.55, -5.66, top + 0.07), (1.9, 0.24, 0.14), handle,
               bevel=0.06)  # fmt: skip
    ob.rotation_euler.z = math.radians(8)
    ob = b.box("Cake server neck", (3.5, -5.55, top + 0.04), (0.35, 0.1, 0.05), silver,
               bevel=0.02)  # fmt: skip
    ob.rotation_euler.z = math.radians(8)
    ans = slices[rec.answer["target_index"]]
    outline = C._wedge_pts(cx, cy, R + 0.01, ans["a0w"], ans["a1w"], gap=0.0, step=0.5)
    red = C._material("Red piping icing", (225, 8, 10), 0.3, emission=0.25)
    path = [(px, py, cake_top + 0.045) for px, py in outline + outline[:1]]
    line = b.tube("Red icing answer outline", path, 0.08, red)
    set_timeline(line, rec, api)
    mid = math.radians((ans["a0w"] + ans["a1w"]) / 2)
    audit = dict(
        camera_spec=dict(
            location=(0.0, 0.15 - 30 * math.sin(math.radians(18)),
                      0.6 + 30 * math.cos(math.radians(18))),
            target=(0.0, 0.15, 0.6), projection="ORTHO", ortho_scale=12.2,
        ),  # fmt: skip
        camera_tilt_deg=18.0,
        piped_lettering=lettering,
        scene_revision="g29-train-cake",
        _parts=dict(
            slices={k: v["objects"] for k, v in slices.items()},
            identity={k: [v["top"]] for k, v in slices.items()},
            slice_anchor={
                k: (cx + 0.55 * R * math.cos(math.radians((v["a0w"] + v["a1w"]) / 2)),
                    cy + 0.55 * R * math.sin(math.radians((v["a0w"] + v["a1w"]) / 2)), cake_top)
                for k, v in slices.items()
            },  # fmt: skip
            mark=[line],
            mark_anchor=(cx + (R + 0.01) * math.cos(mid), cy + (R + 0.01) * math.sin(mid),
                         cake_top + 0.045),  # fmt: skip
        ),
    )
    return (-6.25, -6.25, 6.25, 6.25, 1.1), audit, "art_studio_2k.hdr", 0.65


# ---------------------------------------------------------------------- scatter / line
def pins_scene(rec: TaskRecord, m, api):
    """The eval r3 corkboard (``review_chart_props.pins_scene``) from the record; also lines."""
    import render_designs as b
    import review_chart_props as C

    chart = rec.scene["chart_type"]
    tilt = math.radians(30.0)
    b.box("Maple workbench", (0, 0, -0.2), (34, 34, 0.4), m["maple"], bevel=0.06)
    wood = C._material("Oak board frame", (132, 92, 56), 0.55, bump=0.3, bump_scale=6)
    cork = C._material("Corkboard", (184, 138, 92), 0.9, bump=0.9, bump_scale=120,
                       speckle=((120, 82, 50), 90))  # fmt: skip
    b.box("Corkboard", (0, 0, 0.2), (12.9, 12.9, 0.4), cork, bevel=0.02)
    for sx, sy, w_, h_ in ((0, 6.62, 13.6, 0.36), (0, -6.62, 13.6, 0.36),
                           (6.62, 0, 0.36, 13.6), (-6.62, 0, 0.36, 13.6)):  # fmt: skip
        b.box("Oak board frame", (sx, sy, 0.24), (w_, h_, 0.48), wood, bevel=0.04)
    paper_z = 0.4 + 0.004
    paper = C._material("Printed chart paper", (246, 245, 240), 0.8, bump=0.05, bump_scale=200)
    b.box("Printed chart paper", (0, 0, 0.402), (12.0, 12.0, 0.004), paper, bevel=0)
    ink = C._material("Printed chart ink", (8, 8, 10), 0.7)

    def on_paper(q):
        x, y = xy(q)
        return (x, y, paper_z + 0.0015)

    # Line value labels sit 12 px higher than the source's, clear of the (larger) pin heads.
    lift = {f"value_{d['index']}": (0.0, -LINE_LABEL_LIFT) for d in data_of(rec)}
    print_layer(rec, on_paper, "XY", ink, shift=lift if chart == "line" else None)
    tape = C._material("Masking tape", (226, 212, 170), 0.7)
    for tx, ty in ((-6.02, 6.02), (6.02, 6.02), (-6.02, -6.02), (6.02, -6.02)):
        ob = b.box("Masking tape corner", (tx, ty, paper_z + 0.002), (0.62, 0.24, 0.004), tape,
                   bevel=0)  # fmt: skip
        ob.rotation_euler.z = math.radians(45 if tx * ty > 0 else -45)

    steel = C._material("Pin needle steel", (120, 123, 130), 0.28, metal=1.0)
    needle_r, head_z = 0.03, 0.72
    lean = head_z * math.tan(tilt)
    hole = C._material("Pierced paper shadow", (70, 64, 58), 0.9)
    pins, heads, tips = {}, {}, {}
    for d in data_of(rec):
        k = d["index"]
        x, y = xy(d["center"])
        head = C._material(f"Map pin head {tuple(d['color'])}", d["color"], 0.18, coat=1.0)
        nd = b.cyl(f"Map pin needle {k}", (x, y - lean, paper_z + (head_z - 0.25) / 2), needle_r,
                   head_z + 0.25, steel, vertices=16)  # fmt: skip
        b.cyl(f"Map pin needle hole {k}", (x, y - lean, paper_z + 0.004), needle_r * 1.8, 0.008,
              hole, vertices=16)  # fmt: skip
        hd = b.sphere(f"Map pin head {k}", (x, y - lean, paper_z + head_z), HEAD_R, head)
        pins[k], heads[k] = [hd, nd], [hd]
        tips[k] = (x, y - lean, paper_z + head_z)
    if chart == "line":
        # A taut blue string wound from needle to needle just under the heads.
        string = C._material("Blue cotton string", tuple(data_of(rec)[0]["color"]), 0.85)
        zs = paper_z + head_z - HEAD_R - 0.06
        pts = [(tips[d["index"]][0], tips[d["index"]][1], zs) for d in data_of(rec)]
        b.tube("Blue string line", pts, 0.035, string)

    red = C._material("Red marker ink", (210, 16, 20), 0.55, emission=0.1)
    mark = rec.entity("mark")
    s0 = mark.track[0]
    xs = [s0["x"] + p[0] for p in mark.geom.params["points"]]
    ys = [s0["y"] + p[1] for p in mark.geom.params["points"]]
    (wx0, wy1), (wx1, wy0) = xy((min(xs), min(ys))), xy((max(xs), max(ys)))
    t = 0.05
    parts = []
    for cxy, size in (
        (((wx0 + wx1) / 2, wy1), (wx1 - wx0 + t, t)),
        (((wx0 + wx1) / 2, wy0), (wx1 - wx0 + t, t)),
        ((wx0, (wy0 + wy1) / 2), (t, wy1 - wy0 + t)),
        ((wx1, (wy0 + wy1) / 2), (t, wy1 - wy0 + t)),
    ):
        ob = b.box("Red marker rectangle", (*cxy, paper_z + 0.0025), (*size, 0.002), red, bevel=0)
        set_timeline(ob, rec, api)
        parts.append(ob)
    target = (0.0, xy((512, 452))[1], paper_z)
    loc = (0.0, target[1] - 30 * math.sin(tilt), paper_z + 30 * math.cos(tilt))
    C._colour_true_film()
    C._key_light(2.0, 50, -35)
    audit = dict(
        camera_spec=dict(location=loc, target=target, projection="ORTHO", ortho_scale=12.4),
        camera_tilt_deg=30.0,
        scene_revision=f"g29-train-{chart}-pins",
        _parts=dict(
            pins=pins, identity=heads, pin_anchor=tips, mark=parts,
            # the far edge of the marker rectangle, on the paper (clear of the pin)
            mark_anchor=((wx0 + wx1) / 2, wy1, paper_z + 0.0025),
        ),  # fmt: skip
    )
    return (-6.25, -6.25, 6.25, 6.25, 1.0), audit, "art_studio_2k.hdr", 0.65


# ------------------------------------------------------------------------------ build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import render_any as ra
    import review_dynamics as RD

    chart = rec.scene["chart_type"]
    c = review.card(CARD)
    P = {"family": rec.family, "sample": f"train-{rec.clip_id}", "frames": rec.frames,
         "fps": rec.fps, "source_prompt": rec.prompt, "source_sha256": ""}  # fmt: skip
    saved_print = RD.chart_print
    saved_builder = RD.BUILDERS["physical_charts"]
    if chart == "bar":
        P.update(bar_scene_input(rec))
        RD.chart_print = lambda P_, z, front=False: bar_extras(rec, None, ra)
    elif chart == "pie":
        RD.BUILDERS["physical_charts"] = lambda P_, m, api: cake_scene(rec, m, api)
    else:
        RD.BUILDERS["physical_charts"] = lambda P_, m, api: pins_scene(rec, m, api)
    try:
        cam, audit = review.build(P, c)
    finally:
        RD.chart_print = saved_print
        RD.BUILDERS["physical_charts"] = saved_builder
    bpy.context.view_layer.update()

    data = data_of(rec)
    items = {d["index"]: e for d in data for e in rec.entities
             if e.role == "task" and e.attrs.get("index") == d["index"]}  # fmt: skip
    parts = audit.pop("_parts", {})
    entity_objects: dict[str, list] = {}
    identity: dict[str, list] = {}
    anchors = {}
    if chart == "bar":
        towers = _bar_towers(rec)
        for k, e in items.items():
            entity_objects[e.id] = towers[k]["objects"]
            identity[e.id] = towers[k]["bricks"]
            anchors[e.id] = _const(towers[k]["anchor"])
        marks = [o for o in bpy.data.objects if o.name.startswith("Red chart target rectangle")]
        d = data[rec.answer["target_index"]]
        x0, _, x1, _ = d["bbox"]
        half = rec.entity("mark").geom.params["width"] / 2
        top = d["true_top"] - half
        wx, wz = xy(((x0 + x1) / 2, top))
        mark_anchor = (wx, -0.70, wz)
    elif chart == "pie":
        for k, e in items.items():
            entity_objects[e.id] = parts["slices"][k]
            identity[e.id] = parts["identity"][k]
            anchors[e.id] = _const(parts["slice_anchor"][k])
        marks, mark_anchor = parts["mark"], parts["mark_anchor"]
    else:
        for k, e in items.items():
            entity_objects[e.id] = parts["pins"][k]
            identity[e.id] = parts["identity"][k]
            anchors[e.id] = _const(parts["pin_anchor"][k])
        marks, mark_anchor = parts["mark"], parts["mark_anchor"]
    entity_objects["mark"] = marks
    anchors["mark"] = _const(mark_anchor)
    rev = reveal_frame(rec)
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES[chart]),
        identity_objects=identity,
        audit={
            **{k: v for k, v in audit.items() if k in (
                "camera_tilt_deg", "camera_plane", "scene_revision", "piped_lettering", "hdri")},
            "card": CARD,
            "chart_type": chart,
            "identity_entities": list(identity),
            "view_transform": bpy.context.scene.view_settings.view_transform,
        },  # fmt: skip
        state_key=lambda f: "marked" if f >= rev else "plain",
    )


def _const(p):
    p = tuple(float(v) for v in p)
    return lambda f: p


def _bar_towers(rec: TaskRecord) -> dict[int, dict]:
    """The eval builder's brick towers, grouped per bar by x position."""
    data = data_of(rec)
    tops = bar_true_tops(rec)
    centres = {d["index"]: xy(((d["bbox"][0] + d["bbox"][2]) / 2, 0))[0] for d in data}
    out = {k: {"objects": [], "bricks": []} for k in centres}
    names = ("Stacked LEGO chart brick", "LEGO stud", "Tower support shelf")
    for ob in bpy.data.objects:
        if not ob.name.startswith(names):
            continue
        k = min(centres, key=lambda i: abs(centres[i] - ob.location.x))
        out[k]["objects"].append(ob)
        if ob.name.startswith("Stacked LEGO chart brick"):
            out[k]["bricks"].append(ob)
    for d in data:
        k = d["index"]
        y1 = d["bbox"][3]
        _, z = xy((0, (tops[k] + y1) / 2))
        out[k]["anchor"] = (centres[k], -0.276, z)
    return out
