"""G-12 record, route, timing, pickup, defect and design-constant tests.

Clip 00000002 (staged under ``outputs/omni-train/train-r1/source``): 17 moves, 88 frames,
star rewards; the frame numbers below were checked against its source video by gate G1.
"""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g12
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g12.py"
V8 = (
    "The scene shows a 10x10 grid with a green start point, a red end point, and {n} reward "
    "items scattered across it. A circular agent starts at the green start point and can move "
    "to adjacent cells (up, down, left, right). The agent collects a reward by moving to its "
    "cell, and once collected, the reward disappears. Find the shortest path that collects all "
    "{n} rewards before reaching the red end point, moving horizontally first and then "
    "vertically between consecutive targets."
)
P2 = {
    "start": [1, 2], "end": [7, 9], "shape": "star", "reward_order": [0, 1, 3, 2],
    "rewards": [{"id": 0, "position": [0, 2], "color": [255, 255, 200]},
                {"id": 1, "position": [5, 5], "color": [200, 255, 255]},
                {"id": 2, "position": [8, 5], "color": [180, 100, 255]},
                {"id": 3, "position": [6, 5], "color": [180, 180, 255]}],
}  # fmt: skip


def clip(params: dict, cid: str = "00000002") -> SourceClip:
    n = len(params["rewards"])
    return SourceClip("G-12", cid, f"G-12_x/t/x_{cid}/ground_truth.mp4", V8.format(n=n), params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_route_is_horizontal_first_per_leg() -> None:
    rec = adapters.build(clip(P2))
    route = [tuple(c) for c in rec.answer["route"]]
    assert route[:3] == [(1, 2), (0, 2), (0, 3)]  # leg 1 vertical only, leg 2 starts sideways
    assert route[1:9] == [(0, 2), (0, 3), (0, 4), (0, 5), (1, 5), (2, 5), (3, 5), (4, 5)]
    assert route[-6:] == [(8, 5), (8, 6), (8, 7), (8, 8), (8, 9), (7, 9)]
    assert rec.answer["moves"] == 17


def test_timing_formula() -> None:
    assert g12.timing(17) == (10, 4)  # 88 frames (00000002)
    assert g12.timing(16) == (16, 4)  # 84 < 86.4 -> hold (96 - 64) // 2
    assert g12.timing(21) == (10, 4)  # 104 <= 105.6
    assert g12.timing(22) == (15, 3)  # 108 > 105.6 -> 76 // 22 = 3; 86 < 86.4 -> hold 15
    assert g12.timing(30) == (18, 2)  # 80 < 86.4 -> hold 18
    assert g12.timing(37) == (10, 2)  # 94
    rec = adapters.build(clip(P2))
    assert rec.frames == 88 and rec.fps == 16.0


def test_agent_track_and_pickups() -> None:
    rec = adapters.build(clip(P2))
    agent = rec.entity("agent")
    assert all(agent.track[f] == {"x": 255.0, "y": 153.0} for f in range(10))
    # first step (up to row 0) over frames 10..13: int() interpolation of the generator
    assert [agent.track[f]["y"] for f in range(10, 14)] == [127.0, 102.0, 76.0, 51.0]
    # reward 0 at (0, 2) vanishes on the arrival frame
    r0 = rec.entity("reward_0")
    assert r0.track[12]["visible"] and not r0.track[13]["visible"]
    assert rec.answer["collected_order"] == [0, 1, 3, 2]
    assert rec.answer["pickup_frames"]["0"] == 13
    assert agent.track[-1] == {"x": 969.0, "y": 765.0}  # end cell (7, 9)
    assert [e["frame"] for e in rec.events][0] == 10 and rec.events[-1]["frame"] == 77


def test_raster_draws_source_layout() -> None:
    rec = adapters.build(clip(P2))
    im = render(rec, 0)
    assert im.getpixel((255, 153)) == g12.AGENT
    assert im.getpixel((220, 120)) == g12.START  # start cell corner region
    assert im.getpixel((940, 740)) == g12.END
    assert render(rec, rec.frames - 1).getpixel((255, 51)) == g12.BACKGROUND  # reward 0 gone


def test_defect_flags() -> None:
    crossing = {"start": [0, 0], "end": [0, 3], "shape": "circle", "reward_order": [0],
                "rewards": [{"id": 0, "position": [0, 5], "color": [200, 200, 200]}]}  # fmt: skip
    assert g12.defects(crossing) == ["crosses_end_early"]
    early = {"start": [0, 0], "end": [9, 9], "shape": "circle", "reward_order": [1, 0],
             "rewards": [{"id": 0, "position": [0, 2], "color": [200, 200, 200]},
                         {"id": 1, "position": [0, 4], "color": [200, 200, 200]}]}  # fmt: skip
    assert g12.defects(early) == ["collects_out_of_order"]
    rec = adapters.build(clip(early, "00000099"))
    assert rec.answer["collected_order"] == [0, 1]
    assert g12.defects(P2) == []


def test_prompt_rules_match_both_reward_counts() -> None:
    rules = design_constant("PROMPT_RULES")
    for n in (3, 4):
        text = V8.format(n=n)
        for old, new in rules:
            assert old in text
            text = text.replace(old, new)
        assert "reward" not in text and "agent" not in text and "cell" not in text
        assert text.startswith(
            f"The scene shows a 10x10 grid of interlocking floor tiles with a green start tile, "
            f"a red end tile, and {n} dropped steel parts scattered across it."
        )
        assert text.endswith("moving horizontally first and then vertically between "
                             "consecutive targets.")  # fmt: skip


def test_design_clearances() -> None:
    half = design_constant("PART_HALF")
    robot_r = design_constant("ROBOT_R")
    skirt = design_constant("SKIRT_Z")
    wheel_y = design_constant("WHEEL_Y")
    assert half + 0.015 < wheel_y - 0.02  # parts pass between the wheels and casters
    assert (0.14**2 + wheel_y**2) ** 0.5 + 0.02 < robot_r  # casters inside the skirt
    assert skirt > 0.065  # skirt clears the tallest part (welded nut top 0.062)
    assert 0.44 * 2**0.5 > robot_r + 0.03  # a tile corner is always uncovered
    assert robot_r < 1 - half  # passing an adjacent lane never reaches a part
