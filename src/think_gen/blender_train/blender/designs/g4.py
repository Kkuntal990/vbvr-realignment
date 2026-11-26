"""G-4 training design (new, no eval card): cut gemstones on a dealer's grading tray.

Task: outline every object of the asked kind. The natural scene: a gem dealer's grading tray
(charcoal velvet foam insert, black rim) on a walnut desk. Every object is a faceted gemstone
of the record's cut (shape) and colour, seated table-up in a recess of the insert. Round
every stone lies a frosted acrylic light-guide ring that follows its outline, unlit and
identical on every stone from frame 0 (the mark carrier). The rings of the asked stones light
up in the clip's outline colour over the source's fade (frames 11-39) and stay lit. Nothing
moves.

Concept choice (three candidates, plan 6.3):

1. *Produce on a market grading tray with ring lights* (the Appendix B seed). Rejected: the
   task is a shape predicate over circle / square / rectangle / triangle / pentagon /
   hexagon, and no produce has those outlines; mapping shapes to produce kinds would replace
   the predicate with a vocabulary of fruit names that cannot be read off the frame.
2. *Glazed tile samples on a tile-shop QC bench.* Viable (tiles come in all six outlines and
   five glazes) but a tile is a flat slab that reads as an extruded polygon at 512^2, and the
   setting is close to the mosaic designs seeded for G-37 / G-38.
3. *Cut gemstones on a grading tray* (chosen). Coloured stones are cut to exactly these
   outlines (round, square, emerald-cut rectangle, trillion, pentagon and hexagon cuts),
   colour and cut are what a dealer sorts by, and a faceted stone has unmistakable
   construction (table, stepped crown facets, girdle). Static task, so nothing has to move;
   the mark is a light that switches on, a carrier present on every stone from frame 0.

Construction: stone = girdle band, a two-step crown (alternating 0.74 / 0.82 inset so the
facets break the light, glossy coat), a flat matte table facet (the colour-identity part)
and a pavilion sunk in the insert. Context, all on the desk behind the tray and in frame: a
folding jeweller's loupe, a digital carat scale, a stack of folded gem parcel papers, steel
gem tweezers and the weighted base of a daylight desk lamp.

Deviations from the source, each for a stated reason:

* **The mark is outside the stone.** The source draws a 10 px band just inside the object's
  boundary; a lit ring round the stone is the natural reading of "a thick outline around
  each one", and the stone stays fully visible.
* **Stones are 1.2x the source footprint** (``STONE_SCALE``) and the camera frames the desk
  and props behind the tray: g4-probe1 framed only the field, so no setting showed; framing
  the setting at the source size leaves the smallest stones (s = 80 triangles, 69 px wide)
  at 24-25 px, on the verifier's floor.
* **Stones need room.** At 1.2x, 2,391 of the 10,000 clips have two stones closer than the
  rings need (``CLEAR`` px; some objects touch in the source). :func:`spread` pushes such
  pairs apart along the line between them by the least that gives every ring room
  (deterministic, positions only): median move 7.3 px, 99th percentile 26 px, largest 60 px
  of 1,024; it converges on all 10,000 (smallest remaining gap 27.75 px). The record is not
  changed; anchors use the spread positions and the audit records the largest move.
* **Gem paints per colour name** (``PAINT``), saturated and distinct; the source's pastel
  pixel colours are a drawing convention, the names are the task vocabulary.
* **Standard view, -1 EV, one softbox centred over the tray**, no side lights (lessons of the
  G-5 / G-131 ports); colour identity is sampled on frame 0, when every ring is unlit, on the
  matte table facets (g4-probe1: coated tables mirrored the softbox, 0.07-0.32 chroma apart).
* **The table facet has no specular layer** (g4-v2): g4-v1's residual 0.4 % reflection of
  the softbox lit front tables only and put same-paint red / green pairs 0.035-0.060 apart
  in chroma (89 % pilot pass); v2 holds them at 0.016 or less (24/24 probe clips); see
  :func:`table_material`. Crown and girdle keep the coat, so the stones still glint.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import bpy
import numpy as np
import render_designs as b
import stage as st

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord


def _task_module():
    """``adapters/g4.py`` loaded by path (the adapters package needs pyarrow)."""
    path = Path(__file__).parents[2] / "adapters" / "g4.py"
    spec = importlib.util.spec_from_file_location("blender_train_g4_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


task = _task_module()

FAMILY = "G-4"
VERSION = "g4-v2"
S = 12 / 1024  # world units per canvas px (1 unit ~ 2 cm: stones 1.9-2.8 cm across)
STONE_SCALE = 1.2  # stone outline over the source footprint (24 px floor at 512^2)
PAD_GAP = 3.0  # canvas px of velvet between a stone and its ring
RIM = 10.0  # canvas px, the light-guide ring (the thick outline)
CLEAR = 2 * (PAD_GAP + RIM) + 2  # px between two stone outlines so their rings do not touch
TRAY_HALF = 6.85  # world units; the canvas spans +-6
FLOOR_Z = 0.0
GIRDLE_Z = 0.03  # stones sit in recesses of the tray's foam insert, girdle just proud of it
RIM_H = 0.07
GLOW_H = 0.012
GIRDLE_H = 0.03
CROWN_K = 0.26  # crown height / stone diameter
PAVILION_K = 0.2
TABLE_K = 0.52
STEP_K = (0.74, 0.82)  # crown step inset at polygon vertices / edge midpoints
CIRCLE_FACETS = 16
EXPOSURE_EV = -1.0
ELEVATION = 55.0
LENS = 80.0
MARGIN = 0.03
GLOW_FULL = 1.7  # emission strength at full on (Standard view, -1 EV)
# Dealer's props behind the tray (x, y): loupe, carat scale, parcel papers, tweezers, lamp.
LOUPE_XY, SCALE_XY, PAPERS_XY = (-4.4, 8.8), (4.1, 9.5), (0.2, 8.9)
TWEEZERS_XY, LAMP_XY = (-1.6, 10.7), (7.4, 11.2)
FRAME_POINTS = [(x, y, 0.3) for x in (-7.0, 7.0) for y in (-7.0, 7.0)] + [
    (LOUPE_XY[0], LOUPE_XY[1] + 0.8, 0.5), (SCALE_XY[0] + 1.7, SCALE_XY[1] + 1.3, 0.55),
    (SCALE_XY[0] - 1.7, SCALE_XY[1] + 1.3, 0.55), (PAPERS_XY[0], PAPERS_XY[1] + 0.8, 0.2),
    (TWEEZERS_XY[0] - 3.6, TWEEZERS_XY[1], 0.0), (TWEEZERS_XY[0] + 3.6, TWEEZERS_XY[1], 0.0),
]  # fmt: skip
PAINT = {
    "red": (178, 24, 38),
    "orange": (222, 104, 22),
    "yellow": (226, 186, 30),
    "green": (24, 140, 62),
    "blue": (28, 62, 176),
}
LED = {
    "blue": (0.02, 0.10, 1.0),
    "green": (0.05, 1.0, 0.08),
    "red": (1.0, 0.04, 0.02),
    "yellow": (1.0, 0.78, 0.02),
    "orange": (1.0, 0.30, 0.0),
}
RIM_MILK = (182, 188, 192)
CUT = {
    "circle": "round",
    "square": "square-cut",
    "rectangle": "rectangular-cut",
    "triangle": "triangle-cut",
    "pentagon": "pentagon-cut",
    "hexagon": "hexagon-cut",
}
PLURAL = {
    "circle": "circles",
    "square": "squares",
    "rectangle": "rectangles",
    "triangle": "triangles",
    "pentagon": "pentagons",
    "hexagon": "hexagons",
}


# ----------------------------------------------------------------------------- geometry
def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world xy."""
    return (x - 512) * S, (512 - y) * S


