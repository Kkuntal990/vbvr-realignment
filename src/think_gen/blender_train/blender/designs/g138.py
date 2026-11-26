"""G-138 training design: the eval "Climbing-wall hold batch" (card ``G-138-S1``).

Transferred unchanged: the eval card (``climb_wall`` environment: rubber floor mat at the
foot of a plywood bouldering wall, blue crash pad, coiled rope, ``school_hall`` HDRI;
``holds`` kit resin material; 20 deg perspective camera; ``paint`` mark: a red marker
stroke traced around the answer's base) run through the eval's own generic binder
(:mod:`.generic`). Only the input changes: ``input.json`` is synthesised from the task
record (shape class, bounding box, outline polygon and colour per shape; the answer outline
as the annotation from the reveal frame on).

Deviations from the eval card (plan D5: confirmed eval defects fixed in the training
builder, r2 left frozen):

* **Shapes (eval flag on all 5 bench clips, "kit renders every shape as an oval").** The
  kit's ``hold`` builder ignores the shape class and makes every element an oval dome, so
  triangles, hexagons and rectangles were indistinguishable while the prompt says
  "geometric shapes" and the contour must follow "that entire shape". Here triangles,
  hexagons and rectangles become *climbing volumes*: chamfered resin prisms on the source
  outline (a real climbing-gym object, made in exactly these geometric footprints), with
  the kit's resin material and a fixing bolt; circles keep the kit's round dome hold.
  Installed by swapping the ``holds`` kit entries for the duration of the build only.
* **Wall holds (eval flag on all 5 bench clips).** The wall's 26 decorative holds came in
  five saturated colours with a single orange one, so counted with the task volumes a
  second colour appeared only once, contradicting "exactly one color appears only once".
  They are repainted in two neutral greys that no task colour can equal (every G-138
  colour is a 0.9-saturation hue).
* **Mark grown 12 %** about the outline centroid so the marker stroke lies on the mat just
  outside the volume's base instead of half inside it.
* **Standard view transform at -0.8 EV** instead of the eval's AgX (probe ``g138-probe1``:
  5/8 clips failed relative colour identity, same-paint volumes rendering 0.04-0.10 apart
  in chromaticity). AgX desaturates brighter surfaces, so a small volume seen mostly by
  its lit top and a large one seen by its shaded sides came out as different hues; under
  the Standard transform channel ratios survive brightness changes, and -0.8 EV keeps
  lit tops of 0.9-saturation colours under clipping (the O-12 precedent).
* **One overhead softbox, matte resin, identity read on the tops** (g138-v3; bulk pilot
  ``bulk1``: 39 of 200 clips failed same-paint identity, value up to x1.73 and chromaticity
  up to 0.054). Three causes, three fixes:

  - *Uneven light across the task area.* The studio "Large window" (front left, 8 units
    up) and "Soft fill" (back right, 6 up) sit close to the volumes, so a top's irradiance
    varied 1.75x over the play area (back right brightest). Both are removed and one
    rectangular softbox (``SOFTBOX``) hangs centred over the task area pointing straight
    down (O-12 / G-5 / O-37 precedent); a top's irradiance now varies by under 8 % over the
    play area. The HDRI stays. The softbox is out of shot and not camera-visible.
  - *Face orientation.* The 20 deg camera sees mostly the vertical walls and chamfers of a
    volume, and how much of each depends on the shape, its height and where it stands, so
    the whole-object median of one paint swung with geometry. Identity is now read on one
    orientation, the top (G-131 tin-floor precedent): a volume's flat top carries a cap of
    the same resin ``CAP_LIFT`` above it (``CAP_INSET`` of the top, inside the moulded edge),
    and a round hold carries the same-resin skin of its crown within ``DOME_CAP_DEG`` of
    the pole. Neither shows as a separate part; they only give the mask pass a part to
    sample.
  - *Specular sheen.* At 20 deg every top is seen near grazing, where the resin's default
    dielectric specular mirrored the tan wall and whitened brighter tops (chromaticity
    0.04-0.05 at equal value). The resin is matte (``RESIN_SPECULAR``, the G-131 enamel
    precedent); roughness, noise bump and colours are unchanged.

The mark is red as in the eval (a black stroke is invisible on the dark mat); the prompt
rules say so ("a red contour"). No nuisance variation yet (generic binder has no seed).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-138"
VERSION = "g138-v3"
CARD = "G-138-S1"
MARK_GROW = 1.12
VOLUME_H = 0.30  # volume height as a share of its footprint's larger side
EXPOSURE_EV = -0.8
# One rectangular softbox centred over the task area (world origin), pointing straight down.
# 22 x 18 at 10 units: top irradiance within 7 % over the +-3.1 x 2.6 play area (the old
# window + fill: 1.75x); energy matches the old median top irradiance.
SOFTBOX = {"location": (0.0, 0.0, 10.0), "size": (22.0, 18.0), "energy": 3500.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
RESIN_SPECULAR = 0.0  # Principled "Specular IOR Level" of the hold resin (0.5 = default)
CAP_INSET = 0.75  # identity cap: share of the volume's top polygon, about its centroid
CAP_LIFT = 0.002  # world units the cap sits above the top face
DOME_CAP_DEG = 46.0  # identity crown of a round hold: sphere polar angle kept
DOME_CAP_GROW = 1.004  # crown skin scale about the sphere centre (sits just outside)
TOP_PARTS = ("Climbing volume top", "Climbing hold top")
SHAPE_CLASS = {"rectangle": "rect", "triangle": "triangle", "polygon": "polygon", "circle": "disc"}
NEUTRAL_WALL = ((62, 62, 64), (214, 212, 206))
PROMPT_RULES = [
    (
        "The scene shows geometric shapes with different colors.",
        "Geometric climbing volumes of different colors lie on the floor mat at the foot of "
        "a climbing wall.",
    ),
    ("find the shape whose color is unique", "find the volume whose color is unique"),
    (
        "outline that entire shape with a black contour",
        "outline that entire volume with a red contour",
    ),
]


def volume(root, w, h, rgb, m, shape="polygon", seed=0, poly=None):
    """A chamfered resin climbing volume on the footprint ``poly`` (fractions of w, h; y up)."""
    import kits as K
    import stage as st

    d = max(w, h)
    pts = [(u * w, v * h) for u, v in poly]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts = pts[::-1]
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    top = VOLUME_H * d
    rings = [
        [(x, y, 0.0) for x, y in pts],
        [(x, y, top * 0.6) for x, y in pts],
        [(cx + (x - cx) * 0.72, cy + (y - cy) * 0.72, top) for x, y in pts],
    ]
    n = len(pts)
    verts = [v for ring in rings for v in ring]
    faces = [tuple(reversed(range(n))), tuple(range(2 * n, 3 * n))]
    for r in (0, 1):
        faces += [
            (r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i)
            for i in range(n)
        ]
    resin = st.tint("Hold resin", rgb, 0.72, noise=0.5)
    ob = K.b.mesh("Climbing volume", verts, faces, resin, root)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    bev = ob.modifiers.new("Moulded edges", "BEVEL")
    bev.width = d * 0.025
    bev.segments = 3
    bev.limit_method = "ANGLE"
    ob.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    # Identity part: a same-resin cap on the flat top, inside the moulded edge (the bevel
    # takes 0.025 d; the cap stops 25 % of the top's inradius short of it).
    k = 0.72 * CAP_INSET
    cap = [(cx + (x - cx) * k, cy + (y - cy) * k, top + CAP_LIFT) for x, y in pts]
    K.b.mesh("Climbing volume top", cap, [tuple(range(n))], resin, root)
    K.b.cyl("Bolt recess", (cx, cy, top + 0.002), d * 0.07, 0.02, m["black"], root)
    K.b.cyl("Fixing bolt", (cx, cy, top + 0.01), d * 0.045, 0.02, m["steel"], root, vertices=6)
    return top


def dome(root, w, h, rgb, m, shape="disc", seed=0):
    """The kit's round hold, plus its crown as a same-resin identity skin."""
    import kits as K

    top = K.hold(root, w, h, rgb, m, shape, seed)
    ob = next(
        c
        for c in reversed(root.children)
        if c.name.startswith("Climbing hold") and not c.name.startswith(TOP_PARTS)
    )
    crown = ob.copy()
    crown.data = ob.data.copy()
    for coll in ob.users_collection:
        coll.objects.link(crown)
    crown.name = crown.data.name = "Climbing hold top"
    r = max(w, h) * 0.5  # kits.hold's sphere radius (mesh space, before the object scale)
    bm = bmesh.new()
    bm.from_mesh(crown.data)
    low = [v for v in bm.verts if v.co.z < r * math.cos(math.radians(DOME_CAP_DEG))]
    bmesh.ops.delete(bm, geom=low, context="VERTS")
    bmesh.ops.scale(bm, vec=(DOME_CAP_GROW,) * 3, verts=bm.verts)
    bm.to_mesh(crown.data)
    bm.free()
    return top


