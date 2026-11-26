"""G-49 complete a missing contour: each polygon outline lacks one edge; draw it.

Parameters (all 10,000 clips): ``shapes`` (1-3; 3,386 / 3,461 / 3,153 clips), each with
``type`` (triangle, quadrilateral, pentagon, 10-vertex five-point star), ``vertices``
([x, y] canvas px, all inside 21-1004), ``missing_edge_idx`` (the edge from vertex ``i`` to
vertex ``i + 1``, every index of every type occurs) and ``color`` (black, navy (0, 0, 128),
teal (0, 128, 128), dark grey (50, 50, 50), purple (128, 0, 128)). Missing edges are
112-590 px long (stars 112-227, triangles 292-590). The 1M audit found no drawn edges of two
shapes crossing and no missing chord crossing another shape (outlines come within 0.2 px of
each other in ~6 % of shape pairs). The v8 prompt is one of two constant strings (singular
for one shape, plural otherwise).

Drawing, measured 2026-11-23 on the staged clips:

* background (251, 253, 250); every outline is a 5 px stroke in the shape's colour
  (profile half-maximum 4.5-5.5 px), all edges but the missing one drawn from frame 0;
* the missing edge grows as a straight 5 px stroke from vertex ``i`` towards vertex
  ``i + 1``, in the shape's colour, all shapes at once: drawn fraction
  ``t(f) = clip((f - 10) / 27, 0, 1)`` (fitted on 20 clips x 1-3 shapes: tip/length per frame
  median within 0.01 of the line; zero at frame 9.93, one at 36.94);
* 48 frames at 16 fps (10 hold, 27 growing, 11 hold).

Entities per shape ``k``: ``contour_k`` (the drawn edges, an open polyline stored as 2-point
loops of the ``outline`` geometry) and ``stroke_k`` (a ``segment`` from vertex ``i`` whose
state ``scale`` is the drawn fraction; hidden while nothing is drawn). Both are task
entities; the stroke is answer-dependent.

G1 supplement ``g1_check``: on the frames in ``CHECK_FRAMES`` the drawn share of every
closing edge is read from the source along the record's own segment (contiguous run of
pixels within ``INK_TOL`` of the shape colour, from the record's start point) and must equal
the record's ``scale`` within ``FRACTION_TOL``. A closing edge between the wrong vertices,
drawn from the wrong end, stopping short or mistimed is rejected even where the 5 px
unexplained-pixel opening would let a short difference through
(``scripts/blender_train/g49_answer_control.py``).

Source defects: none found (1M audit verdict OK; every ``missing_edge_idx`` valid, every gap
>= 20 px, no crossings). No clip is flagged or excluded.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-49"
FRAMES, FPS = 48, 16.0
BACKGROUND = (251, 253, 250)
STROKE_W = 5
DRAW_START, DRAW_FRAMES = 10, 27
DRAW_END = DRAW_START + DRAW_FRAMES  # first frame with the whole edge drawn (37)
# Key frame where every stroke is long enough for the verifier's 24 px span at 512^2:
# t = 25 / 27 (g49-probe1 at t = 0.74 left the two 115 px star edges 21-23 px wide once the
# ball covered the tip).
MID_FRAME = 35
CHECK_FRAMES = (10, 14, 18, 22, 26, 30, 34, 37, 47)
INK_TOL = 80.0  # RGB distance from the shape colour that counts as drawn
START_SKIP = 8  # px: the corner where the closing edge meets the drawn outline
FRACTION_TOL = 0.06


def drawn_fraction(f: int) -> float:
    """Measured share of the missing edge drawn on frame ``f``."""
    return min(max((f - DRAW_START) / DRAW_FRAMES, 0.0), 1.0)


def angle_deg(a: list[float], b: list[float]) -> float:
    """Record angle (deg, counter-clockwise, y up) of the direction a -> b in canvas px."""
    return math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))


def open_polyline(vertices: list[list[float]], missing: int) -> list[list[float]]:
    """The drawn edges as an open path: vertex ``missing + 1`` round to vertex ``missing``."""
    n = len(vertices)
    return [list(map(float, vertices[(missing + 1 + j) % n])) for j in range(n)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-49 record."""
    shapes = clip.parameters["shapes"]
    ents: list[Entity] = []
    answer = []
    for k, s in enumerate(shapes):
        v = [list(map(float, p)) for p in s["vertices"]]
        n = len(v)
        i = int(s["missing_edge_idx"])
        a, b = v[i], v[(i + 1) % n]
        col = tuple(int(c) for c in s["color"])
        path = open_polyline(v, i)
        ax, ay = path[0]
        local = [[x - ax, y - ay] for x, y in path]
        loops = [[local[j], local[j + 1]] for j in range(n - 1)]
        ents.append(
            Entity(
                f"contour_{k}",
                "contour",
                "task",
                Geom("outline", {"points": local, "loops": loops, "width": STROKE_W}),
                col,
                constant_track(FRAMES, x=ax, y=ay),
                attrs={"shape": s["type"], "path": path, "missing_edge_idx": i},
            )
        )
        length = math.dist(a, b)
        ang = angle_deg(a, b)
        ents.append(
            Entity(
                f"stroke_{k}",
                "closing_edge",
                "task",
                Geom("segment", {"length": round(length, 3), "width": STROKE_W}),
                col,
                [
                    state(
                        a[0],
                        a[1],
                        angle=round(ang, 4),
                        scale=round(drawn_fraction(f), 5),
                        visible=drawn_fraction(f) > 0,
                    )
                    for f in range(FRAMES)
                ],
                answer_dependent=True,
                attrs={"shape": s["type"], "contour": f"contour_{k}", "from": a, "to": b},
            )
        )
        answer.append({"shape": k, "edge": i, "from": a, "to": b})
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"closing_edges": answer},
        background=BACKGROUND,
        scene={"shape_count": len(shapes)},
        events=[
            {"frame": DRAW_START, "type": "draw_start"},
            {"frame": MID_FRAME, "type": "drawing"},
            {"frame": DRAW_END, "type": "draw_end"},
        ],
        flags=[],
    )


