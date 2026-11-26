"""G-194 training design: the eval "Embroidery hoop alignment jig" (card ``G-194-S1``,
``real_hoops``).

Transferred unchanged: the eval builder ``review_geometry.hoops_scene`` (maple sewing table
with a linen mat, two open bentwood embroidery hoops with a painted outer band, aluminium
clamp tabs and a brass tension screw, sliding registration feet that keep each hoop in its
own plane, steel seam gauge; orthographic top-down camera at fill 0.88) run through
:mod:`.review`. ``P["objects"]`` is synthesised from the record: radius, colour and the
per-frame source path of each ring, outer ring first (as in the eval inputs). The builder
scales the world so the outer hoop is always 10 units across.

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Two-object assert**: holds by construction; every one of the 10,000 clips has exactly an
  outer and an inner ring.
* **Centred on the goal (eval flag ``render_issue``, sample 00000)**: the eval table and
  camera were fitted to the bounding box of both paths, so the hoops ended concentric up to
  79 px (at 1024) off the picture centre while the prompt says "exactly at the center of the
  image". The table, seam gauge and camera are refitted to the same box mirrored about
  the goal point, so the goal projects to the image centre on every clip.
* **Hoop bands widened**: the builder's 0.07-unit painted band and bentwood ring are
  1.7-2.0 px at 512^2 for the camera fits of all staged clips (ortho 18-21 units), too thin
  to carry the hoop colour, which the prompt asks to keep. Both bands are rebuilt
  ``BAND_PX`` = 4.5 px wide at the render size (0.16-0.19 units, the source's 8 px stroke at
  1024 is 4 px at 512), keeping the outer edge at the recorded radius, the builder's
  materials, heights and parent. Clamp, screw and feet are unchanged.
* **Colour fidelity.** Under the eval's AgX view and glossy paint (roughness 0.48, default
  specular) under an overhead softbox, the top-down hoops mirrored the light: black
  rendered (89, 88, 87), pale yellow (255, 250, 200) as the bentwood's cream, and lavender
  vs pale yellow only 21 RGB apart (g194-probe2; the identity relabel control was blind on
  2 clips). As in G-5 / G-131 / O-12: matte paint (``PAINT_ROUGHNESS``,
  ``PAINT_SPECULAR``), Standard view at ``EXPOSURE_EV``, softbox centred over the table.
* **Linen mat removed**: coplanar with the table top (z-fighting; the counter flipped
  between linen and maple between frames in g194-probe2). The release frames show maple.
"""

from __future__ import annotations

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-194"
VERSION = "g194-v2"
CARD = "G-194-S1"
BAND = 0.07  # builder: painted outer band width (world)
BAND_PX = 4.5  # painted band width at the render size (source stroke: 8 px at 1024)
PAINT_ROUGHNESS = 0.8  # eval: 0.48
PAINT_SPECULAR = 0.05  # Principled "Specular IOR Level" (eval 0.5; G-5 0.1, G-131 0.0)
EXPOSURE_EV = -1.0  # under the Standard view (G-5 / G-131 precedent)
HOOP_Z = (0.08, 0.35)  # builder: z of hoop i is 0.08 + 0.27 i
HOOP_H = 0.15
PROMPT_RULES = [
    ("The scene shows two circles.",
     "The scene shows two embroidery hoops on a tailor's worktable."),
    ("Keep both circles unchanged", "Keep both hoops unchanged"),
    ("Move both circles until", "Move both hoops until"),
    ("(concentric circles)", "(concentric hoops)"),
]  # fmt: skip


def world_scale(rec: TaskRecord) -> float:
    """Builder world units per canvas px: the outer hoop is 10 units across."""
    return 10.0 / max(2 * e.attrs["radius"] for e in rec.entities)


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    objects = []
    for e in rec.entities:
        path = [[s["x"], s["y"]] for s in e.track]
        objects.append(
            {"rgb": list(e.color), "center": path[0], "radius": e.attrs["radius"], "path": path}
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
        "objects": objects,
    }


