"""G-198 mark right-angled triangles: a red circle fades in round every right triangle.

Parameters (all 10,000 clips, ``params.iter_family``): ``triangles`` (4-10 per clip, each with
three ``vertices`` in canvas px, ``[x, y]``, 128-896, and a ``color``, 50-200 per channel) and
``right_angled_indices`` (1-3 per clip; the answer). One constant v8 prompt.

Drawing, measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source``;
scratch measurements in the brief's scratch folder; re-checked by gate G1 on 200 clips):

* every clip is 50 frames at 16 fps (200 / 200); background (251, 253, 250); nothing moves;
* triangles are filled with their colour and outlined by a ~1-2 px black line (drawn in
  list order);
* every right triangle gets one red (252, 0, 0) circle, **all at once**: centred on the
  triangle's centroid floored to whole px (fit offset <= 1.0 px on 404 circles), outer
  radius ``int(max vertex distance from that centre)`` (fit outer edge - that distance:
  -1.3 .. +1.3 px; PIL ellipse with width ``RING_W`` = 5 drawn inward, measured stroke
  4.7-5.1), so the circle passes through the farthest vertex; it fades in linearly, opacity
  ``(f - 10) / 29`` from frame 11, full from frame 39 to the end (the v8 prompt says "step
  by step"; the source draws every circle at once, and the record follows the source).

Register (all 10,000 clips, policy D6; ``scripts/blender_train/g198_register.py``):

* ``right_angled_indices`` equals the set of triangles with an angle within 0.5 deg of 90 on
  10,000 / 10,000; no circle touches another triangle (0 / 10,000).
* ``zero_area`` (5 clips: 00003740, 00004357, 00005333, 00006966, 00007240): a "triangle"
  with three collinear vertices (not circled; the source draws a line). The prompt says
  the scene shows triangles; a zero-width object can be neither a plate nor a triangle, and
  dropping it would change the scene. No well-posed clip either way: flagged here, refused
  by the design.
* ``overlap`` (5 clips): two triangles overlap. Plates cannot interpenetrate and one resting
  on another tilts and changes its outline: flagged here, refused by the design.
* ``sliver`` (245 clips holding a triangle of area < 50 px^2, never a right one): a valid
  thin wedge that the source draws as a line. Followed (the design cuts it as a thin wedge).
* ``near_right`` (417 clips with a non-circled triangle within 2 deg of 90 deg; KNOWN A4):
  followed; the recorded indices are exactly the 90 deg triangles.
"""

from __future__ import annotations

import math
from typing import Any

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-198"
FRAMES, FPS = 50, 16.0
BACKGROUND = (251, 253, 250)
RED = (252, 0, 0)
FADE_START, FADE_FRAMES = 10, 29  # opacity (f - 10) / 29: first drawn on 11, full on 39
REVEAL = FADE_START + 1
FULL = FADE_START + FADE_FRAMES
RING_W = 5.0
SLIVER_AREA = 50.0  # px^2
NEAR_RIGHT_DEG = 2.0
FILL_INRADIUS = 12.0  # px: below this the 1-2 px outline covers too much of the fill
COLOR_INRADIUS = 4.5  # px: from here a disc round the incentre clears the outline (3.1: not)


def ring_alpha(f: int) -> float:
    """Opacity of every circle on frame ``f``."""
    return min(max((f - FADE_START) / FADE_FRAMES, 0.0), 1.0)


def area(v: list[list[float]]) -> float:
    """Unsigned area (px^2) of a triangle."""
    (x0, y0), (x1, y1), (x2, y2) = v
    return abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2


def angles(v: list[list[float]]) -> list[float]:
    """Interior angles (deg) at each vertex; NaN where an edge has zero length."""
    out = []
    for i in range(3):
        ax, ay = v[i]
        bx, by = v[(i + 1) % 3]
        cx, cy = v[(i + 2) % 3]
        ux, uy, wx, wy = bx - ax, by - ay, cx - ax, cy - ay
        nu, nw = math.hypot(ux, uy), math.hypot(wx, wy)
        if nu == 0 or nw == 0:
            out.append(float("nan"))
            continue
        c = max(-1.0, min(1.0, (ux * wx + uy * wy) / (nu * nw)))
        out.append(math.degrees(math.acos(c)))
    return out


def min_altitude(v: list[list[float]]) -> float:
    """Width of the triangle across its longest edge (px)."""
    e = max(math.dist(v[k], v[(k + 1) % 3]) for k in range(3))
    return 2 * area(v) / e if e > 0 else 0.0


