"""G-49 training design (new, no eval card): a kinetic sand table closing its outlines.

Concept (plan 6.3; seed "rope or wire on a pegboard"). Three candidates were written and
judged on whether a real object can do the source motion: the missing edge GROWS as a
straight stroke from one free end to the other, for every shape AT ONCE, with no hand.

1. Coloured cord strung round pegs on a pegboard (the seed). Rejected: the closing cord
   would have to travel across the board by itself; nothing on a pegboard can lay cord
   without a hand, and one stringing head could not close two or three shapes at once.
2. Educational drawing robots finishing their polygons in marker on a floor sheet.
   Rejected: a robot that reads at 512^2 (>= 48 canvas px) sits on the free end it starts
   from and on the vertex it closes, hiding both; marker on paper is the abstract diagram
   again.
3. **Chosen: a kinetic sand table.** A steel ball dragged by a magnet under the tray ploughs
   a groove through fine sand (the mechanism of commercial sand-art tables, hidden under
   the tray). Each shape's ball traced its outline from vertex ``i + 1`` round to vertex
   ``i`` and rests there, at the free end where its groove stops, so its frame-0 position
   is a given of the task, not a cue. It then rolls straight to the other free end; the
   groove appears behind it exactly as the source stroke grows (``t(f)``), one ball per
   shape, all at once. The ball (30 canvas px) is small next to the shortest edge (112).

Sibling distinction: G-50 (spurious edges) is a terrazzo lobby floor whose wet streaks dry
off; nothing is ploughed, nothing moves. Separation rule: no Out-of-Domain card uses sand,
a sand table or a living room; checked against G-202 (braided rope on a maple workbench),
G-169 (cords crossing on a lawn), G-54 (thread and buttons on a sewing table), G-247
(chalkboard), G-240 (leather on a green cutting mat), G-250 (acrylic templates) and the
other 44 Out-of-Domain cards in ``vendor_eval_r2/cards.json``.

Construction:

* **Sand** is one grid mesh (``GRID_PX`` canvas px per vertex) whose height is a function
  of the distance to the union of all grooves: a parabolic trough ``GROOVE_HW_PX`` wide
  and ``GROOVE_DEPTH_PX`` deep with a low pushed-up rim. Taking the minimum distance over
  every segment makes corners and the joint between the old groove and the new one
  seamless. The basis shape holds the outlines; one shape key per growth frame holds the
  outlines plus the partly ploughed closing edges, keyed 0/1 per frame (exact states, no
  handler). The sand shader darkens with depth below the surface (compacted, shadowed
  groove floor), so a groove reads under any light direction.
* **Balls**: polished steel, radius ``BALL_R_PX``, resting on the trough floor at the tip
  of the growing groove.
* **Table**: walnut bezel round the tray, brushed aluminium inner lip, warm LED strip under
  the lip (the grazing light such tables use), walnut apron and legs on a rug.
* **Context** (outside the tray): a fabric sofa behind the table, a potted plant, a side
  table with books and a cup, a woven wool rug with a border and an oak floor.
* **Revisions**: g49-probe1 rendered the sand near white and grainless (noise on the
  object's 0-1 coordinates was sub-pixel) so it read as plaster, the balls as white beads,
  and the PBR rug textures as red or grey floor tiles. g49-probe2: world-scale mottle and
  dark specks (``MOTTLE_PX``, ``SPECK_PX``), warmer sand tints, ``EXPOSURE_EV``, a larger
  darker steel ball, a procedural woven rug, and the record's mid key frame moved to t = 0.93
  (two 115 px star edges spanned 21-23 px at t = 0.74 once the ball covered the tip).
* **Masks**: the grooves are a deformation of the sand, not objects, so each task entity
  gets a geometric proxy that the mask pass paints and the beauty pass cannot see (a
  transparent shader): ``contour_k`` the union of capsules of half-width ``GROOVE_HW_PX``
  along its drawn edges, ``stroke_k`` one capsule from vertex ``i`` whose far end follows
  the drawn fraction (a shape key keyed to ``t(f)``), hidden while nothing is drawn. Props
  and balls occlude them in the mask pass as they occlude the grooves.

Colour: the five outline colours are not rendered (all grooves are sand). Colour carries
nothing in this task (each outline is one connected path with two free ends; the 1M audit
found no crossings), as O-34's dot colours; no entity is a colour-identity entity.

Anchors come from the record (canvas -> world), never from the animation: ``contour_k`` at
the midpoint of its longest drawn edge, ``stroke_k`` halfway along its drawn part.

Prompt: the v8 text with the first sentence and "a single straight line segment" mapped to
the sand table (``PROMPT_RULES``); both v8 variants are matched by every one of the 10,000
G-49 prompts (checked offline, 0 misses).

Nuisance variation (seeded): camera azimuth and elevation, sand tint, bezel wood, rug,
light power and the raking light's side.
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

FAMILY = "G-49"
VERSION = "g49-v2"
S = 10.0 / 1024  # world units per canvas px (the canvas is 10 units; 1 unit ~ 6 cm)
TRAY_MARGIN_PX = 28.0  # sand beyond the canvas on every side
TRAY_HALF = (512 + TRAY_MARGIN_PX) * S
BEZEL_W = 1.15
BEZEL_TOP = 0.34  # bezel top above the sand surface
TABLE_H = 7.2  # sand surface above the floor
GRID_PX = 2.0
GROOVE_HW_PX = 12.0
GROOVE_DEPTH_PX = 5.0
RIDGE_H_PX = 1.6
RIDGE_OUT = 1.8  # the rim ends at this multiple of the half-width
BALL_R_PX = 19.0
GROOVE_SHADE = 0.4  # linear albedo multiplier on the groove floor
PROXY_Z = 0.035  # mask proxies sit just above the highest rim
FILL = 0.97  # the bezel's top corners fill this share of the half-frame
SAND_TINTS = ((204, 184, 150), (196, 182, 156), (212, 196, 166))
MOTTLE_PX = 26.0  # sand colour mottle size, canvas px
SPECK_PX = 7.0  # dark grain spacing, canvas px
EXPOSURE_EV = -0.5  # g49-probe1 sand rendered near white
RUG_TINTS = ((168, 154, 132), (132, 128, 118), (150, 120, 96))
PROMPT_RULES = {
    "plural": [
        (
            "The scene shows geometric shapes.",
            "A kinetic sand table shows geometric shapes drawn as grooves in the sand by "
            "steel balls.",
        ),
        ("a single straight line segment", "a single straight groove"),
    ],
    "singular": [
        (
            "The scene shows a geometric shape.",
            "A kinetic sand table shows a geometric shape drawn as a groove in the sand by a "
            "steel ball.",
        ),
        ("a single straight line segment", "a single straight groove"),
    ],
}


def natural_prompt(v8: str) -> str:
    """The v8 prompt with the sand-table vocabulary (raises if a rule does not match)."""
    key = "singular" if "The scene shows a geometric shape." in v8 else "plural"
    return phrase_map(v8, PROMPT_RULES[key])


def to_world(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world XY (canvas centre at the origin, canvas y down = world -Y)."""
    return (x - 512) * S, (512 - y) * S


