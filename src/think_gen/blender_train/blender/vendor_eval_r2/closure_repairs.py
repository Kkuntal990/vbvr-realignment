"""Scene repairs used only by the versioned Blender closure bundle."""

from __future__ import annotations

import math

import bpy
import render_designs as b
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def descendants(root):
    return [root, *root.children_recursive]


def absorption_material(material, index, motion):
    """Convert the absorbed target into red group A at its source pickup frame."""
    event = next((e for e in motion["events"] if index in e["incoming_ids"]), None)
    if event is None:
        return
    bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    socket = bsdf.inputs["Base Color"]
    green = socket.default_value[:]
    for frame, color in [
        (1, green),
        (event["frame"], green),
        (event["frame"] + 1, b.rgba((190, 24, 24))),
    ]:
        socket.default_value = color
        socket.keyframe_insert("default_value", frame=frame)
    for fc in material.node_tree.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"


def baseline(P, m, api):
    objects = P["objects"]
    bottoms = [
        api.px(api.centre(o, P["frames"] - 1))[1] - o["bbox"][3] * api.S / 2 for o in objects
    ]
    ends = [api.px(api.centre(o, P["frames"] - 1))[0] for o in objects]
    line = b.tube(
        "Plain unsolved sorting baseline",
        [(min(ends) - 1, min(bottoms) - 0.12, 0.025), (max(ends) + 1, min(bottoms) - 0.12, 0.025)],
        0.025,
        m["black"],
    )
    return [line]


def fit_animation(cam, P, extras):
    """Fit complete moving silhouettes at every frame, including their depth."""
    roots = [o for o in bpy.context.scene.objects if o.name.startswith("Sorted biscuit ")]
    return fit_objects(cam, roots, P["frames"])


