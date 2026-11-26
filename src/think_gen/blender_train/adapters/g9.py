"""G-9 identify objects in region: outline every shape of the named type in the named region.

Facts measured 2026-11-21 on the 200 staged clips (``scripts/blender_train/g9_measure.py``):

* 20 frames at 16 fps on every clip (200/200); the parameters fully state the answer
  (``is_target`` == region and type match on all 65,643 shapes of the 10,000 clips).
* Two regions, always ``left`` and ``right``; the parameters give only their type, so their
  geometry is a family constant measured from pixels: circle ``r = 216`` (outline drawn
  2 px inward) about ``(266, 512)`` / ``(758, 512)``; rectangle ``406 x 369`` px about
  ``(265.5, 512)`` / ``(757.5, 512)``; 2 px black outlines. Background ``(251, 253, 250)``.
* Shapes, about ``position`` with ``s = size`` (58-103): circle diameter ``s``; square side
  ``s``; trapezoid top ``s``, bottom ``1.5 s``, height ``s`` (wide side down); triangle
  equilateral side ``s``, apex up, bounding box centred on ``position``. Each has a ~2 px
  black outline inside its edge (fits: bbox residual <= 2.4 px over 553 shapes).
* The answer cue: every target shape's outline is redrawn green, growing and darkening from
  frame 3 to frame 12 (onset 3 and completion 12 on 200/200 clips), then holds. The final
  stroke is ``(0, 199, 0)`` and about 6 px wide around the edge, but it grows: a 2 px core
  just outside the black outline is green from frame 3 (pale), the inner half joins on
  frame 6 and the outer half on frame 8 (edge profiles over 35 targets). The record
  carries the always-green core as a ``highlight_<k>`` band (keyhole polygon, 1 px inside
  to 2 px outside the edge; a band any narrower vanishes under G1's 3 x 3 erosion) with
  the per-frame colour measured in it (``HIGHLIGHT_RGB``). The rest of the stroke lies in
  G1's edge band. All targets change together.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-9"
FRAMES, FPS = 20, 16.0
ONSET, DONE = 3, 12
BACKGROUND = (251, 253, 250)
OUTLINE = (0, 0, 0)
BAND_IN, BAND_OUT = 1.0, 2.0
# Median colour in the eroded highlight band (1 px inside .. 2 px outside the edge), frames
# 3..11, over the targets of 40 clips (scripts/blender_train/g9_measure.py).
HIGHLIGHT_RGB: dict[int, tuple[int, int, int]] = {
    3: (142, 236, 142), 4: (135, 230, 135), 5: (126, 225, 126), 6: (102, 232, 104),
    7: (94, 226, 96), 8: (46, 221, 46), 9: (36, 214, 38), 10: (23, 209, 22),
    11: (13, 201, 14),
}  # fmt: skip
FINAL_RGB = (0, 199, 0)
REGION_CENTRE = {"left": (266.0, 512.0), "right": (758.0, 512.0)}
RECT_CENTRE = {"left": (265.5, 512.0), "right": (757.5, 512.0)}
CIRCLE_R = 216.5
RECT_W, RECT_H = 406.0, 369.0
SHAPE_WORDS = {"circle": "circles", "square": "squares", "triangle": "triangles",
               "trapezoid": "trapezoids"}  # fmt: skip


def outline(kind: str, size: float, n_circle: int = 72) -> list[tuple[float, float]]:
    """Local outline (canvas px, y down, about ``position``), counter-clockwise on screen."""
    s = float(size)
    if kind == "circle":
        r = s / 2
        return [
            (r * math.cos(2 * math.pi * k / n_circle), -r * math.sin(2 * math.pi * k / n_circle))
            for k in range(n_circle)
        ]
    if kind == "square":
        h = s / 2
        return [(h, -h), (-h, -h), (-h, h), (h, h)]
    if kind == "trapezoid":
        return [(s / 2, -s / 2), (-s / 2, -s / 2), (-0.75 * s, s / 2), (0.75 * s, s / 2)]
    if kind == "triangle":
        h = math.sqrt(3) / 4 * s
        return [(0.0, -h), (-s / 2, h), (s / 2, h)]
    raise ValueError(kind)


def offset(points: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Offset a convex polygon outward by ``d`` px (mitred corners)."""
    n = len(points)
    cx = sum(p[0] for p in points) / n
    cy = sum(p[1] for p in points) / n
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        nx, ny = ey / ln, -ex / ln
        if (x0 - cx) * nx + (y0 - cy) * ny < 0:
            nx, ny = -nx, -ny
        lines.append(((x0 + nx * d, y0 + ny * d), (ex, ey)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-9:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


def band(points: list[tuple[float, float]], inner: float, outer: float) -> list[list[float]]:
    """Keyhole polygon covering the band from ``inner`` px inside to ``outer`` px outside."""
    o = offset(points, outer)
    i = offset(points, -inner)
    ring = o + [o[0]] + [i[0]] + i[:0:-1] + [i[0]]
    return [[round(x, 2), round(y, 2)] for x, y in ring]


def rect_band(cx: float, cy: float, w: float, h: float, width: float) -> list[list[float]]:
    """Keyhole polygon of a rectangle outline drawn ``width`` px inward from its bbox."""
    pts = [(w / 2, -h / 2), (-w / 2, -h / 2), (-w / 2, h / 2), (w / 2, h / 2)]
    return band(pts, width, 0.0)


def highlight_rgb(f: int) -> tuple[int, int, int]:
    """Measured stroke colour of the target outline on frame ``f``."""
    if f >= DONE:
        return FINAL_RGB
    return HIGHLIGHT_RGB.get(f, FINAL_RGB)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-9 record."""
    p = clip.parameters
    ents: list[Entity] = []
    for r in p["regions"]:
        side = r["position"]
        if r["type"] == "circle":
            x, y = REGION_CENTRE[side]
            geom = Geom("ring", {"r": CIRCLE_R, "width": 2})
        else:
            x, y = RECT_CENTRE[side]
            geom = Geom("poly", {"points": rect_band(0, 0, RECT_W, RECT_H, 2.0), "width": 2})
        ents.append(
            Entity(f"region_{r['id']}", f"{r['type']}_region", "static", geom, OUTLINE,
                   constant_track(FRAMES, x=x, y=y),
                   attrs={"type": r["type"], "position": side, "id": r["id"],
                          "w": RECT_W, "h": RECT_H})
        )  # fmt: skip
    targets = []
    for k, s in enumerate(p["shapes"]):
        x, y = s["position"]
        pts = outline(s["type"], s["size"])
        if s["type"] == "circle":
            geom = Geom("circle", {"r": s["size"] / 2})
        else:
            geom = Geom("poly", {"points": [[round(a, 2), round(b, 2)] for a, b in pts]})
        ents.append(
            Entity(f"shape_{k}", f"{s['type']}_shape", "task", geom, tuple(s["color"]),
                   constant_track(FRAMES, x=x, y=y),
                   attrs={"type": s["type"], "size": s["size"], "region_id": s["region_id"],
                          "is_target": bool(s["is_target"]), "outlined": True})
        )  # fmt: skip
        if s["is_target"]:
            targets.append((k, s, pts))
    for k, s, pts in targets:
        x, y = s["position"]
        track = [
            state(
                x, y, visible=f >= ONSET, color=list(highlight_rgb(f) if f >= ONSET else FINAL_RGB)
            )
            for f in range(FRAMES)
        ]
        ents.append(
            Entity(f"highlight_{k}", "green_outline", "task",
                   Geom("poly", {"points": band(outline(s["type"], s["size"], 96),
                                                BAND_IN, BAND_OUT),
                                 "width": BAND_IN + BAND_OUT}),
                   FINAL_RGB, track, answer_dependent=True,
                   attrs={"shape": f"shape_{k}", "type": s["type"]})
        )  # fmt: skip
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "targets": [f"shape_{k}" for k, _, _ in targets],
            "target_region_id": p["target_region_id"],
            "target_shape_type": p["target_shape_type"],
        },
        background=BACKGROUND,
        scene={
            "regions": {r["position"]: r["type"] for r in p["regions"]},
            "target_region": next(
                r["position"] for r in p["regions"] if r["id"] == p["target_region_id"]
            ),
        },
        events=[
            {"frame": ONSET, "type": "highlight_start"},
            {"frame": DONE, "type": "highlight_done"},
        ],
        flags=["region_geometry_family_constant"],
    )
