"""O-66 training design (new, no bench samples): animal coding robots return to their docks.

**Task.** Six coloured animal faces (cat, fox, dog, bear, rabbit, panda; three colours, two
animals each) start scattered above three bins with borders in those colours; every
animal moves in a straight line into the bin of its colour (two side-by-side slots per
bin), all at once over frames 8-32 of 41 (10 fps).

**Three candidate concepts** (plan 6.3, step 2; Appendix B seed "toy animals on a shelf"):

1. *Toy animals tidied from a shelf into coloured storage tubs* (the seed). Rejected: six
   figures moving at once along straight lines need six movers; a figure cannot slide off
   a shelf and across a room by itself, and hands are not allowed.
2. *Clockwork walking animals that walk into coloured baskets.* Rejected: a wind-up toy
   walks only the way it is pointed, cannot steer to a destination or stop on a mark, and
   cannot climb a basket wall.
3. *Animal-shaped educational floor robots that drive back to colour-coded charging docks*
   (chosen). Classroom coding robots are self-propelled, turn on the spot, drive straight
   lines and stop on a mark, six can run at once, and parking two to a colour-coded dock is
   exactly how a class set is stored and charged. The robot shells keep the source's
   animal types, colours and face colouring.

Chosen: 3. **Separation check** against the 50 Out-of-Domain cards (``cards.json``),
especially the near twin O-65 (animal sorting: animal biscuits on a ``bakery_bench``,
``blocks`` kit) and O-64 (animal-face biscuits, ``bakery_bench``), plus the colour-sorting /
placement twins G-174 (bowls, ``kitchen_counter``), O-29 (billiard balls), O-38 (wrapped
sweets), O-46 (cakes): none uses robots, a classroom floor, play mat or charging docks.
Sibling distinction: G-7 (In-Domain colour bins) is a plastics-recycling cell with a
gantry; G-5 craft placement; this is a classroom with self-driving toys.

**Scene.** A primary classroom floor: oak boards, a grey foam play mat of interlocking
tiles, the three charging docks at the near edge (moulded grey pads with a raised rim in
the dock's colour, a moulded divider between two slots, copper charging contacts per slot,
a status LED and a power lead to a floor power strip), and beyond the far edge of the mat a
low cubby bookshelf with picture books and fabric tubs, a tub of building bricks, a child's
chair and a tablet on a stand. One softbox centred over the mat; Standard view at
``EXPOSURE_EV``; matte plastics without a specular layer (G-7 lesson) and one shared paint
per colour for a robot shell and its dock's rim.

**Robots.** Each animal is a two-wheeled robot (``ROBOT_R`` = the adapter's 31 px
footprint): dark base with a white rubber bumper ring, two drive wheels and a caster, a
rounded body and a large head shell in the animal's colour (o66-probe1 had a single low
dome: at the 2 m mat's framing the animals read as blobs, so the head was raised on a body
to show the face to the 52 deg camera), with the type's face (cat pointed ears and
whiskers; fox tall ears with dark inner ears and a white muzzle; dog floppy ears and a pink
tongue; bear round ears and a pale muzzle; rabbit long ears with pale insides, pink nose and
teeth; panda dark ears and eye patches round white eyes). Part colours follow the source's
drawing classes (``adapters.o66.class_color``).

**Motion (re-solve, see the adapter).** The source's six simultaneous straight paths cross
in 9,781 / 10,000 clips; robots cannot drive through each other. Every robot keeps its
straight path and start; its progress along it follows its own profile inside frames 8-32
(``rec.scene["progress"]``, from ``adapters.o66.plan``: as close to the source's ease-in-out
as the others allow; a robot may set off later, give way and arrive earlier), so that no two
footprints come within the adapter's ``CLEAR`` at any quarter frame; where the two robots of
one dock would block each other's slot whatever the timing, the record swaps their slots
(same dock, so the same answer). A robot turns towards its slot over its first
``TURN_PX`` of travel and back to face the room over its last, wheels rolling with the
distance driven. On the key frames (0, 8, 32, 40) every robot is exactly at the record's
position.

Entities: ``bin_k`` -> dock k (identity part: its rim); ``animal_i`` -> robot i (identity
part: its head and body shells). Identity is sampled on frame 0 (docks empty, robots apart).
Anchors: a robot's head centre above its record position (key frames: design == record);
a dock's front rim centre.
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

from think_gen.blender_train.record import TaskRecord


def _task_module():
    """``adapters/o66.py`` loaded by path (the adapters package needs pyarrow)."""
    path = Path(__file__).parents[2] / "adapters" / "o66.py"
    spec = importlib.util.spec_from_file_location("blender_train_o66_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


task = _task_module()

FAMILY = "O-66"
VERSION = "o66-v3"
S = 0.02  # world units (10 cm) per canvas px: the 1024 px canvas is a 2 m play mat
EXPOSURE_EV = -1.0
ROBOT_R = task.ROBOT_R * S  # 0.62: footprint radius
BASE_R, BASE_Z0, BASE_Z1 = 0.58, 0.05, 0.2
SHELL = (0.58, 0.52, 0.5)  # head shell half axes (x, y, z)
SHELL_Z = 1.05  # head centre: the head sits on a rounded body above the wheeled base
TORSO = (0.46, 0.42, 0.34)
TORSO_Z = 0.5
ROBOT_TOP = 2.3  # highest point (rabbit ear tips), for framing
PAD_T = 0.08  # dock pad thickness
RIM_W, RIM_H = 0.12, 0.05
TURN_PX = 50.0  # canvas px of travel over which a robot turns, at each end of its path
CAM_ELEV = 52.0
CAM_LENS = 50.0
FRAME_MARGIN = 0.04
PROMPT_RULES = [
    ("Colored animal faces are scattered at the top of the canvas",
     "Colored animal robots are scattered at the far end of a classroom play mat"),
    ("containers with colored borders are at the bottom",
     "charging docks with colored borders are at the near end"),
    ("Sort each animal into the container with the matching border color.",
     "Sort each animal robot into the charging dock with the matching border color."),
]  # fmt: skip


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> floor xy (canvas up = away from the camera, world +y)."""
    return (x - 512.0) * S, (512.0 - y) * S


