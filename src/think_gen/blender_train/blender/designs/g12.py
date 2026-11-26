"""G-12 training design (new, no eval design): a magnetic floor sweeper robot on a workshop
floor of interlocking tiles collects dropped steel parts, then parks on the red tile.

Seed (plan Appendix B): warehouse picking aisle (S15). Three candidate concepts, judged on
whether the object can physically do the source motion (constant-speed moves between cell
centres, horizontal legs then vertical legs with instant 90 degree turns, each reward gone
on the frame the agent reaches its cell, never seen again):

1. **Warehouse picking aisle (the seed).** A low warehouse robot drives bay to bay over a
   jointed concrete floor and collects totes or parcels into an onboard tote. Rejected: a
   robot cannot drive onto a bay that holds a tote or parcel - the item would have to pass
   through it - and no real warehouse robot gathers several floor items by driving over
   them (the G-45 port fakes it with a half-size copy appearing on the deck, which breaks
   the owner's rigid-prop rule). The setting is also the look of the Out-of-Domain
   ``warehouse_floor`` + ``cartons`` cards (G-135, G-160) and of In-Domain G-16's racks.
2. **Seed-tray gantry (S16).** An XY gantry over a propagation bench lifts seedling plugs.
   The axes move one at a time, which fits, but the head floats above the tray so the cell
   it occupies reads only through projection, the bridge sweeps over every row and hides
   rewards, a harvest-and-exit task in a growing setting is the Out-of-Domain G-47 look
   (crates collected in a cornfield) and gantry pick-up is O-22's mechanism. Rejected.
3. **Workshop magnetic floor sweeper (chosen).** Rolling magnetic sweepers that pick dropped
   steel off a shop floor are a standard workshop tool; this one is a round robot with a
   magnet bar under its raised chassis. Flat steel parts pass under the bumper skirt, and
   the part the robot centres over is pulled up onto the magnet and hidden under the body,
   which is exactly when the source removes the reward - no teleport, no copy. It is a
   differential-drive robot facing its direction of travel (it spins in place at a corner,
   the source's instant turn): its drive wheels and casters sit at +-0.43 tile either side
   of its centre line, so a part (half-width <= 0.39 tile) always runs between them under
   the skirt; a robot can collect several parts this way (the magnet holds them). The
   interlocking tiles are the 10 x 10 grid (real joints, edge ramps around the mat); the
   green and red tiles are real accent tiles of the same mat.

Mapping and choices:

* World unit = one tile (0.3 m); canvas ``(x, y)`` -> world ``(x / 102 - 5, 5 - y / 102)``.
* Agent: orange robot (source agent orange) 0.96 tile across: rubber bumper skirt, shell
  with a rounded rim, dark lid with a carry slot, lidar turret, status strip, charging
  contacts. Heading along the route (G-45 ``yaws_of``). Anchor: lid centre. Passing an
  adjacent lane its edge stays 0.13 tile short of any part there.
* Rewards: the source shape class becomes one steel part kind per clip (all rewards of a
  clip share the shape): circle -> pipe flange (bolt holes, raised hub), star -> chain
  sprocket (teeth, lightening holes, hub), triangle -> yellow-zinc gusset plate (bent lip,
  holes), diamond -> square base plate set corner-up (corner holes, welded nut). All fit in
  0.78 x 0.78 tile (>= 26 px at 512^2 on the far row) and are at most 0.065 tile (2 cm)
  high; the robot skirt clears 0.08.
  The source's pastel reward colours carry no task meaning (the v8 prompt never names one,
  and repeats occur) and are not rendered; the parts are not identity entities.
  Anchor: part centre at its top face.
* Start / end: green and red accent tiles (matte PVC) - identity entities with the robot.
  Anchor: a tile corner (inset 0.06) the robot cannot hide on that frame, nearest the mat
  centre (:func:`tile_anchor`, chosen from the record).
* Setting: concrete garage floor around the tile mat; block wall with a pegboard of hand
  tools over a timber workbench (bench vise, toolbox, parts bins on the shelf); a stack of
  tyres and a rolling tool chest - all in a 2.2-tile band north of the mat (outside every
  cell). g12-probe1 framed only a 1.3-tile band from near-overhead and the props were cut
  to slivers; the setting did not read.
* Camera: perspective from the south, tilted 32 deg from vertical (50 mm), fitted to every
  tile, the robot on the outer cells and the context band.
  Light: art-studio HDRI fill + one softbox centred over the mat pointing straight down,
  Standard view at -1 EV (O-21 / G-5 precedent).

Source defects (see :mod:`think_gen.blender_train.adapters.g12`): the 952 end-crossing and
542 out-of-order clips are followed (the robot drives over the red tile / collects a part
early); nothing is refused.

Nuisance variation (seeded): softbox and HDRI energy +-8 %, camera tilt +-1 deg, which
pegboard hooks hold tools, small prop offsets, flange rotation.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-12"
VERSION = "g12-v1"
G = 10
CELL_PX = 102.0
TILE = 0.986
TILE_T = 0.035
ROBOT_R = 0.48
WHEEL_Y = 0.43  # drive wheels and casters at local y = +-WHEEL_Y (inner faces 0.41)
SKIRT_Z = 0.08
ROBOT_TOP = 0.30
PART_HALF = 0.39
TILT_DEG = 32.0
LENS = 50.0
EXPOSURE_EV = -1.0
CONTEXT_BAND = 2.2  # tiles of workshop floor framed north of the mat
PROMPT_RULES = [
    ("a 10x10 grid with a green start point, a red end point,",
     "a 10x10 grid of interlocking floor tiles with a green start tile, a red end tile,"),
    (" reward items scattered across it.", " dropped steel parts scattered across it."),
    ("A circular agent starts at the green start point",
     "A round magnetic sweeper robot starts on the green start tile"),
    ("can move to adjacent cells", "can move to adjacent tiles"),
    ("The agent collects a reward by moving to its cell, and once collected, the reward "
     "disappears.",
     "The robot collects a part by moving onto its tile, and once collected, the part "
     "disappears."),
    (" rewards before reaching the red end point,", " parts before reaching the red end tile,"),
]  # fmt: skip


# ---------------------------------------------------------------- helpers
def wxy(x: float, y: float) -> tuple[float, float]:
    """World (x, y) of canvas pixel (x, y)."""
    return x / CELL_PX - G / 2, G / 2 - y / CELL_PX


def cell_xy(rc: list[int]) -> tuple[float, float]:
    """World centre of cell ``(row, col)``."""
    return rc[1] + 0.5 - G / 2, G / 2 - rc[0] - 0.5


def mat(name: str, rgb: tuple, rough: float = 0.6, metal: float = 0.0,
        emit: float = 0.0) -> bpy.types.Material:  # fmt: skip
    """Principled material with a faint roughness variation (linear ``rgb``)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Specular IOR Level"].default_value = 0.4
    if emit:
        bs.inputs["Emission Color"].default_value = (*rgb, 1)
        bs.inputs["Emission Strength"].default_value = emit
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 30
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = rough * 0.85
    rmap.inputs["To Max"].default_value = min(1.0, rough * 1.15)
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bs.inputs["Roughness"])
    return m