def stone_outline(shape: str, size: float) -> np.ndarray:
    """Convex girdle outline in canvas px about the centre (y down)."""
    if shape == "circle":
        return np.array(task._regular(CIRCLE_FACETS, size / 2, 0.0))
    return np.array(task.outline_points(shape, size), float)


def offset_round(P: np.ndarray, d: float, arc: int = 4) -> np.ndarray:
    """Outward offset of a convex polygon by ``d`` with rounded corners (fixed point count)."""
    n = len(P)
    area = 0.5 * sum(P[i, 0] * P[(i + 1) % n, 1] - P[(i + 1) % n, 0] * P[i, 1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    normals = []
    for i in range(n):
        e = P[(i + 1) % n] - P[i]
        nrm = np.array([e[1], -e[0]]) * sgn / np.linalg.norm(e)
        normals.append(nrm)
    out = []
    for i in range(n):
        a0 = math.atan2(*normals[i - 1][::-1])
        a1 = math.atan2(*normals[i][::-1])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(arc + 1):
            a = a0 + da * k / arc
            out.append(P[i] + d * np.array([math.cos(a), math.sin(a)]))
    return np.array(out)


def _seg_dist(p: np.ndarray, a: np.ndarray, c: np.ndarray) -> float:
    ab = c - a
    t = float(np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-9), 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * ab)))


