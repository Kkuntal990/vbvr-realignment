"""G-46 training design (new, no eval design): a green service robot fetches a colour-capped
key from the archive floor, then drives into the open doorway.

Sibling of G-45 (:mod:`.g45`, eval card ``G-45-S1``, "Archive access-card courier"). The
plan lets a sibling reuse the In-Domain environment with its own object kit, so the archive
is G-45's - light polished-concrete floor with grout lines on the cell edges, one charcoal
cabinet block per wall cell with steel tops and label holders, archive shelf units around
the maze, overhead soft panel + weak sun + HDRI fill, near-overhead camera (15 deg, 80 mm here),
Standard view - built from G-45's own helpers. Everything the task touches is new.

Three candidate concepts (physical plausibility first):

1. **G-45 archive, own kit (chosen).** The maze is a perfect 13 x 13 maze, which an aisle
   plan between archive cabinets carries without inventing walls; a round robot rolling
   between cabinets, a key lying in an aisle and a doorway standing in an aisle are all
   physical. The robot's skirt rides 5 cm high, so the flat key passes under its front edge
   and is drawn in through the belly slot when the robot stands on it (the source's two
   "collect" frames), then is not seen again; the doorway is a free-standing steel frame open
   on all four sides, so the robot can enter it from any direction (and in 14 clips drive
   through it on the way to the key).
2. **Hedge or corn maze with a gate.** Rejected by the separation rule: the Out-of-Domain
   near-twins O-39 (corn maze walk) and G-47 (tractor, harvest crates and a red gate in a
   cornfield maze, "multiple keys for one door") own that environment and task look.
3. **Self-storage corridors with roll-up unit doors.** Rejected on physics: a storage
   unit's door is in a wall, but the source's door sits on an open aisle cell that the agent
   drives into and stops inside (and sometimes through), which a wall door cannot host.

Kit (distinct from G-45's courier / diamond key tag / portal-with-card-reader):

* **Agent** - green domed service robot (source agent green, 0.70 cell): rubber skirt with a
  belly key slot, green dome with vent slots, steel carry-handle arch, black camera eye,
  white status beacon. It translates without turning (the source turns instantly).
  Anchor: top of the dome.
* **Key** - a steel door key with a large colour-coded diamond rubber head (head diagonal
  0.64 cell in the key's source colour), grip ribs, ring hole and steel split ring on the
  head, a brass blade with bitting cuts lying toward an open neighbour aisle. Anchor: head
  centre.
* **Door** - a free-standing steel doorway (0.90 cell outer, 0.79 opening, 0.50 high) in the
  door's source colour with a solid head rail, a door-closer box on the head, and the door
  leaf (vision panel, lever handle, kick plate) standing open flat against the frame's outer
  face on a wall side (between frame and cabinet; no leaf when the door cell has no wall
  neighbour). Anchor: middle of the near head rail.
* Key and door colours come from the source's six (red, orange, yellow, cyan, blue,
  magenta), matte paints; key, door and robot are identity entities. The v8 prompt names
  only the green agent, and key and door never share a colour.

Timing and route come from the record (:mod:`think_gen.blender_train.adapters.g46`); the key
is hidden from the first collect frame. Nuisance variation (seeded) as G-45: panel energy,
sun heading and energy, camera tilt, which cabinet tops carry label holders.
"""

from __future__ import annotations

