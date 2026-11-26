"""G-51 training design: the eval "Paint-jar color sequence" (card ``G-51-S1``, ``paint_sequence``).

Transferred unchanged: the eval builder ``review_settings.paint_scene`` (maple artist's
paint-mixing workbench, folded linen, brushes, sketchbook, scissors and tape props, one open
glass paint jar per slot with opaque paint, meniscus, screw lip and threads, answer jar
hidden until the source reveal frame, slightly tilted orthographic "tilt" camera,
``art_studio_2k`` HDRI) run through :mod:`.review`; ``P`` (five jars at the source slot
centres, their colours and the answer's birth frame) is synthesised from the task record.
Jar size is the eval's (``0.40 x 154 px`` radius) for every source shape: the source shape
(square, circle, triangle, pentagon, hexagon; one per clip) carries no task information and
the prompt never names it.

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Any paint colour.** The eval paint came from ``calibrated_mat``, a table fitted to the
  five bench colours that asserts on anything else; the training source has 30 named colours
  and 6,689 free RGB triples. Paint is a matte Principled material at the record colour
  (roughness ``PAINT_ROUGH``, specular ``PAINT_SPEC``), uniquely named per colour, under the
  Standard view at ``EXPOSURE_EV`` (O-12 / G-9 precedent: displayed colour follows albedo).
* **Even lighting across the row (eval flags G-51 00001-00004).** In r2 the same paint
  rendered visibly deeper in the first jar than in the fourth ("render_attribute_mismatch"
  on 4 of 5 bench clips; measured on the release last frames: same paint 39-64 RGB apart
  between slot 1 and slot 4, slot 1 always darker). Cause: the studio "Large window" and
  "Soft fill" area lights sit a few units from the row ends, so irradiance falls off along
  the row (g51-probe1 with only the softbox re-aimed: brightness still rose ~15 % left to
  right, and bright paints clipped at 255 - yellow failed the same-paint check, lavender
  rendered white). Here the two side lights are removed and the softbox becomes a
  rectangle hung over the row (``SOFTBOX``: 30 x 12 units, irradiance computed to fall
  < 3 % between the row centre and its ends), with the energy chosen for about the old
  centre irradiance minus a quarter so bright paints stay below clipping. The HDRI world
  (direction-only, uniform along the row) is kept. The verifier's same-paint check (equal
  record colours must render with matching chromaticity and brightness) gates this.
* **Empty answer jar from frame 0.** Before the reveal the source draws an empty outline of
  the shape in slot 5 (record entities ``empty_slot_*``); the eval builder, fed recovered
  shapes, dropped it and hid the whole fifth jar (defect class 4). Here the fifth jar's glass
  (jar, screw lip, threads) stands empty from frame 0 and only its paint and meniscus appear
  on the reveal frame - the natural counterpart of the empty slot, the same for every answer.
* Light energies get a +-10 % nuisance jitter per clip (D4).

Not fixed (source): ``ambiguous_cycle`` (5,836 of 10,000 clips also fit a 4-cycle with a
different next colour; the recorded answer is the shortest cycle's), and the two eval flags
of that kind on bench 00001/00003/00004 are the same source property, not a render defect.
"""

from __future__ import annotations

from contextlib import contextmanager

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-51"
VERSION = "g51-v3"
CARD = "G-51-S1"
S = 12 / 1024
EVAL_BBOX = 154  # px: the bench shapes' footprint, which sets the eval jar radius
JAR_TOP = 0.72  # paint top (cylinder 0.38 +- 0.335)
EXPOSURE_EV = -1.0
PAINT_ROUGH, PAINT_SPEC = 0.6, 0.08
SOFTBOX = {"location": (0.0, 0.0, 8.0), "size": (30.0, 12.0), "energy": 3000.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
PROMPT_RULES = [
    ("The colors repeat in a fixed cycle.",
     "The paint colors of the open jars on the workbench repeat in a fixed cycle."),
    ("Predict the next color in the sequence.",
     "Predict the paint color of the next jar in the row."),
]  # fmt: skip


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def jar_entities(rec: TaskRecord) -> list:
    """The record's swatch entities in slot order."""
    return sorted(
        (e for e in rec.entities if e.kind == "colour_swatch"), key=lambda e: e.attrs["slot"]
    )


def birth(e) -> int:  # noqa: ANN001
    """First frame on which the entity is visible."""
    return next(f for f, s in enumerate(e.track) if s.get("visible", True))


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    objects = []
    for e in jar_entities(rec):
        s = e.track[0]
        h = EVAL_BBOX / 2
        objects.append(
            {
                "center": [s["x"], s["y"]],
                "bbox": [s["x"] - h, s["y"] - h, EVAL_BBOX, EVAL_BBOX],
                "rgb": list(e.color),
                "birth": birth(e),
            }
        )
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "view_transform": "Standard",
    }


def paint_material(name: str, family: str, rgb, noise: float = 0.0):  # noqa: ANN001, ANN201
    """Drop-in for ``review_settings.calibrated_mat``: matte paint at the record colour."""
    import render_designs as b

    key = tuple(int(v) for v in rgb)
    m = b.mat(f"{name} {key} G-51 matte", key, PAINT_ROUGH, noise=noise)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = PAINT_SPEC
    return m


@contextmanager
def any_colour():
    """Let ``paint_scene`` paint any record colour (see the module docstring)."""
    import review_settings as rs

    original = rs.calibrated_mat
    rs.calibrated_mat = paint_material
    try:
        yield
    finally:
        rs.calibrated_mat = original


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = eval_input(rec)
    with any_colour():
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
    rng = ctx.rng("g51")
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    ents = jar_entities(rec)
    roots = [bpy.data.objects.get(f"Open paint jar {i}") for i in range(len(ents))]
    if any(r is None for r in roots):
        raise RuntimeError("builder did not make one jar per swatch")
    painted = ("Opaque colored paint", "Paint meniscus")
    paint = {
        e.id: [o for o in r.children if o.name.startswith(painted)] for e, r in zip(ents, roots)
    }
    # The answer jar's glass stands empty from frame 0; only its paint is revealed.
    answer_root = roots[-1]
    for ob in [answer_root] + [o for o in answer_root.children if o not in paint[ents[-1].id]]:
        ob.animation_data_clear()
        ob.hide_render = ob.hide_viewport = False
    # The answer entity is its paint (absent before the reveal); the others are whole jars.
    entity_objects = {e.id: [r] for e, r in zip(ents[:-1], roots[:-1])}
    entity_objects[ents[-1].id] = paint[ents[-1].id]
    identity_objects = dict(paint)
    anchors = {}
    for e in ents:
        x, y = xy(e.track[0]["x"], e.track[0]["y"])
        anchors[e.id] = lambda f, p=(x, y, JAR_TOP): p
    reveal = birth(ents[-1])
    bpy.context.view_layer.update()
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=lambda f: str(f >= reveal),
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in ents],
            "identity_record_sep": True,  # free RGB palette: near-duplicate pairs exist
            # ... so the verifier's identity control relabels the farthest pair (g51-probe2:
            # the first pair of 00003485 is 17 RGB apart and the control was vacuous).
            "identity_control_farthest": True,
            "camera_plane": audit.get("camera_plane"),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "softbox": SOFTBOX,
            "hdri": audit.get("hdri"),
        },
    )
