"""G-198 record, register flags, G1 supplement and design-geometry tests."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g198
from think_gen.blender_train.blender.designs import g198 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The scene shows multiple triangles on a white background. Identify every triangle that "
    "has a right angle (90°) and mark each one with a red circle; each circle must enclose "
    "only that right-angled triangle, not any other shape. Show the solution step by step."
)
PARAMS = {
    "triangles": [
        {"vertices": [[448, 651], [448, 607], [564, 651]], "color": [130, 54, 114]},
        {"vertices": [[549, 379], [549, 286], [599, 379]], "color": [188, 69, 194]},
        {"vertices": [[762, 250], [762, 155], [823, 250]], "color": [188, 136, 146]},
        {"vertices": [[408, 299], [239, 295], [356, 349]], "color": [86, 194, 196]},
        {"vertices": [[760, 813], [717, 423], [702, 801]], "color": [74, 104, 188]},
        {"vertices": [[210, 437], [258, 443], [276, 867]], "color": [95, 99, 138]},
    ],
    "right_angled_indices": [0, 1, 2],
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-198", "00000220", "G-198_x/t/x_00000220/ground_truth.mp4", V8, params)


def test_record_timing_circles_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 50 and rec.fps == 16.0 and rec.flags == []
    rings = [e for e in rec.entities if e.kind == "answer_ring"]
    assert [e.attrs["target"] for e in rings] == ["tri_0", "tri_1", "tri_2"]
    for e in rings:
        assert [s["visible"] for s in e.track].index(True) == 11
        assert e.track[11]["alpha"] == pytest.approx(1 / 29, abs=1e-3)
        assert e.track[39]["alpha"] == 1.0 and e.track[49]["alpha"] == 1.0
    # Measured on staged clip 00000220: circle fit centre (486.0, 636.0), outer edge 79.5.
    assert (rings[0].track[0]["x"], rings[0].track[0]["y"]) == (486, 636)
    assert rings[0].geom.params["r"] == 79.0
    assert rec.answer == {"right_angled_indices": [0, 1, 2]}


def test_register_flags() -> None:
    p = copy.deepcopy(PARAMS)
    p["triangles"][3]["vertices"] = [[100, 100], [200, 200], [300, 300]]  # collinear
    assert "zero_area" in g198.register(p)
    p = copy.deepcopy(PARAMS)
    p["triangles"][3]["vertices"] = [[450, 620], [470, 640], [470, 600]]  # inside tri_0
    assert "overlap" in g198.register(p)
    p = copy.deepcopy(PARAMS)
    p["triangles"][3]["vertices"] = [[100, 100], [300, 100], [500, 100.4]]  # area 40
    assert "sliver" in g198.register(p)
    p = copy.deepcopy(PARAMS)
    p["triangles"][3]["vertices"] = [[100, 100], [200, 100], [101.5, 180]]  # ~91 deg
    assert "near_right" in g198.register(p)
    assert g198.register(PARAMS) == []


def test_answer_blind_until_the_circles() -> None:
    a = adapters.build(clip())
    p = copy.deepcopy(PARAMS)
    p["right_angled_indices"] = [0]
    b = adapters.build(clip(p))
    for f in range(11):
        assert np.array_equal(np.asarray(render(a, f)), np.asarray(render(b, f)))
    assert not np.array_equal(np.asarray(render(a, 45)), np.asarray(render(b, 45)))


def test_supplement_sees_inventory_and_circles() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, f)) for f in range(rec.frames)]
    assert g198.g1_check(rec, frames) == []
    dropped = copy.deepcopy(rec)
    dropped.entities = [e for e in dropped.entities if e.id != "tri_5"]
    assert any("missing from the record" in r for r in g198.g1_check(dropped, frames))
    uncircled = copy.deepcopy(rec)
    uncircled.entities = [e for e in uncircled.entities if e.id != "circle_2"]
    assert any("red mismatch" in r for r in g198.g1_check(uncircled, frames))


def test_design_copies_agree_with_adapter() -> None:
    assert (design.FADE_START, design.FADE_FRAMES, design.RING_W) == (
        g198.FADE_START, g198.FADE_FRAMES, g198.RING_W)  # fmt: skip
    assert all(design.ring_alpha(f) == g198.ring_alpha(f) for f in range(50))
    v = PARAMS["triangles"][4]["vertices"]
    assert design.incircle(v) == pytest.approx(g198.incircle(v))


def test_growth_keeps_the_angles() -> None:
    v = [[448, 651], [448, 607], [564, 651]]
    w = design.scaled(v, 2.5)
    assert sorted(g198.angles(w)) == pytest.approx(sorted(g198.angles(v)))
    cx, cy = sum(p[0] for p in v) / 3, sum(p[1] for p in v) / 3
    assert sum(p[0] for p in w) / 3 == pytest.approx(cx)
    assert sum(p[1] for p in w) / 3 == pytest.approx(cy)


def test_gap_and_ring_helpers() -> None:
    a = [[0, 0], [10, 0], [0, 10]]
    assert design.tri_gap(a, [[20, 0], [30, 0], [20, 10]]) == pytest.approx(10.0)
    assert design.tri_gap(a, [[5, 1], [30, 0], [20, 10]]) == 0.0
    # A triangle lying across a ring band touches it; one well inside does not.
    assert design.ring_gap([[95, 0], [105, 0], [100, 5]], (0, 0, 100)) == 0.0
    assert design.ring_gap([[0, 0], [10, 0], [0, 10]], (0, 0, 100)) > 50


def test_boundary_radius_reaches_the_vertices() -> None:
    v = [[448, 651], [448, 607], [564, 651]]
    ix, iy, r_in = design.incircle(v)
    for p in v:
        a = math.atan2(p[1] - iy, p[0] - ix)
        assert design.boundary_r(v, ix, iy, a) == pytest.approx(math.dist(p, (ix, iy)), rel=1e-6)
    # Along the inward normal of an edge the boundary is one inradius away.
    assert min(design.boundary_r(v, ix, iy, 2 * math.pi * k / 720) for k in range(720)) == (
        pytest.approx(r_in, rel=1e-3))  # fmt: skip


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "triangle" not in text.replace("triangular", "") and "plate" in text
    assert text.endswith("Show the solution step by step.")
