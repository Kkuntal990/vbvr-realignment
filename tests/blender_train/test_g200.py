"""G-200 circle the maximum value: record, timing, glyph checks, controls and design constants."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g200
from think_gen.blender_train.blender.designs import g200 as design
from think_gen.blender_train.gate_g1 import glyph_mismatch, perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts" / "blender_train"))
import g200_answer_control as ac  # noqa: E402

V8 = "There are multiple numbers on the screen, circle the one with the largest value"
# Staged clip 00000000.
PARAMS = {
    "numbers": [95, 96, 69, 13],
    "positions": [[617, 333], [228, 428], [729, 843], [777, 522]],
    "colors": [[206, 236, 105], [178, 36, 74], [240, 135, 10], [87, 181, 169]],
    "max_index": 1,
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-200", "00000000", "G-200_x/t/x_00000000/ground_truth.mp4", V8, params)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0 and rec.flags == []
    assert rec.background == (251, 253, 250)
    nums = [e for e in rec.entities if e.kind == "number"]
    assert [e.attrs["value"] for e in nums] == [95, 96, 69, 13]
    ring = rec.entity("ring")
    assert ring.attrs["target"] == "number_1" and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g200.RING_START == 8
    assert (ring.track[0]["x"], ring.track[0]["y"]) == (228, 428)
    assert ring.track[8]["scale"] == pytest.approx(1 / 20, abs=1e-3)  # 7.5 px of 150
    assert ring.track[17]["scale"] == pytest.approx(10 / 20, abs=1e-3)
    assert all(ring.track[f]["scale"] == 1.0 for f in range(27, 48))
    assert rec.answer == {"max_index": 1, "numbers": [95, 96, 69, 13], "margin": 1}


def test_text_is_placed_by_its_bounding_box() -> None:
    rec = adapters.build(clip())
    for e in rec.entities:
        if e.kind != "number":
            continue
        x0, y0, x1, y1 = e.attrs["ink_box"]
        cx, cy = e.attrs["center"]
        assert (x0 + x1) / 2 == pytest.approx(cx, abs=1.0)
        # Measured on the source: digit ink from y - 22 to y + 68 (the origin is the text
        # box's top-left, which includes the font's space above the digits).
        assert y0 - cy == pytest.approx(-22, abs=1.5)
        assert y1 - cy == pytest.approx(69, abs=1.5)


def test_glyph_check_sees_a_wrong_digit_and_ignores_the_covering_circle() -> None:
    rec = adapters.build(clip())
    target = rec.entity("number_1")
    # The source's circle hides more of the digits than the 3 px raster stroke (anti-aliasing,
    # codec): a 7 px stroke stands in for it.
    src_rec = copy.deepcopy(rec)
    src_rec.entity("ring").geom.params["width"] = 7
    for f in (0, 12, 17, 47):  # the circle crosses the digits on frames 9-19
        src = np.asarray(render(src_rec, f))
        assert glyph_mismatch(rec, target, f, src) == 0
        bare = copy.deepcopy(rec)
        bare.entity("number_1").attrs.pop("g1_glyph_isolated")
        if f in (12, 17):
            assert glyph_mismatch(bare, bare.entity("number_1"), f, src) > g200.GLYPH_MAX_PX
    bad = ac.wrong_answer(clip(), "wrong_digits")
    assert bad.entity("number_1").geom.params["text"] == "95"
    src = np.asarray(render(rec, 0))
    assert glyph_mismatch(bad, bad.entity("number_1"), 0, src) > g200.GLYPH_MAX_PX


def test_wrong_choice_moves_the_circle_to_the_runner_up() -> None:
    bad = ac.wrong_answer(clip(), "wrong_choice")
    assert (bad.entity("ring").track[30]["x"], bad.entity("ring").track[30]["y"]) == (617, 333)


def test_standard_controls_change_the_record() -> None:
    rec = adapters.build(clip())
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_json() != rec.to_json()


def test_design_constants_match_the_adapter() -> None:
    assert (design.RING_START, design.RING_FULL) == (g200.RING_START, g200.RING_FULL)
    assert all(design.ring_scale(f) == g200.ring_scale(f) for f in range(48))
    # Two bumpers at the minimum spacing (150 px) never touch.
    assert 2 * design.SKIRT_R < 150 * design.S
    assert design.GLOW_IN >= design.CAP_R and design.GLOW_OUT <= design.SKIRT_R
    assert design.body_paint((0, 0, 0)) == (45, 45, 45)
    assert design.body_paint((10, 20, 5)) == (22, 45, 11)


def test_prompt_rules_match_the_v8_prompt() -> None:
    out = V8
    for old, new in design.PROMPT_RULES:  # common.phrase_map needs bpy; same rule
        assert old in out
        out = out.replace(old, new)
    assert out == (
        "There are multiple numbers on the pop bumpers of a pinball machine, light up the "
        "ring around the bumper with the largest value"
    )


def test_glyph_check_on_a_number_close_to_the_background() -> None:
    params = copy.deepcopy(PARAMS)
    params["colors"][0] = [249, 203, 242]  # 50 RGB from the background (staged 00000561)
    rec = adapters.build(clip(params))
    e = rec.entity("number_0")
    src = np.asarray(render(rec, 0))
    assert glyph_mismatch(rec, e, 0, src) == 0
    bare = copy.deepcopy(rec)
    bare.entity("number_0").attrs.pop("g1_glyph_nearest")
    assert glyph_mismatch(bare, bare.entity("number_0"), 0, src) > 1000
