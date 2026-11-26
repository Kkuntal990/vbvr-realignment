"""G-51 adapter and design invariants (four colours, the fifth revealed on frame 32)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters.g51 import NAMED_RGB, cycle_answers
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g51.py"
V8 = "The colors repeat in a fixed cycle. Predict the next color in the sequence."
# Staged clip 00000012 (rgb schema, circles) and 00000075 (named schema).
P12 = {
    "sequence": [{"color": c, "shape": "circle"} for c in
                 ([110, 31, 203], [116, 37, 141], [110, 31, 203], [116, 37, 141])],
    "answer": {"color": [110, 31, 203], "shape": "circle"},
    "pattern_type": "aba_pattern",
}  # fmt: skip
P75 = {"sequence": ["gold", "pink", "indigo", "gold"], "answer": "pink",
       "pattern_type": "triple_pattern"}  # fmt: skip


def clip(params: dict, cid: str) -> SourceClip:
    return SourceClip("G-51", cid, f"G-51_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_rgb_clip_record() -> None:
    rec = adapters.build(clip(P12, "00000012"))
    assert rec.frames == 64 and rec.fps == 16.0
    ans = rec.entity("answer")
    assert not ans.state(31)["visible"] and ans.state(32)["visible"]
    assert ans.state(32)["x"] == 912 and rec.entity("seq_0").state(0)["x"] == 112
    assert rec.entity("seq_1").color == (116, 37, 141)
    assert rec.entity("empty_slot_0").geom.type == "ring"
    assert rec.answer["period"] == 2 and rec.flags == []
    # Lavender shapes are only visible to G1 by their 2 px outline (see the adapter).
    assert rec.scene["g1_open_px"] == 2
    im = render(rec, 0)
    assert im.getpixel((912, 512)) == (251, 253, 250)  # empty slot interior
    assert im.getpixel((912 - 75, 512)) == (97, 99, 96)  # grey empty-slot outline
    assert render(rec, 32).getpixel((912, 512)) == (110, 31, 203)


def test_named_clip_record() -> None:
    rec = adapters.build(clip(P75, "00000075"))
    assert rec.scene["schema"] == "named"
    assert rec.entity("seq_0").color == NAMED_RGB["gold"] == (252, 213, 0)
    assert rec.answer["name"] == "pink" and rec.answer["period"] == 3
    # A B C A also fits a 4-cycle (next A): the source property flagged, not fixed.
    assert "ambiguous_cycle" in rec.flags
    assert rec.entity("seq_0").geom.params["points"][0] == [-80.0, -80.0]


def test_shortest_cycle() -> None:
    assert cycle_answers(["a", "b", "c", "a"]) == {3: "b", 4: "a"}
    assert cycle_answers(["a", "a", "b", "b"]) == {4: "a"}


@pytest.mark.parametrize("shape", ["square", "triangle", "pentagon", "hexagon"])
def test_every_shape_builds(shape: str) -> None:
    p = {
        "sequence": [{"color": [9 * k, 50, 200], "shape": shape} for k in (1, 2, 1, 2)],
        "answer": {"color": [9, 50, 200], "shape": shape},
        "pattern_type": "alternating",
    }
    rec = adapters.build(clip(p, "00000001"))
    assert rec.scene["shape"] == shape
    assert "near_duplicate_colours" in rec.flags  # 9 RGB apart


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    assert "jar" in text and "sequence" not in text
