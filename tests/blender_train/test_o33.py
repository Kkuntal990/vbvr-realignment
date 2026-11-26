"""O-33 adapter and design invariants (count the objects, then show "Count: N")."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o33
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o33.py"
V8 = (
    "The scene displays various geometric objects scattered across the image. Starting from "
    "any position in the image, systematically count all visible objects in the scene. Count "
    "each object exactly once, highlighting its border when counting that object. After "
    "completing the count, display 'Count: N' in the center of the image, where N is the "
    "total number of objects found in the scene."
)
# Staged clip 00000023.
P23 = {
    "num_objects": 4,
    "object_shape": "mixed",
    "objects": [
        {"symbol": "object", "index": 0, "shape": "triangle", "color": [255, 100, 100],
         "center": [254, 561], "size": 68},
        {"symbol": "object", "index": 1, "shape": "star", "color": [255, 100, 100],
         "center": [620, 461], "size": 97},
        {"symbol": "object", "index": 2, "shape": "square", "color": [255, 200, 100],
         "center": [359, 701], "size": 71},
        {"symbol": "object", "index": 3, "shape": "circle", "color": [100, 150, 255],
         "center": [421, 909], "size": 96},
    ],
}  # fmt: skip


def clip(params: dict, cid: str = "00000023") -> SourceClip:
    return SourceClip("O-33", cid, f"O-33_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip(P23))
    assert rec.frames == 40 and rec.fps == 10.0  # 20 + 5n
    assert rec.answer["count"] == 4
    h2 = rec.entity("highlight_2")
    assert [h2.state(f)["visible"] for f in (19, 20, 24, 25)] == [False, True, True, False]
    cap = rec.entity("caption")
    assert not cap.state(29)["visible"] and cap.state(30)["visible"]
    assert cap.geom.params["text"] == "Count: 4"
    assert [e["frame"] for e in rec.events] == [10, 15, 20, 25, 30]


def test_caption_box_measured() -> None:
    # Box and ink measured on the staged final frames (N = 4 and N = 10).
    assert o33.caption(4)["box"] == [249, 453, 775, 570]
    assert o33.caption(10)["box"] == [213, 453, 810, 570]


def test_raster_draws_highlight_and_caption() -> None:
    rec = adapters.build(clip(P23))
    im = render(rec, 27)  # circle highlighted: yellow ring just inside its edge
    assert im.getpixel((421 - 46, 909)) == (255, 255, 0)
    assert im.getpixel((421, 909)) == (100, 150, 255)
    assert render(rec, 0).getpixel((421 - 46, 909)) == (100, 150, 255)
    fin = render(rec, 39)
    assert fin.getpixel((260, 460)) == (255, 255, 255)  # caption box


def test_highlight_inner_star_tips_are_yellow() -> None:
    rec = adapters.build(clip(P23))
    im = render(rec, 16)  # star (obj 1, size 97) highlighted
    assert im.getpixel((620, 461 - 44)) == (255, 255, 0)  # top tip: solid yellow
    assert im.getpixel((620, 461 + 3)) == (255, 100, 100)  # centre: object colour
    inner = rec.entity("highlight_inner_1")
    assert inner.role == "static" and inner.color == (255, 100, 100)


@pytest.mark.parametrize("n", [2, 10])
def test_extreme_counts(n: int) -> None:
    objs = [
        {"shape": "star", "color": [100, 255, 100], "center": [100 + 80 * k, 100 + 80 * k],
         "size": 50}
        for k in range(n)
    ]  # fmt: skip
    rec = adapters.build(clip({"objects": objs, "num_objects": n}))
    assert rec.frames == 20 + 5 * n


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    assert "lamp" in text and "geometric" not in text and "center of the image" not in text


def test_glyph_check_rejects_wrong_count() -> None:
    import copy

    import numpy as np

    from think_gen.blender_train.gate_g1 import glyph_mismatch

    rec = adapters.build(clip(P23))
    src = np.asarray(render(rec, 39))
    cap = rec.entity("caption")
    assert cap.attrs["g1_glyph_max_px"] == o33.GLYPH_MAX_PX
    assert glyph_mismatch(rec, cap, 39, src) == 0
    for n in (3, 5):
        wrong = copy.deepcopy(rec)
        c = o33.caption(n)
        e = wrong.entity("caption")
        e.geom.params["text"] = c["text"]
        for s in e.track:
            s["x"], s["y"] = c["x"], c["y"]
        assert glyph_mismatch(wrong, e, 39, src) > o33.GLYPH_MAX_PX
