"""O-75 communicating vessels: liquid levels in 2-5 joined tubes settle to their mean.

Facts measured 2026-11-22 on the 200 staged clips (1024^2 source, 16 fps):

* **Layout.** Tubes stand on a pitch of 234 px. For 2-4 tubes the axes are centred on
  x = 502.5 (``502.5 + 234 * (i - (n - 1) / 2)``); for 5 tubes the axes are
  ``-56.5 + 234 * i``, so **tube 0 lies wholly off the canvas** (its walls end at x = -9)
  and only its channel liquid shows. Same layout in 200/200 clips (67 five-tube clips).
  Flag ``tube0_off_canvas`` (all five-tube clips: 2,552 of 10,000).
* **Drawing.** Walls are black, 4 px: left wall ``[c - 49.5, c - 46.5]``, right wall
  ``[c + 45.5, c + 48.5]``, rims at y = 229. Inner walls stop on the channel roof
  (y 876-879); the two outer walls run down to the channel floor (y 970-973). A grey
  (124, 126, 123) ground line runs across the canvas at y 973-976. Liquid fills each bore
  from its level down into the channel, and the channel completely, in one flat colour
  per ``liquid_color`` (measured: blue (74, 73, 255), maroon (160, 74, 71), orange
  (253, 189, 72), yellow (254, 227, 72)).
* **Level.** 1 level unit (``initial_level``, tenths of a cm) = 1 px: the surface of a
  tube at level ``h`` is the row ``880 - h`` (10 px per cm).
* **Scale.** Left of each tube: 1 px ticks every 2.5 cm (rows ``879 - 25 j``, j = 1..25,
  x from wall - 6 to wall - 1) and labels every 5 cm in DejaVu Sans, left-anchored, vertical
  middle on row ``881 - 10 k``: tube 0 prints ``"k cm"`` at 15.75 px from wall - 56, the
  others ``"k"`` at 15.5 px from wall - 36 (wall = left wall's left edge, ``c - 49.5``).
* **Text panel.** Five lines of DejaVu Sans 21 px from (20, 20), 25 px apart:
  ``System: N-Tube Vessels``, ``Liquid: Colour (type)``, ``Levels: [..] cm``
  (``initial_level_cm``), ``Viscosity (k): k``, ``Gravity: 9.8 m/s² (Earth)``. The
  panel keeps the initial levels on every frame.
* **Timing.** Levels hold for 5 frames, then follow ``h = eq + (h0 - eq) exp(-k t)``
  with ``t = (f - 5) / 16`` s, ``eq`` = ``equilibrium_level`` (the mean), ``k`` =
  ``decay_constant``: no oscillation. Frames ``= 5 + max(48, int(16 * total_time))``
  (``total_time`` is where the largest deviation falls under 0.5 px, capped at 8 s).
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-75"
FPS = 16.0
HOLD = 5
MIN_SIM = 48
PITCH = 234.0
FLOOR_Y = 880.0  # row of level 0
RIM_Y = 229.0
ROOF_Y = 877.5  # channel roof wall centre (876-879)
CHANNEL_FLOOR_Y = 971.5  # channel floor wall centre (970-973)
GROUND_Y = 974.5  # ground line centre (973-976)
WALL = 4.0
BACKGROUND = (250, 253, 249)
BLACK = (0, 0, 0)
GROUND = (124, 126, 123)
LIQUID = {
    "blue": (74, 73, 255),
    "maroon": (160, 74, 71),
    "orange": (253, 189, 72),
    "yellow": (254, 227, 72),
}
PANEL_FONT, PANEL_XY, PANEL_STEP = 21.0, (20.0, 20.0), 25.0
LABEL_FONT_FIRST, LABEL_FONT = 15.75, 15.5
LABEL_X_FIRST, LABEL_X = 56.0, 36.0  # left edge of the numerals, px left of the wall
GLYPH_MAX_PX = 12
SURFACE_BAND = 24.0  # px of liquid below the surface scored as its own entity


def centres(n: int) -> list[float]:
    """Canvas x of every tube axis (tube 0 of a five-tube system is off the canvas)."""
    if n == 5:
        return [-56.5 + PITCH * i for i in range(n)]
    return [502.5 + PITCH * (i - (n - 1) / 2) for i in range(n)]


def frames_of(total_time: float) -> int:
    """Source frame count: a 5-frame hold, then at least 3 s of settling."""
    return HOLD + max(MIN_SIM, int(FPS * total_time))


def level(h0: float, eq: float, k: float, f: int) -> float:
    """Level (px above the tube floor) on frame ``f``."""
    t = max(0, f - HOLD) / FPS
    return eq + (h0 - eq) * math.exp(-k * t)


def k_text(k: float) -> str:
    """The damping constant as the generator prints it (``0.86``, ``1.4``)."""
    return f"{k:g}" if k != int(k) else f"{k:.1f}"


def panel_lines(p: dict) -> list[str]:
    """The source's text panel."""
    lv = ", ".join(str(int(t["initial_level_cm"])) for t in p["tubes"])
    return [
        f"System: {p['num_tubes']}-Tube Vessels",
        f"Liquid: {p['liquid_color'].capitalize()} ({p['liquid_type']})",
        f"Levels: [{lv}] cm",
        f"Viscosity (k): {k_text(float(p['decay_constant']))}",
        f"Gravity: {p['gravity']:g} m/s² ({p['gravity_body']})",
    ]


