"""O-17 colour subtraction: two discs move together at equal speed and merge at the midpoint.

The generator source is on disk (``outputs/theme-smoke/repos/O-17_color_subtraction_data-
generator/src/generator.py`` in the main checkout); its drawing and timing are ported here
and confirmed on the staged clips by gate G1.

Parameters (all 10,000 clips, profiled 2026-11-23): ``objects`` = two ``ball`` entries
(``initial_center``, ``color``) and a third with ``final_center`` (the exact midpoint on
10,000 / 10,000) and the "mixed" ``color``. Radius 120 on all 30,000 entries; source colour
channels 50-255; centres 150-874; start distance 300-964 px.

The mixed colour is the generator's rule, not physics: ``255 - floor(norm(c1 + c2))`` where
``norm`` scales the channel sum down so its largest channel is 255 (reproduces 10,000 /
10,000 exactly). It is COPIED from ``objects[2].color``, never recomputed. Source-defect
register (D6, counted over all 10,000): the "subtractive" result has a channel above BOTH
sources' channel on 2,757 clips (the plan's row), above the darker source's channel on
6,099, above the physical filter product on 7,626; a zeroed channel on 8,470. No clip is
refused: the clip is followed and the design states how it shows the copied colour.

Drawing and timing (generator ``_create_mixing_animation_frames``: 8 hold + 64 transition +
8 hold = 80 frames at 16 fps on 200 / 200 staged clips): filled discs with a 2 px black
outline; while the fills overlap the intersection is drawn in the mixed colour and both
outlines are drawn over it; after the merge one disc of the mixed colour. Centres hold on
frames 0-8, move linearly (``progress = (f - 8) / 63``) and coincide from frame 71. The
background decodes as (251, 253, 250) (white through the codec), as in O-16, whose
generator this is a copy of with a different mixing rule.
"""

from __future__ import annotations

import math

from think_gen.blender_train.adapters.o16 import lens
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-17"
FRAMES, FPS = 80, 16.0
MOVE_START, MOVE_END = 8, 71
RADIUS = 120.0
BACKGROUND = (251, 253, 250)
OUTLINE_R, OUTLINE_W = 120.5, 2
# The mixed colour fills the intersection of the FILLS inside the outlines (radius 118):
# measured in O-16 (same generator), where the full radius drew a lens on contact frames
# that show only the two touching outlines.
FILL_R = RADIUS - OUTLINE_W


def progress(frame: int) -> float:
    """Fraction of the way to the midpoint at ``frame``."""
    return min(max((frame - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def overlap_frame(d0: float) -> int:
    """First frame on which the centres are at most one radius apart (lens ~ 39 % of a disc)."""
    for f in range(FRAMES):
        if d0 * (1 - progress(f)) <= RADIUS:
            return f
    return MOVE_END


def defects(params: dict) -> list[str]:
    """Register flags for one clip (the mixed colour is never changed by them)."""
    a, b, mix = (o["color"] for o in params["objects"])
    out = []
    if any(m > max(x, y) for m, x, y in zip(mix, a, b)):
        out.append("mix_channel_above_both_sources")
    if any(m > min(x, y) for m, x, y in zip(mix, a, b)):
        out.append("mix_channel_above_darker_source")
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-17 record."""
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
        Entity("disc_a", "colour_disc", "task", Geom("circle", {"r": r}), tuple(a_obj["color"]),
               tracks["a"]),
        Entity("disc_b", "colour_disc", "task", Geom("circle", {"r": r}), tuple(b_obj["color"]),
               tracks["b"]),
        Entity("overlap", "colour_overlap", "task", Geom("poly", disc), tuple(mix["color"]),
               tracks["mix"], answer_dependent=True),
    ]  # fmt: skip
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
        flags=["mixed_colour_copied_from_parameters", *defects(clip.parameters)],
    )
