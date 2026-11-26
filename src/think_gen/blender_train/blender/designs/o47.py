"""O-47 training design: the eval "Machining pallet buffer" (card ``O-47-S1``).

Transferred unchanged: the card (``warehouse_floor`` environment, ``robots`` kit, 52 deg
camera, ``paint`` mark) on ``render_any``'s generic card path, with the eval's O-47 hooks
(``review_o47_puzzle.prepare`` / ``bind``): one numbered pallet per tile replaying its
track, white stencilled numbers on the lids, the bays taped out on the floor so the empty
bay reads as an empty taped square from the first frame. Only the input changes: instead
of the recovered abstract tracks (``recover_o47_slides.py``) the ``tiles``, ``o47_board``
and ``o47_moves`` of the eval ``input.json`` are synthesised from the task record (tile
paths from the parameters' layouts, the route and the fitted slide timing).

Generalised (deviations from the eval card):

* board sizes 3 x 3, 4 x 4 and 5 x 5 (eval: the five bench samples were all 3 x 3): 8, 15
  or 24 pallets and n x n taped bays; the binder's calibration and framing already size
  by the board, so a 5 x 5 pallet is ~1.05 world units like a 3 x 3 one;
* pallet paint follows ``tile_color_theme`` (ten themes; eval: the bench clips' blue);
* the pallets are the full cell pitch wide as in the eval (the recovered tile size there
  was the cell);
* the studio side lights are replaced by one softbox over the board (same pallet paint
  otherwise renders a different chroma across 4 x 4 / 5 x 5 boards);
* pallet numbers without the eval's stencil offset (0.012 d): the offset breaks the outline
  of "9" (default font; and "3", "4", "8" in Noto Sans Math), which the 3 x 3 bench boards
  never showed; boards with 9-24 need it.

Prompt: the v8 text with the eval's nouns (pallets, empty bay); counts and rules unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-47"
VERSION = "o47-v4"
CARD = "O-47-S1"
# Even light over the board (G-51 / O-37 precedent): o47-probe1 rendered the same pallet
# paint whiter towards the right of 4 x 4 and 5 x 5 boards (chromaticity up to 0.083 apart,
# value equal) because the studio "Large window" / "Soft fill" lights sit near one side.
SIDE_LIGHTS = ("Large window", "Soft fill")
SOFTBOX = {"location": (0.0, 0.0, 8.0), "size": (20.0, 20.0), "energy": 3200.0}
PROMPT_RULES = [
    ("arrange the numbered tiles", "arrange the numbered pallets"),
    (
        "with the blank space at the bottom-right corner",
        "with the empty bay at the bottom-right corner",
    ),
    (
        "Only tiles adjacent to the blank space can be moved",
        "Only pallets adjacent to the empty bay can be moved",
    ),
    (
        "Slide one tile per move into the blank space",
        "Slide one pallet per move into the empty bay",
    ),
]


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``input.json`` (after ``recover_o47_slides``) for this record."""
    sc = rec.scene
    n, cell = int(sc["size"]), float(sc["cell_px"])
    centres = [sc["board"][0] + (k + 0.5) * cell for k in range(n)]
    tiles = []
    for e in rec.entities:
        if e.kind != "tile":
            continue
        tiles.append(
            {
                "number": int(e.attrs["number"]),
                "rgb": list(e.color),
                "size": [cell, cell],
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
        "objects": [],
        "regions": [],
        "tiles": tiles,
        "o47_board": {
            "cell_centres_x": centres,
            "cell_centres_y": centres,
            "cell_size": cell,
            "initial_layout": sc["initial_layout"],
            "final_layout": sc["target_layout"],
        },
        "o47_moves": rec.answer["moves"],
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import review_o47_puzzle as o47
    import stage as st

    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    card = dict(cards["cards"][CARD])
    P = o47.prepare(eval_input(rec))
    cam, framing = generic.build(P, card)
    made = o47.bind(P, card, st.mats(), ra)
    # The stencil "offset" (eval: 0.012 d) breaks digit outlines that the 3 x 3 bench boards
    # never showed: o47-probe1 rendered "9" / "19" as a hook (default font), o47-probe2 with
    # Noto Sans Math broke "3", "4" and "8" as well. The offset, not the font, is the cause;
    # numbers are drawn at the plain glyph outline in the default font.
    for ob in made:
        if ob.type == "FONT":
            ob.data.offset = 0.0
    for name in SIDE_LIGHTS:
        light = bpy.data.objects.get(name)
        if light is not None:
            bpy.data.objects.remove(light, do_unlink=True)
    dat = bpy.data.lights.new("Board softbox", "AREA")
    dat.shape, dat.energy = "RECTANGLE", SOFTBOX["energy"]
    dat.size, dat.size_y = SOFTBOX["size"]
    box = bpy.data.objects.new("Board softbox", dat)
    bpy.context.collection.objects.link(box)
    box.location = SOFTBOX["location"]  # area lights emit along local -Z: straight down
    bpy.context.view_layer.update()
    tiles = {int(o["number"]): i for i, o in enumerate(P["objects"])}
    entity_objects, identity, anchors = {}, {}, {}
    for e in rec.entities:
        if e.kind != "tile":
            continue
        v = int(e.attrs["number"])
        root = bpy.data.objects[f"Element {tiles[v]}"]
        entity_objects[e.id] = [root]
        identity[e.id] = [c for c in root.children_recursive if c.name.startswith("Robot shell")]
        d = max(ra.footprint(P["objects"][tiles[v]], 0))

        def anchor(f: int, tr=e.track, d=d) -> tuple[float, float, float]:
            x, y = generic.world_xy(tr[f]["x"], tr[f]["y"])
            return (x, y, d * 0.36)

        anchors[e.id] = anchor
    tracks = [e.track for e in rec.entities if e.kind == "tile"]
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        state_key=lambda f: ";".join(f"{t[f]['x']:.2f},{t[f]['y']:.2f}" for t in tracks),
        audit={
            "card": CARD,
            "builder": "render_any generic + review_o47_puzzle",
            "framing": framing,
            "identity_entities": sorted(entity_objects),
            "board": f"{rec.scene['size']}x{rec.scene['size']}",
            "theme": rec.scene["theme"],
            "extra_parts": len(made),
            "route_source": rec.answer["route_source"],
            "number_offset": 0.0,
            "softbox": SOFTBOX,
        },
    )
