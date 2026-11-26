"""O-10 record, geometry and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o10
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o10.py"
V8 = [
    "Complete the A:B :: C:? shape-style analogy. Apply the same style transformation to the "
    "right shape in the second row.",
    "Follow the analogy A:B :: C:?. Apply the same style transformation to the second-row "
    "right shape.",
    "In this A:B :: C:? analogy, apply the same style change to the second-row shape as in "
    "the first row.",
]
CENTRES = [[160, 256], [864, 256], [160, 768], [864, 768]]


def params(sym_ab: str, sym_cd: str, s_from: str, s_to: str) -> dict:
    col = [159, 191, 95]
    syms = [sym_ab, sym_ab, sym_cd, sym_cd]
    styles = [s_from, s_to, s_from, s_to]
    return {
        "transformation_type": "x_to_y",
        "style_from": s_from,
        "style_to": s_to,
        "objects": [
            {"symbol": s, "center": c, "color": col, "style": st}
            for s, c, st in zip(syms, CENTRES, styles)
        ],
    }


def clip(p: dict) -> SourceClip:
    return SourceClip("O-10", "00000035", "O-10_x/t/x_00000035/ground_truth.mp4", V8[0], p)


def design_constant(name: str):
    """A module-level constant of the design (it imports bpy, so it is parsed, not run)."""
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for t in node.targets:
            value = eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
            if isinstance(t, ast.Name) and t.id == name:
                return value
            if isinstance(t, ast.Tuple):
                for el, v in zip(t.elts, value):
                    if isinstance(el, ast.Name) and el.id == name:
                        return v
    raise KeyError(name)


def test_record_steps_and_answer() -> None:
    rec = adapters.build(clip(params("star", "heart", "thick_outline", "filled")))
    assert rec.frames == 60 and rec.fps == 16.0
    copy, d = rec.entity("cell_D_copy"), rec.entity("cell_D")
    assert [s["visible"] for s in copy.track].index(True) == o10.COPY_STEP == 15
    assert [s["visible"] for s in d.track].index(True) == o10.ANSWER_STEP == 30
    assert not copy.track[30]["visible"] and d.answer_dependent
    assert copy.attrs["style"] == "thick_outline" and d.attrs["style"] == "filled"
    assert d.geom.type == "poly" and copy.geom.params["width"] == 6
    q = rec.entity("question_mark")
    assert q.track[14]["visible"] and not q.track[15]["visible"]
    assert rec.answer == {"symbol": "heart", "style": "filled", "width": None}
    assert rec.flags == []


def test_invisible_change_has_one_step() -> None:
    rec = adapters.build(clip(params("L_shape", "circle", "solid_outline", "dashed_outline")))
    ids = [e.id for e in rec.entities]
    assert "cell_D_copy" not in ids
    assert [s["visible"] for s in rec.entity("cell_D").track].index(True) == 15
    assert set(rec.flags) == {"no_visible_change", "dashed_or_dotted_drawn_solid"}
    assert [e["frame"] for e in rec.events] == [15]


def test_answer_hidden_until_the_step() -> None:
    rec = adapters.build(clip(params("square", "oval", "outline", "very_thick_outline")))
    d, copy, c = rec.entity("cell_D"), rec.entity("cell_D_copy"), rec.entity("cell_C")
    assert not any(s["visible"] for s in d.track[:30])
    assert copy.geom == c.geom and copy.attrs["cutter"] == c.attrs["cutter"]
    first = np.asarray(render(rec, 0))
    assert np.array_equal(first, np.asarray(render(rec, 14)))
    assert not np.array_equal(first, np.asarray(render(rec, 15)))


def test_measured_symbol_extents() -> None:
    # Bounding boxes measured on filled source cells (inclusive pixel corners).
    want = {"square": (-80, 80, -80, 80), "rectangle": (-112, 112, -56, 56),
            "heart": (-56, 56, -40, 80), "pentagon": (-76, 76, -80, 65),
            "minus": (-80, 80, -20, 20)}  # fmt: skip
    for sym, (x0, x1, y0, y1) in want.items():
        pts = np.array(o10.cutter(sym, "filled")["polygon"])
        assert pts[:, 0].min() == pytest.approx(x0, abs=1.0), sym
        assert pts[:, 0].max() == pytest.approx(x1, abs=1.0), sym
        assert pts[:, 1].min() == pytest.approx(y0, abs=1.0), sym
        assert pts[:, 1].max() == pytest.approx(y1, abs=1.0), sym


def test_stroke_centrelines_sit_inside_the_edge() -> None:
    # PIL draws outlines inside the shape: a w px stroke's centre is (w - 1) / 2 px in.
    for w in (2, 4, 6, 8):
        (loop,) = o10.stroke_loops("minus", w)
        assert min(p[0] for p in loop) == pytest.approx(-80 + (w - 1) / 2, abs=0.3)
    assert len(o10.stroke_loops("plus", 4)) == 2  # both rectangles, with their seams
    assert len(o10.stroke_loops("crescent", 4)) == 2


def test_cutter_holes_follow_the_stroke_width() -> None:
    thin = o10.cutter("square", "thin_outline")["loops"][0]["holes"][0]
    thick = o10.cutter("square", "very_thick_outline")["loops"][0]["holes"][0]
    # Hole edge = outer pixel edge (-80.5) + stroke width.
    assert min(p[0] for p in thin) == pytest.approx(-78.5, abs=0.3)
    assert min(p[0] for p in thick) == pytest.approx(-72.5, abs=0.3)
    assert len(o10.cutter("crescent", "outline")["loops"]) == 2
    assert len(o10.cutter("plus", "outline")["loops"]) == 1  # union, seams not manufactured
    # A filled crescent is the crescent, not the full disc.
    cres = np.array(o10.cutter("crescent", "filled")["polygon"])
    assert cres[:, 0].max() < 80 and len(o10.cutter("crescent", "filled")["loops"]) == 1


def test_thin_cell_is_explain_only_and_not_first() -> None:
    rec = adapters.build(clip(params("arrow", "rhombus", "thin_outline", "very_thick_outline")))
    tasks = [e for e in rec.entities if e.role == "task"]
    assert tasks[0].id == "cell_B" and not tasks[0].attrs["g1_explain_only"]
    assert rec.entity("cell_A").attrs["g1_explain_only"]
    bad = perturb(rec, "recolor")
    assert bad.entities[0].color != rec.entities[0].color


def test_prompt_rules_match_every_template() -> None:
    rules = design_constant("PROMPT_RULES")
    for text in V8:
        chosen = [r for r in rules if r[0][0] in text]
        assert len(chosen) == 1, text
        out = text
        for old, new in chosen[0]:
            assert old in out, old
            out = out.replace(old, new)
        assert "baking boards" in out and "shape" not in out.replace("shape-style", "")


def test_design_constants() -> None:
    assert design_constant("CARD") == "O-10-S1"
    assert design_constant("COPY_STEP") == o10.COPY_STEP
    assert design_constant("ANSWER_STEP") == o10.ANSWER_STEP
