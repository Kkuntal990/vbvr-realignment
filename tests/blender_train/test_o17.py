"""O-17 colour subtraction: adapter timing, copied mixed colour, defect flags, design rules."""

from __future__ import annotations

import ast
import math
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o17
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import visible_masks

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o17.py"
# The four v8 templates of the family (all 10,000 prompts are one of these).
PROMPTS = [
    "Two balls of different colors move toward each other at equal speeds. Show subtractive "
    "color mixing when they overlap. Continue until they merge into a single ball at the "
    "midpoint, then stop.",
    "Two colored balls start at different positions. Animate them moving toward each other at "
    "equal speeds until they merge. When overlapping, show subtractive color mixing in the "
    "overlap region. Stop when fully merged at the midpoint.",
    "Animate two colored balls moving toward each other at identical speeds. Show the "
    "subtractive color mixing in overlapping regions. Stop the animation when both balls fully "
    "merge at the midpoint.",
    "Two circular balls with different colors move toward each other at the same speed. During "
    "overlap, display subtractive color mixture. Continue until they completely merge into one "
    "ball at the midpoint, then stop.",
]
# Parquet clip 00000001: the mixed blue channel (102) is above both sources' (76, 88).
PARAMS = {
    "objects": [
        {"symbol": "ball", "initial_center": [198, 398], "color": [83, 56, 76], "radius": 120},
        {"symbol": "ball", "initial_center": [699, 813], "color": [159, 217, 88], "radius": 120},
        {"symbol": "ball", "final_center": [448.5, 605.5], "color": [29, 0, 102], "radius": 120},
    ]
}


def clip(params: dict = PARAMS, prompt: str = PROMPTS[0]) -> SourceClip:
    return SourceClip("O-17", "00000001", "O-17_x/t/x_00000001/ground_truth.mp4", prompt, params)


def design_tree() -> ast.Module:
    return ast.parse(DESIGN.read_text())


def design_namespace(names: set[str]) -> dict:
    """Constants and pure helpers of the design module (it imports bpy, so not importable)."""
    keep = [
        n
        for n in design_tree().body
        if isinstance(n, ast.Assign) or (isinstance(n, ast.FunctionDef) and n.name in names)
    ]
    ns: dict = {"math": math}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def test_generator_rule_reproduces_the_record() -> None:
    a, b = PARAMS["objects"][0]["color"], PARAMS["objects"][1]["color"]
    s = [x + y for x, y in zip(a, b)]
    norm = [int(v * 255.0 / max(s)) for v in s] if max(s) > 255 else s
    assert [255 - v for v in norm] == PARAMS["objects"][2]["color"]


def test_timing_holds_then_merges_at_midpoint() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 80 and rec.fps == 16.0
    a = rec.entity("disc_a")
    assert (a.state(0)["x"], a.state(0)["y"]) == (198, 398)
    assert a.state(o17.MOVE_START) == a.state(0)
    s = rec.entity("overlap").state(o17.MOVE_END)
    assert (s["x"], s["y"]) == (448.5, 605.5) and s["visible"]
    assert not a.state(o17.MOVE_END)["visible"] and a.state(o17.MOVE_END - 1)["visible"]


def test_mixed_colour_is_copied_and_defects_flagged() -> None:
    rec = adapters.build(clip())
    assert rec.entity("overlap").color == (29, 0, 102)
    assert "mixed_colour_copied_from_parameters" in rec.flags
    assert "mix_channel_above_both_sources" in rec.flags
    p = {"objects": [dict(o) for o in PARAMS["objects"]]}
    p["objects"][2] = {**p["objects"][2], "color": [1, 2, 3]}
    other = adapters.build(clip(p))
    assert other.entity("overlap").color == (1, 2, 3)
    assert "mix_channel_above_both_sources" not in other.flags


def test_answer_blind_first_frame() -> None:
    p = {"objects": [dict(o) for o in PARAMS["objects"]]}
    p["objects"][2] = {**p["objects"][2], "color": [10, 20, 30]}
    a, b = adapters.build(clip()), adapters.build(clip(p))
    assert not visible_masks(a, 0)["overlap"].any()
    assert a.entity("disc_a").state(0) == b.entity("disc_a").state(0)


def test_prompt_rules_cover_every_template() -> None:
    ns = design_namespace({"prompt_rules", "natural_prompt"})
    for text in PROMPTS:
        out = ns["natural_prompt"](text)
        assert "ball" not in out and "filter disc" in out
        assert "subtractive" in out  # v8 wording kept


def test_rails_stay_on_the_bench_for_extreme_lines() -> None:
    ns = design_namespace({"xy", "edge_distance"})
    half = ns["PAD_HALF"] + ns["PAD_FRAME"]
    for a0, b0 in (((150, 150), (874, 874)), ((150, 512), (874, 512)), ((500, 150), (520, 874))):
        pa, pb = ns["xy"](a0), ns["xy"](b0)
        mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        span = math.dist(pa, pb)
        u = ((pb[0] - pa[0]) / span, (pb[1] - pa[1]) / span)
        for sign in (-1, 1):
            d = (sign * u[0], sign * u[1])
            t = ns["edge_distance"](mid, d, half)
            end = t + ns["CLEAR"] + 0.1 + ns["CARR_L"] + span / 2 + 0.1 + 0.5
            assert abs(mid[0] + d[0] * end) < 7.0 and abs(mid[1] + d[1] * end) < 5.5


def test_film_heights_clear_each_other() -> None:
    ns = design_namespace(set())
    # Ring B rides above ring A and A's clamp; A sits on the polariser sheet above the bezel.
    assert ns["Z_B"] >= ns["Z_A"] + ns["RING_H"] + 0.005
    assert ns["Z_A"] > ns["SHEET_Z"] > ns["BEZEL_H"]
    assert ns["Z_A"] + ns["RING_H"] - ns["ARM_T"] > ns["SHEET_Z"]
