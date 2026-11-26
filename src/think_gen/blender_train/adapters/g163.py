"""G-163 identify one and nine: a red circle grows round digit 1 and round digit 9.

Parameters (all 10,000 clips, ``params.iter_family``): ``numbers`` (5-9 distinct digits 1-9,
about a fifth each count; 1 and 9 are present in 10,000 / 10,000), each with a ``value`` and a
``position`` (x and y 95-928 px; any two positions at least 191 px apart in the Chebyshev
norm) and ``target_numbers`` (always ``[1, 9]``). One constant v8 prompt.

Facts measured 2026-11-23 on the 200 staged source clips (``outputs/blender-train-1m/source``,
scratch measurements on the cluster; re-checked by gate G1):

* every clip is 14 frames at 16 fps; background white; nothing moves;
* each digit is black DejaVu Sans placed by its bounding box: with ``(w, h)`` the size of
  ``textbbox((0, 0))`` the text origin is ``(x - w / 2, y - h / 2)`` (PIL anchor "la"), so the
  ink sits ~30 px *below* ``position``. **The font size is not in the parameters**: it is one
  size per clip, 129-160 px on the 200 clips (fitted from every digit's ink box, mean error
  < 1 px per box edge). The record uses ``FONT_NOMINAL`` and :func:`calibrate` reads the
  clip's size from the source first frame for gate G1 only (the natural design does not draw
  source glyphs, so it does not need it);
* the answer: a red (255, 0, 0) circle centred exactly on ``position`` of 1 and of 9 (fitted
  centre within 0.1 px), drawn over the digits, both circles in step: absent on frames 0-2,
  outer radius ``10 + (R - 10) (f - 3) / 7`` on frames 3-10 (within 1.2 px on 400 circles),
  ``R`` from frame 10 on, where ``R = RING_K h + RING_C`` (``h`` the digit's textbbox
  height; 400 circles within 1.3 px); the stroke is drawn inward and widens with the radius,
  ``min(8, max(3, 0.14 r))`` px (3 px at frames 3-4, 8 px from frame 7).

G1 supplement (:func:`g1_check`): agreement and the unexplained-blob test cannot tell one
digit from another of the same size (a "7" recorded where the source shows "1" explains most
of the ink within the 6 px radius), so every digit's raster glyph is compared with the source
ink on frame 0 (no circle there yet): the largest mismatch blob must stay under
``GLYPH_MAX_PX``.

Source-defect register (plan 5.3, D6), all 10,000 clips: none. Digits never repeat, 1 and 9
are always present, ``target_numbers`` is always ``[1, 9]``; the design refuses 0 clips.
"""

from __future__ import annotations

import copy
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import numpy as np

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-163"
FRAMES, FPS = 14, 16.0
BACKGROUND = (255, 255, 255)
INK = (0, 0, 0)
RED = (255, 0, 0)
FONT_NOMINAL = 145  # median calibrated size of the 200 staged clips (129-160)
FONT_RANGE = (118, 176)  # sizes calibrate() searches
RING_START, RING_FULL = 3, 10  # first frame with the circles; first frame at full size
RING_R0 = 10.0  # outer radius on frame 3
RING_K, RING_C = 0.843, 10.4  # full outer radius = K * textbbox height + C
RING_W_MIN, RING_W_MAX, RING_W_PER_R = 3.0, 8.0, 0.14
ARC_STEP = 6.0  # degrees between ring polygon vertices (chord error < 0.6 px at r = 110)
GLYPH_MAX_PX = 40  # largest frame-0 glyph mismatch blob (a wrong digit: >= 300 px)
INK_MAX = 128  # a source pixel is ink when every channel is below this


@lru_cache(maxsize=1024)
def glyph(value: int, size: int) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """``textbbox((0, 0))`` and ink box of a digit in DejaVu Sans at ``size`` (host only: PIL).

    Both are relative to the text origin (PIL anchor "la").
    """
    from PIL import Image, ImageDraw

    from think_gen.blender_train.raster import text_font

    font = text_font(float(size))
    bbox = tuple(float(v) for v in font.getbbox(str(value)))
    im = Image.new("L", (int(size * 2), int(size * 2)), 0)
    ImageDraw.Draw(im).text((0, 0), str(value), fill=255, font=font)
    ys, xs = np.nonzero(np.asarray(im) > 127)
    ink = (float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1))
    return bbox, ink


def ring_outer(full: float, f: int) -> float:
    """Outer radius (canvas px) of a circle whose full radius is ``full`` on frame ``f``."""
    if f < RING_START:
        return 0.0
    if f >= RING_FULL:
        return full
    return RING_R0 + (full - RING_R0) * (f - RING_START) / (RING_FULL - RING_START)


