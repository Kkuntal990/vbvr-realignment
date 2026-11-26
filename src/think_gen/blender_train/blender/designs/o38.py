"""O-38 training design: the eval wrapped sweets (card ``O-38-S1``, ``wrapped_sweet_filter``).

Transferred unchanged: the eval builder ``review_final.sweets`` (confectioner packing
counter, bakery props - tea towel, rolling pin, flour bowl, bench scraper, recipe sheet -
one foil-wrapped sweet with twisted wrapper ends per source object, sweets not of the
majority colour fading through a transparent mix to absent, ``art_studio_2k`` HDRI,
60-degree close camera) run through :mod:`.review`; ``P`` is synthesised from the record.
As in the eval, every source shape (circle, ellipse, rectangle, triangle) becomes a wrapped
sweet of the source's width and height: the shape carries no task information and the v8
prompt never names it.

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Overlap policy (plan 5.3, D6; eval flags O-38 00000 and 00002).** 78 % of source clips
  draw objects overlapping (a small square nested inside a large one, a square completely
  hidden under another that reappears when the top one fades). Physical sweets cannot
  interpenetrate, and a hidden sweet makes the first frame understate the count the answer
  depends on. Here every sweet is placed apart, as near its source centre as possible
  (``adapters.o38.natural_layout``: largest first, nearest free point, clear of the props
  and the counter edge); every sweet is fully visible from frame 0, so the count in the
  first frame equals the parameter count. Both eval flags are of this kind (one missing
  nested sweet, one hidden sweet).
* **Size floor.** Source sizes 30-104 px map affinely onto 60-116 px (a 30 px sweet would
  span ~13 px at 512^2, under the verifier's 24 px), keeping the size order.
* **Colour identity.** The five pure source colours render under the Standard view at
  ``EXPOSURE_EV`` with a satin foil (``FOIL_ROUGH``, ``FOIL_SPEC``) instead of the eval's
  glossy foil, whose white highlights dominated small sweets (o38-probe1: satin foil at
  0.55 / 0.25 and -1 EV rendered pure red at 239-255 and same-paint sweets 0.036-0.043
  apart in chromaticity, over the 0.035 bar, on 3/8 clips); the two side area lights,
  which made the same foil render darker at one end of the counter (G-51 lesson), are
  replaced by one large overhead softbox (``SOFTBOX``). Identity is checked on frame 0,
  where all 15 sweets are present (``identity_frame``).
* Light energies get a +-10 % nuisance jitter per clip (D4).
"""

from __future__ import annotations

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-38"
VERSION = "o38-v2"
CARD = "O-38-S1"
S = 12 / 1024
EXPOSURE_EV = -1.5
FOIL_ROUGH, FOIL_SPEC = 0.75, 0.05
SOFTBOX = {"location": (0.0, 0.0, 9.0), "size": (22.0, 22.0), "energy": 4500.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
SWEET_TOP = 0.25
FADE_START, FADE_END = 10, 29
PROMPT_RULES = [
    ("multiple colored objects",
     "multiple colored foil-wrapped sweets on a confectioner's counter"),
    ("objects", "sweets"),
]  # fmt: skip


def alpha(f: int) -> float:
    """Opacity of a fading sweet on frame ``f`` (the record's fade, ``adapters.o38``)."""
    return max(0.0, min(1.0, 1.0 - (f - FADE_START) / (FADE_END - FADE_START)))


def sweets(rec: TaskRecord) -> list:
    """The record's object entities in parameter (= builder) order."""
    return [e for e in rec.entities if e.id.startswith("object_")]


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record, at the natural (non-overlapping) layout."""
    lay = rec.scene["natural_layout"]
    objs = []
    for e, (x, y), (w, h) in zip(sweets(rec), lay["xy"], lay["size"]):
        objs.append(
            {
                "rgb": list(e.color),
                "center": [x / S + 512, 512 - y / S],
                "size": [w / S, h / S],
                "area": w * h / S**2,
            }
        )
    major = rec.answer["majority_color"]
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "initial_objects": objs,
        "majority_rgb": major,
        "category_counts": rec.scene["counts"],
        "fade_alpha": [alpha(f) for f in range(rec.frames)],
        "view_transform": "Standard",
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = eval_input(rec)
    cam, audit = review.build(P, review.card(CARD))
    scene = bpy.context.scene
    scene.view_settings.exposure = EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:
        box.location = SOFTBOX["location"]
        box.rotation_euler = (0.0, 0.0, 0.0)  # area lights emit along local -Z: straight down
        box.data.shape = "RECTANGLE"
        box.data.size, box.data.size_y = SOFTBOX["size"]
        box.data.energy = SOFTBOX["energy"]
    for name in SIDE_LIGHTS:
        light = bpy.data.objects.get(name)
        if light is not None:
            bpy.data.objects.remove(light, do_unlink=True)
    rng = ctx.rng("o38")
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    for mat in bpy.data.materials:
        if mat.name.startswith("Foil wrapper") and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    node.inputs["Roughness"].default_value = FOIL_ROUGH
                    node.inputs["Specular IOR Level"].default_value = FOIL_SPEC
    ents = sweets(rec)
    roots = [bpy.data.objects.get(f"Wrapped sweet {i}") for i in range(len(ents))]
    if any(r is None for r in roots):
        raise RuntimeError("builder did not make one sweet per object")
    bodies = {
        e.id: [o for o in r.children if o.name.startswith("Foil wrapped chocolate")]
        for e, r in zip(ents, roots)
    }
    anchors = {}
    for e, (x, y) in zip(ents, rec.scene["natural_layout"]["xy"]):
        anchors[e.id] = lambda f, p=(x, y, SWEET_TOP): p
    bpy.context.view_layer.update()
    return Built(
        camera=cam,
        entity_objects={e.id: [r] for e, r in zip(ents, roots)},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=bodies,
        state_key=lambda f: f"{alpha(f):.4f}",
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in ents],
            "identity_frame": 0,
            "camera_plane": audit.get("camera_plane"),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "softbox": SOFTBOX,
            "hdri": audit.get("hdri"),
            "max_moved_px": max(rec.scene["natural_layout"]["moved_px"]),
        },
    )
