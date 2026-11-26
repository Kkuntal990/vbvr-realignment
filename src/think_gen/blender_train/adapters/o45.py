"""O-45 sequence completion: a row of n elements, the last a "?", dissolves to the answer.

Parameters (all 10,000 clips): ``task_type`` (color_cycle 8,625; shape_cycle 752; mixed
140; arithmetic 186; fibonacci 153; geometric 90; direction_cycle 43; power 11),
``sequence_length`` n = 5-8 (5: 1,319, 6: 2,927, 7: 3,037, 8: 2,717; number types only
5-7), ``task_params`` (the rule) and ``objects`` (one per position; the last
``is_answer``). Colour values are RGB lists or one of five CSS names; shapes are ◇ ○ □ △
and "star"; mixed elements are a CSS colour name + shape; directions are eight compass
names plus one "center". The v8 prompt is one constant string.

Drawing, measured 2026-11-22 on the 200 staged clips (``scripts/blender_train/o45_measure.py``):

* background (251, 253, 250); every shape has a ~2 px black outline; text, arrows and "?"
  are black DejaVu Sans Bold / strokes.
* **The ``center`` parameter is not where the source draws.** Non-number elements sit on
  ``y = 511.5`` at ``x = 511.5 + (i - (n - 1) / 2) * PITCH[n]`` (pitch 153.75 / 153.2 /
  102.5 / 102.29 px for n = 5 / 6 / 7 / 8; one layout per n on all 164 colour clips).
* Element size is one scale per n: ``SCALE[n]`` = 1 except n = 6 (0.757: circles 87 px
  wide instead of 115, text 54 px instead of 72). At scale 1 (outer edges incl. outline):
  circle r 57.5; diamond half-diagonal 57.5; square half-side 49.5; "star" is drawn as a
  **regular pentagon** (point up, circumradius 52.5); triangle equilateral, point up,
  circumradius 67.5 about its centroid. Fills: CSS colours; shape_cycle light blue
  (173, 216, 230).
* Arrows: 7 px strokes, shaft from 59 px behind to 51 px ahead of the slot centre, two
  head strokes from the tip back 20 px and 10 px sideways. **The vertical component is
  flipped**: "top" is drawn pointing down, "top-left" down-left, "bottom-right" up-right.
* "?": DejaVu Sans Bold 72 px (x scale) on baseline 532 (n = 6: 54 px on 527) centred on
  the answer slot.
* Number types are text tokens (DejaVu Sans Bold, same sizes) laid out by width, not by
  slot: the advance-centre of token i+1 lies ``advance(token i+1) + GAP[n]`` right of token
  i's (GAP 76 / 75.5 / 50 for n = 5 / 6 / 7; the generator offsets by the next token's
  width), and the row's ink extent is centred on x = 512. The answer frame re-lays the row
  with the answer in place of "?", so every number moves (fit within 3 px on 18 frames).

Timing (fitted on 30 colour clips; G1 on 200): 25 frames at 16 fps; the whole picture
cross-dissolves from the question layout to the answer layout, weight ``(f - 5) / 14``
from frame 5 to frame 19 (measured medians within 0.01), then holds. The natural design
reveals the answer at the dissolve midpoint, frame 12.

Flags: ``star_drawn_as_pentagon``; ``direction_vertical_flipped``;
``ambiguous_cycle`` (the shown n - 1 elements also fit a different cycle length that
predicts a different answer); ``near_duplicate_colours`` (two distinct shown colours less
than 25 RGB apart); ``low_contrast_colour`` (a colour within 60 RGB of the background,
visible only by its outline). The single ``center`` direction clip (00005480) is refused:
its drawing was never observed.
"""

from __future__ import annotations

import math
from functools import lru_cache

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-45"
FRAMES, FPS = 25, 16.0
XF_START, XF_END = 5, 19
REVEAL = 12  # dissolve midpoint: the natural design's answer frame
BACKGROUND = (251, 253, 250)
MID_X, MID_Y = 511.5, 511.5
PITCH = {5: 153.75, 6: 153.2, 7: 102.5, 8: 102.29}
SCALE = {5: 1.0, 6: 0.757, 7: 1.0, 8: 1.0}
FONT = "DejaVuSans-Bold.ttf"
TEXT_SIZE = {5: 72, 6: 54, 7: 72, 8: 72}
BASELINE = {5: 532.0, 6: 527.0, 7: 532.0, 8: 532.0}
GAP = {5: 76.0, 6: 75.5, 7: 50.0}
NUM_MID_X = 512.0
INK = (0, 0, 0)
SHAPE_FILL = (173, 216, 230)
CSS = {
    "red": (255, 0, 0), "green": (0, 128, 0), "blue": (0, 0, 255),
    "orange": (255, 165, 0), "yellow": (255, 255, 0),
}  # fmt: skip
SHAPE_NAME = {"◇": "diamond", "○": "circle", "□": "square", "△": "triangle", "star": "pentagon"}
NUMBER_TYPES = ("arithmetic", "fibonacci", "geometric", "power")
# Arrow direction as drawn (image coordinates, y down): the vertical component is flipped.
ARROW = {
    "top": (0, 1), "bottom": (0, -1), "left": (-1, 0), "right": (1, 0),
    "top-left": (-1, 1), "top-right": (1, 1), "bottom-left": (-1, -1), "bottom-right": (1, -1),
}  # fmt: skip
ARROW_W, ARROW_TAIL, ARROW_TIP, HEAD_BACK, HEAD_SIDE = 7.0, 59.0, 51.0, 20.0, 10.0
NEAR_SEP, LOW_CONTRAST = 25.0, 60.0
GLYPH_MAX_PX = 45
SHAPE_GLYPH_MAX_PX = 86


