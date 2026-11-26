"""G-2 reorder objects: swap the positions of two objects in a horizontal row.

Parameters: ``num_objects`` (3-6), ``objects`` (``shape``, ``color`` RGB, ``pos`` centre,
``size``) listed left to right, and ``swap_indices`` ``[i, j]`` (0-based; the v8 prompt names
them as ordinals "the (i+1)th and (j+1)th objects from the left", in that order).

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source/G-2``):

* canvas 1024^2, 30 frames at 16 fps on every clip (200/200); background (251, 253, 250);
* the layout is fixed by the count (all 10,000 clips): y = 512; x = 296, 511, 726 (3
  objects, size 71); 253, 425, 597, 769 (4, size 68); 224, 367, 510, 653, 796 (5, size 57);
  204, 327, 450, 573, 696, 819 (6, size 49). Every object of a clip has the same size;
* footprints about ``pos`` with a 1 px dark edge (IoU against first-frame masks
  0.92-0.99): circle radius s; square half-side s; triangle apex up ``(0, -s), (+-s, s)``;
  hexagon flat-top, circumradius 0.88 s; "cylinder" is drawn as a rectangle 2 s x 1.58 s
  (a cylinder's side view, no caps);
* motion (tracked centroids of uniquely coloured swap partners, 8 clips): both partners
  hold frames 0-5, move in a straight horizontal line at constant speed
  ``p(f) = (f - 5) / 19`` and arrive on frame 24, then hold to frame 29. They pass through
  the objects between them and through each other;
* draw order is list order (later objects on top): the lower-index partner disappears
  under the middle objects and under its partner while they cross (clip 00000005: its
  visible area falls from 9,900 to 1,611 px at frame 15).

Over all 10,000 clips: shapes hexagon / square / triangle / cylinder / circle, six colours
(blue, orange, green, purple, yellow, red), 30 distinct v8 prompts (one per ordered swap
pair); partners 1 / 2 / 3 / 4 / 5 places apart in 4,770 / 3,071 / 1,411 / 586 / 162 clips.

Source defect (plan 5.3, D6) - flag ``swap_identical``: the two partners have the same
shape, colour and size, so the final frame equals the first: 320 of 10,000 clips. The clip
is consistent with its own prompt (the swap is carried out and visible while the partners
move), so D6 keeps it and the record follows the clip; nothing is refused.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-2"
FRAMES, FPS = 30, 16.0
MOVE_START, MOVE_FRAMES = 5, 19  # last still frame, frames of motion (arrives on frame 24)
BACKGROUND = (251, 253, 250)
HEX_R = 0.88  # hexagon circumradius / size
CYL_H = 0.79  # "cylinder" rectangle half-height / size
ORDINAL = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th"}


def shape_geom(shape: str, size: float) -> Geom:
    """Footprint of one object about its ``pos`` (canvas px, y down)."""
    s = float(size)
    if shape == "circle":
        return Geom("circle", {"r": s})
    if shape == "square":
        return Geom("rect", {"w": 2 * s, "h": 2 * s})
    if shape == "cylinder":
        return Geom("rect", {"w": 2 * s, "h": round(2 * CYL_H * s, 3)})
    if shape == "triangle":
        return Geom("poly", {"points": [[0.0, -s], [s, s], [-s, s]]})
    if shape == "hexagon":
        r = HEX_R * s
        pts = [
            [
                round(r * math.cos(math.radians(60 * k)), 3),
                round(r * math.sin(math.radians(60 * k)), 3),
            ]
            for k in range(6)
        ]
        return Geom("poly", {"points": pts})
    raise ValueError(f"unknown G-2 shape {shape!r}")


def progress(frame: int) -> float:
    """Fraction of the swap covered on ``frame``."""
    return min(max((frame - MOVE_START) / MOVE_FRAMES, 0.0), 1.0)


def same_object(a: dict, b: dict) -> bool:
    """Whether two objects are indistinguishable (shape, colour and size)."""
    return (
        a["shape"] == b["shape"] and list(a["color"]) == list(b["color"]) and a["size"] == b["size"]
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-2 record."""
    p = clip.parameters
    objs = p["objects"]
    if len(objs) != int(p["num_objects"]):
        raise ValueError(f"{clip.clip_id}: {len(objs)} objects, num_objects {p['num_objects']}")
    i, j = (int(v) for v in p["swap_indices"])
    if i == j:
        raise ValueError(f"{clip.clip_id}: swap of an object with itself")
    partner = {i: j, j: i}
    ents = []
    for k, o in enumerate(objs):
        x, y = (float(v) for v in o["pos"])
        if k in partner:
            tx = float(objs[partner[k]]["pos"][0])
            track = [state(x + (tx - x) * progress(f), y) for f in range(FRAMES)]
        else:
            track = constant_track(FRAMES, x=x, y=y)
        ents.append(
            Entity(
                f"obj_{k}",
                o["shape"],
                "task",
                shape_geom(o["shape"], o["size"]),
                tuple(int(v) for v in o["color"]),
                track,
                answer_dependent=k in partner,
                # Opt-in (G-3 precedent): when partners cross, an object can be all but
                # covered and its visible remainder is the dark-outlined tip of its footprint
                # (8 of 200 clips scored 0 agreement on that one frame); such a sliver is not
                # scored. Every other frame still scores it.
                attrs={
                    "shape": o["shape"],
                    "size": o["size"],
                    "slot": k,
                    "g1_skip_outline_sliver": True,
                },
            )
        )
    final = list(range(len(objs)))
    final[i], final[j] = j, i
    flags = ["swap_identical"] if same_object(objs[i], objs[j]) else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"swap": [i, j], "final_order": final},
        background=BACKGROUND,
        scene={
            "num_objects": len(objs),
            "slots_x": [float(o["pos"][0]) for o in objs],
            "row_y": float(objs[0]["pos"][1]),
            "size": float(objs[0]["size"]),
            "swap": [i, j],
            "ordinals": [ORDINAL[i + 1], ORDINAL[j + 1]],
        },
        events=[],
        flags=flags,
    )
