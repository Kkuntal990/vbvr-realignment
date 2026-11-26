"""G-163 record, text placement, size calibration, glyph supplement and design-constant tests."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g163
from think_gen.blender_train.blender.designs import g163 as design
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The image shows a subset of digits chosen from 1 to 9 placed in different positions.\n"
    "Draw a red circle around digit 1 and digit 9, and around no other digits."
)
PARAMS = {
    "numbers": [
        {"value": 7, "position": [784.0, 208.0]},
        {"value": 2, "position": [855.0, 534.0]},
        {"value": 1, "position": [129.0, 493.0]},
        {"value": 6, "position": [482.0, 844.0]},
        {"value": 9, "position": [451.0, 122.0]},
        {"value": 8, "position": [218.0, 155.0]},
    ],
    "target_numbers": [1, 9],
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-163", "00000023", "G-163_x/t/x_00000023/ground_truth.mp4", V8, params)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 14 and rec.fps == 16.0 and rec.flags == ["font_size_nominal"]
    assert [e.id for e in rec.entities] == [
        "digit_7", "digit_2", "digit_1", "digit_6", "digit_9", "digit_8", "ring_1", "ring_9",
    ]  # fmt: skip
    ring = rec.entity("ring_9")
    assert ring.answer_dependent and ring.attrs["target"] == "digit_9"
    assert [s["visible"] for s in ring.track].index(True) == g163.RING_START == 3
    assert ring.track[3]["ro"] == pytest.approx(g163.RING_R0)
    assert ring.track[10]["ro"] == pytest.approx(ring.attrs["r_full"])
    assert ring.track[13]["ro"] == pytest.approx(ring.attrs["r_full"])
    assert (ring.track[0]["x"], ring.track[0]["y"]) == (451.0, 122.0)
    assert rec.answer == {"targets": [1, 9], "values": [7, 2, 1, 6, 9, 8]}
    assert [e["frame"] for e in rec.events] == [2, 6, 10]


def test_ring_growth_and_stroke() -> None:
    assert g163.ring_outer(100.0, 2) == 0.0
    assert g163.ring_outer(100.0, 3) == pytest.approx(10.0)
    assert g163.ring_outer(100.0, 6) == pytest.approx(10 + 90 * 3 / 7)
    assert g163.ring_outer(100.0, 10) == g163.ring_outer(100.0, 13) == 100.0
    assert g163.ring_width(10.0) == 3.0 and g163.ring_width(100.0) == 8.0
    assert g163.ring_width(40.0) == pytest.approx(5.6)


def test_text_placed_by_its_bounding_box() -> None:
    rec = adapters.build(clip())
    d = rec.entity("digit_1")
    (bx0, by0, bx1, by1), _ = g163.glyph(1, g163.FONT_NOMINAL)
    assert d.track[0]["x"] == pytest.approx(129.0 - (bx1 - bx0) / 2)
    assert d.track[0]["y"] == pytest.approx(493.0 - (by1 - by0) / 2)
    x0, y0, x1, y1 = d.attrs["ink_box"]
    # The source glyph sits ~30 px below its position, horizontally centred.
    assert abs((x0 + x1) / 2 - 129.0) < 3 and 25 < (y0 + y1) / 2 - 493.0 < 35


def test_calibrate_reads_the_size_and_keeps_perturbations() -> None:
    blank = np.full((1024, 1024, 3), 255, np.uint8)
    truth = g163.calibrate(adapters.build(clip()), blank)
    assert truth.scene["font_size"] == g163.FONT_NOMINAL  # no ink: nothing to read
    big = copy.deepcopy(adapters.build(clip()))
    big.entities = g163.entities(big.scene["numbers"], big.scene["targets"], 152)
    frame = np.asarray(render(big, 0))
    cal = g163.calibrate(adapters.build(clip()), frame)
    # Integer ink boxes leave adjacent sizes nearly tied (within 1 px per box edge).
    size = cal.scene["font_size"]
    assert abs(size - 152) <= 1 and "font_size_calibrated" in cal.flags
    want = adapters.build(clip())
    want.entities = g163.entities(want.scene["numbers"], want.scene["targets"], size)
    assert cal.entity("digit_9").track[0]["x"] == pytest.approx(
        want.entity("digit_9").track[0]["x"]
    )
    assert cal.entity("ring_9").attrs["r_full"] == pytest.approx(
        want.entity("ring_9").attrs["r_full"]
    )
    assert cal.entity("ring_9").track[6]["ro"] == pytest.approx(
        want.entity("ring_9").track[6]["ro"]
    )
    # A perturbed control stays perturbed (calibration must not rebuild the entities).
    shifted = g163.calibrate(perturb(adapters.build(clip()), "shift"), frame)
    assert shifted.entity("digit_7").track[0]["x"] == pytest.approx(
        want.entity("digit_7").track[0]["x"] + 40
    )
    dropped = g163.calibrate(perturb(adapters.build(clip()), "drop"), frame)
    assert "digit_7" not in [e.id for e in dropped.entities]


def test_glyph_supplement_catches_a_wrong_digit() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, 0))]
    assert g163.g1_check(rec, frames) == []
    bad = copy.deepcopy(rec)
    bad.entity("digit_1").geom.params["text"] = "7"
    out = g163.g1_check(bad, frames)
    assert len(out) == 1 and out[0].startswith("digit_1: glyph mismatch")


def test_answer_blind_first_frames() -> None:
    rec = adapters.build(clip())
    for f in range(g163.RING_START):
        im = np.asarray(render(rec, f)).astype(int)
        assert not ((im[..., 0] > 200) & (im[..., 1] < 60)).any()
    im = np.asarray(render(rec, 10)).astype(int)
    assert ((im[..., 0] > 200) & (im[..., 1] < 60)).sum() > 1000


def test_missing_target_is_refused() -> None:
    params = dict(PARAMS, numbers=[n for n in PARAMS["numbers"] if n["value"] != 9])
    with pytest.raises(ValueError):
        adapters.build(clip(params))


def test_design_geometry_clears_tiles_and_neighbours() -> None:
    half = design.TILE / 2
    rot = math.radians(design.TILE_ROT)
    # The full laser circle clears its own tile's corners ...
    assert design.LASER_R - 8.0 > half * math.sqrt(2)
    # ... and never reaches a neighbouring tile (digits >= 191 px apart, Chebyshev).
    reach = half * (math.cos(rot) + math.sin(rot))
    assert design.LASER_R < 191 - reach
    # Two neighbouring tiles never touch.
    assert 2 * reach < 191
    assert all(design.laser_outer(f) == g163.ring_outer(design.LASER_R, f) for f in range(14))
    assert design.inside_tile(0.6, 0.6, 0.0, 0.0, 0.0, 0.68)
    assert not design.inside_tile(0.7, 0.0, 0.0, 0.0, 0.0, 0.68)
    assert design.inside_tile(0.0, 0.95, 0.0, 0.0, math.radians(45), 0.68)


def test_design_centres_the_tile_on_the_ink() -> None:
    rec = adapters.build(clip())
    cx, cy = design.tile_centre(rec.entity("digit_9"))
    x0, y0, x1, y1 = rec.entity("digit_9").attrs["ink_box"]
    assert (cx, cy) == ((x0 + x1) / 2, (y0 + y1) / 2)
    assert design.xy(512.0, 512.0) == (0.0, 0.0)


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert "tile" in text and "laser" in text and "digit 1" in text and "digit 9" in text
    assert "image shows" not in text
