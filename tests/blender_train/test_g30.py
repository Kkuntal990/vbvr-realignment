"""G-30 record, layout and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g30
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g30.py"
PALETTE = [[70, 130, 180], [135, 206, 235], [255, 140, 0], [32, 178, 170], [255, 20, 147],
           [50, 205, 50], [255, 165, 0], [138, 43, 226]]  # fmt: skip
NOUN = {"bar": "bar", "horizontal_bar": "bar", "scatter": "point", "line": "point",
        "area": "point", "pie": "segment"}  # fmt: skip


def clip(chart: str, values: list, ext: str = "max", target: int | None = None,
         cid: str = "00000001") -> SourceClip:  # fmt: skip
    if target is None:
        target = values.index(max(values) if ext == "max" else min(values))
    points = [{"index": k, "value": v, "color": PALETTE[k]} for k, v in enumerate(values)]
    p = {
        "chart_type": chart, "values": values, "extreme_type": ext, "target_index": target,
        "target_value": values[target], "data_points": points,
    }  # fmt: skip
    word = "maximum" if ext == "max" else "minimum"
    noun = NOUN[chart]
    v8 = (f"The scene shows a chart. Find the {word} value {noun} and draw a red "
          f"rectangular border around the corresponding {noun} to highlight it.")  # fmt: skip
    return SourceClip("G-30", cid, f"G-30_x/t/x_{cid}/ground_truth.mp4", v8, p, "")


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    env: dict = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in ("SCENE", name) for t in node.targets
        ):
            exec(compile(ast.Module([node], []), str(DESIGN), "exec"), env)  # noqa: S102
    return env[name]


@pytest.mark.parametrize("chart", sorted(NOUN))
def test_record_timing_mark_and_answer_blind(chart: str) -> None:
    vals = [57, 34, 72, 84, 54]
    a = adapters.build(clip(chart, vals))
    assert a.frames == 48 and a.fps == 16.0
    mark = a.entity("mark")
    assert [s["visible"] for s in mark.track].index(True) == g30.REVEAL == 24
    assert a.entity(a.answer["target"]).attrs["index"] == 3
    b = adapters.build(clip(chart, vals, "min"))
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    assert not np.array_equal(np.asarray(render(a, 47)), np.asarray(render(b, 47)))


def test_vertical_bar_layout_measured_on_00005366() -> None:
    rec = adapters.build(clip("bar", [57, 34, 72, 84, 54, 56, 43, 78], "min"))
    data = rec.scene["data"]
    # Outline boxes 196..239, 282..325, ... (slot 86); max top 226, guarded minimum top 772.
    assert [round(d["bbox"][0]) for d in data] == [196, 282, 368, 454, 540, 626, 712, 798]
    assert round(data[3]["bbox"][1]) == 226 and data[1]["bbox"][1] == 772
    assert data[1]["true_top"] == pytest.approx(801.3)


def test_horizontal_bar_layout_measured_on_00004640() -> None:
    rec = adapters.build(clip("horizontal_bar", [38, 10, 71, 59, 39]))
    data = rec.scene["data"]
    # Outline y 254, 367, 482, 596, 710 (+-1); right edges 468 / guard 187 / 841.
    assert [round(d["bbox"][1]) for d in data] == pytest.approx([254, 368, 482, 596, 710], abs=1)
    assert data[0]["bbox"][2] - 1 == pytest.approx(468, abs=1.5)
    assert data[1]["bbox"][2] - 1 == 187 and data[2]["bbox"][2] - 1 == pytest.approx(841, abs=1)


def test_points_and_pie_geometry() -> None:
    sc = adapters.build(clip("scatter", [44, 11, 51, 70, 90, 73, 63, 77]))
    assert sc.scene["data"][4]["center"] == pytest.approx([533.6, 241.8], abs=1.5)
    ln = adapters.build(clip("line", [57, 72, 91, 56, 99, 53, 90, 29]))
    assert ln.scene["data"][7]["center"] == pytest.approx([773.1, 800.3], abs=1.5)
    pie = adapters.build(clip("pie", [14, 83, 78, 99]))
    angles = [d["angles"] for d in pie.scene["data"]]
    assert angles[0][0] == 0.0 and angles[-1][1] == pytest.approx(360.0)


def test_guard_flag_and_resolved_target() -> None:
    rec = adapters.build(clip("bar", [22, 24, 25, 94, 26], "min", target=2, cid="00001852"))
    assert rec.answer["target_index"] == 0  # re-solved onto the true minimum (D6)
    assert "target_not_extreme" in rec.flags and "min_bar_guard_misleads" in rec.flags
    src = g30.g1_record(clip("bar", [22, 24, 25, 94, 26], "min", target=2, cid="00001852"))
    assert src.answer["target_index"] == 2  # G1 tests the source's own drawing


@pytest.mark.parametrize("chart", ["bar", "scatter", "line", "area"])
def test_drop_control_removes_the_whole_element(chart: str) -> None:
    rec = adapters.build(clip(chart, [57, 34, 72, 84]))
    first = next(e for e in rec.entities if e.role == "task")
    parts = [e.id for e in rec.entities if e.attrs.get("part_of") == first.id]
    assert len(parts) == 1
    ids = {e.id for e in perturb(rec, "drop").entities}
    assert first.id not in ids and not ids & set(parts)


def test_prompt_rules_cover_each_chart_type() -> None:
    rules = design_constant("PROMPT_RULES")
    for chart in NOUN:
        out = clip(chart, [1, 2, 3]).prompt
        for old, new in rules[chart]:
            assert old in out, (chart, old)
            out = out.replace(old, new)
        for word in ("horizontal", "vertical", "pie", "scatter", "line chart", "area"):
            assert word not in out, (chart, word)


def test_dyes_separate_the_two_oranges() -> None:
    dye = design_constant("DYE")
    a, b = np.array(dye[(255, 140, 0)]), np.array(dye[(255, 165, 0)])
    assert np.linalg.norm(a - b) > 80
    assert len({tuple(v) for v in dye.values()}) == 8
