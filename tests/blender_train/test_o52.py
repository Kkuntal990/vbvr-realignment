"""O-52 traffic-light record: cycle rule, timing, drawing constants and design prompt rules."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o52
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/o52.py"
SOURCE = ROOT / "outputs/omni-train/train-r1/source/O-52"
V8 = (
    "This scene shows a crossroad with four traffic lights. Each light independently follows a "
    "3-color cycle: Red (4s) → Yellow (4s) → Green (4s) → Yellow (4s) → Red. A light that is "
    "yellow now turns red next. When a countdown reaches 0, the light switches to the next "
    "color in the cycle and a new 4s countdown starts. Currently: North light is red with 2s "
    "countdown, South light is red with 4s countdown, East light is green with 3s countdown, "
    "West light is yellow with 4s countdown. Simulate 6 seconds and show the final state of "
    "all four traffic lights."
)


def _light(d: str, s0, c0, s1, c1, active: bool = True) -> dict:
    return {"symbol": f"light_{d}", "direction": d, "initial_state": s0,
            "initial_countdown": c0, "final_state": s1, "final_countdown": c1,
            "is_active": active}  # fmt: skip


# Staged clip 00000111.
PARAMS = {
    "task_type": 1,
    "time_elapsed": 6,
    "num_active_lights": 4,
    "active_directions": ["north", "south", "east", "west"],
    "enable_yellow_light": True,
    "objects": [
        _light("north", "red", 2, "green", 4),
        _light("south", "red", 4, "yellow", 2),
        _light("east", "green", 3, "yellow", 1),
        _light("west", "yellow", 4, "red", 2),
    ],
}


def clip(params: dict = PARAMS, cid: str = "00000111") -> SourceClip:
    v = f"O-52_traffic_light_data-generator/traffic_light_task/traffic_light_{cid}/ground_truth.mp4"
    return SourceClip("O-52", cid, v, V8, params)


def test_cycle_rule() -> None:
    # Red -> yellow -> green; a light that starts yellow goes to red; countdown restarts at 4.
    assert o52.simulate("red", 2, 6) == [
        ("red", 2), ("red", 1), ("yellow", 4), ("yellow", 3), ("yellow", 2), ("yellow", 1),
        ("green", 4),
    ]  # fmt: skip
    assert o52.simulate("yellow", 1, 5)[-1] == ("yellow", 4)  # yellow -> red (4 s) -> yellow
    assert o52.simulate("green", 1, 1) == [("green", 1), ("yellow", 4)]


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 14 and rec.fps == 2.0
    north = rec.entity("light_north")
    # Each simulated second is held for two frames; north turns yellow at second 2.
    assert [s["lamp"] for s in north.track[:6]] == ["red"] * 4 + ["yellow"] * 2
    assert north.track[-1]["lamp"] == "green" and north.track[-1]["countdown"] == 4
    assert rec.answer == {"north": ["green", 4], "west": ["red", 2], "east": ["yellow", 1],
                          "south": ["yellow", 2]}  # fmt: skip
    digit = rec.entity("count_north_2")
    assert [s["visible"] for s in digit.track[:4]] == [True, True, False, False]
    assert digit.attrs["part_of"] == "light_north"
    assert [e["frame"] for e in rec.events] == [2, 4, 6, 8, 10, 12]


def test_inactive_lights_are_not_drawn() -> None:
    p = dict(PARAMS)
    p["objects"] = [
        _light("north", None, 0, None, 0, active=False),
        _light("south", "yellow", 3, "red", 4),
        _light("east", "yellow", 1, "red", 2),
        _light("west", "green", 3, "yellow", 4),
    ]
    p["time_elapsed"] = 3
    rec = adapters.build(clip(p, "00000002"))
    assert {e.attrs["direction"] for e in rec.entities if e.kind == "signal_lamp"} == {
        "south",
        "east",
        "west",
    }
    assert rec.frames == 8


def test_parameter_mismatch_is_refused() -> None:
    p = dict(PARAMS)
    p["objects"] = [_light("north", "red", 2, "red", 4)] + PARAMS["objects"][1:]
    with pytest.raises(ValueError):
        adapters.build(clip(p))


def test_prompt_rules_match_v8() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        eval(compile(ast.Expression(n.value), str(DESIGN), "eval"))  # noqa: S307
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "PROMPT_RULES" for t in n.targets)
    )
    text = V8
    for old, new in rules:
        assert old in text
        text = text.replace(old, new)
    assert "North light is red with 2s countdown" in text
    assert "direction letter" in text


@pytest.mark.skipif(not (SOURCE / "00000111").exists(), reason="staged source not present")
def test_g1_passes_and_controls_fail() -> None:
    video = SOURCE / "00000111" / "ground_truth.mp4"
    rec = adapters.build(clip())
    assert check_clip(rec, video).passed
    for kind in ("drop", "shift", "late", "recolor"):
        assert not check_clip(perturb(rec, kind), video).passed, kind
