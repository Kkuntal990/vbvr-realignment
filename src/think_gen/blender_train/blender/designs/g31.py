"""G-31 training design: the eval "Directed road network" (card ``G-31-S1``, ``marked_network``).

Transferred unchanged: the eval builder ``review_dynamics.network_scene`` with its G-31
branch (maple routing workbench, pale concrete 12.3-unit board, dark one-way rods, white
arrowheads, cream junction discs, matte green START / red DESTINATION endpoint discs with
collision-free text labels from ``review_network_labels``, blue delivery trolley, top-down
orthographic camera, ``art_studio_2k`` HDRI) run through :mod:`.review`; ``P`` (nodes,
edges, start/goal, node route and the per-frame trolley path) is synthesised from the task
record, so node count (4-8), edge count (3-12) and route length (2-7 moves) follow the
parameters.

Deviations from the eval card, each for a stated reason:

* **No travelled-route trail.** The eval laid a cyan tube over every rod the trolley had
  crossed (prompt-review flag ``gt_extra_marks`` on bench 00000: the abstract source draws
  no trail and neither prompt asks for one). A training clip would teach the model to draw
  it, so the tubes are removed (D5).
* **Trolley x ``TROLLEY_SCALE``.** The eval trolley (0.51 x 0.39 units with wheels) spans
  ~19 px at 512^2, under the verifier's 24 px floor (defect class 3, the G-15 robot case);
  scaled it spans ~30 px. It rests on the disc tops (root at ``TROLLEY_Z``) instead of
  sinking its wheels into the discs.
* **Endpoint discs at the training source's node size** (``ENDPOINT_R`` = 39.5 px x 12/1024
  units, eval 0.33 from the bench's smaller nodes), so START/DESTINATION stay visible as a
  coloured rim around the larger trolley.
* **Arrowheads placed on the visible rod.** The eval put each arrow at 0.73 of the
  centre-to-centre length; on the shortest training edges (147 px) that lies under an
  endpoint disc. Here the arrow sits at ``ARROW_AT`` of the rim-to-rim span, ``ARROW_SCALE``
  times the eval size (eval arrow ~11 px long at 512^2), same shape, height and paint.
* **Labels ``LABEL_SIZE``** (eval 0.30, ~8 px capitals at 512^2): the prompt names START and
  DESTINATION, so they must be legible. The eval layout routine places them, with the
  trolley footprint scaled to match.

Rendered under the eval's AgX look (three well-separated hues; matte endpoint and trolley
paints were fitted under it). Light energies get a +-10 % nuisance jitter (D4).
"""

from __future__ import annotations

import math
from contextlib import contextmanager

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-31"
VERSION = "g31-v1"
CARD = "G-31-S1"
S = 12 / 1024
TROLLEY_SCALE = 1.6
ENDPOINT_R = 39.5 * S
DISC_TOP = 0.22  # eval endpoint disc: cylinder at z 0.13, depth 0.18
WHEEL_DROP = 0.12 - 0.075  # eval wheel centre height minus radius (root-local)
TROLLEY_Z = DISC_TOP - WHEEL_DROP * TROLLEY_SCALE
BODY_TOP = 0.24 + 0.11  # eval cargo body centre + half height (root-local)
ARROW_AT = 0.62
ARROW_SCALE = 1.4
LABEL_SIZE = 0.42
ANCHOR_RIM = 0.82  # endpoint anchor at this fraction of the disc radius, image-up of centre
PROMPT_RULES = [
    (
        "a network of nodes connected by directed edges (edges with arrows indicating direction)",
        "a network of discs connected by one-way rods (rods with arrowheads indicating direction)",
    ),
    ("green starting node", "green START disc"),
    ("red ending node", "red DESTINATION disc"),
    ("blue triangular agent positioned at", "blue toy cart positioned on"),
    (
        "The agent can only move along edges in the direction they point",
        "The cart can only move along rods in the direction their arrowheads point",
    ),
    ("from one node to an adjacent node", "from one disc to an adjacent disc"),
    ("Move the blue triangular agent", "Move the blue toy cart"),
]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    sc = rec.scene
    agent = rec.entity("agent")
    path = [[s["x"], s["y"]] for s in agent.track]
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "nodes": sc["nodes"],
        "edges": [{"a": a, "b": b} for a, b in sc["edges"]],
        "start_node": sc["start_node"],
        "goal_node": sc["end_node"],
        "node_route": rec.answer["route"],
        "objects": [{"rgb": list(agent.color), "center": path[0], "path": path}],
    }


