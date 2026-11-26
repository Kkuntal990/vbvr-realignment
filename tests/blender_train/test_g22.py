"""G-22 adapter: identical objects, outline conventions, the sliding box, prompt rules."""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g22
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

# Source clip 00001487 (fitting set), measured: square half-side 114, box outer half 202.5.
PARAMS = {"shape": "square", "color": [100, 255, 150], "size": 114, "angle": 9,
          "direction": "right_to_left"}  # fmt: skip
PROMPT = (
    "The scene shows two identical objects, with a green attention box around the right "
    "object. The objects remain stationary and unchanged throughout. Move the green "
    "attention box from the right object to the left object."
)


def phrase_map(text: str, rules: list) -> str:
    """``blender.common.phrase_map`` semantics (that module needs bpy)."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def clip(params: dict = PARAMS, prompt: str = PROMPT) -> SourceClip:
    return SourceClip("G-22", "00001487", "G-22_x/t/x_00001487/ground_truth.mp4", prompt, params)


def test_record_builds_and_validates() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 31 and rec.fps == 16.0
    assert rec.answer == {"start": "object_1", "end": "object_0", "direction": "right_to_left"}
    objs = [e for e in rec.entities if e.kind != "attention_box_side"]
    assert [(e.state(0)["x"], e.state(0)["y"]) for e in objs] == [(256.0, 512.0), (768.0, 512.0)]
    assert objs[0].geom == objs[1].geom and objs[0].color == objs[1].color


def test_outline_conventions() -> None:
    # Square: half-side = size; diamond: axis-aligned square of half-side size / sqrt(2);
    # hexagon: pointy top; triangle: a vertex at y-up angle 90 - angle.
    sq = g22.vertices("square", 100, 0)
    assert abs(max(abs(x) for x, _ in sq) - 100) < 1e-9
    assert abs(max(abs(y) for _, y in sq) - 100) < 1e-9
    dia = g22.vertices("diamond", 100, 0)
    assert all(abs(abs(x) - 100 / math.sqrt(2)) < 1e-9 for x, _ in dia)
    hexa = g22.vertices("hexagon", 100, 0)
    assert abs(min(y for _, y in hexa) + 100) < 1e-9  # a vertex straight up (screen y down)
    tri = g22.vertices("triangle", 100, -30)
    assert any(abs(math.degrees(math.atan2(-y, x)) - 120) < 1e-6 for x, y in tri)
    assert g22.vertices("circle", 100, 0) is None


def test_box_half_formula() -> None:
    assert abs(g22.box_half("square", 114) - 202.5) < 1.0  # measured 202.5 (00001487)
    assert abs(g22.box_half("circle", 76) - 116.5) < 1e-9  # measured 116.5 (00001379)
    assert abs(g22.box_half("diamond", 87) - 102.5) < 0.6  # measured 102.5 (00002801)
    # Triangles / hexagons: largest |x|, |y| of the rotated vertices + pad (G1 on 200 clips).
    assert abs(g22.box_half("hexagon", 96, 18) - 134.0) < 1.0  # measured 134 (00000143)
    assert abs(g22.box_half("triangle", 100, 48) - 138.0) < 1.0  # measured 138 (00000053)
    assert abs(g22.box_half("triangle", 90, 57) - 130.0) < 1.0  # measured 130 (00000022)


def test_box_slides_linearly_between_frames_8_and_22() -> None:
    rec = adapters.build(clip())
    box = rec.scene["box"]
    assert all(abs(box[f][0] - 768) < 1e-6 for f in range(g22.MOVE_START + 1))
    assert all(abs(box[f][0] - 256) < 1e-6 for f in range(g22.MOVE_END, rec.frames))
    assert abs(box[15][0] - 512) < 1e-6
    assert len({b[1] for b in box}) == 1  # constant size


def test_first_frame_box_surrounds_the_start_object_only() -> None:
    rec = adapters.build(clip())
    im = np.asarray(render(rec, 0))
    h = g22.box_half("square", 114)
    assert tuple(im[512, round(768 - h + 2)]) == g22.BOX_RGB
    assert tuple(im[512, round(256 - h + 2)]) != g22.BOX_RGB


def test_prompt_rules_map_both_templates() -> None:
    other = PROMPT.replace("right object", "@").replace("left object", "right object")
    other = other.replace("@", "left object")
    for text in (PROMPT, other):
        out = phrase_map(text, g22.PROMPT_RULES)
        assert "object" not in out
        assert out.startswith("The scene shows two identical soap dishes, with a green")
        assert out.count("soap dish.") == 2 and "soap dish to the" in out
