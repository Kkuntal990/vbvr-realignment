"""G-44 adapter, layout planner and design invariants (tree route, stop-motion jumps)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g44
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g44.py"
V8 = (
    "The scene shows a yellow smiley agent positioned at the green starting node. The agent "
    "can move along edges, visiting one node per step. Move the yellow smiley agent from the "
    "green starting node to the red ending node, showing the complete movement process step "
    "by step."
)
# Staged clip 00000042 (tracked: 0 -> 1 -> 5 -> 8 -> 12 -> 14, jumps on frames 6, 12, ...).
P42 = {
    "nodes": [
        {"id": 0, "level": 0, "center": [512.0, 312.816161]},
        {"id": 1, "level": 1, "center": [358.841836, 375.616082]},
        {"id": 2, "level": 1, "center": [444.238473, 375.616082]},
        {"id": 3, "level": 1, "center": [614.00046, 375.616082]},
        {"id": 4, "level": 1, "center": [882.930669, 375.616082]},
        {"id": 5, "level": 2, "center": [533.300452, 459.482084]},
        {"id": 6, "level": 2, "center": [725.093005, 459.482084]},
        {"id": 7, "level": 3, "center": [149.803142, 597.8592]},
        {"id": 8, "level": 3, "center": [358.423675, 597.8592]},
        {"id": 9, "level": 3, "center": [550.454541, 597.8592]},
        {"id": 10, "level": 3, "center": [824.658934, 597.8592]},
        {"id": 11, "level": 4, "center": [558.284815, 749.168776]},
        {"id": 12, "level": 4, "center": [736.345756, 749.168776]},
        {"id": 13, "level": 5, "center": [328.533753, 855.002998]},
        {"id": 14, "level": 5, "center": [527.895192, 855.002998]},
    ],
    "edges": [[0, 1], [0, 2], [0, 3], [0, 4], [1, 5], [2, 6], [5, 7], [5, 8], [6, 9], [6, 10],
              [7, 11], [8, 12], [11, 13], [12, 14]],
    "start_id": 0,
    "end_id": 14,
}  # fmt: skip


def clip(params: dict = P42, cid: str = "00000042") -> SourceClip:
    return SourceClip("G-44", cid, f"G-44_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_frame_count_formula() -> None:
    # 200/200 staged clips: 4 moves -> 30, 5 -> 36, 6 -> 42 frames.
    assert [g44.frame_count(m) for m in (4, 5, 6)] == [30, 36, 42]


def test_tree_path_and_stop_motion_track() -> None:
    rec = adapters.build(clip())
    assert rec.answer == {"route": [0, 1, 5, 8, 12, 14], "moves": 5}
    assert rec.frames == 36 and rec.fps == 16.0
    a = rec.entity("agent")
    # Tracked yellow centroid: (512.0, 274.6) on frames 0-5, (357.9, 337.6) on 6-11.
    assert a.state(5) == {"x": 512.0, "y": 274.82}
    assert a.state(6) == {"x": 358.84, "y": 337.62}
    assert a.state(35)["x"] == pytest.approx(527.9, abs=0.01)
    assert [e["frame"] for e in rec.events] == [6, 12, 18, 24, 30]


def test_record_rasterises_source_colours() -> None:
    rec = adapters.build(clip())
    im = render(rec, 0)
    assert im.getpixel((512, 313)) == g44.START
    assert im.getpixel((528, 855)) == g44.END
    assert im.getpixel((444, 376)) == g44.PLAIN
    assert im.getpixel((512, 275 - 20)) == g44.AGENT  # upper face, clear of the eyes


def test_tree_path_rejects_non_tree() -> None:
    with pytest.raises(ValueError):
        g44.tree_path([(0, 1), (2, 1)], 0, 1)


def test_tube_plan_routes_round_a_foreign_dock() -> None:
    # A three-level chain whose straight tube 0 -> 2 would pass right behind dock 1.
    scene = {
        "nodes": {"0": [300.0, 200.0], "1": [500.0, 260.0], "2": [700.0, 320.0]},
        "edges": [[0, 2], [0, 1]],
        "start_node": 0,
        "end_node": 2,
    }
    tubes, problems = g44.tube_plan(scene)
    assert problems == []
    assert len(tubes[(0, 2)]) > 2  # detoured
    r = g44.dock_rect(scene, 1, g44.TUBE_R)
    assert not g44._hits(tubes[(0, 2)], {1: r})


def test_ports_separate_a_tight_fan() -> None:
    scene = {
        "nodes": {"0": [500.0, 200.0], "1": [200.0, 260.0], "2": [210.0, 300.0]},
        "edges": [[0, 1], [0, 2]],
        "start_node": 0,
        "end_node": 2,
    }
    p = g44.ports(scene)
    assert p[(0, 1)] != p[(0, 2)]
    _, problems = g44.tube_plan(scene)
    assert problems == []


def test_props_stay_clear_of_docks_and_tubes() -> None:
    rec = adapters.build(clip())
    tubes, problems = g44.tube_plan(rec.scene)
    assert problems == []
    spots = g44.prop_spots(rec.scene, tubes)
    assert len(spots) >= 3
    for name, (x, y) in spots.items():
        w, h = g44.PROP_SIZES[name]
        for k in rec.scene["nodes"]:
            x0, y0, x1, y1 = g44.dock_rect(rec.scene, int(k))
            assert x + w / 2 < x0 or x - w / 2 > x1 or y + h / 2 < y0 or y - h / 2 > y1


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    for word in ("node", "edge", "agent", "smiley"):
        assert word not in text
