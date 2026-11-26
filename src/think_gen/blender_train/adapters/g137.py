"""G-137 identify the figure in an overlapping area: outline the intersection of two shapes.

Parameters (all 10,000 clips): ``shape_a`` and ``shape_b``, each with ``type`` (circle 4,036,
rectangle 3,997, ellipse 3,912, polygon 2,886, diamond 2,682, triangle 2,487 of 20,000
shapes), ``color`` (random RGB, 19,974 distinct), ``center`` and ``size``; polygon, diamond
and triangle also carry their ``vertices`` (5-7, 4 and 3; every one convex). Shape centres
188-840 px, vertices 81-943 px. One constant v8 prompt. The answer (the intersection) is not
a parameter: it is solved here (``NS`` in the plan) by clipping one convex outline with the
other (Sutherland-Hodgman; circles and ellipses as 128-gons).

Drawing, measured 2026-11-23 on the 43 staged clips (1024^2, 16 fps, 30 frames on 43 / 43):

* background (251, 253, 250); ``circle`` size = radius, ``ellipse`` size = semi-axes
  (bbox 2a x 2b within 1-3 px), ``rectangle`` size = full width and height (axis-aligned),
  the others exactly their vertices: union IoU 0.990-0.9999 against the source first frame;
* both shapes are drawn translucent, ``shape_a`` first and ``shape_b`` over it: displayed
  colour = ``bg + alpha (c - bg)`` per shape, the overlap ``b`` composited over the
  displayed ``a`` (residual <= 2.9 RGB on 15 / 15 clips; the reverse order misses by
  12-71 RGB). Alpha is random per shape, 0.34-0.71 (consistent with 90-180 / 255), and not in
  the parameters: the record carries a nominal 0.53 and :func:`calibrate` reads the true
  value from the source first frame for gate G1 only;
* the answer is a red (252, 0, 0) line along the intersection boundary, centred on it,
  about 7 px wide (signed distance -4..+5 px of the boundary on 12 / 12 clips), the whole
  outline at once, fading in linearly: opacity ``(f - 6) / 17`` for frames 6-23 (red-minus-
  green on the line 8 -> 250 in equal steps of ~14 on 4 / 4 clips), then held to frame 29.

Register over all 10,000 (plan section 5.3): every pair overlaps partially (intersection
11.3-44.9 % of the smaller shape; none empty, none contained), so no clip is refused. The
narrowest intersections are thin: bounding-box short side 13 px at the minimum, < 40 px on
1 % of clips (flag ``thin_overlap``).
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-137"
FRAMES, FPS = 30, 16.0
BACKGROUND = (251, 253, 250)
RED = (252, 0, 0)
NOMINAL_ALPHA = 0.53
ALPHA_RANGE = (0.3, 0.75)
FADE_START, FADE_FRAMES = 6, 17  # opacity (f - 6) / 17, full on frame 23
REVEAL = FADE_START + 1  # first frame the line is drawn at all
FULL = FADE_START + FADE_FRAMES
LINE_W = 7.0
ROUND_N = 128  # vertices of a circle or ellipse outline
THIN_PX = 40.0
G1_EXPLAIN_TOL = 20.0  # gate G1 opt-ins, stricter than COLOR_TOL (see build)
G1_AGREE_TOL = 30.0


def outline(s: dict, n: int = ROUND_N) -> list[tuple[float, float]]:
    """Canvas outline (y down) of one shape parameter dict, counter-clockwise on screen."""
    t = s["type"]
    cx, cy = (float(v) for v in s["center"])
    if t == "circle":
        r = float(s["size"])
        pts = [(cx + r * math.cos(math.tau * k / n), cy + r * math.sin(math.tau * k / n))
               for k in range(n)]  # fmt: skip
    elif t == "ellipse":
        a, b = (float(v) for v in s["size"])
        pts = [(cx + a * math.cos(math.tau * k / n), cy + b * math.sin(math.tau * k / n))
               for k in range(n)]  # fmt: skip
    elif t == "rectangle":
        w, h = (float(v) / 2 for v in s["size"])
        pts = [(cx - w, cy - h), (cx + w, cy - h), (cx + w, cy + h), (cx - w, cy + h)]
    else:
        pts = [(float(x), float(y)) for x, y in s["vertices"]]
    return _ccw(pts)


def area(pts: list[tuple[float, float]]) -> float:
    """Signed shoelace area (positive = counter-clockwise in y-down canvas terms)."""
    n = len(pts)
    return 0.5 * sum(
        pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)
    )


def _ccw(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return pts if area(pts) > 0 else pts[::-1]


def clip_convex(subject: list, clipper: list) -> list[tuple[float, float]]:
    """Intersection of two convex polygons (Sutherland-Hodgman), same orientation."""
    subject, clipper = _ccw(subject), _ccw(clipper)
    out = list(subject)
    for i in range(len(clipper)):
        if not out:
            break
        ax, ay = clipper[i]
        bx, by = clipper[(i + 1) % len(clipper)]

        def inside(p: tuple[float, float]) -> bool:
            return (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax) >= 0  # noqa: B023

        def cross(p: tuple[float, float], q: tuple[float, float]) -> tuple[float, float]:
            (x1, y1), (x2, y2) = p, q
            d = (x1 - x2) * (ay - by) - (y1 - y2) * (ax - bx)  # noqa: B023
            t = ((x1 - ax) * (ay - by) - (y1 - ay) * (ax - bx)) / d  # noqa: B023
            return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))

        inp, out = out, []
        prev = inp[-1]
        for cur in inp:
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
            prev = cur
    # Drop near-duplicate consecutive vertices left by clipping at shared corners.
    clean: list[tuple[float, float]] = []
    for p in out:
        if not clean or math.dist(p, clean[-1]) > 1e-6:
            clean.append(p)
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 1e-6:
        clean.pop()
    return clean


def displayed(color: tuple, alpha: float, under: tuple = BACKGROUND) -> tuple[int, int, int]:
    """Source display colour of ``color`` drawn at ``alpha`` over ``under``."""
    return tuple(int(round(u + alpha * (c - u))) for u, c in zip(under, color))  # type: ignore[return-value]


def line_alpha(f: int) -> float:
    """Measured opacity of the red outline on frame ``f``."""
    return min(max((f - FADE_START) / FADE_FRAMES, 0.0), 1.0)


def interior_point(
    pts: list[tuple[float, float]], avoid: list[tuple[float, float]] | None = None
) -> tuple[float, float]:
    """A point well inside ``pts`` and outside ``avoid`` (largest clearance on a grid).

    Used for anchors: a shape's own centre can lie under the other shape.
    """
    import PIL.Image
    import PIL.ImageDraw

    im = PIL.Image.new("L", (1024, 1024), 0)
    PIL.ImageDraw.Draw(im).polygon(pts, fill=255)
    m = np.asarray(im) > 0
    if avoid:
        im2 = PIL.Image.new("L", (1024, 1024), 0)
        PIL.ImageDraw.Draw(im2).polygon(avoid, fill=255)
        m &= ~(np.asarray(im2) > 0)
    d = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)
    y, x = np.unravel_index(int(np.argmax(d)), d.shape)
    return float(x), float(y)


def _local(pts: list[tuple[float, float]], x: float, y: float) -> list[list[float]]:
    return [[round(px - x, 3), round(py - y, 3)] for px, py in pts]


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-137 record."""
    p = clip.parameters
    a, b = p["shape_a"], p["shape_b"]
    pa, pb = outline(a), outline(b)
    inter = clip_convex(pa, pb)
    if len(inter) < 3 or area(inter) < 1.0:
        raise ValueError(f"{clip.clip_id}: shapes do not overlap")
    ca = tuple(int(v) for v in a["color"])
    cb = tuple(int(v) for v in b["color"])
    da = displayed(ca, NOMINAL_ALPHA)
    db = displayed(cb, NOMINAL_ALPHA)
    dab = displayed(cb, NOMINAL_ALPHA, da)
    ents = []
    for eid, s, pts, col, disp, other in (
        ("shape_a", a, pa, ca, da, pb),
        ("shape_b", b, pb, cb, db, pa),
    ):
        x, y = (float(v) for v in s["center"])
        ax, ay = interior_point(pts, other)
        ents.append(
            Entity(
                eid,
                s["type"],
                "task",
                Geom("poly", {"points": _local(pts, x, y)}),
                col,
                constant_track(FRAMES, x=x, y=y, color=list(disp)),
                attrs={"shape": s["type"], "alpha": NOMINAL_ALPHA, "anchor": [ax, ay],
                       "param_size": s["size"]},
            )
        )  # fmt: skip
    ix = sum(q[0] for q in inter) / len(inter)
    iy = sum(q[1] for q in inter) / len(inter)
    ents.append(
        Entity(
            "overlap",
            "overlap_region",
            "task",
            Geom("poly", {"points": _local(inter, ix, iy)}),
            dab,
            constant_track(FRAMES, x=ix, y=iy),
            attrs={"anchor": [ix, iy]},
        )
    )
    ents.append(
        Entity(
            "outline",
            "answer_outline",
            "task",
            Geom("outline", {"points": _local(inter, ix, iy), "width": LINE_W}),
            RED,
            [
                state(ix, iy, visible=f >= REVEAL, alpha=round(line_alpha(f), 4))
                for f in range(FRAMES)
            ],
            answer_dependent=True,
            attrs={"target": "overlap", "anchor": [inter[0][0], inter[0][1]]},
        )
    )
    v = np.asarray(inter)
    short = float(min(np.ptp(v[:, 0]), np.ptp(v[:, 1])))
    flags = ["thin_overlap"] if short < THIN_PX else []
    small = min(abs(area(pa)), abs(area(pb)))
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "intersection": [[round(x, 2), round(y, 2)] for x, y in inter],
            "area": round(area(inter), 1),
            "fraction_of_smaller": round(area(inter) / small, 4),
        },
        background=BACKGROUND,
        # Translucent fills can sit within COLOR_TOL of the white background (light colour at
        # alpha 0.35), so G1's default background explanation hid a missing shape (drop
        # control) and an inverted pale colour (recolor control) on the first cluster run
        # (2 and 6 of 20 controls wrongly passed). Calibrated fills match the source within
        # ~3 RGB, so explanation and agreement are scored tighter (opt-ins, stricter only)
        # and the recolor control uses the far RGB corner.
        scene={"alpha_source": "nominal", "g1_explain_tol": G1_EXPLAIN_TOL,
               "g1_agree_tol": G1_AGREE_TOL, "g1_recolor_corner": True},
        events=[
            {"frame": REVEAL, "type": "outline_appears"},
            {"frame": FULL, "type": "outline_complete"},
        ],
        flags=flags,
    )


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """G1 only: each shape's display alpha from the source first frame.

    The alpha is fitted against the record colour on the pixels only that shape covers
    (eroded) and clamped to the measured range, so a record with a wrong colour still renders
    wrong. Geometry and timing are never touched.
    """
    import PIL.Image
    import PIL.ImageDraw

    im = first_frame.astype(np.float32)
    bg = np.asarray(BACKGROUND, np.float32)
    by_id = {e.id: e for e in rec.entities}
    if not {"shape_a", "shape_b", "overlap"} <= set(by_id):
        return rec  # a G1 control dropped a shape: leave the broken record as it is
    a, b, ov = by_id["shape_a"], by_id["shape_b"], by_id["overlap"]

    def mask(e: Entity) -> np.ndarray:
        s = e.track[0]
        pts = [(s["x"] + x, s["y"] + y) for x, y in e.geom.params["points"]]
        img = PIL.Image.new("L", (1024, 1024), 0)
        PIL.ImageDraw.Draw(img).polygon(pts, fill=255)
        return np.asarray(img) > 0

    ma, mb = mask(a), mask(b)
    alphas = {}
    for e, own, other in ((a, ma, mb), (b, mb, ma)):
        region = cv2.erode((own & ~other).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        pc = np.asarray(e.color, np.float32)
        if region.sum() < 20:
            alphas[e.id] = NOMINAL_ALPHA
            continue
        px = np.median(im[region], axis=0)
        den = float(((pc - bg) ** 2).sum()) or 1.0
        al = float(((px - bg) * (pc - bg)).sum()) / den
        alphas[e.id] = min(max(al, ALPHA_RANGE[0]), ALPHA_RANGE[1])
    da = displayed(tuple(a.color), alphas["shape_a"])
    db = displayed(tuple(b.color), alphas["shape_b"])
    dab = displayed(tuple(b.color), alphas["shape_b"], da)
    for e, col in ((a, da), (b, db)):
        for st in e.track:
            st["color"] = list(col)
    ov.color = dab
    for st in ov.track:
        st.pop("color", None)
    rec.scene["alpha_source"] = "calibrated"
    rec.scene["alphas"] = {k: round(v, 3) for k, v in alphas.items()}
    return rec