def coin_top(m: bpy.types.Material, per_tile: float = 4.0, strength: float = 0.35) -> None:
    """Raised coin-top pattern of interlocking PVC tiles as a bump on ``m``."""
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (per_tile, per_tile, per_tile)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.voronoi_dimensions = "2D"
    vor.inputs["Randomness"].default_value = 0.0
    nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    lt.inputs[1].default_value = 0.30
    nt.links.new(vor.outputs["Distance"], lt.inputs[0])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(lt.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])


def link(o: bpy.types.Object, parent: bpy.types.Object | None) -> bpy.types.Object:
    """Parent without an inverse offset (children are authored in parent space)."""
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse.identity()
    return o


def empty(name: str, loc: tuple = (0, 0, 0), parent=None) -> bpy.types.Object:  # noqa: ANN001
    """Plain empty used as a rig root."""
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return link(o, parent)


def mesh_obj(name: str, verts: list, faces: list, m, parent=None,  # noqa: ANN001
             smooth: bool = False) -> bpy.types.Object:  # fmt: skip
    """Object from raw geometry."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = len(p.vertices) == 4
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return link(o, parent)


class Boxes:
    """Many (optionally z-rotated) boxes merged into one mesh (one draw, cheap build)."""

    def __init__(self) -> None:
        self.verts: list[tuple] = []
        self.faces: list[tuple] = []

    def add(self, loc: tuple, size: tuple, rot_z: float = 0.0) -> None:
        """Append a box centred at ``loc`` with full extents ``size``."""
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(rot_z), math.sin(rot_z)
        i = len(self.verts)
        for dz in (-hz, hz):
            for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
                self.verts.append((loc[0] + dx * c - dy * s, loc[1] + dx * s + dy * c,
                                   loc[2] + dz))  # fmt: skip
        self.faces += [(i, i + 3, i + 2, i + 1), (i + 4, i + 5, i + 6, i + 7),
                       (i, i + 1, i + 5, i + 4), (i + 1, i + 2, i + 6, i + 5),
                       (i + 2, i + 3, i + 7, i + 6), (i + 3, i, i + 4, i + 7)]  # fmt: skip

    def build(self, name: str, m, parent=None):  # noqa: ANN001, ANN201
        """The merged object (None if empty)."""
        return mesh_obj(name, self.verts, self.faces, m, parent) if self.verts else None


def prism(name: str, outline: list[tuple], z0: float, z1: float, m, parent=None):  # noqa: ANN001, ANN201
    """A flat plate: ``outline`` (counter-clockwise, x/y) extruded from ``z0`` to ``z1``."""
    n = len(outline)
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh_obj(name, verts, faces, m, parent)


def ring(name: str, r0: float, r1: float, z0: float, z1: float, m, parent=None,  # noqa: ANN001
         n: int = 48, loc: tuple = (0, 0, 0)):  # noqa: ANN201  # fmt: skip
    """A flat annulus (washer) from radius ``r0`` to ``r1``."""
    verts, faces = [], []
    for z in (z0, z1):
        for r in (r0, r1):
            for j in range(n):
                a = 2 * math.pi * j / n
                verts.append((loc[0] + r * math.cos(a), loc[1] + r * math.sin(a), loc[2] + z))

    def v(zi: int, ri: int, j: int) -> int:
        return (zi * 2 + ri) * n + j % n

    for j in range(n):
        faces.append((v(1, 0, j), v(1, 1, j), v(1, 1, j + 1), v(1, 0, j + 1)))  # top
        faces.append((v(0, 0, j), v(0, 0, j + 1), v(0, 1, j + 1), v(0, 1, j)))  # bottom
        faces.append((v(0, 1, j), v(0, 1, j + 1), v(1, 1, j + 1), v(1, 1, j)))  # outer
        faces.append((v(0, 0, j), v(1, 0, j), v(1, 0, j + 1), v(0, 0, j + 1)))  # inner
    return mesh_obj(name, verts, faces, m, parent, smooth=True)


def disc(name: str, r: float, z0: float, z1: float, m, parent=None, loc: tuple = (0, 0, 0),  # noqa: ANN001
         n: int = 32):  # noqa: ANN201  # fmt: skip
    """A solid cylinder (closed)."""
    pts = [(loc[0] + r * math.cos(2 * math.pi * j / n), loc[1] + r * math.sin(2 * math.pi * j / n))
           for j in range(n)]  # fmt: skip
    o = prism(name, pts, loc[2] + z0, loc[2] + z1, m, parent)
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return o


def frame_camera(tilt_deg: float, pts: list[Vector], margin: float = 0.01) -> tuple:
    """Closest camera (tilted ``tilt_deg`` from vertical, looking north) keeping ``pts``
    inside the frame with ``margin``; vertical framing centred with lens shift."""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens, cd.sensor_width, cd.clip_end = LENS, 36, 500
    cam = bpy.data.objects.new("camera", cd)
    sc.collection.objects.link(cam)
    t = math.radians(tilt_deg)
    for dist in [10 + 0.05 * i for i in range(800)]:
        cam.location = (0, -dist * math.sin(t), dist * math.cos(t))
        cam.rotation_euler = (t, 0, 0)
        cd.shift_y = 0
        bpy.context.view_layer.update()
        ys = [world_to_camera_view(sc, cam, v).y for v in pts]
        cd.shift_y = (min(ys) + max(ys) - 1) / 2
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, v) for v in pts]
        lo = min(min(q.x for q in pr), min(q.y for q in pr))
        hi = max(max(q.x for q in pr), max(q.y for q in pr))
        if lo >= margin and hi <= 1 - margin:
            return cam, dist
    raise RuntimeError("camera framing failed")


# ---------------------------------------------------------------- steel parts
def holes(name: str, pts: list[tuple], r: float, z: float, M: dict, parent) -> None:  # noqa: ANN001
    """Through-holes, drawn as dark discs flush on the top face."""
    for i, (x, y) in enumerate(pts):
        disc(f"{name} {i}", r, z, z + 0.0015, M["hole"], parent, (x, y, 0), n=16)


def pipe_flange(parent, M: dict) -> list:  # noqa: ANN001
    """Slip-on pipe flange: plate ring, raised hub, 8 bolt holes (circle rewards)."""
    h = PART_HALF
    parts = [ring("flange plate", 0.075, h, 0.0, 0.03, M["black_oxide"], parent),
             ring("flange hub", 0.075, 0.125, 0.03, 0.06, M["black_oxide"], parent)]  # fmt: skip
    holes("flange bolt hole", [(0.2 * math.cos(k * math.pi / 4 + math.pi / 8),
                                0.2 * math.sin(k * math.pi / 4 + math.pi / 8)) for k in range(8)],
          0.022, 0.03, M, parent)  # fmt: skip
    return parts


def sprocket(parent, M: dict, teeth: int = 15) -> list:  # noqa: ANN001
    """Chain sprocket: toothed plate, hub boss, lightening holes (star rewards)."""
    tip, root_r = PART_HALF, PART_HALF - 0.045
    pts = []
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        da = 2 * math.pi / teeth
        for frac, r in ((0.0, root_r), (0.22, tip - 0.006), (0.30, tip), (0.42, tip - 0.006),
                        (0.62, root_r), (0.81, root_r - 0.008)):  # fmt: skip
            pts.append((r * math.cos(a + frac * da), r * math.sin(a + frac * da)))
    parts = [prism("sprocket plate", pts, 0.0, 0.022, M["bright_steel"], parent),
             ring("sprocket hub", 0.04, 0.085, 0.022, 0.055, M["bright_steel"],
                  parent)]  # fmt: skip
    disc("sprocket bore", 0.04, 0.0, 0.0225, M["hole"], parent, n=20)
    holes("sprocket lightening hole", [(0.15 * math.cos(k * 2 * math.pi / 5),
                                        0.15 * math.sin(k * 2 * math.pi / 5)) for k in range(5)],
          0.042, 0.022, M, parent)  # fmt: skip
    return parts


def gusset(parent, M: dict) -> list:  # noqa: ANN001
    """Yellow-zinc triangular gusset plate, apex north, bent lip on the base (triangles)."""
    h = PART_HALF
    tri = [(-h, -h * 0.87), (h, -h * 0.87), (0.0, h * 0.87)]
    pts = []
    for i, (x, y) in enumerate(tri):  # chamfered corners: 0.07 back along both edges
        for ox, oy in (tri[i - 1], tri[(i + 1) % 3]):
            d = math.hypot(ox - x, oy - y)
            pts.append((x + (ox - x) * 0.07 / d, y + (oy - y) * 0.07 / d))
    outline = _ccw(pts)
    parts = [prism("gusset plate", outline, 0.0, 0.012, M["yellow_zinc"], parent)]
    lip = Boxes()
    lip.add((0.0, -h * 0.87 + 0.006, 0.03), (2 * h - 0.16, 0.012, 0.06))
    parts.append(lip.build("gusset bent lip", M["yellow_zinc"], parent))
    holes("gusset hole", [(-h * 0.55, -h * 0.55), (h * 0.55, -h * 0.55), (0.0, h * 0.4)],
          0.03, 0.012, M, parent)  # fmt: skip
    return parts


def _ccw(pts: list[tuple]) -> list[tuple]:
    """Order points counter-clockwise around their centroid."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    return sorted(pts, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))