def xfade(f: int) -> float:
    """Weight of the answer picture on frame ``f``."""
    return max(0.0, min(1.0, (f - XF_START) / (XF_END - XF_START)))


def slots(n: int) -> list[float]:
    """Slot centres (x) of the non-number layouts."""
    return [MID_X + (i - (n - 1) / 2) * PITCH[n] for i in range(n)]


def _regular(k: int, r: float, first_deg: float) -> list[list[float]]:
    out = []
    for j in range(k):
        a = math.radians(first_deg + 360 * j / k)
        out.append([round(r * math.cos(a), 2), round(-r * math.sin(a), 2)])
    return out


def shape_geom(shape: str, k: float) -> Geom:
    """Source geometry of one shape at scale ``k`` (outer edge incl. outline)."""
    if shape == "circle":
        return Geom("circle", {"r": 57.5 * k})
    if shape == "diamond":
        return Geom("poly", {"points": _regular(4, 57.5 * k, 90)})
    if shape == "square":
        h = 49.5 * k
        return Geom("poly", {"points": [[-h, -h], [h, -h], [h, h], [-h, h]]})
    if shape == "pentagon":
        return Geom("poly", {"points": _regular(5, 52.5 * k, 90)})
    if shape == "triangle":
        return Geom("poly", {"points": _regular(3, 67.5 * k, 90)})
    raise ValueError(shape)


def arrow_parts(direction: str, k: float) -> list[tuple[float, float, Geom, float]]:
    """(x offset, y offset, segment geometry, angle) of shaft and two head strokes."""
    ux, uy = ARROW[direction]
    norm = math.hypot(ux, uy)
    ux, uy = ux / norm, uy / norm
    w = ARROW_W * k

    def ang(dx: float, dy: float) -> float:
        return math.degrees(math.atan2(-dy, dx))  # segment angles are y-up

    tail = (-ARROW_TAIL * k * ux, -ARROW_TAIL * k * uy)
    tip = (ARROW_TIP * k * ux, ARROW_TIP * k * uy)
    parts = [(*tail, Geom("segment", {"length": (ARROW_TAIL + ARROW_TIP) * k, "width": w}),
              ang(ux, uy))]  # fmt: skip
    for side in (-1, 1):
        dx = -HEAD_BACK * ux + side * HEAD_SIDE * -uy
        dy = -HEAD_BACK * uy + side * HEAD_SIDE * ux
        parts.append(
            (*tip, Geom("segment", {"length": math.hypot(dx, dy) * k, "width": w}), ang(dx, dy))
        )
    return parts


@lru_cache(maxsize=4096)
def _ink(text: str, size: int) -> tuple[float, float, float]:
    """(ink left, ink right, advance) of ``text`` drawn with the ``ms`` anchor at x = 0."""
    import numpy as np
    from PIL import Image, ImageDraw

    from think_gen.blender_train.raster import text_font

    f = text_font(float(size), FONT)
    im = Image.new("L", (1200, 300), 0)
    ImageDraw.Draw(im).text((600, 200), text, font=f, fill=255, anchor="ms")
    xs = np.nonzero(np.asarray(im).max(0) > 128)[0]
    return float(xs.min() - 600), float(xs.max() - 600), float(f.getlength(text))


def number_layout(tokens: list[str], n: int) -> list[float]:
    """Advance-centre x of every token of one number row (see the module docstring)."""
    size = TEXT_SIZE[n]
    xs, c = [], 0.0
    for i, t in enumerate(tokens):
        if i:
            c += _ink(t, size)[2] + GAP[n]
        xs.append(c)
    lo = xs[0] + _ink(tokens[0], size)[0]
    hi = xs[-1] + _ink(tokens[-1], size)[1]
    shift = NUM_MID_X - (lo + hi) / 2
    return [round(x + shift, 2) for x in xs]