def incircle(v: list[list[float]]) -> tuple[float, float, float]:
    """(incentre x, incentre y, inradius) in px; the inradius is 0 for a degenerate triangle."""
    a = math.dist(v[1], v[2])
    b_ = math.dist(v[2], v[0])
    c = math.dist(v[0], v[1])
    p = a + b_ + c
    if p == 0:
        return v[0][0], v[0][1], 0.0
    x = (a * v[0][0] + b_ * v[1][0] + c * v[2][0]) / p
    y = (a * v[0][1] + b_ * v[1][1] + c * v[2][1]) / p
    return x, y, 2 * area(v) / p


def circle_of(v: list[list[float]]) -> tuple[int, int, int]:
    """Source circle: (centre x, centre y, outer radius), all whole px."""
    cx = int(sum(p[0] for p in v) / 3)
    cy = int(sum(p[1] for p in v) / 3)
    r = int(max(math.hypot(p[0] - cx, p[1] - cy) for p in v))
    return cx, cy, r


def _inside(p: tuple, v: list) -> bool:
    (x0, y0), (x1, y1), (x2, y2) = v

    def s(ax: float, ay: float, bx: float, by: float) -> float:
        return (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)

    d = (s(x0, y0, x1, y1), s(x1, y1, x2, y2), s(x2, y2, x0, y0))
    return not (min(d) < 0 < max(d))


def _cross(a: tuple, b: tuple, c: tuple, d: tuple) -> bool:
    def o(p: tuple, q: tuple, r: tuple) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _overlap(v: list, w: list) -> bool:
    """Whether two triangles share area (a vertex inside the other, or crossing edges)."""
    if any(_inside(tuple(p), w) for p in v) or any(_inside(tuple(p), v) for p in w):
        return True
    return any(
        _cross(tuple(v[i]), tuple(v[(i + 1) % 3]), tuple(w[j]), tuple(w[(j + 1) % 3]))
        for i in range(3)
        for j in range(3)
    )


