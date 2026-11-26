"""G-131 training design: the eval "Bakery nesting-tin selection" (card ``G-131-S1``).

Also serves G-134 ("Biscuit cutter production check", card ``G-134-S1``) through
:mod:`.g134`: both cards are the same scene (``bakery_bench_sequence`` environment,
``bakeware`` open baking tins, 66 deg camera through a 100 mm lens, fill 0.78, sequence row
restaged 260 px in front of the candidate row, red paint ring on the answer).

Transferred unchanged: the eval card run through the eval's generic binder
(:mod:`.generic`), including the card's ``sequence_rows`` restaging
(``render_any.restage_sequence_rows``, which the eval's ``main()`` applies before
calibration). Only the input changes: ``input.json`` is synthesised from the task record
(one object per sequence item and candidate at its slot, and the answer ring as an
``annotation`` stroke).

Deviations from the eval card, each for a reason found in the source parameters:

* **Exact outlines.** The eval kit's ``outline()`` knows only disc, triangle, hexagon
  ("polygon") and square, and builds every other shape class as a square. Training clips
  use seven classes (star, diamond, pentagon, hexagon too), and every clip carries a
  wrong-shape decoy, so a pentagon sequence with a square decoy would render two identical
  answers. The tins here are the eval ``tin`` construction (walls, inner walls, base; the
  round tin with its rolled rim) cut to the record's own outline (``kit =
  "bakeware_exact"``, registered at build time as an additional entry; the eval kits are
  not changed).
* **Size floor.** Drawn sizes span up to 9:1 within a clip (G-131 smallest 11.7 px of
  1,024 against 109 px), so at 512^2 the smallest tins would render ~6 px, under the
  verifier's 24 px legibility floor. Every tin's drawn size is offset by the same amount,
  ``eff' = eff + max(0, MIN_EFF - min(eff))``. An offset keeps order, equality and equal
  steps (G-131's constant size step and G-134's two alternating sizes survive exactly), so
  the answer and every decoy relation are unchanged; only size ratios shrink. The ring
  grows by the same offset.
* **Enamel, not steel.** Every clip has a wrong-colour decoy, so colour is task state. The
  eval tin's tinted steel (metallic 0.55) mirrors the bright room: in probe g131-probe3 the
  same paint read up to 0.13 apart in chromaticity and 2.7x in value between the back and
  front rows (black tins turned grey), and a same-colour hexagon decoy looked like a colour
  decoy. The tins keep the eval construction but are matte coloured enamel (plan 6.1:
  colour-identity families use matte materials, here roughness 0.65 and no specular
  layer: at level 0.2 the reflected room still added a grey offset of ~12 levels that
  varied with position, probe g131-probe6); identity is sampled on the tin floor.
* **Even rows.** The environment's two pendant key lights (1,500 W over the back of the
  bench) are switched off (the shades and bulbs stay): they lit the sequence row far
  brighter than the candidate row, so the same paint read as two colours (probe
  g131-probe4; still 10-15 % brighter at 30 % power, probe g134-probe6).
* **Standard view, -1.0 EV** (O-12 uses -0.8): AgX desaturates a paint as it brightens,
  so the same enamel under ~10 % more light read as a different hue (probe g131-probe5);
  at -0.8 EV a full-red-channel yellow still clipped and shifted hue (probe g134-probe6).
  With every other fix in place, AgX alone still failed 3 of 8 G-131 clips on same-paint
  chromaticity (0.04-0.09, probe g131-probe8). Cost: the bench and room read darker than
  the eval's AgX frames.
* **Near-black paint is charcoal.** A paint whose brightest channel is under 45 (G-131
  black, G-134 35-grey) is lifted to 45: true black enamel renders 19-27, where shading
  noise alone moves its brightness by 1.4x (probe g131-probe5). Its nearest other
  vocabulary colour stays 84 RGB away (100 before) on G-131 and 80 (85) on G-134.
* **Ring clearance.** The ring's centre line is the source stroke's (grown with the size
  offset) but at least ``RING_CLEAR`` px outside the tin's outline: the source ring touches
  square corners on G-131 and, being a fixed 71.8 px on G-134, crosses large answers.
* **Ring timing.** The source ring grows from the answer centre (frames 5-29); the eval
  binder draws a recovered stroke whole from its first frame, which is kept: the ring
  appears complete at frame ``MARK_ON``.

The diagram furniture (choice trays, separator, dashed "?" slot) is not staged, as in the
eval. No nuisance variation yet: the generic binder has no seed.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import generic
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-131"
VERSION = "g131-v1"
CARD = "G-131-S1"
KIT = "bakeware_exact"
MIN_EFF = 60.0  # canvas px; ~27 px at 512^2 under this camera (verifier floor 24)
RING_POINTS = 48
ENAMEL_ROUGHNESS = 0.65
ENAMEL_SPECULAR = 0.0  # Principled "Specular IOR Level" (0.5 = default dielectric)
PENDANT_KEY_SCALE = 0.0  # pendant key lights over the back of the bench (see docstring)
VIEW_TRANSFORM = "Standard"  # overrides the runtime's AgX (see docstring)
EXPOSURE_EV = -1.0  # under the Standard view (O-12 used -0.8)
DARK_FLOOR = 45  # sRGB level the darkest channel of a near-black paint is lifted to
RING_CLEAR = 12.0  # canvas px between the tin's outline and the ring's centre line
PROMPT_RULES = [
    (
        "The scene has two separated areas: a top SEQUENCE area and a bottom CHOICES area.",
        "Baking tins stand on a bakery bench in two rows: a back SEQUENCE row and a front "
        "CHOICES row.",
    ),
    ("In the SEQUENCE area, the shapes form a sequence.",
     "In the SEQUENCE row, the tins form a sequence."),
    ("in the CHOICES area", "in the CHOICES row"),
]  # fmt: skip


def unit_outline(e) -> list[list[float]] | None:  # noqa: ANN001
    """The entity's outline in units of its drawn size (None for a circle)."""
    if e.geom.type == "circle":
        return None
    eff = e.attrs["eff"]
    return [[x / eff, y / eff] for x, y in e.geom.params["points"]]