def _gap(P: np.ndarray, Q: np.ndarray) -> float:
    """Distance between two disjoint convex polygons; negative-ish (0) when they overlap."""
    d = 1e9
    for X, Y in ((P, Q), (Q, P)):
        for p in X:
            for i in range(len(Y)):
                d = min(d, _seg_dist(p, Y[i], Y[(i + 1) % len(Y)]))
    # Overlap test (separating axis): overlapping polygons get gap 0.
    for poly in (P, Q):
        for i in range(len(poly)):
            e = poly[(i + 1) % len(poly)] - poly[i]
            nrm = np.array([e[1], -e[0]])
            pa, pb = P @ nrm, Q @ nrm
            if pa.max() <= pb.min() or pb.max() <= pa.min():
                return d
    return 0.0


def spread(objs: list[dict], clear: float = CLEAR) -> tuple[list[np.ndarray], float]:
    """Object centres (canvas px) pushed apart until every outline pair is ``clear`` apart.

    Deterministic; returns the centres and the largest displacement from the record.
    """
    shapes = [stone_outline(o["shape"], o["size"]) for o in objs]
    pos = [np.array(o["position"], float) for o in objs]
    start = [p.copy() for p in pos]
    for _ in range(300):
        moved = False
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                d = pos[j] - pos[i]
                dist = float(np.linalg.norm(d))
                if dist > 260:
                    continue
                g = _gap(shapes[i] + pos[i], shapes[j] + pos[j])
                if g < clear - 0.25:
                    u = d / dist if dist > 1e-6 else np.array([1.0, 0.0])
                    push = (clear - g) / 2 + 0.5
                    pos[i] = pos[i] - u * push
                    pos[j] = pos[j] + u * push
                    moved = True
        for p in pos:
            np.clip(p, 70.0, 954.0, out=p)
        if not moved:
            break
    worst = max(float(np.linalg.norm(p - s)) for p, s in zip(pos, start))
    return pos, worst


