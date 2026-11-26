"""G-50 record, G1 supplement and design-constant tests."""

from __future__ import annotations

import ast
import copy
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g50
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/g50.py"
V8_PLURAL = (
    "The scene shows geometric shapes. One straight edge of each shape has an irregular "
    "spurious spline curve drawn on top of it. First identify the spurious spline curve(s), "
    "then smoothly fade out the spline curve(s) while keeping the original straight edge(s) "
    "unchanged. Keep the shapes fixed and do not add any new lines. Show the complete removal "
    "process step by step."
)
V8_SINGULAR = V8_PLURAL.replace("The scene shows geometric shapes.", "The scene shows a "
                                "geometric shape.").replace("of each shape", "of the shape")  # fmt: skip


def wave(a: list, b: list, amp: float, n: int = 51) -> list[list[float]]:
    """A synthetic spline over edge a-b (the generator's 51 points)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = (b - a) / np.linalg.norm(b - a)
    nrm = np.array([-u[1], u[0]])
    t = np.linspace(-0.1, 1.1, n)
    pts = a + t[:, None] * (b - a) + (amp * np.sin(t * 14))[:, None] * nrm
    return [[round(float(x)), round(float(y))] for x, y in pts]


PARAMS = {
    "shapes": [
        {
            "type": "triangle",
            "vertices": [[471, 633], [317, 899], [625, 900]],
            "fill_color": [200, 200, 200],
            "outline_color": [0, 0, 139],
            "edge_index": 1,
            "spline_type": "wave",
            "spline_points": wave([317, 899], [625, 900], 60),
        },
        {
            "type": "quadrilateral",
            "vertices": [[120, 120], [420, 140], [400, 420], [140, 400]],
            "fill_color": [255, 182, 193],
            "outline_color": [0, 0, 0],
            "edge_index": 0,
            "spline_type": "wave",
            "spline_points": wave([120, 120], [420, 140], 45),
        },
    ]
}


def clip(params: dict = PARAMS, prompt: str = V8_PLURAL) -> SourceClip:
    return SourceClip("G-50", "00000598", "G-50_x/t/x_00000598/ground_truth.mp4", prompt, params)


def design_constants(*names: str) -> dict:
    """Evaluate the design's literal top-level assignments (in order) without importing bpy."""
    ns: dict = {}
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in names for t in node.targets
        ):
            exec(compile(ast.Module([node], []), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def design_function(name: str):
    """A pure-numpy helper of the design module, compiled without its bpy imports."""
    tree = ast.parse(DESIGN.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    ns = {"np": np, "math": __import__("math")}
    exec(compile(ast.Module(keep, []), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns[name]


def answer_control():
    spec = importlib.util.spec_from_file_location(
        "g50_answer_control", ROOT / "scripts/blender_train/g50_answer_control.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_timing_and_entities() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0
    assert g50.curve_alpha(5) == 1 and g50.curve_alpha(43) == 0
    assert g50.curve_alpha(24) == pytest.approx(0.5)
    s = rec.entity("streak_0")
    assert s.answer_dependent and len(s.geom.params["loops"]) == 50
    assert [st["visible"] for st in s.track].index(False) == g50.FADE_END
    assert rec.entity("border_0").attrs["g1_explain_only"]
    assert [e.id for e in rec.entities][:2] == ["tile_0", "border_0"]


def test_g1_check_true_and_wrong_answers() -> None:
    rec = adapters.build(clip())
    frames = [np.asarray(render(rec, f)) for f in range(rec.frames)]
    assert g50.g1_check(rec, frames) == []
    assert g50.curve_alpha_read(rec, rec.entity("streak_0"), frames, 24) == pytest.approx(
        0.5, abs=0.03
    )
    ac = answer_control()
    for kind in ac.KINDS:
        assert g50.g1_check(ac.wrong(rec, kind), frames), kind
    late = copy.deepcopy(rec)
    for e in late.entities:
        e.track = [e.track[0]] * 9 + e.track[:-9]
    assert g50.g1_check(late, frames)


def test_prompt_rules_match_both_v8_variants() -> None:
    rules = design_constants("COMMON_RULES", "PROMPT_RULES")["PROMPT_RULES"]
    for v8, key in ((V8_PLURAL, "plural"), (V8_SINGULAR, "singular")):
        text = v8
        for old, new in rules[key]:
            assert old in text, old
            text = text.replace(old, new)
        assert "spline" not in text and "terrazzo" in text
    assert "Keep the inlay fixed" in text


def test_inset_geometry() -> None:
    inset = design_function("inset")
    tri = [[0.0, 0.0], [100.0, 0.0], [0.0, 100.0]]
    inner = np.asarray(inset(tri, 10.0))
    # Each inset vertex lies 10 px from both of its adjacent edges, inside the triangle.
    assert inner[0] == pytest.approx([10.0, 10.0], abs=1e-6)
    assert inner[:, 0].min() > 0 and inner[:, 1].min() > 0
    star = [[50 + (40 if k % 2 == 0 else 16) * np.cos(np.pi / 2 + k * np.pi / 5),
             50 - (40 if k % 2 == 0 else 16) * np.sin(np.pi / 2 + k * np.pi / 5)]
            for k in range(10)]  # fmt: skip
    assert len(inset(star, 3.0)) == 10