import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import g45
from think_gen.blender_train.blender.designs.g45 import (
    WALL_H,
    Boxes,
    G,
    box,
    cw,
    cyl,
    empty,
    link,
    open_cell,
    principled,
    sphere,
    torus,
    wpx,
)
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-46"
VERSION = "g46-v1"
PAINT = {
    "red": (0.80, 0.020, 0.015),
    "orange": (0.90, 0.30, 0.010),
    "yellow": (0.95, 0.80, 0.010),
    "cyan": (0.020, 0.60, 0.75),
    "blue": (0.025, 0.022, 0.85),
    "magenta": (0.70, 0.020, 0.55),
    "green": (0.030, 0.60, 0.035),
}
ROBOT_R = 0.35
DOOR_OUTER = 0.90  # G-45: 0.84 / 0.08 / 0.58 high; opening 0.79 for this 0.70 robot
DOOR_RAIL = 0.055
DOOR_H = 0.50  # low head: less of the robot hidden under it in projection (g46-probe2)
LENS = 80.0  # G-45: 50; less perspective lean of the door head at the maze corners
SKIRT_Z = 0.05
DOME_TOP = 0.36
HEAD_DIAG = 0.64
KEY_T = 0.024
TILT_DEG = 15.0  # G-45: 11; steeper so the doorway leaf and robot sides read
EXPOSURE_EV = 0.0
PROMPT_RULES = [
    ("In the maze, the agent is the green circle.",
     "In the archive maze, the agent is the green round robot."),
    ("move the agent", "move the robot"),
    ("the key (diamond shape)", "the key (diamond-shaped key head)"),
    ("the door (hollow rectangle)", "the door (open doorway frame)"),
]  # fmt: skip
STEPS = {"s": (1, 0), "e": (0, 1), "w": (0, -1), "n": (-1, 0)}  # (drow, dcol)


def materials(ctx: DesignContext) -> dict:
    """G-45's archive set plus this kit's paints."""
    M = g45.materials(ctx)
    for c, rgb in PAINT.items():
        M[c] = principled(f"{c} matte paint", rgb, 0.6, 0.0, 0.0, 0.25)
    M["nickel"] = principled("nickel key blade", (0.62, 0.60, 0.56), 0.3, 1.0)
    M["glass"] = principled("vision panel glass", (0.05, 0.06, 0.07), 0.08, 0.0, 1.0)
    M["closer"] = principled("door closer grey", (0.05, 0.05, 0.055), 0.45, 0.4)
    M["kick"] = principled("kick plate steel", (0.55, 0.55, 0.56), 0.3, 1.0)
    M["beacon"] = principled("white beacon", (0.85, 0.88, 0.9), 0.3)
    led = M["beacon"].node_tree.nodes["Principled BSDF"]
    led.inputs["Emission Color"].default_value = (0.9, 0.95, 1.0, 1)
    led.inputs["Emission Strength"].default_value = 2.0
    return M


# ---------------------------------------------------------------- kit
def prism(name: str, outline: list[tuple], z0: float, z1: float, m, parent=None):  # noqa: ANN001, ANN201
    """A flat plate: counter-clockwise ``outline`` extruded from ``z0`` to ``z1``."""
    n = len(outline)
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return link(o, parent)


def key(name: str, colour: str, M: dict, heading: float) -> tuple:
    """Colour-capped steel key lying flat; head centred on the root. Returns (root, head)."""
    root = empty(name)
    root.rotation_euler = (0, 0, heading)
    h = HEAD_DIAG / 2
    head = prism("diamond rubber key head",
                 [(h, 0.0), (0.0, h), (-h, 0.0), (0.0, -h)], 0.0, KEY_T, M[colour],
                 root)  # fmt: skip
    ribs = Boxes()
    for k in range(-2, 3):
        ribs.add((-0.06 + 0.035 * k, 0.0, KEY_T + 0.002), (0.012, 0.26 - 0.05 * abs(k), 0.004))
    ribs.build("head grip ribs", M[colour], root)
    cyl("key ring hole", (-h + 0.07, 0.0, KEY_T / 2 + 0.002), 0.03, KEY_T + 0.002,
        M["floor_shadow"], root, verts=20)  # fmt: skip
    blade = Boxes()
    blade.add((h + 0.025, 0.0, 0.011), (0.06, 0.12, 0.018))  # shoulder
    blade.add((h + 0.21, 0.0, 0.009), (0.32, 0.075, 0.014))
    for k, t in enumerate((0.12, 0.17, 0.22, 0.27, 0.32)):
        blade.add((h + t, -0.045, 0.009), (0.026, 0.024 + 0.012 * (k % 2), 0.012))
    blade.build("brass key blade", M["brass"], root)
    torus("split key ring", (-h + 0.02, 0.0, 0.012), 0.075, 0.011, M["steel"], root)
    return root, [head]


