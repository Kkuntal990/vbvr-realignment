"""G-31 adapter and design invariants (directed graph, minimum-step route replay)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters.g31 import bfs_route, count_shortest, frame_count
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g31.py"
V8 = (
    "The scene shows a network of nodes connected by directed edges (edges with arrows "
    "indicating direction) with a green starting node, a red ending node, and a blue triangular "
    "agent positioned at the green starting node. The agent can only move along edges in the "
    "direction they point, moving from one node to an adjacent node each step. Move the blue "
    "triangular agent from the green starting node to the red ending node along the path with "
    "the minimum number of steps."
)
# Staged clip 00000060 (tracked: start (865, 390) -> (163, 401) -> (421, 534)).
P60 = {
    "num_nodes": 7,
    "positions": [[421, 534], [160, 711], [865, 390], [437, 846], [163, 401], [844, 751],
                  [668, 611]],
    "edges": [[0, 1], [1, 2], [1, 3], [2, 4], [2, 5], [2, 6], [1, 4], [4, 0], [5, 1]],
    "start_node": 2,
    "end_node": 0,
    "shortest_path": [2, 4, 0],
}  # fmt: skip


def clip(params: dict, cid: str = "00000060") -> SourceClip:
    return SourceClip("G-31", cid, f"G-31_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_frame_count_formula() -> None:
    # 200/200 staged clips: 2 moves -> 30, 3 -> 40, 4 -> 50, 5 -> 60, 6 -> 70 frames.
    assert [frame_count(m) for m in (2, 3, 4, 5, 6)] == [30, 40, 50, 60, 70]


def test_staged_clip_track() -> None:
    rec = adapters.build(clip(P60))
    assert rec.frames == 30 and rec.fps == 10.0
    a = rec.entity("agent")
    assert a.state(0) == a.state(5) == {"x": 865.0, "y": 390.0}
    # Tracked blue centroid x: 787.2 on frame 6, 163.1 on frames 14-15, 421.0 from 24.
    assert a.state(6)["x"] == pytest.approx(865 + (163 - 865) / 9, abs=0.01)
    assert a.state(14) == a.state(15) == {"x": 163.0, "y": 401.0}
    assert a.state(16)["x"] == pytest.approx(163 + (421 - 163) / 9, abs=0.01)
    assert a.state(24) == a.state(29) == {"x": 421.0, "y": 534.0}
    assert rec.answer == {"route": [2, 4, 0], "moves": 2}
    assert [e["frame"] for e in rec.events] == [5, 14, 24]
    assert rec.flags == []


def test_bfs_tie_break_follows_edge_order() -> None:
    # Two 2-step routes 0->1->3 and 0->2->3: the generator keeps the first edge listed.
    assert bfs_route(4, [(0, 1), (0, 2), (1, 3), (2, 3)], 0, 3) == [0, 1, 3]
    assert bfs_route(4, [(0, 2), (0, 1), (1, 3), (2, 3)], 0, 3) == [0, 2, 3]
    assert count_shortest(4, [(0, 1), (0, 2), (1, 3), (2, 3)], 0, 3) == 2


def test_not_minimum_source_route_is_resolved() -> None:
    # 00002892-style defect: the recorded route takes 2 steps although 0->2 exists.
    p = dict(P60, num_nodes=3, positions=[[200, 200], [500, 800], [800, 200]],
             edges=[[0, 1], [1, 2], [0, 2]], start_node=0, end_node=2,
             shortest_path=[0, 1, 2])  # fmt: skip
    rec = adapters.build(clip(p, "00002892"))
    assert rec.answer["route"] == [0, 2] and rec.frames == 20
    assert "resolved_not_minimum" in rec.flags


def test_record_rasterises_source_colours() -> None:
    rec = adapters.build(clip(P60))
    im = render(rec, 0)
    assert im.getpixel((865, 360)) == (0, 126, 0)  # start disc above the agent
    assert im.getpixel((865, 395)) == (0, 0, 250)  # agent
    assert im.getpixel((421, 534)) == (250, 0, 0)  # goal disc
    assert im.getpixel((160, 711)) == (251, 253, 250)  # plain node interior = background


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    for word in ("node", "edge", "agent", "triangular"):
        assert word not in text
