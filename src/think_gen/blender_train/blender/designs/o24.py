"""O-24 training design: the eval domino cascade (card ``O-24-S1``, ``rigid_cascade``).

Kept from the accepted eval design (``review_motion.contact_cascade``, O-24 branch, plus the
``closure_repairs`` green ring): ordinary ivory dominoes (1.02 x 0.26 x 1.6, black divider
and inset pips) standing on end in one straight row on a maple game table, a START label
in front of the first domino, a "DOMINOES" score pad, the oblique orthographic camera
(7, -11, 14) -> (0, 0, 0.5), art-studio HDRI and softbox, the eval Bullet constants
(mass 0.2, friction 0.70 / floor 0.76, restitution 0.005, damping 0.18 / 0.24, 48
substeps, 100 iterations), and a green ring laid
on the table around the last fallen domino. **Solver-owned motion**: a fresh Bullet
simulation per clip, refused (raises) unless its outcome equals the record.

Deviations from the eval card, each for a stated reason:

* **Layout from parameters.** The eval recovered piece centres per bench sample; here the
  row is the record's x centres, centred on the table, at a uniform scale of
  ``H / PX_PER_H`` world units per source px. The source pieces are ~138 px tall, but at
  that faithful scale the narrowest gap (170 px) would leave 0.11 units between the last
  fallen tip and the next domino, hidden behind it from the camera (the O-23 lesson). At
  105 px per H every gap leaves at least 0.73 units of open table, while the widest
  normal spacing (95 px) is 0.74 H face to face and still topples. A uniform scale keeps
  every spacing ratio of the source (gap / spacing >= 1.8).
* **Red-backed dominoes.** The v8 prompt says each domino "falls and turns red". Real
  two-tone dominoes have a coloured back: the back layer here is red, the front (pip) face
  ivory. A domino topples forward onto its pip face, so a fallen domino physically shows
  its red back while a standing one shows ivory to the camera. The eval had pips on both
  faces.
* **"TOO FAR!" card.** The prompt names a red "TOO FAR!" mark on the gap; the source
  draws a red bracket and caption under it. Staged as a red tape line across the gap and a
  paper card with red "TOO FAR!" lying on the table in front of the gap (camera side),
  from the source's frame (adapter ``phase_frames``). The source's orange distance label
  (a float in px) is not staged (adapter flag ``distance_label_not_staged``).
* **Answer ring.** The eval ring appeared from a per-sample frame; here from the source's
  ring frame, with a 0.2 x frame-scale margin (eval 0.15) so more of it shows beside the
  domino lying on it.
* **Framing.** Ortho scale from the row length (``max(9, (0.85 L + 1.3) / 0.72)``, L the
  row length) instead of ``span + 2``; the table grows with the frame (eval 15 x 15 at
  ortho ~11), and the score pad, START label, ring and card scale with the frame so they
  stay legible at 512^2.
* **Push timing and pace.** The eval pushed until frame 20 (bench clips, 15 fps); the source
  tips the first domino 15 deg on frame 11 (0-based), so the scripted push reaches 19.5 deg
  there (Blender frame 12) and then releases. Time scale 1.4 instead of the eval's 1.0:
  at 1.0 the cascade took 8.5 frames per domino (o24-sim1, 180 records), the source 6.

Clip refusal (raises; the runtime records an error instead of shipping a wrong clip): the
simulated fallen / standing sets differ from the record; fall onsets are not strictly
increasing along the row; the cascade has not settled 3 frames before the clip ends; or
the last fallen domino ends less than ``MIN_CLEAR`` from the next standing one.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
import stage as st
from mathutils import Quaternion, Vector
from review_objects import surface

from think_gen.blender_train.blender.common import (
    Built,
    DesignContext,
    jitter,
    lighting,
    ortho_camera,
    phrase_map,
)
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-24"
VERSION = "o24-v2"
CARD = "O-24-S1"
W, DEPTH, H = 1.02, 0.26, 1.6
PX_PER_H = 105.0
YAW = -math.pi / 2  # eval default: local +Y (pip face) points along +X, the fall direction
PUSH_END = 12  # 1-based: the push tilts the first domino 19.5 deg on 0-based frame 11
TIME_SCALE = 1.4  # o24-sim1 at 1.0: 8.5 frames per domino; the source takes 6
FALLEN_DEG, STANDING_DEG = 35.0, 3.0
SETTLE = 2e-3  # world units per frame
MIN_CLEAR = 0.4  # world units of open table between the last fallen domino and the next
IVORY = (224, 215, 189)
BACK_RED = (176, 36, 40)
INK_RED = (178, 32, 36)
PROMPT_RULES = [
    ("Analyze the domino chain",
     "Analyze the chain of ivory dominoes standing on the wooden game table"),
    ("Push the first domino", "Push the domino at START"),
    ("falls and turns red", "falls and lands with its red back facing up"),
    ('that gap will be marked "TOO FAR!" in red',
     'that gap will be marked by a card reading "TOO FAR!" in red'),
    ("circled in green", "circled by a green ring on the table"),
]  # fmt: skip


def layout(rec: TaskRecord) -> dict[str, np.ndarray]:
    """World XY centre per domino id: the source row, centred, at ``H / PX_PER_H``."""
    xs = np.asarray(rec.scene["xs"], float)
    mid = (xs.min() + xs.max()) / 2
    k = H / PX_PER_H
    return {f"domino_{i + 1}": np.array([(x - mid) * k, 0.0]) for i, x in enumerate(xs)}


def simulate(rec: TaskRecord, pos: dict, m: dict) -> tuple[list, dict[str, int]]:
    """Bullet cascade (eval ``contact_cascade`` constants); per-frame poses and onsets."""
    scene = bpy.context.scene
    ids = list(pos)
    ground = 0.012
    floor = b.box("Contact ground", (0, 0, ground - 0.1), (60, 60, 0.2), m["maple"], bevel=0)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.rigidbody.object_add()
    floor.rigid_body.type = "PASSIVE"
    floor.rigid_body.friction = 0.76
    floor.rigid_body.restitution = 0.005
    bodies = {}
    for pid in ids:
        x, y = pos[pid]
        ob = b.box("Collision envelope", (x, y, ground + H / 2), (W, DEPTH, H), m["black"], bevel=0)
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = Quaternion((0, 0, 1), YAW)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.rigidbody.object_add()
        rb = ob.rigid_body
        rb.type, rb.collision_shape, rb.mass = "ACTIVE", "BOX", 0.2
        rb.friction, rb.restitution = 0.70, 0.005
        rb.linear_damping, rb.angular_damping = 0.18, 0.24
        rb.use_margin, rb.collision_margin = True, 0.0005
        rb.use_deactivation = True
        rb.deactivate_linear_velocity, rb.deactivate_angular_velocity = 0.025, 0.04
        bodies[pid] = ob
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = 48, 100
    world.point_cache.frame_start, world.point_cache.frame_end = 1, rec.frames
    world.time_scale = TIME_SCALE
    first = bodies[ids[0]]
    first.rigid_body.kinematic = True
    first.rigid_body.keyframe_insert("kinematic", frame=1)
    first.rigid_body.keyframe_insert("kinematic", frame=PUSH_END)
    first.rigid_body.kinematic = False
    first.rigid_body.keyframe_insert("kinematic", frame=PUSH_END + 1)
    direction = np.array([-math.sin(YAW), math.cos(YAW)])
    axis = Vector((-direction[1], direction[0], 0))
    for f, theta in [
        (1, 0),
        (PUSH_END - 6, 0),
        (PUSH_END - 4, 0.06),
        (PUSH_END - 2, 0.16),
        (PUSH_END, 0.34),
    ]:
        first.rotation_quaternion = Quaternion(axis, theta) @ Quaternion((0, 0, 1), YAW)
        first.keyframe_insert("rotation_quaternion", frame=f)
        p = pos[ids[0]] + direction * (
            DEPTH / 2 - DEPTH / 2 * math.cos(theta) + H / 2 * math.sin(theta)
        )
        first.location = (
            p[0],
            p[1],
            ground + DEPTH / 2 * math.sin(theta) + H / 2 * math.cos(theta),
        )
        first.keyframe_insert("location", frame=f)
    for fc in first.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT" if "kinematic" in fc.data_path else "LINEAR"
    poses, onset = [], {}
    for f in range(1, rec.frames + 1):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        row = {}
        for pid, ob in bodies.items():
            loc, q, _ = ob.evaluated_get(deps).matrix_world.decompose()
            row[pid] = (tuple(loc), tuple(q))
            if pid not in onset and tilt_deg(tuple(q)) > 5.0:
                onset[pid] = f - 1
        poses.append(row)
    for ob in [*bodies.values(), floor]:
        bpy.data.objects.remove(ob, do_unlink=True)
    scene.frame_set(1)
    return poses, onset


def tilt_deg(q: tuple) -> float:
    """Angle between a pose's local up axis and world up."""
    z = (Quaternion(q) @ Vector((0, 0, 1))).z
    return math.degrees(math.acos(max(-1.0, min(1.0, z))))