def door(name: str, colour: str, M: dict, loc: Vector, leaf_side: str | None) -> tuple:
    """Free-standing steel doorway, open on all sides, leaf standing open on a wall side."""
    root = empty(name, loc)
    o, t = DOOR_OUTER, DOOR_RAIL
    posts, head = Boxes(), Boxes()
    for dx in (-1, 1):
        for dy in (-1, 1):
            posts.add((dx * (o - t) / 2, dy * (o - t) / 2, DOOR_H / 2), (t, t, DOOR_H))
    for s in (-1, 1):
        head.add((0, s * (o - t) / 2, DOOR_H - t * 0.75), (o, t, t * 1.5))
        head.add((s * (o - t) / 2, 0, DOOR_H - t * 0.75), (t, o - 2 * t, t * 1.5))
    parts = [posts.build("doorway posts", M[colour], root),
             head.build("doorway head rails", M[colour], root)]  # fmt: skip
    box("door closer", (0.12, (o - t) / 2, DOOR_H + 0.03), (0.22, 0.06, 0.05), M["closer"], root)
    if leaf_side is not None:
        dr, dc = STEPS[leaf_side]
        ux, uy = dc, -dr  # world direction of the wall neighbour
        off = o / 2 + 0.012
        w, hgt = o - 2 * t, DOOR_H - 0.06
        leaf = Boxes()
        glass, kick, lever = Boxes(), Boxes(), Boxes()
        if ux:  # leaf in the y-z plane at x = ux * off
            leaf.add((ux * off, 0, 0.02 + hgt / 2), (0.022, w, hgt))
            glass.add((ux * (off - 0.013), -0.08, 0.38), (0.004, 0.16, 0.14))
            kick.add((ux * (off - 0.013), 0, 0.07), (0.004, w * 0.9, 0.09))
            lever.add((ux * (off - 0.025), w / 2 - 0.08, 0.30), (0.02, 0.10, 0.02))
        else:
            leaf.add((0, uy * off, 0.02 + hgt / 2), (w, 0.022, hgt))
            glass.add((-0.08, uy * (off - 0.013), 0.38), (0.16, 0.004, 0.14))
            kick.add((0, uy * (off - 0.013), 0.07), (w * 0.9, 0.004, 0.09))
            lever.add((w / 2 - 0.08, uy * (off - 0.025), 0.30), (0.10, 0.02, 0.02))
        parts.append(leaf.build("open door leaf", M[colour], root))
        glass.build("door vision panel", M["glass"], root)
        kick.build("door kick plate", M["kick"], root)
        lever.build("door lever handle", M["kick"], root)
    return root, parts


def robot(M: dict) -> tuple:
    """Green domed service robot; returns (root, identity parts)."""
    root = empty("green service robot")
    r = ROBOT_R
    cyl("rubber skirt", (0, 0, SKIRT_Z + 0.03), r, 0.06, M["rubber"], root)
    box("belly key slot", (0, -r + 0.004, SKIRT_Z + 0.02), (0.16, 0.01, 0.018), M["floor_shadow"],
        root)  # fmt: skip
    dome = sphere("green dome body", (0, 0, SKIRT_Z + 0.06), r * 0.98, M["green"], root,
                  scale=(1, 1, (DOME_TOP - SKIRT_Z - 0.06) / (r * 0.98)))  # fmt: skip
    # Cut the dome's lower half away visually with a skirt band at its equator.
    torus("dome equator band", (0, 0, SKIRT_Z + 0.06), r * 0.985, 0.012, M["rubber"], root)
    vents = Boxes()
    for k in range(-3, 4):
        vents.add((0.045 * k, 0.12, 0.31), (0.012, 0.09, 0.004))
    vents.build("dome vent slots", M["floor_shadow"], root)
    for sx in (-1, 1):
        cyl("handle post", (sx * 0.10, -0.02, DOME_TOP + 0.01), 0.012, 0.05, M["steel"], root,
            verts=12)  # fmt: skip
    box("carry handle bar", (0, -0.02, DOME_TOP + 0.04), (0.23, 0.026, 0.02), M["steel"], root)
    sphere("camera eye", (0, -0.20, 0.27), 0.05, M["sensor_glass"], root, scale=(1, 0.6, 1))
    cyl("status beacon", (0.0, 0.10, DOME_TOP - 0.005), 0.03, 0.03, M["beacon"], root, verts=16)
    return root, [dome]


