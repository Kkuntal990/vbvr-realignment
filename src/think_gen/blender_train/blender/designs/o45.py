"""O-45 training design: the eval watercolor palette (card ``O-45-S1``, ``watercolor_palette``).

Transferred unchanged: the eval builder ``review_final.palette`` (artist worktable with
linen, brushes, sketchbook, brush pot and scissors, watercolor paper pad, one porcelain
palette carrying a row of aluminium paint pans, "?" on the missing position until the
answer frame, 52-degree close camera, ``art_studio_2k`` HDRI) run through :mod:`.review`.
``P`` (one bead per position at the source slot centres, the answer index and birth frame)
is synthesised from the record. The eval's three kinds cover the eight source task types:

* ``color`` (color_cycle): round pans, pigment at the record colour; the answer pan stands
  empty with "?" and its pigment appears at the reveal;
* ``shape`` (shape_cycle, mixed, direction_cycle): shaped paint cakes in shaped metal pans
  (source polygons; "star" as the source draws it, a pentagon; mixed keeps each element's
  colour). Direction elements are arrow-shaped cakes in a dark pigment, pointing as the
  source draws them (vertical component flipped relative to the parameter name; the prompt
  never names a direction). The answer cake appears at the reveal where "?" stood;
* ``arithmetic`` (arithmetic, fibonacci, geometric, power): round pans of one ochre paint
  printed with the numbers.

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Lengths 5-8 and every type.** The eval saw lengths 6-8 of three kinds; the builder is
  fed any n, and the eight task types map onto its three kinds as above.
* **Reveal frame.** The source cross-dissolves the whole picture over frames 5-19; a paint
  cake cannot dissolve, so it appears at the dissolve midpoint (``REVEAL`` = 12, the eval's
  own answer frame).
* **Numbers at uniform slots.** The source lays number text out by glyph width; the pans
  stand at the uniform slot pitch of the other types (as the eval did).
* **Answer number pan empty until the reveal.** In the eval only the printed number
  appeared, a ~14 px glyph at 512^2 for one digit (under the verifier's 24 px); here the
  last pan stands empty with "?" like the colour kind and its numbered cake appears at the
  reveal. Numbers of three characters ("-12", "100") are shrunk to fit the pan.
* **Even colour (eval flags O-45 00000 and 00001: pale red/orange pans, two greens of
  different shade).** As in G-51: Standard view at ``EXPOSURE_EV`` (displayed colour
  follows albedo; AgX washed saturated paint out), the two side area lights removed (they
  shade one end of the row darker), and one rectangular softbox over the row.
* **Label.** "REPEATING COLOR STUDY" printed the rule the v8 prompt removed; it reads
  "COLOR STUDY".
* Light energies get a +-10 % nuisance jitter per clip (D4).

Not fixed (source): ``ambiguous_cycle`` (the shown elements also fit a longer cycle with a
different next element; the eval's prompt flag on bench 00000 is this property).
"""

from __future__ import annotations

import math

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-45"
VERSION = "o45-v2"
CARD = "O-45-S1"
S = 12 / 1024
MID_Y = 511.5
REVEAL = 12
EXPOSURE_EV = -1.0
SOFTBOX = {"location": (0.0, 0.0, 8.0), "size": (30.0, 12.0), "energy": 3000.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
OCHRE = (183, 152, 99)  # the eval's number-pan paint
ARROW_PAINT = (52, 54, 60)
PAN_TOP = 0.37
R_FG = {5: 57.5, 6: 43.5, 7: 57.5, 8: 57.5}  # source element radius (px) per length
SHAPE_PTS = 32
ARROW_POLY = [(-59, -8), (20, -8), (20, -26), (56, 0), (20, 26), (20, 8), (-59, 8)]
ARROW = {
    "top": (0, 1), "bottom": (0, -1), "left": (-1, 0), "right": (1, 0),
    "top-left": (-1, 1), "top-right": (1, 1), "bottom-left": (-1, -1), "bottom-right": (1, -1),
}  # fmt: skip
_ROUND = (
    "The scene shows a sequence.",
    "The scene shows a sequence of watercolor pans on a porcelain palette.",
)
_SHAPED = (
    "The scene shows a sequence.",
    "The scene shows a sequence of shaped watercolor cakes on a porcelain palette.",
)
PROMPT_RULES = {
    "color": [_ROUND, ("The last position", "The last pan")],
    "arithmetic": [_ROUND, ("The last position", "The last pan")],
    "shape": [_SHAPED],
    "direction": [_SHAPED],
}


def _regular(k: int, r: float, first_deg: float) -> list[tuple[float, float]]:
    return [
        (r * math.cos(math.radians(first_deg + 360 * j / k)),
         -r * math.sin(math.radians(first_deg + 360 * j / k)))
        for j in range(k)
    ]  # fmt: skip


def polygon(shape: str | None, direction: str | None, r: float) -> list[tuple[float, float]]:
    """Source-shaped outline (canvas px, y down) scaled to an element of radius ``r``."""
    k = r / 57.5
    if direction is not None:
        ux, uy = ARROW[direction]
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        return [(k * (a * ux - b * uy), k * (a * uy + b * ux)) for a, b in ARROW_POLY]
    if shape == "circle":
        return _regular(SHAPE_PTS, r, 90)
    if shape == "diamond":
        return _regular(4, r, 90)
    if shape == "square":
        h = 49.5 * k
        return [(-h, -h), (h, -h), (h, h), (-h, h)]
    if shape == "pentagon":
        return _regular(5, 52.5 * k, 90)
    if shape == "triangle":
        # The source triangle (circumradius 67.5 about its centroid) recentred on its box.
        pts = _regular(3, 67.5 * k, 90)
        dy = -(min(y for _, y in pts) + max(y for _, y in pts)) / 2
        return [(x, y + dy) for x, y in pts]
    raise ValueError(shape)


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    sc = rec.scene
    n, kind = sc["n"], sc["kind"]
    r = R_FG[n]
    beads = []
    for i, x in enumerate(sc["slots"]):
        b = {"center": [x, MID_Y], "size": [2 * r, 2 * r]}
        if kind == "color":
            b["rgb"] = sc["colors"][i]
        elif kind == "arithmetic":
            b["rgb"], b["number"] = list(OCHRE), sc["values"][i]
        else:
            direction = sc["values"][i] if kind == "direction" else None
            b["rgb"] = list(ARROW_PAINT) if kind == "direction" else sc["colors"][i]
            pts = polygon(sc["shapes"][i], direction, r)
            b["polygon"] = [[x + px, MID_Y + py] for px, py in pts]
        beads.append(b)
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "beads": beads,
        "sequence_kind": "shape" if kind == "direction" else kind,
        "answer_index": n - 1,
        "answer_birth": REVEAL,
        "view_transform": "Standard",
    }