def fit_objects(cam, roots, frames):
    scene = bpy.context.scene
    points = []
    for f in range(1, frames + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        for root in roots:
            for ob in descendants(root):
                if ob.type in ("MESH", "CURVE", "FONT"):
                    points.extend(ob.matrix_world @ Vector(q) for q in ob.bound_box)
    assert points, "No geometry to frame"
    low = Vector([min(p[k] for p in points) for k in range(3)])
    high = Vector([max(p[k] for p in points) for k in range(3)])
    target = (low + high) / 2
    direction = cam.rotation_euler.to_quaternion() @ Vector((0, 0, 1))
    distance = max((cam.location - target).length, 10)
    for _ in range(50):
        cam.location = target + direction * distance
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        projected = [world_to_camera_view(scene, cam, p) for p in points]
        if all(0.055 <= p.x <= 0.945 and 0.055 <= p.y <= 0.945 and p.z > 0 for p in projected):
            break
        if cam.data.type == "ORTHO":
            cam.data.ortho_scale *= 1.1
        else:
            distance *= 1.1
    else:
        raise ValueError("Could not fit complete animation")
    scene.frame_set(1)
    return {
        "closure_full_animation_framing": {
            "margin": 0.055,
            "frames_checked": frames,
            "corners_checked": len(points),
        }
    }


def buttons(P, m, api):
    from review_geometry import fade_ring
    from review_objects import table, xy

    table(m, "Tailor worktable")
    linen = b.mat("Cream linen shirt", (232, 226, 199), 0.93)
    b.box("Linen shirt torso", (0, 0, 0.13), (3.5, 11, 0.11), linen, bevel=0.08)
    for x in [-2.18, 2.18]:
        b.box("Linen shirt sleeve", (x, 2.65, 0.11), (1.3, 3.1, 0.09), linen, bevel=0.07)
    for x in [-0.22, 0.22]:
        b.tube("Placket stitching", [(x, -5.3, 0.197), (x, 5.3, 0.197)], 0.008, m["paperwhite"])
    points = []
    for o in P["objects"]:
        x, y = xy(o["center"])
        r = o["bbox"][2] * 12 / 1024 / 2
        b.cyl("Horn button", (x, y, 0.24), r, 0.06, m["black"])
        b.torus("Button lip", (x, y, 0.274), r * 0.86, 0.013, m["steel"])
        for dx in [-r * 0.22, r * 0.22]:
            for dy in [-r * 0.22, r * 0.22]:
                b.cyl(
                    "Button sewing hole", (x + dx, y + dy, 0.28), r * 0.085, 0.008, m["paperwhite"]
                )
        points.append([x, y, 0.28])
    target = min(
        range(len(P["objects"])), key=lambda i: math.dist(P["objects"][i]["center"], [512, 512])
    )
    marker = P["markers"][0]
    assert math.dist(marker["center"], P["objects"][target]["center"]) < 4
    x, y, z = points[target]
    fade_ring(
        "Central button inspection",
        (x, y, 0.31),
        max(marker["size"]) * 12 / 1024 / 2,
        marker["path"],
        api,
    )
    audit = dict(
        camera_spec=dict(location=[x, y - 7, 26], target=[x, y, z], projection="PERSP", lens=50),
        frame_cache="all",
        central_button=target,
        button_centers=points,
        closure_center_target=[x, y, z],
        natural_prompt="Circle the button at the center of the image in red.",
    )
    return ((-6, -6, 6, 6, 0.5), audit, "art_studio_2k.hdr", 0.65)


def wrap_builder(builder, P):
    def repaired(data, m, api):
        family = data["family"]
        output = builder(data, m, api)
        bounds, audit, hdri, power = output
        if family == "G-3":
            removed = []
            for ob in list(bpy.data.objects):
                if ob.name.startswith("Chalk destination for "):
                    removed.append(ob.name)
                    bpy.data.objects.remove(ob, do_unlink=True)
            assert len(removed) == 6
            audit["closure_removed_answer_guides"] = removed
        if family == "O-29":
            audit["closure_absorption_events"] = audit["motion"]["events"]
            audit["closure_color_validation"] = verify_absorption(audit["motion"])
            audit["fidelity_note"] = (
                "Target balls change to red at contact, become members of A, and subsequently move "
                "with A. Counts and pickup times follow the source; trajectories retain rigid "
                "non-interpenetrating spheres."
            )
        if family == "O-30":
            incoming = [x for x in audit["cartons"] if x["incoming"]]
            starts = [
                next(i for i, p in enumerate(o["path"]) if math.dist(p, o["path"][0]) > 0.01)
                for o in incoming
            ]
            ordered = sorted(zip(starts, [o["destination_x"] for o in incoming]))
            assert [x[1] for x in ordered] == sorted(x[1] for x in ordered)
            audit["closure_left_to_right_insertions"] = ordered
        if family == "O-23":
            root = bpy.data.objects.get("Rigid cellphone 1")
            bpy.context.scene.frame_set(1)
            old = bpy.data.objects.get("Start label")
            if old:
                bpy.data.objects.remove(old, do_unlink=True)
            p = root.location.copy()
            height = audit["collision_dimensions"][2]
            q = (p.x, p.y, height + 0.65)
            b.box(
                "START cue placard",
                (q[0], q[1], q[2] - 0.025),
                (1.6, 0.55, 0.04),
                m["paperwhite"],
                bevel=0.015,
            )
            b.text("Visible START label", "START", q, 0.30, m["black"])
            b.tube(
                "START cue leader",
                [(q[0], q[1], q[2] - 0.05), (p.x, p.y, height + 0.1)],
                0.012,
                m["black"],
            )
            audit["closure_start_label"] = list(q)
        if family == "O-24":
            target = audit["fallen_final"][-1]
            root = bpy.data.objects.get("Ordinary domino " + str(target))
            scene = bpy.context.scene
            scene.frame_set(data["frames"])
            bpy.context.view_layer.update()
            pts = [
                ob.matrix_world @ Vector(c)
                for ob in descendants(root)
                if ob.type == "MESH"
                for c in ob.bound_box
            ]
            cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
            cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
            rx = (max(p.x for p in pts) - min(p.x for p in pts)) / 2 + 0.15
            ry = (max(p.y for p in pts) - min(p.y for p in pts)) / 2 + 0.15
            ring = b.tube(
                "Last fallen domino green highlight",
                [
                    (
                        cx + rx * math.cos(t * math.tau / 96),
                        cy + ry * math.sin(t * math.tau / 96),
                        0.04,
                    )
                    for t in range(97)
                ],
                0.035,
                m["green"],
            )
            for f in range(1, data["frames"] + 1):
                api.set_visible(ring, f >= data["closure_highlight"]["start_frame_index"] + 1, f)
            audit["closure_endpoint_highlight"] = {
                "domino": target,
                "first_frame": data["closure_highlight"]["start_frame_index"] + 1,
            }
            scene.frame_set(1)
        if family == "O-25":
            guide = bpy.data.objects["Assembly destination guide"]
            end = data["modules"]["trajectory"]["poses"][-1]["position_grid"]
            guide.location.z = end[2] * 0.53 * 1.2 + 0.12
            guide.data.bevel_depth = 0.035
            audit["closure_destination_guide_height"] = guide.location.z + 0.013
        audit["closure_revision"] = "20261026-r1"
        return bounds, audit, hdri, power

    return repaired


def finish_camera(cam, P, audit):
    family = P["family"]
    if family == "O-25":
        roots = [o for o in bpy.context.scene.objects if o.name.startswith("Separate LEGO brick ")]
        audit.update(fit_objects(cam, roots, P["frames"]))
    if family == "G-217":
        bpy.context.view_layer.update()
        q = world_to_camera_view(bpy.context.scene, cam, Vector(audit["closure_center_target"]))
        assert abs(q.x - 0.5) < 1e-5 and abs(q.y - 0.5) < 1e-5, list(q)
        audit["closure_projected_center"] = list(q)


def verify_absorption(motion):
    scene = bpy.context.scene
    events = {i: e["frame"] for e in motion["events"] for i in e["incoming_ids"]}
    for e in motion["events"]:
        assert motion["counts"][max(0, e["frame"] - 1)] >= e["source_count"]
    materials = []
    for item in motion["balls"]:
        root = bpy.data.objects["Billiard ball " + item["id"]]
        ball = next(o for o in root.children if o.name.startswith("Rigid resin billiard ball"))
        materials.append(ball.active_material)
    assert len({m.name for m in materials}) == len(materials), "Shared animated ball material"
    for f in range(len(motion["counts"])):
        scene.frame_set(f + 1)
        for i, material in enumerate(materials):
            node = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            actual = node.inputs["Base Color"].default_value
            red = motion["balls"][i]["group"] == 0 or f >= events[i]
            expected = b.rgba((190, 24, 24) if red else (26, 130, 54))
            assert max(abs(a - c) for a, c in zip(actual, expected)) < 1e-5, (f, i, list(actual))
    scene.frame_set(1)
    return dict(
        frames_checked=len(motion["counts"]),
        independent_ball_materials=len(materials),
        target_group_colors_change_only_at_contact=True,
    )
