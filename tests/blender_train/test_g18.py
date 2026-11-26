"""G-18 adapter and design invariants (grid shortest path, horizontal first)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import grid
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g18.py"
V8 = (
    "The scene shows a 10x10 grid with a start square (containing a circular agent) and an "
    "end square. Starting from the start square, the agent can move to adjacent cells (up, "
    "down, left, right). The goal is to move the agent to the end square along the shortest "
    "path, moving horizontally first and then vertically."
)


def clip(params: dict, prompt: str = V8) -> SourceClip:
    return SourceClip("G-18", "00000011", "G-18_x/t/x_00000011/ground_truth.mp4", prompt, params)


def params(start: list[int], end: list[int]) -> dict:
    return {
        "start": start,
        "end": end,
        "start_color": "#FF1493",
        "end_color": "#FFA500",
        "agent_color": "#00FF00",
    }


def design_constant(name: str):
    """A module-level constant of the design (it imports bpy, so it is parsed, not run)."""
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            expr = compile(ast.Expression(node.value), str(DESIGN), "eval")
            return eval(expr, {"__builtins__": {}})  # noqa: S307 - literals and arithmetic
    raise KeyError(name)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map`` (every rule must match)."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_clip_record() -> None:
    # Staged clip 00000011: start (4,4) -> end (6,7), 45 source frames.
    rec = adapters.build(clip(params([4, 4], [6, 7])))
    assert rec.frames == 45 and rec.fps == 16.0
    assert rec.answer["route"] == [[4, 4], [5, 4], [6, 4], [6, 5], [6, 6], [6, 7]]
    agent = rec.entity("agent")
    assert (agent.state(0)["x"], agent.state(0)["y"]) == grid.centre((4, 4))
    assert (agent.state(10)["x"], agent.state(10)["y"]) == grid.centre((4, 4))
    assert (agent.state(20)["x"], agent.state(20)["y"]) == grid.centre((6, 4))  # the corner
    assert (agent.state(35)["x"], agent.state(35)["y"]) == grid.centre((6, 7))
    assert rec.entity("start").color == (255, 20, 147)
    assert rec.flags == ["h_then_v_tiebreak"]


@pytest.mark.parametrize(
    ("start", "end", "moves"),
    [([0, 8], [0, 9], 1), ([9, 0], [3, 0], 6), ([4, 0], [9, 9], 14), ([0, 0], [9, 9], 18)],
)
def test_frames_formula_and_route_shape(start: list[int], end: list[int], moves: int) -> None:
    rec = adapters.build(clip(params(start, end)))
    route = rec.answer["route"]
    assert rec.answer["moves"] == moves and rec.frames == 20 + 5 * moves
    assert route[0] == start and route[-1] == end
    # Horizontal steps first: the row stays at start's until the column reaches end's.
    turn = next((i for i, c in enumerate(route) if c[0] == end[0]), 0)
    assert all(c[1] == start[1] for c in route[: turn + 1])
    assert all(c[0] == end[0] for c in route[turn:])
    assert ("h_then_v_tiebreak" in rec.flags) == (start[0] != end[0] and start[1] != end[1])


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip(params([2, 3], [7, 8])))
    b = adapters.build(clip(params([2, 3], [9, 1])))
    assert a.entity("agent").state(0) == b.entity("agent").state(0)
    assert a.entity("start").state(0) == b.entity("start").state(0)


def test_prompt_rules_match_v8_and_drop_abstract_nouns() -> None:
    out = phrase_map(V8, design_constant("PROMPT_RULES"))
    for word in ("agent", "square", "circular"):
        assert word not in out
    assert "START bay" in out and "DESTINATION bay" in out and "trolley" in out
    assert "moving horizontally first and then vertically" in out


def test_lattice_mapping_lands_on_builder_bay_centres() -> None:
    lat = design_constant("LATTICE")
    for i in range(10):
        c = grid.centre((i, i))[0]
        assert abs(c * lat - (i + 0.5) * 102.4) < 1e-9