# ----------------------------------------------------------------------------- meshes
def solid(name: str, verts: list, faces: list, material, parent=None):  # noqa: ANN001, ANN201
    """Mesh object with consistent outward normals and flat shading."""
    import bmesh

    ob = b.mesh(name, verts, faces, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def prism_ring(name, outer, inner, z0, z1, material, parent=None):  # noqa: ANN001, ANN201
    """A closed band between two loops of equal length (world xy), from z0 to z1."""
    n = len(outer)
    verts = [(*p, z0) for p in outer] + [(*p, z1) for p in outer]
    verts += [(*p, z0) for p in inner] + [(*p, z1) for p in inner]
    o0, o1, i0, i1 = 0, n, 2 * n, 3 * n
    faces = []
    for k in range(n):
        k2 = (k + 1) % n
        faces.append((o0 + k, o0 + k2, o1 + k2, o1 + k))  # outer wall
        faces.append((i0 + k2, i0 + k, i1 + k, i1 + k2))  # inner wall
        faces.append((o1 + k, o1 + k2, i1 + k2, i1 + k))  # top
        faces.append((o0 + k2, o0 + k, i0 + k, i0 + k2))  # bottom
    return solid(name, verts, faces, material, parent)


def slab(name, loop, z0, z1, material, parent=None):  # noqa: ANN001, ANN201
    """A prism over a convex loop (world xy)."""
    n = len(loop)
    verts = [(*p, z0) for p in loop] + [(*p, z1) for p in loop]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    return solid(name, verts, faces, material, parent)


def gem(name: str, P: np.ndarray, z0: float, body_mat, table_mat, parent):  # noqa: ANN001
    """A faceted stone over the girdle outline ``P`` (world xy about 0); returns the table."""
    n = len(P)
    P2 = []
    kinds = []
    for i in range(n):
        P2.append(P[i])
        kinds.append(0)
        P2.append((P[i] + P[(i + 1) % n]) / 2)
        kinds.append(1)
    P2 = np.array(P2)
    c = P2.mean(axis=0)
    diam = 2 * float(np.max(np.linalg.norm(P2 - c, axis=1)))
    hc, hp = CROWN_K * diam, PAVILION_K * diam
    zg0, zg1 = z0, z0 + GIRDLE_H
    zs, zt = zg1 + 0.45 * hc, zg1 + hc
    m = len(P2)
    step = [c + (P2[i] - c) * STEP_K[kinds[i]] for i in range(m)]
    table = [c + (P2[i] - c) * TABLE_K for i in range(m)]
    verts = [(*p, zg0) for p in P2] + [(*p, zg1) for p in P2]
    verts += [(*p, zs) for p in step] + [(*p, zt) for p in table]
    verts.append((*c, z0 - hp))
    culet = len(verts) - 1
    faces = []
    for k in range(m):
        k2 = (k + 1) % m
        faces.append((k, k2, m + k2, m + k))  # girdle
        faces.append((m + k, m + k2, 2 * m + k2))  # crown, lower step (triangles break light)
        faces.append((m + k, 2 * m + k2, 2 * m + k))
        faces.append((2 * m + k, 2 * m + k2, 3 * m + k2))  # crown, upper step
        faces.append((2 * m + k, 3 * m + k2, 3 * m + k))
        faces.append((k2, k, culet))  # pavilion
    faces.append(tuple(range(3 * m, 4 * m)))  # closes the solid under the table facet
    solid(f"{name} faceted body", verts, faces, body_mat, parent)
    tv = [(*p, zt + 0.004) for p in table]
    top = b.mesh(f"{name} table facet", tv, [tuple(range(m))], table_mat, parent)
    return top, zt


# ----------------------------------------------------------------------------- materials
def gem_material(name: str, rgb: tuple[int, int, int]):  # noqa: ANN201
    """Polished coloured stone (crown, girdle): saturated body, clear coat for facet glints."""
    m = b.mat(f"Gem {name} {rgb}", rgb, 0.18)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.25
    bs.inputs["Coat Weight"].default_value = 1.0
    bs.inputs["Coat Roughness"].default_value = 0.02
    bs.inputs["Coat IOR"].default_value = 1.7
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.05, 0.05, 0.05)
    return m


