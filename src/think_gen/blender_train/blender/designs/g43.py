"""G-43 training design: the eval furnished apartment cutaway (card ``G-43-S1``).

Transferred unchanged: the eval builder ``review_floorplan.floorplan_scene`` (concrete
foundation slab, per-type floors - mosaic tiles, kitchen tiles, maple, concrete - cream
partition walls 0.84 high on the source wall lines, modelled fixtures per room: toilet,
bathtub, pedestal basin, vanity, mirror, towel stand, bath mat; base cabinets with worktops,
sink, gas hob with a pot, microwave, French-door fridge, chopping board; rug, sofa,
armchair, bookcase, TV unit, dining table with chairs and plates; bed, nightstand with
lamp, wardrobe; steel racks with bins and archive boxes), run through :mod:`.review` with
the card's overhead orthographic ``top`` camera, studio HDRI and softbox.

Generalised (port class S): the eval read each bench clip's furniture from a table keyed by
source video SHA-256 (``review_floorplan_furniture.FURNITURE``, icons recovered from the
five abstract first frames) and its partitions from dark-line morphology. Here the rooms,
walls and box come from the parameters (adapter ``g43``), and the furniture is the source's
per-type icon template laid out from room type and rectangle only
(``adapters.g43.furniture``, clean on all 10,000 clips). The layout is handed to the
unchanged builder under a per-clip key for the duration of the build.

Deviations from the eval card (plan D5; r2 flags audited against the release frames):

* **Green box (flag on sample 00000; same on all five).** Confirmed: the eval drew a tube
  of radius 0.055 (about 9 px at 1024) on the *outer* edge of the source band, in an
  emissive light green (15, 180, 33), which reads as a pale thin line against the source's
  16 px dark-green band. Here the tube lies on the band's centre line with the band's
  width (radius 8 px), matte, with an albedo darkened so the render lands near the source
  green (68, 139, 67) under the eval's AgX view (``BOX_ALBEDO``). Same fade timing.
* **Wardrobe orientation.** Wardrobes stand with their back to the right wall (the
  source's tall icon against that wall) rather than the eval's ``bottom``.
* Not changed - **"single beds rendered as drawer units" (5 clips)**: in all five the
  flagged abstract rooms are storage rooms (parameter type ``storage``; grey rack icons with
  bins), so the reviewer misread the abstract; the eval's racks of archive boxes are the
  right fixture. **"Blue windows absent" (5 clips)**: confirmed, but the source's floating
  window squares are not in the parameters and carry no task state; not added.
"""

from __future__ import annotations

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-43"
VERSION = "g43-v2"
CARD = "G-43-S1"
S = 12 / 1024  # world units per canvas px (review_objects.S)
BOX_RADIUS = 8 * 12 / 1024  # half the source's 16 px band
BOX_Z = 1.5
# Albedo of the box tube. The source green (68, 139, 67) as albedo rendered 112-160 /
# 167-202 / 103-153 under the eval's AgX view and softbox (g43-probe1), still pale; this
# darker albedo brings the rendered band back towards the source green.
BOX_ALBEDO = (28, 92, 30)
FLOOR_TOP = 0.031
PROMPT_RULES = [
    (
        "The scene shows a floorplan with multiple rooms.",
        "The scene shows an apartment model with multiple rooms.",
    ),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world (review_objects.xy)."""
    return ((x - 512) * S, (512 - y) * S)


def wall_rects(rec: TaskRecord) -> list[list[float]]:
    """Each room's 10 px inward wall band as four non-overlapping ``[x, y, w, h]`` rects."""
    out = []
    for x0, y0, x1, y1 in rec.scene["room_rects"]:
        w, h = x1 - x0, y1 - y0
        out += [
            [x0, y0, w, 10.0],
            [x0, y1 - 10, w, 10.0],
            [x0, y0 + 10, 10.0, h - 20],
            [x1 - 10, y0 + 10, 10.0, h - 20],
        ]
    return [[round(v, 2) for v in r] for r in out]


def eval_input(rec: TaskRecord) -> tuple[dict, dict]:
    """The builder's ``P`` and the furniture entry it looks up, for this record."""
    key = f"g43-train:{rec.clip_id}"
    furn = rec.scene["furniture"]
    x0, y0, x1, y1 = rec.answer["target_rect"]
    P = {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": key,
        "rooms": [{"bbox": r["bbox"], "kind": r["kind"]} for r in furn],
        "wall_rects": wall_rects(rec),
        # centre line of the source's 16 px band (the eval used its outer edge)
        "target_room_bbox": [x0 - 8, y0 - 8, x1 - x0 + 16, y1 - y0 + 16],
        "target_room_type": rec.answer["target_type"],
        "target_room_index": rec.answer["target_index"],
        "highlight_alpha": [s["alpha"] for s in rec.entity("box").track],
    }
    return P, {"sample": rec.clip_id, "rooms": furn}


def _box_style(ob: bpy.types.Object, rgb: tuple) -> None:
    """Source band width and green, matte (the eval's emissive light-green tube read pale)."""
    import render_designs as b

    ob.data.bevel_depth = BOX_RADIUS
    mat = ob.active_material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = b.rgba(rgb)
    bsdf.inputs["Emission Strength"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.6


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import review_floorplan as rf

    P, entry = eval_input(rec)
    per_room: list[list[bpy.types.Object]] = []
    seen = {o.name for o in bpy.data.objects}
    furnish = rf.furnish

    def tracked(room, t, m):
        # The builder makes each room's floor just before furnishing it.
        out = furnish(room, t, m)
        new = [o for o in bpy.data.objects if o.name not in seen]
        seen.update(o.name for o in new)
        per_room.append([o for o in new if not o.name.startswith("Cutaway apartment foundation")])
        return out

    rf.FURNITURE[P["source_sha256"]] = entry
    rf.furnish = tracked
    try:
        cam, audit = review.build(P, review.card(CARD))
    finally:
        rf.furnish = furnish
        rf.FURNITURE.pop(P["source_sha256"], None)
    rooms = [e for e in rec.entities if e.kind == "room"]
    if len(per_room) != len(rooms):
        raise RuntimeError(f"builder furnished {len(per_room)} rooms for {len(rooms)}")
    box = bpy.data.objects["Green room selection"]
    _box_style(box, BOX_ALBEDO)
    bpy.context.view_layer.update()

    def room_anchor(i: int):
        ix, iy, iw, ih = rec.scene["furniture"][i]["bbox"]
        x, y = xy(ix + iw / 2, iy + ih / 2)
        return lambda f: (x, y, FLOOR_TOP)

    alpha = [s["alpha"] for s in rec.entity("box").track]
    x0, y0, x1, y1 = rec.answer["target_rect"]
    bx, by = xy((x0 + x1) / 2, y0 - 8)
    anchors = {e.id: room_anchor(i) for i, e in enumerate(rooms)}
    anchors["box"] = lambda f: (bx, by, BOX_Z)
    return Built(
        camera=cam,
        entity_objects={**{e.id: per_room[i] for i, e in enumerate(rooms)}, "box": [box]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "identity_entities": ["box"],
            "camera_plane": audit.get("camera_plane"),
            "furnished_rooms": audit.get("furnished_rooms"),
            "target": rec.answer["target_type"],
            "box_radius_world": BOX_RADIUS,
        },
        state_key=lambda f: f"box:{alpha[f]}",
    )
