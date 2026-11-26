"""G-14 training design (new, no bench samples): a robot ball on a classroom coding mat.

Task: a purple agent leaves the green start cell, visits the blue, yellow and orange cells
in the order the prompt names, then stops on the red end cell (``adapters/g14.py``).

Concept choice (plan 6.3: three candidates, physical plausibility first). The source moves
the agent at a constant 4-8 cells per second (k = 2 frames per cell for most clips) and
turns it through 90 degrees on the spot at cell centres; the agent must fill >= 0.8 of a
cell to stay legible at 512^2, so it moves 4-10 of its own diameters per second.

1. **Robot vacuum on a tiled kitchen floor** (coloured accent tiles, purple round cleaner).
   Round, purple-able, turns on the spot. Rejected: a cleaner fills a 40 cm floor tile,
   so the source speed is 1.6-3.2 m/s, 5-10x what a robot vacuum can do; it would read as
   a toy being dragged, not a cleaner.
2. **Self-moving draughts piece on a 10 x 10 automated board** (magnet carriage under the
   board). Rejected: the board's light/dark checker fights the five cell colours, and
   coloured markers on squares would be driven over or knocked by the piece.
3. **Robot ball on a printed coding mat** (chosen). Classroom coding robots are sold with
   exactly this grid: printed squares the children program a ball to visit in a given
   order. An 8.1 cm robotic ball on 9 cm squares moves 0.36-0.72 m/s, inside the 2 m/s these
   balls reach; it is round from every view (the v8 "purple circular agent"), it rolls in
   any direction so a 90 deg change of heading needs no turning circle, it is supported by
   the mat, driven by its internal motor and stops itself. The shell rolls without slipping
   (rotation integrated from the record track), so the grip band, LED window and charging
   contacts tumble with the travel.

Sibling distinction (G-13, hospital courier robot on painted floor pads): different object
class (rolling ball vs wheeled box robot), scale (tabletop vs room), setting (classroom
activity table vs hospital service room) and marks (printed mat squares vs floor pads).
Separation rule: checked against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``);
the nearest are O-27 (air-hockey puck to marked targets on a workshop bench), G-222
(rubber balls on a workshop bench), O-39 / G-47 (corn-maze walker, field tractor) and the
O-62 ball drop. None uses a classroom table, a coding mat or a robot ball.

Scene: two classroom tables pushed against a pin-board wall; the vinyl coding mat (bound
edge, printed grid, five printed squares) in the middle; around it an empty charging
cradle, a tablet in a rubber case, a face-down deck of coding cards, a pencil pot and a
steel bottle (all neutral colours so no prop competes with a task colour); a low cubby
shelf and a window beyond. One ceiling-panel softbox centred over the mat, the art-studio
HDRI at low strength, matte paints, Standard view at ``EXPOSURE_EV`` (port lessons: AgX
and side lights split one paint into two).

Geometry: 9 cm cells (``CELL_M``); source canvas px map to the mat by ``(px - 510) / 102``
cells (the source lattice is 10 x 102 px). Camera: perspective, ``ELEVATION`` above the
table, ``AZIMUTH`` (+-2 deg per clip) to the right of the front; ``fit_camera`` slides the
look-at point until the mat's projection is centred and then takes the closest distance
that keeps the mat (and a ball on its corner cells) inside a 3 % margin. Probe g14-probe1
fitted about the mat centre and left the oblique mat off-centre with 10-14 % margins;
re-centring raised the smallest ball span from ~27.6 to ~30.8 px (24 px floor). Anchors are
record positions mapped through this geometry, never read back from the animation: the
ball centre for the agent and, for each printed square, a point ``MARK_ANCHOR`` of a cell
from its centre towards the camera (in y, and in x towards the camera's x), whose line of
sight clears a ball standing on the square by >= 1 cm (tested on all 100 cells).

Probe history: g14-probe1 (v1) 8/8; g14-probe2 (v2: re-centred camera, a key frame at
every cell centre) 8/8; g14-probe3 (v3: light grip band so the ball reads as a robot
ball and its roll is visible) on staged ids at the parameter extremes.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import v2_assets as a
from mathutils import Quaternion, Vector

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-14"
VERSION = "g14-v3"
CELL_M = 0.09  # world metres per source cell
SRC_CELL, SRC_CENTRE = 102.0, 510.0  # source lattice: 10 x 102 px, centred at 510
BALL_R = 0.0405  # 8.1 cm robotic ball (0.9 of a cell; 0.83 spanned 23.6 px, under 24)
MAT_HALF = 0.47  # 0.9 m printed grid plus a 2 cm bound border
MAT_T = 0.002
INK_T = 0.0003
LINE_W = 0.003
SQUARE = 0.9  # printed square side, of a cell (the source insets 2 px of 102)
MARK_ANCHOR = 0.36  # square anchor: this far (of a cell) from the centre towards the camera
ELEVATION, AZIMUTH, LENS = 52.0, 10.0, 60.0  # degrees, degrees, mm (36 mm sensor)
FIT_PAD = 0.0  # metres of table kept in view around the mat (span floor binds)
EXPOSURE_EV = -1.0
PAINT_SPECULAR = 0.1
SOFTBOX_W, SOFTBOX_H = 40.0, 1.5  # watts, height above the table
HDRI_STRENGTH = 0.3
# Matte printed inks / shell paint. Names follow the record; values are natural paints.
PAINT = {
    "start": (44, 152, 66),
    "end": (196, 36, 34),
    "blue": (34, 78, 196),
    "yellow": (226, 186, 30),
    "orange": (226, 112, 24),
    "agent": (104, 44, 150),
}
TABLE = (1.56, 1.24)  # two pushed-together classroom tables, back edge at the wall
PROMPT_RULES = [
    ("The scene shows a 10x10 grid with",
     "A coding mat on a classroom table is printed with a 10x10 grid of squares, with"),
    ("green start point", "green start square"),
    ("red end point", "red end square"),
    ("colored cells", "colored squares"),
    ("A purple circular agent", "A purple robot ball"),
    ("The agent can move to adjacent cells", "The robot ball can roll to adjacent squares"),
    ("The agent", "The robot ball"),
    ("the agent", "the robot ball"),
]  # fmt: skip


# --------------------------------------------------------------------------- geometry
def world_xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> mat-plane metres (x right, y away from the camera)."""
    return (x - SRC_CENTRE) / SRC_CELL * CELL_M, (SRC_CENTRE - y) / SRC_CELL * CELL_M


