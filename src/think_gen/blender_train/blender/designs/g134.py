"""G-134 training design: the eval "Biscuit cutter production check" (card ``G-134-S1``).

The card is the G-131 scene (same environment, ``bakeware`` kit, camera, restaging and
ring); the construction and every deviation from the eval card are documented in
:mod:`.g131`. G-134 never draws a star and its pentagon / hexagon are the squashed
outlines of :data:`think_gen.blender_train.adapters.g131.OUTLINES`.

One deviation of its own (g134-v2):

* **One overhead softbox instead of the studio window and fill.** Bulk pilot ``bulk1``
  failed 10 of 200 clips on same-paint identity, always the back-left sequence tin
  (``seq_0``) against a same-paint tin elsewhere, its floor reading x1.35-1.45 darker
  (chromaticity 0.000-0.015, so a light, not a paint, difference). Identity is read on the
  tin floor, which sees the sky only through the tin's opening (walls 0.3 d high, a cone of
  ~55 deg). The studio "Soft fill" hangs 6 units up over the back right of the bench, so
  for a back-left tin it falls outside that cone and the wall shades the floor, and the
  "Large window" (front left) reaches back-right floors only at the cone's edge: a floor
  model of the two lights gives a 2.7x spread over the task area, back left darkest (the
  rendered spread was lower because the HDRI and bounce light fill in). Both are removed
  and one rectangular softbox (``SOFTBOX``) hangs over the task area pointing straight
  down (O-12 / G-5 / O-37 precedent). It runs from the front of the room to just short of
  the back wall, so every tin's cone sees nearly the same patch of it: the same floor model
  gives a 1.11x spread. Its energy matches the old median floor irradiance. It is not
  camera-visible (the camera looks down through it). G-131 passed its bulk pilot under the
  old lights and keeps them.

Everything else is the G-131 build unchanged (enamel, pendant keys off, Standard view at
-1.0 EV, near-black floor, ring clearance, identity on the tin floor).
"""

from __future__ import annotations

from think_gen.blender_train.blender.common import Built, DesignContext
from think_gen.blender_train.blender.designs.g131 import PROMPT_RULES, build_family
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-134"
VERSION = "g134-v2"
CARD = "G-134-S1"
# x -12..12 (the side wall is at -12.5), y -14..9 (the back wall's face is at 9.35), 8 units
# over the bench: in front of and above the pendant shades (y 7, z 6.35-7.25).
SOFTBOX = {"location": (0.0, -2.5, 8.0), "size": (24.0, 23.0), "energy": 2700.0}
SIDE_LIGHTS = ("Large window", "Soft fill")


def overhead_softbox() -> None:
    """Replace the studio window and fill with one softbox straight over the task area."""
    import bpy

    for ob in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        if ob.name.split(".")[0] in SIDE_LIGHTS:
            bpy.data.objects.remove(ob, do_unlink=True)
    data = bpy.data.lights.new("Overhead softbox", "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y = SOFTBOX["size"]
    data.energy = SOFTBOX["energy"]
    ob = bpy.data.objects.new("Overhead softbox", data)
    bpy.context.collection.objects.link(ob)
    ob.location = SOFTBOX["location"]
    ob.rotation_euler = (0.0, 0.0, 0.0)  # area lights emit along local -Z: straight down
    ob.visible_camera = False
    bpy.context.view_layer.update()


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one G-134 record (the v8 prompt is the G-131 template)."""
    built = build_family(rec, ctx, CARD, PROMPT_RULES)
    overhead_softbox()
    built.audit["softbox"] = SOFTBOX
    return built
