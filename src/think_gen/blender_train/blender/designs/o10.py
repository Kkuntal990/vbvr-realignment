"""O-10 training design: the eval pastry-cutter analogy (card ``O-10-S1``, ``deep_pastry_cutters``).

Transferred unchanged: the eval builder ``review_baking_outlines.scene`` (rolled-steel cookie
cutters with coloured silicone grip caps, or golden biscuits with coloured fondant for the
filled style, each on its own walnut board with parchment; maple bakery counter, tiled
backsplash, rolling pin, bench scraper, flour bowl, folded linen; REFERENCE / MATCH THE
CHANGE labels; bench arrows; a piped-chocolate "?" on the answer board that dissolves into a
copy of the query cutter, which then takes the demonstrated change; 56 deg perspective
camera) run through :mod:`.review`.

Generalised (the eval fed it per-sample constants: ``recover_outline_tools.py`` indexed a
five-entry table of shape kinds and outline weights by sample number, and the flour scatter
was seeded by the sample number):

* cutter geometry comes from the record (``attrs["cutter"]``: the symbol's union outline
  with a hole inset by the source's true stroke width, 2/4/6/8 px for thin / outline-class /
  thick / very thick; crescents keep both circles as nested rings; filled styles a biscuit
  of the filled outline, the crescent included);
* the flour scatter is seeded by the clip seed (nuisance variation).

Deviations from the eval card, each for a confirmed defect or for the verifier:

* polygon winding is normalised (counter-clockwise after the builder's y flip) before the
  builder extrudes it. The eval star (sample 3) was wound the other way: its prisms had
  inward normals, the exact boolean that opens the hollow went wrong, and the release frames
  show the star cutters as ghost outlines without steel walls;
* the eval filled cutter always used the outer polygon, so a filled crescent would have been
  a full disc; it is now the crescent outline (no bench sample had a filled crescent);
* the rolled grip lips scale with the wall (radius = ``LIP_FRACTION`` x wall) instead of a
  fixed 0.013, so the visible rim keeps the source's 1:2:3:4 weight ratios (a fixed lip
  compressed them to about 1:1.6:2.2:2.8);
* the 4-frame dissolves end on the source's steps (frames 12-15 and 27-30) instead of
  starting there, so every key frame shows a settled state: "?" until 15, the copy of C
  from 15, the answer from 30 (from 15 when the change is invisible);
* compound symbols (plus, cross, L, T) are one cutter of the union outline; the source's
  internal seams (each overlapping rectangle outlined) are not manufactured.

* Standard view at ``EXPOSURE_EV`` instead of AgX (probe o10-probe1): AgX washed saturated
  greens and yellows to pastel and rendered the same paint with different chroma on a
  fondant face and a thin silicone rim (identity chroma gap 0.04-0.09 against 0.035);
  under Standard, displayed colour follows albedo (the O-12 setting);
* the eval softbox sat in front of the play area at (0, -3, 10), so the near row rendered
  lighter and less saturated than the far row (probe o10-probe2: the same 4 px L cutter
  read (83, 144, 42) top left and (114, 171, 84) bottom right, chroma gap 0.07); it is
  centred overhead and enlarged as in O-12, and the coloured parts (silicone caps and lips,
  fondant) are made matte (roughness ``MATTE_ROUGHNESS``) so the 56-degree camera does not
  pick up a different softbox sheen on each row.

Not changed: the board layout, props, lighting rig and camera.
"""

from __future__ import annotations

import json

