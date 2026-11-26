"""O-30 bookshelf insertion: move each coloured book into the gap whose neighbours match its height.

Parameters (all 10,000 clips, profiled 2026-11-22): 16 ``existing`` books (``position`` 0..20,
``center``, ``height`` 62.8..189.9, one random RGB per clip) and 2..5 ``new`` books (one
named colour per clip - orange / red / green / blue / pink / yellow / purple, jittered -
``initial_center`` x 622..1055, ``final_center``, ``insertion_position``). All books of a
clip share one ``width`` (24..34). One v8 prompt template (colour slot only).

Drawing, measured 2026-11-22 on the 200 staged clips (1024^2, 16 fps):

* background (251, 253, 250); a full-width shelf bar on rows 512..524 in a random brown
  per clip (not in the parameters; ``calibrate`` reads it from the first frame for G1);
* a book is a filled rectangle with a 2 px black outline (``outlined``: G1 accepts dark
  pixels inside a book's footprint, where a sliding book's outline crosses a waiting one),
  ``width`` px wide (outer edge ``cx -+ width / 2``) and **1.5 x ``height``** px tall
  standing on row 512 (least squares over 3,881 books: drawn = 1.4999 h - 0.43 px including
  the outline). The parameters' own
  ``center[1]`` is not the drawn row;
* existing books sit at ``cx = x0 + (width + 6) * position`` (exact on 10,000/10,000);
  new books wait at their ``initial_center`` x (some off the canvas, up to 1055) and end at
  ``final_center`` x = ``x0 + (width + 6) * insertion_position`` (exact on 10,000/10,000).

Timing (``scripts/blender_train/o30_measure.py``; per-N medians over the 200 staged clips,
every book of every clip; spread under 0.1 frame). The number of new books ``N`` fixes the
clip: books move one at a time in ascending insertion position (not always the parameter
order: 8 of the 200 staged clips list a later gap first); book
``k`` slides horizontally at constant speed from ``ms + SLOT k`` for ``MOVE`` frames, after
lifting 12 px over ``LIFT`` frames and before lowering 12 px over ``LIFT`` frames. Then the
whole row jumps right by ``64 + width / 2 - x0`` px on ``SHIFT`` (the generator re-lays the
final row with its first book at ``64 + width / 2``) and holds to the end.

========  ======  =====  ======  =================  ======  ======
N         ms_0    SLOT   MOVE    LIFT (start, end)  SHIFT   frames
========  ======  =====  ======  =================  ======  ======
2         17.39   35.0   13.21   ms-4.4 .. ms-0.4   71      79
3         14.00   22.0    9.01   ms-3.1 .. ms-0.1   71      79
4         11.20   16.0    6.60   ms-2.65 .. ms      69      77
5          8.80   13.0    5.40   ms-1.9 .. ms       69      77
========  ======  =====  ======  =================  ======  ======

Flags: ``existing_color_near_new`` when the existing books' colour is within 60 RGB of the
new books' colour (136 of 10,000 clips; 8 under 25): the prompt's colour word may then not
single out the waiting books.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # Blender's Python has no pyarrow (params); designs load this by path.
    from think_gen.blender_train.params import SourceClip

FAMILY = "O-30"
FPS = 16.0
BACKGROUND = (251, 253, 250)
SHELF = (54, 48, 25)
SHELF_TOP, SHELF_ROWS = 512, 13
HEIGHT_SCALE = 1.5
LIFT_PX = 12.0
GAP = 6  # px between neighbouring books
FINAL_LEFT = 64.0  # first book's outer left edge after the final re-layout
NEAR_COLOR = 60.0
# N -> (ms_0, slot, move, lift start before ms, lift end before ms, shift frame, frames)
TIMING = {
    2: (17.39, 35.0, 13.21, 4.4, 0.4, 71, 79),
    3: (14.00, 22.0, 9.01, 3.1, 0.1, 71, 79),
    4: (11.20, 16.0, 6.60, 2.65, 0.0, 69, 77),
    5: (8.80, 13.0, 5.40, 1.9, 0.0, 69, 77),
}


def _clamp(u: float) -> float:
    return min(max(u, 0.0), 1.0)


def phases(n_new: int, k: int) -> dict[str, float]:
    """Continuous frame times of book ``k``'s lift, slide and lowering."""
    ms0, slot, move, l0, l1, _, _ = TIMING[n_new]
    ms = ms0 + slot * k
    me = ms + move
    return {"lift0": ms - l0, "lift1": ms - l1, "ms": ms, "me": me, "low0": me + l1,
            "low1": me + l0}  # fmt: skip


