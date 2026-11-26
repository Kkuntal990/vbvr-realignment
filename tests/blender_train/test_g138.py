"""G-138 record, calibration and design-constant tests."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g138
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g138.py"
V8 = (
    "The scene shows geometric shapes with different colors. Exactly one color appears only "
    "once, while every other color appears at least twice. First find the shape whose color "
    "is unique, then outline that entire shape with a black contour. Do not add any extra "
    "marks. Show the complete marking process step by step."
)
PARAMS = {
    "shapes": [
        {"type": "rectangle", "color": [229, 107, 22], "center": [755.8, 909.0]},
        {"type": "triangle", "color": [101, 22, 229], "center": [607.9, 215.8]},
        {"type": "polygon", "color": [229, 107, 22], "center": [177.2, 463.5]},
        {"type": "circle", "color": [229, 107, 22], "center": [328.6, 890.1]},
    ],
    "unique_shape_index": 1,
    "unique_color": [101, 22, 229],
}


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-138", "00000032", "G-138_x/t/x_00000032/ground_truth.mp4", V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def phrase_map(text: str, rules: list) -> str:
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_record_timing_answer_and_reveal() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 20 and rec.fps == 16.0
    contour = rec.entity("contour")
    assert contour.attrs["target"] == "shape_1" and contour.answer_dependent
    assert [s["visible"] for s in contour.track].index(True) == g138.REVEAL == 10
    assert contour.geom.type == "outline" and len(contour.geom.params["points"]) == 3
    assert g138.contour_alpha(8) == 0 and g138.contour_alpha(14) == pytest.approx(0.5)
    assert rec.answer["unique_shape_index"] == 1 and rec.flags == []


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip())
    other = dict(PARAMS, unique_shape_index=2)
    b = adapters.build(clip(other))
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    assert not np.array_equal(np.asarray(render(a, 19)), np.asarray(render(b, 19)))


def test_shape_outlines_match_measured_geometry() -> None:
    # Equilateral triangle apex up; hexagon vertex up with h / w = 2 / sqrt(3).
    tri = g138.outline("triangle", g138.size_of("triangle", 120))
    assert tri[0] == [0.0, pytest.approx(-120 * math.sqrt(3) / 4)]
    hexa = np.array(g138.outline("polygon", g138.size_of("polygon", 120)))
    assert np.ptp(hexa[:, 0]) == pytest.approx(120, abs=0.01)
    assert np.ptp(hexa[:, 1]) / np.ptp(hexa[:, 0]) == pytest.approx(2 / math.sqrt(3), abs=1e-3)


def test_seeded_sizes_in_range_and_never_touch() -> None:
    sizes, _ = g138.sizes(clip())
    shapes = PARAMS["shapes"]
    for (w, h), s in zip(sizes, shapes):
        lo, hi = g138.SIZE_RANGE[s["type"]]
        assert w <= hi + 1e-6
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            d = math.dist(shapes[i]["center"], shapes[j]["center"])
            ri = g138.bounding_radius(shapes[i]["type"], sizes[i])
            rj = g138.bounding_radius(shapes[j]["type"], sizes[j])
            assert ri + rj < d
    assert g138.sizes(clip()) == g138.sizes(clip())


def test_calibrate_reads_size_and_alpha_not_position() -> None:
    rec = adapters.build(clip())
    truth = adapters.build(clip())
    tri = truth.entity("shape_1")
    tri.geom = g138.shape_geom("triangle", (140.0, 140.0 * math.sqrt(3) / 2))
    for s in tri.track:
        s["color"] = list(g138.displayed(tri.color, 0.6))
    frame = np.asarray(render(truth, 0))
    out = g138.calibrate(rec, frame)
    t = out.entity("shape_1")
    xs = [p[0] for p in t.geom.params["points"]]
    assert max(xs) - min(xs) == pytest.approx(140, abs=3)
    assert np.abs(np.subtract(t.track[0]["color"], g138.displayed(tri.color, 0.6))).max() <= 3
    assert (t.track[0]["x"], t.track[0]["y"]) == (607.9, 215.8)


def test_prompt_rules_match_v8() -> None:
    out = phrase_map(V8, design_constant("PROMPT_RULES"))
    assert "shape" not in out and "black" not in out and "red contour" in out
    assert "Exactly one color appears only once" in out