@contextmanager
def scaled_labels():
    """Run the eval G-31 branch with the training endpoint, label and trolley sizes."""
    import review_network_labels as NL

    saved = (NL.ENDPOINT_RADIUS, NL.LABEL_SIZE, NL.CART_HALF)
    NL.ENDPOINT_RADIUS = ENDPOINT_R
    NL.LABEL_SIZE = LABEL_SIZE
    NL.CART_HALF = tuple(v * TROLLEY_SCALE for v in saved[2])
    try:
        yield
    finally:
        NL.ENDPOINT_RADIUS, NL.LABEL_SIZE, NL.CART_HALF = saved


def _named(prefix: str) -> list[bpy.types.Object]:
    obs = [o for o in bpy.data.objects if o.name == prefix or o.name.startswith(prefix + ".")]
    return sorted(obs, key=lambda o: (len(o.name), o.name))


def _replace_arrows(rec: TaskRecord) -> int:
    """Rebuild the white arrowheads on the visible rod span (see the module docstring)."""
    import kits as K

    old = _named("Clear white direction arrow")
    if len(old) != len(rec.scene["edges"]):
        raise RuntimeError(f"builder made {len(old)} arrows for {len(rec.scene['edges'])} edges")
    material = old[0].active_material
    for ob in old:
        bpy.data.objects.remove(ob, do_unlink=True)
    nodes = rec.scene["nodes"]
    radius = {rec.scene["start_node"]: ENDPOINT_R, rec.scene["end_node"]: ENDPOINT_R}
    k = ARROW_SCALE
    for a, b in rec.scene["edges"]:
        pa, pb = xy(*nodes[a]), xy(*nodes[b])
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        ra, rb = radius.get(a, 0.24), radius.get(b, 0.24)
        t = ra + ARROW_AT * (d - ra - rb)
        x, y = pa[0] + ux * t, pa[1] + uy * t
        pts = [
            (x + ux * 0.18 * k, y + uy * 0.18 * k),
            (x - ux * 0.12 * k - uy * 0.12 * k, y - uy * 0.12 * k + ux * 0.12 * k),
            (x - ux * 0.12 * k + uy * 0.12 * k, y - uy * 0.12 * k - ux * 0.12 * k),
        ]
        K.prism("Clear white direction arrow", pts, 0.18, 0.19, material)
    return len(old)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = eval_input(rec)
    with scaled_labels():
        cam, audit = review.build(P, review.card(CARD))
    trails = _named("Persistent blue trajectory")
    for ob in trails:
        bpy.data.objects.remove(ob, do_unlink=True)
    arrows = _replace_arrows(rec)
    # Trolley: scale and re-key its per-frame location at the resting height.
    root = bpy.data.objects["Blue delivery trolley"]
    root.animation_data_clear()
    root.scale = (TROLLEY_SCALE,) * 3
    track = rec.entity("agent").track
    for f, s in enumerate(track):
        root.location = (*xy(s["x"], s["y"]), TROLLEY_Z)
        root.keyframe_insert("location", frame=f + 1)
    for fc in root.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    rng = ctx.rng("g31")
    for ob in bpy.context.scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    bpy.context.view_layer.update()

    discs = {}
    for ob in _named("Road junction"):
        name = ob.active_material.name if ob.active_material else ""
        if name.startswith("G-31 start green"):
            discs["start"] = ob
        elif name.startswith("G-31 goal red"):
            discs["goal"] = ob
    if set(discs) != {"start", "goal"}:
        raise RuntimeError(f"endpoint discs not found: {sorted(discs)}")
    body = next(o for o in root.children if o.name.startswith("Blue cargo body"))
    top = TROLLEY_Z + BODY_TOP * TROLLEY_SCALE

    def disc_anchor(eid: str):  # noqa: ANN202
        s = rec.entity(eid).track[0]
        x, y = xy(s["x"], s["y"])
        return lambda f: (x, y + ANCHOR_RIM * ENDPOINT_R, DISC_TOP)

    anchors = {
        "agent": lambda f: (*xy(track[f]["x"], track[f]["y"]), top),
        "start": disc_anchor("start"),
        "goal": disc_anchor("goal"),
    }
    return Built(
        camera=cam,
        entity_objects={"agent": [root], "start": [discs["start"]], "goal": [discs["goal"]]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"agent": [body], "start": [discs["start"]], "goal": [discs["goal"]]},
        state_key=lambda f: f"{track[f]['x']:.2f},{track[f]['y']:.2f}",
        audit={
            "card": CARD,
            "identity_entities": ["agent", "start", "goal"],
            "camera_plane": audit.get("camera_plane"),
            "label_layout": audit.get("label_layout"),
            "trails_removed": len(trails),
            "arrows_rebuilt": arrows,
            "trolley_scale": TROLLEY_SCALE,
            "hdri": audit.get("hdri"),
        },
    )
