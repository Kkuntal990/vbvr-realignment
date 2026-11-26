"""O-21 adapter and design invariants (construction blueprint: check four pieces, fill a gap)."""

from __future__ import annotations

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o21
from think_gen.blender_train.blender.designs import o21 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "In the scene, the upper structure has a missing piece outlined with a dashed line. There "
    "are 4 candidate pieces below. Check the candidates one by one from left to right, marking "
    "each with ✓ if its shape matches the gap without being rotated or ✗ if it does not; once "
    "the matching piece is found, animate it moving into the gap to complete the structure."
)
# Staged clip 00000154 (79 frames, match 1).
P154 = {
    "correct_index": 1,
    "grid_size": 21,
    "structure": {
        "blocks": [[11, 7], [10, 11], [11, 10], [10, 8], [12, 10], [11, 9], [12, 9], [10, 10],
                   [9, 11], [11, 8], [10, 12], [11, 11]],
        "color": [138, 43, 226],
    },
    "gap": {"grid_positions": [[9, 10], [10, 9], [9, 9]], "center": [477.333333, 374.333333]},
    "candidates": [
        {"candidate_index": 0, "grid_positions": [[0, 1], [1, 1], [0, 0]], "center": [142, 921]},
        {"candidate_index": 1, "grid_positions": [[0, 1], [1, 0], [0, 0]], "center": [388, 921]},
        {"candidate_index": 2, "grid_positions": [[1, 0], [2, 0], [0, 0]], "center": [634, 921]},
        {"candidate_index": 3, "grid_positions": [[1, 0], [0, 0]], "center": [880, 921]},
    ],
}  # fmt: skip
# Staged clip 00003477 (register: one-cell gap, candidates 0 and 2 both fit, source moves 2).
P3477 = {
    "correct_index": 2,
    "grid_size": 21,
    "structure": {
        "blocks": [[9, 10], [10, 11], [11, 10], [10, 8], [10, 9], [9, 11], [12, 11], [10, 12],
                   [9, 9], [9, 12], [8, 10], [11, 12], [10, 10], [12, 12], [7, 11], [8, 11]],
        "color": [75, 0, 130],
    },
    "gap": {"grid_positions": [[11, 11]], "center": [564.0, 461.0]},
    "candidates": [
        {"candidate_index": 0, "grid_positions": [[0, 0]], "center": [142, 921]},
        {"candidate_index": 1, "grid_positions": [[1, 0], [0, 0]], "center": [388, 921]},
        {"candidate_index": 2, "grid_positions": [[0, 0]], "center": [634, 921]},
        {"candidate_index": 3, "grid_positions": [[0, 1], [0, 0]], "center": [880, 921]},
    ],
}  # fmt: skip


def clip(params: dict, cid: str) -> SourceClip:
    return SourceClip("O-21", cid, f"O-21_x/t/x_{cid}/ground_truth.mp4", V8, params)


def test_frame_count_formula() -> None:
    # 200/200 staged clips: 69 + 10 * match frames.
    assert [o21.frame_count(k) for k in range(4)] == [69, 79, 89, 99]


def test_measured_geometry() -> None:
    # Structure cell (gx, gy) centre = (52 gx - 8, 52 gy - 111): the generator's gap.center.
    assert o21.cell_xy(9 + 1 / 3, 9 + 1 / 3) == pytest.approx((477.333, 374.333), abs=0.01)
    # Candidate pitch: the largest candidate extent spans 110 px (3 cells -> 36.7 px).
    assert o21.cand_pitch(P154["candidates"]) == pytest.approx(110 / 3)
    cells = o21.cand_cells([[0, 1], [1, 1], [0, 0]], 0, 110 / 3)
    xs = [x for x, _ in cells]
    assert (min(xs) + max(xs)) / 2 == pytest.approx(141.5)


def test_record_timing() -> None:
    rec = adapters.build(clip(P154, "00000154"))
    assert rec.frames == 79 and rec.fps == 16.0 and rec.answer["match"] == 1
    sc = rec.scene
    assert sc["move_start"] == 35
    assert not rec.entity("check_0").state(8).get("visible")
    assert rec.entity("check_0").state(9)["visible"]
    assert rec.entity("mark_0").kind == "cross_mark" and rec.entity("mark_1").kind == "check_mark"
    mark, gap = rec.entity("mark_1"), rec.entity("gap_0")
    assert mark.state(27)["visible"] and not mark.state(26)["visible"]
    assert gap.state(34)["visible"] and not gap.state(35)["visible"]
    # Moving copy: card -> gap linearly over 31 frames, then holds.
    m = rec.entity("move_0")
    assert m.state(35) == m.state(0)
    end = o21.cell_xy(9, 10)
    assert (m.state(66)["x"], m.state(66)["y"]) == pytest.approx(end)
    assert m.state(78) == m.state(66)
    assert "mark_2" not in {e.id for e in rec.entities}


def test_register_resolve_first_exact() -> None:
    c = clip(P3477, "00003477")
    shipped = adapters.build(c)
    src = o21.g1_record(c)
    assert src.answer["match"] == 2 and src.frames == 89
    assert shipped.answer["match"] == 0 and shipped.frames == 69
    assert "resolved_first_exact" in shipped.flags and "duplicate_exact" in shipped.flags
    assert shipped.entity("mark_0").kind == "check_mark"
    assert o21.exact_matches(P3477) == [0, 2]


def test_raster_draws_first_and_last_state() -> None:
    rec = adapters.build(clip(P154, "00000154"))
    im = render(rec, 0)
    assert im.getpixel((460, 357)) == o21.BACKGROUND  # empty gap cell
    im = render(rec, rec.frames - 1)
    assert im.getpixel((460, 357)) == (138, 43, 226)  # filled by the moved piece


def test_prompt_rules_match_v8() -> None:
    out = V8
    for old, new in design.PROMPT_RULES:
        assert old in out
        out = out.replace(old, new)
    assert "✓" in out and "✗" in out and "dashed" not in out


def test_layout_fits_and_keeps_eval_pitch() -> None:
    rec = adapters.build(clip(P154, "00000154"))
    lay = design.layout(rec.scene)
    assert lay["fits"] and lay["pitch"] == design.EVAL_PITCH
    assert lay["slots"] == [(k - 1.5) * design.SLOT for k in range(4)]
    # Cells of the moved piece land on the gap cells of the board.
    tx, ty = lay["cell"](9, 10)
    dx, dy, dz = design.motion(rec, lay, rec.frames - 1)
    sx, sy = lay["pieces"][1][0]
    assert (sx + dx, sy + dy, dz) == pytest.approx((tx, ty, design.SEAT_Z))
    assert design.motion(rec, lay, 35) == (0.0, 0.0, 0.0)
    # Board above the candidate row, everything inside the table square.
    bx, by = lay["board_center"]
    assert by - lay["board_size"][1] / 2 > lay["row_y"]
    assert lay["label_y"] - design.LABEL_H / 2 > -design.FRAME_HALF


def test_layout_shrinks_pitch_for_large_clips() -> None:
    # Ten-cell-tall structure and five-cell candidates: the stack must still fit.
    sc = {
        "structure": [[5, y] for y in range(4, 14)] + [[6, 4]],
        "gap": [[6, 5]],
        "candidates": [[[0, 0], [1, 0], [2, 0], [3, 0], [4, 0]], [[0, 0]],
                       [[0, 0], [0, 1], [0, 2], [0, 3], [0, 4]], [[0, 0], [1, 0]]],
    }  # fmt: skip
    lay = design.layout(sc)
    assert lay["fits"] and 0.55 <= lay["pitch"] < design.EVAL_PITCH