def cell_xy(c: list[int] | tuple[int, int]) -> tuple[float, float]:
    """Centre of cell ``(col, row)`` in metres."""
    return (c[0] - 4.5) * CELL_M, (4.5 - c[1]) * CELL_M


def cam_dir(elevation: float, azimuth: float) -> np.ndarray:
    """Unit vector from the target towards the camera (azimuth: right of the front, -y)."""
    el, az = math.radians(elevation), math.radians(azimuth)
    return np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])


def project(pts: np.ndarray, cam: np.ndarray, target: np.ndarray, lens: float) -> np.ndarray:
    """Pinhole projection matching Blender's camera (36 mm horizontal sensor, square frame).

    Returns ``(u, v, depth)`` with u, v in [0, 1] (v down).
    """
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
    dist = 50.0
    for _ in range(8):
        lo, hi = 0.05, 50.0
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
    """Mat corners (with a table border) at the mat plane and at ball-top height."""
    h = MAT_HALF + FIT_PAD
    return np.array(
        [[sx * h, sy * h, z] for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, 2 * BALL_R)]
    )


def mark_anchor_xy(c: list[int], cam_x: float) -> tuple[float, float]:
    """A point of a printed square that the ball standing on it never hides: the square's
    corner on the camera's side (towards the camera in y, and in x towards its x)."""
    x, y = cell_xy(c)
    sx = 1.0 if cam_x >= x else -1.0
    return x + sx * MARK_ANCHOR * CELL_M, y - MARK_ANCHOR * CELL_M


def roll(track: list[dict]) -> list[tuple[float, float, float, float]]:
    """Rolling-without-slipping orientation (w, x, y, z) of the ball on every frame."""
    q = Quaternion((1.0, 0.0, 0.0, 0.0))
    out = [tuple(q)]
    for s0, s1 in zip(track, track[1:]):
        x0, y0 = world_xy(s0["x"], s0["y"])
        x1, y1 = world_xy(s1["x"], s1["y"])
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist > 1e-9:
            q = Quaternion(Vector((-dy / dist, dx / dist, 0.0)), dist / BALL_R) @ q
            q.normalize()
        out.append(tuple(q))
    return out


