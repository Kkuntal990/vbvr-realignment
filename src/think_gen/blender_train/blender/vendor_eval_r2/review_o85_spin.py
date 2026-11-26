"""O-85 (rotation by an angle): the source's rotation diagram, chalked on the bench.

The abstract clip carries, in every frame and unchanged throughout, a caption
("Counterclockwise Rotation 77°") and, per object, a curved arrow centred on the object's
centroid that starts at 12 o'clock and sweeps the recorded angle in the recorded sense,
with an "N°" label just outside the arc at its mid-angle. There is no pivot marker and no
reference line. The natural staging drew none of it (review flag `render_missing_element`
on all five samples), so the prompt's "as shown in the diagram" pointed at nothing.

Here each mark becomes carpenter's chalk on the workbench: static from the first frame to
the last, exactly as the source shows it (the source states the angle from frame 0, so
nothing is revealed early). Arc and label geometry scale with the plate about its own
pivot, so the arrow keeps its source relation to the plate at any `plate_scale`; the arcs
only clear the neighbouring plates at plate_scale ~1 (the source's own proportions).
"""

from __future__ import annotations

import math

# Arc centre-line radius and stroke width per object (input.json order), in source-frame
# pixels (512 px frame). Measured from ground_truth.mp4: frames 1, 6 and 11 intersected so
# only static marks survive, each object's rotating outline masked out, then a radial
# coverage search over the known sweep. The recovered state does not record the arrows.
ARCS = {
    "00000": [(48.1, 4.8), (64.1, 5.8)],
    "00001": [(60.9, 5.8), (50.9, 4.8), (81.1, 7.8)],
    "00002": [(77.4, 7.3), (92.4, 8.8), (83.5, 7.5), (89.0, 8.0)],
    "00003": [(70.6, 6.8), (51.0, 4.5), (46.3, 3.6), (44.0, 4.0), (68.9, 6.3)],
    "00004": [(52.5, 5.0), (50.6, 5.3), (62.1, 5.8), (58.4, 5.8), (65.9, 6.8)],
}
LABEL_GAP = 16.5  # label centre sits this far outside the arc, at the arc's mid-angle
LABEL_H = 8.0 * 1.3  # source digit height is 8 px; chalk needs ~1.3x to read on wood
CAPTION_Y = 18.5  # caption centre, from the top of the source frame
CAPTION_H = 17.0
CAPTION_W = {"00000": 319, "00001": 332, "00002": 254, "00003": 332, "00004": 332}
CHALK_Z = 0.004  # just above the bench top
CHALK_RGB = (238, 235, 226)


def _geometry(P: dict, card: dict) -> dict | None:
    """Everything the diagram needs, in canvas pixels (y down) and radians."""
    arcs = ARCS.get(str(P.get("sample")))
    objs = [o for o in (P.get("objects") or []) if len(o.get("polygon") or []) >= 3]
    if not arcs or len(arcs) != len(objs):
        return None
    s2c = float((P.get("coordinate_mapping") or {}).get("isotropic_scale", 2.0))
    g = float(card.get("plate_scale", 1.0))
    angle = float(P.get("rotation_degrees", 0))
    sign = 1.0 if float(P.get("rotation_sign", 1)) >= 0 else -1.0
    items = []
    for o, (r_src, stroke_src) in zip(objs, arcs):
        cx, cy = o["center"]
        r = r_src * s2c * g
        stroke = max(stroke_src - 1.0, 2.5) * s2c * g  # measured width includes antialias
        items.append(
            dict(
                c=(cx, cy),
                r=r,
                stroke=stroke,
                head_len=2.7 * stroke,
                head_w=2.4 * stroke,
                label_r=r + LABEL_GAP * s2c * g,
                label_h=LABEL_H * s2c * g,
                plate_r=g * max(math.hypot(q[0] - cx, q[1] - cy) for q in o["polygon"]),
            )
        )
    w_src = float(P.get("width", 512))
    return dict(
        items=items,
        angle=angle,
        sign=sign,
        end=math.radians(angle),
        caption=f"{'Counterclockwise' if sign > 0 else 'Clockwise'} Rotation {angle:g}°",
        cap_c=(w_src / 2 * s2c, CAPTION_Y * s2c),
        cap_w=CAPTION_W.get(str(P.get("sample")), 0.62 * w_src) * s2c,
        cap_h=CAPTION_H * s2c,
    )


def _at(it: dict, sign: float, a: float, rad: float | None = None) -> tuple:
    """Canvas point at angle `a` from 12 o'clock, swept in the rotation's sense."""
    rad = it["r"] if rad is None else rad
    s = sign * a  # CCW positive on screen; canvas y points down
    return (it["c"][0] - rad * math.sin(s), it["c"][1] - rad * math.cos(s))


