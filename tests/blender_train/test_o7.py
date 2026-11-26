"""O-7 record, geometry, prompt-rule and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o7
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o7.py"
V8 = (
    "The scene shows an analogy A:B :: C:? with two rows of shapes and arrows. On the top row, "
    "the {a} changes color. On the bottom row, the {c} starts with the same source color. "
    "Apply the same color change so the answer shape on the right is the bottom row's shape in "
    "its new color, keeping its shape, size, and position the same while only the color changes."
)
CENTRES = [[255, 256], [769, 256], [255, 768], [769, 768]]


def clip(sym_a: str, sym_c: str, src: list[int], tgt: list[int]) -> SourceClip:
    cols = [src, tgt, src, tgt]
    syms = [sym_a, sym_a, sym_c, sym_c]
    p = {
        "transformation_type": "color_change",
        "source_color": src,
        "target_color": tgt,
        "objects": [{"symbol": s, "center": c, "color": k} for s, c, k in zip(syms, CENTRES, cols)],
    }
    text = V8.format(a=sym_a.replace("_", "-"), c=sym_c.replace("_", "-"))
    return SourceClip("O-7", "00001942", "O-7_x/t/x_00001942/ground_truth.mp4", text, p)


def design_constant(name: str):
    """A module-level constant of the design (it imports bpy, so it is parsed, not run)."""
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name:
            return ast.literal_eval(node.value)
    raise KeyError(name)


def phrase_map(text: str, rules: list) -> str:
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip("cross", "circle", [153, 112, 30], [221, 160, 221]))
    assert rec.frames == 60 and rec.fps == 16.0
    d = rec.entity("cell_D")
    assert [s["visible"] for s in d.track].index(True) == o7.COPY_STEP == 15
    assert d.track[15]["color"] == [153, 112, 30]
    assert d.track[44]["color"] == [221, 160, 221] == d.track[-1]["color"]
    assert d.track[30]["color"] == o7.color_at([153, 112, 30], [221, 160, 221], 30)
    assert d.answer_dependent and not rec.entity("cell_C").answer_dependent
    q = rec.entity("question_mark")
    assert q.track[14]["visible"] and not q.track[15]["visible"]
    assert rec.answer == {"symbol": "circle", "color": [221, 160, 221]}
    assert rec.flags == []


def test_near_identical_colours_flagged() -> None:
    rec = adapters.build(clip("star", "heart", [100, 100, 100], [110, 105, 100]))
    assert rec.flags == ["near_identical_colors"] and rec.scene["color_gap"] < 25


def test_symbol_library_bounds() -> None:
    """Bounding boxes measured on the source (s = 75, int truncation)."""
    expect = {
        "square": (-75, -75, 75, 75),
        "rectangle": (-105, -52, 105, 52),
        "minus": (-75, -18, 75, 18),
        "heart": (-52, -45, 52, 75),
        "star": (-71, -75, 71, 61),
        "hexagon": (-75, -65, 75, 65),
        "rhombus": (-52, -75, 52, 75),
    }
    for sym, (x0, y0, x1, y1) in expect.items():
        pts = np.array(o7.outline(sym))
        assert np.allclose(pts.min(0), (x0, y0), atol=1.6), sym
        assert np.allclose(pts.max(0), (x1, y1), atol=1.6), sym


def test_star_keeps_its_empty_centre() -> None:
    rec = adapters.build(clip("star", "circle", [10, 200, 10], [200, 10, 10]))
    im = np.asarray(render(rec, 0))
    assert tuple(im[256, 255]) == o7.BACKGROUND  # pentagram centre is background
    assert tuple(im[256 - 60, 255]) == (10, 200, 10)  # top point is filled
    prof = rec.scene["profiles"]["0"]
    assert len(prof["body"][0]["holes"]) == 1 and len(prof["face"]) == 5


@pytest.mark.parametrize("sym", o7.SYMBOLS)
def test_profiles_are_closed_and_inset(sym: str) -> None:
    prof = o7.profile(sym)
    assert prof["body"] and prof["face"]
    outer = np.array(prof["body"][0]["outer"])
    for region in prof["face"]:
        f = np.array(region["outer"])
        assert len(f) >= 3
        assert f.min(0)[0] > outer.min(0)[0] and f.max(0)[0] < outer.max(0)[0]


def test_controls_change_the_record() -> None:
    rec = adapters.build(clip("plus", "arrow", [7, 104, 153], [229, 154, 80]))
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_json() != rec.to_json()


def test_prompt_rules_match_the_template() -> None:
    rules = design_constant("PROMPT_RULES")
    for a, c in (("T_shape", "L_shape"), ("minus", "plus"), ("star", "crescent")):
        out = phrase_map(clip(a, c, [1, 2, 3], [200, 100, 50]).prompt, rules)
        assert "light-box sign" in out and "shape and" not in out
        assert "color" in out and "rgb" not in out.lower()


def test_design_refusal_bar_matches_adapter() -> None:
    assert design_constant("MIN_LEGIBLE_RGB") == o7.MIN_LEGIBLE_RGB == 25.0
    assert design_constant("EV") == -1.0