def smooth(u: float) -> float:
    """Smoothstep on [0, 1] (clamped)."""
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def robot_state(start, target, prog: list, f: float) -> tuple[float, float, float, float]:  # noqa: ANN001
    """(x, y, yaw, distance driven) of one robot at frame ``f`` (world units, radians).

    Position follows the robot's schedule profile ``prog`` (``adapters.o66.plan``) along its
    straight path. Yaw 0 faces the camera (-y); the robot turns towards its slot over its
    first ``TURN_PX`` of travel and back to face the room over its last ``TURN_PX``.
    """
    (sx, sy), (gx, gy) = start, target
    u = task.schedule_progress(prog, f)
    dx, dy = gx - sx, gy - sy
    length = math.hypot(dx, dy)
    psi = math.atan2(dx, -dy)
    turn = TURN_PX * S
    yaw = psi * smooth(u * length / turn) * smooth((1 - u) * length / turn)
    return sx + dx * u, sy + dy * u, yaw, length * u


def front_y(x: float, z: float, inset: float = 0.0) -> float:
    """y of the shell's front surface at (x, z) (shell centred at (0, 0, SHELL_Z))."""
    ax, ay, az = SHELL
    q = 1 - (x / ax) ** 2 - ((z - SHELL_Z) / az) ** 2
    return -ay * math.sqrt(max(q, 0.0)) + inset


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the classroom scene for one record."""
    import bpy
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, constant_keys, phrase_map

    rng = ctx.rng("o66")
    m = st.mats()
    scene = bpy.context.scene
    bins = [e for e in rec.entities if e.kind == "bin"]
    animals = [e for e in rec.entities if e.kind == "animal"]
    profiles = rec.scene["progress"]

    def matte(name: str, rgb, rough: float = 0.55):  # noqa: ANN001, ANN202
        mat = b.mat(name, tuple(int(v) for v in rgb), rough)
        mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
        return mat

    paints: dict = {}

    def paint(rgb):  # noqa: ANN001, ANN202 - one shared paint per colour (shell + rim)
        key = tuple(int(v) for v in rgb)
        if key not in paints:
            paints[key] = matte(f"Robot and dock plastic {key}", key)
        return paints[key]

    # ---------------------------------------------------------------- classroom floor + mat
    oak = b.pbr("Wood051", (176, 136, 92), 0.4)
    b.box("Classroom oak floor", (0, 0, -0.1), (80, 80, 0.2), oak, bevel=0)
    tile_a = st.a.surface("Foam tile light grey", (196, 198, 194), 0.85, 260, 0.25)
    tile_b = st.a.surface("Foam tile warm grey", (184, 181, 174), 0.85, 260, 0.25)
    seam = matte("Foam tile seam", (120, 120, 116), 0.9)
    T = 4.4  # 44 cm foam tiles
    nx, ny = 6, 6
    x0m, y0m = -nx * T / 2, -ny * T / 2 + 0.6
    for i in range(nx):
        for j in range(ny):
            b.box(
                "Foam mat tile",
                (x0m + (i + 0.5) * T, y0m + (j + 0.5) * T, 0.006),
                (T - 0.02, T - 0.02, 0.012),
                tile_a if (i + j) % 2 else tile_b,
                bevel=0.004,
            )
    for i in range(nx + 1):
        b.box("Foam seam", (x0m + i * T, y0m + ny * T / 2, 0.003), (0.02, ny * T, 0.006), seam,
              bevel=0)  # fmt: skip
    for j in range(ny + 1):
        b.box("Foam seam", (0, y0m + j * T, 0.003), (nx * T, 0.02, 0.006), seam, bevel=0)
    z_mat = 0.012

    # ---------------------------------------------------------------- charging docks
    pad_mat = matte("Dock pad grey", (150, 152, 156), 0.6)
    copper = b.mat("Charging contact copper", (184, 115, 51), 0.35, 0.9)
    groove = matte("Dock divider groove", (96, 98, 102), 0.8)
    led_off = b.mat("Dock status LED off", (40, 70, 44), 0.3)
    docks, rims, dock_front = {}, {}, {}
    for e in bins:
        x, y, w, h = e.attrs["rect"]
        cx, cy = xy(x + w / 2, y + h / 2)
        W, D = w * S, h * S
        root = b.root(f"Charging dock {e.id}", (cx, cy, z_mat))
        b.box("Dock pad", (0, 0, PAD_T / 2), (W, D, PAD_T), pad_mat, root, bevel=0.02)
        col = paint(e.color)
        parts = [
            b.box("Dock rim", (0, D / 2 - RIM_W / 2, PAD_T + RIM_H / 2 - 0.02), (W, RIM_W, RIM_H),
                  col, root, bevel=0.015),
            b.box("Dock rim", (0, -D / 2 + RIM_W / 2, PAD_T + RIM_H / 2 - 0.02), (W, RIM_W, RIM_H),
                  col, root, bevel=0.015),
            b.box("Dock rim", (-W / 2 + RIM_W / 2, 0, PAD_T + RIM_H / 2 - 0.02),
                  (RIM_W, D - 2 * RIM_W + 0.01, RIM_H), col, root, bevel=0.015),
            b.box("Dock rim", (W / 2 - RIM_W / 2, 0, PAD_T + RIM_H / 2 - 0.02),
                  (RIM_W, D - 2 * RIM_W + 0.01, RIM_H), col, root, bevel=0.015),
        ]  # fmt: skip
        for k in range(7):  # moulded dashed divider between the two slots
            b.box("Dock divider", (0, -D / 2 + 0.3 + k * (D - 0.6) / 6, PAD_T + 0.001),
                  (0.03, 0.14, 0.004), groove, root, bevel=0)  # fmt: skip
        for sxp in (-35, 35):  # two charging contacts per slot, under the robot's base
            for dx in (-0.16, 0.16):
                b.box("Charging contact", (sxp * S + dx, D / 2 - 40 * S, PAD_T + 0.002),
                      (0.06, 0.3, 0.006), copper, root, bevel=0)  # fmt: skip
        b.cyl("Dock status LED", (W / 2 - 0.3, -D / 2 + RIM_W / 2, PAD_T + RIM_H - 0.015), 0.03,
              0.02, led_off, root, vertices=12)  # fmt: skip
        b.tube("Dock power lead", [(0.6, -D / 2 - 0.01, 0.04), (0.7, -D / 2 - 0.5, 0.02),
               (0.9, -D / 2 - 1.6, 0.02)], 0.025, m["black"], root)  # fmt: skip
        docks[e.id] = root
        rims[e.id] = parts
        dock_front[e.id] = (cx, cy - D / 2 + RIM_W / 2, z_mat + PAD_T + RIM_H - 0.02)
    strip = b.root("Floor power strip", (0.0, -12.2, 0.0))
    b.box("Power strip body", (0, 0, 0.08), (3.2, 0.5, 0.16), m["white"], strip, bevel=0.04)
    for k in range(5):
        b.box("Power strip socket", (-1.2 + 0.6 * k, 0, 0.165), (0.3, 0.25, 0.01), m["black"],
              strip, bevel=0)  # fmt: skip

    # ---------------------------------------------------------------- robots
    base_mat = matte("Robot base charcoal", (44, 46, 50), 0.5)
    bumper = matte("Robot bumper rubber", (226, 226, 220), 0.7)
    tyre = matte("Robot tyre", (24, 24, 26), 0.8)
    glossy_black = b.mat("Robot eye gloss", (20, 20, 22), 0.15)
    highlight = matte("Robot eye highlight", (250, 250, 248), 0.3)
    robots, shells, wheels = {}, {}, {}

    def part(rgb, name: str):  # noqa: ANN001, ANN202
        return matte(f"{name} {tuple(rgb)}", rgb, 0.5)

    def ear_cone(root, x: float, h: float, r: float, mat, inner=None) -> None:  # noqa: ANN001
        """A pointed ear: a cone flattened front to back, tilted outwards."""
        z0 = SHELL_Z + SHELL[2] * 0.72
        for name, rr, hh, dy, dz, m_ in (
            ("Pointed ear", r, h, 0.02, 0.0, mat),
            ("Inner ear", r * 0.6, h * 0.72, -0.035, 0.03, inner),
        ):
            if m_ is None:
                continue
            ob = b.lathe(name, [(0.0, rr), (hh * 0.6, rr * 0.55), (hh, 0.008)], m_, root, n=16)
            ob.location = (x, dy, z0 + dz)
            ob.scale = (1.0, 0.45, 1.0)
            ob.rotation_euler.y = math.copysign(0.28, x)

    for i, e in enumerate(animals):
        t = e.attrs["type"]
        col = tuple(e.color)
        cc = {k: task.class_color(k, col) for k in task.faces()["classes"]}
        root = b.root(f"Animal robot {e.id} {t}")
        b.cyl("Robot base", (0, 0, (BASE_Z0 + BASE_Z1) / 2), BASE_R, BASE_Z1 - BASE_Z0, base_mat,
              root, vertices=48)  # fmt: skip
        b.torus("Robot bumper ring", (0, 0, 0.11), BASE_R - 0.01, 0.035, bumper, root)
        wl = []
        for sxw in (-1, 1):
            wr = b.root("Drive wheel", (sxw * 0.4, 0.0, 0.11), root)
            b.cyl("Drive wheel tyre", (0, 0, 0), 0.11, 0.08, tyre, wr, axis="X", vertices=24)
            b.cyl("Drive wheel hub", (sxw * 0.042, 0, 0), 0.05, 0.01, m["white"], wr, axis="X",
                  vertices=16)  # fmt: skip
            wl.append(wr)
        b.sphere("Caster ball", (0, -0.36, 0.05), 0.05, m["steel"], root)
        shell = b.sphere("Robot head shell", (0, 0, SHELL_Z), 1.0, paint(col), root, scale=SHELL)
        torso = b.sphere("Robot body shell", (0, 0, TORSO_Z), 1.0, paint(col), root, scale=TORSO)
        b.torus("Neck seam ring", (0, 0, SHELL_Z - SHELL[2] * 0.86), 0.26, 0.03, base_mat, root)
        b.sphere(
            "Status light",
            (0, SHELL[1] * 0.55, SHELL_Z + SHELL[2] * 0.82),
            0.05,
            b.mat("Status light clear", (220, 240, 255), 0.1, transmission=0.6),
            root,
        )
        # Face (front = -y): eyes with highlights, nose, type features.
        eye_z = SHELL_Z + 0.12
        for sx_ in (-1, 1):
            ex = sx_ * 0.18
            ey = front_y(ex, eye_z, 0.035)
            if t == "panda":
                patch = b.sphere("Panda eye patch", (ex, ey + 0.012, eye_z - 0.01), 1.0,
                                 part(cc["dark155"], "Panda patch"), root,
                                 scale=(0.12, 0.05, 0.095))  # fmt: skip
                patch.rotation_euler.y = sx_ * 0.4
                b.sphere("Panda eye white", (ex, ey - 0.03, eye_z), 0.055,
                         part(cc["white"], "Eye white"), root)  # fmt: skip
                b.sphere("Robot eye", (ex, ey - 0.07, eye_z), 0.03, glossy_black, root)
            else:
                b.sphere("Robot eye", (ex, ey, eye_z), 0.085, glossy_black, root)
                b.sphere("Eye highlight", (ex + 0.025, ey - 0.06, eye_z + 0.03), 0.018,
                         highlight, root)  # fmt: skip
        nose_z = SHELL_Z - 0.04
        if t in ("fox", "bear"):
            mcol = cc["white"] if t == "fox" else cc["light50"]
            my = front_y(0, nose_z - 0.04, 0.06)
            b.sphere("Muzzle", (0, my, nose_z - 0.04), 1.0, part(mcol, "Muzzle"), root,
                     scale=(0.22, 0.12, 0.13))  # fmt: skip
            b.sphere("Nose", (0, my - 0.11, nose_z), 0.05, part(cc["ink"], "Nose"), root,
                     scale=(1.3, 0.9, 0.9))  # fmt: skip
        elif t == "rabbit":
            ny_ = front_y(0, nose_z, 0.02)
            b.sphere("Nose", (0, ny_, nose_z), 0.04, part(cc["pink"], "Nose pink"), root)
            b.box("Teeth", (0, front_y(0, nose_z - 0.1, 0.01), nose_z - 0.1), (0.07, 0.02, 0.08),
                  part(cc["white"], "Teeth"), root, bevel=0.01)  # fmt: skip
        elif t == "dog":
            ny_ = front_y(0, nose_z, 0.03)
            b.sphere("Nose", (0, ny_, nose_z), 0.06, part(cc["ink"], "Nose"), root,
                     scale=(1.3, 0.9, 0.9))  # fmt: skip
            b.sphere("Tongue", (0, front_y(0, nose_z - 0.13, 0.02), nose_z - 0.13), 1.0,
                     part(cc["tongue"], "Tongue"), root, scale=(0.06, 0.025, 0.07))  # fmt: skip
        else:  # cat, panda: a small nose
            ny_ = front_y(0, nose_z, 0.02)
            b.sphere("Nose", (0, ny_, nose_z), 0.04, part(cc["ink"], "Nose"), root,
                     scale=(1.3, 0.9, 0.8))  # fmt: skip
        if t == "cat":
            for sx_ in (-1, 1):
                for k in (-1, 0, 1):
                    z = nose_z - 0.02 + 0.035 * k
                    x_in = sx_ * 0.12
                    b.tube("Whisker", [(x_in, front_y(x_in, z, -0.005), z),
                                       (sx_ * 0.34, front_y(sx_ * 0.34, z + 0.03 * k, -0.01),
                                        z + 0.03 * k)], 0.006, part(cc["ink"], "Whisker"),
                           root)  # fmt: skip
            for sx_ in (-1, 1):
                ear_cone(root, sx_ * 0.3, 0.34, 0.17, paint(col))
        elif t == "fox":
            for sx_ in (-1, 1):
                ear_cone(root, sx_ * 0.3, 0.42, 0.17, paint(col), part(cc["dark100"], "Inner ear"))
        elif t in ("bear", "panda"):
            ear = paint(col) if t == "bear" else part(cc["dark155"], "Panda ear")
            for sx_ in (-1, 1):
                b.sphere("Round ear", (sx_ * 0.38, 0.04, SHELL_Z + 0.4), 1.0, ear, root,
                         scale=(0.16, 0.09, 0.16))  # fmt: skip
        elif t == "rabbit":
            for sx_ in (-1, 1):
                ob = b.sphere("Long ear", (sx_ * 0.17, 0.04, SHELL_Z + 0.78), 1.0, paint(col), root,
                              scale=(0.095, 0.06, 0.38))  # fmt: skip
                ob.rotation_euler.y = sx_ * 0.12
                ib = b.sphere("Inner ear", (sx_ * 0.17 + sx_ * 0.006, -0.004, SHELL_Z + 0.8), 1.0,
                              part(cc["light60"], "Inner ear"), root,
                              scale=(0.056, 0.03, 0.28))  # fmt: skip
                ib.rotation_euler.y = sx_ * 0.12
        elif t == "dog":
            for sx_ in (-1, 1):
                ob = b.sphere("Floppy ear", (sx_ * 0.54, 0.02, SHELL_Z + 0.02), 1.0, paint(col),
                              root, scale=(0.08, 0.14, 0.3))  # fmt: skip
                ob.rotation_euler.y = sx_ * 0.3
        robots[e.id] = root
        shells[e.id] = [shell, torso]
        wheels[e.id] = wl

    # ---------------------------------------------------------------- motion
    starts = {e.id: xy(*e.attrs["start"]) for e in animals}
    goals = {e.id: xy(*e.attrs["target"]) for e in animals}
    states: dict[str, list] = {}
    for e in animals:
        st_ = [robot_state(starts[e.id], goals[e.id], profiles[e.id], f) for f in range(rec.frames)]
        states[e.id] = st_
        root = robots[e.id]
        for f, (x, y, yaw, dist) in enumerate(st_):
            root.location = (x, y, z_mat)
            root.rotation_euler = (0.0, 0.0, yaw)
            root.keyframe_insert("location", frame=f + 1)
            root.keyframe_insert("rotation_euler", frame=f + 1)
            for wr in wheels[e.id]:
                wr.rotation_euler.x = -dist / 0.11
                wr.keyframe_insert("rotation_euler", frame=f + 1)
    # Swept clearance re-checked on the design's own frames (quarter frames).
    ids = [e.id for e in animals]
    worst = 1e9
    for q in range(4 * (task.MOVE_START), 4 * task.MOVE_END + 1):
        f = q / 4
        pos = {k: robot_state(starts[k], goals[k], profiles[k], f)[:2] for k in ids}
        for i, a in enumerate(ids):
            for bb in ids[i + 1 :]:
                worst = min(worst, math.dist(pos[a], pos[bb]))
    if worst < 2 * ROBOT_R:
        raise ValueError(f"{rec.clip_id}: robots touch ({worst:.3f} < {2 * ROBOT_R:.3f})")

    # ---------------------------------------------------------------- context props
    far = 11.0  # beyond the mat's far edge (robots start at most 9.9 out)
    shelf = b.root("Cubby bookshelf", (-3.5 + rng.uniform(-0.5, 0.5), far + 1.6, 0.0))
    birch = b.pbr("Wood048", (206, 170, 120), 0.6)
    b.box("Shelf carcass back", (0, 0.55, 3.0), (9.0, 0.1, 6.0), birch, shelf, bevel=0.02)
    for zz in (0.1, 2.0, 4.0, 5.95):
        b.box("Shelf board", (0, 0, zz), (9.0, 1.2, 0.18), birch, shelf, bevel=0.02)
    for xx in (-4.45, -1.5, 1.5, 4.45):
        b.box("Shelf upright", (xx, 0, 3.0), (0.18, 1.2, 6.0), birch, shelf, bevel=0.02)
    tub_cols = [(120, 150, 170), (170, 160, 130), (140, 160, 120)]
    for k, xx in enumerate((-3.0, 0.0, 3.0)):
        b.box("Fabric storage tub", (xx, -0.05, 1.0), (2.6, 1.0, 1.6),
              matte(f"Fabric tub {k}", tub_cols[k], 0.95), shelf, bevel=0.08)  # fmt: skip
    book_cols = [(180, 60, 50), (60, 90, 150), (220, 180, 60), (70, 130, 90), (230, 230, 220)]
    for k in range(16):
        xx = -4.2 + 0.52 * k + (0.4 if k > 7 else 0.0)
        hgt = 1.2 + 0.3 * ((k * 7) % 3)
        b.box("Picture book", (xx, 0.0, 2.1 + hgt / 2), (0.16, 0.9, hgt),
              matte(f"Book cover {k % 5}", book_cols[k % 5], 0.6), shelf, bevel=0.01)  # fmt: skip
    wall = matte("Classroom wall paint", (214, 206, 186), 0.85)
    b.box("Classroom back wall", (0, far + 3.2, 6.0), (60, 0.3, 14.0), wall, bevel=0)
    b.box("Skirting board", (0, far + 3.0, 0.25), (60, 0.12, 0.5), birch, bevel=0.01)
    b.box("Whiteboard frame", (6.0, far + 3.0, 5.2), (7.4, 0.1, 3.6), m["alu"], bevel=0.03)
    b.box("Whiteboard", (6.0, far + 2.94, 5.2), (7.0, 0.04, 3.2),
          b.mat("Whiteboard enamel", (240, 242, 240), 0.2), bevel=0)  # fmt: skip
    b.box("Pin board", (-4.5, far + 3.0, 7.2), (6.0, 0.08, 2.4), m["kraft"], bevel=0.02)
    paper_cols = [(240, 236, 220), (236, 210, 140), (180, 210, 236), (226, 190, 200)]
    for k in range(6):
        sh = b.box("Child's drawing", (-6.7 + 0.9 * k + 0.1 * (k % 2), far + 2.94,
                   7.2 + 0.25 * ((k % 3) - 1)), (0.75, 0.02, 0.95),
                   matte(f"Drawing paper {k % 4}", paper_cols[k % 4], 0.9), bevel=0)  # fmt: skip
        sh.rotation_euler.y = math.radians(4 * ((k % 3) - 1))
    brick_tub = b.root("Tub of building bricks", (6.5 + rng.uniform(-0.4, 0.4), far + 0.6, 0.0))
    b.box("Clear brick tub", (0, 0, 0.9), (2.4, 1.8, 1.8),
          b.mat("Clear tub plastic", (220, 230, 235), 0.15, transmission=0.7), brick_tub,
          bevel=0.1)  # fmt: skip
    bcols = [(200, 40, 40), (40, 90, 190), (240, 200, 40), (40, 150, 70)]
    for k in range(14):
        bx_, by_ = -0.8 + 0.4 * (k % 5), -0.5 + 0.45 * (k // 5)
        b.box("Building brick", (bx_, by_, 1.4 + 0.1 * (k % 3)), (0.36, 0.24, 0.22),
              matte(f"Brick {k % 4}", bcols[k % 4], 0.35), brick_tub, bevel=0.02)  # fmt: skip
    chair = b.root("Child's chair", (11.8, 5.5 + rng.uniform(-0.6, 0.6), 0.0))
    chair.rotation_euler.z = math.radians(rng.uniform(15, 35))
    seat = matte("Chair shell blue", (60, 110, 170), 0.45)
    b.box("Chair seat", (0, 0, 3.1), (3.2, 3.0, 0.2), seat, chair, bevel=0.08)
    b.box("Chair back", (0, 1.4, 4.6), (3.2, 0.2, 2.6), seat, chair, bevel=0.08)
    for xx in (-1.4, 1.4):
        for yy in (-1.3, 1.3):
            b.cyl("Chair leg", (xx, yy, 1.5), 0.1, 3.0, m["steel"], chair, vertices=12)
    stand = b.root("Tablet on a stand", (-11.6, 3.0 + rng.uniform(-0.5, 0.5), 0.0))
    b.box("Stand foot", (0, 0, 0.05), (1.6, 1.2, 0.1), m["alu"], stand, bevel=0.03)
    b.box("Stand arm", (0, 0.3, 0.7), (0.3, 0.12, 1.3), m["alu"], stand, bevel=0.02)
    tab = b.box("Tablet", (0, 0.1, 1.5), (2.4, 0.1, 1.7), m["black_ptd"], stand, bevel=0.06)
    tab.rotation_euler.x = math.radians(-18)
    scr = b.box("Tablet screen", (0, 0.04, 1.5), (2.2, 0.02, 1.5),
                b.mat("Tablet screen dark", (24, 30, 40), 0.1), stand, bevel=0)  # fmt: skip
    scr.rotation_euler.x = math.radians(-18)

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Classroom")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.5, 0.52, 0.55, 1)
    bg.inputs["Strength"].default_value = 0.45 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    b.area("Overhead softbox", (0.0, 0.0, 26.0), 9000 * (1 + rng.uniform(-0.06, 0.06)), 18.0,
           (0.0, 0.0, 0.0), (1, 0.98, 0.95))  # fmt: skip
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 400
    pts = []
    for e in animals:
        for x, y in (starts[e.id], goals[e.id]):
            for k in range(12):
                a = k * math.tau / 12
                for z in (0.0, ROBOT_TOP):
                    pts.append(Vector((x + ROBOT_R * math.cos(a), y + ROBOT_R * math.sin(a), z)))
    for e in bins:
        x, y, w, h = e.attrs["rect"]
        for u, v in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
            px, py = xy(u, v)
            pts.append(Vector((px, py, 0.0)))
    lo_c = Vector([min(q[k] for q in pts) for k in range(3)])
    hi_c = Vector([max(q[k] for q in pts) for k in range(3)])
    tgt = (lo_c + hi_c) / 2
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
    assert fits(hi), "the mat does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    constant_keys()
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    def robot_anchor(e):  # noqa: ANN001, ANN202
        def at(f: int) -> tuple[float, float, float]:
            s = e.track[f]  # the record position (key frames: design == record)
            x, y = xy(s["x"], s["y"])
            return (x, y, z_mat + SHELL_Z)

        return at

    def dock_anchor(eid: str):  # noqa: ANN202
        point = dock_front[eid]
        return lambda f: point

    anchors = {e.id: robot_anchor(e) for e in animals}
    anchors.update({eid: dock_anchor(eid) for eid in docks})

    def key(f: int) -> str:
        return json.dumps([[round(v, 4) for v in states[k][f][:3]] for k in ids])

    return Built(
        camera=cam,
        entity_objects={
            **{eid: [r] for eid, r in docks.items()},
            **{eid: [r] for eid, r in robots.items()},
        },  # fmt: skip
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={**rims, **shells},
        audit={
            "identity_entities": [e.id for e in bins] + ids,
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "schedule_order": rec.scene.get("schedule_order"),
            "slots_swapped": "slots_swapped" in rec.flags,
            "min_clearance_world": round(worst, 4),
            "types": {e.id: e.attrs["type"] for e in animals},
        },
        state_key=key,
    )
