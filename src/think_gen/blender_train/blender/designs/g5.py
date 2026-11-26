"""G-5 training design: the eval "Craft-room color placement" (card ``G-5-S1``).

Eval review scene ``craft_placement``.

Transferred unchanged: the eval builder ``review_settings.placement_scene`` (maple craft
counter, studio props - folded linen, paint brushes, sketchbook, brush pot, scissors -
familiar craft objects in the record's shapes: rubber play ball for a circle, gift box for a
square, hardcover sketchbook for a rectangle, triangular zip pencil pouch for a triangle;
flat colour-matched star decals as destinations; ``art_studio_2k`` HDRI, top-down "tilt"
orthographic camera over the whole canvas) run through :mod:`.review`. Only the input
changes: ``P`` is synthesised from the task record (shape, footprint, per-frame path,
decal outline at the marker).

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Decal outline from parameters.** The eval fed the builder a star polygon recovered
  from each bench video (straight-sided, 10-18 points). Here it is a straight-sided
  four-point star on the record's sparkle tips (radius and 4.6 deg rotation fitted once on
  479 source markers, see ``adapters/g5.py``), inner radius ``STAR_INNER`` of the tip
  radius, scaled by ``STAR_SCALE``. Probe g5-probe1 rendered the record's own Bezier
  sparkle at 1.25x: its hair-thin tips drop out of the 512^2 mask and the decal spanned
  21-22 px, under the verifier's 24 px floor. The scaled star is still covered by every
  object footprint on arrival (triangle: tips within 4 canvas px of its edge).
* **Decal painted with its object's material.** g5-probe1 gave each decal the eval's
  separate "Destination star" tint and object and decal of one colour rendered 0.04-0.055
  apart in chromaticity (rubber, woven and lacquer finishes against a matte decal); the
  decal now takes the material of its object's painted part, so a pair is one paint.
* **Standard view, -0.8 EV (O-12 precedent).** Even with one material per pair,
  g5-probe2 measured 0.041-0.108 chromaticity between an object and its decal: the eval's
  AgX look desaturates by brightness, and a sunlit flat decal and a shaded ball or book
  sit at different brightness (paint (200, 28, 32) rendered (226, 81, 69) - the pastel of
  the eval flag). Under the Standard view displayed colour follows albedo. g5-probe3
  (Standard, -0.8 EV) still read 0.038-0.080: bright paints clipped at 255 (orange ball
  255, 139, 58) and the flat decal mirrored the overhead softbox, whitening it. Painted
  parts and decals are therefore matte (``PAINT_SPECULAR``, the G-47/G-51 calibrated
  paints use 0.08-0.1) and the exposure is -1.0 EV. g5-probe4 then failed only where a
  sunlit decal of the two brightest paints clipped at 255 (orange decal 255, 144, 47 vs
  its ball 241, 125, 29); orange and yellow are 10 % darker paints.
* **Even softbox (O-12 precedent).** The eval softbox stands in front of the play area and
  lights the near half of the counter more than the far half; g5-probe5 failed only where
  a far yellow ball and its near decal differed in value x1.36 (bound 1.35). The softbox is
  centred over the counter, pointed straight down and enlarged to 14 units, as in O-12.
* **Distant lights (v7).** The bulk1 pilot still failed 5 / 200 clips on the same-paint
  check (red gift box or ball vs its decal at chromaticity 0.035-0.037; a ball vs its decal
  at value x1.35-1.40). The eval window (-3, -4, 8) and fill (4, 2, 6) are aimed at the
  counter centre from 6-15 units away, so their irradiance changes about 3x over the
  counter, and they give most of the light; an object and its decal at different places
  saw different light, and under the Standard view a darker red is also a more saturated
  one. Every area light (window, fill, the centred softbox) is now ``LIGHT_DISTANCE`` x
  farther from the counter centre along its own direction, with that factor on its size
  and its square on its power: from the centre each light keeps its direction, angular size
  and radiance (same look, same shadows), and over the counter the irradiance is
  near-uniform.
  With the light even, g5-probe7 passed 8/8 at value x1.13 at worst, but a red ball and
  its decal still read 0.030-0.032 in chromaticity: at Specular IOR Level 0.1 the flat,
  up-facing decal reflected about 0.009 (linear) of white into red's near-zero green and
  blue channels and the curved ball about 0.006. ``PAINT_SPECULAR`` is 0.03 since v8.
* **Saturated paint colours (eval flag, G-5 00004).** The eval painted the source's pastel
  pixel colours, and red (253, 98, 96) and orange (253, 163, 98) rendered as near-identical
  salmon/peach on objects and decals ("render_attribute_mismatch"). The record's colour
  *names* select a saturated paint per name (``PAINT``), the same paint for an object and
  its decal; the source's six names are the only colours in all 10,000 clips.
* **Props kept off the task paths.** The eval props stand at fixed spots near the canvas
  corners, but training objects start and end anywhere in 33-991 px. A prop group whose
  footprint meets an object's swept footprint (plus ``PROP_CLEAR``) or a decal is removed
  for that clip, so nothing interpenetrates a prop (plan 6.1: props out of swept volumes).

Known source behaviour that is staged as-is: all objects move at once on straight paths, so
in clips flagged ``paths_cross`` (2,590 of 10,000) two objects pass through each other
part-way. No nuisance variation yet (as the pathfinder designs).
"""