def register(p: dict[str, Any]) -> list[str]:
    """D6 register flags of one clip's parameters."""
    tris = [t["vertices"] for t in p["triangles"]]
    right = set(p["right_angled_indices"])
    flags = []
    if any(area(v) == 0 for v in tris):
        flags.append("zero_area")
    if any(_overlap(tris[i], tris[j]) for i in range(len(tris)) for j in range(i + 1, len(tris))):
        flags.append("overlap")
    if any(0 < area(v) < SLIVER_AREA for v in tris):
        flags.append("sliver")
    for i, v in enumerate(tris):
        if i in right:
            continue
        a = [x for x in angles(v) if x == x]
        if a and min(abs(x - 90) for x in a) < NEAR_RIGHT_DEG:
            flags.append("near_right")
            break
    return flags


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-198 record."""
    p = clip.parameters
    tris = p["triangles"]
    right = [int(i) for i in p["right_angled_indices"]]
    ents = []
    for i, t in enumerate(tris):
        v = [[float(x), float(y)] for x, y in t["vertices"]]
        cx, cy = sum(q[0] for q in v) / 3, sum(q[1] for q in v) / 3
        attrs: dict[str, Any] = {
            "vertices": v,
            "right": i in right,
            "area": round(area(v), 2),
            "min_altitude": round(min_altitude(v), 3),
            "inradius": round(incircle(v)[2], 3),
        }
        if attrs["inradius"] < FILL_INRADIUS:
            # The 1-2 px black outline covers much of a wedge this narrow (inradius 3.6 px:
            # 14 % of its mask shows the fill; 8.3 px: agreement 0.58 on a staged clip), so
            # G1's mask agreement cannot score it reliably; it
            # still explains its pixels, and ``g1_check`` holds the inventory (a missing
            # wedge is caught there, not by the blob test, whose 3 x 3 opening erases a 1-3
            # px line) and the fill colour round the incentre.
            attrs["g1_explain_only"] = True
        ents.append(
            Entity(
                f"tri_{i}",
                "triangle",
                "task",
                Geom("poly", {"points": [[round(x - cx, 3), round(y - cy, 3)] for x, y in v]}),
                tuple(int(c) for c in t["color"]),
                constant_track(FRAMES, x=cx, y=cy),
                attrs=attrs,
            )
        )
    for k, i in enumerate(right):
        cx, cy, r = circle_of(tris[i]["vertices"])
        ents.append(
            Entity(
                f"circle_{k}",
                "answer_ring",
                "task",
                Geom("ring", {"r": float(r), "width": RING_W}),
                RED,
                [
                    state(cx, cy, visible=f >= REVEAL, alpha=round(ring_alpha(f), 4))
                    for f in range(FRAMES)
                ],
                answer_dependent=True,
                attrs={"target": f"tri_{i}"},
            )
        )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"right_angled_indices": right},
        background=BACKGROUND,
        # Triangle colours span 50-200 per channel: for a mid-grey the default recolor control
        # (RGB inverse) moves < 60 RGB and tests nothing (staged clip 00007038).
        scene={"g1_recolor_corner": True},
        events=[
            {"frame": FADE_START, "type": "before_circles"},
            {"frame": REVEAL, "type": "circles_appear"},
            {"frame": 24, "type": "circles_half"},
            {"frame": FULL, "type": "circles_full"},
        ],
        flags=register(p),
    )


# ---------------------------------------------------------------------------- G1 supplement
# Two things the pixel comparison cannot hold on its own: (1) the triangle inventory - a
# wedge narrower than ~3 px is erased by the blob test's 3 x 3 opening, so a record missing
# it would pass; (2) which triangles are circled - a circle drawn round the wrong triangle
# mostly lies on background either way, and is checked here against the source's red on
# the frames where every circle is fully drawn.

FG_TOL = 30  # summed |RGB| from the background that counts as a drawn triangle
ON_SHAPE = 0.6  # share of a record triangle's mask that must lie within 1 px of drawn pixels
MISSING_PX = 25  # largest drawn blob no record triangle explains (no opening)
RED_TOL = 60.0
RING_MISMATCH_PX = 60


def g1_check(rec: TaskRecord, frames: list) -> list[str]:
    """G1 supplement: triangle inventory on frame 0, circled set on the full-circle frames."""
    import cv2
    import numpy as np

    from think_gen.blender_train.raster import entity_mask

    out: list[str] = []
    k3 = np.ones((3, 3), np.uint8)
    f0 = frames[0].astype(np.int32)
    fg = np.abs(f0 - np.asarray(BACKGROUND)).sum(-1) > FG_TOL
    fg1 = cv2.dilate(fg.astype(np.uint8), k3).astype(bool)
    union = np.zeros(fg.shape, bool)
    for e in rec.entities:
        if e.kind != "triangle":
            continue
        m = entity_mask(rec, e, 0)
        union |= m
        if m.sum() and (m & fg1).sum() / m.sum() < ON_SHAPE:
            out.append(f"{e.id}: not on a drawn triangle")
        ix, iy, r_in = incircle(e.attrs["vertices"])
        if e.attrs.get("g1_explain_only") and r_in >= COLOR_INRADIUS:
            # Fill colour where the wedge is widest (G1's agreement skips these).
            rr = max(1.0, r_in - 2.5)
            yy, xx = np.mgrid[0 : f0.shape[0], 0 : f0.shape[1]]
            disc = (xx - ix) ** 2 + (yy - iy) ** 2 <= rr * rr
            if disc.any():
                med = np.median(f0[disc], axis=0)
                if np.linalg.norm(med - np.asarray(e.color)) > RED_TOL:
                    out.append(f"{e.id}: fill colour {med.astype(int).tolist()} != {e.color}")
    grown = cv2.dilate(union.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    n, _, stats, cents = cv2.connectedComponentsWithStats((fg & ~grown).astype(np.uint8), 8)
    if n > 1:
        k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        if stats[k, cv2.CC_STAT_AREA] > MISSING_PX:
            x, y = cents[k]
            out.append(f"drawn shape at ({x:.0f}, {y:.0f}) missing from the record")
    for f in range(FULL, min(len(frames), rec.frames), 5):
        src = frames[f].astype(np.float32)
        s_red = np.linalg.norm(src - np.asarray(RED, np.float32), axis=-1) <= RED_TOL
        r_red = np.zeros(s_red.shape, bool)
        for e in rec.entities:
            if e.kind == "answer_ring" and e.state(f).get("visible", True):
                if float(e.state(f).get("alpha", 1.0)) >= 0.999:
                    r_red |= entity_mask(rec, e, f)
        sd = cv2.dilate(s_red.astype(np.uint8), k3).astype(bool)
        rd = cv2.dilate(r_red.astype(np.uint8), k3).astype(bool)
        bad = ((s_red & ~rd) | (r_red & ~sd)).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(bad, connectivity=8)
        px = int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0
        if px > RING_MISMATCH_PX:
            out.append(f"circles: red mismatch {px} px on frame {f}")
            break
    return out
