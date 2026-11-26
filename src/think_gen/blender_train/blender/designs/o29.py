"""O-29 training design: the eval billiard-ball groups (card ``O-29-S1``, ``billiard_ball_groups``).

Transferred unchanged: the eval builder ``review_billiards.scene`` run through
:mod:`.review` - a blue-baize pool table on a slate bed with mahogany rails, cushions,
mother-of-pearl sights and leather pockets on a wood floor, a maple cue and blue chalk,
the walnut score display ("A n   TOTAL m", switched per frame), glossy coated resin balls
with a cream maker's stamp that roll (quaternion from the travelled distance), group A red,
every other group green, absorbed balls turning red on the merge frame
(``closure_repairs.absorption_material``), the 59 deg close perspective camera at fill 0.95
and the review studio lighting with linear location keys.

Generalised: the eval fed the builder's motion planner (``review_billiards_motion.plan``)
ball centres recovered from the five bench videos and a fixed ball radius (16.5 source px).
Here the planner is replaced by ``adapters.o29.staging_plan`` - the same staging (keep every
ball; A slides as one rigid group toward the target group's centroid and stops at first
ball contact on the source merge frame; next leg from there) fed from the record: ball
centres from the parameters' grid layout, the clip's own ``ball_radius``, the record's merge
frames, A's progress linear between the leg's first moving frame and its merge frame (the
source moves at constant speed). ``review_billiards.plan`` is swapped for that plan while the
builder runs; nothing else in the builder changes.

Colour (probe o29-probe1): under the eval's AgX look the same red paint rendered with
rg-chromaticity up to 0.16 apart between groups (AgX bends hue with intensity on the glossy
balls), failing the same-paint identity check; the Standard view at ``EXPOSURE_EV`` keeps
displayed colour proportional to albedo. Anchors: each group's anchor is its right-most
ball, so the verifier's 25 px anchor-shift control leaves the group (from the first ball
of a small group it landed on a neighbouring ball of the same group: a blind control).

Distant lights (v3): the bulk1 pilot failed 3 of its first 100 clips on the same-paint check
(on the last frame every ball is red; one group's balls rendered 0.035-0.042 apart in
chromaticity from another's, value x1.06-1.14). The review studio's window (-3, -4, 8), fill
(4, 2, 6) and softbox (0, -3, 10) are aimed at the canvas centre from 7-10 units away, over
groups spread up to 6 units around it, so each group saw its own mix of the three lights
(the softbox is warm, the others white). Every area light is now ``LIGHT_DISTANCE`` x
farther from the centre along its own direction, with that factor on its size and its
square on its power: from the centre each light keeps its direction, angular size and
radiance (same look and highlights), and over the table the light is near-uniform.

Satin resin (v3): with the light even, o29-probe3 passed 8/8 at value x1.05 at worst, but one
group still read up to 0.032 from another in chromaticity, and not by position: per ball, a
back-row ball partly hidden by the row in front shows only its upper half, which on the eval's
glossy coated resin mirrors the bright sky and softbox (0.004-0.011 linear of white-blue into
red's near-zero green and blue channels), so a group's median followed its row layout. The
balls keep a soft highlight but reflect about half as much (``BALL_ROUGH``, ``BALL_SPEC``,
``BALL_COAT``).

Deviation forced by the staging (not by the look): the source draws A sliding *under*
groups it is not absorbing and teleports the merged cluster to the target's centre. The
natural scene keeps rigid balls, so a clip whose approach would push balls through each
other is handled by ``staging_plan`` (detour or refusal, see there).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/o29.py`` by path: the ``adapters`` package imports ``params`` (pyarrow),
    which Blender's Python does not have."""
    name = "think_gen_blender_train_o29_adapter"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "o29.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