def eval_input(rec: TaskRecord) -> tuple[dict, dict]:
    """The binder's ``input.json`` and per-element builder overrides for this record."""
    objects, overrides = [], {}
    shapes = [e for e in rec.entities if e.role == "task" and e.kind in SHAPE_CLASS]
    contour = rec.entity("contour")
    reveal = next(f for f, s in enumerate(contour.track) if s.get("visible", True))
    ann_poly = None
    for i, e in enumerate(shapes):
        x, y = e.track[0]["x"], e.track[0]["y"]
        w, h = e.attrs["size"]
        if e.geom.type == "circle":
            n = 48
            local = [
                (w / 2 * math.cos(math.tau * j / n), h / 2 * math.sin(math.tau * j / n))
                for j in range(n)
            ]
        else:
            local = [tuple(p) for p in e.geom.params["points"]]
            overrides[str(i)] = {"poly": [(px / w, -py / h) for px, py in local]}
        poly = [[x + px, y + py] for px, py in local]
        objects.append(
            {
                "center": [x, y],
                "bbox": [x - w / 2, y - h / 2, w, h],
                "polygon": poly,
                "rgb": list(e.color),
                "shape": SHAPE_CLASS[e.kind],
            }
        )
        if contour.attrs["target"] == e.id:
            ann_poly = poly
    P = {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "annotation": [[ann_poly] if f >= reveal else [] for f in range(rec.frames)],
    }
    return P, overrides


