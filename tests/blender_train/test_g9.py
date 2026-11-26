"""G-9 adapter: geometry formulas, highlight timing and an answer-blind first frame."""

from __future__ import annotations

import copy

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g9
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

# Source clip 00000030 (staged), measured by gate G1.
PARAMS = {
    "regions": [
        {"id": 0, "type": "circle", "position": "left"},
        {"id": 1, "type": "rectangle", "position": "right"},
    ],
    "shapes": [
        {"type": "trapezoid", "color": [215, 229, 114], "region_id": 0, "position": [340, 519],
         "size": 97, "is_target": False},
        {"type": "circle", "color": [70, 53, 153], "region_id": 0, "position": [190, 397],
         "size": 98, "is_target": False},
        {"type": "trapezoid", "color": [61, 153, 53], "region_id": 1, "position": [757, 633],
         "size": 85, "is_target": True},
        {"type": "circle", "color": [132, 30, 153], "region_id": 1, "position": [622, 511],
         "size": 84, "is_target": False},
        {"type": "triangle", "color": [114, 129, 229], "region_id": 1, "position": [757, 389],
         "size": 86, "is_target": False},
    ],
    "target_region_id": 1,
    "target_shape_type": "trapezoid",
}  # fmt: skip
PROMPT = (
    "Outline all trapezoids in the square region with a green border. "
    "Only outline objects within that region."
)


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-9", "00000030", "G-9_x/t/x_00000030/ground_truth.mp4", PROMPT, params)


def test_record_builds_and_validates() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 20 and rec.fps == 16.0
    kinds = [e.kind for e in rec.entities]
    assert kinds.count("green_outline") == 1
    assert rec.answer["targets"] == ["shape_2"]
    assert {e.role for e in rec.entities if e.id.startswith("region")} == {"static"}


def test_shape_formulas() -> None:
    # Fitted on 553 shapes: trapezoid top s, bottom 1.5 s, height s; triangle side s.
    trap = g9.outline("trapezoid", 100)
    xs, ys = [p[0] for p in trap], [p[1] for p in trap]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == (150.0, 100.0)
    tri = g9.outline("triangle", 100)
    assert abs((max(p[1] for p in tri) - min(p[1] for p in tri)) - 86.60) < 0.01


def test_highlight_hidden_then_ramps_to_final() -> None:
    rec = adapters.build(clip())
    h = rec.entity("highlight_2")
    assert h.answer_dependent
    assert not any(h.state(f)["visible"] for f in range(g9.ONSET))
    assert all(h.state(f)["visible"] for f in range(g9.ONSET, rec.frames))
    reds = [h.state(f)["color"][0] for f in range(g9.ONSET, g9.DONE + 1)]
    assert reds == sorted(reds, reverse=True) and reds[-1] == 0


def test_first_frame_is_answer_blind() -> None:
    other = copy.deepcopy(PARAMS)
    for s in other["shapes"]:
        s["is_target"] = s["region_id"] == 0 and s["type"] == "circle"
    other["target_region_id"], other["target_shape_type"] = 0, "circle"
    a = np.asarray(render(adapters.build(clip()), 0))
    b = np.asarray(render(adapters.build(clip(other)), 0))
    assert np.array_equal(a, b)


def test_band_is_a_ring() -> None:
    rec = adapters.build(clip())
    im = np.asarray(render(rec, rec.frames - 1))
    # Shape interior keeps its colour; the edge carries the green outline.
    assert tuple(im[633, 757]) == (61, 153, 53)
    assert tuple(im[633 + 42, 757]) == g9.FINAL_RGB