from __future__ import annotations

import math

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-5"
VERSION = "g5-v8"
CARD = "G-5-S1"
S = 12 / 1024  # builder world units per canvas px (review_objects.S)
STAR_SCALE = 1.25
STAR_INNER = 0.38  # of the tip radius
EXPOSURE_EV = -1.0  # with the Standard view (O-12 precedent: -0.8)
PAINT_SPECULAR = 0.03  # Principled "Specular IOR Level" of painted parts (eval: 0.5)
PROP_CLEAR = 0.15  # world units between a prop and any swept footprint
# Every area light moved this many times farther from the counter centre (v7, see the module
# docstring): k x size, k^2 x power, so the counter centre sees the same lighting.
LIGHT_DISTANCE = 20.0
PAINT = {
    "red": (200, 28, 32),
    "orange": (214, 104, 14),
    "yellow": (212, 172, 22),
    "green": (36, 150, 58),
    "blue": (34, 78, 200),
    "purple": (132, 48, 168),
}
SHAPES = {"circle": "disc", "square": "square", "rectangle": "rect", "triangle": "triangle"}
# Parts of ``review_settings.familiar_object`` that carry the object's paint.
PAINTED = (
    "Rubber play ball", "Book cover", "Bound book spine", "Square gift box", "Gift box lid",
    "Triangular zip pencil pouch",
)  # fmt: skip
# Prop groups of ``review_settings.art_props`` (object-name prefixes per physical prop).
PROP_GROUPS = {
    "linen": ("Folded studio cloth", "Folded cloth seam"),
    "brushes": ("Paint brush handle", "Paint brush ferrule", "Paint brush bristles"),
    "sketchbook": ("Sketchbook cream pages", "Sketchbook hard cover", "Sketchbook label",
                   "Sketchbook wire binding"),
    "brush_pot": ("Studio brush pot", "Ceramic brush pot", "Upright brush", "Brush ferrule"),
    "scissors": ("Scissor handle", "Scissor blade"),
}  # fmt: skip
PROMPT_RULES = [
    ("The scene contains", "The wooden craft table holds"),
    ("colored objects", "colored craft items"),
    ("colored object", "colored craft item"),
    ("star markers", "star decals"),
    ("star marker", "star decal"),
    ("center of each object", "center of each item"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world xy (``review_objects.xy``)."""
    return (x - 512) * S, (512 - y) * S


def footprint(e) -> tuple[str, list[float], list[list[float]]]:  # noqa: ANN001
    """(review shape, review size [w, h] px, local polygon px) of a G-5 object entity."""
    g = e.geom
    if g.type == "circle":
        d = 2 * g.params["r"]
        return "disc", [d, d], []
    if g.type == "rect":
        w, h = g.params["w"], g.params["h"]
        corners = [[-w / 2, -h / 2], [-w / 2, h / 2], [w / 2, h / 2], [w / 2, -h / 2]]
        return SHAPES[e.attrs["shape"]], [w, h], corners
    pts = g.params["points"]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return SHAPES[e.attrs["shape"]], [max(xs) - min(xs), max(ys) - min(ys)], pts


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    objects = []
    for e in rec.entities:
        if e.role != "task":
            continue
        name = e.attrs["color_name"]
        marker = rec.entity(f"marker_{name}")
        mx, my = marker.track[0]["x"], marker.track[0]["y"]
        star = decal_outline(marker.geom.params["points"], mx, my)
        path = [[s["x"], s["y"]] for s in e.track]
        shape, size, local = footprint(e)
        x0, y0 = path[0]
        objects.append(
            {
                "id": e.id,
                "rgb": list(PAINT[name]),
                "target": [mx, my],
                "star": star,
                "path": path,
                "size": size,
                "review_shape": shape,
                "review_polygon": [[x0 + x, y0 + y] for x, y in local] or None,
                "review_size": size,
            }
        )
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "regions": [],
        "view_transform": "Standard",
    }


def decal_outline(points: list, mx: float, my: float) -> list[list[float]]:
    """Straight-sided four-point star on the record sparkle's tips, scaled, at (mx, my)."""
    tips = sorted(points, key=lambda q: -math.hypot(*q))[:4]
    a0 = min(math.atan2(-q[1], q[0]) % (math.pi / 2) for q in tips)  # tip angle, y up
    radius = max(math.hypot(*q) for q in tips) * STAR_SCALE
    out = []
    for i in range(8):
        a = a0 + i * math.pi / 4
        r = radius if i % 2 == 0 else radius * STAR_INNER
        out.append([round(mx + r * math.cos(a), 2), round(my - r * math.sin(a), 2)])
    return out


def swept_capsules(rec: TaskRecord) -> list[tuple]:
    """(x0, y0, x1, y1, radius) in world units for every task entity's straight path.

    The radius is the entity's largest reach from its centre.
    """
    out = []
    for e in rec.entities:
        if e.role != "task":
            continue
        g = e.geom
        if g.type == "circle":
            rad = g.params["r"] * S
        elif g.type == "rect":
            rad = math.hypot(g.params["w"], g.params["h"]) / 2 * S
        elif g.type in ("poly", "outline"):
            rad = max(math.hypot(x, y) for x, y in g.params["points"]) * S
        elif g.type == "ring":
            rad = (g.params["r"] + g.params["width"]) * S
        else:
            continue
        a, z = e.track[0], e.track[-1]
        out.append((*xy(a["x"], a["y"]), *xy(z["x"], z["y"]), rad))
    return out


def _box_capsule_gap(box: tuple, cap: tuple) -> float:
    """Distance from an axis-aligned box (x0, y0, x1, y1) to a capsule's axis, minus radius."""
    x0, y0, x1, y1 = box
    ax, ay, bx, by, r = cap
    best = float("inf")
    for k in range(33):
        t = k / 32
        px, py = ax + (bx - ax) * t, ay + (by - ay) * t
        dx = max(x0 - px, 0.0, px - x1)
        dy = max(y0 - py, 0.0, py - y1)
        best = min(best, math.hypot(dx, dy))
    return best - r


def clear_props(capsules: list[tuple], groups: dict = PROP_GROUPS) -> list[str]:
    """Delete every prop group whose footprint comes within ``PROP_CLEAR`` of a capsule."""
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    removed = []
    for name, prefixes in groups.items():
        obs = [o for o in bpy.data.objects if o.name.startswith(prefixes)]
        if not obs:
            continue
        pts = []
        for o in obs:
            if o.type in ("MESH", "CURVE", "FONT"):
                pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
        if not pts:
            continue
        box = (min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts),
               max(p.y for p in pts))  # fmt: skip
        if any(_box_capsule_gap(box, c) < PROP_CLEAR for c in capsules):
            for o in obs:
                bpy.data.objects.remove(o, do_unlink=True)
            removed.append(name)
    return removed


def distant_lights(k: float) -> list[str]:
    """Move every area light ``k`` times farther from the world origin (the counter centre).

    Position x k, size x k, power x k^2: from the origin each light keeps its direction,
    angular size and radiance, so the lighting there is unchanged, while the irradiance over
    the counter becomes near-uniform (the inverse-square falloff of the eval window and fill,
    6-15 units from the counter, is gone).
    """
    import bpy

    moved = []
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.data.type == "AREA":
            ob.location = ob.location * k
            ob.data.size *= k
            ob.data.size_y *= k
            ob.data.energy *= k * k
            moved.append(ob.name)
    return moved


def ordered(prefix: str) -> list:
    """Objects named ``prefix`` / ``prefix.001`` ... in creation order."""
    import bpy

    obs = [o for o in bpy.data.objects if o.name == prefix or o.name.startswith(prefix + ".")]
    return sorted(obs, key=lambda o: (len(o.name), o.name))


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    P = eval_input(rec)
    cam, audit = review.build(P, c)
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:  # O-12 precedent: centred, straight down, enlarged
        box.location = (0.0, 0.3, 12.0)
        box.rotation_euler = (0.0, 0.0, 0.0)
        box.data.size = 14.0
    distant = distant_lights(LIGHT_DISTANCE)
    roots = ordered("Familiar craft-room object")
    decals = ordered("Fixed color-matched star destination")
    tasks = [e for e in rec.entities if e.role == "task"]
    if len(roots) != len(tasks) or len(decals) != len(tasks):
        raise RuntimeError(f"builder made {len(roots)} objects / {len(decals)} decals")
    caps = swept_capsules(rec)
    for o in P["objects"]:
        mx, my = o["target"]
        caps.append((*xy(mx, my), *xy(mx, my), 26.5 * STAR_SCALE * S))
    removed = clear_props(caps)
    entity_objects, identity_objects, anchors = {}, {}, {}
    for e, root, decal in zip(tasks, roots, decals):
        marker = f"marker_{e.attrs['color_name']}"
        entity_objects[e.id] = [root]
        entity_objects[marker] = [decal]
        identity_objects[e.id] = [o for o in root.children_recursive if o.name.startswith(PAINTED)]
        identity_objects[marker] = [decal]
        if identity_objects[e.id]:
            paint = identity_objects[e.id][0].active_material
            decal.data.materials.clear()
            decal.data.materials.append(paint)
        for part in identity_objects[e.id] + [decal]:
            for mat in part.data.materials:
                bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat else None
                if bsdf is not None:
                    bsdf.inputs["Specular IOR Level"].default_value = PAINT_SPECULAR
        track = e.track

        def obj_anchor(f: int, track=track) -> tuple[float, float, float]:
            x, y = xy(track[f]["x"], track[f]["y"])
            return (x, y, 0.1)

        s0 = rec.entity(marker).track[0]
        mx, my = xy(s0["x"], s0["y"])
        anchors[e.id] = obj_anchor
        anchors[marker] = lambda f, mx=mx, my=my: (mx, my, 0.018)
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "card": CARD,
            "identity_entities": sorted(entity_objects),
            # All decals are uncovered on the first frame (each is covered by its own
            # object on the last): sample identity there so object and decal are compared.
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_plane": audit.get("camera_plane"),
            "star_scale": STAR_SCALE,
            "paint": {e.id: list(PAINT[e.attrs["color_name"]]) for e in tasks},
            "props_removed": removed,
            "hdri": audit.get("hdri"),
            "distant_lights": [distant, LIGHT_DISTANCE],
        },
    )
