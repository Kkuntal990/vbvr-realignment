"""O-37 light-sequence record, rule solver, timing and G1 timing-control tests."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o37
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/o37.py"
SOURCE = ROOT / "outputs/omni-train/train-r1/source/O-37"
V8 = (
    "The scene shows 8 circular lights in a horizontal row on a white background. Lights that "
    "are on glow; lights that are off are gray. Initially, some lights are on and some are "
    "off.\n\nYour task: Modify the light states so that the leftmost 4 lights (counting from "
    "left to right) are on (glowing), and all other lights are off (gray). Turn lights on/off "
    "as needed. Lights stay in fixed positions; only their states change."
)
# Staged clip 00000143.
PARAMS = {
    "num_lights": 8,
    "task_type": 6,
    "color": [255, 152, 0],
    "color_name": "orange",
    "initial_states": [1, 1, 0, 0, 0, 1, 1, 0],
    "final_states": [1, 1, 1, 1, 0, 0, 0, 0],
    "task_type_params": {"count": 4, "side": "left"},
}


def clip(params: dict = PARAMS, cid: str = "00000143") -> SourceClip:
    v = f"O-37_light_sequence_data-generator/light_sequence_task/x_{cid}/ground_truth.mp4"
    return SourceClip("O-37", cid, v, V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


@pytest.mark.parametrize(
    ("n", "q", "want"),
    [
        (6, {"pattern": "odd"}, [1, 0, 1, 0, 1, 0]),
        (6, {"pattern": "even"}, [0, 1, 0, 1, 0, 1]),
        (4, {"range": "right"}, [0, 0, 1, 1]),
        (8, {"count": 2, "side": "right"}, [0, 0, 0, 0, 0, 0, 1, 1]),
        (10, {"positions": [1, 4, 7, 9]}, [1, 0, 0, 1, 0, 0, 1, 0, 1, 0]),
        (6, {"start": 2, "end": 4}, [0, 1, 1, 1, 0, 0]),
    ],
)
def test_rule_solver(n: int, q: dict, want: list[int]) -> None:
    assert o37.solve({"num_lights": n, "task_type_params": q}) == want


def test_lamp_geometry_matches_measurement() -> None:
    # Measured centres (first frames): N=10 142.5/225/307, N=6 170/307/443, N=4 203.5/408.5.
    for n, k, x in [(10, 0, 142.5), (10, 2, 307), (6, 0, 170), (6, 2, 443), (4, 1, 408.5)]:
        assert o37.lamp_x(k, n) == pytest.approx(x, abs=1.5)
    rec = adapters.build(clip())
    lamp = rec.entity("lamp_0")
    assert lamp.geom.params["r"] == pytest.approx(819.2 / 8 / 4)
    assert rec.entity("halo_0").attrs["part_of"] == "lamp_0"


def test_fade_timing_and_colours() -> None:
    rec = adapters.build(clip())
    on = rec.entity("lamp_2").track  # 0 -> 1
    off = rec.entity("lamp_5").track  # 1 -> 0
    assert [s["lit"] for s in on[:6]] == [0.0] * 6 and on[29]["lit"] == 1.0
    assert on[17]["lit"] == pytest.approx(0.5)
    assert on[0]["color"] == [128, 128, 128] and on[-1]["color"] == [255, 152, 0]
    # Measured frame 6 of the source fade: (132, 128, 120).
    assert on[6]["color"] == pytest.approx([133, 129, 123], abs=1)
    assert off[0]["color"] == [255, 152, 0] and off[-1]["color"] == [128, 128, 128]
    halo = rec.entity("halo_2").track
    assert halo[0]["visible"] is False and halo[-1]["color"] == [255, 224, 178]
    assert rec.answer["final_states"] == PARAMS["final_states"] and rec.flags == []


def test_no_visible_change_flag() -> None:
    p = dict(PARAMS, initial_states=PARAMS["final_states"])
    assert adapters.build(clip(p)).flags == ["no_visible_change"]


def test_rejects_final_states_against_rule() -> None:
    p = dict(PARAMS, final_states=[1, 1, 1, 0, 0, 0, 0, 0])
    with pytest.raises(ValueError):
        adapters.build(clip(p))


@pytest.mark.skipif(not (SOURCE / "00000143").exists(), reason="staged source not present")
def test_late_control_rejected_with_strict_agreement() -> None:
    video = SOURCE / "00000143" / "ground_truth.mp4"
    rec = adapters.build(clip())
    assert check_clip(rec, video).passed
    assert not check_clip(perturb(rec, "late"), video).passed
    # Without the stricter agreement tolerance the 7-frame delay is within 60 RGB: the
    # control would pass, which is why the adapter opts in.
    loose = perturb(rec, "late")
    loose.scene.pop("g1_agree_tol")
    assert check_clip(loose, video).passed


def test_prompt_rule_matches_v8() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert "white background" not in text and "footlights" in text
