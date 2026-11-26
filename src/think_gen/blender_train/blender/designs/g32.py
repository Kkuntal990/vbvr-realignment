"""G-32 training design (new, no eval design): a robot car on a scale road test town.

The owner asked for real roads for G-32 (sibling of G-31, whose eval design is rods on a
routing board). Concept choice (three candidates, judged on whether a real object can do
the source motion: straight runs node to node at ~10 body lengths per second, a stop of one
frame on each node, then a new direction turned by up to 180 deg, median 129 deg):

1. A real car on real town streets, seen from a drone. Rejected: a car cannot turn 129 deg
   on the spot in one or two frames (a roundabout or three-point turn leaves the junction
   centre on the arrival frame), and 10 car lengths per second between junctions 20-80 m
   apart is 70-300 km/h on residential streets.
2. A die-cast model car on a model-railway town, guided by a wire in the road (the Faller
   Car System). Rejected for the same steering reason: a wire-guided car follows the road
   curve and cannot pivot at a junction.
3. **A small differential-drive robot car on a scale road test town (chosen)**, the kind
   of road testbed robotics labs build for autonomous-driving research: real asphalt roads
   with kerbs and edge lines at about 1:10, junction plazas, bridges where roads cross. A
   differential-drive robot stops on a junction and turns on the spot by driving its two
   wheels in opposite directions, so the source's stop-turn-go is its normal motion, and
   1-4 m/s is a plausible speed for a 20 cm robot.

Scene: a paved testbed board with a timber edge on a lab floor; junction plazas (asphalt
discs with flush kerb arcs between the road mouths, white stop lines and the dashed ring of a
mini-roundabout; the start plaza surfaced in green and the goal in red, as coloured road
surfacing is); single-lane asphalt roads with white edge lines and flush kerbs; where the
source's lines cross, or pass through a junction they do not join, one road is carried over
on a bridge (ramps, deck with parapets, piers placed clear of the roads below); a purple robot
car (painted shell, two drive wheels, a caster, a lidar puck on a mast, a camera module, a
battery pack, a controller board). Context: model buildings (brick or rendered walls, flat
roofs, windows) and trees packed into the free blocks between the roads
(``adapters.g32.town_spots``), so the board reads as a small town.

Mapping from the source (protected state: graph adjacency and the route):

* node -> junction plaza of the source node radius at the node centre; edge -> road
  between the two plazas on the source line, leaving each plaza by a mouth offset by
  0/+-20/+-40 px where roads would otherwise overlap, or - only where no straight road fits -
  curving gently out of and into the plazas; crossings and pass-throughs become bridges
  (``adapters.g32.road_plan``; clips with no plan are refused: defect register);
* agent -> robot car; it drives every move at constant speed and arrives on the source's
  arrival frame ``19 + 15 m`` at the junction centre, turns on the spot for ``PIVOT``
  frames, then leaves (``adapters.g32.car_track``); the first move leaves on frame 5.

Look: Standard view at ``EXPOSURE_EV``, matte paints, studio lights replaced by one softbox
centred over the board, oblique perspective camera (``ELEVATION``), fixed framing of the
canvas square so every clip looks the same. Nuisance: softbox energy +-10 %.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import bpy
import render_designs as b
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord


def _task_module():  # noqa: ANN202
    """``adapters/g32.py`` (layout planner), loaded by path: importing it as a package module
    runs ``adapters/__init__``, which needs pyarrow, absent from Blender's Python (G-3 pattern)."""
    path = Path(__file__).parents[2] / "adapters" / "g32.py"
    spec = importlib.util.spec_from_file_location("blender_train_g32_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = _task_module()

FAMILY = "G-32"
VERSION = "g32-v3"
S = 12 / 1024  # world units per canvas px
FRAME_PX = (50.0, 974.0)  # node centres lie in 120..904, plazas reach 60..964
SURF = 0.024  # road / plaza surface height above the board
ASPHALT_HALF = A.ROAD_HALF - 1.5  # px: asphalt half width; flush kerbs fill the rest
CAR_L, CAR_W, CAR_H = 70.0, 22.0, 0.13  # px, px, world units
ELEVATION, AZIMUTH = 66.0, 0.0  # deg; azimuth 0 = camera due south of the board
LENS = 70.0
EXPOSURE_EV = -1.0
PAINT_SPECULAR = 0.1
SOFTBOX = {"location": (0.0, -2.0, 14.0), "size": 20.0, "energy": 2200.0}
PAINT = {"start": (52, 138, 62), "goal": (188, 46, 44), "car": (138, 58, 170)}
PROMPT_RULES = [
    ("a network of nodes connected by undirected edges",
     "a network of junctions connected by two-way roads"),
    ("green starting node", "green starting junction"),
    ("red ending node", "red ending junction"),
    ("purple triangular agent", "purple robot car"),
    ("The agent can move along any edge", "The car can drive along any road"),
    ("from one node to an adjacent node", "from one junction to an adjacent junction"),
    ("Move the purple robot car", "Drive the purple robot car"),
]  # fmt: skip


def wxy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> board (X, Y)."""
    return (x - 512) * S, (512 - y) * S


def paint(name: str, rgb: tuple, rough: float = 0.62) -> bpy.types.Material:
    """A matte, uniquely named paint."""
    m = b.mat(name, rgb, rough)
    m.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = (
        PAINT_SPECULAR
    )
    return m


def mats() -> dict:
    """Materials of the scene."""
    return {
        "start": paint("G-32 green junction surfacing", PAINT["start"], 0.8),
        "goal": paint("G-32 red junction surfacing", PAINT["goal"], 0.8),
        "car": paint("G-32 robot car purple paint", PAINT["car"]),
        "asphalt": b.pbr("Asphalt033", (64, 64, 62), 1.5),
        "kerb": b.mat("Concrete kerb", (178, 176, 168), 0.8, noise=0.2),
        "line": b.mat("White road paint", (232, 232, 226), 0.6),
        "board": b.pbr("Concrete048", (176, 176, 170), 0.8),
        "timber": b.pbr("Wood051", (150, 110, 70), 0.7),
        "floor": b.mat("Grey lab vinyl", (92, 96, 98), 0.7, noise=0.1),
        "concrete": b.mat("Bridge concrete", (160, 158, 152), 0.75, noise=0.25),
        "black": b.mat("Black plastic", (24, 25, 26), 0.5),
        "rubber": b.mat("Tyre rubber", (30, 31, 32), 0.8),
        "steel": b.mat("Satin steel", (150, 156, 158), 0.35, 0.8),
        "pcb": b.mat("Green circuit board", (30, 90, 50), 0.5),
        "lens": b.mat("Camera lens glass", (20, 24, 30), 0.1),
        "brick": b.pbr("Bricks031", (150, 80, 60), 1.2),
        "render_cream": b.mat("Cream render", (214, 204, 178), 0.85, noise=0.2),
        "render_grey": b.mat("Grey render", (168, 170, 168), 0.85, noise=0.2),
        "flat_roof": b.mat("Gravel flat roof", (150, 148, 140), 0.92, noise=0.5),
        "paving": b.pbr("PavingStones037", (170, 166, 158), 2.0),
        "roof": b.mat("Slate roof", (70, 72, 78), 0.7),
        "window": b.mat("Window glass", (60, 80, 95), 0.15),
        "bark": b.mat("Tree bark", (82, 60, 42), 0.85),
        "leaf": b.mat("Tree foliage", (70, 104, 48), 0.8, noise=0.6),
        "cone": b.mat("Orange cone plastic", (226, 110, 24), 0.55),
    }


def prism(name: str, xy: list, half_w: float, z_top: list, z_bot: list, mat, parent=None):  # noqa: ANN001, ANN201
    """A strip along a world polyline ``xy`` (half width ``half_w``) between per-sample bottom
    and top heights: road surfaces, kerbs, lines, decks and parapets in one shape."""
    n = len(xy)
    verts, faces = [], []
    for i, (x, y) in enumerate(xy):
        j = min(i, n - 2)
        dx, dy = xy[j + 1][0] - xy[j][0], xy[j + 1][1] - xy[j][1]
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d * half_w, dx / d * half_w
        verts += [(x + nx, y + ny, z_top[i]), (x - nx, y - ny, z_top[i]),
                  (x - nx, y - ny, z_bot[i]), (x + nx, y + ny, z_bot[i])]  # fmt: skip
    for i in range(n - 1):
        a, c = 4 * i, 4 * (i + 1)
        faces += [(a, a + 1, c + 1, c), (a + 3, c + 3, c + 2, a + 2),
                  (a, c, c + 3, a + 3), (a + 1, a + 2, c + 2, c + 1)]  # fmt: skip
    faces += [(0, 3, 2, 1), (4 * (n - 1), 4 * (n - 1) + 1, 4 * (n - 1) + 2, 4 * (n - 1) + 3)]
    return b.mesh(name, verts, faces, mat, parent)


def road(r: dict, m: dict, others: list[dict], pos: dict) -> None:
    """One road: asphalt, edge lines, kerbs (parapets on a bridge), piers under the deck."""
    pts = r["pts"] if (r["level"] or r["kind"] == "curve") else [r["pts"][0], r["pts"][-1]]
    arc = r["s"] if len(pts) == len(r["s"]) else [0.0, r["length"]]
    xy, z, zb = [], [], []
    for (x, y), s in zip(pts, arc):
        xy.append(wxy(x, y))
        h = A.deck_height(r["level"], s, r["length"])
        z.append(SURF + h)
        on_deck = A.RAMP + 6 < s < r["length"] - A.RAMP - 6
        zb.append(max(0.0, SURF + h - 0.06) if on_deck else 0.0)
    name = "Bridge road" if r["level"] else "Asphalt road"
    prism(f"{name} {r['a']}-{r['b']}", xy, ASPHALT_HALF * S, z, zb, m["asphalt"])
    for side in (-1, 1):
        off = side * (ASPHALT_HALF - 1.6) * S
        lxy = _offset(xy, off)
        prism("Road edge line", lxy, 0.0055, [v + 0.002 for v in z], z, m["line"])
        kxy = _offset(xy, side * (ASPHALT_HALF + 1.0) * S)
        top = [v + (0.07 if v > SURF + 0.06 else 0.006) for v in z]
        prism("Road kerb" if not r["level"] else "Bridge kerb and parapet", kxy, 1.0 * S,
              top, [max(0.0, v - 0.03) for v in zb], m["kerb"])  # fmt: skip
    if r["level"]:
        _piers(r, m, others, pos)


def _offset(xy: list, off: float) -> list:
    n = len(xy)
    out = []
    for i, (x, y) in enumerate(xy):
        j = min(i, n - 2)
        dx, dy = xy[j + 1][0] - xy[j][0], xy[j + 1][1] - xy[j][1]
        d = math.hypot(dx, dy) or 1.0
        out.append((x - dy / d * off, y + dx / d * off))
    return out


def _piers(r: dict, m: dict, others: list[dict], pos: dict) -> None:
    """Concrete piers under the flat deck, every ~60 px, clear of other roads and plazas."""
    segs = [(p, q) for o in others if o["i"] != r["i"] for p, q in zip(o["pts"], o["pts"][1:])]
    nxt = A.RAMP + 20.0
    for (x, y), s in zip(r["pts"], r["s"]):
        if s < nxt or s > r["length"] - A.RAMP - 20.0:
            continue
        clear = all(math.dist((x, y), p) > A.PLAZA_R + 10 for p in pos.values()) and all(
            A.seg_point_dist([x, y], p, q)[0] > A.ROAD_HALF + 10 for p, q in segs
        )
        if clear:
            X, Y = wxy(x, y)
            h = SURF + A.DECK_H - 0.06
            b.box("Bridge pier", (X, Y, h / 2), (0.09, 0.09, h), m["concrete"], bevel=0.01)
            nxt = s + 60.0


def plaza(k: int, x: float, y: float, mat, mouths: list[float], m: dict):  # noqa: ANN001, ANN201
    """A junction plaza: surfaced disc, kerb arcs between the road mouths, stop lines."""
    X, Y = wxy(x, y)
    disc = b.cyl(f"Junction plaza {k}", (X, Y, SURF / 2), A.PLAZA_R * S, SURF, mat, vertices=64)
    half = math.asin(min(1.0, (A.ROAD_HALF + 1.5) / A.PLAZA_R))
    gaps = sorted(mouths)
    ang = 0.0
    steps = 96
    run: list = []
    for i in range(steps + 1):
        ang = 2 * math.pi * i / steps
        blocked = any(abs((ang - g + math.pi) % (2 * math.pi) - math.pi) < half for g in gaps)
        if not blocked:
            run.append((X + A.PLAZA_R * S * math.cos(ang), Y + A.PLAZA_R * S * math.sin(ang)))
        if (blocked or i == steps) and len(run) > 1:
            b.tube("Plaza kerb", [(px, py, SURF) for px, py in run], 0.012, m["kerb"])
            run = []
        elif blocked:
            run = []
    for g in gaps:
        cx = X + (A.PLAZA_R - 5) * S * math.cos(g)
        cy = Y + (A.PLAZA_R - 5) * S * math.sin(g)
        line = b.box("Stop line", (cx, cy, SURF + 0.001), (0.022, 2 * ASPHALT_HALF * S, 0.003),
                     m["line"], bevel=0)  # fmt: skip
        line.rotation_euler = (0.0, 0.0, g)
    for i in range(12):  # dashed give-way ring of a mini-roundabout junction
        a0 = 2 * math.pi * i / 12
        pts = [(X + 0.42 * A.PLAZA_R * S * math.cos(a0 + t * 0.3),
                Y + 0.42 * A.PLAZA_R * S * math.sin(a0 + t * 0.3), SURF + 0.0015)
               for t in (0.0, 0.5, 1.0)]  # fmt: skip
        b.tube("Junction ring marking", pts, 0.006, m["line"])
    return disc


def robot_car(m: dict) -> tuple:
    """The purple differential-drive robot car (nose along +X); returns (root, shell)."""
    root = b.root("Purple robot car")
    L, W, H = CAR_L * S, CAR_W * S, CAR_H
    b.box("Robot chassis plate", (0, 0, 0.035), (L * 0.96, W * 0.9, 0.016), m["black"], root,
          bevel=0.006)  # fmt: skip
    shell = b.box("Robot car painted shell", (-L * 0.04, 0, 0.068), (L * 0.84, W * 0.96, 0.05),
                  m["car"], root, bevel=0.02)  # fmt: skip
    for sy in (-1, 1):
        b.cyl("Robot drive wheel", (L * 0.18, sy * (W / 2 + 0.006), 0.034), 0.034, 0.022,
              m["rubber"], root, axis="Y")  # fmt: skip
        b.cyl("Wheel hub", (L * 0.18, sy * (W / 2 + 0.018), 0.034), 0.014, 0.006, m["steel"],
              root, axis="Y")  # fmt: skip
    b.sphere("Rear caster ball", (-L * 0.38, 0, 0.016), 0.016, m["steel"], root)
    b.box("Battery pack", (-L * 0.2, 0, 0.105), (L * 0.32, W * 0.62, 0.028), m["black"], root,
          bevel=0.006)  # fmt: skip
    b.box("Controller board", (L * 0.12, 0, 0.098), (L * 0.26, W * 0.7, 0.008), m["pcb"], root,
          bevel=0)  # fmt: skip
    b.cyl("Lidar mast", (-L * 0.02, 0, 0.125), 0.012, 0.05, m["steel"], root)
    b.cyl("Lidar puck", (-L * 0.02, 0, H), 0.042, 0.032, m["black"], root)
    b.box("Camera module", (L * 0.43, 0, 0.085), (0.03, 0.06, 0.04), m["black"], root,
          bevel=0.004)  # fmt: skip
    b.cyl("Camera lens", (L * 0.45, 0, 0.088), 0.012, 0.012, m["lens"], root, axis="X")
    return root, shell


def town(spots: dict, m: dict, rng) -> dict:  # noqa: ANN001
    """Model buildings and trees in the free blocks between the roads."""
    walls = ("brick", "render_cream", "render_grey")
    for i, (cx, cy, w, d) in enumerate(spots["buildings"]):
        X, Y = wxy(cx, cy)
        W, D = w * S, d * S
        h = 0.2 + 0.08 * rng.random()
        wall = m[walls[(i + rng.randrange(3)) % 3]]
        b.box("Model building walls", (X, Y, h / 2), (W, D, h), wall, bevel=0.008)
        b.box("Model building flat roof", (X, Y, h + 0.008), (W - 0.03, D - 0.03, 0.016),
              m["flat_roof"], bevel=0.004)  # fmt: skip
        b.box("Roof plant housing", (X + W * 0.18, Y - D * 0.12, h + 0.04), (min(W, D) * 0.28,
              min(W, D) * 0.22, 0.05), m["kerb"], bevel=0.006)  # fmt: skip
        for sx in (-1, 1):  # windows on the two long faces
            n = max(1, int((W if W >= D else D) / 0.24))
            for k in range(n):
                t = (k + 0.5) / n - 0.5
                if W >= D:
                    loc, size = (X + t * W, Y + sx * (D / 2 + 0.002), h * 0.62), (0.08, 0.006, 0.07)
                else:
                    loc, size = (X + sx * (W / 2 + 0.002), Y + t * D, h * 0.62), (0.006, 0.08, 0.07)
                b.box("Building window", loc, size, m["window"], bevel=0)
    for cx, cy, size in spots["trees"]:
        X, Y = wxy(cx, cy)
        b.cyl("Model tree trunk", (X, Y, 0.07), 0.018, 0.14, m["bark"])
        b.sphere("Model tree crown", (X, Y, 0.2), size * S * 0.42, m["leaf"], scale=(1, 1, 0.9))
    return {"buildings": len(spots["buildings"]), "trees": len(spots["trees"])}


def environment(m: dict) -> None:
    """Testbed board with a timber edge on a lab floor."""
    b.box("Lab floor", (0, 0, -0.9), (60, 60, 0.1), m["floor"], bevel=0)
    b.box("Road testbed board", (0, 0, -0.06), (12.6, 12.6, 0.12), m["paving"], bevel=0.01)
    for sx, sy, w, d in ((0, 6.36, 12.84, 0.12), (0, -6.36, 12.84, 0.12),
                         (6.36, 0, 0.12, 12.84), (-6.36, 0, 0.12, 12.84)):  # fmt: skip
        b.box("Testbed timber edge", (sx, sy, -0.03), (w, d, 0.18), m["timber"], bevel=0.01)
    for sx in (-6.0, 6.0):
        for sy in (-6.0, 6.0):
            b.box("Testbed trestle leg", (sx, sy, -0.48), (0.25, 0.25, 0.8), m["timber"],
                  bevel=0.01)  # fmt: skip


def fit_camera() -> bpy.types.Object:
    """Oblique perspective camera; distance fitted so the canvas square fills the view."""
    scene = bpy.context.scene
    lo, hi = FRAME_PX
    corners = [Vector((*wxy(x, y), 0.0)) for x in (lo, hi) for y in (lo, hi)]
    el, az = math.radians(ELEVATION), math.radians(AZIMUTH)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    target = Vector((0.0, 0.25, 0.0))
    cam = b.camera(tuple(target + d * 20), tuple(target), LENS)
    cam.data.clip_end = 300
    near, far = 4.0, 80.0
    for _ in range(40):
        mid = (near + far) / 2
        cam.location = target + d * mid
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ok = all(0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0
                 for v in (world_to_camera_view(scene, cam, c) for c in corners))  # fmt: skip
        if ok:
            far = mid
        else:
            near = mid
    cam.location = target + d * far
    bpy.context.view_layer.update()
    return cam


def anchor_angle(scene: dict, k: int, roads: list[dict]) -> float:
    """Direction (canvas rad) from a plaza centre farthest from every road axis through it.

    The parked car lies along one of the plaza's roads, nose or tail towards it, so both each
    road direction and its opposite are avoided, and so is the side a bridge passes over; the
    choice uses the graph and the road plan only (never the route)."""
    pos = {int(kk): v for kk, v in scene["nodes"].items()}
    dirs = []
    for a, bb in scene["edges"]:
        if k in (a, bb):
            o = bb if a == k else a
            a0 = math.atan2(pos[o][1] - pos[k][1], pos[o][0] - pos[k][0])
            dirs += [a0, a0 + math.pi]
    for r in roads:
        if k in (r["a"], r["b"]):
            continue
        near = min(r["pts"], key=lambda p: math.dist(p, pos[k]))
        if math.dist(near, pos[k]) < A.PLAZA_R + A.ROAD_HALF + A.ROAD_GAP:
            dirs.append(math.atan2(near[1] - pos[k][1], near[0] - pos[k][0]))
    best, gap = 0.0, -1.0
    for i in range(16):
        t = -math.pi + i * math.pi / 8
        g = min((abs((t - d + math.pi) % (2 * math.pi) - math.pi) for d in dirs), default=9.0)
        if g > gap:
            best, gap = t, g
    return best


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    sc = rec.scene
    plan = A.road_plan(sc)
    if plan is None:
        raise RuntimeError("G-32 refused: no road plan keeps the graph unambiguous")
    roads = A.road_geometry(sc, plan)
    pos = {int(k): v for k, v in sc["nodes"].items()}
    m = mats()
    environment(m)
    plazas = {}
    for k, (x, y) in pos.items():
        mouths = []
        for r in roads:
            for end, mouth in ((r["a"], r["A"]), (r["b"], r["B"])):
                if end == k:
                    mouths.append(math.atan2(-(mouth[1] - y), mouth[0] - x))
        mat = m["start"] if k == sc["start_node"] else m["goal"] if k == sc["end_node"] else (
            m["asphalt"]
        )
        plazas[k] = plaza(k, x, y, mat, mouths, m)
    for r in roads:
        road(r, m, roads, pos)
    made = town(A.town_spots(sc, roads), m, ctx.rng("g32-town"))
    car, shell = robot_car(m)
    car.rotation_mode = "XYZ"
    track = A.car_track(sc, rec.answer["route"], rec.frames, roads)
    for f, st in enumerate(track):
        X, Y = wxy(st["x"], st["y"])
        car.location = (X, Y, SURF + st["z"])
        car.rotation_euler = (0.0, -math.radians(st["pitch"]), -math.radians(st["heading"]))
        car.keyframe_insert("location", frame=f + 1)
        car.keyframe_insert("rotation_euler", frame=f + 1)
    for fc in car.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    b.studio("art_studio_2k.hdr", 0.4)
    for ob in list(bpy.context.scene.objects):
        if ob.type == "LIGHT":
            bpy.data.objects.remove(ob, do_unlink=True)
    rng = ctx.rng("g32")
    b.area("Board softbox", SOFTBOX["location"], jitter(rng, SOFTBOX["energy"], 0.10),
           SOFTBOX["size"], (0.0, 0.0, 0.0), (1.0, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    cam = fit_camera()
    agent = rec.entity("agent").track

    def agent_anchor(f: int) -> tuple[float, float, float]:
        X, Y = wxy(agent[f]["x"], agent[f]["y"])
        return (X, Y, SURF + 0.09)

    def plaza_anchor(k: int):  # noqa: ANN202
        t = anchor_angle(sc, k, roads)
        r = 0.72 * A.PLAZA_R
        X, Y = wxy(pos[k][0] + r * math.cos(t), pos[k][1] + r * math.sin(t))
        return lambda f: (X, Y, SURF)

    s, t = sc["start_node"], sc["end_node"]
    keys = [f"{p['x']:.1f},{p['y']:.1f},{p['z']:.3f},{p['heading']:.1f}" for p in track]
    return Built(
        camera=cam,
        entity_objects={"agent": [car], "start": [plazas[s]], "goal": [plazas[t]]},
        anchors={"agent": agent_anchor, "start": plaza_anchor(s), "goal": plaza_anchor(t)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": [shell], "start": [plazas[s]], "goal": [plazas[t]]},
        state_key=lambda f: keys[f],
        audit={
            "identity_entities": ["agent", "start", "goal"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": PAINT,
            "road_plan": plan,
            "bridges": sum(r["level"] for r in roads),
            "curved_roads": sum(r["kind"] == "curve" for r in roads),
            "town": made,
            "route": rec.answer["route"],
        },
    )