def leaf_side(grid: list[list[int]], cell: list[int]) -> str | None:
    """A wall-cell side of the door cell for the open leaf (preference n, s, e, w)."""
    r, c = cell
    for side in ("n", "s", "e", "w"):
        dr, dc = STEPS[side]
        if not open_cell(grid, r + dr, c + dc):
            return side
    return None


def key_heading(grid: list[list[int]], cell: list[int], door_cell: list[int]) -> float:
    """Blade direction: an open neighbour aisle, preferring one without the door."""
    r, c = cell
    opts = [(1, 0, -math.pi / 2), (0, 1, 0.0), (0, -1, math.pi), (-1, 0, math.pi / 2)]
    free = [o for o in opts if open_cell(grid, r + o[0], c + o[1])]
    clear = [o for o in free if [r + o[0], c + o[1]] != list(door_cell)]
    return (clear or free or opts)[0][2]


# ---------------------------------------------------------------- scene
def frame_camera(tilt_deg: float) -> tuple:
    """G-45's framing search (closest distance keeping the playable area in frame) with this
    design's longer lens."""
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = LENS
    cam_data.sensor_width = 36
    cam = bpy.data.objects.new("camera", cam_data)
    sc.collection.objects.link(cam)
    tilt = math.radians(tilt_deg)
    half = G / 2 - 1 + 0.42
    corners = [Vector((sx * half, sy * half, z)) for sx in (-1, 1) for sy in (-1, 1)
               for z in (0.0, WALL_H)]  # fmt: skip
    for dist in [8 + 0.05 * i for i in range(1200)]:
        cam.location = (0, -dist * math.sin(tilt), dist * math.cos(tilt))
        cam.rotation_euler = (tilt, 0, 0)
        cam_data.shift_y = 0
        bpy.context.view_layer.update()
        ys = [world_to_camera_view(sc, cam, v).y for v in corners]
        cam_data.shift_y = (min(ys) + max(ys) - 1) / 2
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, v) for v in corners]
        lo = min(min(q.x for q in pr), min(q.y for q in pr))
        hi = max(max(q.x for q in pr), max(q.y for q in pr))
        if lo >= 0.004 and hi <= 0.996:
            return cam, dist
    raise RuntimeError("camera framing failed")


def environment(rec: TaskRecord, rng, M: dict) -> int:  # noqa: ANN001
    """G-45's archive: floor, grout seams, cabinet walls with label holders, shelf units."""
    grid = rec.scene["grid"]
    box("archive floor", (0, 0, -0.05), (G + 6, G + 6, 0.1), M["floor"])
    seams = Boxes()
    for i in range(1, G):
        x = i - G / 2
        seams.add((x, 0, 0.0005), (0.012, G - 2, 0.001))
        seams.add((0, x, 0.0005), (G - 2, 0.012, 0.001))
    seams.build("floor seams", M["grout"])
    body, tops, labels, ink = Boxes(), Boxes(), Boxes(), Boxes()
    phase = rng.randrange(4)
    n_wall = 0
    for r in range(G):
        for c in range(G):
            if not grid[r][c]:
                continue
            p = cw((r, c))
            body.add((p.x, p.y, WALL_H / 2), (1.0, 1.0, WALL_H))
            tops.add((p.x, p.y, WALL_H + 0.004), (0.96, 0.96, 0.008))
            if (r * 5 + c * 3 + phase) % 4 == 0 and 0 < r < G - 1 and 0 < c < G - 1:
                labels.add((p.x, p.y, WALL_H + 0.011), (0.26, 0.11, 0.006))
                ink.add((p.x, p.y + 0.012, WALL_H + 0.0145), (0.18, 0.014, 0.001))
                ink.add((p.x - 0.03, p.y - 0.018, WALL_H + 0.0145), (0.12, 0.012, 0.001))
            n_wall += 1
    body.build("archive cabinet walls", M["wall"])
    tops.build("cabinet tops", M["wall_top"])
    labels.build("label holders", M["label"])
    ink.build("label text lines", M["label_ink"])
    shelves = Boxes()
    for s in (-1, 1):
        for k in range(-5, 6, 2):
            shelves.add((s * (G / 2 + 1.1), k, 0.6), (1.2, 1.9, 1.2))
            shelves.add((k, s * (G / 2 + 1.1), 0.6), (1.9, 1.2, 1.2))
    shelves.build("archive shelf units", M["wall"])
    return n_wall


