"""O-4 symbol substitution: the symbol inside the red border is replaced by a named symbol.

Parameters (all 10,000 clips): ``symbols`` (3-7 per clip, ~2,000 each; ``shape`` of six,
``color`` of eight with a fixed ``color_rgb`` per name), ``target_index`` (uniform over the
row) and ``new_symbol`` (``shape``, ``color``, ``color_rgb``). The new symbol always differs
from the target (shape 1,072 / colour 1,492 / both 7,436 clips); no (shape, colour) pair
repeats within a row, but a shape repeats in 7,915 rows.

Drawing, measured 2026-11-23 on the 20 locally staged clips (row profiles, contours):

* background (251, 253, 250); symbols at ``x = 512 + (i - (n - 1) / 2) * 160``, y 512;
* every symbol is 120 px across with a 2 px black outline drawn inward: square side 120,
  disc r 60, diamond and pointy-top hexagon radius 60, triangle (0, -60), (+-60, 60), five-
  point star with radii 60 / 24;
* the border is pure red, an 8 px stroke whose outer edge is the box ``cx - 76 .. cx + 75``
  (PIL ``rectangle(..., width=8)``).

Timing (fitted on 20 clips, G1 on 200): 46 frames at 16 fps. The target and the new symbol
cross-dissolve: with ``u = (f - 7) / 30`` clamped to [0, 1] the target is composited at
alpha ``1 - u`` and the new symbol over it at alpha ``u`` (measured pixel weights old
``(1 - u)^2``, new ``u``, background ``u (1 - u)``), frames 7-37. The border is drawn on
frames 0-21 and gone from frame 22 (the dissolve midpoint).

Source facts kept as flags: ``row_off_canvas`` - with 7 symbols the end slots are at x 32 and
992, so 28 px of each end symbol (and of the border when it marks one) lies outside the
1024 px canvas (2,046 clips); ``repeated_shape`` - the v8 prompt calls every symbol "a
distinct geometric shape", true of the (shape, colour) pairs but not of the shapes.
Over all 10,000 clips: ``row_off_canvas`` 2,046, ``repeated_shape`` 7,915; the new symbol
never repeats another symbol of its row (0).

G1 opt-ins: ``g1_glyph_max_px`` on the symbols' opaque frames (shape check), the G-3 outline
sliver skip (the new symbol covers the old one down to its outline at star or diamond tips)
and the stricter agreement tolerance ``AGREE_TOL`` (the "late" control passed on a same-colour
dissolve at COLOR_TOL). 198/200 on the PVC staging (2 star-to-diamond clips: the star's arms
beside the diamond are mostly outline), standard controls 0/80 wrongly passed,
``scripts/blender_train/o4_answer_control.py`` 0/100.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-4"
FRAMES, FPS = 46, 16.0
FADE_START, FADE_FRAMES = 7, 30
BORDER_LAST = 21
BACKGROUND = (251, 253, 250)
PITCH = 160.0
ROW_Y = 512.0
R = 60.0
STAR_INNER = 24.0
BORDER = (255, 0, 0)
BORDER_W = 8
# Stroke centre line of the 8 px PIL stroke that covers x cx-76..cx-69 / cx+68..cx+75 and
# y cy-76..cy-69 / cy+68..cy+75, as measured (PIL rounds a width-8 line asymmetrically).
BORDER_POINTS = [[-72.0, -72.5], [71.5, -72.5], [71.5, 72.0], [-72.0, 72.0]]
# G1 opt-in (gate_g1.glyph_mismatch): the symbol outline must match the source shape, which
# agreement alone does not test (a disc drawn where the source has a square agrees 0.79).
SHAPE_MAX_PX = 60
AGREE_TOL = 30.0


def slot_x(i: int, n: int) -> float:
    """Centre x of slot ``i`` in a row of ``n``."""
    return 512.0 + (i - (n - 1) / 2) * PITCH


def fade(f: int) -> float:
    """Dissolve weight of the new symbol on frame ``f``."""
    return min(max((f - FADE_START) / FADE_FRAMES, 0.0), 1.0)


def shape_geom(name: str) -> Geom:
    """Source geometry of a named shape (canvas px, centred, y down)."""
    if name == "circle":
        return Geom("circle", {"r": R})
    if name == "square":
        return Geom("rect", {"w": 2 * R, "h": 2 * R})
    if name in ("diamond", "hexagon"):
        k = 4 if name == "diamond" else 6
        pts = [
            [round(R * math.cos(math.radians(-90 + j * 360 / k)), 3),
             round(R * math.sin(math.radians(-90 + j * 360 / k)), 3)]
            for j in range(k)
        ]  # fmt: skip
        return Geom("poly", {"points": pts})
    if name == "triangle":
        return Geom("poly", {"points": [[0.0, -R], [R, R], [-R, R]]})
    if name == "star":
        pts = []
        for j in range(10):
            r = R if j % 2 == 0 else STAR_INNER
            a = math.radians(-90 + j * 36)
            pts.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
        return Geom("poly", {"points": pts})
    raise ValueError(f"unknown shape {name!r}")


def _symbol_attrs(s: dict, slot: int) -> dict:
    return {
        "shape": s["shape"],
        "color_name": s["color"],
        "slot": slot,
        "outlined": True,
        # G1 opt-in (G-3): where the new symbol covers the old one, the old one's visible
        # part can be a sliver of its own outline band (star or diamond tips beside a
        # hexagon), which the source draws in the black outline, not the fill.
        "g1_skip_outline_sliver": True,
        "g1_glyph_max_px": SHAPE_MAX_PX,
        "g1_glyph_opaque_only": True,
        "g1_glyph_tol_px": 2,
    }


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-4 record."""
    p = clip.parameters
    syms = p["symbols"]
    n, t = len(syms), int(p["target_index"])
    new = p["new_symbol"]
    ents: list[Entity] = []
    for i, s in enumerate(syms):
        x = slot_x(i, n)
        if i != t:
            track = constant_track(FRAMES, x=x, y=ROW_Y)
        else:
            track = []
            for f in range(FRAMES):
                u = fade(f)
                if u <= 0.0:
                    track.append(state(x, ROW_Y))
                elif u < 1.0:
                    track.append(state(x, ROW_Y, alpha=round(1.0 - u, 4)))
                else:
                    track.append(state(x, ROW_Y, visible=False))
        ents.append(
            Entity(
                f"sym_{i}",
                "symbol",
                "task",
                shape_geom(s["shape"]),
                tuple(s["color_rgb"]),
                track,
                answer_dependent=i == t,
                attrs=_symbol_attrs(s, i),
            )
        )
    x = slot_x(t, n)
    track = []
    for f in range(FRAMES):
        u = fade(f)
        if u <= 0.0:
            track.append(state(x, ROW_Y, visible=False))
        elif u < 1.0:
            track.append(state(x, ROW_Y, alpha=round(u, 4)))
        else:
            track.append(state(x, ROW_Y))
    ents.append(
        Entity(
            "new_symbol",
            "symbol",
            "task",
            shape_geom(new["shape"]),
            tuple(new["color_rgb"]),
            track,
            answer_dependent=True,
            attrs={**_symbol_attrs(new, t), "replaces": f"sym_{t}"},
        )
    )
    ents.append(
        Entity(
            "border",
            "target_border",
            "marker",
            Geom("outline", {"points": BORDER_POINTS, "width": BORDER_W}),
            BORDER,
            [state(x, ROW_Y, visible=f <= BORDER_LAST) for f in range(FRAMES)],
            attrs={"marks": f"sym_{t}"},
        )
    )  # fmt: skip
    flags = []
    if slot_x(0, n) - R < 0 or slot_x(n - 1, n) + R > 1024:
        flags.append("row_off_canvas")
    if len({s["shape"] for s in syms}) < n:
        flags.append("repeated_shape")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "target_index": t,
            "new_shape": new["shape"],
            "new_color": new["color"],
            "final_row": [
                (new if i == t else s)["color"] + " " + (new if i == t else s)["shape"]
                for i, s in enumerate(syms)
            ],
        },
        background=BACKGROUND,
        # G1 opt-in, stricter only (O-37 precedent): fills are flat and the dissolve model
        # matches the source within ~5 RGB, while a dissolve 9 frames late between two
        # symbols of one colour moved less than COLOR_TOL and passed the "late" control.
        scene={"n": n, "g1_agree_tol": AGREE_TOL},
        events=[
            {"frame": FADE_START, "type": "swap_start"},
            {"frame": FADE_START + FADE_FRAMES, "type": "swap_end"},
        ],
        flags=flags,
    )
