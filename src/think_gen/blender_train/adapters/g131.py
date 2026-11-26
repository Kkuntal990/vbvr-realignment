"""G-131 select the next figure of an increasing-size sequence (and the G-134 layout).

The two generators (G-131 increasing size, G-134 large/small alternation) share one
layout; G-134 (:mod:`.g134`) imports everything here and differs only in shape outlines and
the candidate row height.

Facts measured 2026-11-21 on the 200 staged clips of each family (first frames, all 60
frames of every video for the mark):

* 3 sequence items + 4 candidates on every clip (10,000 / 10,000); within a clip the
  sequence shares one shape and one colour; the candidates are the answer plus exactly one
  wrong-colour, one wrong-shape and one wrong-size decoy (10,000 / 10,000).
* Drawn size: ``eff = size * min(1, FIT / max_size)`` where ``max_size`` is the largest
  ``size`` in the clip (sequence and candidates); FIT = 109 px (median of
  ``w * max_size / size`` over every square/circle with ``max_size > 110``; 107-110).
* Slot centres (bbox centre of the shape, or circumcentre for G-131's regular polygons):
  sequence ``x = 241 + 180.5 i, y = 337``; candidates ``x = 166 + 230 i``,
  ``y = 864`` (G-131) / ``854`` (G-134); spread <= 1 px over 1,400 shapes per family.
* Outlines (unit = ``eff``, y down): circle diameter 1, square side 1, diamond and
  triangle (apex up) fill the unit box. G-131 pentagon, hexagon (vertex up) and star are
  regular with circumradius 0.55 centred on the slot (star inner radius 0.275): bbox
  heights 1.0 / 1.106 / 0.979 and areas 0.718 / 0.780 / 0.452 measured against 0.719 /
  0.786 / 0.445 predicted. G-134 pentagon and hexagon are squashed into the unit box
  (vertices recovered with ``approxPolyDP`` from the largest instances; areas 0.655 / 0.745
  measured, 0.655 / 0.750 predicted).
* The answer mark is a red ring (stroke ``MARK_WIDTH`` = 8 px) centred on the answer slot
  (centre within 0.3 px). Its outer radius grows linearly from ``MARK_R0`` at frame
  ``MARK_ON`` = 5 to its full radius at ``MARK_FULL`` = 29 and then holds (per-frame radius
  of 8 videos per family; every step within 0.6 px of the line). Full outer radius:
  G-131 ``0.78 * eff`` of the answer (least squares over 159 final frames, residual
  median 0.16 px, max 1.0 px, no shape dependence); G-134 a constant 71.8 px (200 / 200
  videos, uncorrelated with size, r = -0.04), so on G-134 the ring can cut through a large
  answer, as in the source.
* 60 frames at 16 fps on every staged clip. The plan's defect register lists 42 truncated
  G-134 sources in the 10,000; frame counts are not in the parameters, so the record keeps
  60 and G1 reports any staged clip that is shorter.

Diagram furniture is not part of the record: the grey candidate trays, the separator and
the dashed "?" placeholder after the sequence are pale enough that G1 explains them as
background, and the eval design does not stage them.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-131"
FPS = 16.0
FRAMES = 60
FIT = 109.0
SEQ_X0, SEQ_DX, SEQ_Y = 241.0, 180.5, 337.0
CAND_X0, CAND_DX = 166.0, 230.0
CAND_Y = {"G-131": 864.0, "G-134": 854.0}
BACKGROUND = (251, 253, 250)
MARK_COLOR = (255, 0, 0)
# Mark timing and size (fitted; see docstring).
MARK_ON, MARK_FULL = 5, 29
MARK_WIDTH = 8.0
MARK_R0 = {"G-131": 6.0, "G-134": 7.0}
# A decoy colour this close (RGB) to the sequence colour is hard to tell apart even in the
# abstract source; such clips are flagged (the natural render cannot do better).
NEAR_COLOUR = 50.0


def _regular(n: int, r: float, phase_deg: float = 90.0) -> list[tuple[float, float]]:
    """Regular polygon, vertex at ``phase_deg`` (90 = up), y down."""
    return [
        (
            r * math.cos(math.radians(phase_deg + 360 * k / n)),
            -r * math.sin(math.radians(phase_deg + 360 * k / n)),
        )
        for k in range(n)
    ]


def _star(r_out: float, r_in: float) -> list[tuple[float, float]]:
    pts = []
    for k in range(10):
        r = r_out if k % 2 == 0 else r_in
        a = math.radians(90 + 36 * k)
        pts.append((r * math.cos(a), -r * math.sin(a)))
    return pts


COMMON = {
    "square": [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)],
    "diamond": [(0.0, -0.5), (0.5, 0.0), (0.0, 0.5), (-0.5, 0.0)],
    "triangle": [(0.0, -0.5), (0.5, 0.5), (-0.5, 0.5)],
}
OUTLINES = {
    "G-131": {
        **COMMON,
        "pentagon": _regular(5, 0.55),
        "hexagon": _regular(6, 0.55),
        "star": _star(0.55, 0.275),
    },
    "G-134": {
        **COMMON,
        "pentagon": [(0.0, -0.5), (0.5, -0.12), (0.25, 0.5), (-0.25, 0.5), (-0.5, -0.12)],
        "hexagon": [(-0.25, -0.5), (0.25, -0.5), (0.5, 0.0), (0.25, 0.5), (-0.25, 0.5),
                    (-0.5, 0.0)],
    },
}  # fmt: skip


def outline(family: str, shape: str) -> list[tuple[float, float]] | None:
    """Unit outline (y down, about the slot centre); None for a circle."""
    if shape == "circle":
        return None
    return OUTLINES[family][shape]


def shape_geom(family: str, shape: str, eff: float) -> Geom:
    """Canvas geometry of one drawn shape."""
    pts = outline(family, shape)
    if pts is None:
        return Geom("circle", {"r": round(eff / 2, 3)})
    return Geom("poly", {"points": [[round(x * eff, 3), round(y * eff, 3)] for x, y in pts]})


def slots(family: str) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Canvas centres of the 3 sequence slots and the 4 candidate slots."""
    seq = [(SEQ_X0 + SEQ_DX * i, SEQ_Y) for i in range(3)]
    cand = [(CAND_X0 + CAND_DX * i, CAND_Y[family]) for i in range(4)]
    return seq, cand


