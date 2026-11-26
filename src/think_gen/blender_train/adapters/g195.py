"""G-195 select the rectangle nearest to 2:1: a red circle grows round it.

Facts measured 2026-11-23 on the 200 staged source clips (``outputs/blender-train-1m/source``,
scratch measurement ``measure1.py``) and the parameters of all 10,000 clips:

* every clip is 48 frames at 16 fps; background (251, 253, 250); nothing moves;
* 3-5 axis-aligned filled rectangles (3,304 / 3,333 / 3,363 clips), ``width`` and ``height``
  80-220 px, ``position`` = top-left corner (drawn extents match within 1 px), one of 12
  vivid colours, never repeated within a clip; rectangles never overlap (closest gap 15 px);
* the answer is a red ring centred on ``rectangles[closest_rect_index]``: outer radius
  ``R = half-diagonal + RING_PAD`` (19 px; measured 1st/99th-percentile red radii
  ``hd + 10.45`` / ``hd + 18.44``, 200/200 clips within 1.1 px), stroke ``RING_W`` = 9 px drawn
  inward (PIL ellipse outline), growing linearly from the centre: radius share
  ``(f - 6) / 29`` (a single pixel on frame 6, full from frame 35, held to frame 47).

Register (all 10,000 clips): ``closest_rect_index`` is the argmin of
``|long side / short side - 2|`` in 10,000/10,000 (0 ties; the runner-up is at least 0.356
further from 2:1), so there is no defect to follow or exclude. The full circle runs past the
canvas edge in 1,169 clips (``ring_beyond_canvas``: the source shows it cut off; the record
keeps it whole and the canvas clips it the same way) and passes over another rectangle in
1,856 clips (``ring_over_rect``, a fact of the drawing). Colours carry no task information.

G1 supplement (:func:`g1_check`): every rectangle's drawn box is read from the source first
frame (before the ring) and must equal the record's within ``DIM_TOL`` px, and every source
shape must hold a record rectangle. The pixel comparison alone passed a record whose rival
rectangle was drawn exactly 2:1 (a few px too tall) on 29 of 200 clips.
"""

from __future__ import annotations

import math
from typing import Any

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import CANVAS, Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-195"
FRAMES, FPS = 48, 16.0
BACKGROUND = (251, 253, 250)
RED = (255, 0, 0)
RING_START, RING_FULL = 6, 35  # radius share 0 on frame 6, 1 from frame 35
RING_VISIBLE = RING_START + 1
RING_PAD = 19.0  # outer radius minus the target's half-diagonal (px)
RING_W = 9.0


def ring_scale(f: int) -> float:
    """Radius share of the ring on frame ``f`` (0 up to frame 6, 1 from frame 35)."""
    return min(1.0, max(0.0, (f - RING_START) / (RING_FULL - RING_START)))


def ratio_error(width: float, height: float) -> float:
    """How far a rectangle is from 2:1 in either orientation: ``|long/short - 2|``."""
    return abs(max(width, height) / min(width, height) - 2.0)


