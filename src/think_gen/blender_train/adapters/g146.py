"""G-146 circle all squares among squares and rectangles: a red circle grows round each square.

Facts measured 2026-11-23 on the staged source clips (``outputs/omni-train/train-r1/source``,
20 clips; re-checked by gate G1 on the 200 staged clips):

* every clip is 60 frames at 16 fps; background (251, 253, 250); nothing moves;
* 3-5 axis-aligned rectangles filled with the parameter colour (a 20-colour palette, no
  outline), never overlapping (bounding boxes at least 39 px apart), inside canvas 70-954.
  The source fills the pixel columns ``ceil(cx - w/2) .. floor(cx + w/2)`` (inclusive), so a
  side of even length is drawn one pixel longer than its parameter (79/79 shapes exact);
* the answer is one red (251, 0, 0) circle per square, centred on it, a ``RING_W`` px stroke
  drawn inward from outer radius ``R = w / sqrt(2) + RING_GAP`` (half the diagonal plus 15;
  20/20 clips within 1 px). Every circle grows at once: absent on frames 0-4, outer radius
  ``R (f - 4) / 26`` from frame 5 (a dot) to frame 30 (full), then held to the end
  (frames 36-59 redraw the same circles with slightly different anti-aliasing).

Register (all 10,000 clips, ``params.iter_family``; plan 5.3, D6):

* ``equal_sided_rectangle`` - 49 clips hold a shape typed ``rectangle`` with equal sides
  (always 65 x 65, the size floor). The source draws it as an exact square (equal pixel
  extents) and does not circle it, which contradicts the prompt's own definition ("a square
  has equal width and height"). Policy: **re-solve under the stated rule** - the shipped
  record circles it like every other square (``answer.resolved_squares``); :func:`g1_record`
  keeps the source's drawing so G1 still tests the timing and geometry on these clips.
* ``near_square_rectangle`` - 128 further clips hold a true rectangle whose sides differ by
  1-3 px (ratio below 1.05; 48 clips by 1 px). Drawn unequal in the source (65 x 67 px at
  1024^2) but below one pixel at 512^2. Policy: follow the clip (it is a rectangle and is not
  circled); flagged so the bulk run can drop them if the owner rules them illegible.
* labels: ``square_indices`` lists exactly the shapes typed ``square`` (10,000/10,000) and
  every ``square`` has equal sides; no overlap; no off-canvas shape.

G1 supplement (:func:`g1_check`): the pixel comparison cannot tell a 65 x 65 square from a
65 x 66 rectangle (one pixel of edge, inside G1's edge band), so every shape's drawn pixel
width and height are read from the source first frame and must equal the record's (the
``ceil``/``floor`` fill rule above), which ties each square / rectangle label to pixels.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-146"
FRAMES, FPS = 60, 16.0
BACKGROUND = (251, 253, 250)
RED = (251, 0, 0)
RING_GAP, RING_W = 15.0, 10.0
RING_START, RING_FULL = 5, 30  # first frame with the circle; first full-size frame
NEAR_SQUARE_PX = 3.0  # |w - h| at or below this (and above 0) is flagged near-square


def ring_scale(f: int) -> float:
    """Outer circle radius on frame ``f`` as a share of its full radius (0 before it shows)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


def ring_radius(side: float) -> float:
    """Full outer radius (canvas px) of the circle round a square of side ``side``."""
    return side / math.sqrt(2.0) + RING_GAP


def pixel_span(c: float, size: float) -> tuple[int, int]:
    """First and last pixel (inclusive) the source fills for a side ``size`` centred at ``c``."""
    return math.ceil(c - size / 2), math.floor(c + size / 2)


def is_square(shape: dict) -> bool:
    """The prompt's rule: a square has equal width and height."""
    w, h = shape["size"]
    return float(w) == float(h)


