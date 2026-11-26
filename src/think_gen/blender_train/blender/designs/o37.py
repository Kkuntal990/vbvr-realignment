"""O-37 training design: the eval "Footlight service bench" (card ``O-37-S1``).

Transferred: the eval builder ``review_final.footlights`` - stage footlights (black mounting
base, steel stem, black reflector, aluminium rim, frosted lens, power cable) on a black
mounting rail across a stage-service workbench, with a lighting controller and a
"FOOTLIGHT SERVICE" panel behind them, ``art_studio_2k`` HDRI and the eval's 60-degree
"cake" inspection camera - run through :mod:`.review`. The construction is copied here
(:func:`footlights`, patched in for the build as ``real_footlights``) because four of its
fixed choices had to be generalised or fixed; everything else is the eval code.

Deviations from the eval card (D5: confirmed eval flags fixed in the training builder):

* **No fixture numbers** (eval flag ``render_extra_cue`` on all five bench samples): the
  eval printed 1..N under the lamps, which the abstract frame lacks and which does the
  counting step for "the 3rd and 7th lights" or "odd positions". Removed.
* **Lit lamps glow gold** (eval flag ``render_attribute_mismatch`` on all five samples: the
  lit lens read pale peach with no glow halo). AgX washes any lens bright enough to read as
  lit to peach (o37-probe1/2), so the scene uses the Standard view at -1 EV (O-12 / G-51
  precedent) and the lens emits a warm gold, and a small warm point light at each lamp
  throws the glow pool onto the rail and bench that the source draws as a halo.
* **Even light along the row** (G-51 precedent, measured in o37-probe1): the studio side
  lights are removed and the softbox hangs over the row, so unlit lenses render alike.
* **Fade, not a switch.** The eval keyed booleans; the source fades every changing lamp
  linearly from frame 5 to frame 29 (adapter docstring), so lens colour, emission and glow
  follow the record's per-frame lit share. A dimmer fade is what a real footlight does.
* **Framing from the record** (the plan's "fixed framing bounds"): the eval framed a fixed
  11.6-unit-wide box and a fixed 11-unit rail for every lamp count. Here the fixture scale
  follows the source lamp pitch (``k`` = pitch / 0.96 world units, clamped to 1-1.6; the
  source draws lamp radius = pitch / 4), the rail spans the row, and the camera box is the
  row plus the controller, so 4-lamp rows are not tiny lamps on a long rail.

The lamp's lit colour in the source (10 colours) is not staged: the v8 prompt names no
colour, and the eval design's warm stage-lamp gold is kept for every clip.
"""

from __future__ import annotations

