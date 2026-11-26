"""G-162 record, answer-blind first frame, wrong-answer controls and design-constant tests."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g162
from think_gen.blender_train.blender.designs import g162 as design
from think_gen.blender_train.gate_g1 import compare_frame, perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The image contains clocks, each with only an hour hand. Exactly one clock has its hour "
    "hand pointing to 12 o'clock. First find the single clock pointing to 12 o'clock, then "
    "draw a red circle around it. Do not change anything else. Show the complete solution "
    "step by step."
)
PARAMS = {
    "clocks": [
        {"center": [610.0, 209.0], "radius": 180.0, "hour_angle": 84.205249},
        {"center": [295.0, 693.0], "radius": 180.0, "hour_angle": 88.686678},
        {"center": [795.0, 816.0], "radius": 180.0, "hour_angle": 209.605099},
        {"center": [215.0, 282.0], "radius": 180.0, "hour_angle": 0.0},
    ],
    "target_index": 3,
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-162", "00000277", "G-162_x/t/x_00000277/ground_truth.mp4", V8, params)


def control_module():  # noqa: ANN201
    path = Path(__file__).resolve().parents[2] / "scripts/blender_train/g162_answer_control.py"
    spec = importlib.util.spec_from_file_location("g162_answer_control", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 35 and rec.fps == 16.0 and rec.flags == []
    ring = rec.entity("ring")
    assert ring.attrs["clock"] == 3 and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g162.RING_START == 5
    assert ring.geom.params == {"r": 190.0, "width": 6.0}
    # Outer radius 190 on frames 5-6, creeping to 200 on frame 29, back to 190 from 30.
    # (Track states keep 3 decimals of scale: radii within 0.1 px.)
    outer = [ring.geom.params["r"] * s["scale"] for s in ring.track]
    assert outer[5:8] == pytest.approx([190.0, 190.0, 191.0], abs=0.1)
    assert outer[29] == pytest.approx(200.0, abs=0.1)
    assert all(o == 190.0 for o in outer[30:])
    hand = rec.entity("hand_0")
    assert hand.geom.params == {"length": 126.0, "width": 8.0}
    assert hand.track[0]["angle"] == pytest.approx(90.0 - 84.205249, abs=1e-3)
    assert rec.entity("hand_3").track[0]["angle"] == 90.0
    assert rec.answer["target_index"] == 3
    assert [e.id for e in rec.entities if e.role == "task"][0] == "hand_0"


def test_hour_angle_is_clockwise_from_twelve() -> None:
    rec = adapters.build(clip())
    im = np.asarray(render(rec, 0)).astype(int)
    # Clock 3 points straight up: ink 100 px above its centre, none 100 px below.
    assert im[282 - 100, 215].sum() < 100 and im[282 + 100, 215].sum() > 600
    # Clock 0 points at ~3 o'clock (84 deg): ink to the right of the centre.
    assert im[209 - 10, 610 + 100].sum() < 100


def test_answer_blind_first_frame() -> None:
    # The answer-dependent ring adds nothing before frame 5: without it the picture is the same.
    rec = adapters.build(clip())
    bare = adapters.build(clip())
    bare.entities = [e for e in bare.entities if not e.answer_dependent]
    for f in range(g162.RING_START):
        assert np.array_equal(np.asarray(render(rec, f)), np.asarray(render(bare, f)))
    assert not np.array_equal(np.asarray(render(rec, 5)), np.asarray(render(bare, 5)))


def test_flags_a_second_twelve() -> None:
    p = {**PARAMS, "clocks": [dict(c) for c in PARAMS["clocks"]]}
    p["clocks"][1]["hour_angle"] = 0.0
    assert "target_not_unique_twelve" in adapters.build(clip(p)).flags


@pytest.mark.parametrize("kind", ["ring_moved", "rival_twelve", "target_off"])
def test_wrong_answers_differ_from_the_source(kind: str) -> None:
    rec = adapters.build(clip())
    bad = control_module().wrong(rec, kind)
    worst_blob = 0
    for f in (0, 5, 20, 34):
        _, blob = compare_frame(bad, f, np.asarray(render(rec, f)))
        worst_blob = max(worst_blob, blob)
    assert worst_blob > 150


@pytest.mark.parametrize("kind", ["drop", "shift", "late", "recolor"])
def test_standard_controls_change_the_picture(kind: str) -> None:
    rec = adapters.build(clip())
    bad = perturb(rec, kind)
    assert any(
        not np.array_equal(np.asarray(render(rec, f)), np.asarray(render(bad, f)))
        for f in (0, 5, 34)
    )


def test_design_copies_agree_with_adapter() -> None:
    assert design.RING_START == g162.RING_START
    assert design.HAND_LEN == g162.HAND_LEN
    # The neon tube sits on the source circle (185-190 px) and inside the can.
    tube_in = design.TUBE_R_PX - design.TUBE_THICK_PX
    tube_out = design.TUBE_R_PX + design.TUBE_THICK_PX
    assert 180.0 < tube_in and tube_out <= design.CASE_R_PX - design.CASE_WALL_PX
    assert 184.0 <= design.TUBE_R_PX <= 191.0
    # Cans never overlap: clock rims are >= 30 px apart in all 10,000 clips.
    assert 2 * (design.CASE_R_PX - 180.0) < 30.0


def test_hand_direction_maps_canvas_to_world() -> None:
    # 12 o'clock = canvas up = world +y; 3 o'clock = world +x.
    assert design.hand_direction(0.0) == pytest.approx((0.0, 1.0))
    assert design.hand_direction(90.0) == pytest.approx((1.0, 0.0), abs=1e-9)
    x, y = design.xy(512.0, 512.0 - 100.0)
    assert x == 0.0 and y == pytest.approx(100 * design.S)


def test_tube_gap_faces_six_oclock() -> None:
    pts = design.tube_points(1.0, 0.0)
    ends = [pts[0], pts[-1]]
    assert all(e[1] < -0.99 for e in ends)  # both ends next to 6 o'clock (world -y)
    assert max(p[1] for p in pts) == pytest.approx(1.0, abs=1e-3)  # passes 12 o'clock
    gap = math.degrees(math.atan2(ends[0][0] - ends[1][0], -ends[0][1]))
    assert gap == pytest.approx(design.GAP_DEG, abs=0.5)


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "neon" in text and "draw a red circle" not in text
    assert "12 o'clock" in text
