"""O-18 training design: the eval "Optics worksheet: ray through glass" (card ``O-18-S1``).

The card's layout ``paper_ray`` is built by ``render_any.bind_paper_ray`` on the card path
of ``render_any.main`` (``designs.generic`` does not run special layouts, so this module
repeats ``main``'s paper_ray sequence): an ``office_desk`` environment, a sheet of graph
paper (8.4 world units for the 1024 px canvas) with an under-sheet, the glass boundary
inked in black with pencil hatching below it, a pencil normal tick, the incident ray in blue
ink with a filled arrowhead, a pencil angle arc with a printed "theta = NN deg" label,
pencilled "AIR" and "GLASS n = ..." notes, and the refracted ray inked in red, growing frame
by frame with a red-capped pen riding its tip; a steel rule, pencil, eraser and protractor
lie beside the sheet; camera ``frame_rect`` at 58 deg, fill 0.9.

Only the input changes. ``P`` is synthesised from the task record: start, hit and end of
the rays from the parameters (the eval recovered them from pixels), the surface on row 512,
and the per-frame tip of the red ray (``red_annotations``) from the record's growth
``(f - 15) / 39``.

Generalised (plan 6.2, "O-18's angle labels"): the eval read each bench sample's angle
label off its frames into the card (``angle_labels``) and showed it for 13 frames of its
35-frame bench clips. Here the label is the source generator's own text,
``f"{theta_incident:.0f}"`` from the parameters, shown for the record's label frames (0-26
of 70, the source's). The "GLASS n = ..." note prints the refractive index exactly as the
v8 prompt states it (two decimals), where the eval printed ``f"{n:g}"``.

Nothing is dropped: the label, arc, hatching and arrowheads the source draws all have a
pencil / ink counterpart on the worksheet, as in the eval.
"""

from __future__ import annotations

import re

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-18"
VERSION = "o18-v1"
CARD = "O-18-S1"
INK_Z = 0.012 + 0.0014  # bind_paper_ray: paper top zp + ink lift
SURFACE_ANCHOR_PX = (256.0, 512.0)  # on the boundary line, clear of rays and notes
PROMPT_RULES = [
    (
        "A light ray enters glass from air.",
        "On an optics worksheet, a light ray inked in blue enters glass from air.",
    ),
    ("extending to the image edge", "extending to the edge of the grid"),
]
N_GLASS = re.compile(r"refractive index is ([0-9]+\.[0-9]+)")


def n_text(prompt: str) -> str:
    """The refractive index exactly as the v8 prompt writes it."""
    m = N_GLASS.search(prompt)
    if m is None:
        raise ValueError("prompt states no refractive index")
    return m.group(1)


def builder_input(rec: TaskRecord) -> tuple[dict, dict]:
    """The eval builder's ``P`` and card for this record."""
    sc = rec.scene
    hit = list(sc["hit"])
    tips = rec.entity("refracted_head_l").track
    ann = [[{"polygon": [hit, [s["x"], s["y"]]]}] if s.get("visible", True) else [] for s in tips]
    P = {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "boundary": [0, sc["surface_row"] / 2, 511, sc["surface_row"] / 2],
        "ray_start": list(sc["ray_start"]),
        "ray_hit": hit,
        "ray_end": list(sc["ray_end"]),
        "red_annotations": ann,
        "optical_coefficient": float(n_text(rec.prompt)),
    }
    card = dict(review.card(CARD))
    card["angle_labels"] = {"0": sc["angle_label"].split("= ")[1].rstrip("°")}
    card["label_frames"] = int(sc["label_frames"][1]) + 1
    return P, card


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import render_any as ra
    import render_designs as b
    import stage as st

    from think_gen.blender_train.blender.designs import generic

    P, card = builder_input(rec)
    generic.reset_globals()
    # render_any.main, paper_ray branch: a sheet on a desk at a set size, centred canvas.
    ra.S = float(card.get("paper_span", 8.4)) / ra.CANVAS
    ra.CENTRE[0], ra.CENTRE[1] = ra.CANVAS / 2, ra.CANVAS / 2
    m = st.mats()
    cam, hdri, power = st.build_environment(card["environment"], m)
    if card.get("lens"):
        cam.data.lens = float(card["lens"])
    ra.bind_paper_ray(P, card, m)
    half = 1024 * ra.S * 0.56
    framing = ra.frame_rect(
        cam, -half, -half, half, half, float(card.get("elevation", 56)), card["fill"]
    )
    b.studio(hdri, power)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    objs = bpy.data.objects
    note = objs["Glass note"]
    note.data.body = f"GLASS  n = {n_text(rec.prompt)}"
    bpy.context.view_layer.update()

    ref = rec.entity("refracted_ray")
    hit = rec.scene["hit"]
    start, end = rec.scene["ray_start"], rec.scene["ray_end"]

    def on_paper(p) -> tuple[float, float, float]:
        x, y = ra.px(p)
        return (x, y, INK_Z)

    def ref_anchor(f: int) -> tuple[float, float, float]:
        u = max(float(ref.state(f).get("scale", 0.0)), 1e-3) / 2
        return on_paper([hit[0] + (end[0] - hit[0]) * u, hit[1] + (end[1] - hit[1]) * u])

    mid_inc = on_paper([(start[0] + hit[0]) / 2, (start[1] + hit[1]) / 2])
    surface_pt = on_paper(SURFACE_ANCHOR_PX)
    ray, head = objs["Refracted ray"], objs["Refracted arrowhead"]
    ink = objs["Refracted ink"]
    inc, inc_head = objs["Incident ray"], objs["Incident arrowhead"]

    def state_key(f: int) -> str:
        return f"{ref.state(f).get('scale', 0.0)}:{f <= rec.scene['label_frames'][1]}"

    return Built(
        camera=cam,
        entity_objects={
            "glass_surface": [objs["Boundary line"]],
            "incident_ray": [inc, inc_head],
            "refracted_ray": [ray, head],
        },
        anchors={
            "glass_surface": lambda f: surface_pt,
            "incident_ray": lambda f: mid_inc,
            "refracted_ray": ref_anchor,
        },
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={"incident_ray": [inc], "refracted_ray": [ink]},
        state_key=state_key,
        audit={
            "card": CARD,
            "builder": "render_any.bind_paper_ray",
            "hdri": hdri,
            "identity_entities": ["incident_ray", "refracted_ray"],
            "angle_label": rec.scene["angle_label"],
            "label_frames": card["label_frames"],
            "glass_note": note.data.body,
            "framing": framing,
        },
    )
