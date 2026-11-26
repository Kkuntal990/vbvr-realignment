"""O-3 symbol reordering: every symbol moves to the slot its position label names.

Parameters (all 10,000 clips): ``symbol_type`` (letters / numbers / shapes / colors / mixed,
~2,000 each), ``objects`` (3-8, uniform per type; ``symbol``, ``color``, ``initial_center``,
``target_center``), ``initial_sequence`` (the label printed under the symbol in slot ``i``,
which is also the slot it moves to) and ``target_sequence`` (always ``0..n-1``). No symbol
repeats within a clip. 3-5 symbols stand in one row at y 512, 6-8 in two rows at y 281 / 743
(top 3 / 4 / 4, bottom 3 / 3 / 4); slot centres are stored in the parameters.

Drawing, measured 2026-11-23 on the 20 locally staged clips (pixel profiles, contours, PIL
re-rendering by IoU):

* background (251, 253, 250);
* every symbol is 120 px across, drawn with a 2-3 px outline darker than its fill: letters
  are a disc r 60 in (100, 150, 250), numbers a square of side 120 in (250, 150, 100), both
  carrying the character in white DejaVu Sans 60 px; ``colors`` are squares of side 120 in
  the named colour; ``shapes`` and the mixed shapes are a disc r 60, a square of side 120, a
  diamond / pointy-top hexagon / pointy-top pentagon of radius 60, a triangle (0, -60),
  (+-60, 60), a five-point star with radii 60 / 24 and a heart (discs r 37 at (+-17, -12) and
  the triangle (+-54, -6), (0, 48); IoU 0.988), each in the shape's fixed colour;
* text placement as the generator's PIL call: ``la`` anchor at ``(cx - w/2, cy - h/2)`` with
  ``(w, h)`` from ``textbbox`` (glyph IoU 0.85); the label is DejaVu Sans 50 px in
  (0, 0, 200), centred the same way on ``(cx, cy + 89)`` (IoU 0.82);
* the label travels with its symbol.

Timing (fitted on 20 clips, G1 on 200): 40 frames at 16 fps; frames 0-10 hold; every symbol
moves on a straight line at constant speed from frame 10 to frame 39
(``u = (f - 10) / 29``), all at once.

Source facts kept as flags (counted over all 10,000 clips in the design docstring):
``last_slot_clamped`` - one-row slots are ``120 + i * 904 / (n - 1)`` clamped to 904, so
the last two slots are closer than the others; ``slots_overlap`` - with 5 in a row slots 3
and 4 are 106 px apart and the 120 px symbols overlap by 14 px at rest; ``paths_cross`` -
two symbols' footprints meet while moving (the source draws one over the other).
Over all 10,000 clips: ``last_slot_clamped`` 4,987, ``slots_overlap`` 1,705, ``paths_cross``
9,864; ``target_not_label_slot`` 0 (every target is the slot its label names).

G1 (``g1_record``): rest-frame twins of every text and character-free body are compared glyph
for glyph (``GLYPH_MAX_PX`` / ``BODY_MAX_PX``); bodies carry ``g1_skip_outline_sliver`` and
moving text is explain-only, because crossing symbols cover each other down to slivers of
the source's darker outline. 198/200 on the PVC staging, standard controls 0/80 wrongly
passed, ``scripts/blender_train/o3_answer_control.py`` 0/80.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import text_font
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-3"
FRAMES, FPS = 40, 16.0
MOVE_START, MOVE_END = 10, 39
BACKGROUND = (251, 253, 250)
R = 60.0
GLYPH_SIZE, LABEL_SIZE = 60, 50
LABEL_DY = 89.0
LABEL_COLOR = (0, 0, 200)
WHITE = (255, 255, 255)
STAR_INNER = 24.0
# G1 opt-in (gate_g1.glyph_mismatch) on the rest-frame twins (``g1_record``). Measured
# 2026-11-23: true glyphs and labels 0 px on the rest frames of 8 staged clips; a wrong
# label digit at least 36 px (2 for 7), a wrong white digit 50 px, a wrong letter 22 px
# (D / O) - except a record "I" over a source "J" or "T" (0 px: the comparison window is the
# record glyph's box, and the extra ink lies outside it).
GLYPH_MAX_PX = 12
# Character-free bodies (shapes, colour squares; 2 px tolerance for the inward outline): the
# true outline leaves at most 15 px at the star's acute tips (G1 on 200 staged clips, where
# 12 failed 18 clips); a wrong shape of the same colour leaves at least 65 px (disc drawn as
# hexagon, synthetic matrix of the eight shapes).
BODY_MAX_PX = 40
LETTERS = (100, 150, 250)
NUMBERS = (250, 150, 100)
SHAPE_NAMES = ("circle", "square", "diamond", "hexagon", "pentagon", "triangle", "star", "heart")


def _regular(n: int, r: float) -> list[list[float]]:
    return [
        [round(r * math.cos(math.radians(-90 + k * 360 / n)), 3),
         round(r * math.sin(math.radians(-90 + k * 360 / n)), 3)]
        for k in range(n)
    ]  # fmt: skip


@lru_cache(maxsize=1)
def heart_outline() -> list[list[float]]:
    """Outer contour of the source heart (two discs and a triangle), local px, y down."""
    import cv2

    k = 8  # supersampling
    c = np.zeros((160 * k, 160 * k), np.uint8)
    o = 80 * k
    for sx in (-1, 1):
        cv2.circle(c, (o + sx * 17 * k, o - 12 * k), 37 * k, 1, -1)
    tri = np.array([[o - 54 * k, o - 6 * k], [o + 54 * k, o - 6 * k], [o, o + 48 * k]], np.int32)
    cv2.fillPoly(c, [tri], 1)
    cs, _ = cv2.findContours(c, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = cv2.approxPolyDP(max(cs, key=cv2.contourArea), 0.6 * k, True)[:, 0, :]
    return [[round((x - o) / k, 2), round((y - o) / k, 2)] for x, y in pts]


def shape_geom(name: str) -> Geom:
    """Source geometry of a named shape (canvas px, centred, y down)."""
    if name == "circle":
        return Geom("circle", {"r": R})
    if name == "square":
        return Geom("rect", {"w": 2 * R, "h": 2 * R})
    if name == "diamond":
        return Geom("poly", {"points": _regular(4, R)})
    if name == "hexagon":
        return Geom("poly", {"points": _regular(6, R)})
    if name == "pentagon":
        return Geom("poly", {"points": _regular(5, R)})
    if name == "triangle":
        return Geom("poly", {"points": [[0.0, -R], [R, R], [-R, R]]})
    if name == "star":
        pts = []
        for k in range(10):
            r = R if k % 2 == 0 else STAR_INNER
            a = math.radians(-90 + k * 36)
            pts.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
        return Geom("poly", {"points": pts})
    if name == "heart":
        return Geom("poly", {"points": heart_outline()})
    raise ValueError(f"unknown shape {name!r}")


def symbol_kind(symbol_type: str, symbol: str) -> tuple[str, str | None]:
    """``(body shape, printed character or None)`` for one source symbol."""
    letter = symbol.isalpha() and len(symbol) == 1
    if symbol_type == "letters" or (symbol_type == "mixed" and letter):
        return "circle", symbol
    if symbol_type == "numbers" or (symbol_type == "mixed" and symbol.isdigit()):
        return "square", symbol
    if symbol_type == "colors":
        return "square", None
    if symbol in SHAPE_NAMES:
        return symbol, None
    raise ValueError(f"unknown symbol {symbol_type}/{symbol}")


@lru_cache(maxsize=64)
def text_box(text: str, size: int) -> tuple[float, float]:
    """``(w, h)`` of ``textbbox((0, 0), text)`` in DejaVu Sans ``size`` (the generator's)."""
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=text_font(size))
    return float(x1 - x0), float(y1 - y0)


