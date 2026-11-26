"""G-17 training design (new, no bench samples): a delivery robot crossing a paved plaza.

Task: move the agent from the blue start cell to the green end cell along a shortest path
that never enters a cell holding a red block (``adapters/g17.py``; the route is the
generator's BFS, so the robot drives exactly the source's cells at its timing).

Concept choice (plan 6.3: three candidates, physical plausibility first). The source moves
the agent one cell per 5 frames (16 fps), i.e. 3.2 cells/s, and turns it through 90 deg at
cell centres; at >= 0.85 of a cell (24 px floor at 512^2) that is ~3.7 body lengths/s.

1. **Classroom floor robot on a grid mat** (bee-shaped coding toy, red wooden blocks).
   Turns on the spot and steps cell to cell, but such toys creep at ~0.1 m/s, a fifth of
   the source pace, and the sibling family G-14 already uses a classroom coding mat.
   Rejected for speed and for sibling repetition.
2. **Autonomous parking robot moving a car across a 10 x 10 grid of bays.** Rejected: a
   car carrier cannot pivot through 90 deg inside one bay, and a car is not a credible
   "agent" for single-cell steps.
3. **Six-wheeled sidewalk delivery robot on a slab-paved plaza** (chosen). Delivery robots
   skid-steer (pivot without a turning circle), drive themselves and stop on their own; a
   0.56 m robot on 0.75 m slabs covers 2.4 m/s, a brisk walk for a robot built for 1.7 m/s
   (``watch`` item, not a contradiction). Plaza paving is a real 10 x 10 grid; the blue and
   green slabs are painted pick-up / drop-off bays; the obstacles are red concrete block
   seats, which a wheeled robot physically cannot drive through or over (0.38 m tall).

Motion staging: the record's centre track is replayed exactly; the body's heading follows
the direction of travel and pivots through each 90 deg turn over the 4 frames around the
corner (a skid-steer pivot while rolling); the six wheels spin with the distance driven.
The orange mast flag is part of the robot (it is what makes the type recognisable).

Sibling distinction (G-15, the eval's tracked pool cleaner among grey blocks on a pool
deck): outdoor street furniture vs pool deck, wheeled courier vs pool cleaner, red seat
blocks vs grey blocks, overcast daylight vs indoor. Separation rule: compared with the 50
Out-of-Domain cards; nearest are O-52 (street intersection, traffic signals), G-47 (field
tractor route), O-39 (corn maze), G-169 (string lines on a lawn) and O-62 (survey ground).
None uses a plaza, delivery robot or block seats.

Scene: a 10 x 10 field of pale concrete slabs inside a dark granite sett border, set in
the wider plaza paving; behind it a cafe terrace (glazed front, door with box-shrub
planters, awning, two bistro tables with chairs), at the sides a slatted bench, a litter
bin, a row of Sheffield bike stands, two trees in planters and two lamp posts, all behind
or beside the field so no line of sight from the camera to a cell passes through them.
Light: the overcast-sky HDRI plus one large overhead area light centred on the field;
matte paints; Standard view at ``EXPOSURE_EV``.

Geometry: 0.75 m cells (``CELL_M``); source canvas px map to the field by
``(px - 510) / 102`` cells. Camera: perspective at ``ELEVATION`` above the plaza and
``AZIMUTH`` (+-2 deg per clip) right of the front; the look-at point is slid until the
field's projection is centred, then the closest distance keeps the field (robot-body height
included, mast excluded) inside a 3 % margin. Anchors come from record positions through
this geometry: body centre (agent), block top centre (obstacles), and a point 0.42 cell
from the bay centre towards the camera (in y, and in x towards the camera's x) for the blue
and green bays: g17-probe1 put that point on the fixed right-hand side and the robot hid it
on a start bay right of the camera (clip 00000157, anchor 6.1 px off the mask).

Probe history: g17-probe1 (v1) 7/8 (the anchor fault above; the 0.66 m robot also hid most
of its bay); g17-probe2 (v2: 0.56 m robot, camera-side anchors, re-centred camera, black
mast and larger pennant) 8/8; g17-probe3 (v3: cafe terrace, bistro sets and planters
brought into the frame, props closer to the field) on staged ids at the extremes.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import v2_assets as a

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-17"
VERSION = "g17-v3"
CELL_M = 0.75
SRC_CELL, SRC_CENTRE = 102.0, 510.0
SLAB_GAP = 0.012
SLAB_T = 0.06
BORDER = 0.32  # granite sett band around the field
ROBOT_L, ROBOT_W = 0.56, 0.42  # body length (along travel) and width, metres (0.75 cell)
WHEEL_R = 0.075
WHEEL_X = (-0.19, 0.0, 0.19)
BODY_Z0, BODY_H = 0.09, 0.3  # skirt bottom and body height above the slab
LID_H = 0.06
MAST_H = 0.85
MAST_R = 0.015
FLAG = (0.34, 0.22)  # pennant length and height
BLOCK = (0.62, 0.62, 0.38)  # red block seat footprint and height
BAY_INSET = 0.025  # painted bay inset from the slab edge, metres
MARK_ANCHOR = 0.42  # of a cell (0.315 m), clear of the robot's wheels in either heading
ELEVATION, AZIMUTH, LENS = 58.0, 10.0, 60.0
TURN_FRAMES = 4  # pivot spread over this many frames around each corner
EXPOSURE_EV = -1.0
PAINT_SPECULAR = 0.1
AREA_W, AREA_SIZE, AREA_H = 1800.0, 9.0, 11.0
HDRI_STRENGTH = 0.6
PAINT = {
    "start": (36, 84, 196),
    "end": (44, 156, 70),
    "obstacle": (190, 34, 32),
    "agent": (232, 232, 228),
}
PROMPT_RULES = [
    ("The scene shows a 10x10 grid with",
     "A pedestrian plaza is paved as a 10x10 grid of square slabs, with"),
    ("a blue start square (containing an agent)", "a blue start slab (holding a delivery robot)"),
    ("a green end square", "a green end slab"),
    ("multiple red filled rectangles indicating obstacles",
     "multiple red block seats standing on slabs as obstacles"),
    ("Starting from the blue start square, the agent can move to adjacent cells",
     "Starting from the blue start slab, the robot can move to adjacent slabs"),
    ("move the agent to the green end square", "move the robot to the green end slab"),
    ("any cells containing red filled rectangles", "any slabs holding red block seats"),
]  # fmt: skip


# --------------------------------------------------------------------------- geometry
def world_xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> plaza metres (x right, y away from the camera)."""
    return (x - SRC_CENTRE) / SRC_CELL * CELL_M, (SRC_CENTRE - y) / SRC_CELL * CELL_M