from contextlib import contextmanager

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-37"
VERSION = "o37-v3"
CARD = "O-37-S1"
S = 12 / 1024
EVAL_PITCH = 0.96  # world pitch of a 10-lamp row, the densest; eval fixture size fits it
MAX_SCALE = 1.6
LIT_RGB = (1.0, 0.42, 0.03, 1.0)  # linear warm gold
OFF_RGB = (0.055, 0.055, 0.055, 1.0)  # the eval's unlit lens
# o37-probe1: (1.0, 0.55, 0.06) at strength 3 rendered cream-white (255,240,217) under AgX.
# o37-probe2: strength 1.6 still rendered peach (255,227,201): AgX desaturates any lamp
# bright enough to read as lit. Standard view at EXPOSURE_EV (O-12 / G-51 precedent) keeps
# the lit lens gold.
LIT_STRENGTH = 2.5
EXPOSURE_EV = -1.0
# Even lighting along the row (G-51 precedent): o37-probe1 rendered same-paint unlit lenses
# 113 -> 153 RGB left to right (ratio 1.29-1.35, at the verifier's limit) because the studio
# "Large window" / "Soft fill" lights sit near one end. Side lights removed; the softbox is
# a rectangle hung over the row.
SOFTBOX = {"location": (0.0, 0.8, 8.0), "size": (30.0, 12.0), "energy": 3000.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
GLOW_W = 25.0
GLOW_RGB = (1.0, 0.72, 0.38)
PROMPT_RULES = [
    (
        "circular lights in a horizontal row on a white background",
        "stage footlights in a horizontal row on a service rail",
    ),
]


def fixture_scale(n: int) -> float:
    """Fixture size relative to the eval's, from the lamp pitch (source radius = pitch / 4)."""
    pitch = 819.2 / n * S
    return min(MAX_SCALE, max(1.0, pitch / EVAL_PITCH))


def _lerp(a: tuple, c: tuple, u: float) -> tuple:
    return tuple(x + (y - x) * u for x, y in zip(a, c))


def footlights(P: dict, m: dict, api) -> tuple:  # noqa: ANN001
    """``review_final.footlights`` generalised (see the module docstring)."""
    import numpy as np
    import render_designs as b
    import stage as st
    from review_final import finish
    from review_objects import table, xy

    table(m, "Stage service workbench")
    lamps = P["lamps"]
    k = P["fixture_scale"]
    xs = [xy(o["center"])[0] for o in lamps]
    half = max(abs(x) for x in xs) + 0.6 * k
    b.box("Footlight mounting rail", (0, 0, 0.04), (2 * half, 0.5 * k, 0.08), m["black_ptd"],
          bevel=0.025)  # fmt: skip
    for i, (o, x) in enumerate(zip(lamps, xs)):
        root = b.root(f"Footlight fixture {i + 1}", (x, 0, 0))
        b.box("Lamp mounting base", (0, 0, 0.10 * k), (0.64 * k, 0.64 * k, 0.12 * k),
              m["black_ptd"], root, bevel=0.06)  # fmt: skip
        b.cyl("Footlight stem", (0, 0, 0.30 * k), 0.065 * k, 0.34 * k, m["steel"], root)
        b.cyl("Footlight aluminum reflector", (0, 0, 0.56 * k), 0.35 * k, 0.35 * k,
              m["black_ptd"], root)  # fmt: skip
        b.torus("Footlight silver rim", (0, 0, 0.75 * k), 0.32 * k, 0.032 * k, m["alu"], root)
        mat = st.tint("Footlight unique diffuser " + str(i), (90, 90, 90)).copy()
        node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        glow_data = bpy.data.lights.new(f"Footlight glow {i + 1}", "POINT")
        glow_data.color = GLOW_RGB
        glow_data.shadow_soft_size = 0.25 * k
        glow = bpy.data.objects.new(f"Footlight glow {i + 1}", glow_data)
        bpy.context.collection.objects.link(glow)
        glow.parent = root
        glow.location = (0, 0, 1.05 * k)
        for f, u in enumerate(o["lit"], 1):
            rgb = _lerp(OFF_RGB, LIT_RGB, u)
            for name in ["Base Color", "Emission Color"]:
                node.inputs[name].default_value = rgb
                node.inputs[name].keyframe_insert("default_value", frame=f)
            node.inputs["Emission Strength"].default_value = LIT_STRENGTH * u
            node.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
            glow_data.energy = GLOW_W * k * u
            glow_data.keyframe_insert("energy", frame=f)
        b.sphere("Frosted lamp lens", (0, 0, 0.745 * k), 0.31 * k, mat, root,
                 scale=(1, 1, 0.24))  # fmt: skip
        b.tube("Lamp power cable", [(0, 0.15 * k, 0.09 * k), (0, 0.9 * k, 0.045),
               (0.3 * k, 1.1 * k, 0.04)], 0.022, m["black"], root)  # fmt: skip
    b.box("Lighting controller", (0, 2.3, 0.15), (3.3, 1.15, 0.3), m["black_ptd"], bevel=0.07)
    for x in np.linspace(-1.25, 1.25, 10):
        b.box("Controller slider", (float(x), 2.3, 0.32), (0.10, 0.5, 0.04), m["alu"])
    b.text("Lighting service panel", "FOOTLIGHT SERVICE", (0, 3.15, 0.025), 0.24, m["black"])
    out = finish(P["source_prompt"], lamps=[dict(center=o["center"]) for o in lamps])
    return ((-half - 0.25, -1.5, half + 0.25, 3.6, 0.9), *out[1:])


@contextmanager
def patched_builder():
    """Build ``real_footlights`` with :func:`footlights` for the duration of one build."""
    import review_final

    old = review_final.BUILDERS["real_footlights"]
    review_final.BUILDERS["real_footlights"] = footlights
    try:
        yield
    finally:
        review_final.BUILDERS["real_footlights"] = old


def eval_input(rec: TaskRecord) -> dict:
    """The builder's ``P`` for this record."""
    lamps = [e for e in rec.entities if e.kind == "lamp"]
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "fixture_scale": fixture_scale(len(lamps)),
        "view_transform": "Standard",
        "lamps": [
            {"center": [e.track[0]["x"], e.track[0]["y"]], "lit": [s["lit"] for s in e.track]}
            for e in lamps
        ],
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    lamps = [e for e in rec.entities if e.kind == "lamp"]
    k = fixture_scale(len(lamps))
    with patched_builder():
        cam, audit = review.build(eval_input(rec), review.card(CARD))
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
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
    roots = [bpy.data.objects.get(f"Footlight fixture {i + 1}") for i in range(len(lamps))]
    if any(r is None for r in roots):
        raise RuntimeError("builder did not make every footlight")
    lenses = {
        e.id: [o for o in r.children_recursive if o.name.startswith("Frosted lamp lens")]
        for e, r in zip(lamps, roots)
    }

    def anchor(r):  # noqa: ANN001, ANN202
        x = r.location.x
        return lambda f: (x, 0.0, 0.80 * k)

    def state_key(f: int) -> str:
        return ",".join(f"{e.state(f)['lit']:.4f}" for e in lamps)

    return Built(
        camera=cam,
        entity_objects={e.id: [r] for e, r in zip(lamps, roots)},
        anchors={e.id: anchor(r) for e, r in zip(lamps, roots)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=lenses,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in lamps],
            "camera_plane": audit.get("camera_plane"),
            "fixture_scale": k,
        },
    )
