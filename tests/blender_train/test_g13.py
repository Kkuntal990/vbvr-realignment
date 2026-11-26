"""G-13 adapter and design invariants (numbered stops, later numbers avoided)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g13, grid
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g13.py"
V8 = (
    "The scene shows a 10x10 grid with a green start point, a red end point, and yellow "
    "cells marked with numbers 1, 2, and 3. An orange circular agent is positioned at the "
    "green start point. The agent can move to adjacent cells (up, down, left, right). "
    "Starting from the green start point, the agent must visit the numbered yellow cells in "
    "numerical order (1, then 2, then 3), taking the shortest path between each consecutive "
    "pair of numbered cells. The agent is allowed to pass through the red end point when "
    "visiting the numbered cells if needed. After visiting all numbered cells in sequence, "
    "the agent must reach the red end point, also following the shortest path."
)


def clip(params: dict, cid: str = "00000010") -> SourceClip:
    return SourceClip("G-13", cid, f"G-13_x/t/x_{cid}/ground_truth.mp4", V8, params)


def params(start, end, n1, n2, n3) -> dict:
    return {
        "start": start,
        "end": end,
        "number_positions": [
            {"number": 1, "position": n1},
            {"number": 2, "position": n2},
            {"number": 3, "position": n3},
        ],
    }


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_staged_clip_00000010() -> None:
    # Tracked: right 1, up 3 to "1"; down 6 (over "2" in turn) ... 17 moves, 88 frames.
    rec = adapters.build(clip(params([6, 3], [1, 7], [7, 0], [7, 4], [4, 6])))
    assert rec.frames == 88 and rec.answer["moves"] == 17
    assert rec.answer["route"][:5] == [[6, 3], [7, 3], [7, 2], [7, 1], [7, 0]]
    assert rec.answer["route"][8:12] == [[7, 4], [7, 5], [7, 6], [6, 6]]
    agent = rec.entity("agent")
    assert (agent.state(9)["x"], agent.state(9)["y"]) == grid.centre((6, 3))
    assert agent.state(10)["x"] == pytest.approx(grid.centre((6, 3))[0] + 25.5)
    assert (agent.state(77)["x"], agent.state(77)["y"]) == grid.centre((1, 7))


@pytest.mark.parametrize(
    ("moves", "frames", "hold", "k"),
    [(12, 80, 16, 4), (14, 76, 10, 4), (17, 88, 10, 4), (18, 74, 10, 3), (20, 80, 10, 3),
     (21, 80, 19, 2), (25, 80, 15, 2), (26, 72, 10, 2), (48, 116, 10, 2)],
)  # fmt: skip
def test_timing_formula_fitted_on_staged_clips(moves, frames, hold, k) -> None:
    assert g13.timing(moves) == (frames, hold, k)


def test_later_number_is_never_stepped_on_early() -> None:
    # "2" sits on the straight line start -> "1": the leg detours around it.
    rec = adapters.build(clip(params([0, 0], [9, 9], [4, 0], [2, 0], [5, 5])))
    route = [tuple(c) for c in rec.answer["route"]]
    first_two = route.index((2, 0))
    assert first_two > route.index((4, 0))
    assert "detour_leg" in rec.flags and rec.answer["detour_legs"] == [0]


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip(params([2, 3], [7, 8], [0, 0], [9, 0], [5, 5])))
    b = adapters.build(clip(params([2, 3], [7, 8], [0, 0], [9, 0], [6, 1])))
    assert a.entity("agent").state(0) == b.entity("agent").state(0)
    assert a.entity("number_1").state(0) == b.entity("number_1").state(0)


def test_prompt_rules_match_v8() -> None:
    out = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in out, old
        out = out.replace(old, new)
    for word in ("agent", "circular", "point", "yellow cells", "numbered cells"):
        assert word not in out
    assert "courier robot" in out and "numbered yellow pads" in out


def test_lattice_mapping_lands_on_binder_cell_centres() -> None:
    lat = 1024 / 1020
    assert "LATTICE = 1024 / 1020" in DESIGN.read_text()
    for i in range(10):
        assert abs(grid.centre((i, i))[0] * lat - (i + 0.5) * 102.4) < 1e-9