def base_plate(parent, M: dict) -> list:  # noqa: ANN001
    """Galvanised square base plate set corner-up, welded hex nut, 4 holes (diamonds)."""
    h = PART_HALF
    sq = [(h, 0.0), (0.0, h), (-h, 0.0), (0.0, -h)]
    parts = [prism("base plate", sq, 0.0, 0.025, M["galvanised"], parent)]
    nut = [(0.07 * math.cos(k * math.pi / 3), 0.07 * math.sin(k * math.pi / 3)) for k in range(6)]
    parts.append(prism("welded hex nut", nut, 0.025, 0.062, M["bright_steel"], parent))
    disc("nut thread bore", 0.032, 0.062, 0.0635, M["hole"], parent, n=16)
    ring("weld bead", 0.072, 0.088, 0.025, 0.034, M["weld"], parent, n=24)
    holes("base plate hole", [(0.62 * h, 0.0), (0.0, 0.62 * h), (-0.62 * h, 0.0),
                              (0.0, -0.62 * h)], 0.026, 0.025, M, parent)  # fmt: skip
    return parts


PARTS = {"circle": pipe_flange, "star": sprocket, "triangle": gusset, "diamond": base_plate}
PART_NAMES = {"circle": "pipe flange", "star": "chain sprocket", "triangle": "gusset plate",
              "diamond": "square base plate"}  # fmt: skip


