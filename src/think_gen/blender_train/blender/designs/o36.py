"""O-36 training design: the eval "Crates on marked warehouse grid" (card ``O-36-S1``).

Transferred unchanged: the eval builder ``review_final.transfer_grid`` (concrete warehouse
transfer deck, painted white lines for every cell of the n x n grid, row letters and column
numbers, a strapped and labelled shipping crate in the block colour on a wooden pallet per
block, ``art_studio_2k`` HDRI, the eval's 60-degree "cake" inspection camera over the fixed
12 x 12 deck) run through :mod:`.review`; ``P`` is synthesised from the task record.

Generalised (deviations from the eval input, each for a stated reason):

* **Geometry from the parameters, not recovered pixels.** The eval fed pallet centres, sizes
  and per-frame paths tracked from the five bench videos (``[row, col]`` read back from
  pixels). Here each pallet's centre path is the record track (``[row, col]`` parameters,
  convention asserted by gate G1) and its footprint is the measured source block side,
  0.85 x cell (the eval's recovered 0.79 x cell was the fill without the black border).
* **Even, matte crate paint** (o36-probe1 failed the same-paint check on 4 of 8 clips):
  matte paint (roughness 0.9) instead of the eval's glossy crate surface, the Standard view
  at -1 EV instead of AgX, the studio side lights removed and the softbox hung flat over
  the deck (G-51 / O-12 precedent); identity is sampled on the crate lids.
* The deck, grid and camera are already parameter-driven in the eval builder (grid_n 4-12
  all span the same 12 x 12 deck), so nothing else changes.

The v8 prompt names no block colour (every block moves, so colour selects nothing); the
crates keep the source colour as their paint, and the prompt only renames blocks as crates.
"""

from __future__ import annotations

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-36"
VERSION = "o36-v2"
CARD = "O-36-S1"
S = 12 / 1024
ANCHOR_Z = 0.62  # crate lid top (lid centre 0.59, half height 0.03)
PROMPT_RULES = [
    ("square blocks", "shipping crates on pallets"),
    ("block", "crate"),  # "All blocks", "every block", "each block"
]
PAINTED = ("Separate shipping crate", "Crate lid")
# Same-paint consistency (o36-probe1: 4 of 8 clips failed the verifier's same-paint check,
# e.g. crimson crates 221-245 R / 52-142 G across one deck, maroon chroma gap 0.21). Causes,
# as in G-51: the glossy crate paint under AgX and the studio side lights near one deck
# edge. Fix (G-51 / O-12 precedent): matte crate paint, Standard view at EXPOSURE_EV, side
# lights removed and the softbox hung flat over the whole deck.
PAINT_ROUGH = 0.9
EXPOSURE_EV = -1.0
SOFTBOX = {"location": (0.0, 0.0, 8.0), "size": (30.0, 30.0), "energy": 7500.0}
SIDE_LIGHTS = ("Large window", "Soft fill")
IDENTITY_PARTS = ("Crate lid",)  # the top face: one orientation for every crate


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> deck world (the eval's ``review_objects.xy``)."""
    return (x - 512) * S, (512 - y) * S


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    blocks = [e for e in rec.entities if e.kind == "block"]
    pallets = []
    for e in blocks:
        side = e.geom.params["w"]
        pallets.append(
            {
                "center": [e.track[0]["x"], e.track[0]["y"]],
                "size": [side, side],
                "rgb": list(e.color),
                "row": e.attrs["row"],
                "col": e.attrs["col"],
                "path": [[s["x"], s["y"]] for s in e.track],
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
        "grid_n": rec.scene["grid_n"],
        "step_count": rec.scene["steps"],
        "direction": rec.scene["direction"],
        "pallets": pallets,
        "view_transform": "Standard",
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    cam, audit = review.build(eval_input(rec), review.card(CARD))
    import render_designs as b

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
    blocks = [e for e in rec.entities if e.kind == "block"]
    rgb = tuple(blocks[0].color)
    paint = b.mat(f"O-36 matte crate paint {rgb}", rgb, PAINT_ROUGH)
    roots = [bpy.data.objects.get(f"Rigid parcel pallet {i + 1}") for i in range(len(blocks))]
    if any(r is None for r in roots):
        raise RuntimeError(
            f"builder made {sum(r is not None for r in roots)} of {len(blocks)} pallets"
        )
    for r in roots:
        for o in r.children_recursive:
            if o.name.startswith(PAINTED):
                o.data.materials.clear()
                o.data.materials.append(paint)
    entity_objects = {e.id: [r] for e, r in zip(blocks, roots)}
    identity_objects = {
        e.id: [o for o in r.children_recursive if o.name.startswith(IDENTITY_PARTS)]
        for e, r in zip(blocks, roots)
    }

    def anchor(e):  # noqa: ANN001, ANN202
        return lambda f: (*xy(e.state(f)["x"], e.state(f)["y"]), ANCHOR_Z)

    def state_key(f: int) -> str:
        s = blocks[0].state(f)
        return f"{s['x']:.2f},{s['y']:.2f}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors={e.id: anchor(e) for e in blocks},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in blocks],
            "camera_plane": audit.get("camera_plane"),
            "grid_n": rec.scene["grid_n"],
        },
    )
