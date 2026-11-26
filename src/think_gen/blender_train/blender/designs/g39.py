"""G-39 training design: the eval handmade soap inspection (card ``G-39-S1``, ``soap_attention``).

Transferred unchanged: the eval builder ``review_dynamics.soap_scene`` (soap maker's maple
counter, woven linen drying cloth, two hand-poured soaps with an embossed SOAP stamp,
overhead "top" camera) run through :mod:`.review`, with the soap outlines, colours and
centres taken from the task record instead of recovered from the bench video.

Deviations from the eval card, and why:

* **The attention box slides and resizes instead of crossfading.** The bench generator
  crossfades two fixed boxes (which the eval builder reproduces with two alpha-keyed
  rectangles); the training generator moves one box linearly from the start soap to the
  other between frames 5 and 19 (measured, ``adapters/g39.py``). Following the clip (D6),
  the builder gets no ``attention_boxes``; the box is built here as four green bars at the
  eval rectangle's height and colour, keyed per frame from the record, so the stroke keeps
  its width while the box changes size. Stroke 8 canvas px as in the source.
* **Triangle soaps (eval open flag, D5).** The generator's triangle is a flat wedge in the
  upper half of its box. The eval builder stamped SOAP at the box centre, off the wedge, so
  the wedge read as "a thin aqua sliver with no stamp" (r2 sample 00002 flag). Here the
  stamp is centred on the wedge's own centroid and bounding box; the wedge itself is kept
  as drawn (it is what the source shows, and the box geometry depends on it).
* **Standard view transform at -1.1 EV instead of AgX** (probes g39-probe1/2): under the eval
  AgX look the soaps rendered as pastels (source (155,225,248) and (175,220,213), 41 RGB
  apart, rendered 10 apart), so two differently coloured soaps became indistinguishable
  (defect class 9). Same remedy as O-12. At -0.8 EV (probe 2) a linear fit of rendered
  against source soap colour gave gain 1.23 (0.99 plus a 0.10 sheen offset) and light
  colours clipped at 255, hence -1.1 EV.
* Light energies get a +-10 % nuisance jitter per clip (D4).
* Colours are random per clip (19,977 distinct over 10,000 clips); about 1 % of clips put
  the two soaps under 30 RGB apart, so the design opts in to ``identity_record_sep``
  (pairs the record itself puts under 25 RGB are logged, not failed).

The module is parameter-driven (``box_bars`` takes any per-frame ``(centre_x, half)``
track) so the no-bench sibling G-22 (attention shift, same objects) can reuse it.
"""

from __future__ import annotations

