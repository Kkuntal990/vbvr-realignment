"""G-50 training design (new, no eval card): wet streaks drying off a terrazzo lobby floor.

Concept (plan 6.3; seed "chalk lines on a cutting table"). The source fades every spurious
curve UNIFORMLY (alpha ``(43 - f) / 38``), all at once, while the straight edges and the
shapes stay. Three candidates were judged on whether a real line can do that by itself:

1. Tailor's chalk lines on a cutting table (the seed). Rejected: chalk leaves only when it
   is brushed or steamed off, which removes the line progressively along the tool's path
   and needs a hand or a tool; and a tailor's table with fabric is the Out-of-Domain G-217
   environment and kit (the green cutting mat is G-240's).
2. A projected or shadow line that dims. Rejected: dimming is uniform, but light is not a
   physical line (the curve must read as a real mark), and a shadow needs a visible caster
   that would stay after the fade.
3. **Chosen: a wet streak on a honed terrazzo floor.** Water darkens porous stone and dries
   away by itself, everywhere along the streak at once: the source's uniform fade with no
   tool and no hand. A lobby floor with inlaid terrazzo shapes outlined by dark border
   bands is a real, common floor; a mop bucket and a yellow wet-floor sign explain why it
   is wet. The streak darkens whatever it lies on (pale field, pastel inlay, dark band),
   as water does, and its sheen goes with it.

Sibling distinction: G-49 (complete a contour) is a kinetic sand table in a living room
where steel balls plough grooves; here nothing moves and nothing is drawn. Separation rule:
no Out-of-Domain card uses a terrazzo floor, a lobby or water marks; checked against G-217
(shirt placket, tailor table), G-240 (leather on a green mat), G-247 (chalkboard), G-250
(acrylic templates), G-223 (violin staves), G-248 (iced biscuits), G-140/G-221 (canvases)
and the other Out-of-Domain cards in ``vendor_eval_r2/cards.json``.

Construction:

* **Floor**: a cream terrazzo field (procedural Voronoi chips). Each shape is an inlay:
  the polygon minus a ``BAND_PX`` border band (inset polygon, pastel terrazzo in the
  record's fill colour) and the band itself (dark terrazzo in the outline colour), flush
  with the field (``INLAY_Z`` above it, no coplanar faces).
* **Wet streaks**: one wetness image per clip, rasterised in numpy from the record's curve
  points (round-capped polyline ``WET_PX`` wide over the canvas plus ``WET_MARGIN_PX``),
  read by every floor material through one node group. Wetness multiplies the albedo by
  ``WET_SHADE`` and lowers the roughness (water film); the group's ``Fade`` value is keyed
  to the record's alpha per frame, so every streak dries at once.
* **Context** (outside the canvas and the streak margin, along the back wall where the
  oblique camera sees it above the far edge): wall with skirting and a panelled door, a
  slatted bench, a planter, a yellow A-frame wet-floor sign, a mop bucket with wringer and
  mop.
* **Camera** (g50-probe2 onwards): perspective, elevation 56-62 deg, lens fitted so the
  canvas corners fill ``FILL`` of the half-frame; AgX view at ``EXPOSURE_EV``.
  g50-probe1 (canvas +/- 5.3 at 0.88, elevation 51-58) left a small star's streak 19 px
  across at 512^2, under the verifier's 24 px floor, and the 11 px, 0.42-shade streaks read
  as faint pencil marks: now ``WET_PX`` 15, a darker field and stronger inlay colours.
  g50-probe2's 0.2 shade read as dark marker; ``WET_SHADE`` 0.26 plus a clerestory light
  on the camera's mirror path gives the water film a sheen the dry floor lacks.
* **Masks**: ``tile_k`` is the inlay fill and ``border_k`` the band (real geometry). The
  streak is a material state, not an object, so ``streak_k`` gets a geometric proxy that
  the mask pass paints and the beauty pass cannot see (transparent shader): capsules
  ``WET_PX`` wide along its segments, hidden from the frame the fade ends.

Colour: fills and bands keep a natural terrazzo version of the record colours (rose, pale
blue, dove grey; black, navy, charcoal), but no entity is a colour-identity entity: the task
is which line goes, not which colour.

Prompt: the v8 text with the shape, curve and "Keep the shapes" vocabulary mapped to the
floor (``PROMPT_RULES``, singular and plural variants); every one of the 10,000 G-50 prompts
matches its variant (checked offline, 0 misses). The singular v8 slip "Keep the shapes
fixed" (3,302 clips) becomes "Keep the inlay fixed".

Nuisance variation (seeded): camera azimuth and elevation, field tint, light power,
prop jitter.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import stage as st
import v2_assets as va
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-50"
VERSION = "g50-v3"
S = 10.0 / 1024  # world units per canvas px (the canvas is 10 units; 1 unit ~ 30 cm)
BAND_PX = 11.0
WET_PX = 15.0  # g50-probe1: 11 px streaks read as faint pencil marks
WET_MARGIN_PX = 64.0
WET_RES = 1536
WET_SHADE = 0.26  # linear albedo multiplier under a full water film (probe1 0.42: too faint;
# probe2 0.2 read as dark marker rather than water)
EXPOSURE_EV = -0.4  # g50-probe1 rendered the field near white
INLAY_Z = 0.004
PROXY_Z = 0.008
FILL = 0.92  # canvas corners fill this share of the half-frame (probe1 0.88 on +/-5.3 left a
# small star's streak 19 px across at 512^2)
WALL_Y = 7.2
FIELD_TINTS = ((206, 199, 184), (198, 196, 188), (212, 203, 186))
FILL_TERRAZZO = {
    (173, 216, 230): (118, 166, 204),
    (200, 200, 200): (160, 160, 158),
    (255, 182, 193): (220, 138, 150),
}
BAND_TERRAZZO = {(0, 0, 0): (30, 30, 32), (0, 0, 139): (28, 36, 96), (50, 50, 50): (64, 64, 66)}
COMMON_RULES = [
    ("an irregular spurious spline curve drawn on top of it",
     "an irregular spurious wet streak running over it"),
    ("identify the spurious spline curve(s)", "identify the spurious wet streak(s)"),
    ("fade out the spline curve(s)", "fade out the wet streak(s)"),
]  # fmt: skip
PROMPT_RULES = {
    "plural": [
        ("The scene shows geometric shapes.",
         "A terrazzo lobby floor shows geometric shapes inlaid with dark border bands."),
        *COMMON_RULES,
        ("Keep the shapes fixed", "Keep the inlays fixed"),
    ],
    "singular": [
        ("The scene shows a geometric shape.",
         "A terrazzo lobby floor shows a geometric shape inlaid with a dark border band."),
        *COMMON_RULES,
        ("Keep the shapes fixed", "Keep the inlay fixed"),
    ],
}  # fmt: skip


def natural_prompt(v8: str) -> str:
    """The v8 prompt with the floor vocabulary (raises if a rule does not match)."""
    key = "singular" if "The scene shows a geometric shape." in v8 else "plural"
    return phrase_map(v8, PROMPT_RULES[key])


def to_world(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world XY (canvas centre at the origin, canvas y down = world -Y)."""
    return (x - 512) * S, (512 - y) * S


