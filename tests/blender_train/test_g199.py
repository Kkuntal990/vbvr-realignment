"""G-199 record, register classes, G1 circle supplement and design-geometry tests."""

from __future__ import annotations

import copy

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g199
from think_gen.blender_train.blender.designs import g199 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = "Circle all intersection points of the line segments with red circles."
PARAMS = {
    "lines": [
        {"start": [156, 143], "end": [601, 606], "color": [144, 90, 101], "thickness": 4},
        {"start": [412, 126], "end": [899, 611], "color": [163, 84, 158], "thickness": 4},
        {"start": [666, 118], "end": [318, 611], "color": [98, 128, 169], "thickness": 7},
        {"start": [134, 413], "end": [647, 883], "color": [101, 168, 151], "thickness": 4},
        {"start": [448, 407], "end": [910, 901], "color": [129, 130, 139], "thickness": 5},
    ],
    "intersections": [[439, 438], [557, 271], [330, 593], [455, 415]],
}  # fmt: skip


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-199", "00000209", "G-199_x/t/x_00000209/ground_truth.mp4", V8, params)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 21 == g199.frame_count(4) and rec.fps == 16.0
    rings = [e for e in rec.entities if e.kind == "answer_ring"]
    assert [[s["visible"] for s in e.track].index(True) for e in rings] == [9, 10, 11, 12]
    assert all(e.answer_dependent for e in rings)
    assert rec.answer["intersections"] == [[439.0, 438.0], [557.0, 271.0], [330.0, 593.0],
                                           [455.0, 415.0]]  # fmt: skip
    assert rec.flags == [] and rec.scene["g1_recolor_corner"] is True


def test_segment_geometry_matches_endpoints() -> None:
    rec = adapters.build(clip())
    for e, ln in zip(rec.entities, PARAMS["lines"]):
        s = e.track[0]
        x1 = s["x"] + e.geom.params["length"] * np.cos(np.radians(s["angle"]))
        y1 = s["y"] - e.geom.params["length"] * np.sin(np.radians(s["angle"]))
        assert (x1, y1) == pytest.approx(tuple(ln["end"]), abs=0.05)
        assert e.geom.params["width"] == ln["thickness"]


def test_register_classes() -> None:
    a = {"start": [100, 500], "end": [900, 500], "thickness": 6}
    # T-junction: the second segment stops 2 px short of the first's centre line, inside the
    # summed half widths (6): the generator labels it (end_on_stroke).
    b = {"start": [500, 100], "end": [500, 498], "thickness": 6}
    reg = g199.classify([a, b], [[500, 500]])
    assert reg["flags"] == ["end_on_stroke"] and reg["matched"] == [0]
    # A shallow side contact left uncircled is refused (touch_uncircled).
    c = {"start": [100, 504], "end": [400, 509], "thickness": 6}
    reg = g199.classify([a, c], [])
    assert "touch_uncircled" in reg["flags"]
    # A clean crossing is neither.
    d = {"start": [300, 100], "end": [300, 900], "thickness": 6}
    assert g199.classify([a, d], [[300, 500]])["flags"] == []


def test_answer_blind_until_the_first_circle() -> None:
    a = adapters.build(clip())
    p = copy.deepcopy(PARAMS)
    p["intersections"] = p["intersections"][:2]
    b = adapters.build(clip(p))
    for f in range(9):
        assert np.array_equal(np.asarray(render(a, f)), np.asarray(render(b, f)))
    assert not np.array_equal(np.asarray(render(a, 11)), np.asarray(render(b, 11)))


def test_circle_supplement_sees_a_missing_circle() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, f)) for f in range(rec.frames)]
    assert g199.g1_check(rec, frames) == []
    bad = copy.deepcopy(rec)
    bad.entities = [e for e in bad.entities if e.id != "circle_3"]
    assert g199.g1_check(bad, frames) and "red mismatch" in g199.g1_check(bad, frames)[0]


def test_design_constants_agree_with_adapter() -> None:
    assert design.FIRST_CIRCLE == g199.FIRST_CIRCLE
    # Rings span the verifier's 24 px floor: diameter >= 60 canvas px.
    assert 2 * design.RING_OUT / design.S >= 60


def test_taut_cords_ride_over_earlier_cords() -> None:
    lines = [
        {"start": [100, 500], "end": [900, 500], "thickness": 6},
        {"start": [500, 100], "end": [500, 900], "thickness": 4},
    ]
    hulls = design.lay_cords(lines)
    r0, r1 = 3 * design.S, 2 * design.S
    assert hulls[0] == [(0.0, r0), (pytest.approx(8.0), r0)]
    # The upper cord clears the lower one at the crossing (s = 4.0 world units)...
    assert design.hull_height(hulls[1], 4.0) == pytest.approx(2 * r0 + r1)
    # ...and is straight from each pin to that point (a taut line, no sag).
    assert design.hull_height(hulls[1], 2.0) == pytest.approx((r1 + 2 * r0 + r1) / 2)
    top = design.surface_height(lines, hulls, 500, 500)
    assert top == pytest.approx(2 * r0 + 2 * r1)
    assert design.surface_height(lines, hulls, 300, 300) == 0.0


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "line segment" not in text and "cords" in text