def drawn_share(img: np.ndarray, start: tuple, angle: float, length: float, color: tuple) -> float:
    """Contiguous drawn share of a segment in a decoded RGB frame, from ``start``.

    Walks the segment in 1 px steps from ``START_SKIP``; a step is drawn when any pixel of
    its 3 x 3 neighbourhood lies within ``INK_TOL`` of ``color``. Returns the share up to the
    first undrawn step (0 when the first step after the corner is undrawn).
    """
    a = math.radians(angle)
    ux, uy = math.cos(a), -math.sin(a)
    col = np.asarray(color, np.float32)
    h, w = img.shape[:2]
    steps = int(length)
    for d in range(START_SKIP, steps + 1):
        x, y = int(round(start[0] + ux * d)), int(round(start[1] + uy * d))
        if not (1 <= x < w - 1 and 1 <= y < h - 1):
            return (d - 1) / length if d > START_SKIP else 0.0
        patch = img[y - 1 : y + 2, x - 1 : x + 2].reshape(-1, 3).astype(np.float32)
        if np.min(np.linalg.norm(patch - col, axis=1)) > INK_TOL:
            return d / length if d > START_SKIP else 0.0
    return 1.0


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """G1 supplement: every closing edge's drawn share on ``CHECK_FRAMES`` matches the source."""
    out = []
    for e in rec.entities:
        if e.kind != "closing_edge":
            continue
        for f in CHECK_FRAMES:
            if f >= len(frames):
                continue
            s = e.state(f)
            want = float(s.get("scale", 0.0)) if s.get("visible", True) else 0.0
            got = drawn_share(
                frames[f], (s["x"], s["y"]), s.get("angle", 0.0), e.geom.params["length"],
                tuple(s.get("color", e.color)),
            )  # fmt: skip
            if abs(got - want) > FRACTION_TOL:
                out.append(f"{e.id}: frame {f} source draws {got:.2f}, record {want:.2f}")
                break
    return out
