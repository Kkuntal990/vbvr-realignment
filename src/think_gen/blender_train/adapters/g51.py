"""G-51 predict the next colour: four shapes in a row, the fifth (the answer) is revealed.

Parameters (all 10,000 clips) come in two schemas:

* **named** (7,027 clips): ``sequence`` is four colour names from a 30-name vocabulary and
  ``answer`` a name; the source draws 160 px squares. The RGB of each name is not in the
  parameters; :data:`NAMED_RGB` was read from the fill centres of 705 named shapes on the
  200 staged clips (every name seen 14-34 times, per-channel spread 0 on all 30);
* **rgb** (2,973 clips): ``sequence`` is four ``{"color": [r, g, b], "shape": ...}`` and
  ``answer`` one more; one shape per clip (circle, square, triangle, pentagon, hexagon) and
  6,689 distinct colours. Fill equals the parameter colour within 4 RGB (295 shapes).

Layout and timing measured 2026-11-21 on the 200 staged clips: 64 frames at 16 fps (200/200);
background (251, 253, 250); slot ``k`` (0..4) centred at (112 + 200 k, 512); every shape
has a ~2 px black outline. Geometry from the fill bounding boxes: circle r 78; square side
156; triangle apex up, 156 x 156; pentagon regular, circumradius 78, one vertex pointing
down; hexagon regular, circumradius 78, pointy top; named squares side 160. The first four
shapes are on screen from frame 0; the answer appears abruptly on frame 32 (fill coverage of
slot 4 jumps 0.04 -> 1.00 between frames 31 and 32 on 196/196 measurable clips; the other
4 answers are lavender, within the colour tolerance of the background).

Until the reveal, slot 4 holds an empty outline of the clip's shape (frames 0..31, gone from
frame 32): grey (97, 99, 96) and 8 px wide for the rgb schema - inward of r 78 for the circle
and the square, inward of circumradius 82 for pentagon and hexagon, and for the triangle
(circumscribed half-size 80) an 8 px base with ~3 px sides; light grey (197, 199, 196) and
6 px inward of the 160 px square for the named schema (measured on 6 clips, one per shape).

Source facts that are not rendered or are defective (flags):

* ``ambiguous_cycle`` - the shown four colours also fit a longer cycle with a different
  next colour (every A B C A clip: cycle 3 gives the recorded B, cycle 4 gives A). The
  shortest consistent cycle predicts the recorded answer on 10,000/10,000 (1M audit);
* ``near_duplicate_colours`` - two distinct sequence colours less than 25 RGB apart;
* ``low_contrast_colour`` - a lavender (227, 228, 247) shape, 35 RGB from the background.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-51"
FRAMES, FPS = 64, 16.0
REVEAL = 32
SLOT_X0, SLOT_DX, SLOT_Y = 112, 200, 512
R = 78.0
NAMED_SIDE = 160.0
BACKGROUND = (251, 253, 250)
NEAR_SEP = 25.0
NAMED_RGB = {
    "amber": (242, 156, 8), "blue": (57, 129, 244), "bronze": (202, 126, 47),
    "coral": (253, 126, 78), "crimson": (217, 19, 56), "cyan": (4, 181, 210),
    "emerald": (12, 183, 126), "fuchsia": (214, 68, 236), "gold": (252, 213, 0),
    "green": (32, 196, 91), "indigo": (96, 101, 239), "lavender": (227, 228, 247),
    "lime": (129, 202, 18), "maroon": (182, 27, 25), "mint": (149, 250, 150),
    "navy": (29, 63, 172), "olive": (160, 227, 50), "orange": (247, 114, 20),
    "pink": (234, 70, 151), "plum": (220, 160, 219), "purple": (166, 85, 244),
    "red": (237, 67, 65), "rose": (241, 61, 90), "salmon": (247, 126, 110),
    "silver": (188, 190, 187), "sky": (11, 163, 230), "teal": (18, 182, 164),
    "turquoise": (61, 222, 205), "violet": (137, 91, 244), "yellow": (248, 203, 18),
}  # fmt: skip


def _regular(n: int, r: float, first_deg: float) -> list[list[float]]:
    """Regular polygon (canvas px, y down), first vertex at ``first_deg`` (0 = right, 90 = up)."""
    out = []
    for k in range(n):
        a = math.radians(first_deg + 360 * k / n)
        out.append([round(r * math.cos(a), 2), round(-r * math.sin(a), 2)])
    return out


SHAPES = {
    "square": [[-R, -R], [R, -R], [R, R], [-R, R]],
    "triangle": [[0.0, -R], [R, R], [-R, R]],
    "pentagon": _regular(5, R, -90),
    "hexagon": _regular(6, R, 90),
}


def geometry(shape: str) -> Geom:
    """Source geometry of one shape (``named`` = the 160 px square of the named schema)."""
    if shape == "circle":
        return Geom("circle", {"r": R})
    if shape == "named":
        h = NAMED_SIDE / 2
        return Geom("poly", {"points": [[-h, -h], [h, -h], [h, h], [-h, h]]})
    return Geom("poly", {"points": SHAPES[shape]})


PH_GREY, PH_LIGHT = (97, 99, 96), (197, 199, 196)


def _inset_regular(n: int, outer: float, width: float, first_deg: float) -> list[list[float]]:
    """Centre line of a ``width`` stroke drawn inward from a regular n-gon of ``outer``."""
    return _regular(n, outer - (width / 2) / math.cos(math.pi / n), first_deg)


def placeholder_parts(shape: str) -> list[tuple[Geom, tuple[int, int, int]]]:
    """The empty-slot outline(s) the source draws at slot 4 before the reveal."""
    if shape == "named":
        h = NAMED_SIDE / 2 - 3
        sq = [[-h, -h], [h, -h], [h, h], [-h, h]]
        return [(Geom("outline", {"points": sq, "width": 6.0}), PH_LIGHT)]
    if shape == "circle":
        return [(Geom("ring", {"r": R, "width": 8.0}), PH_GREY)]
    if shape == "square":
        h = R - 4
        sq = [[-h, -h], [h, -h], [h, h], [-h, h]]
        return [(Geom("outline", {"points": sq, "width": 8.0}), PH_GREY)]
    if shape == "triangle":
        tri = [[0.0, -78.5], [78.5, 78.5], [-78.5, 78.5]]
        return [
            (Geom("outline", {"points": tri, "width": 3.0}), PH_GREY),
            (Geom("rect", {"w": 160.0, "h": 8.0}), PH_GREY),
        ]
    n, first = {"pentagon": (5, -90), "hexagon": (6, 90)}[shape]
    return [
        (Geom("outline", {"points": _inset_regular(n, 82.0, 8.0, first), "width": 8.0}), PH_GREY)
    ]


def decode(p: dict) -> tuple[list[tuple[int, int, int]], tuple[int, int, int], str, list]:
    """(sequence colours, answer colour, shape, colour names or []) for either schema."""
    seq, ans = p["sequence"], p["answer"]
    if isinstance(seq[0], str):
        return [NAMED_RGB[c] for c in seq], NAMED_RGB[ans], "named", list(seq) + [ans]
    shapes = {o["shape"] for o in seq} | {ans["shape"]}
    if len(shapes) != 1:
        raise ValueError(f"mixed shapes {shapes}")
    cols = [tuple(int(v) for v in o["color"]) for o in seq]
    return cols, tuple(int(v) for v in ans["color"]), shapes.pop(), []


def cycle_answers(seq: list) -> dict[int, object]:
    """Next element predicted by every period consistent with ``seq``."""
    out = {}
    for per in range(1, len(seq) + 1):
        if all(seq[i] == seq[i - per] for i in range(per, len(seq))):
            out[per] = seq[len(seq) - per]
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-51 record."""
    p = clip.parameters
    cols, ans, shape, names = decode(p)
    keys = names[:4] if names else cols
    preds = cycle_answers(keys)
    shortest = min(preds)
    if (names[4] if names else ans) != preds[shortest]:
        raise ValueError(f"{clip.clip_id}: shortest cycle does not give the recorded answer")
    flags = []
    if len(set(preds.values())) > 1:
        flags.append("ambiguous_cycle")
    distinct = sorted(set(cols))
    seps = [
        float(np.linalg.norm(np.subtract(a, b)))
        for i, a in enumerate(distinct)
        for b in distinct[i + 1 :]
    ]
    if seps and min(seps) < NEAR_SEP:
        flags.append("near_duplicate_colours")
    if "lavender" in names:
        flags.append("low_contrast_colour")
    geom = geometry(shape)
    ents = []
    px = SLOT_X0 + SLOT_DX * 4
    for i, (g, col) in enumerate(placeholder_parts(shape)):
        dy = 76.0 if g.type == "rect" else 0.0  # the triangle's thick base
        ents.append(
            Entity(
                f"empty_slot_{i}",
                "empty_slot",
                "static",
                g,
                col,
                [state(px, SLOT_Y + dy, visible=f < REVEAL) for f in range(FRAMES)],
            )
        )
    for k, c in enumerate(cols + [ans]):
        x = SLOT_X0 + SLOT_DX * k
        answer = k == 4
        track = (
            [state(x, SLOT_Y, visible=f >= REVEAL) for f in range(FRAMES)]
            if answer
            else constant_track(FRAMES, x=x, y=SLOT_Y)
        )
        ents.append(
            Entity(
                "answer" if answer else f"seq_{k}",
                "colour_swatch",
                "task",
                geom,
                c,
                track,
                answer_dependent=answer,
                attrs={"slot": k, "shape": shape, "name": names[k] if names else None},
            )
        )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"color": list(ans), "name": names[4] if names else None, "period": shortest},
        background=BACKGROUND,
        scene={
            "shape": shape,
            "pattern_type": p["pattern_type"],
            "schema": "named" if names else "rgb",
            # A lavender shape is within the colour tolerance of the background, so its only
            # evidence is its 2 px black outline, which the default 3 x 3 opening erases: with
            # it, dropping a lavender shape passed G1 on 8/8 staged clips; with 2 x 2, 0/8
            # (scripts/blender_train/g51_answer_control.py), and correct clips still pass.
            "g1_open_px": 2,
        },
        events=[{"frame": REVEAL, "type": "reveal"}],
        flags=flags,
    )
