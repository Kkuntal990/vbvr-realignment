"""O-62 (ball under gravity): a ball falling past a graduated survey mast, staged 1:1 with
the abstract frame.

Owner feedback: vertical ball drop, clear drop height, no horizontal drift. Review flags
on the round-3 clips (meta/O-62.jsonl `render_flags`): the post was graduated from the
ball path's own min..max (read 5 m at the ground), there was no gravity indicator, and
the floor sat 5.7-16.9 m (abstract metres) above the abstract ground line, so the ball
sank into it 6-10 frames early and 00001 (which ends in the air at ~7 m) landed.

Measured on the abstract clips (all five identical): ground line at y = 750.5 of 800,
25 px per metre (ticks at 375.5 / 500.5 / 625.5 = 15 / 10 / 5 m), horizontal drift of the
ball 0.1-0.2 px. The recovered `path` is in the centred 1024 canvas (isotropic x1.28), so
there the ground is at y = 960.64 and 1 m = 32 px.

Staging: world metres ARE abstract metres (1 m = 32 canvas px, ground line -> z = 0).
The ball, the mast and its graduation stand in the plane y = 0; a LEVEL camera at eye
height, shifted (not tilted) so the plane maps onto the square frame exactly as the centred
canvas does. A level camera maps a fronto-parallel plane linearly, so the natural ball's
pixel track equals the abstract track x1.28 with zero perspective drift, and the mast's
numerals sit at the same image heights as the abstract's tick labels. Below z = 0 the
ball is hidden by the ground in front of it, as the abstract ball leaves over its ground
band; its visibility still follows the recorded alpha.
"""

from __future__ import annotations

import math
import re

import bpy
import render_designs as b
import stage as st

PX_PER_M = 32.0  # canvas px per metre: 25 abstract px/m x 1.28
GROUND_Y = (750.5 - 400.0) * 1.28 + 512.0  # abstract ground line in canvas px
CANVAS = 1024.0
EYE_HEIGHT = 1.7
LENS_MM = 40.0
SENSOR_MM = 36.0
MAST_X = -3.2
MAST_TOP = 30.6


def world(q) -> tuple[float, float, float]:
    """Centred-canvas point (x, y-down) -> world metres on the plane y = 0."""
    return ((q[0] - CANVAS / 2) / PX_PER_M, 0.0, (GROUND_Y - q[1]) / PX_PER_M)


def gravity(P: dict) -> float:
    """g from the source prompt (the value the abstract prints), physics record as fallback."""
    hit = re.search(r"gravitational acceleration\s+([\d.]+)", P.get("source_prompt") or "")
    if hit:
        return float(hit.group(1))
    return float((P.get("physics") or {}).get("numbers", [0, 0, 9.8])[2])


def _present(o: dict, f: int) -> bool:
    al = o.get("alpha")
    if al is not None:
        return float(al[min(f, len(al) - 1)]) > 0.08
    death = o.get("death")
    return death is None or f <= death


def _arrow(name: str, x: float, y: float, z_top: float, length: float, mat) -> list:
    """A painted downward arrow: shaft plus a triangular head, facing the camera (-y)."""
    shaft_w, head_w, head_h = 0.22, 0.75, 0.62
    shaft = b.box(
        f"{name} shaft",
        (x, y, z_top - (length - head_h) / 2),
        (shaft_w, 0.03, length - head_h),
        mat,
        bevel=0,
    )
    zb = z_top - length
    head = b.mesh(
        f"{name} head",
        [
            (x - head_w / 2, y, zb + head_h),
            (x + head_w / 2, y, zb + head_h),
            (x, y, zb),
            (x - head_w / 2, y + 0.03, zb + head_h),
            (x + head_w / 2, y + 0.03, zb + head_h),
            (x, y + 0.03, zb),
        ],
        [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)],
        mat,
    )
    return [shaft, head]


