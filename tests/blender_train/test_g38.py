"""G-38 symmetry (shape): record, [col, row] convention, timing, design geometry and prompt."""

from __future__ import annotations

import ast
import dataclasses
import importlib
import math
import sys
from pathlib import Path
from unittest import mock

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g37, g38
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/g38.py"
SOURCE = ROOT / "outputs/omni-train/train-r1/source/G-38"
V8 = (
    "The scene shows a grid with a continuous shape on the left half. Expand the shape "
    "symmetrically to the right half by mirroring it across the vertical axis, creating a "
    "complete symmetric shape."
)
# Staged clip 00001030 (8 x 8, green); ``shape`` is [x, y] = [col, row].
SHAPE = [[0, 5], [0, 6], [1, 4], [1, 5], [1, 7], [2, 4], [2, 5], [2, 6], [2, 7], [3, 6], [3, 7]]
PARAMS = {"grid_size": 8, "shape": SHAPE, "color": [50, 129, 96]}
BLENDER_STUBS = (
    "bpy", "mathutils", "render_designs", "stage", "review_objects", "review_street_signals",
)  # fmt: skip


def clip(params: dict = PARAMS, cid: str = "00001030") -> SourceClip:
    v = f"G-38_symmetry_shape_data-generator/symmetry_shape_task/symmetry_shape_{cid}/x.mp4"
    return SourceClip("G-38", cid, v, V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def design_module():
    """Import the design with Blender stubbed (pure geometry functions only)."""
    names = (
        "think_gen.blender_train.blender.designs.g38",
        "think_gen.blender_train.blender.designs.g37",
    )
    with mock.patch.dict(sys.modules, {k: mock.MagicMock() for k in BLENDER_STUBS}):
        for mod in names:
            sys.modules.pop(mod, None)
        out = importlib.import_module(names[0])
        for mod in names:
            sys.modules.pop(mod, None)
        return out


def test_shape_is_col_row() -> None:
    rec = adapters.build(clip())
    left = [e for e in rec.entities if e.kind == "cell" and not e.answer_dependent]
    assert [(e.attrs["row"], e.attrs["col"]) for e in left] == [(y, x) for x, y in SHAPE]
    assert rec.scene["coords"] == "col_row"
    mirrored = {(e.attrs["row"], e.attrs["col"]) for e in rec.entities if e.answer_dependent}
    assert mirrored == {(y, 7 - x) for x, y in SHAPE}
    assert g37.connected([(y, x) for x, y in SHAPE])


def test_timing_and_draw_order() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 49
    m = next(e for e in rec.entities if e.answer_dependent).track
    assert [s["lit"] for s in m[:6]] == [0.0] * 6 and m[6]["lit"] > 0
    assert m[43]["lit"] < 1.0 and m[44]["lit"] == 1.0
    # Measured on 00001030: 0.496 at frame 24.
    assert m[24]["lit"] == pytest.approx(0.496, abs=0.02)
    # The axis is drawn under the cells (G-38), black, 3 px, 11 on / 4 off.
    ids = [e.id for e in rec.entities]
    assert ids.index("mirror_10") < ids.index("grid") < ids.index("axis") < ids.index("cell_0")
    axis = rec.entity("axis")
    assert axis.color == (0, 0, 0) and axis.geom.params["width"] == 3
    assert g37.axis_dashes(g38.STYLE, 9)[1][0][1] == 15.0


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert "LED floor" in text and "taped centre line" in text and "vertical axis" not in text


def test_every_panel_spans_24px_at_512() -> None:
    d = design_module()
    for n in (8, 12):
        for yaw_deg in (-7.0, 3.5, 7.0):
            for el in (61.0, 67.0):
                loc, target, shift = d.fit_camera(n, math.radians(yaw_deg), math.radians(el))
                for r in range(n):
                    for c in range(n):
                        cx, cy, cz, sx, sy, sz = d.panel_box(*d.cell_xy(r, c, n))
                        pts = [
                            d.project((cx + a * sx / 2, cy + b * sy / 2, cz), loc, target, shift)
                            for a in (-1, 1)
                            for b in (-1, 1)
                        ]
                        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                        assert max(max(xs) - min(xs), max(ys) - min(ys)) >= 25
                        assert 10 < min(xs) and max(xs) < 502 and 10 < min(ys) and max(ys) < 502


@pytest.mark.skipif(not (SOURCE / "00001030").exists(), reason="staged source not present")
def test_g1_passes_and_transposed_reading_fails() -> None:
    video = SOURCE / "00001030" / "ground_truth.mp4"
    rec = adapters.build(clip())
    assert check_clip(rec, video).passed
    assert not check_clip(perturb(rec, "late"), video).passed
    # Reading ``shape`` as [row, col] puts this shape (y = 4-7) in the right half: refused.
    row_col = dataclasses.replace(g38.STYLE, col_row=False)
    with pytest.raises(ValueError):
        g37.build_symmetry(clip(), row_col)
    # The shape transposed (row = x, col = y - 4, kept in the left half): G1 fails.
    wrong = g37.build_symmetry(clip(dict(PARAMS, shape=[[y - 4, x] for x, y in SHAPE])), g38.STYLE)
    assert not check_clip(wrong, video).passed


PALE = "00001316"  # colour (230, 207, 238): 54.6 RGB from the background (low contrast)
PALE_DIRS = [ROOT / "outputs/blender-train-1m/source/G-38", SOURCE]


@pytest.mark.skipif(
    not any((d / PALE).exists() for d in PALE_DIRS), reason="staged source not present"
)
def test_pale_clip_drop_control_rejected_with_strict_explanation() -> None:
    from think_gen.blender_train.params import iter_family

    video = next(d / PALE / "ground_truth.mp4" for d in PALE_DIRS if (d / PALE).exists())
    rec = adapters.build(next(iter_family("G-38", ids={PALE})))
    assert rec.flags == ["low_contrast_source"]
    assert check_clip(rec, video).passed
    assert not check_clip(perturb(rec, "drop"), video).passed
    # At the default explanation tolerance the pale cell is "background": the control passed.
    loose = perturb(rec, "drop")
    loose.scene.pop("g1_explain_tol")
    assert check_clip(loose, video).passed