def _fit_text(R, name: str, body: str, loc, mat, height: float = 0.0, width: float = 0.0):
    """Flat chalk lettering on the bench, sized by glyph height or by overall width."""
    import bpy

    ob = R.b.text(name, body, loc, 1.0, mat)
    # Inter is a variable font whose glyphs overlap their own contours (k has three); Blender's
    # curve fill then paints wedges into k, w and R ("clockvvise"). Noto Sans CJK is static,
    # ships with Blender (so the cluster has it) and carries the Latin letters and the degree sign.
    font = R.bundled_font("Noto Sans CJK Regular.woff2") or R.bundled_font("Inter.woff2")
    if font:
        ob.data.font = font
    bpy.context.view_layer.update()
    w, h = ob.dimensions.x, ob.dimensions.y
    ob.data.size = (width / max(w, 1e-6)) if width else (height / max(h, 1e-6))
    return ob


def diagram(P: dict, card: dict, m: dict, R) -> list:
    """Chalk arcs, arrowheads, angle labels and caption for one O-85 sample."""
    G = _geometry(P, card)
    if not G:
        return []
    k = R.S  # world units per canvas pixel
    chalk = R.b.mat("Bench chalk", CHALK_RGB, 0.95, noise=0.25)
    sign, end = G["sign"], G["end"]
    built = []
    for i, it in enumerate(G["items"]):
        body_end = max(end - it["head_len"] / it["r"], 0.0)
        n = max(int(math.degrees(body_end) / 3), 2)
        path = [R.px(_at(it, sign, body_end * j / n)) for j in range(n + 1)]
        built.append(R.b.ribbon(f"Chalk arc {i}", path, it["stroke"] * k, CHALK_Z, chalk))
        tip, base = R.px(_at(it, sign, end)), R.px(_at(it, sign, body_end))
        ux, uy = tip[0] - base[0], tip[1] - base[1]
        L = max(math.hypot(ux, uy), 1e-9)
        ux, uy = ux / L, uy / L
        nx, ny = -uy, ux
        hl, hw = it["head_len"] * k, it["head_w"] * k
        bx, by = tip[0] - ux * hl, tip[1] - uy * hl
        built.append(
            R.b.mesh(
                f"Chalk arrowhead {i}",
                [
                    (tip[0], tip[1], CHALK_Z),
                    (bx + nx * hw / 2, by + ny * hw / 2, CHALK_Z),
                    (bx - nx * hw / 2, by - ny * hw / 2, CHALK_Z),
                ],
                [(0, 1, 2)],
                chalk,
            )
        )
        lx, ly = R.px(_at(it, sign, end / 2, it["label_r"]))
        built.append(
            _fit_text(
                R,
                f"Chalk angle label {i}",
                f"{G['angle']:g}°",
                (lx, ly, CHALK_Z),
                chalk,
                height=it["label_h"] * k,
            )
        )
    cx, cy = R.px(G["cap_c"])
    built.append(
        _fit_text(R, "Chalk caption", G["caption"], (cx, cy, CHALK_Z), chalk, width=G["cap_w"] * k)
    )
    _clear_debris(built, margin=0.12)
    return built


def _clear_debris(chalk: list, margin: float) -> None:
    """Drop the bench's scattered dowel ends that land on a chalk mark (the caption row sits in
    the debris strip, and a dot over a letter reads as part of it). Nothing else is moved."""
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    boxes = []
    for ob in chalk:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        xs, ys = [p.x for p in pts], [p.y for p in pts]
        boxes.append((min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin))
    for ob in [o for o in bpy.data.objects if o.name.startswith("Debris")]:
        x, y = ob.location.x, ob.location.y
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in boxes):
            bpy.data.objects.remove(ob, do_unlink=True)


def frame(cam, P: dict, card: dict, fill: float, R) -> dict:
    """Frame what the source shows — caption, arrows, labels, turning plates — head-on.

    `aim` frames only the plates' unscaled footprints, which left the arcs and caption out
    of shot; framing the whole source canvas instead left the plates as specks on an
    empty bench. The shot fits the diagram's own extent at the card elevation.
    """
    G = _geometry(P, card)
    if not G:
        return {}
    pts = []
    for it in G["items"]:
        for j in range(24):  # the turning plate's swept disc
            t = math.tau * j / 24
            pts.append(
                (it["c"][0] + it["plate_r"] * math.cos(t), it["c"][1] + it["plate_r"] * math.sin(t))
            )
        for j in range(25):  # arc, arrowhead and label band
            a = G["end"] * j / 24
            pts.append(_at(it, G["sign"], a, it["r"] + it["head_w"] / 2))
        lx, ly = _at(it, G["sign"], G["end"] / 2, it["label_r"])
        lw = it["label_h"] * 1.3
        pts += [(lx - lw, ly - it["label_h"]), (lx + lw, ly + it["label_h"])]
    (cx, cy), w, h = G["cap_c"], G["cap_w"], G["cap_h"]
    pts += [(cx - w / 2, cy - h / 2), (cx + w / 2, cy + h / 2)]
    world = [R.px(p) for p in pts]
    xs, ys = [p[0] for p in world], [p[1] for p in world]
    out = R.frame_rect(
        cam, min(xs), min(ys), max(xs), max(ys), float(card.get("elevation", 52)), fill
    )
    out["framed"] = "O-85 diagram extent (caption, arcs, labels, plates)"
    return out