def bind(P: dict, card: dict, m: dict) -> list:
    """Ball, graduated mast and gravity board, all in abstract metres."""
    built = []
    objs = P.get("objects") or []
    if not objs:
        return built
    frames = P["frames"]
    # --- the ball: recovered centre per frame, recovered colour, recovered size
    for i, o in enumerate(objs):
        sizes = o.get("sizes") or [o.get("bbox", [0, 0, 60, 60])[2:]]
        d_px = sorted(max(s) for s in sizes[: max(1, frames // 3)])[
            len(sizes[: max(1, frames // 3)]) // 2
        ]
        r = d_px / 2 / PX_PER_M
        ball = b.sphere(
            f"Falling ball {i}",
            (0, 0, 0),
            r,
            st.tint("Rubber ball", o.get("rgb", [217, 59, 58]), 0.38),
        )
        for f in range(frames):
            q = o["path"][min(f, len(o["path"]) - 1)]
            ball.location = world(q)
            ball.keyframe_insert("location", frame=f + 1)
            on = _present(o, f)
            ball.hide_render = ball.hide_viewport = not on
            ball.keyframe_insert("hide_render", frame=f + 1)
            ball.keyframe_insert("hide_viewport", frame=f + 1)
        built.append(ball)
    # --- a guyed survey mast graduated in metres from the ground line
    white = b.mat("Mast white paint", (236, 236, 232), 0.5)
    black = b.mat("Mast black paint", (24, 24, 26), 0.55)
    plate = b.mat("Mast plate enamel", (246, 246, 242), 0.35)
    steel = m.get("steel") or b.mat("Satin steel", (150, 156, 158), 0.35, 0.8)
    concrete = b.mat("Mast footing", (168, 166, 160), 0.85, noise=0.4)
    built.append(b.box("Mast footing", (MAST_X, 0.0, 0.08), (1.2, 1.2, 0.16), concrete, bevel=0.02))
    built.append(
        b.box("Survey mast", (MAST_X, 0.0, MAST_TOP / 2), (0.30, 0.30, MAST_TOP), white, bevel=0.02)
    )
    for k in range(0, int(MAST_TOP) + 1):
        major = k % 5 == 0
        # Ticks stick out on the ball's side of the mast, so a reader lines the ball up
        # with them directly; the 5 m ticks also wrap the mast as a black band.
        built.append(
            b.box(
                "Mast tick",
                (MAST_X + 0.15 + (0.45 if major else 0.25) / 2, -0.02, k),
                (0.45 if major else 0.25, 0.06, 0.07 if major else 0.045),
                black,
                bevel=0,
            )
        )
        if major:
            built.append(b.box("Mast band", (MAST_X, 0.0, k), (0.32, 0.32, 0.10), black, bevel=0))
        if major and 0 < k < MAST_TOP - 1:
            px_ = MAST_X - 1.35
            built.append(
                b.box("Height plate", (px_, 0.02, k), (2.1, 0.05, 1.15), plate, bevel=0.03)
            )
            built.append(
                b.box(
                    "Height plate bracket",
                    ((px_ + MAST_X) / 2, 0.03, k),
                    (abs(MAST_X - px_) - 1.0, 0.04, 0.10),
                    steel,
                    bevel=0,
                )
            )
            built.append(
                b.text(f"Height numeral {k}", f"{k} m", (px_, -0.02, k), 0.82, black, plane="XZ")
            )
    for ax, ay in ((-11.0, -3.5), (-9.5, 6.5), (-4.5, 9.5)):
        built.append(b.tube("Mast guy wire", [(MAST_X, 0.0, 21.0), (ax, ay, 0.02)], 0.018, steel))
        built.append(b.box("Guy anchor", (ax, ay, 0.05), (0.35, 0.35, 0.1), concrete, bevel=0.01))
    # --- the gravity board: the abstract prints "g=<value>" under a downward arrow
    g = gravity(P)
    board = b.mat("Site board face", (244, 244, 238), 0.4)
    frame_m = b.mat("Site board frame", (60, 64, 70), 0.5, 0.3)
    blue = b.mat("Gravity arrow blue", (52, 60, 196), 0.45)
    bx, bz, bw, bh = 9.6, 2.9, 6.2, 2.6
    built.append(b.box("Site board", (bx, 0.0, bz), (bw, 0.08, bh), board, bevel=0.03))
    built.append(
        b.box("Site board rim", (bx, 0.05, bz), (bw + 0.2, 0.06, bh + 0.2), frame_m, bevel=0.02)
    )
    for lx in (bx - bw / 2 + 0.4, bx + bw / 2 - 0.4):
        built.append(
            b.box(
                "Site board leg",
                (lx, 0.08, (bz - bh / 2) / 2),
                (0.14, 0.14, bz - bh / 2),
                frame_m,
                bevel=0.01,
            )
        )
    built += _arrow("Gravity arrow", bx - bw / 2 + 0.85, -0.06, bz + bh / 2 - 0.3, bh - 0.6, blue)
    built.append(
        b.text("Gravity value", f"g = {g:g} m/s²", (bx + 0.75, -0.07, bz), 0.86, blue, plane="XZ")
    )
    # --- the yard ends at 45 m; a far field and a tree line carry the ground to the horizon
    field = b.mat("Far field gravel", (122, 118, 106), 0.9, noise=0.3)
    built.append(b.box("Far field", (0.0, 700.0, -0.02), (1800.0, 1500.0, 0.02), field, bevel=0))
    rng = __import__("random").Random(62)
    leaf = b.mat("Far tree canopy", (58, 78, 50), 0.9, noise=0.6)
    for k in range(90):
        tx, ty = -400.0 + k * 9.0 + rng.uniform(-3, 3), 700.0 + rng.uniform(-40, 40)
        th = rng.uniform(8.0, 15.0)
        built.append(
            b.sphere(
                "Far tree",
                (tx, ty, th * 0.55),
                1.0,
                leaf,
                scale=(rng.uniform(5.0, 8.5), 5.0, th * 0.55),
            )
        )
    # --- a steel-rimmed catch pit under the ball. The abstract ball passes the ground
    # line and leaves over its ground band; here it drops into the pit at the same frame
    # instead of sinking through solid asphalt.
    pit_w, pit_d = 2.7, 3.2
    cutter = b.box(
        "Pit cutter", (0.0, 0.0, -pit_d / 2 + 0.05), (pit_w, pit_w, pit_d + 0.1), None, bevel=0
    )
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    for name in ("Yard ground", "Far field"):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            mod = ob.modifiers.new("Catch pit", "BOOLEAN")
            mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
    h = pit_w / 2
    liner = b.mat("Pit liner concrete", (70, 70, 68), 0.9, noise=0.3)
    built.append(
        b.mesh(
            "Catch pit liner",
            [
                (-h, -h, 0),
                (h, -h, 0),
                (h, h, 0),
                (-h, h, 0),
                (-h, -h, -pit_d),
                (h, -h, -pit_d),
                (h, h, -pit_d),
                (-h, h, -pit_d),
            ],
            [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)],
            liner,
        )
    )
    for cx_, cy_, sx, sy in (
        (0, -h - 0.06, pit_w + 0.24, 0.12),
        (0, h + 0.06, pit_w + 0.24, 0.12),
        (-h - 0.06, 0, 0.12, pit_w),
        (h + 0.06, 0, 0.12, pit_w),
    ):
        built.append(b.box("Catch pit rim", (cx_, cy_, 0.02), (sx, sy, 0.04), steel, bevel=0.005))
    # Survey stake flags are pink in the shared survey set; a pink blob near the ball's
    # landing band competes with the red ball for any colour-keyed tracker. Survey tape
    # yellow keeps the dressing without the confusion.
    yellow = b.mat("Survey flag yellow", (236, 196, 36), 0.7)
    for ob in bpy.data.objects:
        if ob.name.startswith("Stake flag") and ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(yellow)
    return built


def frame(cam) -> dict:
    """Level eye-height camera, shifted so the plane y = 0 fills the frame as the canvas.

    Visible width at depth D is D * sensor / lens; setting it to 1024 / 32 = 32 m puts
    one canvas pixel on one image pixel (at 1024). The shift moves the image centre to
    canvas y = 512 without tilting, which would add perspective drift to a vertical path.
    """
    span = CANVAS / PX_PER_M
    depth = span * LENS_MM / SENSOR_MM
    z_centre = (GROUND_Y - CANVAS / 2) / PX_PER_M
    cam.data.type = "PERSP"
    cam.data.lens = LENS_MM
    cam.data.sensor_width = SENSOR_MM
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.shift_x = 0.0
    cam.data.shift_y = (z_centre - EYE_HEIGHT) / span
    cam.data.clip_end = 1000.0
    cam.location = (0.0, -depth, EYE_HEIGHT)
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.update()
    return dict(
        plane="vertical",
        mapping="image == centred canvas (1 m = 32 px at 1024)",
        ground_canvas_y=round(GROUND_Y, 2),
        px_per_m=PX_PER_M,
        depth_m=round(depth, 3),
        eye_height_m=EYE_HEIGHT,
        shift_y=round(cam.data.shift_y, 4),
        mast_x_m=MAST_X,
    )


def finish_world(scene) -> dict:
    """Outdoor light for a 30 m scene, applied after `b.studio`.

    The studio's two area lights sit at (-3, -4, 8) and (4, 2, 6) — inside a table-top
    play area, but here within 4 m of the ball's path, where they blew the ball out to
    pink-white. They go; the survey environment's sun stays. The shared survey HDRI
    (construction_yard_2k) is absent from the render pods' asset root, which left a flat
    grey sky in round 3, so camera rays see a clear-sky gradient instead; lighting rays
    keep whatever world the studio built.
    """
    removed = []
    for ob in list(scene.objects):
        if ob.type == "LIGHT" and ob.name.split(".")[0] in ("Large window", "Soft fill"):
            removed.append(ob.name)
            bpy.data.objects.remove(ob, do_unlink=True)
    nt = scene.world.node_tree
    nodes, links = nt.nodes, nt.links
    out = next(n for n in nodes if n.type == "OUTPUT_WORLD")
    lit = out.inputs["Surface"].links[0].from_socket
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Generated"], sep.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    # Generated coords of the world are the view direction; z in [-1, 1] -> [0, 1].
    mapr = nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    mapr.inputs["From Max"].default_value = 1.0
    links.new(sep.outputs["Z"], mapr.inputs["Value"])
    links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.48, b.rgba((150, 156, 150))
    el[1].position, el[1].color = 0.75, b.rgba((96, 142, 206))
    mid = el.new(0.505)
    mid.color = b.rgba((214, 224, 232))
    sky = nodes.new("ShaderNodeBackground")
    sky.inputs["Strength"].default_value = 1.0
    links.new(ramp.outputs["Color"], sky.inputs["Color"])
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(lit, mix.inputs[1])
    links.new(sky.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    return dict(removed_lights=removed, camera_sky="gradient")