def _record(clip: SourceClip, follow_source: bool) -> TaskRecord:
    p = clip.parameters
    shapes = p["shapes"]
    labelled = [int(i) for i in p["square_indices"]]
    by_rule = [i for i, s in enumerate(shapes) if is_square(s)]
    circled = labelled if follow_source else by_rule
    ents = []
    for i, s in enumerate(shapes):
        x, y = (float(v) for v in s["center"])
        w, h = (float(v) for v in s["size"])
        ents.append(
            Entity(
                f"shape_{i}",
                "square" if is_square(s) else "rectangle",
                "task",
                Geom("rect", {"w": w, "h": h}),
                tuple(int(v) for v in s["color"]),
                constant_track(FRAMES, x=x, y=y),
                attrs={"w": w, "h": h, "source_type": s["type"]},
            )
        )
    for i in circled:
        s = shapes[i]
        x, y = (float(v) for v in s["center"])
        r = round(ring_radius(float(s["size"][0])), 3)
        ents.append(
            Entity(
                f"ring_{i}",
                "answer_ring",
                "task",
                Geom("ring", {"r": r, "width": RING_W}),
                RED,
                [
                    state(x, y, visible=f >= RING_START, scale=round(max(ring_scale(f), 1e-3), 4))
                    for f in range(FRAMES)
                ],
                answer_dependent=True,
                attrs={"target": f"shape_{i}"},
            )
        )
    flags = []
    resolved = sorted(set(by_rule) - set(labelled))
    if resolved:
        flags.append("equal_sided_rectangle")
    if set(labelled) - set(by_rule):
        flags.append("unequal_sided_square")
    if any(0 < abs(float(s["size"][0]) - float(s["size"][1])) <= NEAR_SQUARE_PX for s in shapes):
        flags.append("near_square_rectangle")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "squares": circled,
            "source_square_indices": labelled,
            "resolved_squares": [] if follow_source else resolved,
        },
        background=BACKGROUND,
        # Grey (120, 120, 120) shapes: the RGB inverse is only 26 away, so G1's recolor
        # control takes the farthest RGB corner instead (opt-in).
        scene={"g1_recolor_corner": True},
        events=[
            {"frame": RING_START - 1, "type": "before_rings"},
            {"frame": RING_START, "type": "rings_appear"},
            {"frame": RING_FULL, "type": "rings_full"},
        ],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-146 record (every equal-sided shape circled, D6 re-solve)."""
    return _record(clip, follow_source=False)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (only ``square_indices`` circled), for gate G1."""
    return _record(clip, follow_source=True)


# ---------------------------------------------------------------------------- G1 supplement

PAD = 8  # px searched beyond the record's box (neighbouring shapes are >= 39 px away)
LUMA = np.array([0.299, 0.587, 0.114])


def measured_span(frame: np.ndarray, e: Entity) -> tuple[int, int, int, int] | None:
    """(x0, x1, y0, y1) pixel extent of ``e``'s fill in its box + ``PAD`` on a source frame.

    Read on luma, which the codec does not subsample (a yellow fill differs from the
    background mostly in blue, and 4:2:0 chroma smears that edge over two pixels): a pixel
    is inside when its luma is past half way from the background to the fill, and a column
    (row) is inside when more than half as many of its pixels are inside as in the fullest
    column (row). 79/79 local shapes read their exact ``pixel_span``. Every fill differs from
    the background by at least 26 luma levels.
    """
    s = e.track[0]
    w, h = e.geom.params["w"], e.geom.params["h"]
    x0, y0 = max(0, int(s["x"] - w / 2) - PAD), max(0, int(s["y"] - h / 2) - PAD)
    x1, y1 = int(s["x"] + w / 2) + PAD + 1, int(s["y"] + h / 2) + PAD + 1
    win = frame[y0:y1, x0:x1].astype(np.float64) @ LUMA
    bg = float(np.asarray(BACKGROUND, np.float64) @ LUMA)
    fill = float(np.asarray(e.color, np.float64) @ LUMA)
    m = (win - bg) / (fill - bg) > 0.5
    if not m.any():
        return None
    cf, rf = m.sum(0), m.sum(1)
    cols, rows = np.flatnonzero(cf > 0.5 * cf.max()), np.flatnonzero(rf > 0.5 * rf.max())
    return x0 + int(cols[0]), x0 + int(cols[-1]), y0 + int(rows[0]), y0 + int(rows[-1])


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """Every shape's drawn pixel width and height on the source first frame equal the record's."""
    out = []
    for e in rec.entities:
        if e.kind not in ("square", "rectangle"):
            continue
        got = measured_span(frames[0], e)
        if got is None:
            out.append(f"{e.id}: not found in the source")
            continue
        s = e.track[0]
        ex0, ex1 = pixel_span(s["x"], e.geom.params["w"])
        ey0, ey1 = pixel_span(s["y"], e.geom.params["h"])
        gw, gh = got[1] - got[0] + 1, got[3] - got[2] + 1
        if (gw, gh) != (ex1 - ex0 + 1, ey1 - ey0 + 1):
            out.append(f"{e.id}: drawn {gw} x {gh} px, record {ex1 - ex0 + 1} x {ey1 - ey0 + 1}")
        elif max(abs(got[0] - ex0), abs(got[2] - ey0)) > 1:
            out.append(f"{e.id}: drawn at ({got[0]}, {got[2]}), record ({ex0}, {ey0})")
    return out