def cell_xy(c: list[int] | tuple[int, int]) -> tuple[float, float]:
    """Centre of cell ``(col, row)`` in metres."""
    return (c[0] - 4.5) * CELL_M, (4.5 - c[1]) * CELL_M


def cam_dir(elevation: float, azimuth: float) -> np.ndarray:
    """Unit vector from the target towards the camera (azimuth: right of the front, -y)."""
    el, az = math.radians(elevation), math.radians(azimuth)
    return np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])


def project(pts: np.ndarray, cam: np.ndarray, target: np.ndarray, lens: float) -> np.ndarray:
    """Pinhole projection matching Blender's camera (36 mm horizontal sensor, square frame)."""
    f = target - cam
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0.0, 0.0, 1.0])
    r = r / np.linalg.norm(r)
    u = np.cross(r, f)
    v = pts - cam
    z = v @ f
    k = lens / 18.0
    return np.stack([(1 + (v @ r) / z * k) / 2, (1 - (v @ u) / z * k) / 2, z], -1)


def fit_camera(
    pts: np.ndarray, elevation: float, azimuth: float, lens: float, margin: float = 0.03,
    target: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Closest camera on the (elevation, azimuth) ray that keeps ``pts`` inside the margin.

    The look-at point slides on the ground plane until the points' projected bounding box is
    centred in the frame (a mat or field seen obliquely projects off-centre), then the
    distance is refitted, so the task area fills the frame. Returns (camera, target, dist).
    """
    d = cam_dir(elevation, azimuth)
    t = np.zeros(3) if target is None else np.asarray(target, float).copy()
    k = lens / 18.0
    right = np.array([math.cos(math.radians(azimuth)), math.sin(math.radians(azimuth)), 0.0])
    ahead = np.array([-math.sin(math.radians(azimuth)), math.cos(math.radians(azimuth)), 0.0])
    sin_el = math.sin(math.radians(elevation))
    dist = 200.0
    for _ in range(8):
        lo, hi = 0.05, 200.0
        for _ in range(60):
            mid = (lo + hi) / 2
            p = project(pts, t + mid * d, t, lens)
            inside = bool((p[:, 2] > 0).all() and (p[:, :2] > margin).all())
            inside = inside and bool((p[:, :2] < 1 - margin).all())
            lo, hi = (lo, mid) if inside else (mid, hi)
        dist = hi
        p = project(pts, t + dist * d, t, lens)
        cu = (p[:, 0].min() + p[:, 0].max()) / 2 - 0.5
        cv = (p[:, 1].min() + p[:, 1].max()) / 2 - 0.5
        if abs(cu) < 1e-4 and abs(cv) < 1e-4:
            break
        t = t + right * (cu * 2 * dist / k) - ahead * (cv * 2 * dist / (k * sin_el))
    return t + dist * d, t, dist  # fmt: skip


def fit_points() -> np.ndarray:
    """Field corners at slab level and at robot-body height (the mast may leave the frame)."""
    h = 5 * CELL_M + 0.02
    top = BODY_Z0 + BODY_H + LID_H
    return np.array([[sx * h, sy * h, z] for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, top)])


def mark_anchor_xy(c: list[int], cam_x: float) -> tuple[float, float]:
    """A point of a painted bay that the robot standing on it never hides: the bay corner on
    the camera's side (towards the camera in y, and in x towards the camera's x)."""
    x, y = cell_xy(c)
    sx = 1.0 if cam_x >= x else -1.0
    return x + sx * MARK_ANCHOR * CELL_M, y - MARK_ANCHOR * CELL_M


def headings(track: list[dict]) -> list[float]:
    """Body yaw (radians, 0 = +x) per frame: travel direction, pivoting around corners."""
    pts = [world_xy(s["x"], s["y"]) for s in track]
    n = len(pts)
    raw: list[float | None] = [None] * n
    for f in range(n - 1):
        dx, dy = pts[f + 1][0] - pts[f][0], pts[f + 1][1] - pts[f][1]
        if math.hypot(dx, dy) > 1e-9:
            raw[f] = math.atan2(dy, dx)
    known = [f for f in range(n) if raw[f] is not None]
    if not known:
        return [0.0] * n
    for f in range(n):  # holds take the nearest travel direction
        if raw[f] is None:
            raw[f] = raw[min(known, key=lambda k: (abs(k - f), k))]
    unwrapped = [raw[0]]
    for v in raw[1:]:
        d = (v - unwrapped[-1] + math.pi) % (2 * math.pi) - math.pi
        unwrapped.append(unwrapped[-1] + d)
    half = TURN_FRAMES // 2
    out = []
    for f in range(n):
        win = unwrapped[max(0, f - half) : f + half + 1]
        out.append(sum(win) / len(win))
    return out


def wheel_angles(track: list[dict]) -> list[float]:
    """Cumulative wheel rotation (radians) from the distance driven."""
    pts = [world_xy(s["x"], s["y"]) for s in track]
    out, acc = [0.0], 0.0
    for p0, p1 in zip(pts, pts[1:]):
        acc += math.dist(p0, p1) / WHEEL_R
        out.append(acc)
    return out


# --------------------------------------------------------------------------- materials
def paint(name: str, rgb: tuple[int, int, int], rough: float = 0.65) -> bpy.types.Material:
    """A matte, low-specular paint (colour identity reads as albedo under Standard view)."""
    m = b.mat(name, rgb, rough)
    m.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = (
        PAINT_SPECULAR
    )
    return m


def boxes_mesh(name: str, boxes: list[tuple], material: bpy.types.Material) -> bpy.types.Object:
    """Many axis-aligned boxes ``(cx, cy, cz, sx, sy, sz)`` as one mesh object."""
    verts, faces = [], []
    for cx, cy, cz, sx, sy, sz in boxes:
        o = len(verts)
        for dz in (-0.5, 0.5):
            for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
                verts.append((cx + dx * sx, cy + dy * sy, cz + dz * sz))
        faces += [(o, o + 3, o + 2, o + 1), (o + 4, o + 5, o + 6, o + 7),
                  (o, o + 1, o + 5, o + 4), (o + 1, o + 2, o + 6, o + 5),
                  (o + 2, o + 3, o + 7, o + 6), (o + 3, o, o + 4, o + 7)]  # fmt: skip
    ob = b.mesh(name, verts, faces, material)
    bev = ob.modifiers.new("Arrised slab edges", "BEVEL")
    bev.width, bev.segments = 0.006, 2
    return ob


# --------------------------------------------------------------------------- objects
def delivery_robot(m: dict) -> tuple[bpy.types.Object, bpy.types.Object, list]:
    """Six-wheeled sidewalk delivery robot; local +x is forward. Returns (root, body, wheels)."""
    root = b.root("Delivery robot")
    shell = paint("Delivery robot shell", PAINT["agent"], 0.45)
    dark = b.mat("Robot skirt grey", (52, 56, 60), 0.6)
    body = a.rounded("Delivery robot body", (0, 0, BODY_Z0 + 0.04 + BODY_H / 2),
                     (ROBOT_L, ROBOT_W, BODY_H - 0.08), shell, root, radius=0.06,
                     edge=0.01)  # fmt: skip
    b.box("Robot lower chassis", (0, 0, BODY_Z0 + 0.05), (ROBOT_L * 1.02, ROBOT_W * 1.02, 0.1),
          dark, root, bevel=0.02)  # fmt: skip
    b.box("Lid status light strip", (ROBOT_L * 0.25, 0, BODY_Z0 + BODY_H + LID_H - 0.006),
          (0.02, ROBOT_W * 0.5, 0.008), b.mat("Status light strip", (190, 225, 255), 0.3,
          emission=2.0), root, bevel=0.002)  # fmt: skip
    b.box("Cargo lid", (0, 0, BODY_Z0 + BODY_H + LID_H / 2 - 0.01),
          (ROBOT_L * 0.94, ROBOT_W * 0.94, LID_H), shell, root, bevel=0.025)  # fmt: skip
    b.box("Lid seam", (0, 0, BODY_Z0 + BODY_H - 0.012), (ROBOT_L * 0.95, ROBOT_W * 0.95, 0.008),
          dark, root, bevel=0)  # fmt: skip
    visor = b.mat("Sensor visor", (22, 24, 28), 0.15)
    b.box("Front sensor visor", (ROBOT_L / 2 + 0.004, 0, BODY_Z0 + BODY_H * 0.62),
          (0.012, ROBOT_W * 0.78, 0.07), visor, root, bevel=0.01)  # fmt: skip
    lamp = b.mat("Robot headlight", (255, 248, 232), 0.2, emission=4.0)
    for s in (-1, 1):
        b.cyl("Robot headlight", (ROBOT_L / 2 + 0.008, s * ROBOT_W * 0.3, BODY_Z0 + BODY_H * 0.36),
              0.022, 0.01, lamp, root, axis="X")  # fmt: skip
    b.cyl("Robot camera lens", (ROBOT_L / 2 + 0.012, 0, BODY_Z0 + BODY_H * 0.62), 0.014, 0.01,
          m["glass"], root, axis="X")  # fmt: skip
    b.box("Rear light bar", (-ROBOT_L / 2 - 0.004, 0, BODY_Z0 + BODY_H * 0.62),
          (0.01, ROBOT_W * 0.5, 0.025), b.mat("Rear light", (250, 180, 90), 0.3, emission=1.5),
          root, bevel=0.004)  # fmt: skip
    # Flag mast at the rear-left corner.
    mx, my = -ROBOT_L / 2 + 0.06, ROBOT_W / 2 - 0.06
    top = BODY_Z0 + BODY_H + LID_H
    b.cyl("Flag mast", (mx, my, top + MAST_H / 2), MAST_R, MAST_H, m["black_ptd"], root)
    fl, fh = FLAG
    zt = top + MAST_H - 0.01
    flag = b.mesh("Safety pennant", [(mx, my, zt), (mx, my, zt - fh), (mx - fl, my, zt - fh / 2)],
                  [(0, 1, 2)], b.mat("Safety pennant fabric", (236, 118, 34), 0.8),
                  root)  # fmt: skip
    flag.data.polygons[0].use_smooth = False
    sol = flag.modifiers.new("Pennant thickness", "SOLIDIFY")
    sol.thickness = 0.006
    wheels = []
    tyre = b.mat("Wheel tyre", (30, 30, 32), 0.85, noise=0.2)
    hub = b.mat("Wheel hub", (150, 154, 158), 0.4, 0.6)
    for x in WHEEL_X:
        for s in (-1, 1):
            w = b.root("Robot wheel", (x, s * (ROBOT_W / 2 + 0.01), WHEEL_R), root)
            b.cyl("Wheel tyre", (0, 0, 0), WHEEL_R, 0.055, tyre, w, axis="Y")
            b.cyl("Wheel hub", (0, s * 0.03, 0), WHEEL_R * 0.55, 0.012, hub, w, axis="Y")
            for k in range(5):  # hub spokes make the spin visible
                ang = k * 2 * math.pi / 5
                sp = b.box("Wheel spoke", (WHEEL_R * 0.3 * math.cos(ang), s * 0.037,
                           WHEEL_R * 0.3 * math.sin(ang)), (WHEEL_R * 0.5, 0.006, 0.012), dark,
                           w, bevel=0)  # fmt: skip
                sp.rotation_euler.y = -ang
            w.rotation_mode = "XYZ"
            wheels.append(w)
    return root, body, wheels


def block_seat(name: str, x: float, y: float, red: bpy.types.Material, m: dict) -> list:
    """Red concrete block seat with a timber top board; returns its objects."""
    w, d, h = BLOCK
    board = 0.025
    body = b.box(f"{name} red concrete", (x, y, (h - board) / 2), (w, d, h - board), red,
                 bevel=0.02)  # fmt: skip
    wood = a.wood("Seat board timber", (150, 104, 62), (2, 10, 2), 0.6)
    top = b.box(f"{name} timber board", (x, y, h - board / 2), (w * 0.5, d * 0.36, board), wood,
                bevel=0.004)  # fmt: skip
    plates = [b.box(f"{name} fixing plate", (x + s * w * 0.21, y, h + 0.002),
                    (0.03, d * 0.3, 0.004), m["steel"], bevel=0.001) for s in (-1, 1)]  # fmt: skip
    return [body, top, *plates]


def plaza(m: dict, rec: TaskRecord) -> tuple[dict, dict]:
    """Field slabs, painted bays, granite border, outer paving, block seats.

    Returns ({entity id: [objects]}, {entity id: [identity parts]}).
    """
    half = 5 * CELL_M
    special = {tuple(rec.scene["start"]), tuple(rec.scene["end"])}
    slab = b.pbr("Concrete034", (176, 174, 166), 1.6)
    boxes = []
    for c in range(10):
        for r in range(10):
            if (c, r) in special:
                continue
            x, y = cell_xy((c, r))
            boxes.append((x, y, -SLAB_T / 2, CELL_M - SLAB_GAP, CELL_M - SLAB_GAP, SLAB_T))
    boxes_mesh("Plaza concrete slabs", boxes, slab)
    joint = b.mat("Slab joint sand", (96, 92, 84), 0.95, noise=0.4)
    b.box("Joint bedding", (0, 0, -0.013), (2 * half, 2 * half, 0.01), joint, bevel=0)
    granite = b.mat("Granite setts", (66, 68, 72), 0.7, noise=0.5)
    setts = []
    n = int(2 * (half + BORDER) / 0.16)
    for i in range(n):
        t = -half - BORDER + (i + 0.5) * 2 * (half + BORDER) / n
        for s in (-1, 1):
            setts.append((t, s * (half + BORDER / 2), -0.03, 0.15, BORDER - 0.02, 0.06))
            if abs(t) < half:
                setts.append((s * (half + BORDER / 2), t, -0.03, BORDER - 0.02, 0.15, 0.06))
    boxes_mesh("Granite sett border", setts, granite)
    outer = b.pbr("PavingStones037", (150, 140, 128), 0.8)
    b.box("Plaza paving", (0, 6.0, -0.035), (40, 40, 0.05), outer, bevel=0)
    objs: dict[str, list] = {}
    ident: dict[str, list] = {}
    for eid, key in (("start", "start"), ("end", "end")):
        c = rec.scene[eid]
        x, y = cell_xy(c)
        base = b.box(f"Bay slab {eid}", (x, y, -SLAB_T / 2), (CELL_M - SLAB_GAP,
                     CELL_M - SLAB_GAP, SLAB_T), slab, bevel=0.006)  # fmt: skip
        side = CELL_M - 2 * BAY_INSET
        bay = b.box(f"Painted bay {eid}", (x, y, 0.0008), (side, side, 0.0016),
                    paint(f"Bay paint {key}", PAINT[key], 0.75), bevel=0)  # fmt: skip
        objs[eid] = [bay]
        base.name = f"Bay slab {eid}"
    red = paint("Block seat red", PAINT["obstacle"], 0.7)
    for e in rec.entities:
        if e.kind != "obstacle":
            continue
        x, y = cell_xy(e.attrs["cell"])
        parts = block_seat(f"Block seat {e.id}", x, y, red, m)
        objs[e.id] = parts
        ident[e.id] = [parts[0]]
    return objs, ident


def surroundings(m: dict, rng) -> list[str]:
    """Cafe front behind the field; bench, bike rack, bin, trees and lamps beside it."""
    half = 5 * CELL_M + BORDER
    names = []
    # Cafe front 1.4 m behind the field: its glazing, door and awning fill the top of frame.
    fy = half + 1.4
    render = a.surface("Cafe facade render", (214, 206, 190), 0.9, 25, 0.05)
    b.box("Cafe facade", (0, fy + 0.2, 2.0), (16, 0.4, 4.2), render, bevel=0)
    glass = b.mat("Shop glazing", (58, 64, 62), 0.08, 0.2, emission=0.15)
    frame = b.mat("Shopfront frame", (46, 50, 54), 0.4, 0.6)
    for x in (-4.6, -1.6, 2.4, 5.4):
        b.box("Shop window", (x, fy - 0.01, 1.45), (2.4, 0.04, 2.1), glass, bevel=0)
        b.box("Shop window frame", (x, fy - 0.03, 2.53), (2.5, 0.06, 0.08), frame, bevel=0.005)
        b.box("Shop window frame", (x, fy - 0.03, 0.37), (2.5, 0.06, 0.08), frame, bevel=0.005)
    b.box("Cafe door", (0.4, fy - 0.01, 1.2), (1.0, 0.05, 2.3), frame, bevel=0.01)
    b.box("Cafe door glass", (0.4, fy - 0.04, 1.35), (0.8, 0.02, 1.7), glass, bevel=0)
    canvas = b.mat("Awning canvas", (196, 186, 162), 0.85, noise=0.3)
    aw = b.box("Cafe awning", (0, fy - 0.5, 2.9), (14, 1.0, 0.05), canvas, bevel=0.01)
    aw.rotation_euler.x = math.radians(-14)
    b.box("Blank fascia board", (0, fy - 0.02, 3.35), (6, 0.04, 0.5), frame, bevel=0.01)
    names.append("cafe_front")
    # Bistro sets on the cafe terrace between the facade and the field (behind the field).
    metal = b.mat("Bistro steel", (60, 64, 68), 0.45, 0.6)
    top_mat = a.wood("Bistro table top", (160, 120, 80), (3, 3, 0.4), 0.55)
    for x in (-2.6, 2.9):
        y = half + 0.7
        b.cyl("Bistro table top", (x, y, 0.74), 0.32, 0.03, top_mat)
        b.cyl("Bistro table column", (x, y, 0.37), 0.03, 0.72, metal)
        b.cyl("Bistro table foot", (x, y, 0.015), 0.22, 0.03, metal)
        for sx in (-1, 1):
            cx = x + sx * 0.55
            b.box("Bistro chair seat", (cx, y, 0.45), (0.4, 0.4, 0.03), metal, bevel=0.01)
            b.box("Bistro chair back", (cx + sx * 0.19, y, 0.68), (0.03, 0.38, 0.42), metal,
                  bevel=0.01)  # fmt: skip
            for lx in (-0.17, 0.17):
                for ly in (-0.17, 0.17):
                    b.cyl("Bistro chair leg", (cx + lx, y + ly, 0.22), 0.012, 0.44, metal)
    shrub = a.surface("Box shrub", (70, 96, 54), 0.85, 40, 0.3)
    for x in (-0.6, 1.4):
        b.box("Door planter", (x, fy - 0.35, 0.3), (0.5, 0.5, 0.6), m["black_ptd"], bevel=0.02)
        b.sphere("Door planter shrub", (x, fy - 0.35, 0.82), 0.3, shrub, scale=(1, 1, 0.9))
    names.append("bistro_terrace")
    # Two trees in round planters at the back corners of the field.
    bark = b.mat("Tree bark", (82, 66, 52), 0.9, noise=0.6)
    leaves = a.surface("Tree canopy", (78, 104, 58), 0.8, 30, 0.2)
    for sx in (-1, 1):
        x, y = sx * (half + 1.6), half + 0.7
        b.lathe("Tree planter", [(0.0, 0.0), (0.0, 0.62), (0.5, 0.62), (0.5, 0.55),
                                  (0.45, 0.55)], m["pale"], center=(x, y, 0))  # fmt: skip
        b.cyl("Tree trunk", (x, y, 1.5), 0.08, 2.1, bark)
        for k in range(5):
            ang = k * 1.26 + rng.uniform(-0.2, 0.2)
            b.sphere("Tree canopy", (x + 0.45 * math.cos(ang), y + 0.45 * math.sin(ang),
                     2.9 + 0.25 * (k % 2)), 0.75, leaves, scale=(1, 1, 0.8))  # fmt: skip
    names.append("trees")
    # Lamp posts at the back corners, outside the trees.
    post = b.mat("Lamp post paint", (44, 48, 52), 0.5, 0.4)
    for sx in (-1, 1):
        x, y = sx * (half + 2.6), half + 1.0
        b.cyl("Lamp post", (x, y, 2.2), 0.06, 4.4, post)
        b.box("Lamp head", (x - sx * 0.3, y, 4.35), (0.7, 0.22, 0.1), post, bevel=0.02)
    names.append("lamp_posts")
    # Slatted bench beside the left of the field, facing it.
    bench = b.root("Slatted bench", (-half - 0.6, 0.6, 0))
    bench.rotation_euler.z = math.radians(90)
    slat = a.wood("Bench slats", (142, 98, 58), (2, 12, 2), 0.6)
    for k in range(4):
        b.box("Bench slat", (0, -0.2 + 0.13 * k, 0.45), (1.8, 0.1, 0.035), slat, bench, bevel=0.005)
    for k in range(2):
        b.box("Bench back slat", (0, 0.26, 0.62 + 0.14 * k), (1.8, 0.035, 0.1), slat, bench,
              bevel=0.005)  # fmt: skip
    for sx in (-0.75, 0.75):
        b.box("Bench leg frame", (sx, 0.0, 0.22), (0.06, 0.55, 0.44), post, bench, bevel=0.01)
    names.append("bench")
    # Bike rack (Sheffield stands) to the right of the field, near the back.
    for k in range(3):
        x, y = half + 0.5, half - 0.6 - 0.8 * k
        hoop = [(x, y - 0.35, 0.0), (x, y - 0.35, 0.75), (x, y - 0.25, 0.85),
                (x, y + 0.25, 0.85), (x, y + 0.35, 0.75), (x, y + 0.35, 0.0)]
        b.tube("Sheffield bike stand", hoop, 0.03, m["steel"])
    names.append("bike_rack")
    # Litter bin on the left, behind the bench.
    b.lathe("Litter bin", [(0.0, 0.0), (0.0, 0.26), (0.9, 0.28), (0.95, 0.3), (0.97, 0.0)],
            post, center=(-half - 0.9, half - 0.4, 0))  # fmt: skip
    names.append("litter_bin")
    return names


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import stage as st

    rng = ctx.rng("g17")
    m = st.mats()
    objs, ident = plaza(m, rec)
    prop_names = surroundings(m, rng)
    robot, body, wheels = delivery_robot(m)
    track = rec.entity("agent").track
    yaw = headings(track)
    spin = wheel_angles(track)
    for f, s in enumerate(track):
        x, y = world_xy(s["x"], s["y"])
        robot.location = (x, y, 0.0)
        robot.rotation_euler = (0.0, 0.0, yaw[f])
        robot.keyframe_insert("location", frame=f + 1)
        robot.keyframe_insert("rotation_euler", frame=f + 1)
        for w in wheels:
            w.rotation_euler = (0.0, spin[f], 0.0)
            w.keyframe_insert("rotation_euler", frame=f + 1)
    for ob in [robot, *wheels]:
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"

    # Overcast daylight: sky HDRI plus one large area light centred over the field.
    world = bpy.data.worlds.new("Plaza sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = HDRI_STRENGTH * (1 + rng.uniform(-0.1, 0.1))
    hdri = ctx.assets / "hdri" / "farmland_overcast_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    light = bpy.data.lights.new("Overhead softbox", "AREA")
    light.shape, light.size = "SQUARE", AREA_SIZE
    light.energy = AREA_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.99, 0.97)
    lob = bpy.data.objects.new("Overhead softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = (0.0, 0.0, AREA_H)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    az = AZIMUTH + rng.uniform(-2.0, 2.0)
    cam_pos, target, dist = fit_camera(fit_points(), ELEVATION, az, LENS)
    cam = b.camera(tuple(cam_pos), tuple(target), LENS)
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start, cam.data.clip_end = 0.1, 200.0
    bpy.context.view_layer.update()

    body_z = BODY_Z0 + BODY_H / 2

    def robot_anchor(f: int) -> tuple[float, float, float]:
        x, y = world_xy(track[f]["x"], track[f]["y"])
        return (x, y, body_z)

    anchors = {"agent": robot_anchor}
    for eid in ("start", "end"):
        ax, ay = mark_anchor_xy(rec.scene[eid], float(cam_pos[0]))
        anchors[eid] = lambda f, ax=ax, ay=ay: (ax, ay, 0.002)
    for e in rec.entities:
        if e.kind == "obstacle":
            x, y = cell_xy(e.attrs["cell"])
            anchors[e.id] = lambda f, x=x, y=y: (x, y, BLOCK[2])
    entity_objects = {"agent": [robot], **objs}

    def key(f: int) -> str:
        s = track[f]
        return f"{s['x']:.2f},{s['y']:.2f},{yaw[f]:.4f},{spin[f]:.3f}"

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": [body], **ident},
        audit={
            "identity_entities": sorted(entity_objects),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": {k: list(v) for k, v in PAINT.items()},
            "camera": {"elevation": ELEVATION, "azimuth": round(az, 3), "lens": LENS,
                       "target": [round(float(v), 4) for v in target],
                       "distance": round(float(dist), 3)},  # fmt: skip
            "cell_m": CELL_M,
            "props": prop_names,
        },
        state_key=key,
    )
