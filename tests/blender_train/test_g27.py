"""G-27 record, layout and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g27
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g27.py"
DATA = {
    "Marketing": {"Charger": 3285, "Camera": 2522, "Speaker": 4733, "Earbuds": 2119},
    "Logistics": {"Charger": 2503, "Camera": 1698, "Speaker": 4323, "Earbuds": 1295},
    "Sales": {"Charger": 2970, "Camera": 2969, "Speaker": 3187, "Earbuds": 927},
    "Total": {"Charger": 8758, "Camera": 7189, "Speaker": 12243, "Earbuds": 4341},
}
PARAMS = {
    "row_category": "Department",
    "row_items": ["Marketing", "Logistics", "Sales", "Total"],
    "col_category": "Product",
    "col_items": ["Charger", "Camera", "Speaker", "Earbuds"],
    "data": DATA,
    "target_row": "Sales",
    "target_col": "Earbuds",
    "target_value": 927,
    "search_direction": "column",
    "search_type": "min",
    "search_item": "Earbuds",
    "data_type": "expense",
}  # source 00000888
V8 = (
    "The scene shows an expense table. Find the minimum value within the column corresponding "
    "to the Product 'Earbuds' and draw a red rectangular border around the corresponding cell "
    "to highlight it. Ignore the Total row."
)


def clip(**over) -> SourceClip:
    return SourceClip("G-27", "00000888", "G-27_x/t/x_00000888/ground_truth.mp4", V8,
                      dict(PARAMS, **over), "")  # fmt: skip


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_record_timing_mark_and_target() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0
    mark = rec.entity("mark")
    assert [s["visible"] for s in mark.track].index(True) == g27.REVEAL == 24
    assert rec.answer["target"] == "value_2_3" == mark.attrs["target"]
    assert "tied_extreme" not in rec.flags and "target_not_extreme" not in rec.flags


def test_table_layout_measured_on_00000888() -> None:
    rec = adapters.build(clip())
    # 4 data rows (incl. Total): top 257, rows 100 px; data columns 156 px from x 320.
    assert rec.scene["table_top"] == 257 and rec.scene["table_bottom"] == 757
    assert rec.scene["col_x"] == [80, 320, 476, 632, 788, 944]
    assert rec.scene["cells"]["2,3"] == [788, 557, 944, 657]
    # Dark-pixel box measured (342, 398, 453, 430) for "3285" at Bold 42: same centre; the
    # font's ink box is a few px wider than the thresholded pixels (anti-aliased edges).
    box = rec.entity("value_0_0").geom.params["bbox"]
    assert (box[0] + box[2]) / 2 == pytest.approx(397.5, abs=1)
    assert (box[1] + box[3]) / 2 == pytest.approx(414, abs=1)
    assert 0 <= (box[2] - box[0]) - (453 - 342) <= 6
    # The red border sits on the cell's own border box, 7 px drawn inward.
    red = np.asarray(render(rec, 47)).astype(int)
    ys, xs = np.nonzero((red[..., 0] > 200) & (red[..., 1] < 60))
    assert (xs.min(), ys.min(), xs.max(), ys.max()) == pytest.approx((788, 557, 943, 656), abs=1)


def test_five_row_table_is_centred() -> None:
    rows = ["Q1", "Q2", "Q3", "Q4", "Total"]
    data = {r: {"A": i + 1, "B": 10 + i, "C": 20 + i} for i, r in enumerate(rows)}
    rec = adapters.build(clip(row_items=rows, col_items=["A", "B", "C"], data=data,
                              target_row="Q1", target_col="A", target_value=1,
                              search_item="A", row_category="Quarter"))  # fmt: skip
    assert rec.scene["table_top"] == 207 and rec.scene["col_x"][2] == 528


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(target_row="Logistics", target_value=1295))
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    assert not np.array_equal(np.asarray(render(a, 47)), np.asarray(render(b, 47)))


def test_tie_flag() -> None:
    data = {r: dict(v) for r, v in DATA.items()}
    data["Logistics"]["Earbuds"] = 927
    rec = adapters.build(clip(data=data))
    assert "tied_extreme" in rec.flags


def test_controls_change_the_record() -> None:
    rec = adapters.build(clip())
    assert "value_0_0" not in {e.id for e in perturb(rec, "drop").entities}
    late = perturb(rec, "late").entity("mark")
    assert [s["visible"] for s in late.track].index(True) > 24


def test_design_reads_text_sizes_from_the_record() -> None:
    # Blender's Python has no PIL and the pods no DejaVu fonts: the design must not measure.
    names = set()
    for node in ast.walk(ast.parse(DESIGN.read_text())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    assert not any("raster" in n or n.startswith("PIL") for n in names), names
    rec = adapters.build(clip())
    assert rec.scene["row_category_ink"][0] > rec.scene["row_category_ink"][1] > 0


def test_prompt_rules() -> None:
    out = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in out
        out = out.replace(old, new)
    assert out.startswith("On an office desk, a clipboard holds an expense table printed")
    assert "Ignore the Total row." in out and "'Earbuds'" in out