def seg_dist(px: np.ndarray, a: np.ndarray, bb: np.ndarray) -> np.ndarray:
    """Distance (px) from every point of ``px`` (N x 2) to segment a-b."""
    d = bb - a
    ll = float(d @ d)
    if ll < 1e-9:
        return np.hypot(*(px - a).T)
    t = np.clip(((px - a) @ d) / ll, 0.0, 1.0)
    q = a + t[:, None] * d
    return np.hypot(*(px - q).T)


def groove_height(d: np.ndarray) -> np.ndarray:
    """Sand height (canvas px, up positive) at distance ``d`` from the nearest groove axis."""
    w = GROOVE_HW_PX
    h = np.where(d < w, -GROOVE_DEPTH_PX * (1.0 - (d / w) ** 2), 0.0)
    rim = (d >= w) & (d < w * RIDGE_OUT)
    h[rim] = RIDGE_H_PX * np.sin(math.pi * (d[rim] - w) / (w * (RIDGE_OUT - 1.0)))
    return h


def contour_segments(rec: TaskRecord) -> list[tuple[np.ndarray, np.ndarray]]:
    """Every drawn edge of every outline (canvas px)."""
    out = []
    for e in rec.entities:
        if e.kind == "contour":
            path = [np.asarray(p, float) for p in e.attrs["path"]]
            out += list(zip(path[:-1], path[1:]))
    return out


