"""O-36 grid-shift record, convention and prompt-rule tests."""

from __future__ import annotations

import ast
import copy
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o36
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/o36.py"
SOURCE = ROOT / "outputs/omni-train/train-r1/source/O-36"
V8 = (
    "The scene displays a 7x7 grid containing 17 square blocks. Move every block rightward by "
    "precisely 3 steps. All blocks move together at the same time, and each block must stay "
    "within the grid's boundaries."
)
# Staged clip 00000028 (7x7, right 3, brown).
INITIAL = [[2, 3], [6, 2], [2, 1], [5, 3], [2, 2], [1, 1], [1, 3], [4, 2], [0, 3], [3, 2],
           [4, 1], [3, 1], [0, 1], [6, 3], [3, 0], [0, 2], [4, 3]]  # fmt: skip
PARAMS = {
    "grid_size": 7,
    "direction": "right",
    "steps": 3,
    "color": [165, 42, 42],
    "color_name": "brown",
    "initial_positions": INITIAL,
    "final_positions": [[r, c + 3] for r, c in INITIAL],
}


def clip(params: dict = PARAMS) -> SourceClip:
    v = "O-36_grid_shift_data-generator/grid_shift_task/grid_shift_00000028/ground_truth.mp4"
    return SourceClip("O-36", "00000028", v, V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_record_geometry_and_timing() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 35 and rec.fps == 16.0
    blocks = [e for e in rec.entities if e.kind == "block"]
    assert len(blocks) == 17
    cell = 1024 / 7
    b0 = blocks[0]  # [row 2, col 3]
    assert b0.geom.params["w"] == pytest.approx(0.85 * cell)
    assert b0.track[0]["x"] == pytest.approx(3.5 * cell - 0.5, abs=0.01)
    assert b0.track[0]["y"] == pytest.approx(2.5 * cell - 0.5, abs=0.01)
    xs = [s["x"] for s in b0.track]
    assert xs[: o36.MOVE_START + 1] == [xs[0]] * (o36.MOVE_START + 1)
    assert xs[o36.MOVE_END :] == [xs[-1]] * (35 - o36.MOVE_END)
    # Measured 18.29 px/frame for 3 cells of 146.3 px over 24 frames.
    assert xs[6] - xs[5] == pytest.approx(3 * cell / 24, abs=0.02)
    assert xs[-1] - xs[0] == pytest.approx(3 * cell, abs=0.02)
    assert rec.scene["g1_recolor_corner"] is True


def test_rejects_inconsistent_final_positions() -> None:
    bad = copy.deepcopy(PARAMS)
    bad["final_positions"][0] = [2, 5]
    with pytest.raises(ValueError):
        adapters.build(clip(bad))


def test_purple_grey_flag() -> None:
    p = dict(PARAMS, color=[108, 117, 125], color_name="purple")
    assert adapters.build(clip(p)).flags == ["color_name_purple_is_grey"]


@pytest.mark.skipif(not (SOURCE / "00000028").exists(), reason="staged source not present")
def test_row_col_convention_asserted_against_source() -> None:
    video = SOURCE / "00000028" / "ground_truth.mp4"
    assert check_clip(adapters.build(clip()), video).passed
    swapped = copy.deepcopy(PARAMS)
    swapped["initial_positions"] = [[c, r] for r, c in INITIAL]
    swapped["direction"] = "down"
    swapped["final_positions"] = [[c + 3, r] for r, c in INITIAL]
    assert not check_clip(adapters.build(clip(swapped)), video).passed


@pytest.mark.parametrize(
    "prompt",
    [
        V8,
        "The scene shows a 4x4 grid with 2 square blocks. All blocks must move simultaneously "
        "upward by exactly 1 step. All blocks must remain within the grid boundaries throughout "
        "the movement.",
        "In the scene, there is a 12x12 grid with 51 square blocks. Translate all blocks leftward "
        "by exactly 2 steps, moving simultaneously and uniformly. All blocks must remain "
        "completely within the grid boundaries.",
    ],
)
def test_prompt_rules_match_every_template(prompt: str) -> None:
    text = prompt
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert "block" not in text and "crate" in text