def eval_input(rec: TaskRecord) -> dict:
    """The eval binder's ``input.json`` for this record (before row restaging)."""
    # Same rule as ``adapters.g131.size_offset`` (not imported here: the adapters package
    # pulls in pyarrow, which Blender's Python lacks).
    effs = [e.attrs["eff"] for e in rec.entities if e.kind in ("sequence", "candidate")]
    add = max(0.0, MIN_EFF - min(effs))
    objects = []
    for e in rec.entities:
        if e.kind not in ("sequence", "candidate"):
            continue
        s = e.track[0]
        eff = e.attrs["eff"] + add
        objects.append(
            {
                "id": e.id,
                "center": [s["x"], s["y"]],
                "size": [eff, eff],
                "rgb": list(e.color),
                "shape": e.attrs["shape"],
                "eff": eff,
                "outline": unit_outline(e),
            }
        )
    mark = rec.entity("mark")
    on = next(f for f, s in enumerate(mark.track) if s.get("visible", True))
    cx, cy = mark.track[-1]["x"], mark.track[-1]["y"]
    target = next(o for o in objects if o["id"] == mark.attrs["target"])
    reach = 0.5 if target["outline"] is None else max(math.hypot(*q) for q in target["outline"])
    # The source stroke's centre line, grown with the size offset; but never closer than
    # RING_CLEAR to the tin's outline (the G-134 ring has a fixed size and cuts through a
    # large answer in the source; a ring through a tin is not a paint mark).
    r = max(
        mark.geom.params["r"] - mark.geom.params["width"] / 2 + add / 2,
        reach * target["eff"] + RING_CLEAR,
    )
    angles = [math.tau * k / RING_POINTS for k in range(RING_POINTS)]
    ring = [[cx + r * math.cos(a), cy + r * math.sin(a)] for a in angles]
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "annotation": [[ring] if f >= on else [] for f in range(rec.frames)],
        "size_offset_px": add,
        "ring_radius_px": r,
    }


def exact_tin(root, w, h, rgb, m, shape="disc", seed=0, outline=None):  # noqa: ANN001, ANN201
    """The eval ``kits.tin`` cut to an exact outline (unit points, y down, about the centre)."""
    import kits as K
    import render_designs as b
    import stage as st

    d = max(w, h)
    # Matte enamel instead of the eval's tinted steel (metal 0.55): see the module docstring.
    if max(rgb) < DARK_FLOOR:
        rgb = [v + DARK_FLOOR - max(rgb) for v in rgb]
    wall = st.tint("Tin enamel", rgb, ENAMEL_ROUGHNESS, metal=0.0)
    wall.node_tree.nodes["Principled BSDF"].inputs[
        "Specular IOR Level"
    ].default_value = ENAMEL_SPECULAR
    if outline is None:
        # kits.tin's round branch, in the enamel.
        K.annulus("Tin wall", d * 0.42, d * 0.5, 0.0, d * 0.30, wall, root)
        b.cyl("Tin base", (0, 0, 0.02), d * 0.46, 0.035, wall, root)
        K.annulus("Rolled rim", d * 0.47, d * 0.52, d * 0.30, d * 0.33, wall, root)
        return d * 0.33
    pts = [(x * w, -y * h) for x, y in outline]
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]  # counter-clockwise, so the base faces up
    inner = [(x * 0.84, y * 0.84) for x, y in pts]
    for j in range(len(pts)):
        p, q, pi, qi = pts[j], pts[(j + 1) % len(pts)], inner[j], inner[(j + 1) % len(pts)]
        b.mesh(
            "Tin wall",
            [(p[0], p[1], 0.02), (q[0], q[1], 0.02), (q[0], q[1], d * 0.3), (p[0], p[1], d * 0.3)],
            [(0, 1, 2, 3)],
            wall,
            root,
        )
        b.mesh(
            "Tin inner wall",
            [(pi[0], pi[1], 0.03), (qi[0], qi[1], 0.03), (qi[0], qi[1], d * 0.3),
             (pi[0], pi[1], d * 0.3)],
            [(0, 1, 2, 3)],
            wall,
            root,
        )  # fmt: skip
    K.prism("Tin base", pts, 0.0, 0.035, wall, root)
    return d * 0.33