def lift(ph: dict[str, float], f: float) -> float:
    """Height above the shelf (px) at frame ``f``."""
    up = _clamp((f - ph["lift0"]) / max(ph["lift1"] - ph["lift0"], 1e-6))
    down = _clamp((f - ph["low0"]) / max(ph["low1"] - ph["low0"], 1e-6))
    return LIFT_PX * (up - down)


def slide(ph: dict[str, float], f: float) -> float:
    """Fraction of the horizontal move done at frame ``f``."""
    return _clamp((f - ph["ms"]) / (ph["me"] - ph["ms"]))


def calibrate(rec: TaskRecord, first_frame: Any) -> TaskRecord:
    """G1 only: the shelf bar's colour is random per clip and not in the parameters."""
    import numpy as np

    band = np.asarray(first_frame)[SHELF_TOP + 1 : SHELF_TOP + SHELF_ROWS - 1]
    rec.entity("shelf").color = tuple(int(v) for v in np.median(band.reshape(-1, 3), axis=0))
    return rec


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-30 record."""
    p = clip.parameters
    ex = sorted((o for o in p["objects"] if o["type"] == "existing"), key=lambda o: o["position"])
    # Books move in ascending insertion position; the parameter list is not always in that
    # order (8 of the 200 staged clips list a later gap first).
    new = sorted(
        (o for o in p["objects"] if o["type"] == "new"), key=lambda o: o["insertion_position"]
    )
    n = len(new)
    if n not in TIMING:
        raise ValueError(f"{clip.clip_id}: {n} new books")
    _, _, _, _, _, shift_frame, frames = TIMING[n]
    w = float(ex[0]["width"])
    sp = w + GAP
    x0 = ex[0]["center"][0] - sp * ex[0]["position"]
    shift = FINAL_LEFT + w / 2 - x0
    ents: list[Entity] = [
        Entity(
            "shelf",
            "shelf",
            "static",
            Geom("rect", {"w": 1024.0, "h": float(SHELF_ROWS)}),
            SHELF,
            constant_track(frames, x=512.0, y=SHELF_TOP + SHELF_ROWS / 2),
        )
    ]

    def y_of(h: float, up: float = 0.0) -> float:
        return SHELF_TOP - HEIGHT_SCALE * h / 2 - up

    for o in ex:
        h = float(o["height"])
        cx = float(o["center"][0])
        track = [state(cx + (shift if f >= shift_frame else 0.0), y_of(h)) for f in range(frames)]
        ents.append(
            Entity(
                f"shelved_{o['position']:02d}",
                "book",
                "marker",
                Geom("rect", {"w": w, "h": HEIGHT_SCALE * h}),
                tuple(int(v) for v in o["color"]),
                track,
                attrs={"height": h, "position": o["position"], "outlined": True},
            )
        )
    events: list[dict] = []
    incoming: list[Entity] = []
    for k, o in enumerate(new):
        h = float(o["height"])
        xa, xb = float(o["initial_center"][0]), float(o["final_center"][0])
        ph = phases(n, k)
        track = []
        for f in range(frames):
            x = xa + (xb - xa) * slide(ph, f) + (shift if f >= shift_frame else 0.0)
            track.append(state(x, y_of(h, lift(ph, f)), lift=round(lift(ph, f), 3)))
        incoming.append(
            Entity(
                f"incoming_{k}",
                "book",
                "task",
                Geom("rect", {"w": w, "h": HEIGHT_SCALE * h}),
                tuple(int(v) for v in o["color"]),
                track,
                answer_dependent=True,
                attrs={
                    "height": h,
                    "insertion_position": o["insertion_position"],
                    "color_name": o.get("color_name"),
                    "order": k,
                    "outlined": True,
                },
            )
        )
        events.append({"frame": math.ceil(ph["ms"]), "type": "slide_start", "book": k})
        events.append({"frame": math.ceil(ph["low1"]), "type": "seated", "book": k})
    # Painter order: the sliding book is drawn over the books still waiting to its left
    # (later in parameter order) and never crosses a seated one, so later books go first.
    ents.extend(reversed(incoming))
    events.sort(key=lambda e: e["frame"])
    events.append({"frame": shift_frame, "type": "row_relayout"})
    flags = []
    if math.dist(ex[0]["color"], new[0]["color"]) < NEAR_COLOR:
        flags.append("existing_color_near_new")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "insertion_positions": [o["insertion_position"] for o in new],
            "final_x": [float(o["final_center"][0]) for o in new],
        },
        background=BACKGROUND,
        scene={
            "width": w,
            "x0": x0,
            "relayout_shift_px": round(shift, 3),
            "relayout_frame": shift_frame,
            "new_color_name": new[0].get("color_name"),
        },
        events=events,
        flags=flags,
    )
