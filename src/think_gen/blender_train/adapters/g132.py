"""G-132 find the fragment for a gap: circle the one candidate piece that fills the cut-out.

Parameters (all 10,000 clips): ``base_shape`` (``type`` circle 3,367 / hexagon 3,327 /
pentagon 3,306; ``size`` 140-220; one of 11 colours), ``cutout`` (``type`` circle, triangle,
square, pentagon or hexagon, about 2,000 each; ``size`` 40-90), four ``candidates`` (always
the cut-out's type; sizes 40-90, all distinct; one of 13 colours, colour unrelated to the
answer) and ``correct_index`` (0-3, ~2,500 each). The recorded answer is exact on 10,000 /
10,000: the candidate at ``correct_index`` is the only one whose size equals the cut-out's.
One constant v8 prompt.

Drawing, measured 2026-11-23 on the 200 staged clips (1024^2, 16 fps, 36 frames on 200 /
200, background (251, 253, 250)):

* every shape is a regular polygon (or circle) of circumradius ``R``; orientation: triangle
  vertex pointing right (0 deg), square axis-aligned, pentagon and hexagon vertex up;
* candidates: ``R = a_t * size + b_t`` (least squares over 800 drawn pieces, per type, from
  the bounding box; residual <= 3 px; jointly ``R = 1.426 size - 44.8``, i.e. zero at size
  31.4), centred at ``(167 + 230 i, 864.8)``;
* the puzzle (the base shape with its cut-out) is drawn at its own zoom ``z = base_size /
  B0`` (``B0 = 165``): the base with circumradius = its ``size`` about ``(512, 348)``, and
  the cut-out, an empty background-coloured hole with a 1-4 px dark outline, with outer
  circumradius ``z (a_t size + b_t) + c_t`` (``HOLE_FIT``; least squares per type over the
  200 holes, residual max 2.7 px, p95 1.1-1.8 px; the constant 6.7-8.5 px keeps the
  smallest holes larger than a pure zoom of the candidate drawing, which missed holes of
  size 40-41 by 4-5 px and failed G1 on 2 of 200). In the candidates' scale the hole is
  within a few px of its answer piece and ``base_shape.size`` is mostly a display zoom;
  the natural design therefore draws hole and pieces at one physical scale;
* the answer mark is a red ring centred on the answer slot ``(166.5 + 230 c, 864.5)``
  (199 / 200 within 1 px), 9.1 px wide (median outer - inner), whose outer radius grows
  linearly from 7 px on frame 6 to its full radius on frame 29 (onset 6 and completion 29
  on every clip where the ring could be segmented) and holds to frame 35. Full outer radius
  ``min(1.4117 size - 27.15, 92.1)`` of the answer's size parameter (least squares over the
  183 uncapped final frames, residual max 1.8 px, per-type slopes 1.402-1.425; the 16
  answers of size 85-90 all read exactly 92.1, a cap);
* the grey choice cards, the separator rule and the 1 px dark outlines are pale or thin
  diagram furniture that G1 explains as background (not modelled), as in G-131.

Register over all 10,000 (plan section 5.3): no clip contradicts its prompt (the answer is
the unique exact size). Near-size decoys: the nearest wrong candidate is 1-3 size units from
the answer in 1,180 clips (1: 395, 2: 393, 3: 392), <= 5 % of the answer's size in 1,133;
followed as recorded (the answer is well defined by the parameters) and flagged
``near_size_decoy`` (<= 3 units), since no rendering can show a 1-unit difference.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-132"
FPS = 16.0
FRAMES = 36
BACKGROUND = (251, 253, 250)
PUZZLE_C = (512.0, 348.0)
B0 = 165.0
CAND_X0, CAND_DX, CAND_Y = 167.0, 230.0, 864.8
# Candidate circumradius per type: R = a * size + b (canvas px; see docstring).
R_FIT = {
    "circle": (1.4248, -44.88),
    "hexagon": (1.4207, -44.63),
    "square": (1.4589, -46.59),
    "triangle": (1.4184, -44.98),
    "pentagon": (1.4145, -44.21),
}
# Orientation: angle (deg, counter-clockwise on screen, 0 = right) of the first vertex.
PHASE = {"triangle": 0.0, "square": 45.0, "pentagon": 90.0, "hexagon": 90.0}
SIDES = {"triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6}
MARK_COLOR = (255, 0, 0)
MARK_X0 = 166.5
MARK_Y = 864.5
MARK_ON, MARK_FULL = 6, 29
MARK_R0 = 7.0
MARK_WIDTH = 9.1
# Full outer radius of the ring = min(MARK_K * size + MARK_B, MARK_CAP) (see docstring).
MARK_K, MARK_B, MARK_CAP = 1.4117, -27.15, 92.1
NEAR_UNITS = 3
EDGE_COLOR = (0, 0, 0)
EDGE_W = 3.0
GAP_MISMATCH_PX = 40
# Hole outer circumradius = zoom * (a * size + b) + c per type (see docstring).
HOLE_FIT = {
    "circle": (1.3850, -48.60, 7.62),
    "hexagon": (1.3986, -49.73, 6.69),
    "pentagon": (1.3725, -49.60, 8.49),
    "square": (1.3902, -49.53, 8.40),
    "triangle": (1.4055, -50.53, 7.13),
}


def radius(shape: str, size: float) -> float:
    """Drawn candidate circumradius (canvas px) of a piece of ``size``."""
    a, b = R_FIT[shape]
    return a * size + b


def unit_outline(shape: str, n_round: int = 96) -> list[tuple[float, float]]:
    """Outline of circumradius 1 about the centre (y down)."""
    if shape == "circle":
        return [
            (math.cos(math.tau * k / n_round), math.sin(math.tau * k / n_round))
            for k in range(n_round)
        ]
    n, ph = SIDES[shape], PHASE[shape]
    return [
        (math.cos(math.radians(ph + 360 * k / n)), -math.sin(math.radians(ph + 360 * k / n)))
        for k in range(n)
    ]


def shape_geom(shape: str, r: float) -> Geom:
    """Filled geometry of a shape of circumradius ``r``."""
    if shape == "circle":
        return Geom("circle", {"r": round(r, 3)})
    return Geom("poly", {"points": [[round(x * r, 3), round(y * r, 3)] for x, y in unit_outline(shape)]})


def hole_radius(shape: str, size: float, zoom: float) -> float:
    """Drawn outer circumradius of the cut-out (including its dark outline), canvas px."""
    a, b, c = HOLE_FIT[shape]
    return zoom * (a * size + b) + c


def edge_geom(shape: str, r: float) -> Geom:
    """The hole's dark outline: an EDGE_W stroke just inside the hole boundary."""
    if shape == "circle":
        return Geom("ring", {"r": round(r, 3), "width": EDGE_W})
    k = 1 - (EDGE_W / 2) / (r * math.cos(math.pi / SIDES[shape]))
    pts = [[round(x * r * k, 3), round(y * r * k, 3)] for x, y in unit_outline(shape)]
    return Geom("outline", {"points": pts, "width": EDGE_W})


