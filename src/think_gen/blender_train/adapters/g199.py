"""G-199 locate line intersections: a red circle at every crossing, one per frame.

Parameters (all 10,000 clips, ``params.iter_family``): ``lines`` (3-6 segments, each with
``start``, ``end``, ``color`` and ``thickness``) and ``intersections`` (2-9 points, the
generator's own labels; the answer). Endpoints 100-922 px, segment length 467-768 px,
thickness 4/5/6/7 px in equal shares, colours grey-ish RGB 70-170 per channel (two lines of a
clip can be 1 RGB apart: colour is not task state). One constant v8 prompt.

Drawing, measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source``,
scratch measurements in the brief's scratch folder):

* 16 fps, **frames = 17 + len(intersections)** on 200 / 200; background (251, 253, 250);
* every line is drawn at its ``thickness`` with flat ends (PIL ``line``; colour reaches
  <= 0.5 px past an end), in list order, a later line over an earlier one (632 of 655
  measured crossings; the rest are near-equal colours);
* circle ``k`` (list order) appears whole on frame ``9 + k`` and stays: red (252, 0, 0)
  ring, centred on the recorded point (fit offset |dx|, |dy| <= 0.2 px on 380 isolated
  circles), outer radius 17, inner 12 (PIL ellipse outline, width 5 drawn inward).

Register over all 10,000 (plan 5.3, policy D6; counts from
``scripts/blender_train/g199_register.py``):

* **Recorded crossings** follow the generator's rule, which reproduces every label: a pair
  is labelled when the crossing of the two infinite lines lies at most half the summed
  stroke widths past an end of either segment, i.e. when one stroke's end reaches into the
  other stroke (10,000 / 10,000 clips, 0 pair mismatches, once recorded points - up to
  3.6 px off their pair's line crossing - are matched globally, rule pairs first; 5 clips
  hold two crossings within ~1 px of each other). ``end_on_stroke`` clips (787; 819 points)
  circle a point where one segment stops up to 6.92 px short of the other's centre line.
  **Followed**: in the drawing (and in the natural scene, where the cord end lies on the
  other cord) the two segments meet there, and 1,091 true crossings overshoot the other
  centre line by less than 7 px, so a centre-line re-solve would give opposite answers to
  configurations that look the same at 512^2.
* ``touch_uncircled`` clips (121; two strokes overlap side by side at a shallow angle and the
  generator leaves the pair uncircled; 6 of them are also ``end_on_stroke``): under the
  stroke reading adopted above the clip contradicts its prompt, and a re-solve would have
  to invent a circle position along a sliver of overlap; neither is well posed, so the
  adapter flags them and the design refuses (raises on) them.

The record draws the source exactly (G1 checks it on every clip); flags carry the register.
"""

from __future__ import annotations

import math
from typing import Any

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-199"
FPS = 16.0
BACKGROUND = (251, 253, 250)
RED = (252, 0, 0)
FIRST_CIRCLE = 9  # circle k appears on frame 9 + k
TAIL = 8  # frames held after the last circle appears
RING_R, RING_W = 17.0, 5.0  # outer radius and stroke of the source circle (px)
MATCH_PX = 8.0  # a recorded point lies within 3.6 px of its pair's line crossing (10,000 clips)


def frame_count(n_points: int) -> int:
    """Source clip length: 9 lead frames, one per circle, 8 held."""
    return FIRST_CIRCLE + n_points + TAIL


