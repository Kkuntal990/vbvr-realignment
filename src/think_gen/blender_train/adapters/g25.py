"""G-25 separate object spinning: rotate each shape in place, then slide it right into its outline.

Parameters (all 10,000 clips): ``objects``, 2..5 per clip (5,076 / 3,090 / 1,377 / 457), each
with ``shape`` (circle, diamond, hexagon, square, triangle), ``color`` (33-colour palette,
always distinct within a clip), ``size`` 40..149, ``start_angle`` / ``end_angle`` -25..25
(always 0 for circles), ``start_center`` / ``end_center`` (same y on every object; end x
always right of start x, dx 200..650). Shapes repeat within a clip in 4,057 clips.

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source``):

* 48 frames at 16 fps (200/200); background (251, 253, 250);
* every shape is filled with its colour and outlined 4 px in grey (~118, 120, 116) drawn
  INSIDE the outline of the parameter geometry (record: an inset fill entity plus a
  ``*_rim`` entity): circle radius = ``size`` (fill radius
  measured size - 4.1, 22 circles); square half-side = ``size``; triangle (apex up at angle
  0) and hexagon (vertex at 30 deg, i.e. pointy top) circumradius = ``size``;
* **"diamond" is drawn as a square** with circumradius ``size`` (vertices at 45 deg + angle,
  24/24 measured; flag ``diamond_drawn_as_square``: 6,502 objects in 5,118 of 10,000 clips);
* an angle ``a`` rotates the shape **clockwise on screen** by ``a`` degrees (triangle apex at
  90 + 22 deg for a = -22): record angle (counter-clockwise, y up) = ``-a``;
* targets: the same outline at ``end_center`` and ``end_angle``, a dashed ~4 px stroke in
  dark grey (~88, 90, 87) CENTRED on the outline (circle: pixels at radius size - 2 ..
  size + 2, PIL ring drawn inward from size + 2); the circle's dashed outline reads as a
  solid ring (the r2 eval
  prompt-review flag "source_false" on 3 of 5 bench items);
* timing, every object at once (tracked on 6 clips, all frames): hold to frame 8; angle
  linear from ``start_angle`` (frame 8) to ``end_angle`` (frame 19); hold; x linear from
  ``start_center`` (frame 20) to ``end_center`` (frame 39); hold to frame 47. Later objects
  are drawn over earlier ones.

Source facts carried as flags (counts over all 10,000 clips): ``objects_overtake`` (two
objects in one row swap x order while sliding, so in the source one shape passes over the
other: 3,179 clips; the design lifts the later tool over, see ``designs/g25.py``),
``shape_repeated`` (two objects of one shape, 4,057; the r1 audit's interchangeable-outline
case is a subset), ``diamond_drawn_as_square`` (5,118).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "G-25"
FRAMES, FPS = 48, 16.0
ROT_START, ROT_END = 8, 19
MOVE_START, MOVE_END = 20, 39
BACKGROUND = (251, 253, 250)
TARGET = (88, 90, 87)
RIM = (118, 120, 116)
STROKE = 4.0
# (vertices, first-vertex angle in degrees, circumradius / size) at angle 0.
POLY = {
    "triangle": (3, 90.0, 1.0),
    "square": (4, 45.0, math.sqrt(2.0)),
    "diamond": (4, 45.0, 1.0),
    "hexagon": (6, 30.0, 1.0),
}


def outline(shape: str, size: float, inset: float = 0.0) -> list[list[float]]:
    """Local vertices (canvas px, y down) of a polygon shape at angle 0, its edges moved
    ``inset`` px inwards."""
    n, off, k = POLY[shape]
    r = k * size - inset / math.cos(math.pi / n)
    return [
        [
            round(r * math.cos(math.radians(off + 360.0 * i / n)), 3),
            round(-r * math.sin(math.radians(off + 360.0 * i / n)), 3),
        ]
        for i in range(n)
    ]


def angle_at(o: dict, f: int) -> float:
    """Source angle (clockwise on screen, degrees) of object ``o`` on frame ``f``."""
    u = min(max((f - ROT_START) / (ROT_END - ROT_START), 0.0), 1.0)
    return o["start_angle"] + (o["end_angle"] - o["start_angle"]) * u


def x_at(o: dict, f: int) -> float:
    """Centre x of object ``o`` on frame ``f``."""
    u = min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)
    return o["start_center"][0] + (o["end_center"][0] - o["start_center"][0]) * u


def overtakes(obs: list[dict]) -> list[list[int]]:
    """Pairs in one row (centres within the sum of their sizes) whose x order flips."""
    out = []
    for i, a in enumerate(obs):
        for j in range(i + 1, len(obs)):
            b = obs[j]
            if abs(a["start_center"][1] - b["start_center"][1]) > a["size"] + b["size"]:
                continue
            d0 = a["start_center"][0] - b["start_center"][0]
            d1 = a["end_center"][0] - b["end_center"][0]
            if d0 * d1 < 0:
                out.append([i, j])
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-25 record."""
    obs = clip.parameters["objects"]
    ents: list[Entity] = []
    # Targets first: the source draws them under the objects.
    for i, o in enumerate(obs):
        cx, cy = o["end_center"]
        if o["shape"] == "circle":
            geom = Geom("ring", {"r": o["size"] + STROKE / 2, "width": STROKE})
        else:
            geom = Geom("outline", {"points": outline(o["shape"], o["size"]), "width": STROKE})
        ents.append(
            Entity(
                f"target_{i}",
                "dashed_target",
                "static",
                geom,
                TARGET,
                [state(cx, cy, angle=-float(o["end_angle"])) for _ in range(FRAMES)],
                attrs={"object": i, "shape": o["shape"]},
            )
        )
    for i, o in enumerate(obs):
        cy = o["start_center"][1]
        # The fill inside the 4 px rim, and the rim as its own entity drawn right after it:
        # where one shape slides over another, the record then hides the lower shape's fill
        # under the upper shape's rim exactly as the source does (with a single full-size
        # entity, the lower shape's visible sliver is the upper rim's grey: 00000884).
        if o["shape"] == "circle":
            geom = Geom("circle", {"r": float(o["size"]) - STROKE})
            rim = Geom("ring", {"r": float(o["size"]), "width": STROKE})
        else:
            geom = Geom("poly", {"points": outline(o["shape"], o["size"], STROKE)})
            rim = Geom("outline", {"points": outline(o["shape"], o["size"], STROKE / 2),
                                   "width": STROKE})  # fmt: skip
        track = [state(x_at(o, f), cy, angle=round(-angle_at(o, f), 3)) for f in range(FRAMES)]
        ents.append(
            Entity(
                f"object_{i}",
                "spinning_object",
                "task",
                geom,
                tuple(int(v) for v in o["color"]),
                track,
                answer_dependent=True,
                attrs={
                    "shape": o["shape"],
                    "size": o["size"],
                    "start_angle": o["start_angle"],
                    "end_angle": o["end_angle"],
                    "start": list(o["start_center"]),
                    "end": list(o["end_center"]),
                },
            )
        )
        ents.append(
            Entity(f"object_{i}_rim", "object_rim", "static", rim, RIM,
                   [dict(s) for s in track], attrs={"object": i})
        )  # fmt: skip
    flags = []
    if any(o["shape"] == "diamond" for o in obs):
        flags.append("diamond_drawn_as_square")
    shapes = [o["shape"] for o in obs]
    if len(set(shapes)) < len(shapes):
        flags.append("shape_repeated")
    passes = overtakes(obs)
    if passes:
        flags.append("objects_overtake")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "end": [[o["end_center"][0], o["end_center"][1], o["end_angle"]] for o in obs],
        },
        background=BACKGROUND,
        scene={"objects": len(obs), "overtakes": passes},
        events=[
            {"frame": ROT_START, "type": "rotate_start"},
            {"frame": ROT_END, "type": "rotate_end"},
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "arrive"},
        ],
        flags=flags,
    )
