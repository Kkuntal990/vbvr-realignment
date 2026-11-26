"""O-55 training design: the eval carpenter's block sculpture (card ``O-55-S1``).

Transferred unchanged: the eval builder ``review_latest.wood_sculpture`` (maple workbench,
carpentry props - folded plan, steel ruler, chisel, curled shavings - and the sculpture of
joined maple blocks with flush walnut dowels, scale 1.05, orthographic camera with
``ortho_scale`` 9.5 at distance 12.5 looking at the sculpture's mid-height) run through
:mod:`.review`, followed by the camera orbit exactly as ``review_closeups.render`` keys it
from the builder's ``camera_trace`` (location + track-to-target per frame). ``review.build``
stops before that step, so it is repeated here.

Synthesised input: ``P["polycube"]`` from the record - the clip's cells, the block count,
the per-frame azimuth (still / linear / still, direction from the parameters) and the TRUE
elevation ``atan(tan e / 0.75)``, at which true cubes show the generator's (z-squashed)
views. The eval fed recovered voxels and azimuths from the bench videos instead.

The camera moves, so the runtime's per-key-frame projection and mask pass see each frame's
own camera; ``state_key`` is the frame's azimuth so held frames render once. Entities: the
sculpture is one task entity (all blocks and dowels); per-block entities would fail the
visibility check on blocks the sculpture itself hides (see the adapter's hidden-block flag).
Its anchor is the centre of the block furthest right on screen at that frame (computed from
the record's azimuth, not from the scene), so a shifted-anchor control always leaves the mask.

Deviations from the eval card: none in the scene. Open eval flag (r2, sample 00000): the
backdrop behind the bench changes colour along the orbit - the camera sees past the 15 x 15
bench into the studio HDRI from different sides. That is what an orbiting camera sees and is
kept; the flag's other half (a flat face-on view at 40 %) came from recovered azimuths and
cannot occur here (azimuths and elevation come from the parameters and are checked per key
frame by the verifier, ``verify.check_o55``).
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-55"
VERSION = "o55-v1"
CARD = "O-55-S1"
SCALE = 1.05  # builder's block pitch (world units per cell)
PROMPT_RULES = [
    (
        "-block sculpture sits fixed on a table.",
        "-block wooden sculpture sits fixed on a carpenter's workbench.",
    ),
]


def block_centres(cells: list[list[int]]) -> list[tuple[float, float, float]]:
    """World centre of every block, as the builder places them."""
    xs, ys, zs = zip(*cells)
    off = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs) - 0.5)
    return [tuple(SCALE * (c - o) for c, o in zip(cell, off)) for cell in cells]


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    cells = rec.scene["cells"]
    az = rec.scene["azimuth"]
    P = {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "polycube": {
            "fit": {"voxels": cells},
            "block_count": len(cells),
            "elevation_deg": rec.scene["true_elevation"],
            "azimuths_deg": az,
        },
    }
    cam, audit = review.build(P, c)
    trace = audit["camera_trace"]
    if len(trace) != rec.frames:
        raise RuntimeError(f"camera trace {len(trace)} != frames {rec.frames}")
    # review_closeups.render: key the orbit, one key per frame, held (constant) between.
    target = Vector(audit["camera_target"])
    for f, location in enumerate(trace, 1):
        cam.location = location
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
    for fc in cam.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()
    blocks = [o for o in bpy.data.objects if o.name.startswith("Joined wooden sculpture block ")]
    dowels = [o for o in bpy.data.objects if o.name.startswith("Flush wooden dowel")]
    if len(blocks) != len(cells) or len(dowels) != len(cells):
        raise RuntimeError(f"builder made {len(blocks)} blocks for {len(cells)} cells")
    centres = block_centres(cells)

    def anchor(f: int) -> tuple[float, float, float]:
        a = math.radians(az[f])
        right = (-math.sin(a), math.cos(a))
        return max(centres, key=lambda q: q[0] * right[0] + q[1] * right[1])

    return Built(
        camera=cam,
        entity_objects={"sculpture": blocks + dowels},
        anchors={"sculpture": anchor},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "identity_entities": [],
            "camera_target": list(audit["camera_target"]),
            "elevation_deg": rec.scene["true_elevation"],
            "azimuths_deg": az,
            "block_count": len(cells),
            "hidden_blocks": rec.scene.get("hidden_blocks"),
        },
        state_key=lambda f: f"az{az[f]:.4f}",
    )