# ---------------------------------------------------------------- robot
def robot(M: dict) -> tuple:
    """Round differential-drive magnetic sweeper (local +x forward); (root, identity parts).

    Drive wheels sit at the sides (local y = +-WHEEL_Y) and the casters at (+-0.14, +-WHEEL_Y),
    so a part (half-width <= 0.39) runs between them along the robot's centre line under the
    skirt (bottom 0.08) to the magnet bar.
    """
    root = empty("magnetic sweeper robot")
    r = ROBOT_R
    ring("bumper skirt", r - 0.035, r, SKIRT_Z, 0.15, M["rubber"], root, n=64)
    shell = disc("orange body shell", r - 0.015, 0.15, 0.255, M["robot_orange"], root, n=64)
    rim = ring("shell rounded rim", r - 0.07, r - 0.012, 0.255, 0.272, M["robot_orange"], root,
               n=64)  # fmt: skip
    disc("dark top lid", r - 0.07, 0.255, 0.275, M["lid"], root, n=64)
    slot = Boxes()
    slot.add((-0.17, 0.0, 0.276), (0.05, 0.20, 0.002))
    slot.build("carry handle slot", M["hole"], root)
    disc("lidar turret base", 0.075, 0.275, 0.29, M["rubber"], root, (0.15, 0.0, 0.0))
    disc("lidar turret", 0.062, 0.29, ROBOT_TOP, M["sensor"], root, (0.15, 0.0, 0.0))
    strip = Boxes()
    for k in range(9):
        a = math.radians(-40 + k * 10)
        strip.add(((r - 0.012) * math.cos(a), (r - 0.012) * math.sin(a), 0.205),
                  (0.006, 0.055, 0.018), rot_z=a)  # fmt: skip
    strip.build("status light strip", M["led"], root)
    pads = Boxes()
    for dy in (-0.05, 0.05):
        pads.add((-(r - 0.004), dy, 0.11), (0.01, 0.035, 0.02))
    pads.build("charging contacts", M["brass"], root)
    under = Boxes()
    under.add((0.0, 0.0, SKIRT_Z - 0.004), (0.12, 0.60, 0.012))
    under.build("magnet bar", M["magnet"], root)
    for sy in (-1, 1):
        w = empty("drive wheel", (0.0, sy * WHEEL_Y, 0.07), root)
        w.rotation_euler = (math.pi / 2, 0, 0)
        disc("drive wheel tyre", 0.07, -0.02, 0.02, M["rubber"], w, n=24)
        for sx in (-1, 1):
            disc("caster", 0.02, 0.0, SKIRT_Z, M["rubber"], root, (sx * 0.14, sy * WHEEL_Y, 0.0),
                 n=12)  # fmt: skip
    return root, [shell, rim]


