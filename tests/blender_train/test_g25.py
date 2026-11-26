"""G-25 adapter and design invariants (rotate in place, then slide right into the outline)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.blender.designs import g25 as design
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g25.py"
V8 = (
    "The scene shows objects on the left side and dashed target outlines on the right side. "
    "The dashed target outlines remain completely stationary. For each object, first rotate "
    "it in place to match the orientation of its corresponding dashed target outline, then "
    "move it horizontally to the right so that it aligns exactly with and fits within its "
    "corresponding dashed target outline."
)
# Staged clip 00000063 (48 frames): four objects in two rows.
OBJECTS = [
    {"id": 0, "shape": "triangle", "color": [255, 165, 0], "size": 57, "start_angle": -22,
     "end_angle": 21, "start_center": [391.149499, 577.2472], "end_center": [686.054535, 577.2472]},
    {"id": 1, "shape": "hexagon", "color": [255, 255, 224], "size": 63, "start_angle": 6,
     "end_angle": -17, "start_center": [140.746253, 337.945465],
     "end_center": [450.701765, 337.945465]},
    {"id": 2, "shape": "circle", "color": [100, 200, 150], "size": 46, "start_angle": 0,
     "end_angle": 0, "start_center": [324.579643, 337.945465],
     "end_center": [568.087079, 337.945465]},
    {"id": 3, "shape": "square", "color": [255, 80, 80], "size": 133, "start_angle": 3,
     "end_angle": -19, "start_center": [181.622912, 577.2472],
     "end_center": [450.701765, 577.2472]},
]  # fmt: skip


def clip(objects: list[dict] = OBJECTS) -> SourceClip:
    return SourceClip("G-25", "00000063", "G-25_x/t/x_00000063/ground_truth.mp4", V8,
                      {"objects": objects})  # fmt: skip


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_clip_record_timing() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0
    tri = rec.entity("object_0")
    # Record angles are counter-clockwise (y up): source angle -22 -> +22.
    assert tri.state(0)["angle"] == 22 and tri.state(8)["angle"] == 22
    assert tri.state(19)["angle"] == -21 and tri.state(47)["angle"] == -21
    assert tri.state(13)["angle"] == pytest.approx(22 - 43 * 5 / 11, abs=1e-3)
    assert tri.state(20)["x"] == pytest.approx(391.15, abs=0.01)
    assert tri.state(39)["x"] == pytest.approx(686.05, abs=0.01)
    assert tri.state(30)["x"] == pytest.approx(391.149 + 294.905 * 10 / 19, abs=0.01)
    assert all(s["y"] == pytest.approx(577.25, abs=0.01) for s in tri.track)
    tgt = rec.entity("target_2")
    assert tgt.geom.type == "ring" and tgt.geom.params["r"] == 48.0
    assert "objects_overtake" not in rec.flags  # both rows keep their order


def test_diamond_is_a_square_of_circumradius_size() -> None:
    from think_gen.blender_train.adapters.g25 import outline

    pts = outline("diamond", 50)
    assert all(math.hypot(x, y) == pytest.approx(50, abs=1e-3) for x, y in pts)
    assert pts[0] == [pytest.approx(35.355, abs=1e-3), pytest.approx(-35.355, abs=1e-3)]


def test_answer_blind_first_frame() -> None:
    other = [dict(o, end_angle=-o["end_angle"], end_center=[o["end_center"][0] + 20,
                                                             o["end_center"][1]])
             for o in OBJECTS]  # fmt: skip
    a, b = adapters.build(clip()), adapters.build(clip(other))
    for i in range(4):
        assert a.entity(f"object_{i}").state(0) == b.entity(f"object_{i}").state(0)


def test_prompt_rules_match_v8() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PROMPT_RULES"
    )  # fmt: skip
    out = phrase_map(V8, rules)
    assert "object" not in out and "hand tools" in out and "For each tool" in out


def test_size_floor_keeps_order() -> None:
    rec = adapters.build(clip())
    sizes = design.tool_sizes(rec)
    effs = [design.eff_of(e) for e in rec.entities if e.kind == "spinning_object"]
    floor = max(design.MIN_EFF, min(effs))
    assert min(sizes) == pytest.approx(floor * design.S * design.TOOL_SCALE)
    assert sorted(range(4), key=lambda i: sizes[i]) == sorted(range(4), key=lambda i: effs[i])


def test_overtaking_tool_lifts_over_and_lands() -> None:
    # Two tools in one row swap order while sliding: the later one lifts over the earlier.
    objs = [
        {"id": 0, "shape": "triangle", "color": [255, 0, 0], "size": 60, "start_angle": 0,
         "end_angle": 10, "start_center": [300.0, 500.0], "end_center": [600.0, 500.0]},
        {"id": 1, "shape": "square", "color": [0, 0, 255], "size": 50, "start_angle": 0,
         "end_angle": 5, "start_center": [120.0, 500.0], "end_center": [850.0, 500.0]},
    ]  # fmt: skip
    rec = adapters.build(clip(objs))
    assert "objects_overtake" in rec.flags
    lift = design.lift_plan(rec, design.tool_sizes(rec))
    assert not any(lift[0]) and max(lift[1]) > 0
    assert lift[1][0] == 0 and lift[1][-1] == 0
