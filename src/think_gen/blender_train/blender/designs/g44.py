"""G-44 training design (new, no eval design): a pneumatic tube network on a wall panel.

Concept choice (three candidates, judged on whether a real object can do the source motion:
the agent sits on a node for 6 frames, then is on the next node one frame later, with no
in-between position, 4-6 times, always one level down a tree):

1. **Pneumatic tube network (chosen).** A capsule shot through a pneumatic tube travels at
   5-8 m/s and stops in the next station; on a wall panel ~0.7 m wide every tube run is
   shorter than one frame interval of travel (1/16 s), so the capsule leaving one dock and
   resting in the next one frame later *is* the physical motion, not a stop-motion cheat.
   A tube network with a sending station at the top, diverter docks at the branch points
   and receiving docks at the ends is a tree by construction, which is the task's graph.
2. A bird hopping between the forks of a real tree (canvas flipped so the root is the
   trunk). Rejected: a bird needs several frames of flight per edge (the source has none),
   and branches crossing in depth would make the fork adjacency ambiguous.
3. A marble dropping through a branching gate run (every step goes one level down).
   Rejected: on the shallow source edges (dy 50 px over dx up to 700 px) a rolling marble
   needs 2-12 frames per edge, so the instant jumps cannot be reproduced; the gates also add
   a mechanism the source does not show.

Scene: the painted concrete-block wall of a building plant room; on every node a capsule
dock (painted steel housing with a steel front rim, in the source's node colour - blue, the
green sending dock at the root, the red target dock - with two steel cradle
rings, two guide rails and four screws); grey PVC tubes on the source edges, running behind the
docks with steel clips; the yellow carrier capsule (painted body, two dark felt wear bands,
rubber end caps, a steel latch). Context props placed clear of every dock and tube
(``adapters.g44.prop_spots``): a control box with a display and push buttons, a pressure
gauge, a blower unit, a coil of spare tube on a hook.

Mapping from the source (protected state: tree adjacency and visiting order):

* node centre -> dock centre (canvas px -> wall X/Z at ``S`` units per px); the tree, its
  levels and the start/goal colours are the source's;
* edge -> tube on the source line, behind the docks; where the straight run would pass
  behind a dock it does not serve (source ``edge_under_node``, 1,981 clips) it is routed
  round that dock, and tubes that fan out of one dock at small angles get separate ports
  (``adapters.g44.tube_plan``); clips whose tubes cannot be kept apart are refused;
* agent -> capsule resting in the dock of its node: the source draws the smiley 38 px
  above its node, the capsule sits in the dock (``CAPSULE_DROP`` below its centre);
  timing is the source's (jump between frames 6k + 5 and 6k + 6).

Look: Standard view at ``EXPOSURE_EV``, matte paints, the studio lights replaced by one
softbox in front of the panel (port lesson: AgX and side lights made one paint read as two),
oblique perspective camera from above right, fixed framing of the canvas square
``FRAME_PX`` so every clip of the family looks the same. Nuisance: softbox energy +-10 %.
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
    """``adapters/g44.py`` (layout planner), loaded by path: importing it as a package module
    runs ``adapters/__init__``, which needs pyarrow, absent from Blender's Python (G-3 pattern)."""
    path = Path(__file__).parents[2] / "adapters" / "g44.py"
    spec = importlib.util.spec_from_file_location("blender_train_g44_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = _task_module()

FAMILY = "G-44"
VERSION = "g44-v3"
S = 12 / 1024  # world units per canvas px
FRAME_PX = (60.0, 964.0)  # canvas square the camera frames (node centres lie in 100..924)
CAPSULE_L, CAPSULE_R = 60.0, 7.5  # px
CAPSULE_DROP = 3.5  # px below the dock centre (keeps the housing top visible)
Y_HOUSING = (-0.02, -0.22)  # back, front of a dock housing (wall at y = 0, camera at -y)
Y_CAPSULE = -0.31
Y_TUBE = -0.11
EXPOSURE_EV = -1.0
PAINT_SPECULAR = 0.1
CAMERA_DIR = (0.20, -1.0, 0.24)  # from the target towards the camera
LENS = 50.0
SOFTBOX = {"location": (0.6, -8.0, 7.0), "size": 12.0, "energy": 2600.0}
PAINT = {
    "plain": (82, 112, 170),
    "start": (52, 138, 62),
    "goal": (188, 46, 44),
    "capsule": (226, 186, 18),
}
PROMPT_RULES = [
    (
        "a yellow smiley agent positioned at the green starting node",
        "a yellow carrier capsule resting in the green dock of a pneumatic tube network",
    ),
    (
        "The agent can move along edges, visiting one node per step.",
        "The capsule can travel along the tubes, reaching one dock per step.",
    ),
    (
        "Move the yellow smiley agent from the green starting node to the red ending node",
        "Send the yellow carrier capsule from the green dock to the red dock",
    ),
]


def wxz(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> wall (X, Z)."""
    return (x - 512) * S, (512 - y) * S


def paint(name: str, rgb: tuple, rough: float = 0.62) -> bpy.types.Material:
    """A matte, uniquely named paint (identity colours stay one colour under the softbox)."""
    m = b.mat(name, rgb, rough)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = PAINT_SPECULAR
    return m


def mats() -> dict:
    """Materials of the scene."""
    return {
        "plain": paint("G-44 dock blue paint", PAINT["plain"]),
        "start": paint("G-44 dock green paint", PAINT["start"]),
        "goal": paint("G-44 dock red paint", PAINT["goal"]),
        "capsule": paint("G-44 capsule yellow paint", PAINT["capsule"]),
        # Painted block wall: probe 3's raw Concrete033 texture read nearly black at -1 EV,
        # so the wall is a light, slightly mottled paint instead (identity paints unchanged).
        "wall": b.mat("Painted block wall", (196, 194, 186), 0.88, noise=0.35),
        "steel": b.mat("Satin steel", (150, 156, 158), 0.35, 0.8),
        "pvc": b.mat("Grey PVC tube", (168, 172, 170), 0.42),
        "felt": b.mat("Dark felt wear band", (44, 42, 40), 0.95),
        "rubber": b.mat("Black rubber", (30, 31, 32), 0.75),
        "box": b.mat("Grey enclosure", (122, 128, 132), 0.55),
        "lcd": b.mat("Dark display glass", (18, 26, 30), 0.12, emission=0.15),
        "dial": b.mat("White gauge dial", (232, 230, 222), 0.6),
        "black": b.mat("Black plastic", (26, 27, 28), 0.5),
        "white": b.mat("White plastic", (226, 226, 220), 0.5),
    }


def _rot_x_axis(ob: bpy.types.Object) -> None:
    """Turn a Z-axis primitive so its axis runs along X."""
    ob.rotation_euler = (0.0, math.pi / 2, 0.0)


def dock(k: int, x: float, y: float, hw: float, paint_mat, m: dict) -> tuple:  # noqa: ANN001
    """One capsule dock at node ``k``; returns (root, painted housing)."""
    X, Z = wxz(x, y)
    root = b.root(f"Capsule dock {k}", (X, 0.0, Z))
    w, h = 2 * hw * S, 2 * A.DOCK_HH * S
    depth = Y_HOUSING[0] - Y_HOUSING[1]
    housing = b.box(f"Dock housing {k}", (0, (Y_HOUSING[0] + Y_HOUSING[1]) / 2, 0),
                    (w, depth, h), paint_mat, root, bevel=0.02)  # fmt: skip
    for sz in (-1, 1):
        b.box("Dock front rim", (0, Y_HOUSING[1] - 0.004, sz * (h / 2 - 0.012)), (w + 0.01, 0.012,
              0.024), m["steel"], root, bevel=0.004)  # fmt: skip
    zc = -CAPSULE_DROP * S
    for sx in (-0.62, 0.62):
        ring = b.torus("Dock cradle ring", (sx * hw * S, Y_CAPSULE, zc), CAPSULE_R * S + 0.012,
                       0.011, m["steel"], root)  # fmt: skip
        _rot_x_axis(ring)
    for sy in (-0.045, 0.045):
        b.box("Dock guide rail", (0, Y_CAPSULE + sy, zc - CAPSULE_R * S - 0.012),
              (w * 0.9, 0.018, 0.018), m["steel"], root, bevel=0.004)  # fmt: skip
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.cyl("Dock screw", (sx * (w / 2 - 0.035), Y_HOUSING[1] - 0.004, sz * (h / 2 - 0.035)),
                  0.014, 0.01, m["steel"], root, axis="Y")  # fmt: skip
    return root, housing


def capsule(m: dict) -> tuple:
    """The yellow carrier capsule (axis along X); returns (root, painted body)."""
    root = b.root("Yellow carrier capsule")
    L, r = CAPSULE_L * S, CAPSULE_R * S
    body = b.cyl("Capsule painted body", (0, 0, 0), r, L - 2 * r * 0.55, m["capsule"], root,
                 axis="X")  # fmt: skip
    for sx in (-1, 1):
        b.sphere("Capsule rubber end cap", (sx * (L / 2 - r * 0.55), 0, 0), r * 0.98,
                 m["rubber"], root, scale=(0.55, 1, 1))  # fmt: skip
        b.cyl("Capsule felt wear band", (sx * L * 0.27, 0, 0), r * 1.07, 0.045, m["felt"], root,
              axis="X")  # fmt: skip
    b.box("Capsule steel latch", (0, -r * 0.55, r * 0.78), (0.11, 0.035, 0.03), m["steel"], root,
          bevel=0.008)  # fmt: skip
    return root, body


def tube(e: tuple, path: list, m: dict) -> None:
    """A PVC tube along a canvas polyline, with steel clips along long runs."""
    pts = [(*wxz(x, y),) for x, y in path]
    coords = [(X, Y_TUBE, Z) for X, Z in pts]
    b.tube(f"Pneumatic tube {e[0]}-{e[1]}", coords, A.TUBE_R * S, m["pvc"])
    run = 0.0
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, z1 - z0)
        t = 1.4 - run
        while t < seg:
            u = t / seg
            cx, cz = x0 + (x1 - x0) * u, z0 + (z1 - z0) * u
            clip = b.box("Tube wall clip", (cx, Y_TUBE + 0.005, cz), (0.05, 0.13, 0.12),
                         m["steel"], bevel=0.01)  # fmt: skip
            clip.rotation_euler = (0.0, -math.atan2(z1 - z0, x1 - x0), 0.0)
            t += 1.4
        run = (run + seg) % 1.4


def props(spots: dict, m: dict) -> list[str]:
    """Context props at their free spots (canvas px centres)."""
    made = []
    for name, (x, y) in spots.items():
        X, Z = wxz(x, y)
        w, h = (v * S for v in A.PROP_SIZES[name])
        if name == "control_box":
            b.box("Pneumatic control box", (X, -0.12, Z), (w, 0.24, h), m["box"], bevel=0.03)
            b.box("Control box display", (X - w * 0.12, -0.245, Z + h * 0.18), (w * 0.5, 0.01,
                  h * 0.28), m["lcd"], bevel=0.004)  # fmt: skip
            for i, mat in enumerate(("white", "black", "black")):
                b.cyl("Control push button", (X - w * 0.3 + i * w * 0.3, -0.25, Z - h * 0.22),
                      0.045, 0.03, m[mat], axis="Y")  # fmt: skip
            b.cyl("Cable gland", (X + w * 0.3, -0.12, Z - h / 2 - 0.03), 0.035, 0.07,
                  m["black"])  # fmt: skip
        elif name == "pressure_gauge":
            r = w / 2
            b.cyl("Pressure gauge case", (X, -0.08, Z), r, 0.14, m["steel"], axis="Y")
            b.cyl("Pressure gauge dial", (X, -0.155, Z), r * 0.86, 0.01, m["dial"], axis="Y")
            needle = b.box("Gauge needle", (X + r * 0.25, -0.165, Z + r * 0.12),
                           (r * 0.62, 0.006, 0.018), m["black"], bevel=0)  # fmt: skip
            needle.rotation_euler = (0.0, -0.45, 0.0)
            for i in range(9):
                a = math.radians(225 - i * 33.75)
                b.box("Gauge tick", (X + 0.72 * r * math.cos(a), -0.162, Z + 0.72 * r *
                      math.sin(a)), (0.012, 0.004, 0.04), m["black"], bevel=0)  # fmt: skip
        elif name == "blower":
            r = w / 2
            b.cyl("Blower motor housing", (X, -0.14, Z), r * 0.92, 0.28, m["box"], axis="Y")
            b.torus("Blower grille ring", (X, -0.285, Z), r * 0.7, 0.012, m["steel"], axis="Y")
            b.torus("Blower grille ring", (X, -0.285, Z), r * 0.45, 0.012, m["steel"], axis="Y")
            for i in range(6):
                a = i * math.pi / 3
                spoke = b.box("Blower grille spoke", (X + 0.36 * r * math.cos(a), -0.286,
                              Z + 0.36 * r * math.sin(a)), (0.72 * r, 0.01, 0.014), m["steel"],
                              bevel=0)  # fmt: skip
                spoke.rotation_euler = (0.0, -a, 0.0)
            for sz in (-1, 1):
                b.box("Blower mounting foot", (X, -0.04, Z + sz * r * 0.95), (r * 1.4, 0.08,
                      0.05), m["steel"], bevel=0.01)  # fmt: skip
        elif name == "tube_coil":
            r = w / 2
            b.cyl("Coil hook", (X, -0.08, Z + r * 0.62), 0.03, 0.16, m["steel"], axis="Y")
            for i in range(3):
                b.torus("Spare tube coil", (X, -0.12 - i * 0.05, Z - r * 0.05), r * 0.62,
                        A.TUBE_R * S, m["pvc"], axis="Y")  # fmt: skip
        made.append(name)
    return made


def environment(m: dict) -> None:
    """The plant-room wall the network is mounted on (painted concrete block)."""
    b.box("Painted block wall", (0, 0.15, 0), (40, 0.3, 30), m["wall"], bevel=0)


def fit_camera() -> bpy.types.Object:
    """Perspective camera from ``CAMERA_DIR``; distance fitted so ``FRAME_PX`` fills the view."""
    scene = bpy.context.scene
    lo, hi = FRAME_PX
    corners = [Vector((wx, 0.0, wz)) for wx in wxz(lo, lo)[:1] + wxz(hi, hi)[:1]
               for wz in (wxz(lo, lo)[1], wxz(hi, hi)[1])]  # fmt: skip
    d = Vector(CAMERA_DIR).normalized()
    cam = b.camera(tuple(d * 18.0), (0, 0, 0), LENS)
    cam.data.clip_end = 300
    near, far = 5.0, 80.0
    for _ in range(40):
        mid = (near + far) / 2
        cam.location = d * mid
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ok = True
        for c in corners:
            v = world_to_camera_view(scene, cam, c)
            if not (0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0):
                ok = False
        if ok:
            far = mid
        else:
            near = mid
    cam.location = d * far
    bpy.context.view_layer.update()
    return cam


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    sc = rec.scene
    tubes, problems = A.tube_plan(sc)
    if problems:
        raise RuntimeError(f"G-44 layout refused: {problems[:3]}")
    m = mats()
    environment(m)
    docks, housings = {}, {}
    for key, (x, y) in sc["nodes"].items():
        k = int(key)
        role = "start" if k == sc["start_node"] else "goal" if k == sc["end_node"] else "plain"
        docks[k], housings[k] = dock(k, x, y, A.dock_half_width(sc, k), m[role], m)
    for e, path in tubes.items():
        tube(e, path, m)
    made = props(A.prop_spots(sc, tubes), m)
    cap, body = capsule(m)
    agent = rec.entity("agent")
    node_xy = [(s["x"], s["y"] - A.AGENT_DY) for s in agent.track]  # record agent -> its node
    for f, (x, y) in enumerate(node_xy):
        X, Z = wxz(x, y + CAPSULE_DROP)
        cap.location = (X, Y_CAPSULE, Z)
        cap.keyframe_insert("location", frame=f + 1)
    for fc in cap.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    # Lighting: low world fill + one softbox in front of the panel (no side lights).
    b.studio("art_studio_2k.hdr", 0.35)
    for ob in list(bpy.context.scene.objects):
        if ob.type == "LIGHT":
            bpy.data.objects.remove(ob, do_unlink=True)
    rng = ctx.rng("g44")
    b.area("Panel softbox", SOFTBOX["location"], jitter(rng, SOFTBOX["energy"], 0.10),
           SOFTBOX["size"], (0.0, 0.0, 0.0), (1.0, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    cam = fit_camera()
    s, t = sc["start_node"], sc["end_node"]
    top = -(A.DOCK_HH - 3.0)  # px: housing band above the docked capsule

    def node_anchor(k: int):  # noqa: ANN202
        x, y = sc["nodes"][str(k)]
        X, Z = wxz(x, y + top)
        return lambda f: (X, Y_HOUSING[1], Z)

    def agent_anchor(f: int) -> tuple[float, float, float]:
        X, Z = wxz(*node_xy[f])
        return (X, Y_CAPSULE - CAPSULE_R * S, Z)

    node_of = [str(xy) for xy in node_xy]
    return Built(
        camera=cam,
        entity_objects={"agent": [cap], "start": [docks[s]], "goal": [docks[t]]},
        anchors={"agent": agent_anchor, "start": node_anchor(s), "goal": node_anchor(t)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": [body], "start": [housings[s]], "goal": [housings[t]]},
        state_key=lambda f: node_of[f],
        audit={
            "identity_entities": ["agent", "start", "goal"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": PAINT,
            "tubes_detoured": sum(len(p) > 2 for p in tubes.values()),
            "props": made,
            "route": rec.answer["route"],
            "camera_dir": list(CAMERA_DIR),
        },
    )
