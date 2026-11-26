"""O-34 adapter and design invariants (numbered dots joined in order by red lines)."""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o34
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o34.py"
V8 = (
    "The scene shows numbered dots scattered across the image. Connect the dots in numerical "
    "order by drawing red straight lines between them, one line at a time in sequence."
)
CENTERS = [
    [384, 316],
    [376, 618],
    [626, 881],
    [716, 372],
    [143, 586],
    [158, 222],
    [849, 636],
    [192, 791],
]  # fmt: skip  staged clip 00000110


def clip(centers: list, cid: str = "00000110") -> SourceClip:
    objs = [
        {"symbol": "dot", "index": i, "number": i + 1, "center": c, "color": [255, 150, 100],
         "radius": 45, "next_dot_index": None}
        for i, c in enumerate(centers)
    ]  # fmt: skip
    p = {"num_dots": len(objs), "connection_type": "sequential", "line_color": [255, 80, 80],
         "objects": objs}  # fmt: skip
    return SourceClip("O-34", cid, f"O-34_x/t/x_{cid}/ground_truth.mp4", V8, p)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_record_timing() -> None:
    rec = adapters.build(clip(CENTERS))
    assert rec.frames == 115 and rec.fps == 10.0  # 15 (n - 1) + 10
    assert [e["frame"] for e in rec.events] == [5, 20, 35, 50, 65, 80, 95]
    line = rec.entity("line_3_4")
    assert not line.state(34)["visible"] and line.state(35)["visible"]
    assert rec.answer["order"] == list(range(1, 9))


def test_four_dots() -> None:
    rec = adapters.build(clip(CENTERS[:4]))
    assert rec.frames == 55


def test_lines_under_dots_and_numbers() -> None:
    rec = adapters.build(clip(CENTERS))
    im = render(rec, 114)
    # The 1->2 line runs through dot 1's rim region but the dot is drawn on top.
    assert im.getpixel((380, 470)) == (255, 80, 80)
    assert im.getpixel((384 - 40, 316)) == (255, 150, 100)
    # Number ink sits low in the dot (measured y -7..31 from the centre).
    assert im.getpixel((384, 316 + 20)) == (255, 255, 255)
    assert o34.digit_anchor(1, 384, 316)[1] > 316 - 30


def test_flags() -> None:
    rec = adapters.build(clip([[200, 200], [500, 200], [800, 200], [500, 600]]))
    assert "collinear_overlap" not in rec.flags
    assert "line_crosses_dot" not in rec.flags
    rec = adapters.build(clip([[200, 200], [800, 200], [500, 200], [500, 600]]))
    assert "collinear_overlap" in rec.flags and "line_crosses_dot" in rec.flags


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    assert "sprinkler" in text and "dots" not in text


def test_glyph_check_rejects_swapped_numbers() -> None:
    import copy

    import numpy as np

    from think_gen.blender_train.gate_g1 import glyph_mismatch

    rec = adapters.build(clip(CENTERS))
    src = np.asarray(render(rec, 0))
    e1 = rec.entity("number_1")
    assert glyph_mismatch(rec, e1, 0, src) == 0
    wrong = copy.deepcopy(rec)
    w1 = wrong.entity("number_1")
    w1.geom.params["text"] = "2"
    x, y = o34.digit_anchor(2, *CENTERS[0])
    for s in w1.track:
        s["x"], s["y"] = x, y
    assert glyph_mismatch(wrong, w1, 0, src) > o34.GLYPH_MAX_PX
