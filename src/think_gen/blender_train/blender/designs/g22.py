"""G-22 training design: glazed soap dishes on the soap maker's counter (new design).

Task: two identical objects stand still; a green attention box slides from one to the other
(``adapters/g22.py``). G-22 is the no-bench sibling of G-39 (attention shift, different
objects), so it reuses G-39's environment and its attention box, with its own object kit.

Concepts considered (owner rule: three candidates, reject any object that cannot physically
do the source motion; here the objects only stand still, so the test is whether a pair of
*identical* objects of five outline classes in 33 glaze-like colours is credible, and
whether it reads from the top camera the sibling uses):

1. **Glazed stoneware soap dishes on the soap maker's counter (chosen).** Soap dishes are
   sold beside handmade soap and come in matched pairs, in round, square, hexagonal and
   triangular forms, in any glaze colour. From straight above they still show three
   construction features: a rounded rim lip, a drafted inner wall and raised drainage
   ridges across the floor, so a dish never reads as a flat coloured polygon. Two
   identical dishes standing still on a linen cloth need nothing to support or stop them.
2. Pairs of pillar candles in a candle-and-soap studio: credible pairs and colours, but
   from the top camera a candle is a flat coloured top with a wick dot, a weaker read than
   a dish; a triangular or diamond pillar candle is also a rarer product.
3. Empty silicone soap moulds: the most on-theme object, but from straight above a mould is
   a coloured outline around a slightly darker inset, and "steel food moulds" are already
   the Out-of-Domain O-56 kit (separation rule: keep distance even in object class).

Environment kept from G-39 (``designs/g39.py``, eval card ``G-39-S1``): the eval builder
``review_dynamics.soap_scene`` run through :mod:`.review` with no soaps and no eval boxes,
i.e. the soap maker's maple counter, the woven linen drying cloth, the art-studio HDRI and
softbox, the eval's straight-down orthographic "top" camera (fill 0.9), Standard view
(G-39 probes 1-2: AgX turned paints to pastels), +-10 % light jitter. The attention
box is G-39's own: :func:`designs.g39.box_bars`, four green bars at the eval rectangle's
height and colour, 8 canvas px stroke, keyed per frame from the record (here it slides at
constant size; the record's box is centred on the object with half-size ``R_box + 40.5``).

New relative to G-39 (standing rules for new designs):

* **Own object kit**: glazed soap dishes, outline = the record's polygon (corners rounded
  by ``CORNER`` canvas px, under 3 % of the outline), glaze = the record colour (matte-ish
  glaze, ``GLAZE_ROUGH`` / ``GLAZE_SPEC``, so the overhead softbox does not whiten one dish).
  Rim, drafted inner wall and floor ridges are one glazed mesh; the ridges follow the
  dish's own angle. Dish top 0.35 units, below the box bars (0.56).
* **Context props** outside the task envelope (the box spans at most y = +-2.46 units):
  a steel pouring jug, amber essential-oil bottles in a maple tray and a digital kitchen
  scale (blank display) on the back strip; a stack of kraft soap wrappers with a twine
  spool, dried lavender and a maple spatula on the front strip. All neutral in colour
  (steel, glass, wood, kraft), none a dish or soap. g22-probe2 replaced a wire soap cutter
  and dropper bottles that read as a dark box and three black dots from the top camera.
* **-1.4 EV** (G-39: -1.1): at -1.1 the glaze clipped light paints at 255 (g22-probe2,
  (255, 255, 120) rendered (255, 255, 127)); the rule allows -1 to -2 EV.
* Colours: one RGB per clip, identical on both dishes, so the identity check is the
  same-paint check (chroma within 0.035, value within x1.35) on the two glazed bodies.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import bpy
import render_designs as b

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import g39, review
from think_gen.blender_train.record import TaskRecord


def _adapter(name: str):
    """``adapters/<name>.py`` loaded by path: importing it as a package module runs
    ``adapters/__init__``, which needs pyarrow, absent from Blender's Python (G-3 pattern)."""
    path = Path(__file__).parents[2] / "adapters" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"blender_train_{name}_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G22 = _adapter("g22")
