"""G-194 adapter and design invariants (two rings moved to concentric at the centre)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g194.py"
V8 = (
    "The scene shows two circles.\nKeep both circles unchanged in size and color. Only move "
    "their positions.\nMove both circles until they share the same center point (concentric "
    "circles) exactly at the center of the image."
)
# Staged clip 00000014.
P14 = {
    "outer_radius": 401,
    "inner_radius": 128,
    "outer_color": [250, 190, 212],
    "inner_color": [250, 190, 212],
    "outer_start_position": [415, 307],
    "inner_start_position": [882, 716],
}


def clip(params: dict, cid: str = "00000014") -> SourceClip:
    return SourceClip("G-194", cid, f"G-194_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_tree() -> ast.Module:
    return ast.parse(DESIGN.read_text())


def design_constant(name: str):
    for node in design_tree().body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_staged_clip_record() -> None:
    rec = adapters.build(clip(P14))
    assert rec.frames == 40 and rec.fps == 16.0
    outer, inner = rec.entity("outer_ring"), rec.entity("inner_ring")
    assert outer.geom.params == {"r": 401.0, "width": 8.0}
    assert outer.state(0) == outer.state(5) == {"x": 415.0, "y": 307.0}
    # Measured on the source: t = 0.517 on frame 20 (15 / 29).
    assert inner.state(20)["x"] == pytest.approx(882 + (512 - 882) * 15 / 29, abs=0.01)
    assert outer.state(34) == inner.state(39) == {"x": 512.0, "y": 512.0}
    assert rec.flags == [] and rec.answer["same_colour"]
    assert [e["frame"] for e in rec.events] == [5, 34]


def test_different_colours_are_kept_and_flagged() -> None:
    rec = adapters.build(clip({**P14, "inner_color": [0, 0, 128]}))
    assert rec.entity("inner_ring").color == (0, 0, 128)
    assert rec.flags == ["ring_colours_differ"]


def test_first_frame_is_answer_blind() -> None:
    # The answer (the centre) is the same for every clip; frame 0 depends on starts only.
    a = adapters.build(clip(P14))
    assert all(e.state(0) == {"x": e.attrs["start"][0], "y": e.attrs["start"][1]}
               for e in a.entities)  # fmt: skip


def test_prompt_rules_match_v8_and_drop_abstract_nouns() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    assert "circle" not in text
    assert "embroidery hoops" in text and "exactly at the center of the image" in text


def test_centred_bounds_are_symmetric_about_the_goal() -> None:
    # Re-implements designs.g194.centred_bounds (the module imports bpy at build time only,
    # but its package imports bpy): mirrored extents put the goal at the image centre.
    rec = adapters.build(clip(P14))
    k = 10.0 / (2 * 401)
    hx = max(abs((s["x"] - 512) * k) + e.attrs["radius"] * k + 0.35
             for e in rec.entities for s in e.track)  # fmt: skip
    assert hx == pytest.approx((882 - 512) * k + 128 * k + 0.35)
    src = DESIGN.read_text()
    assert 'inspection_camera(bounds, "top"' in src
    assert "y0 - 0.35, x1, y1 + 0.35" in src