def table_material(name: str, rgb: tuple[int, int, int]):  # noqa: ANN201
    """The table facet: the same body colour, purely diffuse (no specular layer at all).

    g4-probe1 gave the table the crown's coated material; the flat tables of stones in the
    front half mirrored the overhead softbox and read whitish, so one paint read 0.07-0.32
    apart in chromaticity. The table is the colour-identity part, so it is kept matte.

    g4-v1 kept a weak specular (``Specular IOR Level`` 0.05, F0 ~0.4 %) and still failed 33
    same-paint pairs of the 200-clip pilot (bulk3), all red or green, every one a front/back
    pair (none of 495 pairs under 80 px of image-y separation failed; 30 of 284 over 120 px
    did, up to 0.060). A front stone's mirror direction lands on the softbox, a back stone's
    misses it, so front tables gain a near-neutral ~0.004-0.005 linear in every channel;
    that is small next to the dominant channel but doubles the weak one (red's G and B,
    orange's B, green's R: lin/albedo 0.70 back vs 1.37 front on orange B), and rg
    chromaticity follows the weak channels. Level 0 removes all reflection, so the table
    reads albedo x irradiance wherever it sits. Same 12 worst-layout clips, max same-paint
    chroma per clip: 0.030-0.060 (g4-probe3, v1, 1/12 pass) -> 0.004-0.013 (g4-probe4, v2,
    12/12); 12 more (g4-probe5) 0.001-0.016. What is left is the softbox falloff seen through
    the sRGB curve (brightness alone moves a saturated paint's rg chromaticity); a smooth
    fit of the 168 stones bounds any two same-paint positions on the tray at 0.018 (red).
    """
    m = b.mat(f"Gem table {name} {rgb}", rgb, 0.5)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.0
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.05, 0.05, 0.05)
    return m


def glow_material(eid: str, led: tuple[float, float, float], fade: list[float]):  # noqa: ANN201
    """The lit light-guide: milky diffuse turning into the LED colour as the dimmer rises."""
    m = b.mat(f"Light guide glow {eid}", RIM_MILK, 0.45)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Emission Color"].default_value = (*led, 1.0)
    milk = np.array(b.rgba(RIM_MILK)[:3])
    dark = np.array(b.rgba((22, 22, 24))[:3])
    for f, a in enumerate(fade):
        col = milk + (dark - milk) * a
        bs.inputs["Base Color"].default_value = (*col, 1.0)
        bs.inputs["Base Color"].keyframe_insert("default_value", frame=f + 1)
        bs.inputs["Emission Strength"].default_value = GLOW_FULL * a
        bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=f + 1)
    ad = m.node_tree.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    return m


