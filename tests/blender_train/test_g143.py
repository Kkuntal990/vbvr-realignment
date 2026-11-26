"""G-143 record, dot rule, G1 count supplement and design-constant tests."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g143
from think_gen.blender_train.blender.designs import g143 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "There are several rectangular boxes on the canvas, each containing some small dots. "
    "First count the dots in each box, then circle the single box with the most dots. "
    "Show the complete solution step by step."
)
PARAMS = {
    "boxes": [
        {"type": "rectangle", "color": [255, 105, 180], "center": [370.5, 802.0],
         "size": [235.0, 270.0], "dot_count": 14},
        {"type": "rectangle", "color": [255, 215, 0], "center": [780.0, 301.5],
         "size": [210.0, 205.0], "dot_count": 4},
        {"type": "rectangle", "color": [165, 42, 42], "center": [496.5, 271.5],
         "size": [255.0, 165.0], "dot_count": 13},
        {"type": "rectangle", "color": [0, 191, 255], "center": [201.0, 478.0],
         "size": [150.0, 150.0], "dot_count": 15},
    ],
    "target_index": 3,
}  # fmt: skip


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-143", "00000298", "G-143_x/t/x_00000298/ground_truth.mp4", V8, params)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 56 and rec.fps == 16.0 and rec.flags == []
    ring = rec.entity("ring")
    assert ring.attrs["target"] == "box_3" and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g143.ARC_START == 17
    assert ring.attrs["r_out"] == pytest.approx(75 + g143.RING_GAP)
    assert g143.arc_end(16) == 0 and g143.arc_end(17) == pytest.approx(12.0)
    assert g143.arc_end(39) == pytest.approx(342.0) and g143.arc_end(40) == 360.0
    assert rec.answer == {"target_index": 3, "dot_counts": [14, 4, 13, 15]}
    assert [e["frame"] for e in rec.events] == [16, 28, 40]


def test_arc_polygon_starts_at_three_oclock_and_runs_clockwise() -> None:
    pts = g143.arc_points(100.0, 8.0, 90.0)
    assert pts[0] == [100.0, 0.0]  # 3 o'clock
    outer_end = pts[len(pts) // 2 - 1]
    assert outer_end[0] == pytest.approx(0.0, abs=1e-6) and outer_end[1] == pytest.approx(100.0)
    assert pts[-1] == [92.0, 0.0]


def test_dot_rule_fits_every_box_and_stays_inside() -> None:
    rec = adapters.build(clip())
    for i, b in enumerate(PARAMS["boxes"]):
        (cx, cy), (w, h) = b["center"], b["size"]
        mine = [e for e in rec.entities if e.attrs.get("g1_count_in") == f"box_{i}"]
        assert len(mine) == b["dot_count"]
        for d in mine:
            dx, dy = d.track[0]["x"] - cx, d.track[0]["y"] - cy
            assert abs(dx) <= w / 2 - g143.RIM - g143.CELL / 2 + 1e-6
            assert abs(dy) <= h / 2 - g143.RIM - g143.CELL / 2 + 1e-6
    # The tightest footprint (150 x 150) still holds the most dots (15).
    assert len(g143.cells(150.0, 150.0)) == 16
    assert g143.dot_cells("x", 0, 150.0, 150.0, 15) == g143.dot_cells("x", 0, 150.0, 150.0, 15)
    with pytest.raises(ValueError):
        g143.dot_cells("x", 0, 150.0, 150.0, 17)


def test_count_check_on_a_drawn_record() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, 0))]
    assert g143.g1_check(rec, frames) == []
    bad = copy.deepcopy(rec)
    bad.entities = [e for e in bad.entities if e.id != "dot_3_0"]
    assert g143.g1_check(bad, frames) == ["box_3: source shows 15 dots, record 14"]


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(dict(PARAMS, target_index=0)))
    assert np.array_equal(np.asarray(render(a, 16)), np.asarray(render(b, 16)))
    assert not np.array_equal(np.asarray(render(a, 55)), np.asarray(render(b, 55)))


def test_design_copies_agree_with_adapter() -> None:
    assert (design.ARC_START, design.ARC_DONE) == (g143.ARC_START, g143.ARC_DONE)
    assert all(design.arc_end(f) == g143.arc_end(f) for f in range(56))
    assert (design.CELL, design.RIM) == (g143.CELL, g143.RIM)
    for w, h in ((150.0, 150.0), (300.0, 155.0), (233.0, 289.0)):
        assert design.cells(w, h) == g143.cells(w, h)
    # Two light frames side by side still clear each other at the closest source gap (30 px).
    assert 2 * (design.FRAME_GAP + design.FRAME_W) < 30 * design.S


def test_frame_perimeter_follows_the_arc_angle() -> None:
    a, b = 1.0, 0.5
    assert design.perimeter_point(a, b, 0.0) == pytest.approx((1.0, 0.0))
    assert design.perimeter_point(a, b, 90.0) == pytest.approx((0.0, -0.5), abs=1e-9)
    path = design.perimeter_path(a, b, 0.0, 360.0)
    assert len(path) == 6 and path[1] == (1.0, -0.5) and path[-1] == pytest.approx((1.0, 0.0))
    ang = math.degrees(math.atan2(b, a))
    assert design.perimeter_path(a, b, 10.0, ang + 1)[1] == (1.0, -0.5)


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "box" not in text and "dot" not in text and "seedlings" in text