def centred_bounds(rec: TaskRecord) -> tuple[float, float, float, float]:
    """The builder's hoop extents (path +- radius + 0.35) mirrored about the goal (0, 0)."""
    k = world_scale(rec)
    hx = hy = 0.0
    for e in rec.entities:
        r = e.attrs["radius"] * k + 0.35
        for s in e.track:
            hx = max(hx, abs((s["x"] - 512) * k) + r)
            hy = max(hy, abs((512 - s["y"]) * k) + r)
    return (-hx, -hy, hx, hy)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import kits as K
    from review_geometry import inspection_camera

    c = review.card(CARD)
    cam, audit = review.build(eval_input(rec), c)
    # Refit table, mat, gauge and camera about the goal point (see module docstring).
    x0, y0, x1, y1 = centred_bounds(rec)
    for name, pad, z in (("Maple sewing table", 1.5, -0.20),):
        ob = bpy.data.objects[name]
        ob.location = (0.0, 0.0, z)
        ob.scale = (1.0, 1.0, 1.0)
        xs = [v.co.x for v in ob.data.vertices]  # render_designs.box applies its scale
        ys = [v.co.y for v in ob.data.vertices]
        ob.scale = ((x1 - x0 + pad) / (max(xs) - min(xs)), (y1 - y0 + pad) / (max(ys) - min(ys)), 1)
    gauge = bpy.data.objects["Seam gauge"]
    gauge.location = (x1 - 0.9, y0 - 0.12, 0.045)
    bpy.data.objects.remove(cam, do_unlink=True)
    bounds = (x0, y0 - 0.35, x1, y1 + 0.35, 0.6)  # eval: + 0.25 at the top (off-centre)
    cam = inspection_camera(bounds, "top", c["fill"])
    bpy.context.scene.camera = cam
    k = world_scale(rec)
    # Widen both hoop bands to BAND_PX at the render size (see module docstring).
    band = max(BAND, BAND_PX * cam.data.ortho_scale / ctx.size)
    scene = bpy.context.scene
    scene.frame_set(1)
    roots, identity, anchors = {}, {}, {}
    for i, e in enumerate(rec.entities):
        root = bpy.data.objects[f"Embroidery hoop {i}"]
        r = e.attrs["radius"] * k
        z = HOOP_Z[i]
        mats = {}
        for child in list(root.children):
            for part in ("Colored outer hoop", "Bentwood inner hoop"):
                if child.name.startswith(part):
                    mats[part] = child.active_material
                    bpy.data.objects.remove(child, do_unlink=True)
                    break
        if len(mats) != 2:
            raise RuntimeError(f"hoop {i}: builder parts {sorted(mats)}")
        K.annulus("Bentwood inner hoop", r - 2 * band, r - band, z, z + 0.14,
                  mats["Bentwood inner hoop"], root, n=128)  # fmt: skip
        painted = K.annulus("Colored outer hoop", r - band, r, z, z + HOOP_H,
                            mats["Colored outer hoop"], root, n=128)  # fmt: skip
        roots[e.id] = [root]
        identity[e.id] = [painted]
        bsdf = painted.active_material.node_tree.nodes["Principled BSDF"].inputs
        bsdf["Roughness"].default_value = PAINT_ROUGHNESS
        bsdf["Specular IOR Level"].default_value = PAINT_SPECULAR

        def anchor(f: int, e=e, r=r, i=i) -> tuple[float, float, float]:
            # A point on the painted band, at 9 o'clock (clear of the clamp at 12).
            s = e.track[f]
            return ((s["x"] - 512) * k - (r - band / 2), (512 - s["y"]) * k, HOOP_Z[i] + HOOP_H)

        anchors[e.id] = anchor
    # The linen mat's top face is coplanar with the table top (both z = 0 in the builder):
    # the two surfaces z-fight, so the counter flipped between linen and maple from frame to
    # frame (g194-probe2). The r2 release frames show the maple top; the mat is removed.
    bpy.data.objects.remove(bpy.data.objects["Linen mat"], do_unlink=True)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:
        box.location = (0.0, 0.0, 14.0)
        box.rotation_euler = (0.0, 0.0, 0.0)
        box.data.size = 18.0
    bpy.context.view_layer.update()
    tracks = [e.track for e in rec.entities]
    return Built(
        camera=cam,
        entity_objects=roots,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in rec.entities],
            "units_per_px": k,
            "band": round(band, 4),
            "paint": [PAINT_ROUGHNESS, PAINT_SPECULAR],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "linen_mat_removed": True,
            "centred_bounds": [x0, y0, x1, y1],
            "supports": [h.get("support_count") for h in audit.get("hoops", [])],
            "hdri": audit.get("hdri"),
        },
        state_key=lambda f: repr([(t[f]["x"], t[f]["y"]) for t in tracks]),
    )
