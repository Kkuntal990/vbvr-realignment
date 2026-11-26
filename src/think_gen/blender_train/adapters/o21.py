"""O-21 construction blueprint: check four candidate pieces left to right against a gap in a
block structure (no rotation), mark each with a check or a cross, then move the match into
the gap.

Parameters (all 10,000 clips): ``grid_size`` 21; ``structure`` (``blocks`` 7..19 grid cells,
one of 20 colours); ``gap`` (1..5 grid cells, ``center``); four ``candidates`` (1..6 cells each,
``grid_positions`` relative to the piece, ``center`` always (142 + 246 k, 921)) and
``correct_index``. One constant v8 prompt.

Drawing, measured 2026-11-22 on the staged clips (1024^2, 16 fps, background (242, 244, 241)):

* structure cell ``(gx, gy)`` is centred at ``(52 gx - 8, 52 gy - 111)`` (the generator's
  ``gap.center`` follows the same formula); 48 px fill inside a 2 px darker border, cells
  abut at a 52 px pitch, so each cell is drawn as a 50 px square;
* the gap is outlined per cell by a 2 px red (255, 93, 115) dashed square at +-26 px; it is
  dashed (about a third inked), so it is explain-only in G1;
* below a 2 px (197, 199, 196) rule at y 819-820 sit four 186 px cards centred at
  (142.5 + 246 k, 921.5), fill (226, 228, 225), 1 px (177, 179, 176) border, a small grey
  number at the top-left (under the blob floor, not modelled);
* candidate cells: pitch ``110 / e`` px where ``e`` is the largest extent (cells) of any of the
  four candidates (e = 2, 3, 4, 5 -> 55, 36.7, 27.5, 22 px; measured 55-57 / 36.5-38 / 27-28 /
  22 on the 200), drawn ``pitch - 2`` px, the piece's cell bounding box centred at
  (cx - 0.5, 921 - 1.5).

Timing (frames 0-based): candidate ``k`` is checked in ``[9 + 10 k, 17 + 10 k)``: a 3 px orange
(252, 200, 100) frame from ``9 + 10 k``, the card fill turning (229, 229, 224) from
``12 + 10 k``, and a "ghost" copy of the piece in (178, 178, 217) laid at the gap's minimum
corner on ``13..16 + 10 k`` (drawn over the structure). From ``17 + 10 k`` the card is pink
(252, 217, 216) with a 2 px (170, 110, 112) border and a red cross (22 px, 4 px stroke) at
(cx + 78, 844), or green (197, 254, 196) / (100, 199, 91) with a green check. After the match
``c`` the gap outline goes at ``M = 25 + 10 c`` and a copy of the match moves linearly (centre
and cell size, candidate pitch -> 52 px) from its card to the gap over 31 frames, drawn over
the structure but under the tray rule and the cards (it only shows once above the card top,
y 829); it then holds 13 frames. Frame count ``69 + 10 c`` on 200/200 staged clips.
Structure blocks and moving cells opt into ``g1_skip_outline_sliver`` (the copy crosses the
blocks next to the gap and leaves slivers in their edge bands; 7 of 200 clips otherwise).

Source defect (plan section 5.3, D6): in 971 of the 10,000 clips (10 of the 200 staged:
00002733, 00003477, 00004104, 00005121, 00005586, 00006644, 00007300, 00007343, 00009108,
00009140) a candidate LEFT of ``correct_index`` is the same shape as the gap by translation
(all 971 are single-cell gaps with two one-cell candidates), and the source marks it with a
cross although the prompt says to mark a matching piece with a check and stop at the first
match. The clip contradicts its own prompt, and the stated rule gives a well-posed clip, so
:func:`build` re-solves it: the first translation-exact candidate from the left is the match
(it is identical to the recorded one), the check stops there, and the frame count follows
(``69 + 10 c'``); flag ``resolved_first_exact``. :func:`g1_record` keeps the source's choice
so gate G1 can test the drawing and timing model against the source video on every clip.
Register over all 10,000: 2,012 clips with two exact candidates (all single-cell gaps;
``duplicate_exact``), 971 of them re-solved, 1,041 already stop at the first; 0 excluded.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-21"
FPS = 16.0
BACKGROUND = (242, 244, 241)
PITCH, CELL = 52.0, 50.0
ORIGIN = (-8.0, -111.0)
CAND_SPAN = 110.0  # candidate cells: pitch = CAND_SPAN / (largest candidate extent)
CARD_X0, CARD_DX, CARD_Y = 142.0, 246.0, 921.0
CARD_SIZE = 186.0
RULE_Y = 819.5
CHECK0, PER_CAND = 9, 10  # candidate k: frame [9 + 10k, 17 + 10k)
TINT_AT, GHOST_AT, RESULT_AT = 3, 4, 8  # offsets inside a candidate's check
MOVE_START, MOVE_FRAMES, HOLD_END = 25, 31, 13
GAP_RED = (255, 93, 115)
GHOST = (178, 178, 217)
CARD_FILL, CARD_HL_FILL = (226, 228, 225), (229, 229, 224)
CARD_BORDER = (177, 179, 176)
HIGHLIGHT = (252, 200, 100)
PINK_FILL, PINK_BORDER, CROSS = (252, 217, 216), (170, 110, 112), (201, 92, 94)
GREEN_FILL, GREEN_BORDER, CHECK = (197, 254, 196), (100, 199, 91), (118, 196, 125)
RULE = (197, 199, 196)
CROSS_AT, CROSS_SIZE, MARK_W, CHECK_W = (78.0, 844.0), 22.0, 4.0, 5.0
CHECK_PTS = [(68.0, 844.0), (76.0, 850.0), (88.0, 838.0)]  # relative x to card centre


def frame_count(match: int) -> int:
    """Source frame count when candidate ``match`` is the one moved."""
    return MOVE_START + PER_CAND * match + MOVE_FRAMES + HOLD_END


def norm(cells: list) -> list[tuple[int, int]]:
    """Cells translated so the minimum x and y are 0, sorted."""
    mx = min(a for a, _ in cells)
    my = min(b for _, b in cells)
    return sorted((a - mx, b - my) for a, b in cells)


def exact_matches(p: dict) -> list[int]:
    """Candidates equal to the gap by pure translation, left to right."""
    g = norm(p["gap"]["grid_positions"])
    return [q["candidate_index"] for q in p["candidates"] if norm(q["grid_positions"]) == g]


def cell_xy(gx: float, gy: float) -> tuple[float, float]:
    """Canvas centre of structure cell ``(gx, gy)``."""
    return PITCH * gx + ORIGIN[0], PITCH * gy + ORIGIN[1]


def card_x(k: int) -> float:
    """Card centre x of candidate ``k``."""
    return CARD_X0 + CARD_DX * k


def cand_pitch(cands: list) -> float:
    """Candidate cell pitch: the largest candidate extent (cells) spans ``CAND_SPAN`` px."""
    ext = 1
    for q in cands:
        g = q["grid_positions"]
        ext = max(ext, max(a for a, _ in g) - min(a for a, _ in g) + 1)
        ext = max(ext, max(b for _, b in g) - min(b for _, b in g) + 1)
    return CAND_SPAN / ext


def cand_cells(cells: list, k: int, pitch: float) -> list[tuple[float, float]]:
    """Canvas centres of candidate ``k``'s cells in its card, in parameter order."""
    mx = min(a for a, _ in cells)
    my = min(b for _, b in cells)
    w = max(a for a, _ in cells) - mx + 1
    h = max(b for _, b in cells) - my + 1
    cx, cy = card_x(k) - 0.5, CARD_Y - 1.5
    return [
        (cx + (a - mx - (w - 1) / 2) * pitch, cy + (b - my - (h - 1) / 2) * pitch) for a, b in cells
    ]


