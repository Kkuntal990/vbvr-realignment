"""G-27 training design (new, no eval design): a printed report table on an office clipboard.

Concept selection (plan 6.3; owner seed "printed table on a desk"). The task is static: a
table of numbers, a row or column named by the prompt, and a red rectangle that appears
on frame 24 around the cell holding that row's / column's max or min. What must survive
the natural staging is the printed text itself: the row and column labels the prompt
names ("LG", "Beijing", "Apr") are the instruction (CLAUDE.md, v5 G-27 note), and every
value must be readable.

1. **Report sheet on a clipboard on an office desk (chosen).** A landscape letter sheet
   with the table printed on it, held by the steel clip of a hardboard clipboard lying on
   a walnut desk; a desk calculator, a stapler, a coffee mug and a capped red felt-tip
   marker sit around it. Paper carries print exactly and flat, so every label and value
   stays legible and in the source layout; the red border is red felt-tip ink on the
   paper, the one physical way a highlight rectangle appears on a printed table. Nothing
   has to move. Chosen.
2. Shop letter board (black felt with push-in white plastic letters). Rejected: a letter
   board has one fixed character grid and no ruled cells, shaded headers or diagonal; long
   headers ("Galaxy S24") do not fit a cell, and nothing on it can carry a red border.
3. Open ledger book on an accountant's desk. Rejected: the page curvature towards the
   gutter foreshortens one or two of the four columns and the spine shades the middle
   column, so values near the gutter are the least legible - exactly where a target can be.

Sibling distinction: G-29 (In-Domain) is a white poster on a ledge with LEGO-brick bars, a
frosted layer cake and map pins on a corkboard; G-30 (new) is ribbons and bows at a
gift-wrapping counter. Here: hardboard clipboard, printed sheet, office desk props.
Separation rule: checked against all 50 Out-of-Domain cards; none uses a clipboard,
report sheet or office desk (nearest: G-247 chalk characters on a blackboard, G-160 parcel
scale displays, G-240 leather on a cutting mat) - no environment + kit reuse.

Layout follows the record (canvas px, mapped to the desk at ``S`` units per px): cell
borders, header shading, the Total label cell, the corner diagonal, the column category
above the data columns and the row category printed vertically at the left. Deviations
from the source drawing (each for legibility at 512^2, none changes the task):

* **No title.** The source title ("2026 Outlet Sales Report by Brand") is not a parameter
  and its wording varies; nothing is printed there (the v8 prompt names the table type).
* **Headers fitted inside their cells.** The source prints column headers at 38 px and
  lets long ones run into the next cell ("Samsung" over "Huawei"); here each header is
  scaled to 92 % of its cell width, and a two-word header that would drop below
  ``MIN_HEADER_PX`` is set on two lines ("Galaxy / S24").
* **Row labels 1.2x** (source 32 px), capped at 92 % of the label column.
* Text is Blender's built-in sans font at regular weight (the source is DejaVu Sans Bold;
  a curve offset to embolden it broke the 6s and Ms in g27-probe1); sizes are fitted to the
  record's ink boxes, which the adapter measures (Blender has no PIL and no DejaVu).

Verification: every value cell is a task entity whose mask is the printed number plus its
own paper cell (a lone digit spans under the verifier's 24 px), anchored at the cell
centre on the paper; the mark is the four felt-tip strokes, anchored on the top stroke.
Colour is not task state here (all values are black ink), so no identity entities.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
import stage as st
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-27"
VERSION = "g27-v2"
S = 12 / 1024  # world units per canvas px (the eval chart scale)
EXPOSURE_EV = -1.0
MIN_HEADER_PX = 30.0  # smallest column-header size (canvas px) before splitting two words
ROW_LABEL_SCALE = 1.2
CELL_FILL = 0.92
PAPER_Z = 0.16  # paper top above the desk
PROMPT_RULES = [
    ("The scene shows ", "On an office desk, a clipboard holds "),
    (" table.", " table printed on a sheet of paper."),
]


class Mapper:
    """Canvas px -> world XY on the paper, the printed content centred on the origin."""

    def __init__(self, rec: TaskRecord) -> None:
        top, bottom = rec.scene["table_top"], rec.scene["table_bottom"]
        self.uc = 485.0
        self.vc = (top - 56 + bottom) / 2

    def __call__(self, u: float, v: float, z: float = PAPER_Z) -> tuple[float, float, float]:
        return ((u - self.uc) * S, (self.vc - v) * S, z)


def quad(name: str, p: Mapper, u0: float, v0: float, u1: float, v1: float, z: float, mat):
    """A flat rectangle on the paper between canvas corners."""
    a, c = p(u0, v0, z), p(u1, v1, z)
    verts = [(a[0], a[1], z), (c[0], a[1], z), (c[0], c[1], z), (a[0], c[1], z)]
    return b.mesh(name, verts, [(0, 1, 2, 3)], mat)


def stroke(name: str, p: Mapper, a: tuple, c: tuple, width_px: float, z: float, mat):
    """A flat ink line between two canvas points, ``width_px`` wide."""
    pa, pc = Vector(p(*a, z)), Vector(p(*c, z))
    d = pc - pa
    side = d.cross(Vector((0, 0, 1))).normalized() * (width_px * S / 2)
    verts = [tuple(v) for v in (pa - side, pc - side, pc + side, pa + side)]
    return b.mesh(name, verts, [(0, 1, 2, 3)], mat)


def _bbox_world(ob) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pts = [ob.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector([min(q[i] for q in pts) for i in range(3)])
    hi = Vector([max(q[i] for q in pts) for i in range(3)])
    return lo, hi


def print_text(name: str, body: str, box_world: tuple, mat, rotate: bool = False):
    """Print ``body`` flat on the paper, fitted (uniform scale) into a world XY box."""
    x0, y0, x1, y1, z = box_world
    ob = b.text(name, body, ((x0 + x1) / 2, (y0 + y1) / 2, z), 0.3, mat)
    ob.data.align_y = "CENTER"
    if rotate:
        ob.rotation_euler.z = math.pi / 2
    tw, th = abs(x1 - x0), abs(y1 - y0)
    for _ in range(3):
        lo, hi = _bbox_world(ob)
        w, h = hi.x - lo.x, hi.y - lo.y
        ob.data.size *= min(tw / max(w, 1e-6), th / max(h, 1e-6))
    lo, hi = _bbox_world(ob)
    ob.location.x += (x0 + x1) / 2 - (lo.x + hi.x) / 2
    ob.location.y += (y0 + y1) / 2 - (lo.y + hi.y) / 2
    return ob


def ink_box(p: Mapper, bbox: list, z: float, scale: float = 1.0, max_w: float | None = None):
    """World box of a record ink box (canvas px), scaled about its centre, width-capped."""
    u0, v0, u1, v1 = bbox
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    w, h = (u1 - u0) * scale, (v1 - v0) * scale
    if max_w is not None and w > max_w:
        h *= max_w / w
        w = max_w
    a, c = p(cu - w / 2, cv - h / 2, z), p(cu + w / 2, cv + h / 2, z)
    return (a[0], c[1], c[0], a[1], z)


def header_body(body: str, ink_w: float, size: float, cell_w: float) -> tuple[str, float]:
    """Column header text and its printed size: one line fitted, or two lines.

    ``ink_w`` is the record's ink width at the source size (no font metrics in Blender).
    """
    fit = size * min(1.0, CELL_FILL * cell_w / max(ink_w, 1.0))
    if fit < MIN_HEADER_PX and " " in body:
        return body.replace(" ", "\n", 1), size
    return body, fit


def clipboard(p: Mapper, m: dict) -> None:
    """Hardboard clipboard with a steel spring clip, lying on the desk."""
    board = st.a.surface("Clipboard hardboard", (112, 74, 44), 0.75, 60, 0.02)
    cx, cy, _ = p(485, p.vc - 20)
    b.box("Clipboard hardboard", (cx, cy, 0.06), ((1034 + 64) * S, 900 * S, 0.12), board,
          bevel=0.05)  # fmt: skip
    clip_y = p(485, p.vc - 452)[1]
    b.box("Clipboard clip base plate", (cx, clip_y, 0.15), (2.9, 0.62, 0.06), m["steel"],
          bevel=0.03)  # fmt: skip
    b.cyl("Clipboard clip hinge roll", (cx, clip_y + 0.08, 0.24), 0.11, 2.6, m["chrome"], axis="X")
    lever = [(cx - 1.2, clip_y + 0.1, 0.26), (cx - 1.2, clip_y + 0.55, 0.55),
             (cx + 1.2, clip_y + 0.55, 0.55), (cx + 1.2, clip_y + 0.1, 0.26)]  # fmt: skip
    b.tube("Clipboard clip wire lever", lever, 0.045, m["chrome"])
    jaw_y = p(485, p.vc - 398)[1]
    b.box("Clipboard clip jaw", (cx, jaw_y, PAPER_Z + 0.04), (2.4, 0.5, 0.05), m["steel"],
          bevel=0.02)  # fmt: skip
    for dx in (-1.1, 1.1):
        b.cyl("Clipboard clip rivet", (cx + dx, clip_y - 0.12, 0.19), 0.07, 0.04, m["chrome"])
    for dx in (-0.9, 0.9):
        b.cyl("Clipboard clip rubber foot", (cx + dx, jaw_y - 0.12, PAPER_Z + 0.07), 0.08, 0.05,
              m["black"])  # fmt: skip


def props(p: Mapper, m: dict, rng) -> None:
    """Office context round the clipboard: stapler, calculator and mug on the desk beyond its
    top edge (the oblique camera shows most desk there), a red felt-tip on the sheet's bottom
    margin. None touches the printed table."""
    top_y = p(485, p.vc - 470)[1]  # board's far edge (world y)
    # Stapler, far left.
    sx, sy = -4.6 + rng.uniform(-0.2, 0.2), top_y + 1.4
    enamel = b.mat("Stapler black enamel", (34, 34, 38), 0.4, 0.3)
    base = b.box("Stapler base", (sx, sy, 0.08), (4.6, 0.95, 0.16), enamel, bevel=0.05)
    arm = b.box("Stapler top arm", (sx + 0.15, sy, 0.34), (4.2, 0.78, 0.3), enamel, bevel=0.1)
    hinge = b.cyl("Stapler hinge pin", (sx - 2.05, sy, 0.3), 0.12, 1.0, m["chrome"], axis="Y")
    for ob in (base, arm, hinge):
        ob.rotation_euler.z = math.radians(8)
    # Desk calculator, far right of centre (keys carry no legends).
    cx, cy = 1.9, top_y + 1.95
    body = b.mat("Calculator grey plastic", (70, 72, 76), 0.6)
    calc = b.box("Desk calculator body", (cx, cy, 0.14), (3.0, 2.6, 0.28), body, bevel=0.08)
    disp = b.mat("Calculator blank LCD", (110, 122, 104), 0.35)
    b.box("Desk calculator display", (cx, cy + 0.85, 0.29), (2.4, 0.55, 0.03), disp, bevel=0.01)
    key = b.mat("Calculator key", (210, 210, 204), 0.5)
    keys = []
    for r in range(3):
        for c in range(5):
            keys.append(b.box("Desk calculator key", (cx - 1.12 + 0.56 * c, cy + 0.2 - 0.5 * r,
                              0.31), (0.42, 0.36, 0.07), key, bevel=0.02))  # fmt: skip
    for ob in (calc, *keys):
        ob.rotation_euler.z = math.radians(-6)
    # Coffee mug, far right.
    mx, my = 5.6, top_y + 1.6
    glaze = b.mat("Mug glaze", (226, 222, 212), 0.3)
    b.cyl("Coffee mug body", (mx, my, 1.0), 1.0, 2.0, glaze, vertices=48)
    b.cyl("Coffee in mug", (mx, my, 1.86), 0.9, 0.04, b.mat("Coffee", (52, 30, 18), 0.15))
    b.torus("Coffee mug handle", (mx + 1.05, my, 1.0), 0.48, 0.12, glaze, axis="Y")
    # Red felt-tip marker (capped) lying on the sheet's bottom margin, right.
    ry = p(485, p.vc + 405)[1] + 0.42
    barrel = b.mat("Marker barrel", (236, 234, 228), 0.45)
    capm = b.mat("Marker cap red", (196, 26, 30), 0.4)
    z = PAPER_Z + 0.2
    for name, x, length, rad, mat in (("Marker barrel", 2.8, 3.0, 0.18, barrel),
                                      ("Marker cap", 4.85, 1.2, 0.2, capm),
                                      ("Marker end plug", 1.2, 0.2, 0.15, capm)):  # fmt: skip
        b.cyl(name, (x, ry, z), rad, length, mat, axis="X")
    b.box("Marker cap clip", (4.8, ry, z + 0.22), (1.0, 0.09, 0.05), capm, bevel=0.01)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: C901
    """Build the clipboard scene for one record."""
    rng = ctx.rng("g27")
    m = st.mats()
    p = Mapper(rec)
    sc = rec.scene
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV

    desk = b.pbr("Wood051", (70, 48, 34), 0.22)
    b.box("Walnut office desk", (0, 0, -0.2), (60, 60, 0.4), desk, bevel=0.0)
    clipboard(p, m)
    paper = b.pbr("Paper001", (238, 236, 230), 1.5)
    cx, cy, _ = p(485, p.vc)
    b.box("Report sheet", (cx, cy, PAPER_Z - 0.01), (1050 * S, 810 * S, 0.02), paper, bevel=0.0)
    z_fill, z_line = PAPER_Z + 0.001, PAPER_Z + 0.002
    z_ink, z_mark = PAPER_Z + 0.003, PAPER_Z + 0.004
    fill = b.mat("Printed header shading", (222, 223, 219), 0.9)
    total_fill = b.mat("Printed Total shading", (198, 199, 195), 0.9)
    grid = b.mat("Printed grid rule", (150, 152, 148), 0.9)
    ink = b.mat("Printed black ink", (16, 16, 18), 0.8)
    grey_ink = b.mat("Printed grey ink", (88, 88, 86), 0.8)
    red = b.mat("Red felt-tip ink", (205, 18, 24), 0.75)

    top = sc["table_top"]
    xs = sc["col_x"]
    cells: dict[str, object] = {}
    for k, fl in enumerate(sc["fills"]):
        mat = fill if k == 0 else total_fill
        verts = [p(u, v, z_fill) for u, v in fl["points"]]
        b.mesh(f"Printed shading {k}", verts, [tuple(range(len(verts)))], mat)
    # Paper cells of the values (part of each value's task entity, same paper).
    for key, (u0, v0, u1, v1) in sc["cells"].items():
        cells[key] = quad(f"Report cell {key}", p, u0 + 1, v0 + 1, u1 - 1, v1 - 1,
                          PAPER_Z + 0.0005, paper)  # fmt: skip
    for e in rec.entities:
        if e.kind != "grid":
            continue
        s0, par = e.track[0], e.geom.params
        for k, loop in enumerate(par.get("loops") or [par["points"]]):
            a = (s0["x"] + loop[0][0], s0["y"] + loop[0][1])
            c = (s0["x"] + loop[1][0], s0["y"] + loop[1][1])
            stroke(f"Printed {e.id} {k}", p, a, c, 2.0 if e.id == "grid" else 1.6, z_line, grid)
    # Labels.
    for e in rec.entities:
        if e.geom.type != "text" or e.role != "static":
            continue
        bbox = e.geom.params["bbox"]
        if e.id.startswith("col_head_"):
            j = e.attrs["col"]
            cw = xs[j + 2] - xs[j + 1]
            body, size = header_body(e.geom.params["text"], bbox[2] - bbox[0],
                                     e.geom.params["size"], cw)
            cu = (xs[j + 1] + xs[j + 2]) / 2
            cv = top + 50
            if "\n" in body:
                hh = 0.78 * 100
                ww = min(CELL_FILL * cw, 0.7 * hh * max(len(t) for t in body.split("\n")))
            else:
                ww = (bbox[2] - bbox[0]) * size / e.geom.params["size"]
                hh = (bbox[3] - bbox[1]) * size / e.geom.params["size"]
            a, c = p(cu - ww / 2, cv - hh / 2, z_ink), p(cu + ww / 2, cv + hh / 2, z_ink)
            print_text(f"Printed {e.id}", body, (a[0], c[1], c[0], a[1], z_ink), ink)
        elif e.id.startswith("row_head_"):
            box = ink_box(p, bbox, z_ink, ROW_LABEL_SCALE, CELL_FILL * (xs[1] - xs[0]))
            print_text(f"Printed {e.id}", e.geom.params["text"], box, ink)
        elif e.id == "col_category":
            print_text("Printed column category", e.geom.params["text"], ink_box(p, bbox, z_ink),
                       grey_ink)  # fmt: skip
    # Row category, printed vertically at the left, as in the source.
    lw, lh = sc["row_category_ink"]  # ink box of the label before rotation (source px)
    ru, rv = sc["row_category_xy"]
    a, c = p(ru - lh / 2, rv - lw / 2, z_ink), p(ru + lh / 2, rv + lw / 2, z_ink)
    print_text("Printed row category", sc["row_category"], (a[0], c[1], c[0], a[1], z_ink),
               grey_ink, rotate=True)  # fmt: skip
    # Values (task entities).
    entity_objects: dict[str, list] = {}
    anchors = {}
    for e in rec.entities:
        if e.role != "task" or e.kind != "value":
            continue
        i, j = e.attrs["row"], e.attrs["col"]
        ob = print_text(f"Printed value {i},{j}", e.geom.params["text"],
                        ink_box(p, e.geom.params["bbox"], z_ink), ink)  # fmt: skip
        u0, v0, u1, v1 = sc["cells"][f"{i},{j}"]
        entity_objects[e.id] = [ob, cells[f"{i},{j}"]]
        anchors[e.id] = _const(p((u0 + u1) / 2, v1 - 14, PAPER_Z))
    # Red felt-tip rectangle on the answer cell, drawn on frame 24 (record track).
    mark = rec.entity("mark")
    s0, pts = mark.track[0], mark.geom.params["points"]
    w = mark.geom.params["width"]
    corners = [(s0["x"] + q[0], s0["y"] + q[1]) for q in pts]
    strokes = []
    for k in range(4):
        a, c = corners[k], corners[(k + 1) % 4]
        # extend each stroke by half a width so the corners close like a drawn rectangle
        d = (c[0] - a[0], c[1] - a[1])
        n = math.hypot(*d)
        ext = (d[0] / n * w / 2, d[1] / n * w / 2)
        ob = stroke("Red felt-tip answer border", p, (a[0] - ext[0], a[1] - ext[1]),
                    (c[0] + ext[0], c[1] + ext[1]), w, z_mark, red)  # fmt: skip
        strokes.append(ob)
    for ob in strokes:
        for f, s in enumerate(mark.track):
            ob.hide_render = ob.hide_viewport = not s.get("visible", True)
            ob.keyframe_insert("hide_render", frame=f + 1)
            ob.keyframe_insert("hide_viewport", frame=f + 1)
    entity_objects["mark"] = strokes
    top_mid = ((corners[0][0] + corners[1][0]) / 2, corners[0][1])
    anchors["mark"] = _const(p(*top_mid, z_mark))
    props(p, m, rng)
    # Camera: perspective, from the desk front, 24 deg off vertical.
    tilt = math.radians(24 + rng.uniform(-1.0, 1.0))
    dist = jitter(rng, 19.6, 0.02)
    target = (0.0, -0.2, PAPER_Z)
    loc = (target[0], target[1] - dist * math.sin(tilt), target[2] + dist * math.cos(tilt))
    cam = b.camera(loc, target, 50)
    cam.data.clip_end = 500
    b.studio("art_studio_2k.hdr", jitter(rng, 0.55, 0.1))
    b.area("Close-up softbox", (0, 0, 14), jitter(rng, 1500, 0.1), 14, (0, 0, 0), (1, 0.97, 0.92))
    rev = next(f for f, s in enumerate(mark.track) if s.get("visible", True))
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={},
        audit={
            "identity_entities": [],  # all values are black ink: colour is not task state
            "view_transform": scene.view_settings.view_transform,
            "exposure_ev": EXPOSURE_EV,
            "camera_tilt_deg": round(math.degrees(tilt), 2),
            "scene_revision": VERSION,
            "table": f"{sc['nrow']}x{sc['ncol']}",
        },
        state_key=lambda f: "marked" if f >= rev else "plain",
    )


def _const(q):
    q = tuple(float(v) for v in q)
    return lambda f: q