# --------------------------------------------------------------------------- materials
def paint(name: str, rgb: tuple[int, int, int], rough: float = 0.62) -> bpy.types.Material:
    """A matte, low-specular paint (colour identity reads as albedo under Standard view)."""
    m = b.mat(name, rgb, rough)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = PAINT_SPECULAR
    return m


# --------------------------------------------------------------------------- objects
def robot_ball(m: dict) -> tuple[bpy.types.Object, bpy.types.Object]:
    """A coding robot ball: matte shell, rubber grip band, LED window, charging contacts.

    Returns (root, shell). Root origin is the ball centre.
    """
    root = b.root("Robot ball")
    shell = b.sphere("Robot ball shell", (0, 0, 0), BALL_R, paint("Robot ball shell paint",
                     PAINT["agent"], 0.5), root)  # fmt: skip
    shell.data.polygons.foreach_set("use_smooth", [True] * len(shell.data.polygons))
    sub = shell.modifiers.new("Smooth shell", "SUBSURF")
    sub.levels = sub.render_levels = 2
    band = b.torus("Robot ball grip band", (0, 0, 0), BALL_R * 0.985, BALL_R * 0.1,
                   b.mat("Grip band rubber", (196, 198, 204), 0.7), root)  # fmt: skip
    band.rotation_euler = (math.radians(60), math.radians(25), 0.0)  # tumbles in any roll
    led = b.sphere("Robot ball LED window", (0, -BALL_R * 0.93, BALL_R * 0.33), BALL_R * 0.17,
                   b.mat("LED window", (200, 225, 255), 0.2, emission=3.0), root)  # fmt: skip
    led.scale = (1.0, 0.45, 1.0)
    for sx in (-1, 1):
        b.cyl("Charging contact", (sx * BALL_R * 0.18, 0, -BALL_R * 0.985), BALL_R * 0.09,
              0.0012, m["chrome"], root)  # fmt: skip
    ring = b.torus("Moulded logo ring", (0, 0, BALL_R * 0.99), BALL_R * 0.22, BALL_R * 0.035,
                   paint("Logo ring paint", (150, 112, 190), 0.4), root)  # fmt: skip
    ring.scale = (1, 1, 0.4)
    return root, shell


def coding_mat(m: dict, rec: TaskRecord) -> dict[str, bpy.types.Object]:
    """Vinyl mat with a printed 10 x 10 grid and the record's five squares."""
    vinyl = a.surface("Coding mat vinyl", (232, 232, 226), 0.62, 140, 0.04)
    b.box("Coding mat", (0, 0, MAT_T / 2), (2 * MAT_HALF, 2 * MAT_HALF, MAT_T), vinyl,
          bevel=0.0008)  # fmt: skip
    binding = b.mat("Mat edge binding", (64, 66, 70), 0.75, noise=0.2)
    w = 0.012
    for s in (-1, 1):
        b.box("Mat bound edge", (0, s * (MAT_HALF - w / 2), MAT_T + 0.0004),
              (2 * MAT_HALF, w, 0.0008), binding, bevel=0)  # fmt: skip
        b.box("Mat bound edge", (s * (MAT_HALF - w / 2), 0, MAT_T + 0.0004),
              (w, 2 * MAT_HALF - 2 * w, 0.0008), binding, bevel=0)  # fmt: skip
    ink = b.mat("Printed grid ink", (96, 98, 102), 0.7)
    span = 10 * CELL_M
    z = MAT_T + INK_T / 2
    for i in range(11):
        o = (i - 5) * CELL_M
        b.box("Printed grid line", (o, 0, z), (LINE_W, span + LINE_W, INK_T), ink, bevel=0)
        b.box("Printed grid line", (0, o, z), (span + LINE_W, LINE_W, INK_T), ink, bevel=0)
    out = {}
    side = SQUARE * CELL_M
    for e in rec.entities:
        if e.role != "marker":
            continue
        key = e.attrs.get("color_name") or e.id
        x, y = cell_xy(e.attrs["cell"])
        out[e.id] = b.box(f"Printed square {e.id}", (x, y, MAT_T + 1.6 * INK_T),
                          (side, side, INK_T), paint(f"Printed ink {key}", PAINT[key], 0.7),
                          bevel=0)  # fmt: skip
    return out


