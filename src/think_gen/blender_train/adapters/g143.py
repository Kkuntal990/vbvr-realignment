"""G-143 select the box with the most dots: a red circle is drawn round it.

Facts measured 2026-11-23 on the staged source clips (``outputs/blender-train-1m/source``;
re-checked by gate G1 on 200 clips):

* every clip is 56 frames at 16 fps; background (251, 253, 250); nothing moves;
* 3 or 4 axis-aligned boxes, filled with the parameter colour (a 20-colour palette, no
  repeat within a clip), no outline, edges at ``center +- size / 2`` (within 1 px), sides
  150-300 px, at least 30 px apart, inside canvas 50-974;
* ``dot_count`` (2-15) black dots per box, each a disc of ~97 px^2 (radius 5.5), at least
  15 px from the box edge and ~15 px apart (centre to centre). **The dot positions are not
  in the parameters and follow no recoverable rule** (uniform-looking scatter); see below;
* the answer is a red (255, 0, 0) circle centred on ``boxes[target_index]``: radius
  ``max(w, h) / 2 + 20`` at the middle of an 8 px stroke (20/20 clips within 0.6 px),
  drawn as an arc that starts at 3 o'clock and runs clockwise on screen, 15 deg per frame
  from frame 17 (end angle ``15 (f - 16) - ARC_LAG``), closed from frame 40 to the end.

**Dots by rule, not by pixels (plan Appendix B).** The record places each box's dots by a
deterministic design rule instead of copying the source scatter: the box is a seed-cell
tray of ``CELL`` px cells inside a ``RIM`` px rim, and ``dot_count`` cells, chosen by a
generator seeded with the clip id and box index, hold a dot at the cell centre. The rule
needs ``cells >= dot_count``, which holds on 34,989/34,989 boxes (the tightest, 15 dots in a
150 px box, has 4 x 4 = 16 cells). Source dot positions are therefore NOT reproduced: dot entities
are explain-only in G1 (``g1_explain_only``), and :func:`g1_check` instead counts the dark
discs inside every box on the source first frame (touching discs split by area) and
requires the record's number of dots in that box.

Register (all 10,000 clips): the box with the most dots is unique in every clip (0 ties)
and ``target_index`` always points at it (0 mismatches); boxes never overlap. No source
defect to follow or exclude.
"""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-143"
FRAMES, FPS = 56, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RED = (255, 0, 0)
DOT_R = 5.5
DOT_AREA = 97.0  # px^2 of one source dot
DARK_MAX = 90  # a source pixel is dot ink when every channel is below this
RING_GAP, RING_W = 24.0, 8.0  # outer radius max(w, h)/2 + RING_GAP, stroke RING_W inward
ARC_START, ARC_DONE = 17, 40  # first frame with arc; first frame the circle is closed
ARC_HALF = 28  # key frame half way round (the 12 deg arc of frame 17 is too short to mask)
ARC_DEG_PER_FRAME = 15.0
ARC_LAG = 3.0  # degrees the measured arc end trails 15 (f - 16)
ARC_STEP = 10.0  # degrees between arc polygon vertices (chord error < 0.7 px)
CELL, RIM = 32.0, 10.0  # seed-cell pitch and least tray rim (canvas px) of the dot rule


def arc_end(f: int) -> float:
    """End angle (deg, clockwise on screen from 3 o'clock) of the arc on frame ``f``."""
    if f < ARC_START:
        return 0.0
    if f >= ARC_DONE:
        return 360.0
    return max(1.0, ARC_DEG_PER_FRAME * (f - ARC_START + 1) - ARC_LAG)


def arc_points(r_out: float, width: float, end: float) -> list[list[float]]:
    """Local outline (canvas px, y down) of a stroked arc from 3 o'clock clockwise to ``end``.

    Outer arc forward, inner arc back: a closed band (a full circle is a keyhole polygon,
    which fills as the annulus).
    """
    r_in = r_out - width
    n = max(2, math.ceil(end / ARC_STEP) + 1)
    angs = [math.radians(end * k / (n - 1)) for k in range(n)]
    outer = [[round(r_out * math.cos(a), 2), round(r_out * math.sin(a), 2)] for a in angs]
    inner = [[round(r_in * math.cos(a), 2), round(r_in * math.sin(a), 2)] for a in angs[::-1]]
    return outer + inner