# ---------------------------------------------------------------- setting
def materials(ctx: DesignContext) -> dict:
    """Matte paints for identity, metals for parts, PBR for the room."""
    M = {
        "tile": mat("grey PVC floor tile", (0.20, 0.205, 0.21), 0.55),
        "tile_green": mat("green PVC accent tile", (0.035, 0.24, 0.045), 0.6),
        "tile_red": mat("red PVC accent tile", (0.50, 0.025, 0.02), 0.6),
        "ramp": mat("edge ramp", (0.12, 0.12, 0.125), 0.6),
        "joint": mat("tile joint shadow", (0.02, 0.02, 0.02), 0.9),
        "robot_orange": mat("sweeper orange", (0.85, 0.24, 0.012), 0.5),
        "rubber": mat("black rubber", (0.02, 0.02, 0.022), 0.8),
        "lid": mat("dark lid plastic", (0.035, 0.035, 0.04), 0.45),
        "sensor": mat("smoked lidar window", (0.01, 0.012, 0.015), 0.15, 0.3),
        "led": mat("status led", (0.6, 0.85, 1.0), 0.3, 0.0, 2.0),
        "brass": mat("contact brass", (0.6, 0.42, 0.12), 0.3, 1.0),
        "magnet": mat("magnet bar", (0.05, 0.05, 0.055), 0.4, 0.6),
        "hole": mat("through hole", (0.006, 0.006, 0.006), 0.9),
        "black_oxide": mat("black oxide steel", (0.06, 0.06, 0.065), 0.5, 0.85),
        "bright_steel": mat("machined steel", (0.34, 0.34, 0.35), 0.5, 0.9),
        "yellow_zinc": mat("yellow zinc plating", (0.48, 0.36, 0.10), 0.52, 0.9),
        "galvanised": mat("galvanised steel", (0.30, 0.31, 0.32), 0.62, 0.8),
        "weld": mat("weld bead", (0.25, 0.22, 0.2), 0.6, 0.8),
        "wall": mat("painted block wall", (0.42, 0.42, 0.40), 0.85),
        "wood": b.pbr("Wood048", (150, 110, 70), 0.6),
        "concrete": b.pbr("Concrete048", (150, 150, 145), 0.25),
        "pegboard": mat("pegboard hardboard", (0.45, 0.32, 0.18), 0.8),
        "steel_dark": mat("dark painted steel", (0.03, 0.035, 0.04), 0.5, 0.3),
        "chrome": mat("chrome handle", (0.8, 0.8, 0.82), 0.15, 1.0),
        "chest_blue": mat("tool chest blue", (0.02, 0.07, 0.25), 0.4),
        "tyre": b.pbr("Rubber004", (30, 30, 30), 1.2),
        "drum_blue": mat("oil drum blue", (0.02, 0.10, 0.30), 0.45, 0.2),
        "vise_blue": mat("vise cast blue", (0.03, 0.12, 0.30), 0.5),
        "bin_blue": mat("parts bin blue", (0.03, 0.10, 0.30), 0.5),
        "toolbox_red": mat("black plastic toolbox", (0.025, 0.025, 0.028), 0.5),
        "tool_steel": mat("tool steel", (0.55, 0.55, 0.57), 0.3, 1.0),
        "handle_grip": mat("tool grip", (0.30, 0.18, 0.02), 0.6),
    }
    coin_top(M["tile"])
    coin_top(M["tile_green"])
    coin_top(M["tile_red"])
    return M