# ----------------------------------------------------------------------------- setting
def setting(m: dict, rng) -> None:  # noqa: ANN001
    """Walnut desk, grading tray and the dealer's working props (all outside the tray)."""
    b.box("Walnut dealer desk", (0, 2.0, -0.4), (34, 30, 0.6), m["walnut"], bevel=0.04)
    velvet = st.a.surface("Charcoal velvet tray floor", (58, 60, 66), 0.95, 260, 0.05)
    h = TRAY_HALF
    b.box("Grading tray floor", (0, 0, FLOOR_Z - 0.05), (2 * h, 2 * h, 0.1), velvet, bevel=0)
    rim = b.mat("Black ABS tray rim", (26, 27, 30), 0.45)
    for sx, sy, w, d in ((0, h + 0.1, 2 * h + 0.4, 0.2), (0, -h - 0.1, 2 * h + 0.4, 0.2),
                         (h + 0.1, 0, 0.2, 2 * h), (-h - 0.1, 0, 0.2, 2 * h)):  # fmt: skip
        b.box("Grading tray rim", (sx, sy, FLOOR_Z + 0.12), (w, d, 0.34), rim, bevel=0.04)
    # Folding jeweller's loupe: black body, chrome lens ring, lens, open cover.
    lx, ly = LOUPE_XY[0] + rng.uniform(-0.3, 0.3), LOUPE_XY[1]
    loupe = b.root("Jeweller's loupe", (lx, ly, -0.1))
    b.cyl("Loupe body", (0, 0, 0.22), 0.8, 0.44, m["black_ptd"], loupe, vertices=48)
    b.torus("Loupe chrome lens ring", (0, 0, 0.45), 0.66, 0.06, m["chrome"], loupe)
    b.cyl("Loupe lens", (0, 0, 0.44), 0.62, 0.03, m["glassy"], loupe, vertices=48)
    cover = b.cyl("Loupe folding cover", (1.55, 0, 0.12), 0.8, 0.12, m["black_ptd"], loupe,
                  vertices=48)  # fmt: skip
    cover.scale = (1.0, 0.95, 1.0)
    b.box("Loupe hinge", (0.8, 0, 0.18), (0.18, 0.5, 0.16), m["chrome"], loupe, bevel=0.02)
    # Digital carat scale: black body, steel pan, dark display window, buttons.
    sx_, sy_ = SCALE_XY[0] + rng.uniform(-0.2, 0.2), SCALE_XY[1]
    scale = b.root("Digital carat scale", (sx_, sy_, -0.1))
    b.box("Carat scale body", (0, 0, 0.25), (3.4, 2.6, 0.5), m["black_ptd"], scale, bevel=0.08)
    b.cyl("Carat scale steel pan", (0, 0.35, 0.53), 0.85, 0.06, m["steel"], scale)
    b.box("Carat scale display", (0, -0.85, 0.505), (1.6, 0.45, 0.02),
          b.mat("Unlit LCD", (54, 62, 56), 0.2), scale, bevel=0.01)  # fmt: skip
    for bx in (-1.2, 1.2):
        b.cyl("Carat scale button", (bx, -0.85, 0.52), 0.13, 0.05, m["pale"], scale)
    # Folded gem parcel papers: white outer fold, pale blue inner liner showing at the edge.
    paper = b.mat("Gem parcel paper", (240, 240, 236), 0.85)
    liner = b.mat("Gem paper blue liner", (120, 150, 200), 0.8)
    for k in range(3):
        px, py = PAPERS_XY[0] + k * 0.15, PAPERS_XY[1] - 0.3 + k * 0.1
        rot = math.radians(rng.uniform(-8, 8) + k * 4)
        p = b.root("Gem parcel paper fold", (px, py, -0.1 + 0.05 * k))
        p.rotation_euler.z = rot
        b.box("Parcel paper outer fold", (0, 0, 0.03), (2.8, 1.6, 0.05), paper, p, bevel=0.01)
        b.box("Parcel paper liner edge", (0, -0.78, 0.035), (2.7, 0.06, 0.04), liner, p, bevel=0)
    # Steel gem tweezers lying on the desk behind the tray.
    tw = b.root("Gem tweezers", (TWEEZERS_XY[0], TWEEZERS_XY[1], -0.08))
    tw.rotation_euler.z = math.radians(rng.uniform(-4, 4))
    for side in (-1, 1):
        arm = b.box("Tweezer arm", (0, side * 0.12, 0.03), (7.2, 0.16, 0.05), m["steel"], tw,
                    bevel=0.015)  # fmt: skip
        arm.rotation_euler.z = -side * 0.015
        b.box("Tweezer grip ribs", (-0.6, side * 0.13, 0.065), (1.6, 0.14, 0.02), m["iron"], tw,
              bevel=0.005)  # fmt: skip
    b.box("Tweezer joined end", (-3.6, 0, 0.03), (0.3, 0.42, 0.06), m["steel"], tw, bevel=0.02)
    # Daylight desk lamp: weighted base and the arm rising out of frame.
    lamp = b.root("Daylight desk lamp", (LAMP_XY[0], LAMP_XY[1], -0.1))
    b.cyl("Lamp weighted base", (0, 0, 0.15), 1.3, 0.3, m["black_ptd"], lamp, vertices=48)
    b.tube("Lamp arm", [(0, 0, 0.3), (0, 0.2, 6.0), (-1.5, -1.0, 10.0)], 0.12, m["alu"], lamp)
    b.cyl("Lamp arm knuckle", (0, 0.2, 6.0), 0.22, 0.4, m["black_ptd"], lamp, axis="X")


def lights(rng) -> None:  # noqa: ANN001
    """HDRI room light plus one softbox centred over the tray, pointing down."""
    b.studio("art_studio_2k.hdr", jitter(rng, 0.5, 0.1))
    for name in ("Large window", "Soft fill"):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            bpy.data.objects.remove(ob, do_unlink=True)
    b.area("Close-up softbox", (0.0, -1.0, 12.0), jitter(rng, 2400, 0.08), 14, (0, -1.0, 0),
           (1, 0.98, 0.95))  # fmt: skip


