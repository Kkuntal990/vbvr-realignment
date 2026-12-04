"""Shared physical carriers for intrinsically representational task families."""

from __future__ import annotations

import actors
import archetypes as arch
import numpy as np

FINISHES = {
    "label_card": ("paper", (235, 228, 209), (168, 135, 99), 0.70),
    "ceramic_cutout": ("glaze", (221, 218, 205), (165, 108, 66), 0.28),
    "fabric_patch": ("weave", (221, 220, 204), (118, 139, 128), 0.91),
    "leather_patch": ("leather", (204, 178, 139), (109, 72, 46), 0.63),
    "circuit_plate": ("circuit", (183, 209, 190), (169, 141, 70), 0.52),
    "metal_blank": ("metal", (205, 211, 209), (114, 123, 127), 0.45),
    "glass_piece": ("glass", (208, 223, 219), (154, 122, 75), 0.22),
    "wooden_block_kit": ("wood", (211, 191, 153), (131, 94, 54), 0.65),
    "foam_cutout_kit": ("rubber", (219, 220, 205), (100, 118, 118), 0.78),
    "sign_blank_kit": ("glaze", (224, 229, 224), (124, 134, 136), 0.35),
}


def build(builder, design):
    carrier = design.get("task_carrier")
    if not carrier:
        return None
    actor = carrier["actor"].removeprefix("proc:").removeprefix("natural:")
    if actor not in FINISHES:
        raise ValueError(f"No physical task carrier for {actor}")
    finish, face, edge, rough = FINISHES[actor]
    bounds = getattr(builder, "natural_content_bounds_local", None)
    if bounds:
        a0, b0, a1, b1 = bounds
        ha, hb = (a1 - a0) / 2, (b1 - b0) / 2
        carrier_centre = ((a0 + a1) / 2, (b0 + b1) / 2)
    else:
        ha, hb = builder.mapping.half_a, builder.mapping.half_b
        carrier_centre = (0.0, 0.0)
    rim = min(ha, hb) * 0.045
    depth = min(ha, hb) * (0.035 if finish != "paper" else 0.009)
    level = builder.backdrop_n if builder.view == "side" else 0.0
    # The face is just below the recovered task plane. All perimeter construction is
    # outside its bounds, so it cannot become a new answer-bearing candidate.
    g = actors.Geometry()
    g.box((0, 0, level - depth * 0.6), (2 * (ha + rim), 2 * (hb + rim), depth), 1)
    g.box((0, 0, level - depth * 0.08), (2 * ha, 2 * hb, depth * 0.12), 0)
    radius = min(rim * 0.11, 0.008)
    if finish in {"weave", "leather"}:
        for y in (-hb - rim * 0.45, hb + rim * 0.45):
            for x in np.arange(-ha, ha, max(0.055, rim * 0.4)):
                g.line((x, y, level), (x + 0.035, y, level), radius, 2)
        for x in (-ha - rim * 0.45, ha + rim * 0.45):
            for y in np.arange(-hb, hb, max(0.055, rim * 0.4)):
                g.line((x, y, level), (x, y + 0.035, level), radius, 2)
    elif finish in {"metal", "circuit", "glass"}:
        for x in (-ha - rim * 0.5, ha + rim * 0.5):
            for y in (-hb - rim * 0.5, hb + rim * 0.5):
                g.cylinder((x, y, level), rim * 0.24, 0.009, 2)
                g.line(
                    (x - rim * 0.13, y, level + 0.006),
                    (x + rim * 0.13, y, level + 0.006),
                    radius * 0.7,
                    1,
                )
    elif finish == "paper":
        for i in range(1, 5):
            z = level - depth * i / 5
            g.line(
                (-ha - rim * 0.6, -hb - rim * 0.6, z),
                (ha + rim * 0.6, -hb - rim * 0.6, z),
                radius * 0.45,
                2,
            )
    mats = [
        actors.material("task_carrier_face", face, rough, pattern=finish),
        actors.material("task_carrier_edge", edge, 0.64, pattern=finish),
        actors.material(
            "task_carrier_trim", (213, 207, 182), 0.45, 0.35 if finish == "metal" else 0
        ),
    ]
    mesh = arch.make_mesh("natural_task_carrier", np.array(g.v), g.f, material_indices=g.s)
    for m in mats:
        mesh.materials.append(m)
    obj = arch.new_object(builder.ctx, "natural_task_carrier", mesh)
    arch.add_bevel(obj, min(depth * 0.1, 0.009), segments=3)
    obj.location.x, obj.location.y = carrier_centre
    obj.pass_index = 0
    # Existing floor/backdrop is a backdrop to this carrier, not a coplanar sheet.
    for other in list(builder.root.children):
        if other.name in {"ground_plane", "ground_board", "backdrop"}:
            other.location.z -= depth * 1.1
    builder.ctx.ground_material = mats[0]
    return {
        "actor": actor,
        "finish": finish,
        "geometry_parts": len(g.f),
        "construction": carrier["construction"],
        "shared": True,
        "content_fitted": bool(bounds),
        "centre_plane": list(carrier_centre),
        "half_extents": [ha, hb],
        "support_contact_gap": 0.0,
        "face_rgb": face,
    }