def table(m: dict) -> None:
    """Two classroom tables pushed together: laminate tops, edge banding, steel frames."""
    w, d = TABLE
    top = a.surface("Table laminate", (214, 204, 186), 0.55, 30, 0.03)
    edge = b.mat("Table edge banding", (88, 92, 98), 0.5)
    steel = b.mat("Table frame grey", (120, 124, 128), 0.45, 0.6)
    for k, x0 in enumerate((-w / 4, w / 4)):
        b.box("Classroom table top", (x0, 0, -0.012), (w / 2 - 0.002, d, 0.024), top, bevel=0.004)
        for s in (-1, 1):
            b.box("Table edge banding", (x0, s * d / 2, -0.012), (w / 2, 0.004, 0.026), edge,
                  bevel=0.001)  # fmt: skip
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl("Table leg", (x0 + sx * (w / 4 - 0.06), sy * (d / 2 - 0.06), -0.37),
                      0.018, 0.69, steel)  # fmt: skip
        b.box("Table apron", (x0, -d / 2 + 0.05, -0.06), (w / 2 - 0.1, 0.02, 0.06), steel,
              bevel=0.003)  # fmt: skip


def room(m: dict) -> None:
    """Classroom corner: floor, pin-board wall with a window, cubby shelf, chairs."""
    w, d = TABLE
    wall_y = d / 2 + 0.01
    floor = b.pbr("Wood051", (150, 118, 84), 1.2)
    b.box("Classroom floor", (0, 0, -0.73), (8, 8, 0.02), floor, bevel=0)
    plaster = a.surface("Classroom wall paint", (226, 226, 216), 0.9, 30, 0.04)
    b.box("Classroom wall", (0, wall_y + 0.05, 0.6), (8, 0.1, 2.7), plaster, bevel=0)
    b.box("Wall skirting", (0, wall_y - 0.005, -0.68), (8, 0.012, 0.1), m["white"], bevel=0)
    cork = a.surface("Pin board cork", (176, 136, 92), 0.95, 220, 0.25)
    b.box("Pin board", (-0.25, wall_y - 0.01, 0.34), (1.1, 0.015, 0.54), cork, bevel=0.003)
    frame = b.mat("Pin board frame", (160, 162, 165), 0.4, 0.7)
    for s in (-1, 1):
        b.box("Pin board frame", (-0.25, wall_y - 0.02, 0.34 + s * 0.27), (1.12, 0.02, 0.02),
              frame, bevel=0.002)  # fmt: skip
        b.box("Pin board frame", (-0.25 + s * 0.55, wall_y - 0.02, 0.34), (0.02, 0.02, 0.56),
              frame, bevel=0.002)  # fmt: skip
    sheet = b.mat("Pinned paper", (238, 236, 228), 0.9)
    for j, (x, z, ang) in enumerate([(-0.62, 0.4, 0.04), (-0.34, 0.3, -0.03),
                                     (-0.06, 0.42, 0.02), (0.15, 0.28, -0.05)]):  # fmt: skip
        ob = b.box("Pinned worksheet", (x, wall_y - 0.022, z), (0.21, 0.002, 0.28), sheet,
                   bevel=0)  # fmt: skip
        ob.rotation_euler.y = ang
        b.sphere("Drawing pin", (x, wall_y - 0.026, z + 0.12), 0.007, m["steel"])
        for k in range(4):  # pencil writing lines (no legible text)
            b.box("Worksheet pencil line", (x - 0.02, wall_y - 0.024, z + 0.06 - k * 0.04),
                  (0.13 - 0.02 * (k % 2), 0.001, 0.004), m["black"], bevel=0)  # fmt: skip
    # Window to the right of the pin board.
    glass = b.mat("Window daylight", (232, 238, 244), 0.1, emission=1.6)
    b.box("Window pane", (0.62, wall_y - 0.005, 0.56), (0.5, 0.01, 0.7), glass, bevel=0)
    for s in (-1, 1):
        b.box("Window frame", (0.62, wall_y - 0.02, 0.56 + s * 0.36), (0.56, 0.04, 0.04),
              m["white"], bevel=0.004)  # fmt: skip
        b.box("Window frame", (0.62 + s * 0.27, wall_y - 0.02, 0.56), (0.04, 0.04, 0.76),
              m["white"], bevel=0.004)  # fmt: skip
    b.box("Window sill", (0.62, wall_y - 0.04, 0.19), (0.62, 0.08, 0.025), m["white"], bevel=0.004)
    # Low cubby shelf beyond the left end of the tables.
    ply = a.wood("Cubby plywood", (196, 160, 112), (3, 3, 0.4), 0.55)
    x0 = -w / 2 - 0.42
    b.box("Cubby shelf carcass", (x0, wall_y - 0.2, -0.33), (0.7, 0.38, 0.8), ply, bevel=0.006)
    tray_mat = b.mat("Grey storage tray", (150, 154, 158), 0.55)
    for i in range(2):
        for j in range(3):
            b.box("Cubby tray", (x0 - 0.18 + 0.36 * i, wall_y - 0.39, -0.62 + 0.25 * j),
                  (0.3, 0.02, 0.18), tray_mat, bevel=0.01)  # fmt: skip
    # Two child chairs tucked in at the right end of the table.
    shell = b.mat("Chair shell", (86, 94, 102), 0.55)
    for k, x in enumerate((w / 2 + 0.22, w / 2 + 0.24)):
        y = 0.3 - 0.62 * k
        b.box("Chair seat", (x, y, -0.4), (0.34, 0.34, 0.03), shell, bevel=0.01)
        b.box("Chair back", (x + 0.17, y, -0.2), (0.03, 0.32, 0.3), shell, bevel=0.01)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl("Chair leg", (x + sx * 0.14, y + sy * 0.14, -0.57), 0.011, 0.33, m["steel"])


