"""G-165 mark the tangent point: two circles slide together and a red mark rings the contact.

Parameters (all 10,000 clips, ``params.iter_family``): ``circles`` (two; ``radius`` 60-100 px,
uniform; ``color`` from a 24-colour palette, never the same twice in a clip;
``start_position`` / ``final_position``) and ``tangent_point``. One constant v8 prompt.
Geometry is the same in every clip: circle 0 rides the line ``y = 512 - r0`` from the left
(start x 60-153.6) and circle 1 the line ``y = 512 + r1`` from the right (start x 870.4-964);
both stop at x = 512, one directly above the other, touching at ``tangent_point`` =
(512, 512) (10,000 / 10,000; final gap minus radii 0.0 everywhere). No start overlaps the
canvas edge.

Facts measured 2026-11-23 on the 200 staged source clips (``outputs/blender-train-1m/source``,
scratch measurements on the cluster; re-checked by gate G1):

* every clip is 96 frames at 16 fps; background (251, 253, 250);
* each circle is a disc of its colour with a black outline ``OUTLINE_W`` px wide drawn inward
  from the radius;
* both circles hold still on frames 0-10, then move together with a quadratic ease-in-out,
  ``x = x0 + (512 - x0) ease((f - MOVE_START) / MOVE_FRAMES)``, reaching x = 512 on frame 51
  (median progress of 400 tracked circles within 0.0007 of the model on every frame);
* the mark: a red (255, 0, 0) ring centred on the tangent point whose outer radius grows
  linearly to 15.5 px on frame 85 (``MARK_R0 + MARK_GROW (f - 68)``, within 0.75 px of the
  modal measurement on every frame; the source repeats every third frame, which the record
  does not), stroke ~0.32 of the radius; from frame 86 to the end a red dot of radius
  ``DOT_R`` fills the centre. The ring is faint and 1-2 px wide on frames 69-71 (it reaches
  0.5 redness on frame 72 in 198 of 200 clips, on frame 69 in 2): the record shows it from
  ``MARK_START`` = 72. Its stroke is at most ``MARK_W`` px, so G1 scores it as a thin stroke
  (1 px registration tolerance; 4:2:0 chroma smears a 2-4 px red line).

Source-defect register (plan 5.3, D6), all 10,000 clips: none. The tangent point always
equals the contact of the two final discs; the design refuses 0 clips.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, rgb, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-165"
FRAMES, FPS = 96, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RED = (255, 0, 0)
OUTLINE_W = 3.0
MOVE_START, MOVE_FRAMES = 10, 41  # progress 0 on frame 10, 1 on frame 51
MARK_START, MARK_FULL, DOT_START = 72, 85, 86
MARK_ORIGIN = 68  # the radius model's zero frame
MARK_R0, MARK_GROW = 3.1, 0.73  # outer radius MARK_R0 + MARK_GROW (f - 68)
MARK_W_SHARE = 0.32
MARK_W = 5.0  # widest stroke (frame 85 on)
DOT_R = 5.0
ARC_STEP = 15.0  # degrees between mark polygon vertices (chord error < 0.14 px at r = 15.5)
CONTACT_X = 512.0


def ease(t: float) -> float:
    """Quadratic ease-in-out on [0, 1]."""
    t = min(1.0, max(0.0, t))
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2


def progress(f: int) -> float:
    """Share of the slide completed on frame ``f``."""
    return ease((f - MOVE_START) / MOVE_FRAMES)


def mark_outer(f: int) -> float:
    """Outer radius (canvas px) of the red ring on frame ``f`` (0 before it shows)."""
    if f < MARK_START:
        return 0.0
    return MARK_R0 + MARK_GROW * (min(f, MARK_FULL) - MARK_ORIGIN)


def annulus(r_out: float, width: float) -> list[list[float]]:
    """Local outline of a full ring (keyhole polygon that fills as the annulus)."""
    r_in = max(0.3, r_out - width)
    n = int(360 / ARC_STEP) + 1
    angs = [math.radians(360.0 * k / (n - 1)) for k in range(n)]
    outer = [[round(r_out * math.cos(a), 2), round(r_out * math.sin(a), 2)] for a in angs]
    inner = [[round(r_in * math.cos(a), 2), round(r_in * math.sin(a), 2)] for a in angs[::-1]]
    return outer + inner


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-165 record."""
    p = clip.parameters
    circles = p["circles"]
    tx, ty = (float(v) for v in p["tangent_point"])
    ents, outlines = [], []
    for i, c in enumerate(circles):
        r = float(c["radius"])
        (x0, y0), (x1, y1) = c["start_position"], c["final_position"]
        x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
        track = [state(x0 + (x1 - x0) * progress(f), y0 + (y1 - y0) * progress(f))
                 for f in range(FRAMES)]  # fmt: skip
        ents.append(
            Entity(
                f"circle_{i}",
                "disc",
                "task",
                Geom("circle", {"r": r}),
                rgb(c["color"]),
                track,
                attrs={
                    "radius": r,
                    "start": [x0, y0],
                    "final": [x1, y1],
                    "color_hex": c["color"],
                },  # fmt: skip
            )
        )
        outlines.append(
            Entity(
                f"outline_{i}",
                "outline",
                "static",
                Geom("ring", {"r": r, "width": OUTLINE_W}),
                INK,
                [dict(s) for s in track],
                attrs={"part_of": f"circle_{i}"},
            )
        )
    mark_track = []
    for f in range(FRAMES):
        ro = mark_outer(f)
        if ro <= 0:
            mark_track.append(state(tx, ty, visible=False))
        else:
            mark_track.append(
                state(
                    tx,
                    ty,
                    visible=True,
                    ro=round(ro, 3),
                    points=annulus(ro, max(1.0, MARK_W_SHARE * ro)),
                )  # fmt: skip
            )
    full = mark_outer(MARK_FULL)
    mark = Entity(
        "mark_ring",
        "answer_mark",
        "task",
        Geom("poly", {"points": annulus(full, MARK_W_SHARE * full), "width": MARK_W}),
        RED,
        mark_track,
        answer_dependent=True,
        attrs={"r_full": round(full, 2)},
    )
    dot = Entity(
        "mark_dot",
        "answer_mark",
        "task",
        Geom("circle", {"r": DOT_R}),
        RED,
        [state(tx, ty, visible=f >= DOT_START) for f in range(FRAMES)],
        answer_dependent=True,
    )
    # Register: the tangent point is the contact of the two final discs.
    (a, b) = circles
    ra, rb = float(a["radius"]), float(b["radius"])
    fa, fb = a["final_position"], b["final_position"]
    d = math.dist(fa, fb)
    flags = []
    if abs(d - ra - rb) > 0.5:
        flags.append("final_discs_not_touching")
    t = ra / (ra + rb)
    contact = (fa[0] + t * (fb[0] - fa[0]), fa[1] + t * (fb[1] - fa[1]))
    if math.dist(contact, (tx, ty)) > 0.5:
        flags.append("tangent_point_off_contact")
    if any(float(c["start_position"][1]) != float(c["final_position"][1]) for c in circles):
        flags.append("not_horizontal")
    if flags:
        raise ValueError(f"{clip.clip_id}: source defect {flags}")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        # Draw order: discs, their outlines, then the mark on top.
        entities=[ents[0], outlines[0], ents[1], outlines[1], mark, dot],
        answer={"tangent_point": [tx, ty], "contact_frame": MOVE_START + MOVE_FRAMES},
        background=BACKGROUND,
        scene={"contact_x": CONTACT_X},
        events=[
            {"frame": MOVE_START, "type": "before_slide"},
            {"frame": MOVE_START + MOVE_FRAMES // 2, "type": "mid_slide"},
            {"frame": MOVE_START + MOVE_FRAMES, "type": "contact"},
            {"frame": MARK_START - 1, "type": "before_mark"},
            {"frame": (MARK_START + MARK_FULL) // 2, "type": "mark_half"},
            {"frame": DOT_START, "type": "mark_done"},
        ],
        flags=flags,
    )