def mark_full_radius(family: str, answer_eff: float) -> float:
    """Outer radius of the finished mark (canvas px)."""
    if family == "G-131":
        return round(0.78 * answer_eff - 0.2, 2)
    return 71.8


def mark_radius(frame: int, family: str, answer_eff: float) -> float | None:
    """Outer radius of the growing mark on ``frame`` (None before it appears)."""
    if frame < MARK_ON:
        return None
    r0, r1 = MARK_R0[family], mark_full_radius(family, answer_eff)
    t = (min(frame, MARK_FULL) - MARK_ON) / (MARK_FULL - MARK_ON)
    return r0 + (r1 - r0) * t


def size_offset(rec: TaskRecord, floor: float) -> float:
    """Canvas px a design adds to every drawn size so the smallest shape reaches ``floor``.

    A common offset keeps order, equality and equal steps between sizes, which is all the
    G-131 (constant step) and G-134 (two alternating sizes) rules use.
    """
    effs = [e.attrs["eff"] for e in rec.entities if e.kind in ("sequence", "candidate")]
    return max(0.0, floor - min(effs))


def build_family(clip: SourceClip, family: str) -> TaskRecord:
    """Build the record for one clip of G-131 or G-134."""
    p = clip.parameters
    seq, cand = p["sequence"], p["candidates"]
    ci = int(p["correct_index"])
    mx = max(s["size"] for s in seq + cand)
    k = min(1.0, FIT / mx)
    seq_xy, cand_xy = slots(family)
    ents: list[Entity] = []
    for role_kind, items, xy in (("sequence", seq, seq_xy), ("candidate", cand, cand_xy)):
        for i, (s, (x, y)) in enumerate(zip(items, xy)):
            eff = s["size"] * k
            ents.append(
                Entity(
                    f"{role_kind[:3]}_{i}",
                    role_kind,
                    "task",
                    shape_geom(family, s["shape"], eff),
                    tuple(s["color"]),
                    constant_track(FRAMES, x=x, y=y),
                    answer_dependent=False,
                    attrs={"shape": s["shape"], "size": s["size"], "eff": round(eff, 3),
                           "slot": i},
                )
            )  # fmt: skip
    mx_, my_ = cand_xy[ci]
    answer_eff = cand[ci]["size"] * k
    r_full = mark_full_radius(family, answer_eff)
    track = []
    for f in range(FRAMES):
        r = mark_radius(f, family, answer_eff)
        if r is None:
            track.append(state(mx_, my_, visible=False, scale=0.0))
        else:
            track.append(state(mx_, my_, scale=round(r / r_full, 4)))
    ents.append(
        Entity(
            "mark",
            "answer_ring",
            "task",
            Geom("ring", {"r": r_full, "width": MARK_WIDTH}),
            MARK_COLOR,
            track,
            answer_dependent=True,
            attrs={"target": f"can_{ci}"},
        )
    )
    flags = []
    base = tuple(seq[0]["color"])
    for s in cand:
        if tuple(s["color"]) != base and math.dist(s["color"], base) < NEAR_COLOUR:
            flags.append("near_colour_decoy")
    return TaskRecord(
        family=family,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"correct_index": ci, "candidate": dict(cand[ci])},
        background=BACKGROUND,
        # Mid-grey task colours (G-131 120, G-134 128) make G1's default recolor control
        # (255 - v) vacuous; use the RGB-cube corner instead.
        scene={"fit_scale": round(k, 5), "max_size": mx, "g1_recolor_corner": True},
        events=[
            {"frame": MARK_ON, "type": "mark_appears", "target": ci},
            {"frame": MARK_FULL, "type": "mark_complete", "target": ci},
        ],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-131 record."""
    return build_family(clip, FAMILY)
