"""O-1 colour mixing: adapter geometry and ramp, copied result, dark lights, design rules."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o1
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_mask

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o1.py"
TEMPLATE = (
    "The scene has two colored light sources positioned on the left and right sides, and a "
    "mixing zone marked by a white rectangular border in the center. The left light is {L}; "
    "the right light is {R}. Fill the white-bordered mixing zone in the center with the "
    "additive mixture of the two light colors, and show the full mixing process step by step."
)
PARAMS = {"color1": [84, 112, 94], "color2": [77, 3, 24], "result": [161, 115, 118]}


def name(c: list[int]) -> str:
    return "a black/dark light" if max(c) < 50 else f"an RGB({c[0]}, {c[1]}, {c[2]}) colored light"


def clip(params: dict = PARAMS) -> SourceClip:
    prompt = TEMPLATE.format(L=name(params["color1"]), R=name(params["color2"]))
    return SourceClip("O-1", "00000108", "O-1_x/t/x_00000108/ground_truth.mp4", prompt, params)


def design_namespace(names: set[str]) -> dict:
    keep = [
        n
        for n in ast.parse(DESIGN.read_text()).body
        if isinstance(n, ast.Assign) or (isinstance(n, ast.FunctionDef) and n.name in names)
    ]
    ns: dict = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def test_ramp_black_then_linear_then_full() -> None:
    rec = adapters.build(clip())
    fill = rec.entity("zone_fill")
    assert rec.frames == 40 and rec.fps == 16.0
    assert all(fill.state(f)["color"] == [0, 0, 0] for f in range(o1.RAMP_START))
    assert fill.state(o1.RAMP_END)["color"] == [161, 115, 118]
    assert fill.state(rec.frames - 1)["color"] == [161, 115, 118]
    assert abs(o1.fill_fraction(19) - 0.4833) < 1e-3  # (19 - 4.5) / 30


def test_result_copied_not_recomputed() -> None:
    p = dict(PARAMS, result=[1, 2, 3])
    assert adapters.build(clip(p)).answer["result"] == [1, 2, 3]
    assert adapters.build(clip()).entity("zone_fill").color == (161, 115, 118)


def test_fill_is_first_task_entity_and_no_halo_reaches_it() -> None:
    rec = adapters.build(clip())
    tasks = [e for e in rec.entities if e.role == "task"]
    assert tasks[0].id == "zone_fill"
    f = rec.frames - 1
    fill = entity_mask(rec, rec.entity("zone_fill"), f)
    for e in rec.entities:
        if e.kind == "lamp_halo":
            assert not (entity_mask(rec, e, f) & fill).any()
    # The standard drop control removes the answer, not a (possibly dark) light.
    assert "zone_fill" not in {e.id for e in perturb(rec, "drop").entities}


def test_dark_lights_flagged_and_prompt_fields_kept() -> None:
    p = {"color1": [21, 46, 21], "color2": [18, 29, 38], "result": [39, 75, 59]}
    rec = adapters.build(clip(p))
    assert {"lamp_left_dark", "lamp_right_dark"} <= set(rec.flags)
    ns = design_namespace({"natural_prompt"})
    for c in (clip(), clip(p)):
        out = ns["natural_prompt"](c.prompt)
        assert re.findall(r"RGB\(\d+, \d+, \d+\)", out) == re.findall(
            r"RGB\(\d+, \d+, \d+\)", c.prompt
        )
        assert "lamps" in out and "mixing window" in out and "white rectangular border" in out


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(dict(PARAMS, result=[200, 10, 10])))
    assert a.entity("zone_fill").state(0) == b.entity("zone_fill").state(0)