def ring_width(r: float) -> float:
    """Stroke width (px, drawn inward) of the source circle at outer radius ``r``."""
    return min(RING_W_MAX, max(RING_W_MIN, RING_W_PER_R * r))


def annulus(r_out: float, width: float) -> list[list[float]]:
    """Local outline of a full ring: outer circle forward, inner circle back (a keyhole
    polygon, which fills as the annulus)."""
    r_in = max(0.5, r_out - width)
    n = int(360 / ARC_STEP) + 1
    angs = [np.deg2rad(360.0 * k / (n - 1)) for k in range(n)]
    outer = [[round(r_out * np.cos(a), 2), round(r_out * np.sin(a), 2)] for a in angs]
    inner = [[round(r_in * np.cos(a), 2), round(r_in * np.sin(a), 2)] for a in angs[::-1]]
    return outer + inner


def entities(numbers: list[dict[str, Any]], targets: list[int], size: int) -> list[Entity]:
    """Digit and circle entities for one clip at text size ``size``."""
    ents = []
    full = {}
    for n in numbers:
        v = int(n["value"])
        x, y = (float(c) for c in n["position"])
        (bx0, by0, bx1, by1), (ix0, iy0, ix1, iy1) = glyph(v, size)
        w, h = bx1 - bx0, by1 - by0
        ox, oy = x - w / 2, y - h / 2  # text origin (anchor "la")
        full[v] = RING_K * h + RING_C
        ents.append(
            Entity(
                f"digit_{v}",
                "digit",
                "task",
                Geom("text", {"text": str(v), "size": float(size), "anchor": "la"}),
                INK,
                constant_track(FRAMES, x=ox, y=oy),
                attrs={
                    "value": v,
                    "position": [x, y],
                    # Ink box in canvas px: the design centres its tile on it (Blender has no
                    # DejaVu metrics).
                    "ink_box": [
                        round(ox + ix0, 2),
                        round(oy + iy0, 2),
                        round(ox + ix1, 2),
                        round(oy + iy1, 2),
                    ],  # fmt: skip
                    "target": v in targets,
                },
            )
        )
    for t in targets:
        n = next(m for m in numbers if int(m["value"]) == int(t))
        x, y = (float(c) for c in n["position"])
        r = full[int(t)]
        track = []
        for f in range(FRAMES):
            ro = ring_outer(r, f)
            if ro <= 0:
                track.append(state(x, y, visible=False))
            else:
                track.append(
                    state(x, y, visible=True, ro=round(ro, 3), points=annulus(ro, ring_width(ro)))
                )
        ents.append(
            Entity(
                f"ring_{t}",
                "answer_ring",
                "task",
                Geom("poly", {"points": annulus(r, RING_W_MAX)}),
                RED,
                track,
                answer_dependent=True,
                attrs={"target": f"digit_{t}", "r_full": round(r, 2)},
            )
        )
    return ents


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-163 record (digits at the nominal text size; see :func:`calibrate`)."""
    p = clip.parameters
    numbers = [{"value": int(n["value"]), "position": [float(c) for c in n["position"]]}
               for n in p["numbers"]]  # fmt: skip
    targets = [int(t) for t in p["target_numbers"]]
    values = [n["value"] for n in numbers]
    flags = ["font_size_nominal"]
    if len(set(values)) != len(values):
        flags.append("duplicate_digit")
    missing = [t for t in targets if t not in values]
    if missing:
        raise ValueError(f"{clip.clip_id}: target digits {missing} not on the canvas")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=entities(numbers, targets, FONT_NOMINAL),
        answer={"targets": targets, "values": values},
        background=BACKGROUND,
        scene={"numbers": numbers, "targets": targets, "font_size": FONT_NOMINAL},
        events=[
            {"frame": RING_START - 1, "type": "before_circles"},
            {"frame": (RING_START + RING_FULL) // 2, "type": "circles_half"},
            {"frame": RING_FULL, "type": "circles_full"},
        ],
        flags=flags,
    )


def ink_mask(frame: np.ndarray) -> np.ndarray:
    """Black ink of a source RGB frame."""
    return frame.max(axis=2) < INK_MAX


def source_ink_box(ink: np.ndarray, x: float, y: float) -> tuple[float, ...] | None:
    """Ink box of the digit placed at ``position`` (x, y): the window -70..70 x -50..115
    around it holds only that digit (positions are >= 191 px apart, Chebyshev)."""
    x0, x1 = int(max(0, x - 70)), int(min(ink.shape[1], x + 70))
    y0, y1 = int(max(0, y - 50)), int(min(ink.shape[0], y + 115))
    ys, xs = np.nonzero(ink[y0:y1, x0:x1])
    if len(xs) < 50:
        return None
    return (float(xs.min() + x0), float(ys.min() + y0), float(xs.max() + 1 + x0),
            float(ys.max() + 1 + y0))  # fmt: skip


def fit_size(numbers: list[dict[str, Any]], first_frame: np.ndarray) -> int | None:
    """Text size whose predicted ink boxes best match the source first frame."""
    ink = ink_mask(first_frame)
    seen = []
    for n in numbers:
        box = source_ink_box(ink, *n["position"])
        if box is not None:
            seen.append((n, box))
    if not seen:
        return None
    best = None
    for size in range(FONT_RANGE[0], FONT_RANGE[1] + 1):
        err = 0.0
        for n, box in seen:
            x, y = n["position"]
            (bx0, by0, bx1, by1), (ix0, iy0, ix1, iy1) = glyph(int(n["value"]), size)
            ox, oy = x - (bx1 - bx0) / 2, y - (by1 - by0) / 2
            pred = (ox + ix0, oy + iy0, ox + ix1, oy + iy1)
            err += sum(abs(a - b) for a, b in zip(pred, box))
        if best is None or err < best[0]:
            best = (err, size)
    return best[1]


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """Read the clip's text size from the source first frame (gate G1 only).

    Only the geometry the parameters lack changes, and it changes on the record's own
    entities (so a perturbed control record keeps its perturbation): each glyph's size and
    the matching shift of its text origin, and each circle's radius schedule rescaled to the
    full radius that follows from the new size. Positions, values, timing and the answer are
    untouched.
    """
    size = fit_size(rec.scene["numbers"], first_frame)
    if size is None:
        return rec
    out = copy.deepcopy(rec)
    old = int(rec.scene["font_size"])
    full = {}
    for e in out.entities:
        if e.kind != "digit":
            continue
        v = int(e.attrs["value"])
        (a0, b0, a1, b1), _ = glyph(v, old)
        (c0, d0, c1, d1), (ix0, iy0, ix1, iy1) = glyph(v, size)
        dx, dy = ((a1 - a0) - (c1 - c0)) / 2, ((b1 - b0) - (d1 - d0)) / 2
        for s in e.track:
            s["x"], s["y"] = round(s["x"] + dx, 2), round(s["y"] + dy, 2)
        e.geom.params["size"] = float(size)
        s0 = e.track[0]
        e.attrs["ink_box"] = [round(s0["x"] + ix0, 2), round(s0["y"] + iy0, 2),
                              round(s0["x"] + ix1, 2), round(s0["y"] + iy1, 2)]  # fmt: skip
        full[v] = RING_K * (d1 - d0) + RING_C
    for e in out.entities:
        if e.kind != "answer_ring":
            continue
        v = int(e.attrs["target"].split("_")[1])
        if v not in full:  # its digit was dropped (control): keep the nominal circle
            continue
        r_old, r_new = float(e.attrs["r_full"]), full[v]
        for s in e.track:
            if s.get("ro") is None:
                continue
            ro = RING_R0 + (s["ro"] - RING_R0) * (r_new - RING_R0) / (r_old - RING_R0)
            s["ro"] = round(ro, 3)
            s["points"] = annulus(ro, ring_width(ro))
        e.geom.params["points"] = annulus(r_new, RING_W_MAX)
        e.attrs["r_full"] = round(r_new, 2)
    out.scene["font_size"] = size
    out.flags = [f for f in out.flags if f != "font_size_nominal"] + ["font_size_calibrated"]
    return out


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """G1 supplement on the source first frame: every digit's glyph matches the source ink
    (largest mismatch blob <= ``GLYPH_MAX_PX`` px, 1 px registration tolerance)."""
    import cv2

    from think_gen.blender_train.raster import entity_mask

    out = []
    src = ink_mask(frames[0])
    k = np.ones((3, 3), np.uint8)
    sd = cv2.dilate(src.astype(np.uint8), k).astype(bool)
    for e in rec.entities:
        if e.kind != "digit":
            continue
        m = entity_mask(rec, e, 0)
        if not m.any():
            out.append(f"{e.id}: empty glyph")
            continue
        md = cv2.dilate(m.astype(np.uint8), k).astype(bool)
        ys, xs = np.nonzero(m)
        win = np.zeros_like(m)
        win[max(0, ys.min() - 8) : ys.max() + 9, max(0, xs.min() - 8) : xs.max() + 9] = True
        bad = (((m & ~sd) | (src & ~md)) & win).astype(np.uint8)
        bad = cv2.morphologyEx(bad, cv2.MORPH_OPEN, k)
        n, _, stats, _ = cv2.connectedComponentsWithStats(bad, connectivity=8)
        worst = int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0
        if worst > GLYPH_MAX_PX:
            out.append(f"{e.id}: glyph mismatch {worst} px")
    return out