import bpy
import render_designs as b

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-39"
VERSION = "g39-v4"
EXPOSURE_EV = -1.1
CARD = "G-39-S1"
S = 12 / 1024  # builder units per canvas px (review_objects.S)
ROW_Y = 512.0
SOAP_TOP = 0.50
BOX_Z, BOX_RGB, BOX_STROKE_PX, BOX_THICK = 0.56, (13, 178, 38), 8.0, 0.03
SIDES = ("top", "bottom", "left", "right")
PROMPT_RULES = [
    ("two objects", "two soaps"),
    ("one of the objects", "one of the soaps"),
    ("The objects remain", "The soaps remain"),
    ("from its current object to the other object", "from its current soap to the other soap"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def soap_outline(e) -> tuple[list[list[float]], list[float]]:
    """(canvas polygon, canvas centroid) of an object entity; circles get a 96-gon."""
    import math

    s = e.state(0)
    if e.geom.type == "circle":
        r = e.geom.params["r"]
        poly = [
            [
                s["x"] + r * math.cos(2 * math.pi * k / 96),
                s["y"] + r * math.sin(2 * math.pi * k / 96),
            ]
            for k in range(96)
        ]
        return poly, [s["x"], s["y"]]
    poly = [[s["x"] + x, s["y"] + y] for x, y in e.geom.params["points"]]
    n = len(poly)
    a = cx = cy = 0.0
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return poly, [cx / (3 * a), cy / (3 * a)]


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record (no attention boxes: built separately)."""
    objects = []
    for e in rec.entities:
        if e.kind == "attention_box_side":
            continue
        poly, centre = soap_outline(e)
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        objects.append(
            {
                "id": e.id,
                "shape": e.attrs["shape"],
                "polygon": poly,
                "center": centre,
                "bbox": [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
                "rgb": list(e.color),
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
        "attention_boxes": [],
        "view_transform": "Standard",
    }


def bar_geometry(side: str, cx: float, h: float) -> tuple[float, float, float, float]:
    """World centre (x, y) and size (sx, sy) of one box side for canvas centre/half."""
    t = BOX_STROKE_PX * S
    wx, wy = xy(cx, ROW_Y)
    hw = h * S
    if side == "top":
        return wx, wy + hw - t / 2, 2 * hw, t
    if side == "bottom":
        return wx, wy - hw + t / 2, 2 * hw, t
    if side == "left":
        return wx - hw + t / 2, wy, t, 2 * hw
    return wx + hw - t / 2, wy, t, 2 * hw


def box_bars(track: list[tuple[float, float]]) -> dict[str, bpy.types.Object]:
    """Four green bars forming the attention box, keyed per frame to ``(centre_x, half)``."""
    material = b.mat("Green attention box", BOX_RGB, 0.6, emission=0.4)
    bars = {}
    for side in SIDES:
        bar = b.box(
            f"Attention box {side} bar", (0, 0, BOX_Z), (1, 1, BOX_THICK), material, bevel=0
        )
        for f, (cx, h) in enumerate(track, 1):
            x, y, sx, sy = bar_geometry(side, cx, h)
            bar.location = (x, y, BOX_Z)
            bar.scale = (sx, sy, 1.0)
            bar.keyframe_insert("location", frame=f)
            bar.keyframe_insert("scale", frame=f)
        for fc in bar.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
        bars[side] = bar
    return bars


def _ordered(prefix: str) -> list[bpy.types.Object]:
    obs = [o for o in bpy.data.objects if o.name == prefix or o.name.startswith(prefix + ".")]
    return sorted(obs, key=lambda o: (len(o.name), o.name))


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = eval_input(rec)
    cam, audit = review.build(P, review.card(CARD))
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    rng = ctx.rng("g39")
    for ob in bpy.context.scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    track = [tuple(v) for v in rec.scene["box"]]
    bars = box_bars(track)
    discs = iter(_ordered("Circular hand-poured soap"))
    prisms = iter(_ordered("Soap exact source silhouette"))
    stamps = _ordered("Embossed soap stamp")
    if len(stamps) != len(P["objects"]):
        raise RuntimeError(f"builder made {len(stamps)} soaps for {len(P['objects'])} objects")
    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors = {}
    for o, stamp in zip(P["objects"], stamps):
        body = next(discs) if o["shape"] in ("circle", "disc") else next(prisms)
        entity_objects[o["id"]] = [body, stamp]
        identity_objects[o["id"]] = [body]
        wx, wy = xy(*o["center"])
        anchors[o["id"]] = lambda f, p=(wx, wy, SOAP_TOP): p
    for side in SIDES:
        eid = f"box_{side}"
        entity_objects[eid] = [bars[side]]

        def anchor(f: int, side: str = side) -> tuple[float, float, float]:
            x, y, _, _ = bar_geometry(side, *track[f])
            return (x, y, BOX_Z)

        anchors[eid] = anchor
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=lambda f: f"{track[f][0]:.3f},{track[f][1]:.3f}",
        audit={
            "card": CARD,
            "identity_entities": [o["id"] for o in P["objects"]],
            "identity_record_sep": True,  # random palettes: see verify.check_identity
            # bulk1 pilot: the relabel control picked a near-duplicate pair the check cannot
            # resolve (blind control); relabel the pair farthest apart instead (G-51 opt-in).
            "identity_control_farthest": True,
            "camera_plane": audit.get("camera_plane"),
            "box_track": track,
        },
    )
