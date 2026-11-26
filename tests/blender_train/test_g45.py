"""G-45 record, route, timing, pickup, register and design-constant tests.

The two parameter sets are staged clips 00000082 (48 moves, one frame per cell) and
00000203 (26 moves, two frames per cell); the asserted frame numbers were measured on their
source videos (``scripts/blender_train/g45_measure.py``).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g45
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g45.py"
V8 = (
    "The scene shows a maze with a green circular agent, colored diamond-shaped keys, and "
    "colored hollow rectangular doors. Find the {c} key and then navigate to the matching "
    "{c} door, showing the complete movement process step by step."
)
GRID_82 = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1],
    [1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1],
    [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 1],
    [1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1],
    [1, 0, 0, 0, 1, 0, 1, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1],
    [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
]
GRID_203 = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1, 0, 1, 0, 1, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1],
    [1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 1],
    [1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
]
R, B, Y = [255, 0, 0], [0, 0, 255], [255, 255, 0]
P82 = {
    "style": "grid", "agent_start_position": [1, 1], "width": 13, "height": 13,
    "keys": [{"pos": [11, 1], "color": R}, {"pos": [7, 3], "color": B},
             {"pos": [1, 11], "color": Y}],
    "doors": [{"pos": [11, 9], "color": R}, {"pos": [5, 7], "color": B},
              {"pos": [11, 3], "color": Y}],
    "target_color": Y, "grid": GRID_82,
}  # fmt: skip
P203 = {
    "style": "grid", "agent_start_position": [1, 1], "width": 13, "height": 13,
    "keys": [{"pos": [1, 7], "color": R}, {"pos": [5, 9], "color": B},
             {"pos": [11, 4], "color": Y}],
    "doors": [{"pos": [7, 7], "color": R}, {"pos": [7, 5], "color": B},
              {"pos": [7, 9], "color": Y}],
    "target_color": Y, "grid": GRID_203,
}  # fmt: skip


def clip(params: dict, cid: str, colour: str = "Yellow") -> SourceClip:
    return SourceClip("G-45", cid, f"G-45_x/t/x_{cid}/ground_truth.mp4",
                      V8.format(c=colour), params)  # fmt: skip


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_mazes_are_trees() -> None:
    assert g45.is_tree(GRID_82) and g45.is_tree(GRID_203)


def test_fast_route_timing_and_pickup_match_source_82() -> None:
    rec = adapters.build(clip(P82, "00000082"))
    assert rec.answer["moves"] == 48 and rec.answer["frames_per_cell"] == 1
    assert rec.frames == 51 and rec.fps == 10.0
    agent = rec.entity("agent")
    c = g45.CELL
    # two start holds, then cell midpoints: frame 2 is half a cell right of the start
    assert agent.track[0] == agent.track[1]
    assert abs(agent.track[2]["x"] - 2.0 * c) < 0.01 and abs(agent.track[2]["y"] - 1.5 * c) < 0.01
    # measured: the key at (row 1, col 11) is gone from frame 20 (agent half a cell past it)
    assert rec.answer["key_index"] == 18 and rec.answer["pickup_frame"] == 20
    key = rec.entity("key_yellow")
    assert key.role == "task" and key.track[19]["visible"] and not key.track[20]["visible"]
    # last frame on the door cell (row 11, col 3)
    last = agent.track[-1]
    assert abs(last["x"] - 3.5 * c) < 0.01 and abs(last["y"] - 11.5 * c) < 0.01
    assert [e["frame"] for e in rec.events] == [2, 20, 50]


def test_slow_route_timing_and_pickup_match_source_203() -> None:
    rec = adapters.build(clip(P203, "00000203"))
    assert rec.answer["moves"] == 26 and rec.answer["frames_per_cell"] == 2
    assert rec.frames == 55
    ss = g45.arc_lengths(26)
    assert ss[:4] == [0.0, 0.0, 0.5, 1.0] and ss[-2:] == [26.0, 26.0]
    s_key = rec.answer["key_index"]
    pf = rec.answer["pickup_frame"]
    assert ss[pf] == s_key and ss[pf - 1] == s_key - 0.5  # gone when the agent stands on it


def test_split_between_43_and_44_moves() -> None:
    assert g45.frames_per_cell(43) == 2 and g45.frames_per_cell(44) == 1
    assert len(g45.arc_lengths(43)) == 89 and len(g45.arc_lengths(44)) == 47


def test_entities_draw_order_and_raster() -> None:
    rec = adapters.build(clip(P82, "00000082"))
    kinds = [e.kind for e in rec.entities]
    assert kinds[-1] == "agent" and kinds.index("door") < kinds.index("key")
    assert sum(k == "key" for k in kinds) == 3 and sum(k == "door" for k in kinds) == 3
    im = render(rec, 0)
    assert im.getpixel((118, 118)) == g45.AGENT  # agent at (row 1, col 1)
    assert im.getpixel((5, 5)) == g45.WALL
    assert im.getpixel((905, 118)) == (255, 255, 0)  # yellow key
    assert im.getpixel((275, 905)) == g45.BACKGROUND  # inside the hollow yellow door
    assert render(rec, rec.frames - 1).getpixel((905, 118)) == g45.BACKGROUND  # key gone


def test_register_and_g1_record() -> None:
    reg = g45.register()
    assert reg == {"00000170": "00000177", "00002060": "00002067",
                   "00006033": "00006039", "00008091": "00008097"}  # fmt: skip
    rec = adapters.build(clip(P82, "00000170", "Yellow"))
    assert "source_video_other_instance" in rec.flags
    assert adapters.build(clip(P82, "00000082")).flags == []


def test_prompt_rules_match_every_colour() -> None:
    rules = design_constant("PROMPT_RULES")
    for colour in ("Red", "Blue", "Yellow"):
        text = V8.format(c=colour)
        for old, new in rules:
            assert old in text
            text = text.replace(old, new)
        assert text == (
            "The scene shows a maze with a green round robot, colored diamond-shaped key tags, "
            f"and colored hollow square door frames. Find the {colour} key tag and then navigate "
            f"to the matching {colour} door frame, showing the complete movement process step by "
            "step."
        )


def test_design_clearances() -> None:
    outer, rail = design_constant("DOOR_OUTER"), design_constant("DOOR_RAIL")
    robot_r, lift = design_constant("ROBOT_R"), design_constant("ROBOT_LIFT")
    bumper = robot_r - 0.004 + 0.022  # bumper torus outer radius
    assert outer - 2 * rail > 2 * bumper  # robot fits through a door frame
    assert 0.03 + lift > 0.052  # skirt clears a key tag's grommet (top 0.052)
    data = json.loads(g45.REGISTER.read_text())
    assert data["family"] == "G-45"
