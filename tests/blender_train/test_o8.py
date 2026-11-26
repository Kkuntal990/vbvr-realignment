"""O-8 record, geometry, prompt-rule and design-constant tests."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o8
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o8.py"
V8 = (
    "The image shows a visual analogy A:B :: C:? using simple shapes. A and C are the original "
    "shapes, B shows shape A after a rotation, and ? is the unknown result. Generate the missing "
    "shape at the ? position gradually, keeping its size and position unchanged."
)
CENTRES = [[240, 256], [784, 256], [240, 768], [784, 768]]


def clip(sym_a: str, sym_c: str, rot: float, color: list[int] | None = None) -> SourceClip:
    col = color or [191, 89, 38]
    syms = [sym_a, sym_a, sym_c, sym_c]
    rots = [0.0, rot, 0.0, rot]
    p = {
        "transformation_type": "rotation",
        "rotation_angle": rot,
        "objects": [
            {"symbol": s, "center": c, "color": col, "rotation": r}
            for s, c, r in zip(syms, CENTRES, rots)
        ],
    }
    return SourceClip("O-8", "00000143", "O-8_x/t/x_00000143/ground_truth.mp4", V8, p)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name:
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip("rectangle", "octagon", 60))
    assert rec.frames == 72 and rec.fps == 16.0
    d = rec.entity("cell_D")
    assert [s["visible"] for s in d.track].index(True) == o8.COPY_STEP == 12
    assert d.track[12]["angle"] == 0 and d.track[59]["angle"] == -60 == d.track[-1]["angle"]
    assert d.track[35]["angle"] == pytest.approx(-60 * 23 / 47, abs=1e-3)
    assert rec.entity("cell_B").track[0]["angle"] == -60
    assert rec.answer == {"symbol": "octagon", "rotation_cw": 60.0}
    q = rec.entity("question_mark")
    assert q.track[11]["visible"] and not q.track[12]["visible"]


def test_dot_turns_clockwise_with_the_shape() -> None:
    """Measured: the dot sits at 135 deg (y up) at rest and at 135 - R after the turn."""
    rec = adapters.build(clip("triangle", "kite", 60))
    for eid, cell, want in (("dot_A", "cell_A", 135.0), ("dot_B", "cell_B", 75.0)):
        dt, c = rec.entity(eid).track[0], rec.entity(cell).track[0]
        a = math.degrees(math.atan2(-(dt["y"] - c["y"]), dt["x"] - c["x"]))
        assert a == pytest.approx(want, abs=0.05)
        assert math.hypot(dt["x"] - c["x"], dt["y"] - c["y"]) == pytest.approx(79.2, abs=0.1)
    im = np.asarray(render(rec, 0))
    x, y = rec.entity("dot_B").track[0]["x"], rec.entity("dot_B").track[0]["y"]
    assert tuple(im[int(y), int(x)]) == (0, 0, 0)


def test_symmetry_flags() -> None:
    assert o8.symmetry_order("hexagon") == 6 and o8.symmetry_order("kite") == 1
    rec = adapters.build(clip("hexagon", "square", 180))
    assert rec.flags == ["outline_symmetric_example", "outline_symmetric_answer"]
    assert adapters.build(clip("hexagon", "square", 45)).flags == []


@pytest.mark.parametrize("sym", o8.SYMBOLS)
def test_outline_bounds(sym: str) -> None:
    pts = np.array(o8.outline(sym))
    assert np.abs(pts).max() <= 1.4 * 80 + 1.5
    assert len(pts) >= 3


def test_measured_new_symbols() -> None:
    """Kite, chevron and parallelogram vertices traced from the source (s = 80)."""
    kite = np.array(o8.outline("kite"))
    assert np.allclose(kite.min(0), (-32, -80), atol=1.6)
    assert np.allclose(kite.max(0), (32, 48), atol=1.6)
    par = np.array(o8.outline("parallelogram"))
    assert np.allclose(par.min(0), (-104, -80), atol=1.6)
    assert np.allclose(par.max(0), (104, 80), atol=1.6)


def test_controls_change_the_record() -> None:
    rec = adapters.build(clip("cross", "heart", 97.5))
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_json() != rec.to_json()
    dropped = perturb(rec, "drop")
    assert "dot_A" not in {e.id for e in dropped.entities}


def test_prompt_rules_match_the_constant_prompt() -> None:
    out = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in out, old
        out = out.replace(old, new)
    assert "rotary tables" in out and "dot" not in out and "marker" not in out
    assert "(" not in out  # v8 dropped the shape-name parentheticals; none are reintroduced


def test_guard_clears_before_the_copy_step() -> None:
    a, z = design_constant("SLIDE_FRAMES")
    assert z == o8.COPY_STEP and a < z
