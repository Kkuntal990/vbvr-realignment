"""Run the eval's generic card path (``render_any.main``) on a synthesised input.

Nine In-Domain eval designs were built by ``render_any``'s generic binder from a card
(environment + object kit + camera elevation) and a recovered ``input.json``. This module
repeats ``main()``'s scene-construction sequence for card layouts without a special
``layout`` key, and stops before rendering, so a training design only has to synthesise
the ``input.json`` from its task record. ``render_any`` keeps state in module globals; they
are reset here for every clip.
"""

from __future__ import annotations

import bpy
import render_any as ra
import render_designs as b
import stage as st

UNSUPPORTED_LAYOUTS = {
    "overlap_loops", "workpiece", "canvas", "sorter", "drop", "manometer", "spin", "tank",
    "paper_ray", "wall_canvas", "rope_lines",
}  # fmt: skip


def reset_globals() -> None:
    """Restore ``render_any``'s module state to its import-time values."""
    ra.S = ra.PLAY / ra.CANVAS
    ra.CENTRE[:] = [ra.CANVAS / 2, ra.CANVAS / 2]
    ra.VERT_LIFT = 0.0
    ra.HEIGHTS.clear()
    ra.BUILT_W.clear()
    ra.ANSWER_RING.clear()


def build(P: dict, card: dict) -> tuple[bpy.types.Object, dict]:
    """Construct the scene for ``P`` under ``card``; returns (camera, framing record)."""
    if card.get("layout") in UNSUPPORTED_LAYOUTS or card.get("review_scene"):
        raise ValueError(f"card layout {card.get('layout')!r} is not the generic path")
    reset_globals()
    env = st.ENVIRONMENTS[card["environment"]]
    calibration = ra.calibrate(
        P,
        env.get("surface", "bench") in ("floor", "ground"),
        card.get("min_element"),
        card.get("max_span"),
    )
    m = st.mats()
    cam, hdri, power = st.build_environment(card["environment"], m)
    if card.get("lens"):
        cam.data.lens = float(card["lens"])
    ra.bind_objects(P, card, m)
    ra.bind_scatter(P, card, m)
    ra.bind_extras(P, card, m)
    n = len([o for o in P.get("objects", []) if max(ra.footprint(o, 0)) > 0])
    fill = card.get("fill", 0.72 if n <= 2 else 0.52)
    framing = ra.aim(cam, card.get("elevation"), P, fill, card.get("camera_height", 0.0))
    framing.update(calibration)
    if card.get("mark_style") == "expanding_ring":
        ra.bind_expanding_ring(P, card, m)
    else:
        ra.bind_annotation(P, card, m)
    b.studio(hdri, power)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    bpy.context.view_layer.update()
    framing["hdri"] = hdri
    return cam, framing


def world_xy(x: float, y: float) -> tuple[float, float]:
    """Canvas pixel -> world plane under the current calibration (after :func:`build`)."""
    return ra.px([x, y])