def _seg(eid: str, x0: float, y0: float, x1: float, y1: float, w: float, color, frames: int,
         role: str = "static", **attrs) -> Entity:  # fmt: skip
    """A straight stroke from (x0, y0) to (x1, y1)."""
    length = math.hypot(x1 - x0, y1 - y0)
    ang = math.degrees(math.atan2(-(y1 - y0), x1 - x0))
    return Entity(
        eid,
        attrs.pop("kind", "wall"),
        role,
        Geom("segment", {"length": length, "width": w}),
        color,
        constant_track(frames, x=x0, y=y0, angle=ang),
        attrs=attrs,
    )


def _text(eid: str, body: str, x: float, y: float, size: float, anchor: str, frames: int,
          **attrs) -> Entity:  # fmt: skip
    return Entity(
        eid,
        attrs.pop("kind", "label"),
        "static",
        Geom("text", {"text": body, "size": size, "anchor": anchor}),
        BLACK,
        constant_track(frames, x=x, y=y),
        attrs=attrs,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-75 record."""
    p = clip.parameters
    n = int(p["num_tubes"])
    k = float(p["decay_constant"])
    eq = float(p["equilibrium_level"])
    h0 = [float(t["initial_level"]) for t in p["tubes"]]
    frames = frames_of(float(p["total_time"]))
    color = LIQUID[p["liquid_color"]]
    cs = centres(n)
    left = [c - 48.0 for c in cs]  # wall centres
    right = [c + 47.0 for c in cs]
    ents: list[Entity] = [
        _seg("ground", 0, GROUND_Y, 1024, GROUND_Y, WALL, GROUND, frames, kind="ground_line"),
        Entity(
            "channel_liquid",
            "liquid",
            "static",
            Geom("rect", {"w": right[-1] - left[0], "h": CHANNEL_FLOOR_Y - ROOF_Y}),
            color,
            constant_track(frames, x=(left[0] + right[-1]) / 2, y=(ROOF_Y + CHANNEL_FLOOR_Y) / 2),
        ),
    ]
    # Tube columns: task entities, the most-displaced visible tube first (the G1 drop and
    # recolor controls act on the first task entity, which must be on the canvas). Each
    # column is two entities: the SURFACE band (top SURFACE_BAND px, ``liquid_<i>``) and the
    # body below it (``liquid_<i>_body``, ``part_of`` the band). A single column entity let a
    # record 6 cm too HIGH pass G1 (19/20 in o75_answer_control: the extra white is a small
    # share of a tall column and the source background "explains" nothing missing); a band
    # standing on source background scores ~0 agreement.
    order = sorted(range(n), key=lambda i: (cs[i] < 0, -abs(h0[i] - eq), i))
    bands, bodies = [], []
    for i in order:
        w0, w1 = left[i] - cs[i], right[i] - cs[i]
        band, body = [], []
        for f in range(frames):
            h = level(h0[i], eq, k, f)
            top = -h  # relative to the tube floor row
            low = top + SURFACE_BAND
            band.append(
                state(cs[i], FLOOR_Y, level=round(h, 3),
                      points=[[w0, top], [w1, top], [w1, low], [w0, low]])
            )  # fmt: skip
            body.append(
                state(cs[i], FLOOR_Y, visible=low < -1.0,
                      points=[[w0, min(low, -1.0)], [w1, min(low, -1.0)], [w1, 0.0], [w0, 0.0]])
            )  # fmt: skip
        bands.append(
            Entity(f"liquid_{i}", "liquid_surface", "task",
                   Geom("poly", {"points": band[0]["points"]}), color, band,
                   answer_dependent=True, attrs={"tube": i, "initial_level": h0[i]})
        )  # fmt: skip
        bodies.append(
            Entity(f"liquid_{i}_body", "liquid_column", "task",
                   Geom("poly", {"points": body[0]["points"]}), color, body,
                   answer_dependent=True, attrs={"tube": i, "part_of": f"liquid_{i}"})
        )  # fmt: skip
    ents += bands + bodies
    ignore: list[list[float]] = []
    for i, c in enumerate(cs):
        outer_l, outer_r = i == 0, i == n - 1
        ents.append(
            _seg(
                f"wall_{i}_l",
                left[i],
                RIM_Y,
                left[i],
                CHANNEL_FLOOR_Y + 1.5 if outer_l else ROOF_Y,
                WALL,
                BLACK,
                frames,
            )
        )
        ents.append(
            _seg(
                f"wall_{i}_r",
                right[i],
                RIM_Y,
                right[i],
                CHANNEL_FLOOR_Y + 1.5 if outer_r else ROOF_Y,
                WALL,
                BLACK,
                frames,
            )
        )
        if i + 1 < n:
            ents.append(
                _seg(
                    f"roof_{i}",
                    right[i],
                    ROOF_Y,
                    left[i + 1],
                    ROOF_Y,
                    WALL,
                    BLACK,
                    frames,
                    kind="channel_roof",
                )
            )
        wall = c - 49.5
        # One stroke entity for the tube's 25 ticks (two-point loops of an outline).
        ticks = [[[-6.0, -25.0 * j - 0.5], [0.0, -25.0 * j - 0.5]] for j in range(1, 26)]
        ents.append(
            Entity(f"ticks_{i}", "scale_ticks", "static",
                   Geom("outline", {"points": ticks[0], "loops": ticks, "width": 1.0}),
                   BLACK, constant_track(frames, x=wall, y=FLOOR_Y),
                   attrs={"g1_explain_only": True})
        )  # fmt: skip
        if 0 <= c < 1024:
            # The scale numerals ("k cm" / "k", DejaVu Sans 15.6 px, every 5 cm) are fixed
            # text: their column is ignored rather than drawn as 12 entities per tube.
            x0 = wall - (LABEL_X_FIRST if i == 0 else LABEL_X)
            ignore.append([max(0.0, x0 - 2), FLOOR_Y - 610, wall - 6, FLOOR_Y - 40])
    ents.append(_seg("channel_floor", left[0], CHANNEL_FLOOR_Y, right[-1], CHANNEL_FLOOR_Y, WALL,
                     BLACK, frames, kind="channel_floor"))  # fmt: skip
    for j, body in enumerate(panel_lines(p)):
        ents.append(_text(f"panel_{j}", body, PANEL_XY[0], PANEL_XY[1] + PANEL_STEP * j,
                          PANEL_FONT, "la", frames, kind="panel_line", g1_explain_only=True,
                          g1_glyph_max_px=GLYPH_MAX_PX))  # fmt: skip
    flags = ["tube0_off_canvas"] if any(c < 0 for c in cs) else []
    final = [round(level(h, eq, k, frames - 1), 3) for h in h0]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "equilibrium_level": eq,
            "equilibrium_level_cm": p["equilibrium_level_cm"],
            "final_levels": final,
        },
        background=BACKGROUND,
        scene={
            "num_tubes": n,
            "centres": cs,
            "initial_levels": h0,
            "initial_levels_cm": [int(t["initial_level_cm"]) for t in p["tubes"]],
            "decay_constant": k,
            "k_text": k_text(k),
            "liquid_color": p["liquid_color"],
            "liquid_type": p["liquid_type"],
            "panel": panel_lines(p),
            "floor_y": FLOOR_Y,
            "rim_y": RIM_Y,
            "px_per_cm": 10.0,
            "g1_ignore": ignore,
        },
        events=[
            {"frame": HOLD, "type": "release"},
            {"frame": min(frames - 1, HOLD + int(FPS / max(k, 1e-6))), "type": "one_time_constant"},
        ],
        flags=flags,
    )