def _near(name: str, xs: list[float]) -> list[list[bpy.types.Object]]:
    """Unparented objects whose name starts with ``name``, grouped by nearest slot x."""
    out: list[list[bpy.types.Object]] = [[] for _ in xs]
    for ob in bpy.data.objects:
        if ob.parent is None and ob.name.split(".")[0] == name:
            i = min(range(len(xs)), key=lambda k: abs(ob.location.x - xs[k]))
            if abs(ob.location.x - xs[i]) < 0.05:
                out[i].append(ob)
    return out


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    sc = rec.scene
    kind, n = sc["kind"], sc["n"]
    cam, audit = review.build(eval_input(rec), review.card(CARD))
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
    rng = ctx.rng("o45")
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    label = bpy.data.objects.get("Sequence study label")
    if label is not None and label.data.body == "REPEATING COLOR STUDY":
        label.data.body = "COLOR STUDY"
    xs = [(x - 512) * S for x in sc["slots"]]
    ids = [f"num_{i}" if kind == "arithmetic" else f"seq_{i}" for i in range(n - 1)]
    entity_objects: dict[str, list] = {}
    identity: dict[str, list] = {}
    if kind in ("shape", "direction"):
        roots = _near("Source-shaped watercolor pan", xs)
        if any(len(r) != 1 for r in roots):
            raise RuntimeError("builder did not make one shaped pan per position")
        for eid, r in zip(ids + ["answer"], roots):
            entity_objects[eid] = r
            identity[eid] = [o for o in r[0].children if o.name.startswith("Shaped watercolor")]
    else:
        pans = _near("Aluminum watercolor pan", xs)
        lips = _near("Rolled circular paint pan lip", xs)
        paints = _near("Watercolor pigment", xs)
        numbers = _near("Paint batch number", xs)
        if any(len(p) != 1 for p in pans + paints):
            raise RuntimeError("builder did not make one pan per position")
        if kind == "arithmetic":
            for ob in [o for grp in numbers for o in grp]:
                chars = len(ob.data.body)
                if chars > 2:
                    ob.scale = (2.2 / chars,) * 3
            # The answer pan stands empty with "?" until the reveal (see the docstring).
            for ob in paints[-1]:
                for f in range(rec.frames):
                    ob.hide_render = ob.hide_viewport = f < REVEAL
                    ob.keyframe_insert("hide_render", frame=f + 1)
                    ob.keyframe_insert("hide_viewport", frame=f + 1)
        for i, eid in enumerate(ids):
            entity_objects[eid] = pans[i] + lips[i] + paints[i] + numbers[i]
            identity[eid] = paints[i]
        entity_objects["answer"] = paints[-1] + numbers[-1]
        identity["answer"] = paints[-1]
    anchors = {}
    for eid, x in zip(ids + ["answer"], xs):
        anchors[eid] = lambda f, p=(x, 0.0, PAN_TOP): p
    bpy.context.view_layer.update()
    rules = PROMPT_RULES[kind]
    declared = list(entity_objects) if kind in ("color", "shape") else []
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, rules),
        identity_objects=identity,
        state_key=lambda f: str(f >= REVEAL),
        audit={
            "card": CARD,
            "kind": kind,
            "identity_entities": declared,
            "identity_record_sep": True,  # free RGB palette: near-duplicate pairs exist
            "identity_control_farthest": True,
            "camera_plane": audit.get("camera_plane"),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "softbox": SOFTBOX,
            "hdri": audit.get("hdri"),
        },
    )