def _neutral_wall() -> None:
    import render_designs as b

    mats = [b.mat(f"Wall hold neutral {c}", c, 0.75, noise=0.5) for c in NEUTRAL_WALL]
    holds = sorted(
        (o for o in bpy.data.objects if o.name.startswith("Wall hold")), key=lambda o: o.name
    )
    for k, ob in enumerate(holds):
        ob.data.materials.clear()
        ob.data.materials.append(mats[k % 2])


def _overhead_softbox() -> None:
    """Replace the studio window and fill with one softbox straight over the task area."""
    for ob in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        if ob.name.split(".")[0] in SIDE_LIGHTS:
            bpy.data.objects.remove(ob, do_unlink=True)
    data = bpy.data.lights.new("Overhead softbox", "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y = SOFTBOX["size"]
    data.energy = SOFTBOX["energy"]
    ob = bpy.data.objects.new("Overhead softbox", data)
    bpy.context.collection.objects.link(ob)
    ob.location = SOFTBOX["location"]
    ob.rotation_euler = (0.0, 0.0, 0.0)  # area lights emit along local -Z: straight down
    ob.visible_camera = False


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import kits as K
    import render_any as ra

    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    P, overrides = eval_input(rec)
    card = dict(cards["cards"][CARD], element_overrides=overrides, mark_grow=MARK_GROW)
    saved = K.KITS["holds"]
    K.KITS["holds"] = {
        **saved,
        "triangle": (volume, {}),
        "polygon": (volume, {}),
        "rect": (volume, {}),
        "square": (volume, {}),
        "disc": (dome, {}),
        "circle": (dome, {}),
    }
    try:
        cam, framing = generic.build(P, card)
    finally:
        K.KITS["holds"] = saved
    _neutral_wall()
    _overhead_softbox()
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    shapes = [e for e in rec.entities if e.role == "task" and e.kind in SHAPE_CLASS]
    roots = {e.id: bpy.data.objects[f"Element {i}"] for i, e in enumerate(shapes)}
    body = ("Climbing volume", "Climbing hold")
    for r in roots.values():
        for o in r.children_recursive:
            if o.name.startswith(body):
                for mat in o.data.materials:
                    bsdf = mat.node_tree.nodes["Principled BSDF"]
                    bsdf.inputs["Specular IOR Level"].default_value = RESIN_SPECULAR
    identity = {
        eid: [o for o in r.children_recursive if o.name.startswith(TOP_PARTS)]
        for eid, r in roots.items()
    }
    if any(len(v) != 1 for v in identity.values()):
        raise RuntimeError(f"expected one top part per element: {identity}")
    bpy.context.view_layer.update()
    mark = bpy.data.objects["Marker stroke 0"]
    contour = rec.entity("contour")
    target = next(i for i, e in enumerate(shapes) if e.id == contour.attrs["target"])

    def shape_anchor(i: int, e):
        x, y = generic.world_xy(e.track[0]["x"], e.track[0]["y"])
        z = 0.5 * ra.HEIGHTS.get(str(i), 0.2)
        return lambda f: (x, y, z)

    # The marker stroke's point nearest the camera (the camera looks along +y): in front of
    # the volume, so never hidden by it.
    pts = P["annotation"][-1][0]
    gx = sum(q[0] for q in pts) / len(pts)
    gy = sum(q[1] for q in pts) / len(pts)
    grown = [
        generic.world_xy(gx + (q[0] - gx) * MARK_GROW, gy + (q[1] - gy) * MARK_GROW) for q in pts
    ]
    front = min(grown, key=lambda q: q[1])

    anchors = {e.id: shape_anchor(i, e) for i, e in enumerate(shapes)}
    anchors["contour"] = lambda f: (front[0], front[1], 0.035)
    reveal = next(f for f, s in enumerate(contour.track) if s.get("visible", True))
    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in roots.items()}, "contour": [mark]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        audit={
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "card": CARD,
            "framing": framing,
            "identity_entities": list(roots),
            "answer_element": target,
            "volume_heights": dict(ra.HEIGHTS),
            "softbox": SOFTBOX,
            "identity_part": "top",
            "resin_specular": RESIN_SPECULAR,
        },
        state_key=lambda f: "marked" if f >= reveal else "plain",
    )