def tile_mat(rec: TaskRecord, M: dict) -> dict:
    """The 10 x 10 interlocking mat; returns the start / end tile objects."""
    plain = Boxes()
    special = {}
    for row in range(G):
        for col in range(G):
            x, y = cell_xy([row, col])
            if [row, col] in (rec.scene["start"], rec.scene["end"]):
                continue
            plain.add((x, y, TILE_T / 2), (TILE, TILE, TILE_T))
    plain.build("interlocking floor tiles", M["tile"])
    for key, m in (("start", M["tile_green"]), ("end", M["tile_red"])):
        x, y = cell_xy(rec.scene[key])
        bx = Boxes()
        bx.add((x, y, TILE_T / 2), (TILE, TILE, TILE_T))
        special[key] = bx.build(f"{key} accent tile", m)
    under = Boxes()
    under.add((0, 0, 0.004), (G, G, 0.008))
    under.build("tile joints", M["joint"])
    # Edge ramps (bevelled border strips) around the mat, normals up.
    w, half = 0.22, G / 2
    verts, faces = [], []
    for ax, ay in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        px, py = -ay, ax  # along the edge
        i = len(verts)
        quad = [(ax * half + px * s * half, ay * half + py * s * half, TILE_T) for s in (-1, 1)]
        quad += [(ax * (half + w) + px * s * (half + w), ay * (half + w) + py * s * (half + w),
                  0.002) for s in (1, -1)]  # fmt: skip
        verts += quad
        (x0, y0, _), (x1, y1, _), (x2, y2, _) = quad[:3]
        up = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) > 0
        faces.append((i, i + 1, i + 2, i + 3) if up else (i + 3, i + 2, i + 1, i))
    mesh_obj("mat edge ramps", verts, faces, M["ramp"])
    return special