def pair_geometry(a: dict[str, Any], b: dict[str, Any]) -> dict[str, float] | None:
    """Crossing of two segments' infinite lines and how far inside each segment it lies.

    ``margin_a`` / ``margin_b``: distance (px) from the crossing to the nearer end of that
    segment, negative when the crossing lies beyond the end. ``gap``: shortest distance
    between the two centre-line segments. None for parallel lines.
    """
    p = (float(a["start"][0]), float(a["start"][1]))
    r = (float(a["end"][0]) - p[0], float(a["end"][1]) - p[1])
    s = (float(b["start"][0]), float(b["start"][1]))
    d = (float(b["end"][0]) - s[0], float(b["end"][1]) - s[1])
    den = r[0] * d[1] - r[1] * d[0]
    if abs(den) < 1e-9:
        return None
    qp = (s[0] - p[0], s[1] - p[1])
    t = (qp[0] * d[1] - qp[1] * d[0]) / den
    u = (qp[0] * r[1] - qp[1] * r[0]) / den
    la, lb = math.hypot(*r), math.hypot(*d)
    cos = abs(r[0] * d[0] + r[1] * d[1]) / (la * lb)
    return {
        "x": p[0] + t * r[0],
        "y": p[1] + t * r[1],
        "margin_a": min(t, 1 - t) * la,
        "margin_b": min(u, 1 - u) * lb,
        "angle": math.degrees(math.acos(min(1.0, cos))),
        "gap": segment_gap(a, b),
    }


def _point_seg(px: float, py: float, a: tuple, b: tuple) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / n))
    return math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy))


def segment_gap(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Shortest distance between two centre-line segments (0 when they cross)."""
    a0, a1 = tuple(a["start"]), tuple(a["end"])
    b0, b1 = tuple(b["start"]), tuple(b["end"])

    def orient(p: tuple, q: tuple, r_: tuple) -> float:
        return (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])

    if orient(a0, a1, b0) * orient(a0, a1, b1) < 0 and orient(b0, b1, a0) * orient(b0, b1, a1) < 0:
        return 0.0
    return min(
        _point_seg(a0[0], a0[1], b0, b1),
        _point_seg(a1[0], a1[1], b0, b1),
        _point_seg(b0[0], b0[1], a0, a1),
        _point_seg(b1[0], b1[1], a0, a1),
    )


def classify(lines: list[dict[str, Any]], points: list[list[float]]) -> dict[str, Any]:
    """Register classes of one clip: which pairs are labelled, and how each is drawn.

    A recorded point is matched to the labelled pair (generator rule) whose line crossing is
    nearest to it. Returns the matched pair per point and the register flags.
    """
    pairs = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            g = pair_geometry(lines[i], lines[j])
            if g is None:
                continue
            tol = (lines[i]["thickness"] + lines[j]["thickness"]) / 2
            g.update(i=i, j=j, tol=tol, rule=g["margin_a"] >= -tol and g["margin_b"] >= -tol)
            pairs.append(g)
    # Global greedy assignment, pairs that satisfy the generator rule first: near-concurrent
    # crossings (two pairs crossing within ~1 px, 5 clips) otherwise swap partners.
    used: set[int] = set()
    matched: list[int | None] = [None] * len(points)
    for want_rule in (True, False):
        cands = sorted(
            (math.hypot(g["x"] - x, g["y"] - y), n, k)
            for n, (x, y) in enumerate(points)
            for k, g in enumerate(pairs)
            if g["rule"] == want_rule
        )
        for dd, n, k in cands:
            if dd <= MATCH_PX and matched[n] is None and k not in used:
                matched[n] = k
                used.add(k)
    flags = []
    if any(m is None for m in matched):
        flags.append("unmatched_point")
    end_on_stroke = [k for k in used if min(pairs[k]["margin_a"], pairs[k]["margin_b"]) < 0]
    if end_on_stroke:
        flags.append("end_on_stroke")
    touch = [k for k, g in enumerate(pairs) if k not in used and g["gap"] <= g["tol"]]
    if touch:
        flags.append("touch_uncircled")
    return {"pairs": pairs, "matched": matched, "flags": flags,
            "end_on_stroke": len(end_on_stroke), "touch": len(touch)}  # fmt: skip


def line_state(line: dict[str, Any]) -> dict[str, float]:
    """Anchor (start) and angle (deg, counter-clockwise with y up) of one segment."""
    (x0, y0), (x1, y1) = line["start"], line["end"]
    return {
        "x": float(x0),
        "y": float(y0),
        "angle": math.degrees(math.atan2(-(float(y1) - y0), float(x1) - x0)),
        "length": math.hypot(float(x1) - x0, float(y1) - y0),
    }


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-199 record."""
    p = clip.parameters
    lines, points = p["lines"], p["intersections"]
    frames = frame_count(len(points))
    ents = []
    for i, ln in enumerate(lines):
        s = line_state(ln)
        ents.append(
            Entity(
                f"line_{i}",
                "segment",
                "task",
                Geom("segment", {"length": round(s["length"], 3), "width": float(ln["thickness"])}),
                tuple(int(v) for v in ln["color"]),
                constant_track(frames, x=s["x"], y=s["y"], angle=round(s["angle"], 4)),
                attrs={
                    "start": [float(v) for v in ln["start"]],
                    "end": [float(v) for v in ln["end"]],
                    "thickness": int(ln["thickness"]),
                },
            )
        )
    for k, (x, y) in enumerate(points):
        on = FIRST_CIRCLE + k
        ents.append(
            Entity(
                f"circle_{k}",
                "answer_ring",
                "task",
                Geom("ring", {"r": RING_R, "width": RING_W}),
                RED,
                [state(x, y, visible=f >= on) for f in range(frames)],
                answer_dependent=True,
                attrs={"appears": on},
            )
        )
    reg = classify(lines, points)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"intersections": [[float(x), float(y)] for x, y in points]},
        background=BACKGROUND,
        # Line colours are mid-greys (every channel 70-170): the default recolor control
        # (RGB inverse) moves them < 60 RGB, i.e. it would test nothing.
        scene={"g1_recolor_corner": True},
        events=[{"frame": FIRST_CIRCLE - 1, "type": "before_circles"}]
        + [{"frame": FIRST_CIRCLE + k, "type": f"circle_{k}"} for k in range(len(points))],
        flags=reg["flags"],
    )


