"""G-165 record, slide timing, contact geometry, mark schedule and design-constant tests."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g165
from think_gen.blender_train.blender.designs import g165 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The scene shows two circles that move only horizontally toward each other (left-to-right "
    "and right-to-left) until they touch and stop. First locate the single tangent point where "
    "the two circle boundaries meet, then draw a red circle around that tangent point. Show the "
    "complete marking process step by step."
)
PARAMS = {
    "circles": [
        {"id": 0, "color": "#9B59B6", "radius": 85, "start_position": [85, 427],
         "final_position": [512, 427]},
        {"id": 1, "color": "#1ABC9C", "radius": 63, "start_position": [945.084884, 575],
         "final_position": [512, 575]},
    ],
    "tangent_point": [512.0, 512.0],
}  # fmt: skip


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-165", "00000447", "G-165_x/t/x_00000447/ground_truth.mp4", V8, params)


def test_record_structure_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 96 and rec.fps == 16.0 and rec.flags == []
    assert [e.id for e in rec.entities] == [
        "circle_0", "outline_0", "circle_1", "outline_1", "mark_ring", "mark_dot",
    ]  # fmt: skip
    assert rec.entity("circle_0").color == (0x9B, 0x59, 0xB6)
    assert rec.entity("outline_1").attrs["part_of"] == "circle_1"
    assert rec.answer == {"tangent_point": [512.0, 512.0], "contact_frame": 51}
    assert [e["frame"] for e in rec.events] == [10, 30, 51, 71, 78, 86]


def test_slide_is_a_quadratic_ease_from_frame_10_to_51() -> None:
    rec = adapters.build(clip())
    xs = [s["x"] for s in rec.entity("circle_0").track]
    assert xs[:11] == [85.0] * 11
    assert xs[51:] == [512.0] * 45
    assert xs[30] == pytest.approx(85 + 427 * g165.ease(20 / 41), abs=0.01)
    assert g165.ease(0.5) == 0.5 and g165.ease(0.25) == 0.125 and g165.ease(0.75) == 0.875
    assert all(b >= a for a, b in zip(xs, xs[1:]))
    ys = {s["y"] for s in rec.entity("circle_1").track}
    assert ys == {575.0}
    assert rec.entity("outline_0").track == rec.entity("circle_0").track


def test_discs_touch_only_from_frame_51() -> None:
    rec = adapters.build(clip())
    a, b = rec.entity("circle_0"), rec.entity("circle_1")
    for f in range(rec.frames):
        gap = math.dist((a.track[f]["x"], a.track[f]["y"]), (b.track[f]["x"], b.track[f]["y"]))
        gap -= 85 + 63
        if f < 51:
            assert gap > 0  # apart until the slide ends (0.004 px on frame 50)
        else:
            assert abs(gap) < 1e-6


def test_mark_schedule() -> None:
    rec = adapters.build(clip())
    ring, dot = rec.entity("mark_ring"), rec.entity("mark_dot")
    assert [s["visible"] for s in ring.track].index(True) == g165.MARK_START == 72
    assert ring.track[72]["ro"] == pytest.approx(g165.MARK_R0 + 4 * g165.MARK_GROW)
    assert ring.track[85]["ro"] == pytest.approx(15.51, abs=0.01)
    assert ring.track[95]["ro"] == ring.track[85]["ro"]
    assert [s["visible"] for s in dot.track].index(True) == g165.DOT_START == 86
    assert (ring.track[80]["x"], ring.track[80]["y"]) == (512.0, 512.0)
    im = np.asarray(render(rec, 71)).astype(int)
    assert not ((im[..., 0] > 200) & (im[..., 1] < 60) & (im[..., 2] < 60)).any()


def test_source_defects_are_refused() -> None:
    bad = copy.deepcopy(PARAMS)
    bad["tangent_point"] = [512.0, 520.0]
    with pytest.raises(ValueError):
        adapters.build(clip(bad))
    bad = copy.deepcopy(PARAMS)
    bad["circles"][1]["final_position"] = [512, 590]
    with pytest.raises(ValueError):
        adapters.build(clip(bad))


def test_design_constants_follow_the_adapter() -> None:
    assert design.xy(512.0, 512.0) == (0.0, 0.0)
    assert design.mark_scale(85) == pytest.approx(1.0) and design.mark_scale(71) == 0.0
    assert design.mark_scale(78) == pytest.approx(g165.mark_outer(78) / g165.mark_outer(85))
    assert design.brush_frame(0) == 0 and design.brush_frame(51) == design.brush_frame(95) == 41
    # Robot sizes stay in a real range (25-42 cm across at 1 unit = 10 cm).
    assert 2 * 60 * design.S == pytest.approx(2.52) and 2 * 100 * design.S == pytest.approx(4.2)
    # The full laser ring at the meeting point stays far larger than the verifier's floor.
    assert design.MARK_R > 2 * design.MARK_W


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert "robot vacuums" in text and "bumpers" in text and "until they touch and stop" in text
    assert "circles that move" not in text and "tangent point" not in text
