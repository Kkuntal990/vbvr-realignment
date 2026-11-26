"""G-3 training design: the eval "Bakery dish sorting" (card ``G-3-S1``, ``bakeware_sort``).

The r2 release used ``G-3-S1`` for all five bench samples (``meta.json`` provenance
``design: G-3-S1``); the older card ``G-3-06`` (garden bench tiles) was not released.

Transferred unchanged: the eval builder ``review_dynamics.sort_bakeware_scene`` (maple
bakery preparation counter, tiled wall, countertop oven, FLOUR / SUGAR canisters, rolling
pin, folded linen, BAKERY / PAN SORTER plate, steel pick-and-place gantry with a padded
gripper; enamelled tins: round bowls for circles, square and triangular tins; 52 deg
perspective "cake" camera at fill 0.9) run through :mod:`.review`. ``P["objects"]`` is
synthesised from the record (shape, size, colour, per-frame source route).

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Planner generalised** (``adapters.g3.pick_and_place_plan`` replaces
  ``review_bakeware_motion.plan`` for this build). The eval planner asserts that some order
  places every dish straight onto a free destination; over all 10,000 clips that fails for
  1,785 (a destination is under another dish in every order). The generalisation parks one
  dish (1,769 clips) or two (15) on a free counter spot first. It is identical to the eval
  planner whenever a direct order exists (8,215 clips). 1 clip has no plan and is refused.
* **Closure repair, generalised**: the eval closure (``closure_repairs.wrap_builder``)
  deleted the six chalk destination outlines (they draw the answer) and asserted six. Here
  every ``Chalk destination for`` outline is deleted and the count must equal the number of
  dishes.
* **Answer-blind gripper start**: the eval planner started the gripper over the first dish
  of its order, which is chosen from the destinations (an answer leak on frame 0). It now
  rests over the counter centre (``adapters.g3.HOME``) and travels to the first dish during
  the first approach.
* **Counter layout**: the folded linen and the rolling pin stand where the eval put them
  unless a dish's start footprint needs the spot (284 and 140 of 10,000 clips); then they
  move to the front strip of the counter. Decided from start positions only.

* **Camera: orthographic along the eval view, fitted to the dish field.** At the eval
  framing (52 deg perspective fitted to the whole counter and the gantry top) the smallest
  dishes (60-78 px of 1024; 9,569 of 10,000 clips have one under 80) span 18-23 px at 512^2, under
  the verifier's 24 px legibility floor (probe g3-probe2: 8/8 clips failed on it). A
  perspective camera cannot fix it while the whole dish field stays in frame (a 500 mm lens
  still gives 25 px at the back row); an orthographic camera along the same 52 deg view
  direction fitted to the field gives about 27 px. The counter, gantry and back props stay
  in view, slightly cropped at the edges.
* **Enamel, not metal; neutral view.** The kit's tin material is 55 % metallic, so a round
  bowl and a triangular tin of the same paint rendered different hues (g3-probe2, purple
  (200, 120, 220): chroma gap 0.048 against the identity tolerance 0.035). Metallic 0
  (enamel is a dielectric coating) still left 0.036-0.053 under the eval's AgX view
  (g3-probe3: bowls brighter, so AgX desaturated them more). As in G-5 / G-131 / O-12:
  matte enamel (``TIN_ROUGHNESS``, ``TIN_SPECULAR``), Standard view and the eval softbox
  centred over the counter pointing down, so near and far dishes are lit alike. g3-probe5
  (-1.0 EV, whole dish sampled) then read every hue right but round bowls up to x1.5
  brighter than square / triangular tins of the same paint: a flat tin's open wall pair and
  its outer walls face sideways and are shaded, the bowl's rolled rim faces the light; and
  orange bowls clipped at 255. The colour-carrying part declared to the verifier is the tin
  floor (``IDENTITY_PART``, lit the same in every shape) and the exposure is
  ``EXPOSURE_EV``.

Timing: the eval design's sequential pick-and-place (one dish per slot of
``(frames - 12) / moves`` frames from frame 5) replaces the source's simultaneous slide over
frames 18..78; start and end states, and every route, are the source's. Key frames for the
verifier are therefore the first and last frame only (the record has no events).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord


def _task_module():
    """``adapters/g3.py`` (planner and counter layout), loaded by path: importing it as
    ``think_gen.blender_train.adapters.g3`` runs the package ``__init__``, which needs
    pyarrow, absent from Blender's Python."""
    path = Path(__file__).parents[2] / "adapters" / "g3.py"
    spec = importlib.util.spec_from_file_location("blender_train_g3_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


task = _task_module()

FAMILY = "G-3"
VERSION = "g3-v4"
CARD = "G-3-S1"
BASE_Z = 0.02 + 0.035  # dish rest height + tin base thickness
# Camera: the eval's 52 deg view direction, orthographic, fitted to the dish field (every
# start, park and end footprint lies inside |x|, |y| <= 6.26) up to the gripper's travel
# height, at FILL. Projected: 37.9 px per unit at 512^2, so a 60 px dish spans ~27 px.
FIELD = (-6.35, -6.35, 6.35, 6.35, 4.0)
FILL = 0.94
TIN_METALLIC = 0.0  # eval kit: 0.55
TIN_ROUGHNESS = 0.65  # eval kit: 0.38 (G-131 calibrated enamel: 0.65)
TIN_SPECULAR = 0.05  # Principled "Specular IOR Level" (eval: 0.5; G-131 0.0, G-5 0.1)
EXPOSURE_EV = -1.4  # under the Standard view (G-5 / G-131 used -1.0)
IDENTITY_PART = "Tin base"  # the lit floor inside every tin: the colour the verifier samples
PROMPT_RULES = [
    ("two types of shapes", "two types of baking dishes"),
    ("Keep all shapes unchanged", "Keep all dishes unchanged"),
    ("Only rearrange their positions:",
     "Only rearrange their positions using the overhead gantry gripper:"),
    ("group the shapes by type", "group the dishes by type"),
    ("sort the shapes from", "sort the dishes from"),
    ("arrange all shapes in", "arrange all dishes in"),
]  # fmt: skip


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": task.eval_objects(rec),
        "regions": [],
    }