# ---------------------------------------------------------------------------- G1 supplement
# Gate G1's unexplained-blob test is blind to a missing circle: every circle sits on a
# crossing, and the edge bands of the two lines through it cut the 5 px ring into four short
# arcs (~40-75 px each after the opening, under the 150 px bar), so the standard ``late``
# control passed 20 / 20 on the first G1 run. Circles are the only red in the picture (line
# colours are 70-170 per channel, >= 128 RGB from the red), so the supplement compares the
# source's red pixels with the record's visible circles on every frame.

RED_TOL = 60.0  # RGB distance from RED that counts as circle red (G1's COLOR_TOL)
RING_MISMATCH_PX = 60  # largest red mismatch blob (8-connected, no opening) a frame may hold


def red_mismatch(rec: TaskRecord, frame: int, src: Any) -> int:
    """Largest blob (px) where the source's red and the record's visible circles disagree."""
    import cv2
    import numpy as np

    from think_gen.blender_train.raster import entity_mask

    s_red = np.linalg.norm(src.astype(np.float32) - np.asarray(RED, np.float32), axis=-1)
    s_red = s_red <= RED_TOL
    r_red = np.zeros(s_red.shape, bool)
    for e in rec.entities:
        if e.kind == "answer_ring" and e.state(frame).get("visible", True):
            r_red |= entity_mask(rec, e, frame)
    k = np.ones((3, 3), np.uint8)
    sd = cv2.dilate(s_red.astype(np.uint8), k).astype(bool)
    rd = cv2.dilate(r_red.astype(np.uint8), k).astype(bool)
    bad = ((s_red & ~rd) | (r_red & ~sd)).astype(np.uint8)
    # No opening: 4:2:0 chroma leaves only 2-4 px of a 5 px red ring within RED_TOL, which a
    # 3 x 3 opening erases (a missing ring then measured 31 px). The 1 px dilation above
    # absorbs registration and anti-aliasing instead.
    n, _, stats, _ = cv2.connectedComponentsWithStats(bad, connectivity=8)
    return int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0


def g1_check(rec: TaskRecord, frames: list) -> list[str]:
    """G1 supplement: on every frame the red circles shown equal the record's circles."""
    out = []
    for f in range(min(len(frames), rec.frames)):
        px = red_mismatch(rec, f, frames[f])
        if px > RING_MISMATCH_PX:
            out.append(f"circles: red mismatch {px} px on frame {f}")
            break
    return out
