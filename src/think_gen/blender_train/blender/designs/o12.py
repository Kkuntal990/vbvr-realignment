"""O-12 training design: the eval spice-grinder analogy (card ``O-12-S1``, ``physical_analogy``).

Transferred unchanged: the eval builder ``review_new_scenes.analogy`` (shape-cut silicone
covers on rolled-steel pastry cutters with a spice-grinder head, baker's bench with rolling
pin, flour bowl and linen, REFERENCE / MATCH THE CHANGE labels, instruction arrows, top-down
"cake" camera) run through :mod:`.review`.

Generalised: the eval fed it outlines recovered from the five bench videos and an albedo
table hand-fitted to those five samples' colours (``base_color_map``). Here outlines come
from the calibrated symbol library (``adapters/data/o12_shapes.json``, 20 symbols) and the
colour table is replaced by the Standard view transform, under which displayed colour
follows albedo; colour identity is then checked relatively by the verifier (the answer cell
must render like its reference cell, and unlike cells of other colours).

v4 (bulk1 pilot, 9 of 200 clips failed):

* ``visible`` (5 clips): the heart is the smallest symbol (70 x 75 px at scale 1, every
  other symbol >= 90 px), and at scale 0.7 the answer grinder spanned 21-22 px at 512^2,
  under the verifier's 24 px floor. The eval's top camera framed bounds +-6.25 (ortho
  scale 14.05), leaving the cells in the middle 60 % of the frame; ``ORTHO_SCALE`` 11.2
  enlarges everything by 1.25 (a 0.7 heart spans ~27 px; the widest cell, a 1.8 oval, keeps
  ~0.5 world to the frame edge). Positions and scales are untouched. Four bench props that
  would touch the narrower frame edge move inward (``PROP_SHIFT_X``);
* ``identity`` same paint (3 clips, B vs F at different scales, all dark saturated
  colours: (0, 0, 139), (7, 153, 7), (139, 0, 0), chroma 0.036-0.041): the eval's satin
  layer (specular 0.12) reflects the white softbox by an amount that depends on the cell's
  position under it, lifting the near-zero channels (7 rendered 21-25) differently per cell.
  The cover paint is now matte (specular 0, roughness ``MATTE_ROUGHNESS``).
"""

from __future__ import annotations

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-12"
VERSION = "o12-v4"
EXPOSURE_EV = -0.8
CARD = "O-12-S1"
# Top ortho camera scale (eval: bounds +-6.25 -> 14.05): x 1.25 larger, cells and props in frame.
ORTHO_SCALE = 11.2
# Bench props that would touch the narrower frame edge, moved inward (world x).
PROP_SHIFT_X = {
    "Folded kitchen tea towel": 0.8,
    "Tea towel woven stripe": 0.8,
    "Flour bowl": -0.55,
    "Pastry bench scraper": 0.6,
    "Scraper wood grip": 0.6,
}
# Matte cover paint (specular 0): the eval's 0.12 satin layer lifted dark channels unevenly.
MATTE_ROUGHNESS = 0.9
PROMPT_RULES = [
    (
        "with two rows of shapes",
        "with two rows of shaped spice grinders on a baker's bench",
    ),
    ("the bottom row's shape", "the bottom row's grinder"),
]
# Cell positions the builder uses (three columns, two rows), for verifier anchors.
COL_X = {0: -3.65, 1: 0.0, 2: 3.65}
ROW_Y = {0: 2.25, 1: -1.6}


def review_cells(rec: TaskRecord) -> list[dict]:
    """The eval builder's ``review_cells`` for this record."""
    cells = []
    for e in rec.entities:
        if e.kind != "analogy_shape":
            continue
        pts = e.geom.params["points"]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        w0, h0 = max(xs) - min(xs), max(ys) - min(ys)
        poly = [[x / w0, y / h0] for x, y in pts]
        states = [
            {
                "center": [s["x"], s["y"]],
                "size": [w0 * s["scale"], h0 * s["scale"]],
                "rgb": list(s["color"]),
                "visible": bool(s.get("visible", True)),
            }
            for s in e.track
        ]
        first_visible = next((f for f, s in enumerate(states) if s["visible"]), 0)
        cells.append(
            {
                "row": e.attrs["row"],
                "col": e.attrs["col"],
                "polygon": poly,
                "states": states,
                "birth": first_visible,
            }
        )
    return cells


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    c = {k: v for k, v in c.items() if k != "base_color_map"}
    P = {
        "family": rec.family,
        "sample": "0",  # the builder indexes a 5-entry preset list by sample; O-12 ignores it
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "review_cells": review_cells(rec),
        "review_transform": rec.scene.get("transformation"),
        "view_transform": "Standard",
    }
    cam, audit = review.build(P, c)
    # Deviations from the eval lighting, for colour identity (probe pf-probe2):
    # * under the Standard view the eval light clipped bright colours to 255 (olive
    #   191,191,9 rendered 255,255,40), merging distinct hues; -0.8 EV brings display
    #   values back to about the albedo;
    # * the eval softbox sat in front of the play area, so the bottom row rendered
    #   30-60 RGB brighter than the top row; centring and enlarging it evens the rows.
    scene = bpy.context.scene
    scene.view_settings.exposure = EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:
        box.location = (0.0, 0.3, 12.0)
        box.rotation_euler = (0.0, 0.0, 0.0)  # area lights emit along local -Z: straight down
        box.data.size = 14.0
    # v4 framing: a tighter top camera (same direction and target) and the props inward.
    cam.data.ortho_scale = ORTHO_SCALE
    for ob in bpy.data.objects:
        if ob.parent is None:
            dx = next((v for k, v in PROP_SHIFT_X.items() if ob.name.startswith(k)), 0.0)
            ob.location.x += dx
    roots = sorted(
        (o for o in bpy.data.objects if o.name.startswith("Pastry tool assembly")),
        key=lambda o: (len(o.name), o.name),
    )
    shapes = [e for e in rec.entities if e.kind == "analogy_shape"]
    if len(roots) != len(shapes):
        raise RuntimeError(f"builder made {len(roots)} cells for {len(shapes)} shapes")
    entity_objects = {e.id: [r] for e, r in zip(shapes, roots)}
    painted = ("Fitted silicone baking cover", "Colored rolled cutter grip")
    identity_objects = {
        e.id: [o for o in r.children_recursive if o.name.startswith(painted)]
        for e, r in zip(shapes, roots)
    }
    # v4 matte paint: no specular layer on the colour-carrying parts.
    done: set[str] = set()
    for parts in identity_objects.values():
        for o in parts:
            for slot in o.material_slots:
                mat = slot.material
                if mat is None or mat.name in done or not mat.use_nodes:
                    continue
                done.add(mat.name)
                for n in mat.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        n.inputs["Specular IOR Level"].default_value = 0.0
                        n.inputs["Roughness"].default_value = MATTE_ROUGHNESS

    def anchor(e):
        x, y = COL_X[e.attrs["col"]], ROW_Y[e.attrs["row"]]
        return lambda f: (x, y, 0.12)

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors={e.id: anchor(e) for e in shapes},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in shapes],
            "view_transform": "Standard",
            "camera_plane": audit.get("camera_plane"),
            "ortho_scale": ORTHO_SCALE,
        },
    )
