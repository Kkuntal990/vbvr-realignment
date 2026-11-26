"""G-49 record, G1 supplement and design-constant tests."""

from __future__ import annotations

import ast
import copy
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g49
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/g49.py"
V8_PLURAL = (
    "The scene shows geometric shapes. Each shape has exactly one missing edge. First locate "
    "the two endpoints of each missing edge, then draw a single straight line segment "
    "connecting them to complete the shape. Do not redraw existing edges or add any extra "
    "lines. Show the drawing process step by step."
)
V8_SINGULAR = (
    "The scene shows a geometric shape. It has exactly one missing edge. First locate the two "
    "endpoints of the missing edge, then draw a single straight line segment connecting them "
    "to complete the shape. Do not redraw existing edges or add any extra lines. Show the "
    "drawing process step by step."
)
PARAMS = {
    "shapes": [
        {
            "type": "quadrilateral",
            "vertices": [[252, 679], [293, 426], [546, 467], [505, 720]],
            "missing_edge_idx": 1,
            "color": [128, 0, 128],
        },
        {
            "type": "triangle",
            "vertices": [[545, 309], [202, 373], [319, 44]],
            "missing_edge_idx": 1,
            "color": [0, 0, 0],
        },
    ]
}


def clip(params: dict = PARAMS, prompt: str = V8_PLURAL) -> SourceClip:
    return SourceClip("G-49", "00000192", "G-49_x/t/x_00000192/ground_truth.mp4", prompt, params)


def design_constants(*names: str) -> dict:
    """Evaluate the design's literal top-level assignments without importing bpy."""
    ns: dict = {}
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in names for t in node.targets
        ):
            exec(compile(ast.Module([node], []), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def answer_control():
    spec = importlib.util.spec_from_file_location(
        "g49_answer_control", ROOT / "scripts/blender_train/g49_answer_control.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_timing_and_entities() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0
    assert g49.drawn_fraction(10) == 0 and g49.drawn_fraction(37) == 1
    assert g49.drawn_fraction(23) == pytest.approx(13 / 27)
    s = rec.entity("stroke_0")
    assert s.answer_dependent and s.geom.params["width"] == 5
    assert [st["visible"] for st in s.track].index(True) == 11
    # The closing edge runs from vertex i to vertex i + 1 of the quadrilateral.
    assert s.attrs["from"] == [293.0, 426.0] and s.attrs["to"] == [546.0, 467.0]
    c = rec.entity("contour_0")
    assert c.attrs["path"][0] == [546.0, 467.0] and c.attrs["path"][-1] == [293.0, 426.0]
    assert len(c.geom.params["loops"]) == 3


def test_raster_draws_the_closing_edge_from_vertex_i() -> None:
    rec = adapters.build(clip())
    first = np.asarray(render(rec, 0)).astype(int)
    mid = np.asarray(render(rec, 23)).astype(int)
    last = np.asarray(render(rec, 47)).astype(int)
    # A point 20 % along the quad's missing top edge from vertex 1.
    x, y = (293 + 0.2 * 253, 426 + 0.2 * 41)
    xi, yi = int(round(x)), int(round(y))
    assert first[yi, xi].sum() > 700 and mid[yi, xi].sum() < 400 and last[yi, xi].sum() < 400
    x, y = (293 + 0.8 * 253, 426 + 0.8 * 41)
    xi, yi = int(round(x)), int(round(y))
    assert mid[yi, xi].sum() > 700 and last[yi, xi].sum() < 400


def test_g1_check_true_and_wrong_answers() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, f)) for f in range(rec.frames)]
    assert g49.g1_check(rec, frames) == []
    ac = answer_control()
    for kind in ac.KINDS:
        wrong = ac.wrong(rec, kind)
        assert wrong is not None
        assert g49.g1_check(wrong, frames), kind
    late = copy.deepcopy(rec)
    for e in late.entities:
        e.track = [e.track[0]] * 9 + e.track[:-9]
    assert g49.g1_check(late, frames)


def test_prompt_rules_match_both_v8_variants() -> None:
    rules = design_constants("PROMPT_RULES")["PROMPT_RULES"]
    for v8, key in ((V8_PLURAL, "plural"), (V8_SINGULAR, "singular")):
        text = v8
        for old, new in rules[key]:
            assert old in text, old
            text = text.replace(old, new)
        assert "kinetic sand table" in text and "line segment" not in text


def test_design_sizes_cover_the_verifier_floor() -> None:
    c = design_constants("GROOVE_HW_PX", "BALL_R_PX", "GROOVE_DEPTH_PX", "RIDGE_H_PX", "PROXY_Z",
                         "S")  # fmt: skip
    # The ball rests on the trough floor and touches the rims, never floats above them.
    r, w, d = c["BALL_R_PX"], c["GROOVE_HW_PX"], c["GROOVE_DEPTH_PX"]
    assert abs((r - d) - math.sqrt(r * r - w * w)) < 1.0
    assert r > w  # the ball covers the groove tip it ploughs
    # Mask proxies sit above the highest rim.
    assert c["PROXY_Z"] > c["RIDGE_H_PX"] * c["S"]