def corners(pose: tuple) -> np.ndarray:
    """World corners of a domino's collision box at ``pose`` (loc, quat)."""
    loc, q = Vector(pose[0]), Quaternion(pose[1])
    return np.array(
        [
            tuple(loc + q @ Vector((sx * W / 2, sy * DEPTH / 2, sz * H / 2)))
            for sx in (-1, 1)
            for sy in (-1, 1)
            for sz in (-1, 1)
        ]
    )


def check_outcome(rec: TaskRecord, pos: dict, poses: list, onset: dict) -> dict:
    """Refuse the clip unless the simulation reproduces the record (see module docstring)."""
    final = poses[-1]
    ids = list(pos)
    fallen = [p for p in ids if tilt_deg(final[p][1]) > FALLEN_DEG]
    standing = [p for p in ids if tilt_deg(final[p][1]) < STANDING_DEG]
    if fallen != rec.answer["fallen"] or standing != rec.answer["standing"]:
        raise RuntimeError(f"simulated outcome {fallen}/{standing} != record {rec.answer}")
    seq = [onset.get(p) for p in fallen]
    if None in seq or seq != sorted(seq) or len(set(seq)) != len(seq):
        raise RuntimeError(f"fall onsets not increasing along the row: {dict(zip(fallen, seq))}")
    moving = [
        f
        for f in range(1, len(poses))
        if any(
            np.linalg.norm(np.subtract(poses[f][p][0], poses[f - 1][p][0])) > SETTLE for p in ids
        )
    ]
    if moving and moving[-1] > rec.frames - 4:
        raise RuntimeError(f"cascade still moving on frame {moving[-1]} of {rec.frames}")
    last, nxt = fallen[-1], standing[0]
    clear = float(corners(final[nxt])[:, 0].min() - corners(final[last])[:, 0].max())
    if clear < MIN_CLEAR:
        raise RuntimeError(f"last fallen domino ends {clear:.2f} from the next one")
    return {"fallen": fallen, "standing": standing, "gap_clearance": round(clear, 3)}