import bpy
import review_baking_outlines as rbo

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-10"
VERSION = "o10-v4"
EXPOSURE_EV = -0.8
MATTE_ROUGHNESS = 0.8
CARD = "O-10-S1"
SCALE = 0.018  # world units per source px (eval builder)
TRAY_X = {0: -3.25, 1: 3.25}
TRAY_Y = {0: 2.3, 1: -2.2}
COPY_STEP, ANSWER_STEP = 15, 30
LIP_FRACTION = 0.25
RIM_TOP, FACE_TOP = 0.70, 0.42
COLOUR_PARTS = ("Colored silicone grip cap", "Colored rolled grip lip", "Fondant cookie face")
BOARD_PARTS = ("Baking presentation board", "Parchment sheet")
# One rule list per v8 template (3 templates over all 10,000 prompts); every rule of the
# chosen list must match.
PROMPT_RULES = [
    [
        ("shape-style analogy.", "shape-style analogy set out on four baking boards."),
        ("the right shape in the second row", "the right board in the second row"),
    ],
    [
        (
            "Follow the analogy A:B :: C:?.",
            "Follow the analogy A:B :: C:? on the four baking boards.",
        ),
        ("the second-row right shape", "the second-row right board"),
    ],
    [
        ("In this A:B :: C:? analogy,", "In this A:B :: C:? analogy on four baking boards,"),
        ("the second-row shape", "the piece on the second-row right board"),
    ],
]


def natural_prompt(text: str) -> str:
    """The v8 prompt with the template's rules applied (refuses unknown templates)."""
    for rules in PROMPT_RULES:
        if rules[0][0] in text:
            return phrase_map(text, rules)
    raise ValueError(f"no O-10 prompt template matches: {text!r}")


def _ccw(points: list[list[float]]) -> list[list[float]]:
    """Source points (y down) ordered so the builder's (x, -y) copy is counter-clockwise."""
    n = len(points)
    area = sum(
        points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
        for i in range(n)
    )
    return points if area < 0 else points[::-1]