def props(M: dict, rng) -> None:  # noqa: ANN001
    """Workshop context in the band north of the mat (5.3 < y < 7.4, outside every cell):
    timber workbench with a bench vise and a pegboard of hand tools against a block wall,
    a stack of tyres, a rolling tool chest; concrete floor around the mat."""
    s = 1 / 0.3  # world units per metre
    wall_y = 7.4
    floor = Boxes()
    floor.add((0, 4, -0.05), (60, 60, 0.1))
    floor.build("garage concrete floor", M["concrete"])
    wall = Boxes()
    wall.add((0, wall_y + 0.15, 2.5 * s / 2), (60, 0.3, 2.5 * s))
    wall.build("back block wall", M["wall"])
    stripe = Boxes()
    stripe.add((0, wall_y - 0.005, 0.5), (60, 0.01, 1.0))
    stripe.build("wall kick stripe", M["steel_dark"])
    j = lambda v: v + rng.uniform(-0.15, 0.15)  # noqa: E731
    # Workbench against the wall.
    bx, depth = j(-0.6), 0.6 * s
    by = wall_y - depth / 2
    top = Boxes()
    top.add((bx, by, 0.9 * s - 0.03 * s), (1.8 * s, depth, 0.06 * s))
    top.build("workbench timber top", M["wood"])
    frame = Boxes()
    for dx in (-0.85, 0.85):
        for dy in (-0.26, 0.26):
            frame.add((bx + dx * s, by + dy * s, 0.42 * s), (0.05 * s, 0.05 * s, 0.84 * s))
    frame.add((bx, by, 0.15 * s), (1.75 * s, depth - 0.05 * s, 0.03 * s))
    frame.build("workbench steel frame and shelf", M["steel_dark"])
    bins = Boxes()
    for k in range(4):
        bins.add((bx - 0.6 * s + k * 0.32 * s, by, 0.24 * s), (0.28 * s, 0.4 * s, 0.15 * s))
    bins.build("parts bins on the shelf", M["bin_blue"])
    vx, vy = bx + 0.55 * s, by - 0.12 * s
    vise = Boxes()
    vise.add((vx, vy, 0.9 * s + 0.07 * s), (0.16 * s, 0.24 * s, 0.14 * s))
    vise.add((vx, vy - 0.15 * s, 0.9 * s + 0.09 * s), (0.2 * s, 0.05 * s, 0.12 * s))
    vise.build("bench vise body", M["vise_blue"])
    b.cyl("vise screw handle", (vx, vy - 0.2 * s, 0.9 * s + 0.07 * s), 0.012 * s, 0.26 * s,
          M["chrome"], axis="X")  # fmt: skip
    b.box("toolbox on bench", (bx - 0.45 * s, by, 0.9 * s + 0.1 * s), (0.5 * s, 0.22 * s,
          0.2 * s), M["toolbox_red"], bevel=0.04)  # fmt: skip
    peg = Boxes()
    peg.add((bx, wall_y - 0.02, 1.55 * s), (1.7 * s, 0.02 * s, 0.9 * s))
    peg.build("pegboard", M["pegboard"])
    tools, grips = Boxes(), Boxes()
    for k in range(10):
        if rng.random() < 0.2:
            continue
        tx = bx - 0.7 * s + k * 0.155 * s
        length = (0.2 + 0.05 * (k % 3)) * s
        tools.add((tx, wall_y - 0.06, 1.6 * s), (0.025 * s, 0.012 * s, length))
        grips.add((tx, wall_y - 0.07, 1.6 * s - length / 2 + 0.05 * s),
                  (0.035 * s, 0.02 * s, 0.1 * s))  # fmt: skip
    tools.build("hanging wrenches and screwdrivers", M["tool_steel"])
    grips.build("tool grips", M["handle_grip"])
    # Stack of tyres (west of the bench).
    tx, ty = j(-5.0), 6.45
    for k in range(3):
        b.torus("stacked tyre", (tx, ty, (0.1 + k * 0.2) * s), 0.215 * s, 0.1 * s, M["tyre"])
        b.cyl("tyre rim", (tx, ty, (0.1 + k * 0.2) * s), 0.18 * s, 0.13 * s, M["tool_steel"])
    # Rolling tool chest (east of the bench).
    kx = j(4.4)
    ky = wall_y - 0.46 * s / 2 - 0.1
    chest = Boxes()
    chest.add((kx, ky, 0.1 * s + 0.45 * s), (0.68 * s, 0.46 * s, 0.9 * s))
    chest.build("rolling tool chest", M["chest_blue"])
    handles = Boxes()
    for k in range(6):
        handles.add((kx, ky - 0.235 * s, (0.22 + k * 0.13) * s), (0.5 * s, 0.02 * s, 0.015 * s))
    handles.build("drawer handles", M["chrome"])
    lid = Boxes()
    lid.add((kx, ky, 1.0 * s + 0.01 * s), (0.7 * s, 0.48 * s, 0.02 * s))
    lid.build("chest top mat", M["rubber"])
    for dx in (-0.28, 0.28):
        for dy in (-0.18, 0.18):
            b.cyl("chest caster", (kx + dx * s, ky + dy * s, 0.05 * s), 0.05 * s, 0.04 * s,
                  M["rubber"], axis="X")  # fmt: skip


# ---------------------------------------------------------------- build
def tile_anchor(x: float, y: float, path: list[tuple], lean: float):  # noqa: ANN201
    """Anchor of an accent tile: a tile corner (inset 0.06) the robot cannot hide on that
    frame, the one nearest the mat centre (keeps it off the frame edge). The robot hides a
    disc of ``ROBOT_R`` about its record position and, seen from the south, its shell top
    (radius ``ROBOT_R - 0.015``) shifted ``lean`` north; a corner needs 0.03 clearance from
    both. A corner lies 0.62 from the tile centre, so one always qualifies. Chosen from the
    record, not from the animation."""
    corners = [(x + sx * 0.44, y + sy * 0.44) for sx in (-1, 1) for sy in (-1, 1)]

    def free(c: tuple, p: tuple) -> bool:
        return (math.dist(c, p) >= ROBOT_R + 0.03
                and math.dist(c, (p[0], p[1] + lean)) >= ROBOT_R - 0.015 + 0.03)  # fmt: skip

    def at(f: int) -> tuple[float, float, float]:
        ok = [c for c in corners if free(c, path[f])]
        cx, cy = min(ok or corners, key=lambda c: (math.hypot(*c), c[1], c[0]))
        return (cx, cy, TILE_T)

    return at