def ring_radius(width: float, height: float) -> float:
    """Full outer ring radius (px) round a ``width`` x ``height`` rectangle."""
    return math.hypot(width, height) / 2 + RING_PAD


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-195 record."""
    p = clip.parameters
    rects = p["rectangles"]
    target = int(p["closest_rect_index"])
    ents: list[Entity] = []
    centres = []
    for i, r in enumerate(rects):
        w, h = float(r["width"]), float(r["height"])
        x, y = r["position"]
        cx, cy = x + w / 2, y + h / 2
        centres.append((cx, cy))
        ents.append(
            Entity(
                f"rect_{i}",
                "rectangle",
                "task",
                Geom("rect", {"w": w, "h": h}),
                tuple(int(v) for v in r["color"]),
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"width": w, "height": h, "ratio_error": round(ratio_error(w, h), 4)},
            )
        )
    t = rects[target]
    cx, cy = centres[target]
    big_r = ring_radius(t["width"], t["height"])
    ents.append(
        Entity(
            "ring",
            "answer_ring",
            "task",
            Geom("ring", {"r": round(big_r, 3), "width": RING_W}),
            RED,
            [
                state(cx, cy, visible=f >= RING_VISIBLE, scale=round(max(ring_scale(f), 1e-3), 4))
                for f in range(FRAMES)
            ],
            answer_dependent=True,
            attrs={"target": f"rect_{target}"},
        )
    )
    errs = [ratio_error(r["width"], r["height"]) for r in rects]
    flags = []
    best = min(errs)
    if sum(1 for e in errs if abs(e - best) < 1e-9) > 1:
        flags.append("tie")
    if errs[target] != best:
        flags.append("target_not_nearest_2to1")
    if cx - big_r < 0 or cy - big_r < 0 or cx + big_r > CANVAS or cy + big_r > CANVAS:
        flags.append("ring_beyond_canvas")
    for j, r in enumerate(rects):
        if j == target:
            continue
        x0, y0 = r["position"]
        dx = max(x0 - cx, 0.0, cx - (x0 + r["width"]))
        dy = max(y0 - cy, 0.0, cy - (y0 + r["height"]))
        if math.hypot(dx, dy) < big_r:
            flags.append("ring_over_rect")
            break
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"target_index": target, "ratio_error": [round(e, 4) for e in errs]},
        background=BACKGROUND,
        events=[
            {"frame": RING_START, "type": "before_ring"},
            {"frame": RING_FULL, "type": "ring_full"},
        ],
        flags=flags,
    )


# ---------------------------------------------------------------------------- G1 supplement
# Rectangle sizes read from the source first frame (no ring yet). The answer is a property
# of every rectangle's width and height, and G1's pixel test cannot see a record rectangle
# drawn a few px too large: its agreement stays above 0.6 and nothing is left unexplained
# (``scripts/blender_train/g195_answer_control.py``: a rival recorded exactly 2:1 passed G1
# on 29 of 200 staged clips before this check).

DIM_TOL = 2.5  # px; drawn extents sit 0-1 px inside position + size
COLOR_MATCH = 60.0  # RGB distance of a source pixel to the record colour
MIN_SHAPE_PX = 300


def read_box(frame: Any, centre: tuple[float, float], color: tuple[int, int, int]) -> Any:
    """Pixel bounding box (x0, x1, y0, y1) of the source shape of ``color`` under ``centre``."""
    import cv2
    import numpy as np

    near = np.linalg.norm(frame.astype(np.float32) - np.asarray(color, np.float32), axis=-1)
    m = (near <= COLOR_MATCH).astype(np.uint8)
    _, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    k = lab[int(round(centre[1])), int(round(centre[0]))]
    if k == 0:
        return None
    x, y, w, h = (int(v) for v in stats[k, :4])
    return x, x + w - 1, y, y + h - 1


def g1_check(rec: TaskRecord, frames: list[Any]) -> list[str]:
    """G1 supplement on the source first frame: shape inventory and every rectangle's size."""
    import cv2
    import numpy as np

    out = []
    f0 = frames[0]
    rects = [e for e in rec.entities if e.kind == "rectangle"]
    for e in rects:
        s = e.track[0]
        w, h = e.geom.params["w"], e.geom.params["h"]
        got = read_box(f0, (s["x"], s["y"]), e.color)
        if got is None:
            out.append(f"{e.id}: no source shape of its colour under its centre")
            continue
        want = (s["x"] - w / 2, s["x"] + w / 2, s["y"] - h / 2, s["y"] + h / 2)
        if max(abs(a - b) for a, b in zip(got, want)) > DIM_TOL:
            out.append(f"{e.id}: source box {got}, record {tuple(round(v, 1) for v in want)}")
    fg = np.linalg.norm(f0.astype(np.float32) - np.asarray(rec.background, np.float32), axis=-1)
    n, lab, stats, cents = cv2.connectedComponentsWithStats((fg > COLOR_MATCH).astype(np.uint8),
                                                            connectivity=8)  # fmt: skip
    held = {lab[int(round(e.track[0]["y"])), int(round(e.track[0]["x"]))] for e in rects}
    for k in range(1, n):
        if stats[k, cv2.CC_STAT_AREA] >= MIN_SHAPE_PX and k not in held:
            x, y = cents[k]
            out.append(f"source shape at ({x:.0f}, {y:.0f}) missing from the record")
    return out