def colour_of(o: dict, ttype: str) -> tuple[int, int, int]:
    """Fill colour of one element."""
    if ttype == "shape_cycle":
        return SHAPE_FILL
    if ttype == "direction_cycle":
        return INK
    c = o["color"]
    return CSS[c] if isinstance(c, str) else tuple(int(v) for v in c)


def element_key(o: dict) -> str:
    """Hashable identity of one element's value (for the cycle check)."""
    v = o["value"]
    return str(v if not isinstance(v, list) else tuple(v))


def cycle_answers(seq: list[str]) -> dict[int, str]:
    """Next element predicted by every period consistent with ``seq``."""
    out = {}
    for per in range(1, len(seq) + 1):
        if all(seq[i] == seq[i - per] for i in range(per, len(seq))):
            out[per] = seq[len(seq) - per]
    return out


def number_answer(p: dict) -> list[int]:
    """The full number sequence under the stated rule."""
    tp, n, kind = p["task_params"], p["sequence_length"], p["task_type"]
    if kind == "arithmetic":
        return [tp["start"] + tp["step"] * i for i in range(n)]
    if kind == "geometric":
        return [tp["start"] * tp["ratio"] ** i for i in range(n)]
    if kind == "power":
        return [(tp["base"] + i) ** tp["power"] for i in range(n)]
    seq = [tp["first"], tp["second"]]
    while len(seq) < n:
        seq.append(seq[-1] + seq[-2])
    return seq


def _layered(eid: str, kind: str, geom: Geom, color, x: float, y: float, layer: str,  # noqa: ANN001
             answer: bool = False, angle: float | None = None, attrs: dict | None = None,
             role: str = "task", always: bool = False) -> Entity:  # fmt: skip
    """An entity of one picture of the dissolve.

    ``always``: the entity stays ``visible`` while its picture is weighted 0 (a number that
    only moves between the two pictures; the natural pan holds it throughout, so it must not
    be declared absent). The crossfade raster still weights it by ``xfade_t``.
    """
    track = []
    for f in range(FRAMES):
        t = xfade(f)
        a = t if layer == "after" else 1.0 - t
        extra = {"xfade_t": round(t, 4), "alpha": round(a, 4), "visible": always or a > 0.0}
        if angle is not None:
            extra["angle"] = round(angle, 3)
        track.append(state(x, y, **extra))
    at = {"xfade": layer, **(attrs or {})}
    return Entity(eid, kind, role, geom, color, track, answer_dependent=answer, attrs=at)


def _element(eid: str, o: dict, ttype: str, x: float, n: int, layer: str | None,
             answer: bool) -> list[Entity]:  # fmt: skip
    """Entities that draw one non-number element (an arrow is a shaft plus two strokes)."""
    k = SCALE[n]
    color = colour_of(o, ttype)
    if ttype == "direction_cycle":
        out = []
        for j, (dx, dy, g, ang) in enumerate(arrow_parts(o["value"], k)):
            pid = eid if j == 0 else f"{eid}_head{j}"
            attrs = {"direction": o["value"]} if j == 0 else {"part_of": eid}
            if layer is None:
                track = constant_track(FRAMES, x=x + dx, y=MID_Y + dy, angle=round(ang, 3))
                out.append(Entity(pid, "arrow_stroke", "task", g, color, track,
                                  answer_dependent=answer, attrs=attrs))  # fmt: skip
            else:
                out.append(_layered(pid, "arrow_stroke", g, color, x + dx, MID_Y + dy, layer,
                                    answer, ang, attrs))  # fmt: skip
        return out
    shape = "circle" if ttype == "color_cycle" else SHAPE_NAME[o["shape"]]
    g = shape_geom(shape, k)
    attrs = {"shape": shape, "outlined": True}
    if layer is None:
        return [Entity(eid, f"{shape}_element", "task", g, color,
                       constant_track(FRAMES, x=x, y=MID_Y), attrs=attrs)]  # fmt: skip
    return [_layered(eid, f"{shape}_element", g, color, x, MID_Y, layer, answer, attrs=attrs)]