def progress(f: int) -> float:
    """Share of the move done on frame ``f``."""
    return min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def slot_order(p: dict) -> list[tuple[float, float]]:
    """Slot centres in reading order (left to right, top row first)."""
    pts = {tuple(o["initial_center"]) for o in p["objects"]}
    return sorted(pts, key=lambda c: (c[1], c[0]))


def boxes_meet(a: tuple[float, float], b: tuple[float, float], half: float = R) -> bool:
    """Whether two 2R x 2R symbol boxes centred at ``a`` and ``b`` overlap."""
    return abs(a[0] - b[0]) < 2 * half and abs(a[1] - b[1]) < 2 * half


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-3 record."""
    p = clip.parameters
    st = p["symbol_type"]
    objs = p["objects"]
    labels = [int(v) for v in p["initial_sequence"]]
    slots = slot_order(p)
    ents: list[Entity] = []
    flags: list[str] = []
    paths = []
    for i, o in enumerate(objs):
        (x0, y0), (x1, y1) = o["initial_center"], o["target_center"]
        if tuple(slots[labels[i]]) != (x1, y1):
            flags.append("target_not_label_slot")
        path = []
        for f in range(FRAMES):
            u = progress(f)
            path.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
        paths.append(path)
        body, char = symbol_kind(st, o["symbol"])
        sid = f"sym_{i}"
        ents.append(
            Entity(
                sid,
                "symbol",
                "task",
                shape_geom(body),
                tuple(o["color"]),
                [state(x, y) for x, y in path],
                answer_dependent=True,
                attrs={"symbol": o["symbol"], "body": body, "char": char, "label": labels[i],
                       "slot": i, "target_slot": labels[i], "outlined": True},
            )
        )  # fmt: skip
        if char is not None:
            w, h = text_box(char, GLYPH_SIZE)
            ents.append(
                Entity(
                    f"glyph_{i}",
                    "glyph",
                    "task",
                    Geom("text", {"text": char, "size": GLYPH_SIZE, "anchor": "la"}),
                    WHITE,
                    [state(x - w / 2, y - h / 2) for x, y in path],
                    answer_dependent=True,
                    attrs={"part_of": sid},
                )
            )
        lab = str(labels[i])
        w, h = text_box(lab, LABEL_SIZE)
        ents.append(
            Entity(
                f"label_{i}",
                "position_label",
                "marker",
                Geom("text", {"text": lab, "size": LABEL_SIZE, "anchor": "la"}),
                LABEL_COLOR,
                [state(x - w / 2, y + LABEL_DY - h / 2) for x, y in path],
                answer_dependent=True,
                attrs={"part_of": sid},
            )
        )
    n = len(objs)
    if len({c[1] for c in slots}) == 1:
        flags.append("last_slot_clamped")
        xs = sorted(c[0] for c in slots)
        if any(b - a < 2 * R for a, b in zip(xs, xs[1:])):
            flags.append("slots_overlap")
    if any(
        boxes_meet(paths[a][f], paths[b][f])
        for a in range(n)
        for b in range(a + 1, n)
        for f in range(MOVE_START + 1, MOVE_END)
    ):
        flags.append("paths_cross")
    order = sorted(range(n), key=lambda i: labels[i])
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "final_order": [objs[i]["symbol"] for i in order],
            "target_slot": {f"sym_{i}": labels[i] for i in range(n)},
        },
        background=BACKGROUND,
        scene={
            "symbol_type": st,
            "rows": len({c[1] for c in slots}),
            "slots": [list(c) for c in slots],
        },
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "move_end"},
        ],
        flags=sorted(set(flags)),
    )


def g1_record(clip: SourceClip) -> TaskRecord:
    """The shipped record plus rest-frame text twins that G1 compares glyph for glyph.

    Agreement and the unexplained-blob check cannot tell one white letter or one label digit
    from another (all letters share the blue disc; a label is a few dozen px of one blue), nor
    a square from the disc inside it (agreement 0.79), so every glyph, label and character-free
    body (shapes, colour squares; outline tolerance 2 px for the inward dark outline) gets a
    twin with the opt-in ``g1_glyph_max_px``. The twins are
    drawn only on the rest frames (``f <= MOVE_START`` or ``f >= MOVE_END``): while symbols
    cross, the source draws one over another and the unoccluded glyph comparison measures
    the occlusion (up to 557 px on true glyphs), not the glyph. G1 only; the renderer never
    sees them.
    """
    from think_gen.blender_train.raster import entity_mask

    rec = build(clip)
    bodies = [e for e in rec.entities if e.kind == "symbol"]
    for e in rec.entities:
        if e.kind == "symbol":
            # A crossing symbol can be covered down to a sliver of its own outline band,
            # where the source shows the darker outline, not the fill (G-3 opt-in).
            e.attrs["g1_skip_outline_sliver"] = True
        elif e.kind in ("glyph", "position_label"):
            # Text is compared glyph for glyph by its rest-frame twin; while symbols cross,
            # a few px of white or navy text left uncovered cannot be scored by colour.
            e.attrs["g1_explain_only"] = True
    # A body that touches another at rest (5 in a row: slots 3 and 4 overlap by up to 14 px)
    # is partly covered in the source, so its twin is not drawn on those rest frames.
    touching: dict[str, set[int]] = {e.id: set() for e in bodies}
    for f in (0, rec.frames - 1):
        masks = {e.id: entity_mask(rec, e, f) for e in bodies}
        for a in bodies:
            if any((masks[a.id] & masks[b.id]).any() for b in bodies if b is not a):
                touching[a.id].add(f)
    twins = []
    for e in rec.entities:
        body = e.kind == "symbol" and not e.attrs.get("char")
        if e.kind not in ("glyph", "position_label") and not body:
            continue
        extra = {"part_of": e.id, "g1_glyph_tol_px": 2} if body else {}
        track = []
        for f, s in enumerate(e.track):
            rest = 0 if f <= MOVE_START else (rec.frames - 1 if f >= MOVE_END else None)
            on = rest is not None and not (body and rest in touching[e.id])
            track.append(dict(s, visible=on))
        twins.append(
            Entity(
                f"{e.id}_check",
                f"{e.kind}_check",
                e.role,
                Geom(e.geom.type, dict(e.geom.params)),
                e.color,
                track,
                answer_dependent=True,
                # Explain-only: the twin is scored glyph for glyph, not by agreement, and a
                # body twin may never be drawn (touching at both rest frames).
                attrs={**e.attrs, **extra,
                       "g1_glyph_max_px": BODY_MAX_PX if body else GLYPH_MAX_PX,
                       "g1_explain_only": True},
            )
        )
    rec.entities.extend(twins)
    return rec
