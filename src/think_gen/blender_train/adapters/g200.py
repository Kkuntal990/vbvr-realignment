"""G-200 circle the maximum value: a red circle grows round the largest of 4-6 numbers.

Parameters (all 10,000 clips): ``numbers`` (4, 5 or 6 integers 1-99, about a third each;
duplicates in 674 clips, never of the maximum), ``positions`` (one centre per number, x and y
180-844, at least 150 px apart), ``colors`` (a free RGB triple per number, 49,932 distinct)
and ``max_index`` (the largest number; unique and correct in 10,000 / 10,000). One constant
v8 prompt ("There are multiple numbers on the screen, circle the one with the largest
value").

Facts measured 2026-11-23 on the staged source clips (``outputs/blender-train-1m/source``;
re-checked by gate G1 on 200 clips):

* every clip is 48 frames at 16 fps; background (251, 253, 250); the numbers never move;
* each number is DejaVu Sans Bold at 120 px in its colour, placed by its bounding box: with
  ``(w, h)`` the size of ``textbbox((0, 0))``, the text origin is ``(x - w / 2, y - h / 2 +
  1)`` (IoU 0.948 with the source ink over 10 clips; size 118/122 and offsets of +-1 px fit
  worse); a two-digit number's ink is ~150 x 90 px;
* the answer is a red (255, 0, 0) circle centred on ``positions[max_index]`` (within 0.5 px
  on 24 clips), a 3 px stroke inside an outer radius that grows linearly from 7.5 px on
  frame 8 to 150 px on frame 27 (``150 (f - 7) / 20``: 7.5 / 15 / 22.5 ... 150 measured on
  24 clips within 1 px), then stays to the last frame; it is drawn over the numbers.

Gate-G1 details: a number whose colour lies within 60 RGB of the background (434 numbers in
428 clips) would be "explained" as background if it were missing, so the record asks G1 to
explain source pixels by the background only within ``EXPLAIN_TOL`` (scene
``g1_explain_tol``); every number carries ``g1_glyph_max_px`` so that a wrong digit fails
(the agreement score cannot tell "96" from "69" in one colour; a correct record measures
0 px on every number, one printed one lower 393-878 px). Two opt-ins added to
``gate_g1.glyph_mismatch`` for this family: ``g1_glyph_isolated`` leaves out pixels within
2 px of any other entity (the growing circle covers digits on frames 9-19; numbers 150 px
apart can touch: the first 200-clip run failed every clip on those frames, 98-440 px), and
``g1_glyph_nearest`` counts a source pixel as ink only if it is nearer the number's colour
than the background (a number within 60 RGB of the background made the whole window "ink":
12 of 200 clips failed with 2,800-7,200 px).

Source-defect register (plan 5.3, D6), all 10,000 clips: none. The maximum is unique and
``max_index`` points at it everywhere; positions never overlap (>= 150 px apart). The
runner-up is one less than the maximum in 1,334 clips (informational: the answer is still
unique). The design refuses 0 clips.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-200"
FRAMES, FPS = 48, 16.0
BACKGROUND = (251, 253, 250)
RED = (255, 0, 0)
FONT = "DejaVuSans-Bold.ttf"
FONT_PX = 120.0
TEXT_DY = 1.0  # measured extra downward offset of the text origin
RING_R, RING_W = 150.0, 3.0  # final outer radius and stroke (px)
RING_START, RING_FULL = 8, 27  # first frame with the circle; first frame at full size
EXPLAIN_TOL = 20.0
GLYPH_MAX_PX = 60


def ring_scale(f: int) -> float:
    """Outer radius on frame ``f`` as a share of ``RING_R`` (0 before frame 8)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


@lru_cache(maxsize=256)
def text_box(text: str) -> tuple[float, float, float, float]:
    """``textbbox((0, 0))`` of ``text`` in DejaVu Sans Bold 120 (host side only: PIL)."""
    from think_gen.blender_train.raster import text_font

    font = text_font(FONT_PX, FONT)
    x0, y0, x1, y1 = font.getbbox(text)
    return float(x0), float(y0), float(x1), float(y1)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-200 record."""
    p = clip.parameters
    nums = [int(v) for v in p["numbers"]]
    target = int(p["max_index"])
    ents = []
    for i, (n, (x, y), col) in enumerate(zip(nums, p["positions"], p["colors"])):
        bx0, by0, bx1, by1 = text_box(str(n))
        w, h = bx1 - bx0, by1 - by0
        ox, oy = x - w / 2, y - h / 2 + TEXT_DY  # text origin (PIL anchor "la")
        ents.append(
            Entity(
                f"number_{i}",
                "number",
                "task",
                Geom("text", {"text": str(n), "size": FONT_PX, "anchor": "la", "font": FONT}),
                tuple(int(v) for v in col),
                constant_track(FRAMES, x=ox, y=oy),
                attrs={
                    "value": n,
                    "center": [float(x), float(y)],
                    # Ink box in canvas px (the design sizes its printed number from this;
                    # Blender has no font metrics of DejaVu).
                    "ink_box": [
                        round(ox + bx0, 2),
                        round(oy + by0, 2),
                        round(ox + bx1, 2),
                        round(oy + by1, 2),
                    ],  # fmt: skip
                    "g1_glyph_max_px": GLYPH_MAX_PX,
                    # The circle crosses this and neighbouring numbers, and two numbers can
                    # touch; and 434 of 50,012 numbers are within 60 RGB of the background.
                    "g1_glyph_isolated": True,
                    "g1_glyph_nearest": True,
                },
            )
        )
    x, y = p["positions"][target]
    ring = Entity(
        "ring",
        "answer_ring",
        "task",
        Geom("ring", {"r": RING_R, "width": RING_W}),
        RED,
        [
            state(x, y, scale=ring_scale(f), visible=True)
            if f >= RING_START
            else state(x, y, scale=0.0, visible=False)
            for f in range(FRAMES)
        ],
        answer_dependent=True,
        attrs={"target": f"number_{target}"},
    )
    s = sorted(nums, reverse=True)
    flags = []
    if s[0] == s[1]:
        flags.append("tie")
    if nums[target] != s[0]:
        flags.append("target_not_max")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents + [ring],
        answer={"max_index": target, "numbers": nums, "margin": s[0] - s[1]},
        background=BACKGROUND,
        scene={"g1_explain_tol": EXPLAIN_TOL},
        events=[
            {"frame": RING_START - 1, "type": "before_circle"},
            {"frame": (RING_START + RING_FULL) // 2, "type": "circle_half"},
            {"frame": RING_FULL, "type": "circle_full"},
        ],
        flags=flags,
    )