FAMILY = "G-22"
VERSION = "g22-v2"
CARD = "G-39-S1"
EXPOSURE_EV = -1.4  # G-39 used -1.1; the glaze clipped at 255 there (g22-probe2)
S = 12 / 1024  # builder units per canvas px (review_objects.S)
CLOTH_TOP = 0.032  # linen drying cloth top (soap_scene)
DISH_H = 0.32  # rim height above the cloth (about 2 cm at the soap scale)
FLOOR_H = 0.09
RIM_W = 0.13  # flat lip width (units)
DRAFT = 0.10  # inner wall run from lip to floor (units)
CORNER = 4.0  # canvas px corner radius of the dish outline
RIDGE_PITCH, RIDGE_W, RIDGE_H = 0.17, 0.055, 0.05
GLAZE_ROUGH, GLAZE_SPEC = 0.38, 0.25


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


# --------------------------------------------------------------------------- 2-D geometry
def ccw(poly: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """``poly`` in counter-clockwise order (world, y up)."""
    a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))
    return poly if a > 0 else poly[::-1]


def inset(poly: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Convex CCW polygon moved inward by ``d`` (offset edges, consecutive intersections)."""
    n = len(poly)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        nx, ny = -ey / ln, ex / ln  # inward normal of a CCW polygon
        lines.append(((x0 + nx * d, y0 + ny * d), (ex, ey)))
    out = []
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + r[0] * t, p[1] + r[1] * t))
    return out


def rounded(poly: list[tuple[float, float]], d: float, rho: float, arc: int = 6) -> list:
    """The convex CCW polygon inset by ``d`` with corners rounded at radius ``rho``.

    Built as ``inset(poly, d + rho)`` grown by a disc of radius ``rho``, so every ring of a
    dish (any ``d``) has the same vertex count and the same corner radius.
    """
    core = inset(poly, d + rho)
    n = len(core)
    out = []
    for i in range(n):
        (xa, ya), (xb, yb), (xc, yc) = core[i - 1], core[i], core[(i + 1) % n]
        a0 = math.atan2(-(xb - xa), yb - ya)  # outward normal of edge (i-1, i)
        a1 = math.atan2(-(xc - xb), yc - yb)  # outward normal of edge (i, i+1)
        while a1 < a0:
            a1 += 2 * math.pi
        for k in range(arc + 1):
            a = a0 + (a1 - a0) * k / arc
            out.append((xb + rho * math.cos(a), yb + rho * math.sin(a)))
    return out


def circle(cx: float, cy: float, r: float, n: int = 96) -> list[tuple[float, float]]:
    """A CCW circle polygon."""
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
            for k in range(n)]  # fmt: skip


def loft(name: str, rings: list[tuple[list, float]], material, parent=None, cap_top=True):
    """A closed solid through horizontal rings ``(polygon, z)`` of equal vertex count,
    bottom ring first; caps the first ring and (``cap_top``) the last."""
    n = len(rings[0][0])
    verts = [(x, y, z) for poly, z in rings for x, y in poly]
    faces = [tuple(reversed(range(n)))]
    for r in range(len(rings) - 1):
        o, p = r * n, (r + 1) * n
        faces += [(o + i, o + (i + 1) % n, p + (i + 1) % n, p + i) for i in range(n)]
    if cap_top:
        last = (len(rings) - 1) * n
        faces.append(tuple(range(last, last + n)))
    ob = b.mesh(name, verts, faces, material, parent)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    try:  # Blender >= 4.1: keep the rim and floor creases sharp, smooth the curved walls
        ob.data.set_sharp_from_angle(angle=math.radians(40))
    except Exception:  # noqa: BLE001 - older API: flat shading
        for poly in ob.data.polygons:
            poly.use_smooth = False
    return ob


def chord(poly: list[tuple[float, float]], c: float, u: tuple, v: tuple) -> tuple | None:
    """Extent along ``u`` of the line ``{p : p . v = c}`` inside convex ``poly``."""
    ts = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        dp = p[0] * v[0] + p[1] * v[1] - c
        dq = q[0] * v[0] + q[1] * v[1] - c
        if (dp <= 0 < dq) or (dq <= 0 < dp):
            t = dp / (dp - dq)
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            ts.append(x * u[0] + y * u[1])
    return (min(ts), max(ts)) if len(ts) >= 2 else None


# --------------------------------------------------------------------------- the dish
def glaze(rgb: tuple[int, int, int]):
    """One glaze material per colour (unique name, matte enough to keep its hue)."""
    m = b.mat(f"Glazed stoneware {tuple(rgb)}", tuple(rgb), GLAZE_ROUGH)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = GLAZE_SPEC
    return m


def soap_dish(name: str, outline_world: list, centre: tuple, angle_deg: float, material):
    """A glazed soap dish standing on the cloth; returns (root, body)."""
    root = b.root(name, (0, 0, 0))
    z0, z1, zf = CLOTH_TOP, CLOTH_TOP + DISH_H, CLOTH_TOP + FLOOR_H
    rho = CORNER * S
    if outline_world is None:
        cx, cy, r = centre
        rings = [
            (circle(cx, cy, r - 0.02), z0),
            (circle(cx, cy, r), z0 + 0.03),
            (circle(cx, cy, r), z1 - 0.04),
            (circle(cx, cy, r - 0.03), z1),
            (circle(cx, cy, r - RIM_W), z1),
            (circle(cx, cy, r - RIM_W - 0.02), z1 - 0.03),
            (circle(cx, cy, r - RIM_W - DRAFT), zf),
        ]
        floor = circle(cx, cy, r - RIM_W - DRAFT)
    else:
        poly = ccw(outline_world)
        rings = [
            (rounded(poly, 0.02, rho), z0),
            (rounded(poly, 0.0, rho), z0 + 0.03),
            (rounded(poly, 0.0, rho), z1 - 0.04),
            (rounded(poly, 0.03, rho), z1),
            (rounded(poly, RIM_W, rho), z1),
            (rounded(poly, RIM_W + 0.02, rho), z1 - 0.03),
            (rounded(poly, RIM_W + DRAFT, rho), zf),
        ]
        floor = rounded(poly, RIM_W + DRAFT, rho)
    body = loft(f"{name} glazed body", rings, material, root)
    # Drainage ridges across the floor, along the dish's own angle.
    a = math.radians(-angle_deg)
    u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    ox, oy = centre[0], centre[1]
    c0 = ox * v[0] + oy * v[1]
    span = max(abs((x - ox) * v[0] + (y - oy) * v[1]) for x, y in floor)
    k = int(span / RIDGE_PITCH)
    ridges = []
    for j in range(-k, k + 1):
        c = c0 + j * RIDGE_PITCH
        ch = chord(floor, c, u, v)
        if ch is None or ch[1] - ch[0] < 0.25:
            continue
        t0, t1 = ch[0] + 0.07, ch[1] - 0.07
        mid = (t0 + t1) / 2
        px, py = u[0] * mid + v[0] * c, u[1] * mid + v[1] * c
        ridge = b.box(
            f"{name} drainage ridge",
            (px, py, zf + RIDGE_H / 2),
            (t1 - t0, RIDGE_W, RIDGE_H),
            material,
            root,
            bevel=0.012,
        )
        ridge.rotation_euler.z = a
        ridges.append(ridge)
    return root, body


# --------------------------------------------------------------------------- props
def props(rng) -> None:
    """Soap-maker's context on the back and front strips, clear of the task envelope."""
    steel = b.mat("Brushed steel jug", (176, 180, 182), 0.3, 0.85)
    amber = b.mat("Amber dropper glass", (120, 62, 18), 0.12, transmission=0.6)
    black = b.mat("Black dropper cap", (28, 28, 30), 0.5)
    wood = b.pbr("Wood051", (150, 110, 70), 0.6)
    kraft = b.mat("Kraft soap wrapper", (172, 134, 92), 0.85, noise=0.3)
    twine = b.mat("Jute twine", (186, 160, 112), 0.9, noise=0.4)
    stem = b.mat("Dried lavender stem", (104, 116, 80), 0.8)
    bud = b.mat("Dried lavender bud", (112, 92, 146), 0.85, noise=0.3)
    wire = b.mat("Cutter wire", (200, 204, 208), 0.25, 1.0)
    dx = rng.uniform(-0.25, 0.25)
    # Back strip (y > 3).
    jx, jy = -4.7 + dx, 4.75
    b.lathe("Steel pouring jug", [(CLOTH_TOP, 0.0), (CLOTH_TOP, 0.62), (0.9, 0.66),
            (1.5, 0.70), (1.52, 0.66), (0.08, 0.58)], steel, center=(jx, jy, 0))  # fmt: skip
    b.tube("Jug handle", [(jx + 0.66, jy, 1.3), (jx + 1.05, jy, 1.15), (jx + 1.05, jy, 0.5),
                          (jx + 0.66, jy, 0.35)], 0.06, steel)  # fmt: skip
    b.box("Jug spout", (jx - 0.72, jy, 1.45), (0.3, 0.32, 0.12), steel, bevel=0.03)
    tray = b.pbr("Wood048", (196, 152, 96), 0.7)
    b.box("Bottle tray", (-1.5 + dx, 5.0, 0.07), (2.3, 0.95, 0.08), tray, bevel=0.03)
    for k in range(3):
        x = -2.15 + 0.65 * k + dx
        b.cyl("Essential oil bottle", (x, 5.0, 0.55), 0.28, 0.9, amber)
        b.cyl("Bottle shoulder", (x, 5.0, 1.04), 0.2, 0.1, amber)
        b.cyl("Bottle screw cap", (x, 5.0, 1.18), 0.15, 0.2, black)
    # Digital kitchen scale for weighing oils and lye (blank display: no numbers).
    cx, cy = 3.9 + dx, 4.8
    plastic = b.mat("Scale white plastic", (226, 226, 222), 0.45)
    b.box("Kitchen scale body", (cx, cy, 0.16), (2.5, 2.1, 0.26), plastic, bevel=0.08)
    b.box("Kitchen scale steel platform", (cx, cy + 0.15, 0.31), (2.0, 1.5, 0.04), wire, bevel=0.02)
    b.box("Kitchen scale display", (cx - 0.3, cy - 0.82, 0.3), (0.9, 0.28, 0.02), black, bevel=0.0)
    for k in range(2):
        b.cyl("Scale button", (cx + 0.5 + 0.35 * k, cy - 0.82, 0.3), 0.09, 0.04, black)
    # Front strip (y < -3).
    for k in range(5):
        b.box("Kraft soap wrapper", (-4.4 + dx + 0.03 * k, -4.6 + 0.02 * k, 0.05 + 0.012 * k),
              (1.8, 1.2, 0.012), kraft, bevel=0.0)  # fmt: skip
    b.cyl("Jute twine spool", (-2.6 + dx, -4.9, 0.3), 0.42, 0.55, twine)
    b.cyl("Spool core", (-2.6 + dx, -4.9, 0.6), 0.14, 0.04, wood)
    for k in range(5):
        y = -4.4 - 0.16 * k
        x0 = 0.2 + dx
        b.tube("Dried lavender stem", [(x0, y, 0.05), (x0 + 2.0, y - 0.12, 0.05)], 0.018, stem)
        for j in range(7):
            b.sphere("Dried lavender bud", (x0 + 2.1 + 0.1 * j, y - 0.12, 0.07), 0.055, bud,
                     scale=(1.4, 1, 1))  # fmt: skip
    sp = b.box("Wooden soap spatula", (4.2 + dx, -4.6, 0.05), (2.6, 0.34, 0.05), tray, bevel=0.03)
    sp.rotation_euler.z = math.radians(12)


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": [],
        "attention_boxes": [],
        "view_transform": "Standard",
    }
    cam, audit = review.build(P, review.card(CARD))
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    rng = ctx.rng("g22")
    for ob in bpy.context.scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    track = [tuple(v) for v in rec.scene["box"]]
    bars = g39.box_bars(track)
    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors = {}
    objs = [e for e in rec.entities if e.kind != "attention_box_side"]
    material = glaze(tuple(objs[0].color))
    for e in objs:
        s0 = e.state(0)
        cx, cy = xy(s0["x"], s0["y"])
        if e.geom.type == "circle":
            outline, centre = None, (cx, cy, e.geom.params["r"] * S)
        else:
            outline = [xy(s0["x"] + px, s0["y"] + py) for px, py in e.geom.params["points"]]
            centre = (cx, cy)
        root, body = soap_dish(f"Glazed soap dish {e.id}", outline, centre,
                               e.attrs["angle"], material)  # fmt: skip
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [body]
        anchors[e.id] = lambda f, p=(cx, cy, CLOTH_TOP + DISH_H): p
    props(rng)
    for side in g39.SIDES:
        eid = f"box_{side}"
        entity_objects[eid] = [bars[side]]

        def anchor(f: int, side: str = side) -> tuple[float, float, float]:
            x, y, _, _ = g39.bar_geometry(side, *track[f])
            return (x, y, g39.BOX_Z)

        anchors[eid] = anchor
    bpy.context.view_layer.update()
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, G22.PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=lambda f: f"{track[f][0]:.3f}",
        audit={
            "card": CARD,
            "environment": "G-39 soap maker's counter (review soap_scene, no soaps)",
            "identity_entities": [e.id for e in objs],
            "camera_plane": audit.get("camera_plane"),
            "box_track": track,
        },
    )
