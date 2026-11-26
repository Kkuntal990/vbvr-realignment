"""Run an eval review-scene builder (``review_closeups.render``) on a synthesised input.

About forty In-Domain eval designs are ``review_scene`` builders called by
``review_closeups.render``: ``builder(P, m, api) -> (bounds, audit, hdri, power)`` followed
by camera selection, studio lighting and per-scene lighting flags. This module repeats that
scene setup exactly and stops before rendering, so a training design only synthesises
``P`` (the builder's input) from its task record.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import render_any as ra
import render_designs as b
import stage as st
from review_closeups import close_camera
from review_geometry import inspection_camera

LINEAR_LOCATION = {
    "real_hoops", "cloth_mask", "bakeware_sort", "deep_pastry_cutters",
    "billiard_ball_groups", "leather_cutting_die_analogy",
}  # fmt: skip
CAKE_PLANE = {"physical_analogy", "soap_regions", "paint_mixing"}


def card(design: str) -> dict:
    """An eval design card from the vendored ``cards.json``."""
    path = Path(__file__).parents[1] / "vendor_eval_r2" / "cards.json"
    return json.loads(path.read_text())["cards"][design]


def builders() -> dict:
    """``review_scene`` name -> builder, as ``review_closeups.render`` assembles it."""
    import review_closeups as rc

    names = [
        "review_dynamics", "review_geometry", "review_objects", "review_settings",
        "review_new_scenes", "review_motion", "review_continued", "review_final",
        "review_latest", "review_kitchen", "review_rope", "review_cookie_photos",
        "review_baking_outlines", "review_painting_studio", "review_billiards",
        "review_optics_lab", "review_die_studio", "review_pattern_projection",
        "review_backyard_irrigation", "review_street_signals", "review_sequence_bakery",
        "review_climbing_sequence", "review_kitchen_matrix",
    ]  # fmt: skip
    out = {"route_closeup": rc.route_scene, "brick_alignment": rc.brick_scene}
    for n in names:
        out.update(__import__(n).BUILDERS)
    return out


def build(P: dict, c: dict) -> tuple[bpy.types.Object, dict]:
    """Construct the scene; returns (camera, audit) exactly as the eval set it up."""
    scene = bpy.context.scene
    m = st.mats()
    m["yellow"] = b.mat("Review safety yellow", (232, 184, 32), 0.5)
    if c.get("view_transform"):
        P = dict(P, view_transform=c["view_transform"])
    bounds, audit, hdri, power = builders()[c["review_scene"]](P, m, ra)
    if c["review_scene"] in CAKE_PLANE:
        audit["camera_plane"] = "cake"
    if audit.get("perspective_elevation") is not None:
        cam = close_camera(bounds, audit["perspective_elevation"], c["fill"])
    elif audit.get("camera_spec"):
        spec = audit["camera_spec"]
        cam = b.camera(spec["location"], spec["target"], 50)
        cam.data.type = spec.get("projection", "ORTHO")
        if cam.data.type == "ORTHO":
            cam.data.ortho_scale = spec["ortho_scale"]
        cam.data.lens = spec.get("lens", 50)
    elif audit.get("camera_plane"):
        cam = inspection_camera(bounds, audit["camera_plane"], c["fill"])
    else:
        cam = close_camera(bounds, c["elevation"], c["fill"])
    b.studio(hdri, power)
    b.area("Close-up softbox", (0, -3, 10), 1500, 8, (0, 0, 0), (1, 0.97, 0.92))
    if audit.get("stage_lighting"):
        for ob in scene.objects:
            if ob.type == "LIGHT" and ob.data.type != "SPOT":
                ob.data.energy *= 0.12
        for node in scene.world.node_tree.nodes:
            if node.type == "BACKGROUND":
                node.inputs["Strength"].default_value = 0.14
    if audit.get("lighting_scale"):
        for light in scene.objects:
            if light.type == "LIGHT":
                light.data.energy *= audit["lighting_scale"]
    if audit.get("outdoor_landscape"):
        for light in list(scene.objects):
            if light.type == "LIGHT":
                bpy.data.objects.remove(light, do_unlink=True)
        sun_data = bpy.data.lights.new("Afternoon sunlight", "SUN")
        sun_data.energy, sun_data.angle = 2.0, math.radians(12)
        sun = bpy.data.objects.new("Afternoon sunlight", sun_data)
        scene.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(28), math.radians(-20), math.radians(-35))
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                linear = c["review_scene"] in LINEAR_LOCATION and fc.data_path == "location"
                for key in fc.keyframe_points:
                    key.interpolation = "LINEAR" if linear else "CONSTANT"
    if P.get("view_transform"):
        scene.view_settings.view_transform = P["view_transform"]
        scene.view_settings.look = "None"
    bpy.context.view_layer.update()
    audit["hdri"] = hdri
    return cam, audit