def field_camera(elevation: float):
    """Orthographic camera along the eval view direction, fitted to :data:`FIELD`."""
    import math

    from mathutils import Vector

    from think_gen.blender_train.blender.common import ortho_camera

    x0, y0, x1, y1, top = FIELD
    e = math.radians(elevation)
    target = Vector(((x0 + x1) / 2, (y0 + y1) / 2, top / 2))
    direction = Vector((0.0, -math.cos(e), math.sin(e)))
    # Image extents of the field box: x across, y sin(e) + z cos(e) up.
    span = max(x1 - x0, (y1 - y0) * math.sin(e) + top * math.cos(e))
    return ortho_camera(tuple(target + direction * 40), tuple(target), span / FILL)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import review_bakeware_motion as rbm

    c = review.card(CARD)
    P = eval_input(rec)
    layout = task.counter_layout(P["objects"])
    if layout["conflicts"]:
        raise ValueError(f"dish footprint hits a fixed prop: {layout['conflicts']}")
    motion = task.pick_and_place_plan(P["objects"], rec.frames, layout["obstacles"])
    original = rbm.plan
    rbm.plan = lambda source: motion  # the builder imports plan at call time
    try:
        cam, audit = review.build(P, c)
    finally:
        rbm.plan = original
    chalk = [o for o in bpy.data.objects if o.name.startswith("Chalk destination for ")]
    if len(chalk) != len(P["objects"]):
        raise RuntimeError(f"{len(chalk)} chalk outlines for {len(P['objects'])} dishes")
    for o in chalk:
        bpy.data.objects.remove(o, do_unlink=True)
    for name, key, moved in (("Folded baker's linen", "linen_xy", "linen_moved"),
                             ("Rolling pin", "pin_xy", "pin_moved")):  # fmt: skip
        if layout[moved]:
            dy = layout[key][1] - (task.LINEN[1] if name.startswith("Folded") else task.PIN[1])
            for o in bpy.data.objects:
                if o.name.startswith(name):
                    o.location.y += dy
    elevation = audit.get("perspective_elevation", 52)
    bpy.data.objects.remove(cam, do_unlink=True)
    cam = field_camera(elevation)
    bpy.context.scene.camera = cam
    dishes = [e for e in rec.entities if e.kind == "baking_dish"]
    roots = {e.id: bpy.data.objects[f"Enamel baking dish {e.id}"] for e in dishes}
    enamel = {
        m for r in roots.values() for o in r.children_recursive if o.type == "MESH"
        for m in o.data.materials if m is not None
    }  # fmt: skip
    for m in enamel:
        bsdf = m.node_tree.nodes["Principled BSDF"].inputs
        bsdf["Metallic"].default_value = TIN_METALLIC
        bsdf["Roughness"].default_value = TIN_ROUGHNESS
        bsdf["Specular IOR Level"].default_value = TIN_SPECULAR
    # Colour identity: Standard view (displayed colour follows albedo) and an even softbox
    # centred over the counter, pointing straight down (O-12 / G-5 precedent).
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:
        box.location = (0.0, 0.0, 12.0)
        box.rotation_euler = (0.0, 0.0, 0.0)
        box.data.size = 14.0
    bpy.context.view_layer.update()
    identity = {
        eid: [o for o in r.children_recursive if o.name.startswith(IDENTITY_PART)]
        for eid, r in roots.items()
    }
    if any(len(v) != 1 for v in identity.values()):
        raise RuntimeError(f"expected one {IDENTITY_PART} per dish")

    def anchor(e):
        # Record position (source canvas) through the builder's xy map. Exact on the key
        # frames (first, last), where the planned dish rests where the record says.
        def fn(f: int) -> tuple[float, float, float]:
            x, y = task.xy((e.track[f]["x"], e.track[f]["y"]))
            return (x, y, BASE_Z)

        return fn

    paths, arm = motion["dish_paths"], motion["arm"]

    def state_key(f: int) -> str:
        s = [[round(v, 4) for v in p[f]] for p in paths]
        a = arm[f]
        return json.dumps([s, [round(v, 4) for v in a["position"]], a["engaged"]])

    return Built(
        camera=cam,
        entity_objects={eid: [r] for eid, r in roots.items()},
        anchors={e.id: anchor(e) for e in dishes},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        audit={
            "card": CARD,
            "camera": {
                "projection": "ORTHO",
                "elevation": elevation,
                "field": list(FIELD),
                "fill": FILL,
            },
            "tin": [TIN_METALLIC, TIN_ROUGHNESS, TIN_SPECULAR],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "identity_entities": [e.id for e in dishes],
            "plan_order": motion["order"],
            "plan_moves": len(motion["moves"]),
            "parked": motion["parked"],
            "minimum_clearance": round(motion["minimum_clearance"], 4),
            "linen_moved": layout["linen_moved"],
            "pin_moved": layout["pin_moved"],
            "removed_answer_guides": len(chalk),
            "hdri": audit.get("hdri"),
        },
        state_key=state_key,
    )
