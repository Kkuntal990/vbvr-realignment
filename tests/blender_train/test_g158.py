"""G-158 record, calibration and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g158
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g158.py"
V8 = (
    "The image contains multiple points. First identify every hollow point (outlined and not "
    "filled), then circle each hollow point with a red ring. Show the complete solution step "
    "by step."
)
PARAMS = {
    "points": [
        {"type": "solid", "position": [374.0, 743.0]},
        {"type": "solid", "position": [790.0, 687.0]},
        {"type": "solid", "position": [208.0, 372.0]},
        {"type": "hollow", "position": [599.0, 454.0]},
        {"type": "hollow", "position": [453.0, 268.0]},
    ],
    "hollow_indices": [3, 4],
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-158", "00000281", "G-158_x/t/x_00000281/ground_truth.mp4", V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_record_timing_and_rings() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 80 and rec.fps == 16.0
    rings = [e for e in rec.entities if e.kind == "marker_ring"]
    assert [e.attrs["target"] for e in rings] == ["point_3", "point_4"]
    for e in rings:
        assert [s["visible"] for s in e.track].index(True) == g158.REVEAL == 22
        assert e.answer_dependent
    assert rec.flags == []


def test_ring_ramp_matches_measurement() -> None:
    # Median measured opacity over 199 staged clips (frames 22, 32, 42, 52, 62).
    measured = {22: 0.104, 32: 0.298, 42: 0.533, 52: 0.754, 62: 0.928}
    for f, a in measured.items():
        assert g158.ring_alpha(f) == pytest.approx(a, abs=0.005)
    assert g158.ring_alpha(11) == 0 and g158.ring_alpha(72) == 1
    assert g158.ring_alpha(g158.REVEAL - 1) < 0.1 <= g158.ring_alpha(g158.REVEAL)


def test_answer_blind_first_frame_and_no_hollow() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(dict(PARAMS, hollow_indices=[4])))
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    none = dict(
        points=[{"type": "solid", "position": p["position"]} for p in PARAMS["points"]],
        hollow_indices=[],
    )
    rec = adapters.build(clip(none))
    assert "no_hollow" in rec.flags and not any(e.kind == "marker_ring" for e in rec.entities)


def test_calibrate_measures_radius_from_pixels() -> None:
    truth = adapters.build(clip())
    for e in truth.entities:
        if e.kind != "marker_ring":
            e.geom.params["r"] = 64.0
    r = g158.measure_radius(np.asarray(render(truth, 0)))
    assert r == pytest.approx(64, abs=1.5)
    rec = g158.calibrate(adapters.build(clip()), np.asarray(render(truth, 0)))
    assert rec.scene["radius_source"] == "calibrated"


def test_prompt_rules_match_v8() -> None:
    out = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in out
        out = out.replace(old, new)
    assert "point" not in out and "red ring" in out