def _text(eid: str, text: str, n: int, x: float, layer: str, answer: bool = False,
          always: bool = False) -> Entity:  # fmt: skip
    g = Geom("text", {"text": text, "size": float(TEXT_SIZE[n]), "anchor": "ms", "font": FONT})
    return _layered(eid, "printed_text", g, INK, x, BASELINE[n], layer, answer,
                    attrs={"text": text}, always=always)  # fmt: skip


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-45 record."""
    p = clip.parameters
    ttype, n, objs = p["task_type"], p["sequence_length"], p["objects"]
    if len(objs) != n or p["answer_index"] != n - 1 or not objs[-1]["is_answer"]:
        raise ValueError(f"{clip.clip_id}: answer is not the last of {n} elements")
    flags: list[str] = []
    ents: list[Entity] = []
    if ttype in NUMBER_TYPES:
        vals = [int(o["value"]) for o in objs]
        if vals != number_answer(p):
            raise ValueError(f"{clip.clip_id}: numbers do not follow the stated rule")
        before = [str(v) for v in vals[:-1]] + ["?"]
        after = [str(v) for v in vals]
        for i, (t, x) in enumerate(zip(before, number_layout(before, n))):
            ents.append(_text("question" if i == n - 1 else f"num_{i}_before", t, n, x, "before"))
        for i, (t, x) in enumerate(zip(after, number_layout(after, n))):
            last = i == n - 1
            ents.append(_text("answer" if last else f"num_{i}", t, n, x, "after", last, not last))
        # G1 cannot tell one number from its neighbour by colour and blobs (answer + 1 passed
        # on 4 of 10 staged number clips): the answer's glyphs are compared on the frames
        # where it is opaque (true answer <= 27 px, answer + 1 >= 68 px on those 10 clips).
        ents[-1].attrs.update(g1_glyph_max_px=GLYPH_MAX_PX, g1_glyph_opaque_only=True)
        kind = "arithmetic"
    else:
        if ttype == "direction_cycle" and any(o["value"] == "center" for o in objs):
            raise ValueError(f"{clip.clip_id}: 'center' direction drawing not measured")
        cyc = p["task_params"]["cycle"]
        keys = [element_key(o) for o in objs]
        if keys[-1] != str(cyc[(n - 1) % len(cyc)] if not isinstance(cyc[0], list)
                           else tuple(cyc[(n - 1) % len(cyc)])):  # fmt: skip
            raise ValueError(f"{clip.clip_id}: answer is not the cycle's next element")
        preds = cycle_answers(keys[:-1])
        if len(set(preds.values())) > 1:
            flags.append("ambiguous_cycle")
        xs = slots(n)
        for i, o in enumerate(objs[:-1]):
            ents += _element(f"seq_{i}", o, ttype, xs[i], n, None, False)
        ents.append(_text("question", "?", n, xs[-1], "before"))
        ents += _element("answer", objs[-1], ttype, xs[-1], n, "after", True)
        if ttype in ("shape_cycle", "mixed"):
            # A wrong answer shape of the same colour passed G1 on 6 of 24 staged shape clips
            # (corners within the 6 px explain radius). The answer's outline is compared with
            # the source fill on its opaque frames, leaving out same-colour neighbours and
            # allowing the 3-4 px inner outline (true answer <= 74 px, wrong shape >= 98 px
            # on those 24 clips; ``scripts/blender_train/o45_answer_control.py``).
            ents[-1].attrs.update(
                g1_glyph_max_px=SHAPE_GLYPH_MAX_PX,
                g1_glyph_exclusive=True,
                g1_glyph_tol_px=4,
                g1_glyph_opaque_only=True,
            )
        if ttype in ("shape_cycle", "mixed") and any(o.get("shape") == "star" for o in objs):
            flags.append("star_drawn_as_pentagon")
        if ttype == "direction_cycle":
            flags.append("direction_vertical_flipped")
            kind = "direction"
        else:
            kind = "color" if ttype == "color_cycle" else "shape"
        if ttype == "color_cycle":
            cols = sorted({colour_of(o, ttype) for o in objs})
            seps = [math.dist(a, b) for i, a in enumerate(cols) for b in cols[i + 1 :]]
            if seps and min(seps) < NEAR_SEP:
                flags.append("near_duplicate_colours")
            if any(math.dist(c, BACKGROUND) < LOW_CONTRAST for c in cols):
                flags.append("low_contrast_colour")
    ans = objs[-1]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"value": ans["value"], "index": n - 1, "task_type": ttype},
        background=BACKGROUND,
        scene={
            "task_type": ttype,
            "kind": kind,
            "n": n,
            "slots": [round(x, 2) for x in slots(n)],
            "values": [o["value"] for o in objs],
            "colors": [list(colour_of(o, ttype)) for o in objs] if kind != "arithmetic" else [],
            "shapes": [
                SHAPE_NAME.get(o.get("shape"), "circle")
                if ttype in ("shape_cycle", "mixed")
                else None
                for o in objs
            ],  # fmt: skip
            "reveal": REVEAL,
            # Lavender / snow fills are within the colour tolerance of the background: their
            # only evidence is the 2 px outline, which a 3 x 3 opening erases (G-51 lesson).
            "g1_open_px": 2,
        },
        events=[
            {"frame": XF_START, "type": "dissolve_start"},
            {"frame": REVEAL, "type": "reveal"},
            {"frame": XF_END, "type": "dissolve_end"},
        ],
        flags=flags,
    )
