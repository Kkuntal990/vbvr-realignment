"""G-40 combined objects spinning: rotate each shape about its centre, then slide it right.

Parameters (all 10,000 clips): ``objects``, 2..4 per clip (9,897 / 101 / 2), each with
``shape`` (circle 7,618, hexagon 4,757, pentagon 3,915, triangle 3,629, square 186 of 20,105
objects), ``color`` (6-colour palette (120, 175, 235), (120, 200, 160), (180, 180, 180),
(200, 140, 220), (230, 170, 95), (235, 120, 120); the same colour twice in 1,738 clips),
``size`` 80..120 (circumradius, canvas px), ``start_angle`` / ``target_angle`` -90..90
(change -180..180), ``start_center`` / ``target_center`` (same y on every object, target x
637..903 always right of start x 125..386).

"Combined": the objects start touching. Two-object clips are stacked (same x, 4,883) or side
by side (same y = 512, 4,987; 27 diagonal); the start polygons touch (gap under 2 px in
7,717 of 10,105 pairs) and never overlap on frame 0.

Facts measured 2026-11-23 on staged clips (``first_frame``, every frame of 20 videos):

* 35 frames at 16 fps; background (251, 253, 250);
* polygons are filled to the parameter outline (circumradius ``size``; square half-side
  ``size``) with a 1 px darker edge (ignored). Vertex angles (degrees, y up, at angle 0):
  **triangle 30 / 90 / 150** -- three vertices 60 deg apart, i.e. an obtuse 30-30-120
  triangle whose rotation centre (the circumcentre) lies OUTSIDE it, r/2 beyond its long
  side (flag ``triangle_obtuse``); pentagon 90 + 72k; hexagon 0 + 60k (flat top); square
  45 + 90k. Measured on 20 clips: vertex angles within 2 deg, radii within 3 px;
* a circle is a two-tone disc so that its rotation shows: the half towards ``90 - a`` deg
  (y up) is the object colour, the other half is the colour x 1.2 (clipped; measured e.g.
  (120, 175, 235) -> (138, 208, 251)), split along a diameter, inside a 6 px dark grey
  (56, 58, 58) rim whose outer radius is ``size``;
* an angle ``a`` turns the shape **clockwise on screen** by ``a`` (as G-25): record angle =
  ``-a``;
* targets: the same outline at ``target_center`` / ``target_angle``, dashed grey
  (117, 119, 116), ~6 px wide, centred on polygon edges; the dashed circle spans radius
  size - 5 .. size. A dashed circle has no orientation, so the circle's ``target_angle``
  is not shown by its target (flag ``circle_rotation_unspecified``; the source still turns
  the split to ``target_angle``);
* timing, every object at once (circle split angle and centre tracked on every frame):
  hold to frame 3; angle linear from ``start_angle`` (frame 3) to ``target_angle``
  (frame 15); x linear from ``start_center`` (frame 15) to ``target_center`` (frame 33);
  hold to frame 34. Later objects are drawn over earlier ones, every object over every
  target.

G1 opts every filled shape into ``g1_skip_outline_sliver`` (G-3's opt-in): in side-by-side
clips one shape slides over the other, and on a frame where only a 20-30 px sliver of the
lower shape is left, all of it lies in its boundary band (anti-aliasing, the 1 px edge, the
circle's rim): agreement there read 0.0-0.26 and failed 6 of 200 clips (00000091, 00000299,
00000470, 00000484, 00000667, 00000867) though every other frame agreed >= 0.97. Not set on
the dashed targets or the rim (strokes narrower than the band would never be scored).

G1 (gate_g1, 200 staged clips, 20 controls): 198 / 200, no control wrongly passed. The two
failures (00001104, 00001566) are the same sliver effect on a dashed target: a shape
sliding over it leaves ~21 px of the outline uncovered, and in the source those pixels are
dash gaps (background) and the anti-aliased edge of the shape on top (the record draws the
outline solid; the dash phase is not in the parameters). Every other frame agrees.
Wrong-answer controls (``scripts/blender_train/g40_answer_control.py``, 40 clips): objects
ending half a symmetry period off their angle, swapped targets, or stopping a fifth short:
0 / 120 wrongly passed, 40 / 40 true records passed.

G1 opts into a stricter agreement tolerance (``scene["g1_agree_tol"] = AGREE_TOL``): at the
default 60 RGB a circle whose split points the wrong way still agrees (see
``scripts/blender_train/g40_answer_control.py``). Measured agreement on 8 clips at 25 RGB:
objects 0.97-1.00, dashed targets 0.64-0.72.

Source facts carried as flags (counts over all 10,000 clips): ``triangle_obtuse`` (clips with
a triangle), ``circle_rotation_unspecified``, ``objects_overlap`` (two shapes overlap by more
than 2 px on some frame: 3,410 clips; 1,234 pairs while turning -- touching shapes sweep
their corners into each other -- and 2,502 while sliding, where one side-by-side shape
passes the other), ``colour_repeated`` (1,738), ``shape_repeated`` (1,158).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "G-40"
FRAMES, FPS = 35, 16.0
ROT_START, ROT_END = 3, 15
MOVE_START, MOVE_END = 15, 33
BACKGROUND = (251, 253, 250)
TARGET = (117, 119, 116)
RIM = (56, 58, 58)
RIM_WIDTH = 6.0
TARGET_WIDTH = 5.0  # measured ~6; <= THIN_PX keeps G1's 1 px registration tolerance
LIGHT_GAIN = 1.2
OVERLAP_PX = 2.0
# G1 agreement tolerance (opt-in, stricter than COLOR_TOL 60): the circle's light half is
# 33-59 RGB from its dark half for five of the six palette colours, so at 60 a circle
# turned the wrong way still "agrees". Flat fills measure within ~8 RGB of the record.
AGREE_TOL = 25.0
# Vertex angles (degrees, y up) at angle 0, and circumradius / size.
POLY = {
    "triangle": ((30.0, 90.0, 150.0), 1.0),
    "pentagon": (tuple(90.0 + 72.0 * k for k in range(5)), 1.0),
    "hexagon": (tuple(60.0 * k for k in range(6)), 1.0),
    "square": (tuple(45.0 + 90.0 * k for k in range(4)), math.sqrt(2.0)),
}
HALF_STEPS = 24


def outline(shape: str, size: float) -> list[list[float]]:
    """Local vertices (canvas px, y down) of a polygon shape at angle 0."""
    angles, k = POLY[shape]
    r = k * size
    return [
        [round(r * math.cos(math.radians(t)), 3), round(-r * math.sin(math.radians(t)), 3)]
        for t in angles
    ]


def half_disc(r: float, upper: bool) -> list[list[float]]:
    """Local half disc (y down): the half towards +y-up (``upper``) or the other one."""
    t0 = 0.0 if upper else 180.0
    return [
        [
            round(r * math.cos(math.radians(t0 + 180.0 * i / HALF_STEPS)), 3),
            round(-r * math.sin(math.radians(t0 + 180.0 * i / HALF_STEPS)), 3),
        ]
        for i in range(HALF_STEPS + 1)
    ]


def light(color: list | tuple) -> tuple[int, int, int]:
    """The lighter half of a two-tone circle."""
    return tuple(min(255, round(v * LIGHT_GAIN)) for v in color)  # type: ignore[return-value]


def angle_at(o: dict, f: int) -> float:
    """Source angle (clockwise on screen, degrees) of object ``o`` on frame ``f``."""
    u = min(max((f - ROT_START) / (ROT_END - ROT_START), 0.0), 1.0)
    return o["start_angle"] + (o["target_angle"] - o["start_angle"]) * u


def x_at(o: dict, f: int) -> float:
    """Centre x of object ``o`` on frame ``f``."""
    u = min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)
    return o["start_center"][0] + (o["target_center"][0] - o["start_center"][0]) * u


def footprint(o: dict, f: int) -> list[tuple[float, float]]:
    """Canvas polygon (y down) of object ``o`` on frame ``f`` (a circle as a 36-gon)."""
    x, y, a = x_at(o, f), o["start_center"][1], angle_at(o, f)
    if o["shape"] == "circle":
        r = o["size"]
        return [
            (x + r * math.cos(math.radians(t)), y - r * math.sin(math.radians(t)))
            for t in range(0, 360, 10)
        ]
    angles, k = POLY[o["shape"]]
    r = k * o["size"]
    return [
        (x + r * math.cos(math.radians(t - a)), y - r * math.sin(math.radians(t - a)))
        for t in angles
    ]


def penetration(p: list, q: list) -> float:
    """Separating-axis overlap depth of two convex polygons (> 0 overlap, < 0 gap)."""
    best = math.inf
    for poly in (p, q):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            n = math.hypot(nx, ny)
            a = [(nx * x + ny * y) / n for x, y in p]
            b = [(nx * x + ny * y) / n for x, y in q]
            best = min(best, min(max(a), max(b)) - max(min(a), min(b)))
    return best


def overlaps(obs: list[dict]) -> dict[tuple[int, int], list[int]]:
    """Frames on which shapes i < j overlap by more than ``OVERLAP_PX``."""
    out = {}
    for i, a in enumerate(obs):
        for j in range(i + 1, len(obs)):
            b = obs[j]
            if abs(a["start_center"][1] - b["start_center"][1]) > a["size"] + b["size"] + 60:
                continue
            fs = [
                f
                for f in range(FRAMES)
                if penetration(footprint(a, f), footprint(b, f)) > OVERLAP_PX
            ]
            if fs:
                out[(i, j)] = fs
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-40 record."""
    obs = clip.parameters["objects"]
    ents: list[Entity] = []
    for i, o in enumerate(obs):
        cx, cy = o["target_center"]
        if o["shape"] == "circle":
            geom = Geom("ring", {"r": float(o["size"]), "width": TARGET_WIDTH})
        else:
            geom = Geom("outline", {"points": outline(o["shape"], o["size"]),
                                    "width": TARGET_WIDTH})  # fmt: skip
        ents.append(
            Entity(
                f"target_{i}",
                "dashed_target",
                "static",
                geom,
                TARGET,
                [state(cx, cy, angle=-float(o["target_angle"])) for _ in range(FRAMES)],
                attrs={"object": i, "shape": o["shape"]},
            )
        )
    for i, o in enumerate(obs):
        cy = o["start_center"][1]
        track = [state(x_at(o, f), cy, angle=round(-angle_at(o, f), 3)) for f in range(FRAMES)]
        color = tuple(int(v) for v in o["color"])
        attrs = {
            "shape": o["shape"],
            "size": o["size"],
            "start_angle": o["start_angle"],
            "target_angle": o["target_angle"],
            "start": list(o["start_center"]),
            "end": list(o["target_center"]),
            # Opt-in (G-3): while a later shape slides over this one, what is left visible
            # can be a sliver inside its own boundary band, where the source shows edge
            # pixels, not fill; G1 skips agreement on such frames only (see docstring).
            "g1_skip_outline_sliver": True,
        }
        if o["shape"] == "circle":
            inner = float(o["size"]) - RIM_WIDTH
            # The object-colour half (the half towards 90 - a deg) carries identity; the
            # lighter half and the rim are parts drawn over it (``part_of``).
            ents.append(
                Entity(f"object_{i}", "spinning_object", "task",
                       Geom("poly", {"points": half_disc(inner, upper=True)}), color, track,
                       answer_dependent=True, attrs=attrs)
            )  # fmt: skip
            ents.append(
                Entity(f"object_{i}_light", "object_light_half", "static",
                       Geom("poly", {"points": half_disc(inner, upper=False)}), light(color),
                       [dict(s) for s in track], attrs={"object": i, "part_of": f"object_{i}",
                                                        "g1_skip_outline_sliver": True})
            )  # fmt: skip
            ents.append(
                Entity(f"object_{i}_rim", "object_rim", "static",
                       Geom("ring", {"r": float(o["size"]), "width": RIM_WIDTH}), RIM,
                       [dict(s) for s in track], attrs={"object": i, "part_of": f"object_{i}"})
            )  # fmt: skip
        else:
            ents.append(
                Entity(f"object_{i}", "spinning_object", "task",
                       Geom("poly", {"points": outline(o["shape"], o["size"])}), color, track,
                       answer_dependent=True, attrs=attrs)
            )  # fmt: skip
    flags = []
    shapes = [o["shape"] for o in obs]
    if "triangle" in shapes:
        flags.append("triangle_obtuse")
    if any(o["shape"] == "circle" and o["start_angle"] != o["target_angle"] for o in obs):
        flags.append("circle_rotation_unspecified")
    pairs = overlaps(obs)
    if pairs:
        flags.append("objects_overlap")
    if len({tuple(o["color"]) for o in obs}) < len(obs):
        flags.append("colour_repeated")
    if len(set(shapes)) < len(shapes):
        flags.append("shape_repeated")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "end": [[o["target_center"][0], o["target_center"][1], o["target_angle"]]
                    for o in obs],
        },  # fmt: skip
        background=BACKGROUND,
        scene={
            "objects": len(obs),
            "g1_agree_tol": AGREE_TOL,
            "overlaps": {f"{i},{j}": [fs[0], fs[-1]] for (i, j), fs in pairs.items()},
        },
        events=[
            {"frame": ROT_START, "type": "rotate_start"},
            {"frame": ROT_END, "type": "rotate_end"},
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "arrive"},
        ],
        flags=flags,
    )