def cells(w: float, h: float) -> list[tuple[float, float]]:
    """Cell centres (local canvas px, box centre at 0, 0) of the seed-cell rule, row-major."""
    cols = int((w - 2 * RIM) // CELL)
    rows = int((h - 2 * RIM) // CELL)
    x0 = -(cols - 1) * CELL / 2
    y0 = -(rows - 1) * CELL / 2
    return [(x0 + c * CELL, y0 + r * CELL) for r in range(rows) for c in range(cols)]


def dot_cells(clip_id: str, i: int, w: float, h: float, count: int) -> list[int]:
    """Indices of the cells that hold a dot (deterministic per clip and box)."""
    n = len(cells(w, h))
    if count > n:
        raise ValueError(f"{count} dots do not fit {n} cells of a {w} x {h} box")
    return sorted(random.Random(f"{FAMILY}:{clip_id}:{i}").sample(range(n), count))


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-143 record."""
    p = clip.parameters
    boxes = p["boxes"]
    target = int(p["target_index"])
    ents, dots = [], []
    for i, b in enumerate(boxes):
        (x, y), (w, h) = b["center"], b["size"]
        n = int(b["dot_count"])
        ents.append(
            Entity(
                f"box_{i}",
                "box",
                "task",
                Geom("rect", {"w": float(w), "h": float(h)}),
                tuple(int(v) for v in b["color"]),
                constant_track(FRAMES, x=x, y=y),
                attrs={
                    "dot_count": n,
                    "size": [float(w), float(h)],
                    "cells": len(cells(w, h)),
                },  # fmt: skip
            )
        )
        grid = cells(w, h)
        for k, c in enumerate(dot_cells(clip.clip_id, i, w, h, n)):
            dx, dy = grid[c]
            dots.append(
                Entity(
                    f"dot_{i}_{k}",
                    "dot",
                    "static",
                    Geom("circle", {"r": DOT_R}),
                    INK,
                    constant_track(FRAMES, x=x + dx, y=y + dy),
                    attrs={"g1_explain_only": True, "g1_count_in": f"box_{i}", "cell": c},
                )
            )
    t = boxes[target]
    (x, y), (w, h) = t["center"], t["size"]
    r_out = max(w, h) / 2 + RING_GAP
    ring = Entity(
        "ring",
        "answer_ring",
        "task",
        Geom("poly", {"points": arc_points(r_out, RING_W, 360.0)}),
        RED,
        [
            state(x, y, visible=f >= ARC_START, points=arc_points(r_out, RING_W, arc_end(f)))
            if f >= ARC_START
            else state(x, y, visible=False)
            for f in range(FRAMES)
        ],
        answer_dependent=True,
        attrs={"target": f"box_{target}", "r_out": r_out, "width": RING_W},
    )
    counts = [int(b["dot_count"]) for b in boxes]
    flags = []
    if counts.count(max(counts)) != 1:
        flags.append("tie")
    if counts[target] != max(counts):
        flags.append("target_not_most_dots")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents + dots + [ring],
        answer={"target_index": target, "dot_counts": counts},
        background=BACKGROUND,
        scene={"dot_positions": "rule", "cell": CELL, "rim": RIM},
        events=[
            {"frame": ARC_START - 1, "type": "before_circle"},
            {"frame": ARC_HALF, "type": "circle_half"},
            {"frame": ARC_DONE, "type": "circle_closed"},
        ],
        flags=flags,
    )


def count_dots(frame: np.ndarray, rect: tuple[float, float, float, float]) -> int:
    """Dark discs inside a box of a source RGB frame (2 px inset; touching discs by area)."""
    x0, y0, x1, y1 = (int(round(v)) for v in rect)
    inner = frame[y0 + 2 : y1 - 2, x0 + 2 : x1 - 2]
    dark = (inner.max(axis=2) < DARK_MAX).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    total = 0
    for k in range(1, n):
        area = float(stats[k, cv2.CC_STAT_AREA])
        if area >= 0.35 * DOT_AREA:
            total += max(1, int(round(area / DOT_AREA)))
    return total


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """G1 supplement: the dots of every box, counted on the source first frame, must equal
    the number of record dots in that box (positions are by rule, see the module doc)."""
    out = []
    for e in rec.entities:
        if e.kind != "box":
            continue
        s = e.track[0]
        w, h = e.geom.params["w"], e.geom.params["h"]
        rect = (s["x"] - w / 2, s["y"] - h / 2, s["x"] + w / 2, s["y"] + h / 2)
        want = sum(1 for d in rec.entities if d.attrs.get("g1_count_in") == e.id)
        got = count_dots(frames[0], rect)
        if got != want:
            out.append(f"{e.id}: source shows {got} dots, record {want}")
    return out
