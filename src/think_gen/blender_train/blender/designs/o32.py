"""O-32 training design: the eval backyard trajectory (card ``O-32-S1``, ``backyard_trajectory``).

Transferred: the eval builder ``review_continued.backyard`` run through :mod:`.review`
(close-cut lawn, picket fence with cross rails, three terracotta planters, rubber play ball
with a moulded seam, maple timber at the eval's height, the eval's oblique orthographic
"cake" camera framed on the route, art-studio HDRI). ``P["bearing"]`` (per-frame ball centre
and its 40 px source radius) is synthesised from the task record, so the route follows the
fitted rolling rule over 8-17 platforms.

Deviations from the eval card, each for a stated reason:

* **Platforms restored (D5, Appendix A "builder ignores platforms").** The eval laid one
  continuous curved plank run along the recovered path and two walnut end pads, dropping the
  source's 8-17 separate platforms, which the prompt names ("from one platform to the next,
  landing on each platform in sequence ... the final platform"). Each platform is a square
  maple pad at its recorded position and direction, top flush with the eval run (the ball
  rests at the eval height). Pads are ``PAD_FRAC`` of the clip's shortest platform spacing
  across (source 0.2 units = 50-71 % of the spacing; enlarged so the smallest pads are not
  5 px specks at 512^2); the gaps between pads stay visible, and non-adjacent platforms are
  at least 1.71 spacings apart over all 10,000 clips, so pads never touch.
* **No trajectory stripe, no START / FINISH lettering.** Neither the source nor the v8 prompt
  has a drawn route or labels; the stripe would show the path before the ball travels it (the
  G-31 trail precedent). The route is legible from the pad chain itself.
* **Lawn extended** to ``LAWN`` units (grain unchanged): the eval lawn ended a few units
  past the route, so the oblique camera showed a grey void beside narrow routes and behind
  the fence (probe o32-probe1).
* **Ball rolls about the axis perpendicular to its motion** (the eval spun it about world X
  whatever its heading, which reads as skidding on diagonal legs).

Only the ball is a verified entity: platforms are static scene structure (record role
``static``); the ball's anchor on the last frame checks that it rests on the final pad.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-32"
VERSION = "o32-v1"
CARD = "O-32-S1"
S = 12 / 1024
BALL_R_PX = 40.0
BASE_Z = 0.20  # eval run plank centre height (0.12 thick: top at 0.26)
PAD_TOP = 0.26  # pads stand on the lawn, top flush with the eval run (the eval planks floated)
PAD_FRAC = 0.75
LAWN = 40.0  # units (eval: route bounds + 3)
BALL_Z_OFF = 0.065  # eval: ball centre = BASE_Z + 0.065 + radius
REMOVE = (
    "Curved garden run plank",
    "Visible trajectory stripe",
    "Garden route platform",
    "Garden route endpoint",
)
PROMPT_RULES = [
    ("Animate the ball rolling", "Animate the rubber play ball rolling"),
    ("from one platform to the next", "from one wooden garden pad to the next"),
    ("landing on each platform in sequence", "landing on each pad in sequence"),
    ("coming to rest on the final platform", "coming to rest on the final pad"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    track = rec.entity("ball").track
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "bearing": {"path": [[s["x"], s["y"]] for s in track], "radius_px": BALL_R_PX},
    }


def _remove(prefix: str) -> int:
    import bpy

    obs = [o for o in bpy.data.objects if o.name == prefix or o.name.startswith(prefix + ".")]
    for ob in obs:
        bpy.data.objects.remove(ob, do_unlink=True)
    return len(obs)


def extend_lawn() -> float:
    """Grow the eval lawn to ``LAWN`` units with the same grass grain; returns its old size.

    The eval lawn covered the route bounds + 3 units, so the oblique camera saw the grey void
    beside narrow routes and beyond the fence. The noise switches from the lawn's generated
    (0..1 across the box) to object coordinates, scaled so the grain is unchanged.
    """
    import bpy
    from mathutils import Matrix

    lawn = bpy.data.objects["Garden lawn"]
    size = (lawn.dimensions.x + lawn.dimensions.y) / 2
    mat = lawn.active_material
    nt = mat.node_tree
    noise = next(n for n in nt.nodes if n.type == "TEX_NOISE")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = noise.inputs["Scale"].default_value / size
    # Scale the mesh itself (object scale stays 1), so object coordinates are in units.
    f = LAWN / size
    lawn.data.transform(Matrix.Diagonal((f, f, 1.0, 1.0)))
    lawn.data.update()
    return size


def pads(rec: TaskRecord) -> list[dict]:
    """World centre, side and yaw of every platform pad."""
    plats = [e for e in rec.entities if e.kind == "platform"]
    plats.sort(key=lambda e: e.attrs["index"])
    centres = [xy(e.track[0]["x"], e.track[0]["y"]) for e in plats]
    spacing = min(math.dist(a, b) for a, b in zip(centres, centres[1:]))
    out = []
    for e, c in zip(plats, centres):
        pts = e.geom.params["points"]
        # Edge direction of the source square on screen (y down) -> world yaw (y up).
        ex, ey = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        out.append(
            {"id": e.id, "centre": c, "side": PAD_FRAC * spacing, "yaw": math.atan2(-ey, ex)}
        )
    return out


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - DesignContext -> Built
    """Build the scene for one record (inside Blender)."""
    import bpy
    import render_designs as b
    import stage as st
    from mathutils import Quaternion, Vector

    from think_gen.blender_train.blender.common import Built, jitter, phrase_map
    from think_gen.blender_train.blender.designs import review

    P = eval_input(rec)
    cam, audit = review.build(P, review.card(CARD))
    removed = {name: _remove(name) for name in REMOVE}
    lawn_size = extend_lawn()
    m = st.mats()
    pad_objs = []
    for pd in pads(rec):
        ob = b.box(
            f"Wooden garden pad {pd['id']}",
            (*pd["centre"], PAD_TOP / 2),
            (pd["side"], pd["side"], PAD_TOP),
            m["maple"],
            bevel=0.02,
        )
        ob.rotation_euler.z = pd["yaw"]
        pad_objs.append(ob)
    # Ball: re-key rotation so it rolls about the axis perpendicular to its heading.
    root = bpy.data.objects["Rigid garden play ball"]
    radius = BALL_R_PX * S
    track = rec.entity("ball").track
    pts = [xy(s["x"], s["y"]) for s in track]
    root.rotation_mode = "QUATERNION"
    q = Quaternion()
    for f, (x, y) in enumerate(pts):
        if f:
            d = Vector((x - pts[f - 1][0], y - pts[f - 1][1], 0.0))
            if d.length > 1e-9:
                axis = Vector((0.0, 0.0, 1.0)).cross(d).normalized()
                q = Quaternion(axis, d.length / radius) @ q
        root.location = (x, y, BASE_Z + BALL_Z_OFF + radius)
        root.rotation_quaternion = q
        root.keyframe_insert("location", frame=f + 1)
        root.keyframe_insert("rotation_quaternion", frame=f + 1)
    scene = bpy.context.scene
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    rng = ctx.rng("o32")
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    bpy.context.view_layer.update()
    body = next(o for o in root.children if o.name.startswith("Rubber play ball"))
    top = BASE_Z + BALL_Z_OFF + radius
    return Built(
        camera=cam,
        entity_objects={"ball": [root]},
        anchors={"ball": lambda f: (*pts[f], top)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"ball": [body]},
        state_key=lambda f: f"{pts[f][0]:.4f},{pts[f][1]:.4f}",
        audit={
            "card": CARD,
            "identity_entities": ["ball"],
            "camera_plane": audit.get("camera_plane"),
            "removed": removed,
            "pads": len(pad_objs),
            "eval_lawn_size": round(lawn_size, 3),
            "pad_side": round(pads(rec)[0]["side"], 4),
            "hdri": audit.get("hdri"),
        },
    )