def lights(ctx: DesignContext, rng) -> str | None:  # noqa: ANN001
    """G-45's overhead soft panel, weak angled sun and HDRI fill (jittered)."""
    sc = bpy.context.scene
    bpy.ops.object.light_add(type="AREA", location=(0, -1.0, 11))
    panel = bpy.context.object
    panel.data.shape = "SQUARE"
    panel.data.size = 16
    panel.data.energy = jitter(rng, 2000, 0.10)
    panel.rotation_euler = (math.radians(-5), 0, 0)
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 10), rotation=(
        math.radians(28), math.radians(-14), math.radians(20 + rng.uniform(-8, 8))))  # fmt: skip
    sun = bpy.context.object
    sun.data.energy = jitter(rng, 0.9, 0.15)
    sun.data.angle = math.radians(12)
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.35
    hdri = next((ctx.assets / "hdri" / h for h in ("storeroom_2k.hdr", "art_studio_2k.hdr")
                 if (ctx.assets / "hdri" / h).exists()), None)  # fmt: skip
    if hdri is not None:
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    return hdri.name if hdri is not None else None


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the archive maze for one record."""
    rng = ctx.rng("g46")
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE_EV
    tilt = TILT_DEG + rng.uniform(-0.6, 0.6)
    cam, dist = frame_camera(tilt)
    grid = rec.scene["grid"]
    cell_px = rec.scene["cell_px"]
    M = materials(ctx)
    n_wall = environment(rec, rng, M)

    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors: dict = {}
    d = rec.entity("door")
    dp = cw(d.attrs["cell"])
    droot, dparts = door("open doorway", d.attrs["colour"], M, dp,
                         leaf_side(grid, d.attrs["cell"]))  # fmt: skip
    entity_objects["door"] = [droot]
    identity_objects["door"] = dparts[:2]
    y_head = dp.y - (DOOR_OUTER - DOOR_RAIL) / 2
    anchors["door"] = lambda f, q=(dp.x, y_head, DOOR_H): q

    k = rec.entity("key")
    kp = cw(k.attrs["cell"])
    kroot, khead = key("colour-capped key", k.attrs["colour"], M,
                       key_heading(grid, k.attrs["cell"], d.attrs["cell"]))  # fmt: skip
    kroot.location = (kp.x, kp.y, 0.0)
    entity_objects["key"] = [kroot]
    identity_objects["key"] = khead
    anchors["key"] = lambda f, q=(kp.x, kp.y, KEY_T): q
    visible_key = [bool(s.get("visible", True)) for s in k.track]
    gone = visible_key.index(False) if False in visible_key else None
    if gone is not None:
        for ob in [kroot, *kroot.children_recursive]:
            for f, hide in ((1, False), (gone + 1, True)):
                ob.hide_render = hide
                ob.keyframe_insert("hide_render", frame=f)
                ob.hide_viewport = hide
                ob.keyframe_insert("hide_viewport", frame=f)

    agent = rec.entity("agent")
    path = [(s["x"], s["y"]) for s in agent.track]
    root, shell = robot(M)
    for i, (x, y) in enumerate(path):
        root.location = wpx(x, y, cell_px)
        root.keyframe_insert("location", frame=i + 1)
    entity_objects["agent"] = [root]
    identity_objects["agent"] = shell
    anchors["agent"] = lambda f: tuple(wpx(*path[f], cell_px, DOME_TOP))
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp_ in fc.keyframe_points:
                    kp_.interpolation = "CONSTANT"
    hdri = lights(ctx, rng)
    bpy.context.view_layer.update()

    def state_key(f: int) -> str:
        x, y = path[f]
        return f"{x:.2f},{y:.2f},{visible_key[f]}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "concept": "archive service robot, colour-capped key, open doorway",
            "sibling": "G-45 environment (card G-45-S1), own kit",
            "camera_distance": round(dist, 3),
            "tilt_deg": round(tilt, 3),
            "wall_cells": n_wall,
            "hdri": hdri,
            "identity_entities": list(identity_objects),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            # The key is gone on the last frame; frame 0 shows key, door and robot.
            "identity_frame": 0,
        },
        state_key=state_key,
        identity_objects=identity_objects,
    )
