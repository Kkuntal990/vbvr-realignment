"""G-16 adapter and design invariants ([row, col] parameters, last minimal order)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g16, grid
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g16.py"
V8 = (
    "The scene shows a 10x10 grid with a green start square (containing an orange circular "
    "agent), a red end square, and multiple rectangular blocks. Starting from the green start "
    "square, the agent can move to adjacent cells (up, down, left, right). The goal is to move "
    "the agent to the red end square along the shortest path that passes through all colored "
    "blocks (the agent must visit every colored block before reaching the red end square)."
)
PINK, PURPLE, YELLOW = ([255, 192, 203], "pink"), ([128, 0, 128], "purple"), ([255, 255, 0],
                                                                              "yellow")  # fmt: skip


def clip(params: dict, cid: str = "00000001") -> SourceClip:
    return SourceClip("G-16", cid, f"G-16_x/t/x_{cid}/ground_truth.mp4", V8, params)


def blocks(*items) -> list[dict]:
    return [{"order": o, "position": pos, "color": c[0], "color_name": c[1]} for o, pos, c in items]


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_staged_clip_00000001_row_col_convention() -> None:
    p = {
        "start": [9, 0],
        "end": [2, 0],
        "blocks": blocks((1, [8, 9], PURPLE), (2, [6, 2], PURPLE), (3, [0, 3], PINK)),
    }
    rec = adapters.build(clip(p))
    # [row, col]: the start is the bottom-left cell, the end two rows from the top.
    assert rec.scene["start"] == [0, 9] and rec.scene["end"] == [0, 2]
    assert rec.answer["moves"] == 31 and rec.frames == 16 + 4 * 31 == 140
    agent = rec.entity("agent")
    assert (agent.state(8)["x"], agent.state(8)["y"]) == grid.centre((0, 9))
    assert (agent.state(rec.frames - 1)["x"], agent.state(rec.frames - 1)["y"]) == grid.centre(
        (0, 2)
    )
    assert rec.entity("block_2").color == (255, 192, 203)


def test_ties_take_the_last_minimal_permutation_not_the_order_field() -> None:
    # Staged clip 00000064 (tracked): order field visits (4,6),(4,1),(3,0) in [x, y]; both
    # that and (4,6),(3,0),(4,1) are 21 long, and the video takes the latter.
    p = {
        "start": [7, 9],
        "end": [4, 7],
        "blocks": blocks((1, [6, 4], PINK), (2, [1, 4], PURPLE), (3, [0, 3], YELLOW)),
    }
    rec = adapters.build(clip(p, "00000064"))
    assert rec.answer["visit_order"] == [[4, 6], [3, 0], [4, 1]]
    assert "order_field_differs" in rec.flags
    assert rec.answer["route"][6:9] == [[4, 6], [3, 6], [3, 5]]


def test_end_cell_is_avoided_before_the_last_leg() -> None:
    # The end lies on the straight row between start and the only block.
    p = {"start": [0, 0], "end": [0, 4], "blocks": blocks((1, [0, 8], PINK), (2, [0, 9], PINK))}
    rec = adapters.build(clip(p))
    route = [tuple(c) for c in rec.answer["route"]]
    assert route.index((4, 0)) == len(route) - 1 or (4, 0) not in route[:-1]
    assert "detour_leg" in rec.flags and "crosses_end_early" not in rec.flags


def test_shared_cell_drawn_once() -> None:
    p = {
        "start": [0, 0],
        "end": [9, 9],
        "blocks": blocks((1, [5, 5], PINK), (2, [5, 5], PINK), (3, [2, 7], YELLOW)),
    }
    rec = adapters.build(clip(p))
    assert len([e for e in rec.entities if e.kind == "block"]) == 2
    assert "shared_block_cell" in rec.flags


@pytest.mark.parametrize("moves", [9, 21, 34])
def test_frames_formula(moves: int) -> None:
    assert g16.HOLD_IN + g16.PER_CELL * moves + g16.HOLD_OUT == 16 + 4 * moves


def test_prompt_rules_match_v8() -> None:
    out = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in out, old
        out = out.replace(old, new)
    for word in ("agent", "circular", "block"):
        assert word not in out
    assert "warehouse robot" in out and "painted" in out