def camera_fit(points: np.ndarray, elevation: float, lens: float, margin: float) -> dict:
    """Pinhole parameters of a camera looking from the front (-y) at ``elevation`` that
    frames ``points`` (world, N x 3) with ``margin`` of the frame free on every side.

    Pure numpy (no Blender), so tests can measure projected sizes offline.
    """
    lo, hi = points.min(axis=0), points.max(axis=0)
    target = (lo + hi) / 2
    e = math.radians(elevation)
    back = np.array([0.0, -math.cos(e), math.sin(e)])
    shift = np.zeros(2)
    fit = {"target": target, "back": back, "lens": lens, "dist": 1.0, "shift": shift}
    for _ in range(3):
        lo_d, hi_d = 1.0, 400.0
        for _ in range(60):
            mid = (lo_d + hi_d) / 2
            fit["dist"] = mid
            if np.abs(project(points, fit, centred=False) - shift).max() > 0.5 - margin:
                lo_d = mid
            else:
                hi_d = mid
        fit["dist"] = hi_d
        p = project(points, fit, centred=False)
        shift = (p.min(axis=0) + p.max(axis=0)) / 2
        fit["shift"] = shift
    fit["location"] = target + back * fit["dist"]
    return fit


def project(points: np.ndarray, fit: dict, centred: bool = True) -> np.ndarray:
    """World points -> frame coordinates (x right, y up; frame spans -0.5..0.5)."""
    back = fit["back"]
    fwd, right = -back, np.array([1.0, 0.0, 0.0])
    up = np.cross(right, fwd)
    v = np.atleast_2d(points) - (fit["target"] + back * fit["dist"])
    z = v @ fwd
    k = fit["lens"] / 36.0
    p = np.stack([k * (v @ right) / z, k * (v @ up) / z], axis=1)
    return p - fit["shift"] if centred else p


def fit_camera(points: np.ndarray, elevation: float, lens: float, margin: float):  # noqa: ANN201
    """The Blender camera of :func:`camera_fit`."""
    fit = camera_fit(points, elevation, lens, margin)
    cam = b.camera(tuple(fit["location"]), tuple(fit["target"]), lens)
    cam.data.sensor_width = 36
    cam.data.sensor_fit = "AUTO"
    cam.data.shift_x, cam.data.shift_y = float(fit["shift"][0]), float(fit["shift"][1])
    cam.data.clip_end = 500
    return cam


# ----------------------------------------------------------------------------- prompt
def prompt_rules(rec: TaskRecord) -> list[tuple[str, str]]:
    """v8 vocabulary -> the gem tray (each rule must match the clip's v8 prompt)."""
    cr = rec.scene["criteria"]
    if cr["focus"] == "shape":
        old, new = PLURAL[cr["shape"]], f"{CUT[cr['shape']]} gemstones"
    elif cr["focus"] == "color":
        old, new = f"{cr['color']} objects", f"{cr['color']} gemstones"
    else:
        old = f"{cr['color']} {PLURAL[cr['shape']]}"
        new = f"{cr['color']} {CUT[cr['shape']]} gemstones"
    ring = rec.answer["outline_color"]
    return [
        ("Keep all objects unchanged", "Keep all gemstones unchanged"),
        (f"Identify all {old} and mark", f"Identify all {new} and mark"),
        (f"by adding a thick {ring} outline around each one",
         f"by lighting a thick {ring} outline around each one"),
    ]  # fmt: skip