def physical_cell(e, birth: int) -> dict:
    """The eval builder's ``physical_outline_cells`` entry for one record cell."""
    cut = e.attrs["cutter"]
    loops = [
        {"polygon": _ccw(lp["polygon"]), "holes": [_ccw(h) for h in lp["holes"]]}
        for lp in cut["loops"]
    ]
    pts = [p for lp in cut["loops"] for p in lp["polygon"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    s = e.track[-1]
    return {
        "row": e.attrs["row"],
        "col": e.attrs["col"],
        "birth": birth,
        "polygon": _ccw(cut["polygon"]),
        "holes": loops[0]["holes"],
        "loops": loops,
        "rgb": list(e.color),
        "filled": e.attrs["style"] == "filled",
        "source_size": [max(xs) - min(xs), max(ys) - min(ys)],
        "source_center": [s["x"], s["y"]],
        "shape": e.attrs["symbol"],
        "source_outline_weight": e.attrs["width"] or 0,
    }


def anchor_point(e) -> tuple[float, float]:
    """A point on the piece in builder-local source px, below its top-most vertex.

    Outlines: mid-wall (half the stroke inside the edge). Filled: 6 px inside, not the
    centre, which a crescent biscuit does not cover.
    """
    x, y = min(e.attrs["cutter"]["polygon"], key=lambda p: p[1])
    return (x, y + (6.0 if e.attrs["style"] == "filled" else e.attrs["width"] / 2))


def _descendants(objs: list) -> list:
    out = []
    for o in objs:
        out += [o, *o.children_recursive]
    return out


def identity_objects_of(pieces: dict) -> dict:
    """The colour-carrying parts of each entity's piece (caps, lips, fondant)."""
    return {
        k: [o for o in _descendants(objs) if o.name.startswith(COLOUR_PARTS)]
        for k, objs in pieces.items()
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    cells = {e.id: e for e in rec.entities if e.kind == "analogy_shape"}
    order = ["cell_A", "cell_B", "cell_C", "cell_D"]
    P = {
        "family": rec.family,
        "sample": str(ctx.seed),  # seeds the flour scatter only
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "view_transform": "Standard",
        "review_transform": rec.scene.get("transformation"),
        "physical_outline_cells": [
            physical_cell(cells[k], COPY_STEP if k == "cell_D" else 0) for k in order
        ],
    }
    # Dissolves end on the native steps (see module docstring); restored after the build.
    saved = (rbo.COPY_STEP, rbo.ANSWER_STEP)
    rbo.COPY_STEP = COPY_STEP - rbo.DISSOLVE + 1
    rbo.ANSWER_STEP = ANSWER_STEP - rbo.DISSOLVE + 1
    try:
        cam, audit = review.build(P, c)
    finally:
        rbo.COPY_STEP, rbo.ANSWER_STEP = saved
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:  # O-12 setting: straight down, centred, larger
        box.location = (0.0, 0.3, 12.0)
        box.rotation_euler = (0.0, 0.0, 0.0)
        box.data.size = 14.0
    reveal = audit["answer_reveal"]
    if reveal["query_copy"]["present"] != ("cell_D_copy" in cells):
        raise RuntimeError("builder and record disagree on whether the copy step is visible")

    trays = sorted(
        (o for o in bpy.data.objects if o.name.startswith("Rigid pastry presentation tray")),
        key=lambda o: int(o.name.rsplit(" ", 1)[-1].split(".")[0]),
    )
    if len(trays) != 4:
        raise RuntimeError(f"builder made {len(trays)} trays")
    by_tray = dict(zip(order, trays))

    def named(root, prefix):
        return next(o for o in root.children if o.name.startswith(prefix))

    pieces = {
        k: [o for o in by_tray[k].children if not o.name.startswith(BOARD_PARTS)] for k in order[:3]
    }
    pieces["cell_D"] = [named(by_tray["cell_D"], "Answer cutter")]
    if "cell_D_copy" in cells:
        pieces["cell_D_copy"] = [named(by_tray["cell_D"], "Unchanged copy of the query cutter")]
    qmark = named(by_tray["cell_D"], "Piped chocolate question mark")

    # Grip lips scale with the wall so the rim keeps the source's weight ratios.
    for k, objs in pieces.items():
        w = cells[k].attrs["width"]
        for o in _descendants(objs):
            if w and o.name.startswith("Colored rolled grip lip"):
                o.data.bevel_depth = LIP_FRACTION * w * SCALE

    for o in {o for objs in identity_objects_of(pieces).values() for o in objs}:
        for slot in o.material_slots:
            for node in slot.material.node_tree.nodes if slot.material else []:
                if node.type == "BSDF_PRINCIPLED":
                    node.inputs["Roughness"].default_value = MATTE_ROUGHNESS

    entity_objects = {k: pieces[k] for k in cells}
    entity_objects["question_mark"] = [qmark]
    identity_objects = identity_objects_of(pieces)

    def anchor(k):
        e = cells[k]
        x = TRAY_X[e.attrs["col"]]
        y = TRAY_Y[e.attrs["row"]]
        a, v = anchor_point(e)
        z = FACE_TOP if e.attrs["style"] == "filled" else RIM_TOP
        pt = (x + a * SCALE, y - v * SCALE, z)
        return lambda f: pt

    qx, qy = TRAY_X[1], TRAY_Y[1]
    q_pt = (qx, qy - 0.58, 0.121 + 0.102 * 0.6)  # the piped dot (builder geometry)
    anchors = {k: anchor(k) for k in cells}
    anchors["question_mark"] = lambda f: q_pt

    alphas = list(
        zip(
            reveal["question_mark_alpha"],
            reveal["query_copy"]["alpha"] or [0] * rec.frames,
            reveal["answer_alpha"],
        )
    )

    def state_key(f: int) -> str:
        return json.dumps(alphas[min(f, len(alphas) - 1)])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=natural_prompt(rec.prompt),
        identity_objects=identity_objects,
        state_key=state_key,
        audit={
            "card": CARD,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            # A 2 px stroke's cap and lip are 1-2 px wide at 512^2, so every sample of them
            # mixes in steel and parchment (probe o10-probe3: same material, chroma gap
            # 0.06-0.11 on thin cells only). All cells share one colour and their colour
            # parts are built from the same paint, so thin cells are not sampled.
            "identity_entities": sorted(k for k in cells if cells[k].attrs["width"] != 2),
            "dissolve_frames": rbo.DISSOLVE,
            "steps": [COPY_STEP, ANSWER_STEP],
            "answer_reveal": {k: v for k, v in reveal.items() if k != "question_mark"},
        },
    )