def props(m: dict, rng) -> list[str]:
    """Context on the table, all outside the mat and away from the camera's view of it."""
    w, d = TABLE
    names = []
    # Tablet in a grey rubber case, right of the mat, screen asleep.
    tab = b.root("Programming tablet", (0.62, -0.24, 0.0))
    tab.rotation_euler.z = math.radians(-12 + rng.uniform(-4, 4))
    b.box("Tablet rubber case", (0, 0, 0.006), (0.2, 0.27, 0.012), b.mat("Tablet case",
          (92, 96, 100), 0.8), tab, bevel=0.012)  # fmt: skip
    b.box("Tablet glass", (0, 0, 0.0125), (0.165, 0.235, 0.002), b.mat("Tablet screen",
          (18, 20, 24), 0.12), tab, bevel=0.002)  # fmt: skip
    b.cyl("Tablet camera", (0, 0.126, 0.013), 0.003, 0.001, m["black"], tab)
    names.append("tablet")
    # Empty charging cradle for the ball, behind the mat on the right.
    cr = b.root("Charging cradle", (0.58, 0.53, 0.0))
    white = b.mat("Cradle plastic", (226, 228, 230), 0.4)
    b.lathe("Cradle base", [(0.0, 0.0), (0.0, 0.052), (0.012, 0.055), (0.022, 0.05),
                            (0.024, 0.032), (0.02, 0.0)], white, cr)  # fmt: skip
    b.torus("Cradle cup rim", (0, 0, 0.024), 0.03, 0.004, white, cr)
    b.cyl("Cradle status light", (0, -0.05, 0.012), 0.004, 0.003,
          b.mat("Cradle light", (230, 240, 255), 0.3, emission=2.0), cr, axis="Y")  # fmt: skip
    b.tube("Cradle cable", [(0.0, 0.05, 0.004), (0.04, 0.08, 0.004), (0.14, 0.09, 0.004)], 0.003,
           m["black"], cr)  # fmt: skip
    names.append("charging_cradle")
    # Face-down deck of coding cards, behind the mat on the left.
    deck = b.root("Coding card deck", (-0.6, 0.3, 0.0))
    deck.rotation_euler.z = math.radians(8 + rng.uniform(-5, 5))
    back = b.mat("Card back print", (70, 84, 96), 0.7)
    for k in range(6):
        ob = b.box("Coding card", (0.003 * k, 0.002 * k, 0.0012 * k + 0.0006),
                   (0.07, 0.1, 0.0011), back if k == 5 else m["white"], deck,
                   bevel=0.0004)  # fmt: skip
        ob.rotation_euler.z = math.radians(3 * k)
    names.append("card_deck")
    # Pencil pot at the back-left corner.
    pot = b.root("Pencil pot", (-0.68, 0.5, 0.0))
    b.lathe("Pencil pot body", [(0.0, 0.0), (0.0, 0.034), (0.1, 0.036), (0.1, 0.031),
                                (0.004, 0.029)], m["steel"], pot)  # fmt: skip
    wood = a.wood("Pencil cedar", (204, 168, 120), (4, 4, 30), 0.5)
    for k in range(7):
        ang = k * 2.4
        tip = (0.022 * math.cos(ang), 0.022 * math.sin(ang), 0.17 + 0.012 * (k % 3))
        b.tube("Pencil", [(0.008 * math.cos(ang), 0.008 * math.sin(ang), 0.01), tip], 0.0035,
               wood, pot)  # fmt: skip
    names.append("pencil_pot")
    # Steel water bottle at the back, between the pot and the cards.
    bot = b.root("Water bottle", (-0.44, 0.54, 0.0))
    b.lathe("Bottle body", [(0.0, 0.0), (0.0, 0.034), (0.2, 0.034), (0.225, 0.02),
                            (0.235, 0.018)], b.mat("Bottle steel", (176, 180, 184), 0.3, 0.8),
            bot)  # fmt: skip
    b.cyl("Bottle cap", (0, 0, 0.25), 0.02, 0.03, m["black"], bot)
    names.append("bottle")
    return names


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import stage as st

    rng = ctx.rng("g14")
    m = st.mats()
    table(m)
    room(m)
    squares = coding_mat(m, rec)
    prop_names = props(m, rng)
    ball, shell = robot_ball(m)
    agent = rec.entity("agent")
    track = agent.track
    quats = roll(track)
    z0 = MAT_T + 2 * INK_T + BALL_R  # resting on the printed ink
    ball.rotation_mode = "QUATERNION"
    for f, (s, q) in enumerate(zip(track, quats)):
        x, y = world_xy(s["x"], s["y"])
        ball.location = (x, y, z0)
        ball.rotation_quaternion = q
        ball.keyframe_insert("location", frame=f + 1)
        ball.keyframe_insert("rotation_quaternion", frame=f + 1)
    for fc in ball.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"

    # Light: dim studio HDRI for ambient, one ceiling-panel softbox centred over the mat.
    world = bpy.data.worlds.new("Classroom ambient")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = HDRI_STRENGTH * (1 + rng.uniform(-0.1, 0.1))
    hdri = ctx.assets / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    light = bpy.data.lights.new("Ceiling panel softbox", "AREA")
    light.shape, light.size = "SQUARE", 1.2
    light.energy = SOFTBOX_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.98, 0.95)
    lob = bpy.data.objects.new("Ceiling panel softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = (0.0, 0.0, SOFTBOX_H)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # Camera: fixed per clip, fitted to the mat.
    az = AZIMUTH + rng.uniform(-2.0, 2.0)
    cam_pos, target, dist = fit_camera(fit_points(), ELEVATION, az, LENS)
    cam = b.camera(tuple(cam_pos), tuple(target), LENS)
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start, cam.data.clip_end = 0.02, 50.0
    bpy.context.view_layer.update()

    def ball_anchor(f: int) -> tuple[float, float, float]:
        x, y = world_xy(track[f]["x"], track[f]["y"])
        return (x, y, z0)

    anchors = {"agent": ball_anchor}
    for eid in squares:
        ax, ay = mark_anchor_xy(rec.entity(eid).attrs["cell"], float(cam_pos[0]))
        anchors[eid] = lambda f, ax=ax, ay=ay: (ax, ay, MAT_T + 2 * INK_T)
    entity_objects = {"agent": [ball], **{eid: [ob] for eid, ob in squares.items()}}

    def key(f: int) -> str:
        q = quats[f]
        return f"{track[f]['x']:.2f},{track[f]['y']:.2f}," + ",".join(f"{v:.4f}" for v in q)

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": [shell]},
        audit={
            "identity_entities": sorted(entity_objects),
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": {k: list(v) for k, v in PAINT.items()},
            "camera": {"elevation": ELEVATION, "azimuth": round(az, 3), "lens": LENS,
                       "target": [round(float(v), 4) for v in target],
                       "distance": round(float(dist), 4)},  # fmt: skip
            "cell_m": CELL_M,
            "ball_r": BALL_R,
            "props": prop_names,
        },
        state_key=key,
    )
