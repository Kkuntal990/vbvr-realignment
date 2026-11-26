"""G-29 record, layout-formula and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g29
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g29.py"
CASES = {
    "bar": (
        {
            "chart_type": "bar",
            "values": [17543.0, 27733.0, 20698.0, 13686.0, 20483.0],
            "metadata": {"_type": "ChartMetadata"},
            "extreme_type": "max",
            "target_index": 1,
            "target_value": 27733.0,
        },  # fmt: skip
        "The scene shows a bar chart titled 'Weekly Website Visit Statistics' with Day of "
        "Week on the x-axis and Visits on the y-axis. Find the day with the highest visits and "
        "draw a red rectangular border around the corresponding bar to highlight it.",
        "The scene shows a bar chart. Find the day with the highest visits and draw a red "
        "rectangular border around the corresponding bar to highlight it.",
    ),
    "pie": (
        {
            "chart_type": "pie",
            "values": [20.6, 21.9, 32.8, 24.8],
            "metadata": {"_type": "ChartMetadata"},
            "extreme_type": "max",
            "target_index": 2,
            "target_value": 32.8,
        },  # fmt: skip
        "The scene shows a pie chart titled 'Product Category Sales Share 2024'. Find the "
        "category with the largest sales and draw a red rectangular border around the "
        "corresponding segment to highlight it.",
        "The scene shows a pie chart. Find the category with the largest sales and draw a red "
        "rectangular border around the corresponding segment to highlight it.",
    ),
    "scatter": (
        {
            "chart_type": "scatter",
            "values": [75.0, 84.7, 89.0],
            "x_values": [74.9, 85.3, 96.4],
            "metadata": {"_type": "ChartMetadata"},
            "extreme_type": "max",
            "target_index": 2,
            "target_value": 89.0,
        },  # fmt: skip
        "The scene shows a scatter chart titled 'Correlation Analysis: Math vs Physics Scores' "
        "with Math Score on the x-axis and Physics Score on the y-axis. Find the point with the "
        "highest physics score and draw a red rectangular border around the corresponding "
        "point to highlight it.",
        "The scene shows a scatter chart. Find the point with the highest physics score and "
        "draw a red rectangular border around the corresponding point to highlight it.",
    ),
    "line": (
        {
            "chart_type": "line",
            "values": [59.8, 60.4, 60.5, 62.0],
            "metadata": {"_type": "ChartMetadata"},
            "extreme_type": "max",
            "target_index": 3,
            "target_value": 62.0,
        },  # fmt: skip
        "The scene shows a line chart titled 'Stock Closing Price Trend (30 Days)' with Day on "
        "the x-axis and Closing Price on the y-axis. Find the point with the highest closing "
        "price and draw a red rectangular border around the corresponding point to highlight "
        "it.",
        "The scene shows a line chart. Find the point with the highest closing price and draw "
        "a red rectangular border around the corresponding point to highlight it.",
    ),
}


def clip(chart: str, **over) -> SourceClip:
    params, raw, v8 = CASES[chart]
    p = dict(params, **over)
    return SourceClip("G-29", "00000073", "G-29_x/t/x_00000073/ground_truth.mp4", v8, p, raw)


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


@pytest.mark.parametrize("chart", sorted(CASES))
def test_record_timing_mark_and_target(chart: str) -> None:
    rec = adapters.build(clip(chart))
    assert rec.frames == 48 and rec.fps == 16.0
    mark = rec.entity("mark")
    assert [s["visible"] for s in mark.track].index(True) == g29.REVEAL == 24
    assert mark.answer_dependent and mark.attrs["target"] == rec.answer["target"]
    target = rec.entity(rec.answer["target"])
    assert target.role == "task" and target.attrs["index"] == CASES[chart][0]["target_index"]
    assert rec.scene["chart_type"] == chart and rec.flags == []


@pytest.mark.parametrize("chart", sorted(CASES))
def test_answer_blind_first_frame(chart: str) -> None:
    a = adapters.build(clip(chart))
    b = adapters.build(clip(chart, target_index=0))
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    assert not np.array_equal(np.asarray(render(a, 47)), np.asarray(render(b, 47)))


def test_bar_layout_formula() -> None:
    rec = adapters.build(clip("bar"))
    data = rec.scene["data"]
    # Slot int(618 / n) from x = 204, bar width slot // 2 (measured edges 204..265, 327..388).
    assert [d["bbox"][0] for d in data] == [204, 327, 450, 573, 696]
    assert data[0]["bbox"][2] - data[0]["bbox"][0] == 62
    # Max at the top tick (233), minimum drawn with the 24 px guard, true top at 713.
    assert data[1]["bbox"][1] == 233 and data[3]["bbox"][1] == 689
    assert data[3]["true_top"] == 713
    ticks = [rec.entity(f"ytick_label_{k}").attrs["text"] for k in range(6)]
    assert ticks == ["27733", "24924", "22114", "19305", "16495", "13686"]


def test_tick_label_x_by_length() -> None:
    assert [g29.tick_label_x(s) for s in ("9", "-3", "7.4", "4403", "62.0", "27733")] == [
        134, 115, 96, 76, 77, 56,
    ]  # fmt: skip
    # Captions start at 512 - 0.3 * size * len (measured title and x-title origins).
    assert g29.centred_x("Weekly Website Visit Statistics", 48) == pytest.approx(65.6)


def test_min_bar_guard_flag() -> None:
    rec = adapters.build(clip("bar", values=[1000.0, 1100.0, 30000.0], target_index=0,
                              extreme_type="min", target_value=1000.0))  # fmt: skip
    assert "min_bar_guard_misleads" in rec.flags


def test_pie_wedges_clockwise_from_noon() -> None:
    rec = adapters.build(clip("pie"))
    angles = [d["angles"] for d in rec.scene["data"]]
    assert angles[0][0] == 0.0 and angles[-1][1] == pytest.approx(360.0)
    assert angles[2][1] - angles[2][0] == pytest.approx(360 * 32.8 / 100.1)


def test_prompt_rules_cover_each_chart_type() -> None:
    rules = design_constant("PROMPT_RULES")
    for chart, (_, _, v8) in CASES.items():
        out = phrase_map(v8, rules[chart])
        assert out != v8
    assert "rectangular" not in phrase_map(CASES["pie"][2], rules["pie"])


@pytest.mark.parametrize("chart", ["line", "scatter", "bar"])
def test_drop_control_removes_the_whole_element(chart: str) -> None:
    from think_gen.blender_train.gate_g1 import perturb

    rec = adapters.build(clip(chart))
    first = next(e for e in rec.entities if e.role == "task")
    parts = [e.id for e in rec.entities if e.attrs.get("part_of") == first.id]
    assert len(parts) == 1  # the black rim drawn over the fill
    ids = {e.id for e in perturb(rec, "drop").entities}
    assert first.id not in ids and not ids & set(parts)


def test_line_runs_rim_to_rim() -> None:
    rec = adapters.build(clip("line"))
    seg, p0 = rec.entity("line_0"), rec.entity("point_0")
    gap = (
        (seg.track[0]["x"] - p0.track[0]["x"]) ** 2 + (seg.track[0]["y"] - p0.track[0]["y"]) ** 2
    ) ** 0.5
    assert gap == pytest.approx(p0.geom.params["r"], abs=0.02)


def test_label_decimals_match_measured_sources() -> None:
    # Line: fewest decimals keeping the six labels distinct (00006828, 00000717-like, 00004728).
    assert g29.tick_labels(4.9, 9.7, "line")[0] == "10"
    assert g29.tick_labels(0.7, 5.4, "line")[0] == "5.4"
    assert g29.tick_labels(52.3, 52.7, "line")[0] == "52.70"
    # A maximum of -0.0 prints "0.0" (ticks built up from the minimum, 00007592).
    assert g29.tick_labels(-2.1, -0.0, "line")[0] == "0.0"
    # Scatter: .0f only for a step under 2 (00004214), else .1f (00000461).
    assert g29.tick_labels(72.3, 82.2, "scatter")[0] == "82"
    assert g29.tick_labels(75.0, 89.0, "scatter")[1] == "86.2"
    # Line values: .2f when two print alike at .1f (00005064).
    assert g29.value_labels([52.1, 52.0, 51.1, 52.0, 51.2], "line")[0] == "52.10"
    assert g29.value_labels([-0.3, 1.3, 2.2], "line") == ["-0.3", "1.3", "2.2"]
