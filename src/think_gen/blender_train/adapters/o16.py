"""O-16 colour addition: two discs move together at equal speed and merge at the midpoint.

Parameters (all 10,000 clips, profiled 2026-11-21): ``objects`` = two ``ball`` entries
(``initial_center``, ``color``) and a third with ``final_center`` (always the exact
midpoint) and the mixed ``color``. Radius is 120 on all 30,000 entries; channels of the two
source colours lie in 50-255; centres in 280-744; start distance 400-628 px.

The mixed colour is the generator's rule, not physics: the channel-wise sum, scaled down
so that its largest channel is 255 when it exceeds 255 (floor of ``sum * 255 / max``
reproduces 8,695 / 10,000 exactly, the rest are off by one count from float rounding).
It is COPIED from ``objects[2].color`` here, never recomputed.

Drawing and timing, measured on staged clips (1024^2, 16 fps, 80 frames on 200 of 200):
filled discs with a 2 px black outline (px 119-120 from the centre) drawn over the fills;
while they overlap, the lens-shaped intersection is drawn in the mixed colour (the rest of
each disc keeps its own colour); after the merge one disc of the mixed colour remains.
Both centres hold on frames 0-8, move linearly toward the midpoint (fraction
``(f - MOVE_START) / (MOVE_END - MOVE_START)``) and coincide from frame ``MOVE_END``.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-16"
FRAMES, FPS = 80, 16.0
MOVE_START, MOVE_END = 8, 71
RADIUS = 120.0
BACKGROUND = (251, 253, 250)
OUTLINE_R, OUTLINE_W = 120.5, 2  # ring drawn over px 119-120 from the centre
# The mixed colour fills the intersection of the two FILLS (radius r - OUTLINE_W = 118,
# inside the outlines): with the full radius a 2-4 px lens appeared on the first contact
# frame where the source shows only the two touching outlines (12 of 200, G1 run 1;
# 118.5 still left 7: the first mixed pixel needs d < 236).
LENS_POINTS = 48  # outline samples per arc of the intersection polygon


def progress(frame: int) -> float:
    """Fraction of the way to the midpoint at ``frame``."""
    return min(max((frame - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def lens(a: tuple[float, float], b: tuple[float, float], r: float) -> list[list[float]]:
    """Intersection of two radius-``r`` discs as a convex polygon, relative to ``a``.

    Empty when the discs do not overlap.
    """
    d = math.dist(a, b)
    if d >= 2 * r:
        return []
    ux, uy = (b[0] - a[0]) / d if d else 1.0, (b[1] - a[1]) / d if d else 0.0
    if d < 1e-6:
        return [
            [round(r * math.cos(t), 2), round(r * math.sin(t), 2)]
            for t in (2 * math.pi * i / (2 * LENS_POINTS) for i in range(2 * LENS_POINTS))
        ]
    half = math.acos(d / (2 * r))  # half-angle of each arc as seen from its own centre
    base = math.atan2(uy, ux)
    pts = []
    # Arc of disc A that lies inside B (facing B), then arc of disc B inside A (facing A).
    for i in range(LENS_POINTS + 1):
        t = base - half + 2 * half * i / LENS_POINTS
        pts.append((r * math.cos(t), r * math.sin(t)))
    for i in range(LENS_POINTS + 1):
        t = base + math.pi - half + 2 * half * i / LENS_POINTS
        pts.append((b[0] - a[0] + r * math.cos(t), b[1] - a[1] + r * math.sin(t)))
    return [[round(x, 2), round(y, 2)] for x, y in pts]


def overlap_frame(d0: float) -> int:
    """First frame on which the centres are at most one radius apart (lens ~ 39 % of a disc)."""
    for f in range(FRAMES):
        if d0 * (1 - progress(f)) <= RADIUS:
            return f
    return MOVE_END


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-16 record."""
    a_obj, b_obj, mix = clip.parameters["objects"]
    a0 = tuple(float(v) for v in a_obj["initial_center"])
    b0 = tuple(float(v) for v in b_obj["initial_center"])
    mid = tuple(float(v) for v in mix["final_center"])
    r = float(a_obj.get("radius", RADIUS))
    tracks: dict[str, list] = {"a": [], "b": [], "mix": []}
    contact = None
    for f in range(FRAMES):
        u = progress(f)
        pa = (a0[0] + (mid[0] - a0[0]) * u, a0[1] + (mid[1] - a0[1]) * u)
        pb = (b0[0] + (mid[0] - b0[0]) * u, b0[1] + (mid[1] - b0[1]) * u)
        merged = f >= MOVE_END
        tracks["a"].append(state(*pa, visible=not merged))
        tracks["b"].append(state(*pb, visible=not merged))
        pts = lens(pa, pb, r - OUTLINE_W)
        if pts and contact is None:
            contact = f
        tracks["mix"].append(state(*pa, visible=bool(pts), points=pts))
    disc = {"points": lens((0, 0), (0, 0), r)}
    ents = [
        Entity(
            "pool_a",
            "colour_disc",
            "task",
            Geom("circle", {"r": r}),
            tuple(a_obj["color"]),
            tracks["a"],
        ),
        Entity(
            "pool_b",
            "colour_disc",
            "task",
            Geom("circle", {"r": r}),
            tuple(b_obj["color"]),
            tracks["b"],
        ),
        Entity(
            "pool_mix",
            "colour_overlap",
            "task",
            Geom("poly", disc),
            tuple(mix["color"]),
            tracks["mix"],
            answer_dependent=True,
        ),
    ]
    # Black 2 px outlines (measured at radius 119-120) over the fills: on the first frames
    # of contact they cover the thin lens entirely, as in the source.
    for eid, track in (("outline_a", tracks["a"]), ("outline_b", tracks["b"])):
        keep = eid == "outline_a"  # after the merge both outlines coincide
        ents.append(
            Entity(
                eid,
                "disc_outline",
                "static",
                Geom("ring", {"r": OUTLINE_R, "width": OUTLINE_W}),
                (0, 0, 0),
                [dict(s, visible=True) if keep else dict(s) for s in track],
            )
        )
    d0 = math.dist(a0, b0)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"final_center": list(mid), "mixed_color": list(mix["color"])},
        background=BACKGROUND,
        scene={"radius": r, "start_distance": round(d0, 3), "contact_frame": contact},
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": overlap_frame(d0), "type": "overlap"},
            {"frame": MOVE_END, "type": "merged"},
        ],
        flags=["mixed_colour_copied_from_parameters"],
    )