def yaws_of(path: list[tuple[float, float]]) -> list[float]:
    """Heading along the route in world radians (canvas y down): toward the next distinct
    position, else from the previous one; unwrapped (G-45 ``yaws_of``)."""
    yaw, out = 0.0, []
    for i, p in enumerate(path):
        nxt = next((path[j] for j in range(i + 1, len(path)) if math.dist(path[j], p) > 1), None)
        prv = next((path[j] for j in range(i - 1, -1, -1) if math.dist(path[j], p) > 1), None)
        if nxt is not None:
            yaw = math.atan2(-(nxt[1] - p[1]), nxt[0] - p[0])
        elif prv is not None:
            yaw = math.atan2(-(p[1] - prv[1]), p[0] - prv[0])
        out.append(yaw)
    for i in range(1, len(out)):
        while out[i] - out[i - 1] > math.pi:
            out[i] -= 2 * math.pi
        while out[i] - out[i - 1] < -math.pi:
            out[i] += 2 * math.pi
    return out


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the workshop floor for one record."""
    rng = ctx.rng("g12")
    sc = bpy.context.scene
    M = materials(ctx)
    special = tile_mat(rec, M)
    props(M, rng)
    # Frame: every tile and the robot on the outer cells, plus a context band north of
    # the mat (CONTEXT_BAND tiles) where the workshop props stand.
    edge = G / 2 - 0.5 + ROBOT_R
    pts = [Vector((sx * edge, sy * edge, z)) for sx in (-1, 1) for sy in (-1, 1)
           for z in (0.0, TILE_T + ROBOT_TOP)]  # fmt: skip
    pts += [Vector((sx * edge, G / 2 + CONTEXT_BAND, 0.0)) for sx in (-1, 1)]
    tilt = TILT_DEG + rng.uniform(-1.0, 1.0)
    cam, dist = frame_camera(tilt, pts)

    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors: dict = {}
    agent = rec.entity("agent")
    path = [wxy(s["x"], s["y"]) for s in agent.track]
    for key in ("start", "end"):
        x, y = cell_xy(rec.scene[key])
        entity_objects[key] = [special[key]]
        identity_objects[key] = [special[key]]
        anchors[key] = tile_anchor(x, y, path, 0.27 * math.tan(math.radians(tilt)))

    shape = rec.scene["shape"]
    hide_on: dict[str, int] = {}
    for e in rec.entities:
        if e.kind != "reward":
            continue
        x, y = cell_xy(e.attrs["cell"])
        root = empty(f"{PART_NAMES[shape]} {e.id}", (x, y, TILE_T))
        root.rotation_euler = (0, 0, rng.uniform(-0.12, 0.12) if shape == "circle" else 0.0)
        PARTS[shape](root, M)
        entity_objects[e.id] = [root]
        anchors[e.id] = lambda f, q=(x, y, TILE_T + 0.03): q
        vis = [bool(s.get("visible", True)) for s in e.track]
        if False in vis:
            hide_on[e.id] = vis.index(False)
            for ob in [root, *root.children_recursive]:
                for f, hide in ((1, False), (vis.index(False) + 1, True)):
                    ob.hide_render = hide
                    ob.keyframe_insert("hide_render", frame=f)
                    ob.hide_viewport = hide
                    ob.keyframe_insert("hide_viewport", frame=f)

    yaws = yaws_of([(s["x"], s["y"]) for s in agent.track])
    root, shell = robot(M)
    for i, (x, y) in enumerate(path):
        root.location = (x, y, TILE_T)
        root.rotation_euler = (0, 0, yaws[i])
        root.keyframe_insert("location", frame=i + 1)
        root.keyframe_insert("rotation_euler", frame=i + 1)
    entity_objects["agent"] = [root]
    identity_objects["agent"] = shell
    anchors["agent"] = lambda f: (path[f][0], path[f][1], TILE_T + 0.275)
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    jit = 1 + rng.uniform(-0.08, 0.08)
    b.studio("art_studio_2k.hdr", 0.65 * jit)
    b.area("Close-up softbox", (0, 0, 14), 1800 * jit, 14, (0, 0, 0), (1, 0.97, 0.92))
    box = bpy.data.objects["Close-up softbox"]
    box.rotation_euler = (0.0, 0.0, 0.0)
    view = sc.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    bpy.context.view_layer.update()

    gone = {eid: f for eid, f in hide_on.items()}

    def state_key(f: int) -> str:
        x, y = path[f]
        vis = "".join("0" if f >= g else "1" for _, g in sorted(gone.items()))
        return f"{x:.3f},{y:.3f},{yaws[f]:.3f},{vis}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "concept": "workshop magnetic floor sweeper",
            "camera_distance": round(dist, 3),
            "tilt_deg": round(tilt, 3),
            "part_kind": PART_NAMES[shape],
            "identity_entities": list(identity_objects),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
        },
        state_key=state_key,
        identity_objects=identity_objects,
    )
