"""G-46 record, route, timing, pickup and design-constant tests.

Staged clips (``outputs/omni-train/train-r1/source/G-46``): 00004623 (6 + 6 moves, two frames
per cell, 28 frames) and 00006715 (23 + 48 moves, one frame per cell, 75 frames). The
schedules below are the agent centroids tracked on their source videos.
"""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g45, g46
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g46.py"
V8 = (
    "In the maze, the agent is the green circle. First move the agent to collect the key "
    "(diamond shape), then move the agent to the door (hollow rectangle). Use the shortest "
    "path for each movement. Show the complete movement step by step."
)
GRID_4623 = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    [1, 0, 0, 0, 1, 0, 1, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
]
P4623 = {
    "style": "grid", "agent_start_position": [9, 9], "width": 13, "height": 13,
    "key": {"pos": [9, 7], "color": [0, 255, 255]},
    "door": {"pos": [5, 9], "color": [255, 128, 0]}, "grid": GRID_4623,
}  # fmt: skip


def clip(params: dict, cid: str = "00004623") -> SourceClip:
    return SourceClip("G-46", cid, f"G-46_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_slow_schedule_matches_source_4623() -> None:
    ss, gone = g46.schedule(6, 6)
    assert len(ss) == 28 and gone == 14
    assert ss[:4] == [0.0, 0.0, 0.5, 1.0]
    assert ss[13] == 6.0 and ss[14] == ss[15] == 6.0 and ss[16] == 6.5 and ss[-1] == 12.0


def test_fast_schedule_matches_source_6715() -> None:
    ss, gone = g46.schedule(23, 48)
    assert len(ss) == 75 and gone == 25
    assert ss[2] == 0.5 and ss[3] == 1.5 and ss[24] == 22.5
    assert ss[25] == ss[26] == 23.0 and ss[27] == 24.0 and ss[-1] == 71.0


def test_frames_per_cell_split() -> None:
    # measured: 69 moves -> 142 frames (00001785), 70 moves -> 74 frames (00000435)
    assert g46.frames_per_cell(69) == 2 and g46.frames_per_cell(70) == 1


def test_record_4623() -> None:
    rec = adapters.build(clip(P4623))
    assert rec.frames == 28 and rec.fps == 16.0
    assert rec.answer["moves_to_key"] == 6 and rec.answer["moves_to_door"] == 6
    route = [tuple(c) for c in rec.answer["route"]]
    assert route[:7] == [(9, 9), (10, 9), (11, 9), (11, 8), (11, 7), (10, 7), (9, 7)]
    assert route[-1] == (5, 9)
    key = rec.entity("key")
    assert key.track[13]["visible"] and not key.track[14]["visible"]
    agent = rec.entity("agent")
    x, y = g45.centre((9, 7))
    assert abs(agent.track[13]["x"] - x) < 0.01 and abs(agent.track[13]["y"] - y) < 0.01
    assert rec.scene["key_colour"] == "cyan" and rec.scene["door_colour"] == "orange"
    assert [e["type"] for e in rec.events] == ["move_start", "pickup", "arrive"]
    assert rec.flags == []


def test_raster_4623() -> None:
    rec = adapters.build(clip(P4623))
    im = render(rec, 0)
    assert im.getpixel(tuple(int(v) for v in g45.centre((9, 9)))) == g45.AGENT
    assert im.getpixel(tuple(int(v) for v in g45.centre((9, 7)))) == (0, 255, 255)
    assert im.getpixel(tuple(int(v) for v in g45.centre((5, 9)))) == g45.BACKGROUND  # hollow
    assert im.getpixel((5, 5)) == g45.WALL


def test_prompt_rules() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert text == (
        "In the archive maze, the agent is the green round robot. First move the robot to "
        "collect the key (diamond-shaped key head), then move the robot to the door (open "
        "doorway frame). Use the shortest path for each movement. Show the complete movement "
        "step by step."
    )


def test_design_clearances() -> None:
    outer, rail = design_constant("DOOR_OUTER"), design_constant("DOOR_RAIL")
    robot_r, skirt = design_constant("ROBOT_R"), design_constant("SKIRT_Z")
    assert outer - 2 * rail > 2 * robot_r + 0.04  # robot fits through the doorway
    assert outer / 2 + 0.012 + 0.022 < 0.5  # open leaf stands between frame and cabinet
    assert skirt > design_constant("KEY_T") + 0.01  # skirt clears the lying key
    assert design_constant("PAINT").keys() >= set(g46.COLOR_NAMES.values()) | {"green"}