# ----------------------------------------------------------------------------- build
def layout(rec: TaskRecord) -> tuple[list[dict], list[np.ndarray], float]:
    """Stones (record objects at ``STONE_SCALE``), their spread centres and the largest move."""
    objs = [
        {"id": e.id, "shape": e.attrs["shape"], "size": e.attrs["size"] * STONE_SCALE,
         "color": e.attrs["color_name"], "position": [e.track[0]["x"], e.track[0]["y"]]}
        for e in rec.entities if e.kind != "outline_band"
    ]  # fmt: skip
    centres, moved = spread(objs)
    return objs, centres, moved


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the gem tray for one record."""
    rng = ctx.rng("g4")
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    m = st.mats()
    setting(m, rng)
    outlines = {e.attrs["target"]: e for e in rec.entities if e.kind == "outline_band"}
    objs, centres, moved = layout(rec)
    milk = b.mat("Frosted acrylic light guide", RIM_MILK, 0.35, transmission=0.3)
    fades = [task.fade(f) for f in range(rec.frames)]
    entity_objects, identity_objects, anchors = {}, {}, {}
    pts = list(FRAME_POINTS)
    for o, cpx in zip(objs, centres):
        cx, cy = xy(*cpx)
        P = stone_outline(o["shape"], o["size"])
        Pw = np.stack([P[:, 0] * S, -P[:, 1] * S], axis=1)
        root = b.root(f"Gemstone {o['id']}", (cx, cy, 0.0))
        mounts = b.root(f"Light guide ring {o['id']}", (cx, cy, 0.0))
        inner = offset_round(Pw, PAD_GAP * S)
        outer = offset_round(Pw, (PAD_GAP + RIM) * S)
        # Lifted 2 mm off the velvet: coplanar faces render black in Cycles, and the ring is
        # translucent, so rays reach its underside.
        prism_ring(f"Light guide ring {o['id']} frosted acrylic", outer, inner, FLOOR_Z + 0.002,
                   FLOOR_Z + RIM_H, milk, mounts)  # fmt: skip
        body = gem_material(o["color"], PAINT[o["color"]])
        top = table_material(o["color"], PAINT[o["color"]])
        table, zt = gem(f"Gemstone {o['id']}", Pw, FLOOR_Z + GIRDLE_Z, body, top, root)
        entity_objects[o["id"]] = [root]
        identity_objects[o["id"]] = [table]
        anchors[o["id"]] = lambda f, p=(cx, cy, zt): p
        pts += [(cx + q[0], cy + q[1], z) for q in outer for z in (FLOOR_Z, zt)]
        out = outlines.get(o["id"])
        if out is None:
            continue
        mid = offset_round(Pw, (PAD_GAP + RIM / 2) * S)
        led = glow_material(out.id, LED[rec.answer["outline_color"]], fades)
        glow = prism_ring(f"Light guide glow {out.id}", outer, inner, FLOOR_Z + RIM_H + 0.002,
                          FLOOR_Z + RIM_H + GLOW_H, led, mounts)  # fmt: skip
        # The lit layer exists from the record's first visible frame (0-based ``on`` is
        # Blender frame ``on + 1``); before it the ring is the unlit light guide.
        on = next(f for f, s in enumerate(out.track) if s.get("visible", True))
        glow.hide_render = True
        glow.keyframe_insert("hide_render", frame=1)
        glow.keyframe_insert("hide_render", frame=on)
        glow.hide_render = False
        glow.keyframe_insert("hide_render", frame=on + 1)
        front = mid[int(np.argmin(mid[:, 1]))]  # the ring point nearest the camera
        entity_objects[out.id] = [glow]
        anchors[out.id] = lambda f, p=(cx + front[0], cy + front[1], FLOOR_Z + RIM_H + GLOW_H): p
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
    lights(rng)
    cam = fit_camera(np.array(pts), ELEVATION + rng.uniform(-1.5, 1.5), LENS, MARGIN)
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, prompt_rules(rec)),
        identity_objects=identity_objects,
        audit={
            "identity_entities": sorted(o["id"] for o in objs),
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": {o["id"]: list(PAINT[o["color"]]) for o in objs},
            "spread_max_px": round(moved, 2),
            "outline_led": rec.answer["outline_color"],
        },
        state_key=lambda f: f"{task.fade(f):.4f}",
    )
