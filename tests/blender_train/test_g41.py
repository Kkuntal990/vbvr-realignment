"""G-41 adapter and design invariants (4 x 4 highest-cost path, pawn jumps cell to cell)."""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g41
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g41.py"
V8 = (
    "The scene shows a 4x4 grid with cost values displayed in each cell, a green start cell "
    "(containing a yellow Pac-Man agent) at the top-left, and a red goal cell at the "
    "bottom-right. Starting from the green start cell, the agent can move to adjacent cells "
    "(up, down, left, right) one step at a time, without visiting any cell more than once. "
    "Move the agent to the red goal cell along the path with the highest total cost (the sum "
    "of all cost values of cells visited along the path), showing the complete movement "
    "process step by step."
)
# Staged clip 00000003.
GRID = [[30, 40, 50, 50], [40, 40, 30, 50], [30, 10, 50, 10], [10, 10, 40, 20]]
PATH = [[0, 0], [1, 0], [2, 0], [3, 0], [3, 1], [2, 1], [1, 1], [0, 1], [0, 2], [0, 3],
        [1, 3], [1, 2], [2, 2], [3, 2], [3, 3]]  # fmt: skip


def clip(grid: list = GRID, path: list = PATH) -> SourceClip:
    return SourceClip("G-41", "00000003", "G-41_x/t/x_00000003/ground_truth.mp4", V8,
                      {"grid": grid, "path": path})  # fmt: skip


def test_staged_clip_record() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 91 and rec.fps == 16.0
    agent = rec.entity("agent")
    # [row, col]: path[1] = [1, 0] is one cell DOWN (tracked: y 148 -> 404 on frame 13).
    assert (agent.state(12)["x"], agent.state(12)["y"]) == (128.0, 148.0)
    assert (agent.state(13)["x"], agent.state(13)["y"]) == (128.0, 404.0)
    assert agent.state(17)["cell"] == [1, 0] and agent.state(18)["cell"] == [2, 0]
    assert agent.state(77)["cell"] == [3, 2] and agent.state(78)["cell"] == [3, 3]
    assert rec.answer["cost"] == rec.answer["max_cost"] == 500
    assert rec.answer["tied_paths"] == 12 and rec.flags == ["tied_maximum_paths"]


def test_cost_glyphs_follow_row_col() -> None:
    rec = adapters.build(clip())
    for e in rec.entities:
        if e.kind == "cost_glyph":
            r, c = e.attrs["cell"]
            assert e.attrs["value"] == GRID[r][c]
            assert (e.state(0)["x"], e.state(0)["y"]) == (128 + 256 * c, 128 + 256 * r)


def test_simple_paths_and_answer_blind_first_frame() -> None:
    assert len(g41.simple_paths()) == 184
    other = [[0, 0], [0, 1], [0, 2], [0, 3], [1, 3], [1, 2], [1, 1], [1, 0], [2, 0], [3, 0],
             [3, 1], [2, 1], [2, 2], [2, 3], [3, 3]]  # fmt: skip
    a, b = adapters.build(clip()), adapters.build(clip(path=other))
    assert a.entity("agent").state(0) == b.entity("agent").state(0)
    assert a.entity("agent").state(13) != b.entity("agent").state(13)


def test_prompt_rules_match_v8() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PROMPT_RULES"
    )  # fmt: skip
    out = V8
    for old, new in rules:
        assert old in out, old
        out = out.replace(old, new)
    for word in ("agent", "Pac-Man", "cell"):
        assert word not in out
    assert "yellow pawn" in out and "START tile" in out and "GOAL tile" in out