def strokes(rec: TaskRecord) -> list:
    """The closing-edge entities."""
    return [e for e in rec.entities if e.kind == "closing_edge"]


def stroke_tip(e, f: int) -> np.ndarray:  # noqa: ANN001
    """Canvas position of the growing groove's tip on frame ``f``."""
    a = np.asarray(e.attrs["from"], float)
    bb = np.asarray(e.attrs["to"], float)
    return a + float(e.state(f)["scale"]) * (bb - a)


def growth_frames(rec: TaskRecord) -> list[int]:
    """Frames whose sand differs: the first frame of each distinct drawn fraction > 0."""
    seen, out = set(), []
    st0 = strokes(rec)[0]
    for f in range(rec.frames):
        t = round(float(st0.state(f)["scale"]), 5)
        if t > 0 and t not in seen:
            seen.add(t)
            out.append(f)
    return out


def sand_mesh(rec: TaskRecord, mat) -> tuple[bpy.types.Object, dict[int, str]]:  # noqa: ANN001
    """The ploughed sand grid with one shape key per growth state; frame -> key name."""
    n = int(round(2 * TRAY_HALF / (GRID_PX * S)))
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=n, y_subdivisions=n, size=2 * TRAY_HALF, location=(0, 0, 0)
    )
    ob = bpy.context.object
    ob.name = "Raked sand bed"
    bpy.ops.object.shade_smooth()
    me = ob.data
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    px = np.stack([co[:, 0] / S + 512, 512 - co[:, 1] / S], axis=1)
    d_static = np.full(len(px), 1e9)
    for a, bb in contour_segments(rec):
        d_static = np.minimum(d_static, seg_dist(px, a, bb))
    co[:, 2] = groove_height(d_static) * S
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    me.materials.append(mat)
    ob.shape_key_add(name="Basis", from_mix=False)
    keys: dict[int, str] = {}
    sts = strokes(rec)
    for f in growth_frames(rec):
        d = d_static.copy()
        for e in sts:
            a = np.asarray(e.attrs["from"], float)
            d = np.minimum(d, seg_dist(px, a, stroke_tip(e, f)))
        kco = co.copy()
        kco[:, 2] = groove_height(d) * S
        kb = ob.shape_key_add(name=f"Ploughed {f:02d}", from_mix=False)
        kb.data.foreach_set("co", kco.ravel())
        keys[f] = kb.name
    # Frame f shows the key of the last growth frame <= f (exact per-frame states).
    blocks = me.shape_keys.key_blocks
    order = sorted(keys)
    for f in range(rec.frames):
        active = max((g for g in order if g <= f), default=None)
        for g in order:
            kb = blocks[keys[g]]
            kb.value = 1.0 if g == active else 0.0
            kb.keyframe_insert("value", frame=f + 1)
    return ob, keys