def register_kit() -> None:
    """Add the exact-outline bakeware kit to the eval kit table (idempotent, additive)."""
    import kits as K

    K.KITS[KIT] = {"default": (exact_tin, {})}


def build_family(rec: TaskRecord, ctx: DesignContext, card_id: str, rules: list) -> Built:
    """Build the scene for one G-131 / G-134 record."""
    import bpy
    import render_any as ra

    register_kit()
    cards = json.loads((Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json").read_text())
    card = dict(cards["cards"][card_id])
    P = eval_input(rec)
    overrides = {}
    for i, o in enumerate(P["objects"]):
        if o["outline"] is not None:
            overrides[str(i)] = {"outline": o["outline"]}
    card.update(kit=KIT, element_overrides=overrides)
    rows = ra.restage_sequence_rows(P, card["sequence_rows"])
    cam, framing = generic.build(P, card)
    framing["sequence_rows"] = rows
    ids = [o["id"] for o in P["objects"]]
    roots = {i: bpy.data.objects[f"Element {n}"] for n, i in enumerate(ids)}
    ring = bpy.data.objects["Marker stroke 0"]
    centres = {o["id"]: (o["center"], o["eff"]) for o in P["objects"]}

    def anchor_of(eid: str):  # noqa: ANN202
        (x, y), eff = centres[eid]
        wx, wy = generic.world_xy(x, y)
        return lambda f: (wx, wy, 0.03)

    mark = rec.entity("mark")
    target = rec.entity(mark.attrs["target"])
    tx, ty = target.track[0]["x"], target.track[0]["y"]
    r = P["ring_radius_px"]
    # The ring's nearest point to the camera (front of the bench): on the stroke itself.
    rx, ry = generic.world_xy(tx, ty + r)

    anchors = {eid: anchor_of(eid) for eid in ids}
    anchors["mark"] = lambda f: (rx, ry, 0.035)
    on = next(f for f, s in enumerate(mark.track) if s.get("visible", True))
    # The two pendant key lights hang over the back of the bench, so the sequence row was
    # lit far more than the candidate row (probe g131-probe4: black tins 130 vs 52, grey
    # 188 vs 139 on the tin floor). Switched off, the rows read as the same paint.
    for ob in bpy.data.objects:
        if ob.name.startswith("Pendant key") and ob.type == "LIGHT":
            ob.data.energy *= PENDANT_KEY_SCALE
    # AgX desaturates a paint as it brightens, so the same enamel read as two hues where the
    # light differed by ~10 % (probe g131-probe5, magenta 0.051 apart); Standard keeps hue.
    scene = bpy.context.scene
    if VIEW_TRANSFORM == "Standard":
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = EXPOSURE_EV
    # Colour identity is read from the tin's floor: the walls pick up the bench, the
    # neighbouring tins and the red ring (probe g131-probe2: same paint read up to 0.13
    # apart in chromaticity over whole tins).
    bases = {
        eid: [o for o in roots[eid].children_recursive if o.name.startswith("Tin base")]
        for eid in ids
    }
    return Built(
        camera=cam,
        entity_objects={**{eid: [roots[eid]] for eid in ids}, "mark": [ring]},
        identity_objects=bases,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, rules),
        audit={
            "card": card_id,
            "framing": framing,
            "identity_entities": ids,
            "size_offset_px": P["size_offset_px"],
            "ring_radius_px": round(r, 2),
            "kit": KIT,
        },
        state_key=lambda f: "mark" if f >= on else "plain",
    )


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one G-131 record."""
    return build_family(rec, ctx, CARD, PROMPT_RULES)