def _square(size: float) -> list[list[float]]:
    h = size / 2
    return [[-h, -h], [h, -h], [h, h], [-h, h]]


def _check_poly(cx: float) -> list[list[float]]:
    """A filled check mark (polyline CHECK_PTS, MARK_W wide), relative to its first point."""
    (ax, ay), (bx, by), (qx, qy) = CHECK_PTS
    h = CHECK_W / 2

    def nrm(x0: float, y0: float, x1: float, y1: float) -> tuple[float, float]:
        d = math.hypot(x1 - x0, y1 - y0)
        return -(y1 - y0) / d * h, (x1 - x0) / d * h

    n1 = nrm(ax, ay, bx, by)
    n2 = nrm(bx, by, qx, qy)
    nm = ((n1[0] + n2[0]) / 2, (n1[1] + n2[1]) / 2)
    pts = [
        (ax + n1[0], ay + n1[1]), (bx + nm[0], by + nm[1]), (qx + n2[0], qy + n2[1]),
        (qx - n2[0], qy - n2[1]), (bx - nm[0], by - nm[1]), (ax - n1[0], ay - n1[1]),
    ]  # fmt: skip
    return [[round(x - ax, 2), round(y - ay, 2)] for x, y in pts]


def _record(clip: SourceClip, follow_source: bool) -> TaskRecord:
    p = clip.parameters
    cands = p["candidates"]
    exact = exact_matches(p)
    recorded = int(p["correct_index"])
    flags = []
    if len(exact) > 1:
        flags.append("duplicate_exact")
    if recorded not in exact:
        raise ValueError(f"{clip.clip_id}: recorded candidate does not fit the gap")
    match = recorded
    if exact[0] != recorded:
        flags.append("first_exact_differs")
        if not follow_source:
            match = exact[0]
            flags.append("resolved_first_exact")
    frames = frame_count(match)
    move0 = MOVE_START + PER_CAND * match
    col = tuple(p["structure"]["color"])
    gap = p["gap"]["grid_positions"]
    gmx, gmy = min(a for a, _ in gap), min(b for _, b in gap)
    pitch = cand_pitch(cands)
    cell = pitch - 2.0
    ents: list[Entity] = []
    for i, (gx, gy) in enumerate(p["structure"]["blocks"]):
        x, y = cell_xy(gx, gy)
        ents.append(
            Entity(f"block_{i}", "structure_block", "static", Geom("rect", {"w": CELL, "h": CELL}),
                   col, constant_track(frames, x=x, y=y),
                   # the moving copy passes over blocks next to the gap and leaves slivers
                   attrs={"grid": [gx, gy], "g1_skip_outline_sliver": True})
        )  # fmt: skip
    for i, (gx, gy) in enumerate(gap):
        x, y = cell_xy(gx, gy)
        ents.append(
            Entity(
                f"gap_{i}", "gap_outline", "marker",
                Geom("outline", {"points": _square(PITCH), "width": 2.0}), GAP_RED,
                [state(x, y, visible=f < move0) for f in range(frames)],
                attrs={"grid": [gx, gy], "g1_explain_only": True, "dashed": True},
            )
        )  # fmt: skip
    # Ghost previews of every checked candidate, laid at the gap's minimum corner.
    for k in range(match + 1):
        t0 = CHECK0 + PER_CAND * k
        for i, (a, b) in enumerate(norm(cands[k]["grid_positions"])):
            x, y = cell_xy(gmx + a, gmy + b)
            vis = [t0 + GHOST_AT <= f < t0 + RESULT_AT for f in range(frames)]
            ents.append(
                Entity(f"ghost_{k}_{i}", "fit_preview", "marker",
                       Geom("rect", {"w": CELL, "h": CELL}), GHOST,
                       [state(x, y, visible=v) for v in vis], answer_dependent=True)
            )  # fmt: skip
    # The moving copy: from the match's card cells to the gap cells (same cell order). The
    # source draws it under the tray rule and the cards, over the structure; before the
    # move it lies under the card (exists from frame 0, so the design's piece maps to it).
    q = cands[match]["grid_positions"]
    qmx, qmy = min(a for a, _ in q), min(b for _, b in q)
    starts = cand_cells(q, match, pitch)
    for i, (a, b) in enumerate(q):
        x1, y1 = cell_xy(gmx + a - qmx, gmy + b - qmy)
        x0, y0 = starts[i]
        track = []
        for f in range(frames):
            u = min(max((f - move0) / MOVE_FRAMES, 0.0), 1.0)
            track.append(
                state(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u,
                      scale=round(1.0 + (CELL / cell - 1.0) * u, 4))
            )  # fmt: skip
        ents.append(
            Entity(f"move_{i}", "moving_cell", "task",
                   Geom("rect", {"w": cell, "h": cell}), col, track,
                   answer_dependent=True,
                   attrs={"cell": i, "candidate": match, "grid": [gmx + a - qmx, gmy + b - qmy],
                          "g1_skip_outline_sliver": True})
        )  # fmt: skip
    ents.append(
        Entity("rule", "tray_rule", "static", Geom("segment", {"length": 1024.0, "width": 2.0}),
               RULE, constant_track(frames, x=0.0, y=RULE_Y, angle=0.0))
    )  # fmt: skip
    for k in range(len(cands)):
        cx = card_x(k) + 0.5
        t0 = CHECK0 + PER_CAND * k
        fill, border = [], []
        for f in range(frames):
            if k <= match and f >= t0 + RESULT_AT:
                ok = k == match
                fill.append(state(cx, CARD_Y + 0.5, color=list(GREEN_FILL if ok else PINK_FILL)))
                border.append(
                    state(cx, CARD_Y + 0.5, color=list(GREEN_BORDER if ok else PINK_BORDER))
                )
            else:
                c = CARD_HL_FILL if k <= match and f >= t0 + TINT_AT else CARD_FILL
                fill.append(state(cx, CARD_Y + 0.5, color=list(c)))
                border.append(state(cx, CARD_Y + 0.5, color=list(CARD_BORDER)))
        ents.append(
            Entity(f"card_{k}", "candidate_card", "static",
                   Geom("rect", {"w": CARD_SIZE, "h": CARD_SIZE}), CARD_FILL, fill,
                   answer_dependent=True)
        )  # fmt: skip
        ents.append(
            Entity(f"card_border_{k}", "candidate_card_border", "static",
                   Geom("outline", {"points": _square(CARD_SIZE), "width": 2.0}), CARD_BORDER,
                   border, answer_dependent=True)
        )  # fmt: skip
        checking = [k <= match and t0 <= f < t0 + RESULT_AT for f in range(frames)]
        ents.append(
            Entity(f"check_{k}", "checking_highlight", "marker",
                   Geom("outline", {"points": _square(CARD_SIZE), "width": 3.0}), HIGHLIGHT,
                   [state(cx, CARD_Y + 0.5, visible=v) for v in checking],
                   answer_dependent=True, attrs={"candidate": k})
        )  # fmt: skip
    for k, q in enumerate(cands):
        for i, (x, y) in enumerate(cand_cells(q["grid_positions"], k, pitch)):
            ents.append(
                Entity(f"cand_{k}_{i}", "candidate_cell", "task",
                       Geom("rect", {"w": cell, "h": cell}), col,
                       constant_track(frames, x=x, y=y),
                       attrs={"candidate": k, "cell": i,
                              "grid": list(q["grid_positions"][i]),
                              "moved_copy": k == match})
            )  # fmt: skip
    for k in range(match + 1):
        cx = card_x(k)
        t0 = CHECK0 + PER_CAND * k
        vis = [f >= t0 + RESULT_AT for f in range(frames)]
        if k == match:
            ax, ay = CHECK_PTS[0]
            ents.append(
                Entity(f"mark_{k}", "check_mark", "marker",
                       Geom("poly", {"points": _check_poly(cx)}), CHECK,
                       [state(cx + ax, ay, visible=v) for v in vis],
                       answer_dependent=True, attrs={"candidate": k, "mark": "check"})
            )  # fmt: skip
        else:
            ents.append(
                Entity(f"mark_{k}", "cross_mark", "marker",
                       Geom("cross", {"size": CROSS_SIZE, "width": MARK_W}), CROSS,
                       [state(cx + CROSS_AT[0], CROSS_AT[1], visible=v) for v in vis],
                       answer_dependent=True, attrs={"candidate": k, "mark": "cross"})
            )  # fmt: skip
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"match": match, "recorded": recorded, "exact": exact},
        background=BACKGROUND,
        scene={
            "structure": [list(b) for b in p["structure"]["blocks"]],
            "gap": [list(g) for g in gap],
            "candidates": [list(map(list, c["grid_positions"])) for c in cands],
            "color": list(col),
            "move_start": move0,
            "move_frames": MOVE_FRAMES,
            "candidate_pitch": round(pitch, 3),
            "check_start": CHECK0,
            "per_candidate": PER_CAND,
            "result_offset": RESULT_AT,
        },
        events=[{"frame": CHECK0 + PER_CAND * k, "type": "check", "candidate": k}
                for k in range(match + 1)]
        + [{"frame": CHECK0 + PER_CAND * k + RESULT_AT, "type": "mark", "candidate": k}
           for k in range(match + 1)]
        + [{"frame": move0, "type": "lift"},
           {"frame": move0 + MOVE_FRAMES, "type": "placed"}],
        flags=flags,
    )  # fmt: skip


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: D6 re-solve applied (see the module docstring)."""
    return _record(clip, follow_source=False)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (the recorded candidate), for gate G1."""
    return _record(clip, follow_source=True)