def sand_material(tint: tuple[int, int, int]):  # noqa: ANN201
    """Fine sand: mottled grain with darker specks, darker with depth (groove floors).

    Texture coordinates are world positions, so the grain has a physical size: the mottle
    is ~``MOTTLE_PX`` canvas px across and the specks a few px (g49-probe1 used the
    object's 0-1 generated coordinates, which made the grain sub-pixel and the sand read as
    plaster).
    """
    m = bpy.data.materials.new(f"Fine table sand {tint}")
    m.use_nodes = True
    nt = m.node_tree
    n, lk = nt.nodes, nt.links
    bs = n.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.95
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    lk.new(geo.outputs["Position"], sep.inputs[0])
    depth = n.new("ShaderNodeMapRange")
    depth.inputs["From Min"].default_value = 0.0
    depth.inputs["From Max"].default_value = -GROOVE_DEPTH_PX * S
    depth.inputs["To Min"].default_value = 0.0
    depth.inputs["To Max"].default_value = 1.0
    lk.new(sep.outputs["Z"], depth.inputs["Value"])
    mottle = n.new("ShaderNodeTexNoise")
    mottle.inputs["Scale"].default_value = 1.0 / (MOTTLE_PX * S)
    mottle.inputs["Detail"].default_value = 3.0
    lk.new(geo.outputs["Position"], mottle.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = b.rgba(tuple(int(c * 0.84) for c in tint))
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = b.rgba(tint)
    lk.new(mottle.outputs["Fac"], ramp.inputs["Fac"])
    speck = n.new("ShaderNodeTexVoronoi")
    speck.inputs["Scale"].default_value = 1.0 / (SPECK_PX * S)
    lk.new(geo.outputs["Position"], speck.inputs["Vector"])
    pick = n.new("ShaderNodeSeparateColor")
    lk.new(speck.outputs["Color"], pick.inputs["Color"])
    few = n.new("ShaderNodeMath")
    few.operation = "GREATER_THAN"
    few.inputs[1].default_value = 0.82
    lk.new(pick.outputs["Red"], few.inputs[0])
    small = n.new("ShaderNodeMath")
    small.operation = "LESS_THAN"
    small.inputs[1].default_value = 0.42
    lk.new(speck.outputs["Distance"], small.inputs[0])
    dot = n.new("ShaderNodeMath")
    dot.operation = "MULTIPLY"
    lk.new(few.outputs[0], dot.inputs[0])
    lk.new(small.outputs[0], dot.inputs[1])
    grains = n.new("ShaderNodeMix")
    grains.data_type = "RGBA"
    grains.inputs["B"].default_value = b.rgba(tuple(int(c * 0.55) for c in tint))
    lk.new(dot.outputs[0], grains.inputs["Factor"])
    lk.new(ramp.outputs["Color"], grains.inputs["A"])
    dark = n.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    dark.blend_type = "MULTIPLY"
    # At full groove depth the albedo is multiplied by GROOVE_SHADE (linear).
    dark.inputs["B"].default_value = (GROOVE_SHADE, GROOVE_SHADE, GROOVE_SHADE, 1.0)
    lk.new(depth.outputs["Result"], dark.inputs["Factor"])
    lk.new(grains.outputs["Result"], dark.inputs["A"])
    lk.new(dark.outputs["Result"], bs.inputs["Base Color"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 1.0 / (1.5 * S)
    lk.new(geo.outputs["Position"], fine.inputs["Vector"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.6 * S
    lk.new(fine.outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def proxy_material():  # noqa: ANN201
    """Invisible to the beauty pass; the Workbench mask pass paints the object colour."""
    m = bpy.data.materials.get("G-49 mask proxy (transparent)")
    if m is not None:
        return m
    m = bpy.data.materials.new("G-49 mask proxy (transparent)")
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    tr = n.new("ShaderNodeBsdfTransparent")
    lk.new(tr.outputs[0], out.inputs["Surface"])
    return m


def capsule(a: tuple, bb: tuple, w: float, z: float, k: int = 8) -> list[tuple]:
    """Outline of a stadium round segment a-b (world XY), half-width ``w``, at height z."""
    ang = math.atan2(bb[1] - a[1], bb[0] - a[0])
    pts = []
    for j in range(k + 1):  # back cap round a
        t = ang + math.pi / 2 + math.pi * j / k
        pts.append((a[0] + w * math.cos(t), a[1] + w * math.sin(t), z))
    for j in range(k + 1):  # front cap round b
        t = ang - math.pi / 2 + math.pi * j / k
        pts.append((bb[0] + w * math.cos(t), bb[1] + w * math.sin(t), z))
    return pts


def fan(start: int, n: int) -> list[tuple[int, int, int]]:
    """Triangle fan over a convex ring of ``n`` vertices starting at index ``start``.

    Explicit triangles: a capsule whose far end is shape-keyed must not depend on how
    Blender would triangulate a (degenerate at rest) n-gon.
    """
    return [(start, start + j, start + j + 1) for j in range(1, n - 1)]


def contour_proxy(e, name: str) -> bpy.types.Object:  # noqa: ANN001
    """Union of capsules along a drawn outline (one convex fan per edge)."""
    path = [to_world(*p) for p in e.attrs["path"]]
    verts, faces = [], []
    for a, bb in zip(path[:-1], path[1:]):
        ring = capsule(a, bb, GROOVE_HW_PX * S, PROXY_Z)
        faces += fan(len(verts), len(ring))
        verts += ring
    return b.mesh(name, verts, faces, proxy_material())


def stroke_proxy(e, name: str, frames: int) -> bpy.types.Object:  # noqa: ANN001
    """A capsule from vertex ``i`` whose far end is keyed to the drawn fraction."""
    a = to_world(*e.attrs["from"])
    bb = to_world(*e.attrs["to"])
    z = PROXY_Z + 0.002
    full = capsule(a, bb, GROOVE_HW_PX * S, z)
    half = len(full) // 2
    ax, ay = a
    dx, dy = bb[0] - a[0], bb[1] - a[1]
    basis = full[:half] + [(x - dx, y - dy, z) for x, y, z in full[half:]]
    ob = b.mesh(name, basis, fan(0, len(basis)), proxy_material())
    ob.shape_key_add(name="Basis", from_mix=False)
    kb = ob.shape_key_add(name="Full edge", from_mix=False)
    for p, q in zip(kb.data, full):
        p.co = q
    for f in range(frames):
        t = float(e.state(f)["scale"])
        kb.value = t
        kb.keyframe_insert("value", frame=f + 1)
        on = bool(e.state(f).get("visible", True))
        ob.hide_render = not on
        ob.hide_viewport = not on
        ob.keyframe_insert("hide_render", frame=f + 1)
        ob.keyframe_insert("hide_viewport", frame=f + 1)
    return ob


def ball(e, name: str, frames: int, steel) -> bpy.types.Object:  # noqa: ANN001
    """Steel ball on the trough floor at the growing groove's tip."""
    r = BALL_R_PX * S
    zc = (-GROOVE_DEPTH_PX + BALL_R_PX) * S
    ob = b.sphere(name, (0, 0, zc), r, steel)
    for f in range(frames):
        x, y = to_world(*stroke_tip(e, f))
        ob.location = (x, y, zc)
        ob.keyframe_insert("location", frame=f + 1)
    return ob


def table(m: dict, rng) -> None:  # noqa: ANN001
    """Wooden bezel, brushed aluminium lip, LED strip, apron, legs and a brass dial."""
    wood = m["walnut"] if rng.random() < 0.6 else m["maple"]
    t, w = TRAY_HALF, BEZEL_W
    outer = t + w
    h, zc = BEZEL_TOP + 1.2, (BEZEL_TOP - 1.2) / 2
    for size, loc in (
        ((2 * outer, w, h), (0, t + w / 2, zc)),
        ((2 * outer, w, h), (0, -t - w / 2, zc)),
        ((w, 2 * t, h), (t + w / 2, 0, zc)),
        ((w, 2 * t, h), (-t - w / 2, 0, zc)),
    ):
        b.box("Wooden sand-table bezel", loc, size, wood, bevel=0.05)
    led = b.mat("Warm LED strip", (255, 214, 168), 0.4, emission=4.0)
    lip_h = BEZEL_TOP + 0.08
    for s in (-1, 1):
        b.box("Brushed aluminium tray lip", (0, s * (t - 0.03), lip_h / 2 - 0.08),
              (2 * t, 0.06, lip_h), m["alu"], bevel=0.005)  # fmt: skip
        b.box("Brushed aluminium tray lip", (s * (t - 0.03), 0, lip_h / 2 - 0.08),
              (0.06, 2 * t, lip_h), m["alu"], bevel=0.005)  # fmt: skip
        b.box("LED strip under the lip", (0, s * (t - 0.08), BEZEL_TOP * 0.7),
              (2 * t - 0.12, 0.035, 0.035), led, bevel=0)  # fmt: skip
        b.box("LED strip under the lip", (s * (t - 0.08), 0, BEZEL_TOP * 0.7),
              (0.035, 2 * t - 0.12, 0.035), led, bevel=0)  # fmt: skip
    b.box("Sand-table apron", (0, 0, -1.9), (2 * outer - 0.5, 2 * outer - 0.5, 1.4), wood,
          bevel=0.04)  # fmt: skip
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (outer - 0.75), sy * (outer - 0.75)
            b.box("Sand-table leg", (x, y, (-2.6 - TABLE_H) / 2), (0.62, 0.62, TABLE_H - 2.6),
                  wood, bevel=0.04)  # fmt: skip
    # The table's power and speed dial on the near rim.
    b.cyl("Brass speed dial", (outer - 0.95, -t - w / 2, BEZEL_TOP + 0.06), 0.24, 0.12, m["brass"])
    b.cyl("Speed dial cap", (outer - 0.95, -t - w / 2, BEZEL_TOP + 0.13), 0.13, 0.05, m["black_ptd"])


SOFA_FABRIC = ((96, 104, 112), (122, 98, 80), (78, 92, 82))


def room(m: dict, rng) -> list[str]:  # noqa: ANN001
    """Oak floor, rug, sofa behind the table, potted plant, side table with books and a mug.

    Everything stands outside the table's footprint (|x|, |y| > 6.42 units) and behind it,
    where the oblique camera sees it above the far rim.
    """
    floor_z = -TABLE_H
    oak = b.pbr("Wood051", (150, 112, 74), 0.25)
    b.box("Oak floorboards", (0, 0, floor_z - 0.1), (90, 90, 0.2), oak, bevel=0)
    tint = RUG_TINTS[rng.randrange(len(RUG_TINTS))]
    rug = st.a.surface(f"Woven wool rug {tint}", tint, 0.97, 140, 0.35)
    edge = st.a.surface(f"Rug border {tint}", tuple(int(c * 0.6) for c in tint), 0.97, 140, 0.35)
    b.box("Woven living-room rug", (0, 1.0, floor_z + 0.03), (30, 24, 0.06), rug, bevel=0.01)
    for sx, sy, w, d in ((0, 12.6, 30, 0.9), (0, -10.6, 30, 0.9), (14.6, 1.0, 0.9, 24),
                         (-14.6, 1.0, 0.9, 24)):
        b.box("Rug woven border", (sx, sy, floor_z + 0.065), (w, d, 0.012), edge, bevel=0)
    fabric = st.a.surface(
        "Sofa upholstery", SOFA_FABRIC[rng.randrange(len(SOFA_FABRIC))], 0.95, 60, 0.12
    )
    sy = 15.0  # seat front at sy - 3.5 = 11.5
    b.box("Sofa base", (0, sy, floor_z + 2.4), (26, 7.0, 2.6), fabric, bevel=0.25)
    for i in range(3):
        b.box("Sofa seat cushion", (-8.2 + 8.2 * i, sy - 0.4, floor_z + 4.1), (8.0, 6.2, 1.1),
              fabric, bevel=0.35)  # fmt: skip
        b.box("Sofa back cushion", (-8.2 + 8.2 * i, sy + 2.1, floor_z + 6.4), (7.8, 1.6, 4.0),
              fabric, bevel=0.45)  # fmt: skip
    b.box("Sofa backrest", (0, sy + 3.2, floor_z + 5.6), (26, 1.2, 6.0), fabric, bevel=0.4)
    for x in (-13.6, 13.6):
        b.box("Sofa armrest", (x, sy, floor_z + 4.3), (1.8, 7.0, 3.4), fabric, bevel=0.4)
    for x in (-12.4, 12.4):
        for y in (sy - 3.0, sy + 3.0):
            b.cyl("Sofa foot", (x, y, floor_z + 0.55), 0.3, 1.1, m["walnut"])
    va.plant((-9.8 + rng.uniform(-0.3, 0.3), 8.8, floor_z), scale=6.0)
    tx, ty = 9.6 + rng.uniform(-0.3, 0.3), 8.8
    top = floor_z + 9.0
    b.cyl("Side table top", (tx, ty, top), 2.0, 0.28, m["walnut"], vertices=48)
    b.cyl("Side table stem", (tx, ty, (top + floor_z) / 2), 0.24, top - floor_z, m["black_ptd"])
    b.cyl("Side table foot", (tx, ty, floor_z + 0.08), 1.2, 0.16, m["black_ptd"], vertices=48)
    for j, col in enumerate(((42, 70, 98), (150, 60, 44), (226, 214, 190))):
        bk = b.box("Hardback book", (tx - 0.3, ty + 0.1 * j, top + 0.3 + 0.32 * j),
                   (2.2 - 0.25 * j, 1.6, 0.3), st.tint("Book cloth", col, 0.7), bevel=0.03)  # fmt: skip
        bk.rotation_euler.z = 0.12 * (j - 1)
    va.cup((tx + 0.9, ty - 1.0, top + 0.15), scale=2.0)
    return ["sofa", "potted plant", "side table with books and a cup", "rug", "brass dial"]


def frame_camera(rng, corners: list[tuple]) -> bpy.types.Object:  # noqa: ANN001
    """Oblique perspective camera; the lens is fitted so every corner lies inside FILL."""
    az = math.radians(-90 + rng.uniform(-6, 6))
    el = math.radians(rng.uniform(60, 66))
    dist = 30.0
    target = Vector((0.0, 0.6, 0.0))
    loc = target + dist * Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az),
                                  math.sin(el)))  # fmt: skip
    cam = b.camera(tuple(loc), tuple(target), 50)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    worst = 0.0
    for p in corners:
        c = inv @ Vector(p)
        worst = max(worst, abs(c.x / -c.z), abs(c.y / -c.z))
    cam.data.lens = 18.0 * FILL / worst
    cam.data.clip_end = 400
    return cam


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the sand-table scene for one record."""
    rng = ctx.rng("g49")
    m = st.mats()
    tint = SAND_TINTS[rng.randrange(len(SAND_TINTS))]
    sand = sand_material(tint)
    sand_ob, keys = sand_mesh(rec, sand)
    table(m, rng)
    props = room(m, rng)
    steel = b.mat("Polished steel ball", (176, 180, 186), 0.12, 1.0)
    entity_objects: dict[str, list] = {}
    anchors = {}
    for e in rec.entities:
        if e.kind == "contour":
            entity_objects[e.id] = [contour_proxy(e, f"Mask proxy {e.id}")]
            path = e.attrs["path"]
            j = max(range(len(path) - 1), key=lambda i: math.dist(path[i], path[i + 1]))
            mx, my = to_world((path[j][0] + path[j + 1][0]) / 2, (path[j][1] + path[j + 1][1]) / 2)
            anchors[e.id] = lambda f, mx=mx, my=my: (mx, my, PROXY_Z)
        elif e.kind == "closing_edge":
            entity_objects[e.id] = [stroke_proxy(e, f"Mask proxy {e.id}", rec.frames)]
            ball(e, f"Steel sand-table ball {e.id[-1]}", rec.frames, steel)

            def mid(f: int, e=e) -> tuple[float, float, float]:
                a = np.asarray(e.attrs["from"], float)
                x, y = to_world(*((a + stroke_tip(e, f)) / 2))
                return (x, y, PROXY_Z + 0.002)

            anchors[e.id] = mid
    outer = TRAY_HALF + BEZEL_W
    corners = [(sx * outer, sy * outer, BEZEL_TOP) for sx in (-1, 1) for sy in (-1, 1)]
    cam = frame_camera(rng, corners)
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    b.studio("art_studio_2k.hdr", jitter(rng, 0.55, 0.12))
    side = -1.0 if rng.random() < 0.5 else 1.0
    b.area("Raking window light", (side * 17.0, 7.0, 5.5), jitter(rng, 5200, 0.12), 5.0,
           (0, 0, 0), (1.0, 0.97, 0.92))  # fmt: skip
    b.area("Ceiling softbox", (0, -2.0, 14.0), jitter(rng, 1400, 0.12), 9.0)
    sts = strokes(rec)

    def key(f: int) -> str:
        return repr([round(float(e.state(f)["scale"]), 5) for e in sts])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=natural_prompt(rec.prompt),
        audit={
            "identity_entities": [],  # outline colours are not rendered (see docstring)
            "sand_tint": list(tint),
            "sand_vertices": len(sand_ob.data.vertices),
            "shape_keys": len(keys),
            "props": props,
            "world_per_px": S,
            "lens_mm": round(cam.data.lens, 2),
        },
        state_key=key,
    )
