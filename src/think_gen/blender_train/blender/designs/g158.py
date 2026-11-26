"""G-158 training design: the eval "Plumbing end-fitting inspection" (card ``G-158-S1``).

Transferred unchanged: the eval builder ``render_pilot.scene_g158`` (plumber's inspection
bench in a concrete-floored workshop: pipe rack, labelled parts bins, wrench board, hose
reel, pipe wrench, copper offcuts, clipboard and marker pen; threaded collars with a real
through-bore for hollow points, solid hex end caps for solid points; a red paint-marker
ring that appears around each hollow fitting and grows to full size over 3 frames;
``storeroom`` HDRI; fixed 40 mm camera at (2.2, -15, 12) looking at (0, 1, 0.8), 38 deg),
with ``render_pilot.main``'s scene setup (36 mm sensor, studio lights, LINEAR location /
CONSTANT visibility keys). Only the input changes: ``P`` is synthesised from the task
record (fitting centre and footprint, hollow flag, and the ring annotation from the
record's reveal frame).

Generalised: the eval took each footprint from the recovered bounding box; the point
radius is not in the parameters, so the record's nominal radius (59 px, the middle of the
measured 51-68 px) is used for every clip. Point positions (128-896 px) and the minimum
spacing (170 px) keep every fitting and ring on the bench and apart.

Deviation from the eval card (plan D5): **solid caps had near-white tops** (eval flags on
bench clips 00002 and 00003: the bright steel "cap crown" read from above like the pale
opening of a hollow collar). The crown is cast in the cap's own iron here, so a solid cap
reads as a dark closed top and only a collar shows a pale centre (the bench seen through
its bore) -- the same filled / outlined contrast as the abstract points.

Two legibility deviations found by probe ``g158-probe1`` (8 clips, 512^2):

* the eval ring grows from 0.55 to full size over 3 frames, and at 0.55-0.70 it lies
  inside the fitting's footprint, i.e. hidden (0 mask px on the reveal frame in 7/7
  clips with rings); the ring now appears at full size on the record's reveal frame;
* the eval ring tube (0.04 world units) is ~2 px at 512^2 and broke up in the mask pass
  (anchor 7 px off the mask); the tube radius is ``RING_TUBE`` (0.065).
"""

from __future__ import annotations

import math

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-158"
VERSION = "g158-v2"
CARD = "G-158-S1"
RING_R = 0.62  # ring radius / fitting diameter (builder constant)
EVAL_RING_TUBE, RING_TUBE = 0.04, 0.065
PROMPT_RULES = [
    (
        "The image contains multiple points.",
        "A plumber's inspection bench holds multiple black pipe fittings.",
    ),
    (
        "every hollow point (outlined and not filled)",
        "every hollow fitting (an open collar, not capped shut)",
    ),
    ("circle each hollow point with a red ring", "circle each hollow fitting with a red ring"),
]


def eval_input(rec: TaskRecord) -> dict:
    """The builder's ``P`` for this record."""
    points = [e for e in rec.entities if e.kind in ("solid_point", "hollow_point")]
    objects = []
    for e in points:
        x, y = e.track[0]["x"], e.track[0]["y"]
        r = e.geom.params["r"]
        objects.append(
            {
                "center": [x, y],
                "bbox": [x - r, y - r, 2 * r, 2 * r],
                "hollow": bool(e.attrs["hollow"]),
            }
        )
    ann: list[list] = [[] for _ in range(rec.frames)]
    for e in rec.entities:
        if e.kind != "marker_ring":
            continue
        r = e.geom.params["r"]
        for f, s in enumerate(e.track):
            if s.get("visible", True):
                ann[f].append(
                    [
                        [
                            s["x"] + r * math.cos(math.tau * j / 12),
                            s["y"] + r * math.sin(math.tau * j / 12),
                        ]
                        for j in range(12)
                    ]
                )
    return {
        "family": rec.family,
        "frames": rec.frames,
        "fps": rec.fps,
        "objects": objects,
        "annotation": ann,
        "source_prompt": rec.prompt,
    }


def _full_size_thick_rings(b) -> None:
    """Rings appear at full size and with a ``RING_TUBE`` tube (see module docstring)."""
    for ob in [o for o in bpy.data.objects if o.name.startswith("Marker ring")]:
        act = ob.animation_data.action
        for fc in [fc for fc in act.fcurves if fc.data_path == "scale"]:
            act.fcurves.remove(fc)
        ob.scale = (1.0, 1.0, 1.0)
        ob.location.z = RING_TUBE  # rests on the bench instead of sinking into it
        major = max(v.co.length for v in ob.data.vertices) - EVAL_RING_TUBE
        tmp = b.torus("Ring tube tmp", (0, 0, 0), major, RING_TUBE, None)
        old = ob.data
        ob.data = tmp.data
        ob.data.materials.append(old.materials[0])
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.meshes.remove(old)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import render_designs as b
    import render_pilot as pilot

    P = eval_input(rec)
    pilot.HEIGHTS.clear()
    cam, hdri, power = pilot.scene_g158(P)
    cam.data.sensor_width = 36
    b.studio(hdri, power)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    _full_size_thick_rings(b)
    iron = bpy.data.materials["Cast iron"]
    for ob in bpy.data.objects:
        if ob.name.startswith("Cap crown"):
            ob.data.materials.clear()
            ob.data.materials.append(iron)
    bpy.context.view_layer.update()

    points = [e for e in rec.entities if e.kind in ("solid_point", "hollow_point")]
    roots = {e.id: bpy.data.objects[f"Fitting {i}"] for i, e in enumerate(points)}
    rings = [o for o in bpy.data.objects if o.name.startswith("Marker ring")]
    ring_ents = [e for e in rec.entities if e.kind == "marker_ring"]
    if len(rings) != len(ring_ents):
        raise RuntimeError(f"builder made {len(rings)} rings for {len(ring_ents)} hollow points")
    entity_objects = {eid: [r] for eid, r in roots.items()}
    anchors = {}
    s = pilot.S
    for e in points:
        x, y = pilot.px([e.track[0]["x"], e.track[0]["y"]])
        z = 0.5 * pilot.HEIGHTS.get(str(points.index(e)), 0.4)
        anchors[e.id] = (lambda p: lambda f: p)((x, y, z))
    for e in ring_ents:
        x, y = pilot.px([e.track[0]["x"], e.track[0]["y"]])
        ob = min(rings, key=lambda o: math.hypot(o.location.x - x, o.location.y - y))
        entity_objects[e.id] = [ob]
        d = 2 * rec.entity(e.attrs["target"]).geom.params["r"] * s
        # The ring point nearest the camera (it looks along +y): in front of the fitting.
        anchors[e.id] = (lambda p: lambda f: p)((x, y - RING_R * d, RING_TUBE))
    reveal = min(
        (f for e in ring_ents for f, st in enumerate(e.track) if st.get("visible", True)),
        default=rec.frames,
    )

    def state_key(f: int) -> str:
        return "plain" if f < reveal else "ringed"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "hdri": hdri,
            "identity_entities": [],
            "fitting_heights": dict(pilot.HEIGHTS),
            "reveal_frame": reveal,
        },
        state_key=state_key,
    )