def domino(pid: str, j: int, m: dict) -> tuple[bpy.types.Object, list]:
    """One two-tone domino (ivory pip face, red back), origin at its centre."""
    root = b.root(f"Ordinary domino {pid}")
    ivory = surface("Ivory domino resin", IVORY, 0.40, 70, 0.004)
    red = surface("Red domino back", BACK_RED, 0.42, 70, 0.004)
    front, back = DEPTH * 0.62, DEPTH * 0.38
    b.box("Ivory domino face layer", (0, DEPTH / 2 - front / 2, 0), (W, front, H), ivory, root,
          bevel=0.04)  # fmt: skip
    b.box("Red domino back layer", (0, -DEPTH / 2 + back / 2, 0), (W, back, H), red, root,
          bevel=0.04)  # fmt: skip
    y = DEPTH / 2 + 0.006
    b.tube("Domino divider", [(-W * 0.41, y, 0), (W * 0.41, y, 0)], 0.010, m["black"], root)
    pips = [(0, 0), (-0.22, -0.17), (0.22, 0.17), (-0.22, 0.17), (0.22, -0.17), (0, 0.17)]
    for half in (-1, 1):
        for px, pz in pips[: (j + half + 3) % 6 + 1]:
            b.cyl(
                "Domino inset pip",
                (px * W, y + 0.001, half * H * 0.25 + pz * H * 0.5),
                0.042,
                0.008,
                m["black"],
                root,
                axis="Y",
            )
    return root, [ob for ob in root.children_recursive if ob.type == "MESH"]


