"""O-19 training design: the eval bench mirror (card ``O-19-S1``, ``aquarium_optics``).

The card names ``review_continued.optics`` (``aquarium_optics``), but for ``family ==
"O-19"`` that builder returns ``review_mirror_o19.mirror_bench`` (owner review 2026-09-25:
"the mirror must read as a mirror"). That is the builder of every r2 release clip, and it
is transferred unchanged through :mod:`.review`: a silvered mirror face-up in a walnut
frame on a maple optics bench, the source diagram staged in the vertical plane ``y = 0``
under a 30 deg ortho camera whose z stretch puts every beam point on its source pixel,
a hanging laser module at the ray start, a dark normal pin at the hit, brass weight,
chess pawn, rubber duck and vase standing on the mirror (each reflected), a back-wall
window seen in the mirror, a small aquarium placed off the beams, and a standing
"MIRROR R = ..." placard. The reflected beam grows ``(f - 5) / 24`` from frame 6, which
is the source timing measured for this family (adapter ``o19``).

Only the input changes. ``P`` is synthesised from the task record:

* ``ray_start`` is where the source ray enters the canvas, not the generator's start: on
  4,327 of 10,000 clips (incidence above ~47 deg) the generator starts the ray off-canvas
  (``x`` down to -2105), where the eval's pixel-recovered start never was. The laser
  module then sits at the left image edge, as it did in the eval samples; on the other
  clips it hangs inside the frame at ``y = 50``.
* ``boundary`` puts the mirror on row 512 (the generator's hit row on all 10,000 clips);
  the builder re-derives the hit from start, end and row, which gives exactly (512, 512).
* ``optical_coefficient`` is the reflectivity STRING of the v8 prompt (e.g. ``"0.30"``),
  so the placard prints exactly what the prompt states; the builder only prints it.

Not rendered (flags in the record): the angle arc and "theta = NN deg" label the source
shows on frames 0-12, and the arrowheads. The laser beams keep the eval's emission
colours (blue incident, red reflected); the reflectivity does not change the source
drawing, so it does not change the beam either.
"""

from __future__ import annotations

import re

import numpy as np

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-19"
VERSION = "o19-v1"
CARD = "O-19-S1"
PROMPT_RULES = [
    ("Given the mirror reflectivity", "Given the reflectivity of the silvered bench mirror"),
    ("reflected ray", "reflected laser beam"),
]
REFLECTIVITY = re.compile(r"reflectivity = ([0-9]+(?:\.[0-9]+)?)")
MIRROR_ANCHOR_PX = (256.0, 512.0)  # on the mirror line, clear of beams and props


def reflectivity_text(prompt: str) -> str:
    """The reflectivity exactly as the v8 prompt writes it."""
    m = REFLECTIVITY.search(prompt)
    if m is None:
        raise ValueError("prompt states no reflectivity")
    return m.group(1)


def builder_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    sc = rec.scene
    return {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "boundary": [0, sc["mirror_row"] / 2, 511, sc["mirror_row"] / 2],
        "ray_start": list(sc["ray_start"]),
        "ray_end": list(sc["ray_end"]),
        "ray_hit": list(sc["hit"]),
        "optical_coefficient": reflectivity_text(rec.prompt),
    }


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import review_mirror_o19 as mo

    c = review.card(CARD)
    P = builder_input(rec)
    cam, audit = review.build(P, c)
    objs = bpy.data.objects
    beam = objs["Growing outgoing ray"]
    incident = objs["Incident collimated light trace"]
    mirror = objs["Silvered mirror"]
    ref = rec.entity("reflected_ray")
    start = np.array(rec.scene["ray_start"], float)
    hit = np.array(rec.scene["hit"], float)
    end = np.array(rec.scene["ray_end"], float)

    def on_plane(px) -> tuple[float, float, float]:
        return tuple(float(v) for v in mo._world(px))

    def ref_anchor(f: int) -> tuple[float, float, float]:
        u = float(ref.state(f).get("scale", 0.0))
        return on_plane(hit + (end - hit) * max(u, 1e-3) / 2)

    mid_inc = on_plane((start + hit) / 2)
    mirror_pt = on_plane(MIRROR_ANCHOR_PX)

    def state_key(f: int) -> str:
        return str(ref.state(f).get("scale", 0.0))

    return Built(
        camera=cam,
        entity_objects={
            "mirror": [mirror],
            "incident_ray": [incident],
            "reflected_ray": [beam],
        },
        anchors={
            "mirror": lambda f: mirror_pt,
            "incident_ray": lambda f: mid_inc,
            "reflected_ray": ref_anchor,
        },
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"incident_ray": [incident], "reflected_ray": [beam]},
        state_key=state_key,
        audit={
            "card": CARD,
            "builder": "review_mirror_o19.mirror_bench",
            "identity_entities": ["incident_ray", "reflected_ray"],
            "placard": "MIRROR  R = " + P["optical_coefficient"],
            "tank_x": audit.get("tank_x"),
            "derived_hit_px": audit.get("derived_hit_px"),
        },
    )