def hole_geom(shape: str, r: float) -> Geom:
    """The hole's white interior: the cut-out of circumradius ``r`` (the outer edge of its
    dark outline, as measured) inset by the outline width EDGE_W."""
    if shape == "circle":
        return shape_geom(shape, r - EDGE_W)
    return shape_geom(shape, r - EDGE_W / math.cos(math.pi / SIDES[shape]))


def slot_x(i: int) -> float:
    """Canvas centre x of candidate ``i``."""
    return CAND_X0 + CAND_DX * i


def mark_full_radius(shape: str, size: float) -> float:
    """Outer radius of the finished ring around an answer piece."""
    return min(MARK_K * size + MARK_B, MARK_CAP)


def mark_radius(frame: int, full: float) -> float | None:
    """Outer radius of the growing ring on ``frame`` (None before it appears)."""
    if frame < MARK_ON:
        return None
    t = (min(frame, MARK_FULL) - MARK_ON) / (MARK_FULL - MARK_ON)
    return MARK_R0 + (full - MARK_R0) * t


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-132 record."""
    p = clip.parameters
    base, cut, cands = p["base_shape"], p["cutout"], p["candidates"]
    ci = int(p["correct_index"])
    zoom = base["size"] / B0
    bx, by = PUZZLE_C
    ents = [
        Entity(
            "base",
            "base_shape",
            "task",
            shape_geom(base["type"], float(base["size"])),
            tuple(base["color"]),
            constant_track(FRAMES, x=bx, y=by),
            attrs={"shape": base["type"], "size": base["size"], "zoom": round(zoom, 5)},
        ),
        Entity(
            "gap",
            "cutout",
            "task",
            hole_geom(cut["type"], hole_radius(cut["type"], cut["size"], zoom)),
            BACKGROUND,
            constant_track(FRAMES, x=bx, y=by),
            # The hole is background-coloured, so a hole drawn too SMALL was explained as
            # background and passed G1 (g132_answer_control "gap": 8 of 20 wrongly passed).
            # Opt-in glyph comparison of the hole's own mask with the source's white pixels
            # in a window 12 px beyond it (stays inside the base on every clip), 2 px
            # registration tolerance (measured hole error p95 3 px).
            attrs={"shape": cut["type"], "size": cut["size"],
                   "r_canonical": round(radius(cut["type"], cut["size"]), 3),
                   "g1_glyph_max_px": GAP_MISMATCH_PX, "g1_glyph_pad_px": 12,
                   "g1_glyph_tol_px": 2},
        ),  # fmt: skip
    ]
    r_gap = hole_radius(cut["type"], cut["size"], zoom)
    ents.append(
        Entity(
            "gap_edge",
            "cutout_outline",
            "static",
            edge_geom(cut["type"], r_gap),
            EDGE_COLOR,
            constant_track(FRAMES, x=bx, y=by),
            # Diagram furniture: explains the source's dark hole outline (1-4 px) within a
            # few px of the modelled hole, which the edge band alone missed on 1 of 200
            # (00000124, hole 2.3 px larger than drawn); it is not scored.
            attrs={"g1_explain_only": True, "part_of": "gap"},
        )
    )
    for i, q in enumerate(cands):
        ents.append(
            Entity(
                f"cand_{i}",
                "candidate",
                "task",
                shape_geom(q["type"], radius(q["type"], q["size"])),
                tuple(q["color"]),
                constant_track(FRAMES, x=slot_x(i), y=CAND_Y),
                # A small answer piece is almost wholly covered by the growing ring, leaving
                # only its dark-outlined rim visible (00000160, 00000186: worst-frame
                # agreement 0.21 / 0.24 on frames 6-9); those frames are not scored.
                attrs={"shape": q["type"], "size": q["size"], "slot": i,
                       "r_canonical": round(radius(q["type"], q["size"]), 3),
                       "g1_skip_outline_sliver": True},
            )
        )  # fmt: skip
    full = mark_full_radius(cut["type"], cands[ci]["size"])
    mx = MARK_X0 + CAND_DX * ci
    track = []
    for f in range(FRAMES):
        r = mark_radius(f, full)
        if r is None:
            track.append(state(mx, MARK_Y, visible=False, scale=0.0))
        else:
            track.append(state(mx, MARK_Y, scale=round(r / full, 4)))
    ents.append(
        Entity(
            "mark",
            "answer_ring",
            "task",
            Geom("ring", {"r": round(full, 3), "width": MARK_WIDTH}),
            MARK_COLOR,
            track,
            answer_dependent=True,
            attrs={"target": f"cand_{ci}"},
        )
    )
    exact = [i for i, q in enumerate(cands) if q["size"] == cut["size"] and q["type"] == cut["type"]]
    if exact != [ci]:
        raise ValueError(f"{clip.clip_id}: exact candidates {exact} != correct_index {ci}")
    flags = []
    gaps = [abs(q["size"] - cut["size"]) for i, q in enumerate(cands) if i != ci]
    if min(gaps) <= NEAR_UNITS:
        flags.append("near_size_decoy")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"correct_index": ci, "size": cut["size"], "shape": cut["type"],
                "nearest_decoy_units": min(gaps)},
        background=BACKGROUND,
        scene={"zoom": round(zoom, 5), "b0": B0},
        events=[
            {"frame": MARK_ON, "type": "mark_appears", "target": ci},
            {"frame": MARK_FULL, "type": "mark_complete", "target": ci},
        ],
        flags=flags,
    )  # fmt: skip