def key_visible(obs: list, first: int, frames: int) -> None:
    """``hide_render`` keyed per frame: hidden before 0-based frame ``first``."""
    for ob in obs:
        for f in range(frames):
            ob.hide_render = f < first
            ob.keyframe_insert("hide_render", frame=f + 1)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: PLR0915
    """Build, simulate, check and keyframe the cascade for one record."""
    rng = ctx.rng("o24")
    m = st.mats()
    pos = layout(rec)
    poses, onset = simulate(rec, pos, m)
    out = check_outcome(rec, pos, poses, onset)
    ids = list(pos)
    pts = np.array(list(pos.values()))
    length = float(np.ptp(pts[:, 0]))
    ortho = max(9.0, (0.85 * length + 1.3) / 0.72)
    k = max(1.0, ortho / 11.0)  # eval props were sized for an ortho scale of ~11
    side = max(15.0, 1.36 * ortho)
    b.box("Game room wood table", (0, 0, -0.2), (side, side, 0.4), m["maple"], bevel=0.06)
    roots = {}
    for j, pid in enumerate(ids):
        root, _ = domino(pid, j, m)
        root.rotation_mode = "QUATERNION"
        for f, row in enumerate(poses, 1):
            loc, q = row[pid]
            root.location = loc
            root.rotation_quaternion = q
            root.keyframe_insert("location", frame=f)
            root.keyframe_insert("rotation_quaternion", frame=f)
        roots[pid] = root
    d0 = np.array([-math.sin(YAW), math.cos(YAW)])
    lab = pos[ids[0]] - d0 * (0.55 + 0.2 * (k - 1))
    b.text("Start label", "START", (lab[0], lab[1], 0.02), 0.18 * k, m["black"])
    pad = (0.27 * ortho, 0.25 * ortho)
    b.box("Game score pad", (*pad, 0.04), (1.6 * k, 1.0 * k, 0.08), m["paperwhite"], bevel=0.02)
    b.text("Score pad title", "DOMINOES", (*pad, 0.09), 0.15 * k, m["black"])

    # Answer ring (eval closure_repairs): around the last fallen domino's final footprint.
    last, nxt = out["fallen"][-1], out["standing"][0]
    c = corners(poses[-1][last])
    cx, cy = (c[:, 0].min() + c[:, 0].max()) / 2, (c[:, 1].min() + c[:, 1].max()) / 2
    rx = (c[:, 0].max() - c[:, 0].min()) / 2 + 0.2 * k
    ry = (c[:, 1].max() - c[:, 1].min()) / 2 + 0.2 * k
    ring = b.tube(
        "Last fallen domino green highlight",
        [
            (cx + rx * math.cos(t * math.tau / 96), cy + ry * math.sin(t * math.tau / 96), 0.04)
            for t in range(97)
        ],
        0.035 * k,
        m["green"],
    )
    phases = rec.scene["phases"]
    key_visible([ring], phases["ring"], rec.frames)

    # "TOO FAR!": red tape across the gap and a card in front of it (camera side).
    x0 = float(c[:, 0].max())
    x1 = float(corners(poses[-1][nxt])[:, 0].min())
    ink = st.tint("Red marker ink", INK_RED, 0.5)
    ty = -W / 2 - 0.3 * k
    tape = [
        b.tube("TOO FAR tape", [(x0, ty, 0.015), (x1, ty, 0.015)], 0.02 * k, ink),
        b.tube("TOO FAR tape end", [(x0, ty - 0.12 * k, 0.015), (x0, ty + 0.12 * k, 0.015)],
               0.02 * k, ink),
        b.tube("TOO FAR tape end", [(x1, ty - 0.12 * k, 0.015), (x1, ty + 0.12 * k, 0.015)],
               0.02 * k, ink),
    ]  # fmt: skip
    mx, cy_card = (x0 + x1) / 2, ty - 0.55 * k
    card = b.box(
        "TOO FAR card", (mx, cy_card, 0.012), (1.5 * k, 0.55 * k, 0.024), m["paperwhite"],
        bevel=0.01,
    )  # fmt: skip
    words = b.text("TOO FAR card text", "TOO FAR!", (mx, cy_card, 0.03), 0.24 * k, ink)
    too_far = [*tape, card, words]
    key_visible(too_far, phases["too_far"], rec.frames)

    cam = ortho_camera((7 + rng.uniform(-0.4, 0.4), -11, 14), (0, 0, 0.5), jitter(rng, ortho, 0.03))
    lighting("art_studio_2k.hdr", jitter(rng, 0.65, 0.12), (0, -3, 10), jitter(rng, 1500, 0.12))

    def top(pid: str):
        def f(frame: int) -> tuple[float, float, float]:
            loc, q = poses[frame][pid]
            v = Quaternion(q) @ Vector((0, 0, H * 0.3))
            return (loc[0] + v.x, loc[1] + v.y, loc[2] + v.z)

        return f

    anchors = {pid: top(pid) for pid in ids}
    anchors["ring"] = lambda frame: (cx, cy - ry, 0.04)
    anchors["too_far"] = lambda frame: (mx, cy_card, 0.03)

    def key(frame: int) -> str:
        shown = (frame >= phases["too_far"], frame >= phases["ring"])
        return repr(
            [shown]
            + [tuple(round(v, 4) for v in poses[frame][p][0] + poses[frame][p][1]) for p in ids]
        )

    entity_objects = {pid: [r] for pid, r in roots.items()}
    entity_objects["ring"] = [ring]
    entity_objects["too_far"] = too_far
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            # Colour identity on the two dominoes flanking the gap: the last fallen one shows
            # its red back, the first standing one its ivory face, so the record's fall /
            # standing colours must render apart. Not every domino: leaning and flat red
            # backs (and ivory faces across the table) differ in shading by more than the
            # same-paint tolerance (o24-probe1: chroma up to 0.28), and the pose itself
            # is already checked by the simulation (tilt > 35 deg = fallen).
            "identity_entities": [last, nxt],
            **out,
            "onset_frame": onset,
            "layout_x": {p: round(float(pos[p][0]), 4) for p in ids},
            "world_per_px": round(H / PX_PER_H, 6),
            "ortho_scale": round(ortho, 3),
        },
        state_key=key,
    )