FAMILY = "O-29"
VERSION = "o29-v3"
EXPOSURE_EV = -1.0
# Every area light moved this many times farther from the table centre (v3, see the module
# docstring): k x size, k^2 x power, so the table centre sees the same lighting.
LIGHT_DISTANCE = 20.0
# Ball resin finish (v3; eval: Roughness 0.17, Specular IOR Level 0.5, Coat Weight 0.48,
# Coat Roughness 0.10): a satin resin, see the module docstring.
BALL_ROUGH, BALL_SPEC, BALL_COAT = 0.3, 0.2, 0.15
CARD = "O-29-S1"
A_RGB = [190, 24, 24]  # eval ball colours
OTHER_RGB = [26, 130, 54]
PROMPT_RULES = [
    ("ball clusters with different numbers of balls",
     "groups of billiard balls with different numbers of balls"),
    ("and a global TOTAL label", "and a score display showing the TOTAL"),
    ("Control the red cluster A to absorb other clusters",
     "Control the red group A to absorb the other groups"),
    ("You can only absorb clusters that are smaller than the red cluster",
     "You can only absorb groups that are smaller than the red group"),
    ("absorb all clusters step by step", "absorb all groups step by step"),
]  # fmt: skip
ADAPTATION = (
    "Source counts, absorption order and merge frames retained. Balls keep their places in "
    "their group; A slides as one group to first contact with the target on the source "
    "merge frame, where the target's balls turn red and join A. Staged grouping, not a "
    "free-dynamics pool shot."
)


def distant_lights(k: float) -> list[str]:
    """Move every area light ``k`` times farther from the world origin (the canvas centre).

    Position x k, size x k, power x k^2: from the origin each light keeps its direction,
    angular size and radiance, so the lighting there is unchanged, while the irradiance over
    the table becomes near-uniform (the eval window, fill and softbox stand 7-10 units from
    the origin, aimed at it, over balls spread up to 6 units around it).
    """
    moved = []
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.data.type == "AREA":
            ob.location = ob.location * k
            ob.data.size *= k
            ob.data.size_y *= k
            ob.data.energy *= k * k
            moved.append(ob.name)
    return moved


def satin_balls() -> list[str]:
    """Give every ball resin (``Polished resin <id>``) the ``BALL_*`` finish."""
    done = []
    for mat in bpy.data.materials:
        if not mat.name.startswith("Polished resin ") or not mat.use_nodes:
            continue
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = BALL_ROUGH
        bsdf.inputs["Specular IOR Level"].default_value = BALL_SPEC
        bsdf.inputs["Coat Weight"].default_value = BALL_COAT
        done.append(mat.name)
    return done


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    ad = _load_adapter()
    plan = ad.staging_plan(rec)
    motion = dict(plan, adaptation=ADAPTATION)
    motion["balls"] = [
        dict(b, rgb=A_RGB if b["group"] == 0 else OTHER_RGB, source_rgb=None) for b in plan["balls"]
    ]
    import review_billiards

    original = review_billiards.plan
    review_billiards.plan = lambda P: motion
    try:
        c = review.card(CARD)
        P = {
            "family": rec.family,
            "sample": "0",
            "frames": rec.frames,
            "fps": rec.fps,
            "source_prompt": rec.prompt,
            "source_sha256": "",
            "view_transform": "Standard",
        }
        cam, audit = review.build(P, c)
    finally:
        review_billiards.plan = original
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    distant = distant_lights(LIGHT_DISTANCE)
    satin = satin_balls()
    if len(satin) != len(plan["balls"]):
        raise RuntimeError(f"{len(satin)} resin materials for {len(plan['balls'])} balls")
    bpy.context.view_layer.update()
    r = plan["radius"]
    by_cluster: dict[str, list[int]] = {}
    for i, b in enumerate(plan["balls"]):
        by_cluster.setdefault(b["id"].rstrip("0123456789"), []).append(i)
    roots = {b["id"]: bpy.data.objects["Billiard ball " + b["id"]] for b in plan["balls"]}
    entity_objects, identity, anchors = {}, {}, {}
    for letter, idx in by_cluster.items():
        eid = plan["balls"][idx[0]]["id"]
        obs = [roots[plan["balls"][i]["id"]] for i in idx]
        entity_objects[eid] = obs
        identity[eid] = [
            ch for o in obs for ch in o.children if ch.name.startswith("Rigid resin billiard ball")
        ]
        paths = [plan["paths"][i] for i in idx]

        def right_ball(f: int, paths: list = paths) -> tuple[float, float, float]:
            q = max((p[f] for p in paths), key=lambda q: q[0])
            return (q[0], q[1], r + 0.018)

        anchors[eid] = right_ball
    counts = plan["counts"]

    def state_key(f: int) -> str:
        return json.dumps([counts[f], [[round(v, 5) for v in p[f]] for p in plan["paths"]]])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": list(entity_objects),
            "minimum_clearance_m": plan["minimum_clearance"],
            "detours": plan.get("detours", []),
            "ball_radius_m": r,
            "distant_lights": [distant, LIGHT_DISTANCE],
            "ball_finish": [BALL_ROUGH, BALL_SPEC, BALL_COAT],
        },
    )
