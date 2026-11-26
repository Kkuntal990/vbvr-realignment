"""O-14 record, geometry and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o13, o14
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render
from think_gen.blender_train.record import TaskRecord

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o14.py"
V8 = [
    "Complete the analogy by revealing the shape with the correct scale and outline style.",
    "Apply the analogy's two-step transformation to the second row, revealing the shape with "
    "the correct scale and outline style.",
    "Apply the analogy's transformation to the second row, revealing the shape with the "
    "correct scale and outline style.",
]


def params(top: str, bottom: str, sc: tuple[str, str], st: tuple[str, str]) -> dict:
    p = {
        "transformation_type": "scale_then_outline",
        "scale_from": sc[0],
        "scale_to": sc[1],
        "style_from": st[0],
        "style_to": st[1],
        "color": [191, 39, 9],
    }
    for k in "abc":
        p[f"shape_{k}"] = top
    for k in "def":
        p[f"shape_{k}"] = bottom
    return p


def clip(p: dict, prompt: str = V8[0]) -> SourceClip:
    return SourceClip("O-14", "00000038", "O-14_x/t/x_00000038/ground_truth.mp4", prompt, p)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    raise KeyError(name)


def shown(rec: TaskRecord, eid: str) -> list[int]:
    return [f for f, s in enumerate(rec.entity(eid).track) if s.get("visible", True)]


def test_timing_and_answer() -> None:
    rec = adapters.build(clip(params("cross", "T_shape", ("huge", "tiny"), ("outline", "filled"))))
    rec.validate()
    assert rec.frames == 90 and rec.fps == 16.0
    assert shown(rec, "cell_E") == list(range(20, 90))
    assert shown(rec, "cell_F_fill") == list(range(45, 57))
    assert shown(rec, "cell_F_blink") == list(range(57, 70))
    assert shown(rec, "cell_F") == list(range(70, 90))
    assert rec.answer == {"symbol": "T_shape", "scale": "tiny", "style": "filled", "width": None}
    assert shown(rec, "question_E") == list(range(20))
    assert shown(rec, "question_F") == list(range(45))


def test_half_sizes() -> None:
    """A medium box is 102.4 px; factors measured on square/circle/minus/plus boxes."""
    assert o14.half("medium") == 51.2
    assert o14.half("tiny") == pytest.approx(30.72)
    assert o14.half("huge") == pytest.approx(97.28)


def test_resizing_outline_keeps_its_stroke() -> None:
    rec = adapters.build(
        clip(params("circle", "square", ("tiny", "huge"), ("thick_outline", "outline")))
    )
    e = rec.entity("cell_E")
    assert e.track[19]["visible"] is False and e.track[20]["visible"]
    assert e.geom.type == "outline" and e.geom.params["width"] == 6
    xs20 = [p[0] for lp in e.track[20]["loops"] for p in lp]
    xs44 = [p[0] for lp in e.track[44]["loops"] for p in lp]
    # stroke centreline at the half-size minus half the stroke (3 px), at both ends
    assert max(xs20) == pytest.approx(o14.half("tiny") - 3 + 0.5, abs=1.0)
    assert max(xs44) == pytest.approx(o14.half("huge") - 3 + 0.5, abs=1.0)
    im = np.asarray(render(rec, 89)).astype(int)
    cx, cy = int(o14.COL_X[1]), int(o14.ROW_Y[1])
    assert np.abs(im[cy, cx] - list(o14.BACKGROUND)).sum() < 10  # hollow centre


def test_templates_and_flags() -> None:
    rec = adapters.build(
        clip(params("minus", "cross", ("small", "tiny"), ("filled", "thick_outline")))
    )
    t = rec.scene["templates"]
    assert set(t) == {"cell_A", "cell_B", "cell_C", "cell_D", "cell_F_fill", "cell_F"}
    assert "fill" in t["cell_F_fill"] and "loops" in t["cell_F"]
    assert len(rec.scene["e_frames"]) == o14.SCALE_END - o14.SHOW_E + 1
    # a tiny cross has 15 px arms: the 9 px projected thick ring closes them
    assert "projected_outline_reads_filled" in rec.flags


def test_prompt_rules_cover_the_three_templates() -> None:
    rules = design_constant("PROMPT_RULES")
    for text in V8:
        hits = [r for r in rules if r[0][0] in text]
        assert len(hits) == 1
        out = text
        for old, new in hits[0]:
            assert out.count(old) == 1
            out = out.replace(old, new)
        assert "projected onto the linen" in out and "the template with the correct" in out


def test_design_symbol_gain_stays_in_the_scale_box() -> None:
    """v4: only the heart (drawn well inside its box) is enlarged, about its own centre."""

    def box(symbol: str, scale: str, g: float = 1.0) -> tuple[float, float, float, float]:
        pts = [p for c in o14.template(symbol, o14.half(scale), "filled")["fill"] for p in c]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        return (cx + (min(xs) - cx) * g, cy + (min(ys) - cy) * g,
                cx + (max(xs) - cx) * g, cy + (max(ys) - cy) * g)  # fmt: skip

    def extent(b: tuple[float, float, float, float]) -> float:
        return max(b[2] - b[0], b[3] - b[1])

    gain = design_constant("SYMBOL_GAIN")
    assert set(gain) == {"heart"}
    g = gain["heart"]
    others = [s for s in o13.SYMBOLS if s != "heart"]
    tiny_min = min(extent(box(s, "tiny")) for s in others)
    # unenlarged, the tiny heart is the outlier (43 x 46 px against >= 58 px)
    assert extent(box("heart", "tiny")) < 0.8 * tiny_min
    assert extent(box("heart", "tiny", g)) >= 0.9 * tiny_min
    # a huge heart stays inside the huge box width and ends above the row label
    # (design: label centred 2.30 world below the cell, letters ~0.18 tall, 0.019 world/px)
    x0, _, x1, y1 = box("heart", "huge", g)
    assert x1 - x0 <= extent(box("square", "huge"))
    assert y1 * 0.019 < 2.30 - 0.09 - 0.05


def test_library_shared_with_o13() -> None:
    assert o14.WIDTH is o13.WIDTH
    assert set(o13.SYMBOLS) >= {"crescent", "heart", "arrow", "L_shape", "T_shape"}


def test_round_trip() -> None:
    rec = adapters.build(
        clip(params("oval", "heart", ("large", "small"), ("thin_outline", "outline")))
    )
    again = TaskRecord.from_dict(rec.to_dict())
    assert again.to_json() == rec.to_json()