def inset(poly: list[list[float]], w: float) -> list[list[float]]:
    """``poly`` (canvas px) with every edge moved ``w`` px inwards (mitred corners)."""
    p = np.asarray(poly, float)
    n = len(p)
    area = 0.5 * sum(p[i, 0] * p[(i + 1) % n, 1] - p[(i + 1) % n, 0] * p[i, 1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    lines = []
    for i in range(n):
        a, c = p[i], p[(i + 1) % n]
        d = (c - a) / np.linalg.norm(c - a)
        # Inward normal: left of the edge for a positive (y-down) area, right otherwise.
        nrm = sgn * np.array([-d[1], d[0]])
        lines.append((a + nrm * w, d))
    out = []
    for i in range(n):
        (p0, d0), (p1, d1) = lines[i - 1], lines[i]
        den = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(den) < 1e-9:
            out.append(list(p1))
            continue
        t = ((p1[0] - p0[0]) * d1[1] - (p1[1] - p0[1]) * d1[0]) / den
        out.append([float(p0[0] + t * d0[0]), float(p0[1] + t * d0[1])])
    return out


def wet_raster(rec: TaskRecord) -> np.ndarray:
    """Wetness in [0, 1] on a WET_RES^2 grid over the canvas +/- WET_MARGIN_PX (row 0 = top).

    Round-capped polylines ``WET_PX`` wide with a 1.5 px soft edge, from each curve's points.
    """
    lo, span = -WET_MARGIN_PX, 1024 + 2 * WET_MARGIN_PX
    k = WET_RES / span  # image px per canvas px
    dist = np.full((WET_RES, WET_RES), np.inf, np.float32)
    half = WET_PX / 2 * k
    pad = int(math.ceil(half + 3))
    for e in rec.entities:
        if e.kind != "spurious_curve":
            continue
        pts = (np.asarray(e.attrs["points"], float) - lo) * k
        for a, c in zip(pts[:-1], pts[1:]):
            x0 = max(int(min(a[0], c[0])) - pad, 0)
            x1 = min(int(max(a[0], c[0])) + pad + 1, WET_RES)
            y0 = max(int(min(a[1], c[1])) - pad, 0)
            y1 = min(int(max(a[1], c[1])) + pad + 1, WET_RES)
            if x0 >= x1 or y0 >= y1:
                continue
            ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
            d = c - a
            ll = float(d @ d) or 1e-9
            t = np.clip(((xs - a[0]) * d[0] + (ys - a[1]) * d[1]) / ll, 0, 1)
            dd = np.hypot(xs - (a[0] + t * d[0]), ys - (a[1] + t * d[1]))
            dist[y0:y1, x0:x1] = np.minimum(dist[y0:y1, x0:x1], dd)
    soft = 1.5 * k
    return np.clip((half - dist) / soft + 0.5, 0.0, 1.0)


def wet_image(rec: TaskRecord) -> bpy.types.Image:
    """A fresh Non-Color image of the wetness raster (older G-50 images are removed)."""
    for im in list(bpy.data.images):
        if im.name.startswith("G-50 wet mask"):
            bpy.data.images.remove(im)
    w = wet_raster(rec)[::-1]  # Blender rows run bottom-up
    img = bpy.data.images.new(f"G-50 wet mask {rec.clip_id}", WET_RES, WET_RES, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.empty((WET_RES, WET_RES, 4), np.float32)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = w
    rgba[..., 3] = 1.0
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    return img


def wetness_group(img: bpy.types.Image, alphas: list[float]) -> bpy.types.NodeTree:
    """Node group ``Wet`` = wetness image at the shading point x ``Fade`` (keyed per frame)."""
    g = bpy.data.node_groups.new("G-50 wetness", "ShaderNodeTree")
    g.interface.new_socket(name="Wet", in_out="OUTPUT", socket_type="NodeSocketFloat")
    n, lk = g.nodes, g.links
    out = n.new("NodeGroupOutput")
    geo = n.new("ShaderNodeNewGeometry")
    span = (1024 + 2 * WET_MARGIN_PX) * S
    scale = n.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1.0 / span
    lk.new(geo.outputs["Position"], scale.inputs[0])
    shift = n.new("ShaderNodeVectorMath")
    shift.operation = "ADD"
    shift.inputs[1].default_value = (0.5, 0.5, 0.0)
    lk.new(scale.outputs["Vector"], shift.inputs[0])
    tex = n.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "CLIP"
    tex.interpolation = "Linear"
    lk.new(shift.outputs["Vector"], tex.inputs["Vector"])
    fade = n.new("ShaderNodeValue")
    fade.name = "Fade"
    mul = n.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    lk.new(tex.outputs["Color"], mul.inputs[0])
    lk.new(fade.outputs[0], mul.inputs[1])
    lk.new(mul.outputs[0], out.inputs[0])
    for f, a in enumerate(alphas):
        fade.outputs[0].default_value = float(a)
        fade.outputs[0].keyframe_insert("default_value", frame=f + 1)
    return g


def terrazzo(name: str, base: tuple, group: bpy.types.NodeTree, rough: float = 0.5):  # noqa: ANN201
    """Honed terrazzo: Voronoi marble chips in ``base`` cement, darkened and glossed when wet."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    bs = n.get("Principled BSDF")
    geo = n.new("ShaderNodeNewGeometry")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 15.0
    lk.new(geo.outputs["Position"], vor.inputs["Vector"])
    small = n.new("ShaderNodeMath")
    small.operation = "LESS_THAN"
    small.inputs[1].default_value = 0.34
    lk.new(vor.outputs["Distance"], small.inputs[0])
    pick = n.new("ShaderNodeSeparateColor")
    lk.new(vor.outputs["Color"], pick.inputs["Color"])
    some = n.new("ShaderNodeMath")
    some.operation = "GREATER_THAN"
    some.inputs[1].default_value = 0.42
    lk.new(pick.outputs["Red"], some.inputs[0])
    chip = n.new("ShaderNodeMath")
    chip.operation = "MULTIPLY"
    lk.new(small.outputs[0], chip.inputs[0])
    lk.new(some.outputs[0], chip.inputs[1])
    shade = n.new("ShaderNodeValToRGB")
    shade.color_ramp.elements[0].color = b.rgba(tuple(int(c * 0.5) for c in base))
    shade.color_ramp.elements[1].color = b.rgba(tuple(min(255, int(c * 1.12 + 12)) for c in base))
    lk.new(pick.outputs["Green"], shade.inputs["Fac"])
    grain = n.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 90.0
    lk.new(geo.outputs["Position"], grain.inputs["Vector"])
    cement = n.new("ShaderNodeValToRGB")
    cement.color_ramp.elements[0].color = b.rgba(tuple(int(c * 0.93) for c in base))
    cement.color_ramp.elements[1].color = b.rgba(base)
    lk.new(grain.outputs["Fac"], cement.inputs["Fac"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    lk.new(chip.outputs[0], mix.inputs["Factor"])
    lk.new(cement.outputs["Color"], mix.inputs["A"])
    lk.new(shade.outputs["Color"], mix.inputs["B"])
    wet = n.new("ShaderNodeGroup")
    wet.node_tree = group
    dark = n.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    dark.blend_type = "MULTIPLY"
    dark.inputs["B"].default_value = (WET_SHADE, WET_SHADE, WET_SHADE, 1.0)
    lk.new(wet.outputs[0], dark.inputs["Factor"])
    lk.new(mix.outputs["Result"], dark.inputs["A"])
    lk.new(dark.outputs["Result"], bs.inputs["Base Color"])
    gloss = n.new("ShaderNodeMapRange")
    gloss.inputs["To Min"].default_value = rough
    gloss.inputs["To Max"].default_value = 0.07
    lk.new(wet.outputs[0], gloss.inputs["Value"])
    lk.new(gloss.outputs["Result"], bs.inputs["Roughness"])
    return m


def proxy_material():  # noqa: ANN201
    """Invisible to the beauty pass; the Workbench mask pass paints the object colour."""
    m = bpy.data.materials.get("G-50 mask proxy (transparent)")
    if m is not None:
        return m
    m = bpy.data.materials.new("G-50 mask proxy (transparent)")
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    tr = n.new("ShaderNodeBsdfTransparent")
    lk.new(tr.outputs[0], out.inputs["Surface"])
    return m


def capsule(a: tuple, c: tuple, w: float, z: float, k: int = 6) -> list[tuple]:
    """Outline of a stadium round segment a-c (world XY), half-width ``w``, at height z."""
    ang = math.atan2(c[1] - a[1], c[0] - a[0])
    pts = []
    for j in range(k + 1):
        t = ang + math.pi / 2 + math.pi * j / k
        pts.append((a[0] + w * math.cos(t), a[1] + w * math.sin(t), z))
    for j in range(k + 1):
        t = ang - math.pi / 2 + math.pi * j / k
        pts.append((c[0] + w * math.cos(t), c[1] + w * math.sin(t), z))
    return pts


def inside_margin(p: list[float]) -> bool:
    """Whether canvas point ``p`` lies in the wetness raster."""
    return all(-WET_MARGIN_PX <= v <= 1024 + WET_MARGIN_PX for v in p)


def streak_proxy(e, name: str, frames: int) -> bpy.types.Object:  # noqa: ANN001
    """Capsules along the curve's rasterised segments; hidden once the fade ends."""
    verts, faces = [], []
    pts = e.attrs["points"]
    for a, c in zip(pts[:-1], pts[1:]):
        if not (inside_margin(a) and inside_margin(c)):
            continue
        ring = capsule(to_world(*a), to_world(*c), WET_PX / 2 * S, PROXY_Z)
        faces += [(len(verts), len(verts) + j, len(verts) + j + 1) for j in range(1, len(ring) - 1)]
        verts += ring
    ob = b.mesh(name, verts, faces, proxy_material())
    for f in range(frames):
        on = bool(e.state(f).get("visible", True))
        ob.hide_render = not on
        ob.hide_viewport = not on
        ob.keyframe_insert("hide_render", frame=f + 1)
        ob.keyframe_insert("hide_viewport", frame=f + 1)
    return ob


def inlay(tile, border, fill_mat, band_mat) -> tuple:  # noqa: ANN001
    """The fill (inset polygon) and the band between it and the outline, as two meshes."""
    poly = tile.attrs["vertices"]
    inner = inset(poly, BAND_PX)
    n = len(poly)
    outer_w = [(*to_world(*p), INLAY_Z) for p in poly]
    inner_w = [(*to_world(*p), INLAY_Z) for p in inner]
    fill = b.mesh(f"Terrazzo inlay {tile.id}", inner_w, [tuple(range(n))], fill_mat)
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    band = b.mesh(f"Terrazzo border band {border.id}", outer_w + inner_w, faces, band_mat)
    return fill, band, inner


def wet_floor_sign(m: dict, loc: tuple, yaw: float) -> None:
    """Yellow folding A-frame sign: two panels hinged at the top, handle, lettering in front."""
    root = b.root("Wet floor caution sign", loc)
    root.rotation_euler.z = yaw
    yellow = b.mat("Caution sign yellow plastic", (238, 186, 20), 0.45)
    h, foot = 2.0, 0.45  # panel height, half of the spread at the floor
    tilt = math.atan2(foot, h)
    for s in (-1, 1):
        # The pivot sits on the hinge; the panel hangs from it towards its own side.
        pivot = b.root("Caution sign hinge", (0, 0, h), root)
        pivot.rotation_euler.x = -s * tilt
        b.box("Caution sign panel", (0, s * 0.03, -h / 2), (1.0, 0.05, h), yellow, pivot,
              bevel=0.03)  # fmt: skip
        if s < 0:
            b.text("Caution sign lettering", "CAUTION", (0, -0.06, -0.62), 0.17, m["black"],
                   pivot, plane="XZ")  # fmt: skip
            b.text("Caution sign lettering", "WET FLOOR", (0, -0.06, -1.08), 0.15, m["black"],
                   pivot, plane="XZ")  # fmt: skip
    b.box("Caution sign handle", (0, 0, h + 0.07), (0.42, 0.1, 0.14), yellow, root, bevel=0.03)


def mop_bucket(m: dict, loc: tuple) -> None:
    """Rolling mop bucket with a wringer press and a mop leaning in it."""
    root = b.root("Mop bucket with wringer", loc)
    blue = b.mat("Mop bucket plastic", (36, 92, 170), 0.5)
    grey = b.mat("Wringer grey plastic", (120, 124, 128), 0.5)
    b.box("Mop bucket tub", (0, 0, 0.62), (1.5, 1.05, 1.0), blue, root, bevel=0.12)
    b.box("Dirty water in bucket", (0, 0, 1.08), (1.3, 0.86, 0.04),
          b.mat("Grey mop water", (92, 96, 88), 0.08), root, bevel=0)  # fmt: skip
    for x in (-0.6, 0.6):
        for y in (-0.4, 0.4):
            b.cyl("Bucket castor", (x, y, 0.08), 0.08, 0.1, m["black"], root, axis="X")
    b.box("Wringer press", (0.38, 0, 1.38), (0.6, 0.9, 0.55), grey, root, bevel=0.06)
    b.tube("Wringer lever", [(0.6, 0.0, 1.6), (0.75, 0.0, 2.6)], 0.04, m["steel"], root)
    b.tube("Mop handle", [(-0.3, 0.1, 0.9), (-0.55, 0.55, 4.2)], 0.045, m["alu"], root)


def bench(m: dict, loc: tuple) -> None:
    """Slatted oak bench on black steel legs, against the wall."""
    root = b.root("Lobby bench", loc)
    for j in range(4):
        b.box("Oak bench slat", (0, -0.45 + 0.3 * j, 1.5), (5.0, 0.24, 0.12), m["maple"], root,
              bevel=0.02)  # fmt: skip
    for x in (-2.1, 2.1):
        b.box("Steel bench leg", (x, 0, 0.72), (0.12, 1.1, 1.44), m["black_ptd"], root, bevel=0.01)
        b.box("Steel bench foot", (x, 0, 0.04), (0.2, 1.2, 0.08), m["black_ptd"], root, bevel=0.01)


def lobby(m: dict, rng) -> list[str]:  # noqa: ANN001
    """Back wall with skirting and a door, bench, planter, wet-floor sign, mop bucket."""
    plaster = st.a.surface("Lobby wall plaster", (214, 210, 200), 0.9, 30, 0.05)
    b.box("Lobby back wall", (0, WALL_Y + 0.15, 4.5), (60, 0.3, 9.0), plaster, bevel=0)
    b.box("Lobby skirting", (0, WALL_Y - 0.03, 0.3), (60, 0.1, 0.6), m["walnut"], bevel=0.01)
    dx = 3.3 + rng.uniform(-0.3, 0.3)
    b.box("Door frame", (dx, WALL_Y - 0.06, 3.6), (3.6, 0.16, 7.2), m["walnut"], bevel=0.03)
    door = b.mat("Painted door", (70, 86, 92), 0.45)
    b.box("Door leaf", (dx, WALL_Y - 0.13, 3.5), (3.0, 0.08, 7.0), door, bevel=0.02)
    for z in (1.6, 4.9):
        b.box("Door panel moulding", (dx, WALL_Y - 0.18, z), (2.2, 0.04, 2.6), door, bevel=0.04)
    b.cyl("Door handle", (dx + 1.1, WALL_Y - 0.22, 3.4), 0.07, 0.4, m["brass"], axis="X")
    # Everything stands along the back wall, outside the canvas and its streak margin
    # (|x|, |y| <= 5.625), where the oblique camera sees it above the far edge.
    bench(m, (-1.0 + rng.uniform(-0.2, 0.2), WALL_Y - 0.75, 0))
    va.plant((-6.5, WALL_Y - 0.95, 0), scale=2.0)
    wet_floor_sign(m, (6.2, 6.15, 0), math.radians(rng.uniform(-25, 5)))
    mop_bucket(m, (-4.55, 6.4, 0))
    return ["back wall with door", "bench", "planter", "wet-floor sign", "mop bucket"]


def frame_camera(rng) -> bpy.types.Object:  # noqa: ANN001
    """Oblique perspective camera; the lens is fitted so the canvas corners lie inside FILL."""
    az = math.radians(-90 + rng.uniform(-6, 6))
    el = math.radians(rng.uniform(56, 62))
    target = Vector((0.0, 0.4, 0.0))
    loc = target + 22.0 * Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az),
                                  math.sin(el)))  # fmt: skip
    cam = b.camera(tuple(loc), tuple(target), 50)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    worst = 0.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = inv @ Vector((sx * 5.0, sy * 5.0, 0.0))
            worst = max(worst, abs(c.x / -c.z), abs(c.y / -c.z))
    cam.data.lens = 18.0 * FILL / worst
    cam.data.clip_end = 400
    return cam


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the terrazzo lobby scene for one record."""
    rng = ctx.rng("g50")
    m = st.mats()
    streaks = [e for e in rec.entities if e.kind == "spurious_curve"]
    alphas = [float(streaks[0].state(f).get("alpha", 0.0)) for f in range(rec.frames)]
    group = wetness_group(wet_image(rec), alphas)
    field_tint = FIELD_TINTS[rng.randrange(len(FIELD_TINTS))]
    field = terrazzo("Cream terrazzo field", field_tint, group)
    b.box("Terrazzo lobby floor", (0, 0, -0.1), (60, 60, 0.2), field, bevel=0)
    entity_objects: dict[str, list] = {}
    anchors = {}
    mats: dict[tuple, object] = {}
    for tile in [e for e in rec.entities if e.kind == "tile"]:
        border = rec.entity(tile.id.replace("tile_", "border_"))
        fc, bc = tuple(tile.color), tuple(border.color)
        if ("fill", fc) not in mats:
            mats[("fill", fc)] = terrazzo(f"Inlay terrazzo {fc}", FILL_TERRAZZO.get(fc, fc), group)
        if ("band", bc) not in mats:
            mats[("band", bc)] = terrazzo(
                f"Border band terrazzo {bc}", BAND_TERRAZZO.get(bc, bc), group, 0.42
            )
        fill, band, inner = inlay(tile, border, mats[("fill", fc)], mats[("band", bc)])
        entity_objects[tile.id] = [fill]
        entity_objects[border.id] = [band]
        cx, cy = to_world(*np.mean(np.asarray(inner, float), axis=0))
        anchors[tile.id] = lambda f, cx=cx, cy=cy: (cx, cy, INLAY_Z)
        poly = tile.attrs["vertices"]
        j = (int(rec.entity(tile.id.replace("tile_", "streak_")).attrs["edge_index"]) + 1) % len(
            poly
        )
        mid = (np.asarray(poly[j]) + np.asarray(poly[(j + 1) % len(poly)])) / 2
        mid_in = (np.asarray(inner[j]) + np.asarray(inner[(j + 1) % len(inner)])) / 2
        bx, by = to_world(*((mid + mid_in) / 2))
        anchors[border.id] = lambda f, bx=bx, by=by: (bx, by, INLAY_Z)
    for e in streaks:
        entity_objects[e.id] = [streak_proxy(e, f"Mask proxy {e.id}", rec.frames)]
        pts = [p for p in e.attrs["points"] if all(30 <= v <= 994 for v in p)]
        pts = pts or e.attrs["points"]
        px, py = to_world(*pts[len(pts) // 2])
        anchors[e.id] = lambda f, px=px, py=py: (px, py, PROXY_Z)
    props = lobby(m, rng)
    cam = frame_camera(rng)
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    b.studio("art_studio_2k.hdr", jitter(rng, 0.45, 0.12))
    for x in (-4.5, 4.5):
        b.area("Lobby ceiling panel", (x, 1.5, 12.0), jitter(rng, 1100, 0.1), 5.0)
    b.area("Lobby window light", (-16.0, -6.0, 9.0), jitter(rng, 2000, 0.12), 6.0,
           (0, 0, 0), (1.0, 0.97, 0.93))  # fmt: skip
    # A clerestory light high behind the wall, on the camera's mirror path: the glossy water
    # film catches it, the honed dry floor does not (g50-probe2 showed no sheen at all).
    b.area("Clerestory skylight", (0.0, 11.0, 17.0), jitter(rng, 1400, 0.1), 9.0,
           (0, 0, 0), (0.96, 0.98, 1.0))  # fmt: skip

    def key(f: int) -> str:
        return f"{alphas[f]:.5f}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=natural_prompt(rec.prompt),
        audit={
            "identity_entities": [],  # colour does not decide which line goes
            "field_tint": list(field_tint),
            "props": props,
            "world_per_px": S,
            "lens_mm": round(cam.data.lens, 2),
            "wet_px": WET_PX,
            "band_px": BAND_PX,
        },
        state_key=key,
    )
