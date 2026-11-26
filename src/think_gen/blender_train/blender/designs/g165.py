"""G-165 training design (new, no bench samples): two robot vacuums meet on a test floor.

**Task.** Two discs (radius 60-100 source px, different colours) slide along parallel
horizontal lines toward each other, the upper one from the left, the lower one from the
right, and stop on frame 51 one directly above the other, touching at the canvas centre; a
red ring then grows round the tangent point (frames 72-85) and a red dot fills it (86 on).

**Three candidate concepts** (plan 6.3, step 2; Appendix B seed "wheels or hoops on a rack"):

1. *Bicycle wheels on a workshop wheel rack, seen from the side* (the seed). Rejected on
   physics: the two wheels end one directly above the other, rim to rim. A standing wheel is
   held up by a rail or shelf under its tread, and the upper wheel's rail would then run
   exactly through the contact point into the lower wheel; holding it by the hub instead
   needs a sliding hub carriage that no wheel rack has, and nothing makes a free wheel roll
   off from rest and stop on a mark. The only honest version is a purpose-built test rig.
2. *Hoops hanging from two horizontal rails* (the other seed). Rejected: the lower hoop's
   rail would pass through the tangent point (and so through the upper hoop), and hoops in
   their own plane are the In-Domain G-194 embroidery-hoop kit.
3. *Two round robot vacuums on a manufacturer's test floor* (chosen). Robot vacuums are
   discs seen from above, drive themselves (start from rest, accelerate, brake), keep a
   straight line, and stop when their bumpers touch - the source motion, stated by the
   prompt ("until they touch and stop"), is what bump sensors do. Supported by the floor,
   moved by their own drive wheels, stopped by the contact: no mechanism to fake. They come
   in sizes (the source radii 60-100 px map to 25-42 cm robots) and colours.

Chosen: 3. **Separation check** against the 50 Out-of-Domain cards
(``vendor_eval_r2/cards.json``): the near twin G-222 ("Rubber ball contact inspection":
rubber balls on a timber workshop bench, top-down) and O-62 (balls on survey ground), O-27
(air-hockey pucks on a table), O-22 (gantry) use no robot, no test arena and no floor
scene. (The In-Domain robot designs - G-13, G-15, G-16, G-45, O-47 - are service robots on
grids, not robot vacuums.)

**Scene.** A robot-vacuum test lab: an oak-laminate test floor fenced by low white arena
boards, two charging docks against the back board, a strip of carpet test sample and a door
threshold strip at the front (outside every robot's swept path), and beyond the arena a lab
desk with a monitor and a shelf of boxed robots. One softbox centred over the meeting point;
art-studio HDRI; Standard view at ``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (2.1 mm at 1 unit = 10 cm), canvas up = world +y
(away from the camera); the tangent point is the world origin. Each robot is the record's
disc: its bumper radius is exactly the source radius, its centre follows the record track
(eased slide, frames 10-51) and it faces its direction of travel (circle 0 drives +x, circle
1 drives -x), so the bumpers touch at the tangent point on frame 51 and nowhere earlier
(their centre distance is never below r0 + r1). The top cover carries the circle's colour.
Side brushes turn only while the robot drives.

**The mark.** The test rig's overhead camera carries a red laser marker on its axis (the
view we render from), so its ring is a true circle in the picture, centred on the tangent
point (the bumpers' meeting point at top-rim height) and laid on whatever surface each ray
hits (both top covers and the floor between). It follows the source schedule
(``adapters.g165.mark_outer``) scaled to ``MARK_R`` world units at full size (the source's
15.5 px ring would span under 24 px at 512^2, the verifier's floor), from frame 72, then the
centre dot from frame 86. The dot belongs to the ``mark_ring`` entity's objects (alone it
would be under the verifier's 24 px span), so ``mark_dot`` has no mask of its own.

The camera (``CAM_ELEV``, ``CAM_AZIM``, perspective) is fitted to both robots' full swept
paths and aimed ``CAM_AIM_DY`` behind them, so less bare floor and more of the lab shows
(g165-probe1 aimed at the band's centre).

Entities: ``circle_i`` -> robot i (all parts); ``mark_ring`` -> the laser ring (and dot).
Anchors (from the record, not the build): each robot's top centre at the record position;
the ring point to the right of the tangent point at that frame's radius.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/g165.py`` by path (the ``adapters`` package imports pyarrow, which Blender's
    Python does not have)."""
    name = "think_gen.blender_train.adapters.g165"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "g165.py"
    spec = importlib.util.spec_from_file_location("think_gen_blender_train_g165_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ad = _load_adapter()
FAMILY = "G-165"
VERSION = "g165-v2"
S = 0.021  # world units per source px
FLOOR_Z = 0.02  # top of the test floor
BODY_H = 0.82  # robot body height (8.2 cm)
LIDAR_R, LIDAR_H = 0.38, 0.26
BUMPER_SPAN = 200.0  # degrees of bumper round the front
BRUSH_SPIN = 38.0  # degrees per frame while driving
MARK_R = 1.10  # full laser ring outer radius at the meeting point (world)
MARK_W = 0.15  # laser line width (world)
DOT_R = 0.30
MARK_SEG = 96
LASER_RGB = (255, 26, 16)
LASER_EMISSION = 10.0
EXPOSURE_EV = -1.0
CAM_ELEV, CAM_AZIM, CAM_LENS = 52.0, 12.0, 50.0
CAM_AIM_DY = 2.0  # aim behind the robots' band: less bare floor in front, more lab behind
FRAME_MARGIN = 0.04
ARENA = (-12.6, 12.6, -7.4, 7.0)  # arena floor x0, x1, y0, y1 (world)
BOARD_H, BOARD_T = 1.3, 0.12
PROMPT_RULES = [
    (
        "The scene shows two circles that move only horizontally toward each other "
        "(left-to-right and right-to-left) until they touch and stop.",
        "The scene shows two round robot vacuums on a test floor that drive only straight "
        "across the floor toward each other (left-to-right and right-to-left) until they "
        "touch and stop.",
    ),
    (
        "First locate the single tangent point where the two circle boundaries meet, then "
        "draw a red circle around that tangent point.",
        "First locate the single point where the two round bumpers meet, then draw a red "
        "laser circle around that point.",
    ),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def mark_scale(f: int) -> float:
    """Laser ring radius on frame ``f`` as a share of its full radius (0 before it shows)."""
    full = ad.mark_outer(ad.MARK_FULL)
    return ad.mark_outer(f) / full


def brush_frame(f: int) -> int:
    """Frames of driving elapsed on frame ``f`` (the brushes turn only while driving)."""
    return min(max(f, ad.MOVE_START), ad.MOVE_START + ad.MOVE_FRAMES) - ad.MOVE_START


def hdri_world(name: str, strength: float) -> None:
    """Art-studio HDRI as the only ambient light (no side lights: one softbox does the rest)."""
    import bpy
    import render_designs as b

    world = bpy.data.worlds.new(name)
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.5, 0.5, 0.52, 1)
    bg.inputs["Strength"].default_value = strength
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("props")
    m = st.mats()
    scene = bpy.context.scene
    discs = [rec.entity("circle_0"), rec.entity("circle_1")]

    # ---------------------------------------------------------------- lab and test floor
    b.box("Lab floor", (0, 0, -0.1), (90, 90, 0.2), b.pbr("Concrete048", (150, 150, 146), 0.4),
          bevel=0)  # fmt: skip
    ax0, ax1, ay0, ay1 = ARENA
    oak = b.pbr("Wood048", (178, 140, 96), 0.35)
    b.box("Oak laminate test floor", ((ax0 + ax1) / 2, (ay0 + ay1) / 2, FLOOR_Z / 2),
          (ax1 - ax0, ay1 - ay0, FLOOR_Z), oak, bevel=0)  # fmt: skip
    board = b.mat("Arena board white", (232, 232, 226), 0.45)
    post = m["alu"]
    for y in (ay0 - BOARD_T / 2, ay1 + BOARD_T / 2):
        b.box("Arena board", (0, y, BOARD_H / 2), (ax1 - ax0 + 2 * BOARD_T, BOARD_T, BOARD_H),
              board, bevel=0.015)  # fmt: skip
    for x in (ax0 - BOARD_T / 2, ax1 + BOARD_T / 2):
        b.box("Arena board", (x, (ay0 + ay1) / 2, BOARD_H / 2), (BOARD_T, ay1 - ay0, BOARD_H),
              board, bevel=0.015)  # fmt: skip
    for x in (ax0 - BOARD_T / 2, -4.2, 4.2, ax1 + BOARD_T / 2):
        for y in (ay0 - BOARD_T / 2, ay1 + BOARD_T / 2):
            b.box("Arena corner post", (x, y, BOARD_H / 2 + 0.05), (0.2, 0.2, BOARD_H + 0.1), post,
                  bevel=0.02)  # fmt: skip

    # ---------------------------------------------------------------- the two robots
    skirt = b.mat("Robot skirt graphite", (46, 48, 52), 0.45)
    bumper_mat = b.mat("Robot bumper rubber", (30, 31, 33), 0.7, noise=0.1)
    lidar_mat = b.mat("Lidar cap gloss black", (16, 17, 19), 0.15)
    window = b.mat("Lidar window", (40, 22, 30), 0.08, 0.2)
    bristle = b.mat("Side brush bristle", (24, 24, 26), 0.8)
    button = b.mat("Button satin silver", (196, 198, 200), 0.3, 0.6)
    led = b.mat("Robot status LED", (120, 220, 255), 0.3, emission=4.0)
    robots, covers, brushes = {}, {}, {}
    for i, e in enumerate(discs):
        r = float(e.attrs["radius"]) * S
        heading = 0.0 if e.attrs["final"][0] > e.attrs["start"][0] else math.pi
        root = b.root(f"Robot vacuum {i}", (0, 0, FLOOR_Z))
        root.rotation_euler.z = heading
        top_col = tuple(int(v) for v in e.color)
        cover = b.mat(f"Robot top cover {i} {top_col}", top_col, 0.42, noise=0.03)
        body_r = r - 0.012  # the bumper (radius r) is the outermost part
        b.lathe("Robot chassis", [(0.08, body_r - 0.12), (0.14, body_r - 0.03), (0.22, body_r),
                                  (BODY_H - 0.08, body_r), (BODY_H - 0.02, body_r - 0.05),
                                  (BODY_H, body_r - 0.12), (BODY_H, 0.02)], skirt, root,
                n=72)  # fmt: skip
        top = b.cyl("Robot top cover", (0, 0, BODY_H + 0.006), body_r - 0.16, 0.012, cover, root,
                    vertices=72)  # fmt: skip
        b.torus("Top cover seam", (0, 0, BODY_H + 0.004), body_r - 0.16, 0.012, skirt, root)
        # Bumper: a rubber-faced shell round the front BUMPER_SPAN degrees.
        n = 48
        a0 = math.radians(-BUMPER_SPAN / 2)
        verts, faces = [], []
        for k in range(n + 1):
            a = a0 + math.radians(BUMPER_SPAN) * k / n
            for rr, z in (
                (r - 0.05, 0.2),
                (r, 0.22),
                (r, BODY_H - 0.14),
                (r - 0.05, BODY_H - 0.12),
            ):
                verts.append((rr * math.cos(a), rr * math.sin(a), z))
        for k in range(n):
            for j in range(3):
                q = 4 * k + j
                faces.append((q, q + 4, q + 5, q + 1))
        b.mesh("Robot bumper", verts, faces, bumper_mat, root)
        # Lidar turret toward the front, buttons and status light behind it.
        lx = 0.28 * r
        b.cyl("Lidar turret", (lx, 0, BODY_H + LIDAR_H / 2), LIDAR_R, LIDAR_H, lidar_mat, root,
              vertices=40)  # fmt: skip
        b.cyl("Lidar window band", (lx, 0, BODY_H + LIDAR_H * 0.45), LIDAR_R + 0.006, 0.08, window,
              root, vertices=40)  # fmt: skip
        b.cyl("Lidar cap", (lx, 0, BODY_H + LIDAR_H + 0.015), LIDAR_R + 0.02, 0.03, lidar_mat,
              root, vertices=40)  # fmt: skip
        for k, dy in enumerate((-0.13, 0.13)):
            b.cyl("Robot button", (lx - LIDAR_R - 0.16, dy, BODY_H + 0.02), 0.07, 0.025, button,
                  root, vertices=20)  # fmt: skip
        b.cyl("Status light", (lx - LIDAR_R - 0.34, 0, BODY_H + 0.016), 0.03, 0.01, led, root,
              vertices=12)  # fmt: skip
        b.box("Dust bin lid seam", (-0.62 * r, 0, BODY_H + 0.013), (0.02, 0.9 * r, 0.004), skirt,
              root, bevel=0)  # fmt: skip
        # Side brushes at the front corners, just under the bumper.
        brs = []
        for sgn in (-1, 1):
            a = math.radians(sgn * 52)
            hub = b.root("Side brush", (0.8 * r * math.cos(a), 0.8 * r * math.sin(a), 0.05), root)
            b.cyl("Side brush hub", (0, 0, 0), 0.07, 0.04, skirt, hub, vertices=16)
            for k in range(3):
                ang = 2 * math.pi * k / 3
                tip = (0.5 * math.cos(ang), 0.5 * math.sin(ang), -0.02)
                b.tube("Side brush bristles", [(0, 0, 0), tip], 0.016, bristle, hub)
            brs.append(hub)
        robots[e.id] = root
        covers[e.id] = [top]
        brushes[e.id] = brs
        # Drive: one keyframe per frame from the record (constant between keys).
        for f, s in enumerate(e.track):
            wx, wy = xy(s["x"], s["y"])
            root.location = (wx, wy, FLOOR_Z)
            root.keyframe_insert("location", frame=f + 1)
            for hb in brs:
                hb.rotation_euler.z = math.radians(-BRUSH_SPIN * brush_frame(f))
                hb.keyframe_insert("rotation_euler", index=2, frame=f + 1)
    for ob in scene.objects:
        ad_ = ob.animation_data
        if ad_ and ad_.action:
            for fc in ad_.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- docks and test props
    dock_mat = b.mat("Dock graphite", (52, 54, 58), 0.4)
    contact = m["brass"]
    for x in (-4.6, 4.6):
        d = b.root("Charging dock", (x + rng.uniform(-0.4, 0.4), ay1 - 0.35, FLOOR_Z))
        b.box("Dock body", (0, 0, 0.45), (1.6, 0.5, 0.9), dock_mat, d, bevel=0.12)
        b.box("Dock ramp", (0, -0.45, 0.03), (1.4, 0.5, 0.06), dock_mat, d, bevel=0.02)
        for sx in (-0.3, 0.3):
            b.box("Charging contact", (sx, -0.5, 0.065), (0.28, 0.12, 0.012), contact, d, bevel=0)
        b.cyl("Dock LED", (0, -0.26, 0.7), 0.035, 0.02, led, d, axis="Y", vertices=12)
    carpet = b.pbr("Fabric049", (120, 104, 92), 1.2)
    cx0 = rng.uniform(-9.5, -7.5)
    b.box("Carpet test sample", (cx0, ay0 + 1.0, FLOOR_Z + 0.04), (3.2, 1.5, 0.08), carpet,
          bevel=0.03)  # fmt: skip
    b.box("Threshold strip", (rng.uniform(6.0, 8.5), ay0 + 1.0, FLOOR_Z + 0.06), (2.6, 0.35, 0.12),
          m["maple"], bevel=0.04)  # fmt: skip
    beacon = b.root("Virtual wall beacon", (rng.uniform(-1.5, 1.5), ay1 - 0.4, FLOOR_Z))
    b.cyl("Beacon body", (0, 0, 0.3), 0.22, 0.6, m["white"], beacon, vertices=24)
    b.cyl("Beacon lens", (0, 0, 0.62), 0.16, 0.05, lidar_mat, beacon, vertices=24)
    # Beyond the arena: a lab desk with a monitor, a shelf of boxed robots.
    desk_y = ay1 + 2.6
    b.box("Lab desk top", (6.0, desk_y, 3.6), (8.0, 2.4, 0.12), m["white"], bevel=0.02)
    for x in (2.3, 9.7):
        b.box("Lab desk leg", (x, desk_y, 1.8), (0.12, 2.0, 3.6), m["alu"], bevel=0.01)
    b.box("Monitor", (5.5, desk_y + 0.5, 5.0), (3.0, 0.12, 1.8), m["black_ptd"], bevel=0.04)
    b.box("Monitor screen", (5.5, desk_y + 0.43, 5.05), (2.8, 0.02, 1.6),
          b.mat("Screen glow", (70, 110, 150), 0.3, emission=0.6), bevel=0)  # fmt: skip
    b.box("Monitor stand", (5.5, desk_y + 0.55, 4.0), (0.3, 0.3, 0.8), m["alu"], bevel=0.02)
    b.box("Keyboard", (5.5, desk_y - 0.4, 3.7), (2.2, 0.7, 0.08), m["black_ptd"], bevel=0.02)
    shelf_x = -6.5
    box_cols = [(226, 222, 212), (90, 96, 104), (200, 190, 170)]
    for lvl in range(3):
        z = 0.2 + 2.0 * lvl
        b.box("Shelf deck", (shelf_x, desk_y, z), (7.0, 1.8, 0.1), m["alu"], bevel=0.01)
        for k in range(3):
            b.box("Boxed robot", (shelf_x - 2.2 + 2.2 * k, desk_y, z + 0.75), (1.9, 1.5, 1.4),
                  b.mat(f"Robot carton {k}", box_cols[(k + lvl) % 3], 0.8), bevel=0.03)  # fmt: skip
    for x in (shelf_x - 3.45, shelf_x + 3.45):
        b.box("Shelf upright", (x, desk_y, 3.0), (0.1, 1.8, 6.2), m["alu"], bevel=0.01)

    # ---------------------------------------------------------------- light and camera
    hdri_world("Robot test lab", 0.55 * (1 + rng.uniform(-0.06, 0.06)))
    b.area("Overhead softbox", (0, 0, 16.0), 4200 * (1 + rng.uniform(-0.06, 0.06)), 12.0,
           (0, 0, 0), (1, 0.98, 0.95))  # fmt: skip
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el, az = math.radians(CAM_ELEV), math.radians(CAM_AZIM)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 400
    pts = []
    for e in discs:
        r = float(e.attrs["radius"]) * S + 0.25  # bumper plus side-brush reach
        for x in (e.attrs["start"][0], e.attrs["final"][0]):
            wx, wy = xy(x, e.attrs["start"][1])
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for z in (0.0, BODY_H + LIDAR_H):
                        pts.append(Vector((wx + sx * r, wy + sy * r, z)))
    lo_c = Vector([min(q[k] for q in pts) for k in range(3)])
    hi_c = Vector([max(q[k] for q in pts) for k in range(3)])
    tgt = (lo_c + hi_c) / 2 + Vector((0.0, CAM_AIM_DY, 0.0))
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()

    def fits(dist: float) -> bool:
        cam.location = tgt + direction * dist
        bpy.context.view_layer.update()
        for q in pts:
            v = world_to_camera_view(scene, cam, q)
            if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                    FRAME_MARGIN and v.z > 0):  # fmt: skip
                return False
        return True

    lo, hi = 5.0, 200.0
    assert fits(hi), "robots do not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    cam.location = tgt + direction * hi
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- the laser mark
    # Cast on the final scene (robots stopped from frame 51; the mark starts on frame 72).
    scene.frame_set(ad.MARK_START + 1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation.copy()
    rot = cam.matrix_world.to_3x3()
    contact = Vector((0.0, 0.0, FLOOR_Z + BODY_H - 0.06))  # bumpers' meeting point, top rim
    cl = rot.transposed() @ (contact - eye)  # camera space (looking down -Z)
    c2 = Vector((cl.x / -cl.z, cl.y / -cl.z))  # image plane at depth 1
    scale_w = 1.0 / -cl.z  # world units at the contact -> image-plane units

    def cast(u: float, v: float) -> Vector | None:
        d = (rot @ Vector((u, v, -1.0))).normalized()
        hit, loc, _n, _i, _ob, _mx = scene.ray_cast(dg, eye, d, distance=1e4)
        return (loc - d * 0.006) if hit else None

    def ring_points(radius: float) -> list[Vector]:
        out = []
        for k in range(MARK_SEG):
            a = 2 * math.pi * k / MARK_SEG
            p = cast(c2.x + radius * scale_w * math.cos(a), c2.y + radius * scale_w * math.sin(a))
            if p is None:
                raise ValueError(f"{rec.clip_id}: laser ray missed the scene")
            out.append(p)
        return out

    laser = b.mat("Marker laser red", LASER_RGB, 0.5, emission=LASER_EMISSION)
    mark_obs, mark_pts = [], {}
    for f in range(ad.MARK_START, ad.MARK_FULL + 1):
        ro = MARK_R * mark_scale(f)
        ri = max(0.02, ro - MARK_W)
        outer, inner = ring_points(ro), ring_points(ri)
        verts = [tuple(p) for pair in zip(outer, inner) for p in pair]
        faces = [(2 * k, 2 * ((k + 1) % MARK_SEG), 2 * ((k + 1) % MARK_SEG) + 1, 2 * k + 1)
                 for k in range(MARK_SEG)]  # fmt: skip
        ob = b.mesh(f"Laser ring f{f}", verts, faces, laser)
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, f + 1)
        if f != ad.MARK_FULL:
            ra.set_visible(ob, False, f + 2)
        mark_obs.append(ob)
        mark_pts[f] = tuple((outer[0] + inner[0]) / 2)
    centre = cast(c2.x, c2.y)
    if centre is None:
        raise ValueError(f"{rec.clip_id}: laser ray missed the scene")
    rim = ring_points(DOT_R)
    verts = [tuple(centre)] + [tuple(p) for p in rim]
    faces = [(0, 1 + k, 1 + (k + 1) % MARK_SEG) for k in range(MARK_SEG)]
    dot = b.mesh("Laser dot", verts, faces, laser)
    ra.set_visible(dot, False, 1)
    ra.set_visible(dot, True, ad.DOT_START + 1)
    mark_obs.append(dot)
    scene.frame_set(1)

    # The bumpers really touch on frame 51 and are apart before it: check the record.
    (a, b_) = discs
    ra_, rb_ = float(a.attrs["radius"]), float(b_.attrs["radius"])
    for f in range(rec.frames):
        sa, sb = a.track[f], b_.track[f]
        gap = math.hypot(sa["x"] - sb["x"], sa["y"] - sb["y"]) - ra_ - rb_
        if gap < -0.5 or (f >= ad.MOVE_START + ad.MOVE_FRAMES and gap > 0.5):
            raise ValueError(f"{rec.clip_id}: bumper gap {gap:.2f} px on frame {f}")

    # ---------------------------------------------------------------- anchors
    def robot_anchor(e):  # noqa: ANN001, ANN202
        def fn(f: int) -> tuple[float, float, float]:
            s = e.track[max(0, min(f, rec.frames - 1))]
            wx, wy = xy(s["x"], s["y"])
            return (wx, wy, FLOOR_Z + BODY_H + 0.012)

        return fn

    def mark_anchor(f: int) -> tuple[float, float, float]:
        return mark_pts[min(max(f, ad.MARK_START), ad.MARK_FULL)]

    anchors = {e.id: robot_anchor(e) for e in discs}
    anchors["mark_ring"] = mark_anchor

    def key(f: int) -> str:
        mark = 0 if f < ad.MARK_START else min(f, ad.DOT_START)
        return "%d|%d" % (min(max(f, ad.MOVE_START), ad.MOVE_START + ad.MOVE_FRAMES), mark)

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in robots.items()}, "mark_ring": mark_obs},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=covers,
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_azimuth_deg": CAM_AZIM,
            "camera_distance": round(hi, 3),
            "camera_aim_dy": CAM_AIM_DY,
            "mark_r_world": MARK_R,
            "mark_dot_in": "mark_ring",
            "robot_radius_px": [float(e.attrs["radius"]) for e in discs],
        },
        state_key=key,
    )
