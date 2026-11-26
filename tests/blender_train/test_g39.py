"""G-39 adapter: object geometry, the sliding box and an answer-blind first frame."""

from __future__ import annotations

import copy
import math

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g39
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

# Source clip 00000007 (staged), measured by gate G1.
PARAMS = {
    "objects": [
        {"shape": "diamond", "color": [196, 167, 163], "size": 129, "angle": 14,
         "center": [254.139232, 512.0]},
        {"shape": "square", "color": [79, 176, 249], "size": 123, "angle": -7,
         "center": [749.965681, 512.0]},
    ],
    "start_index": 0,
    "end_index": 1,
    "direction": "left_to_right",
}  # fmt: skip
PROMPT = (
    "The scene shows two objects, one on the left and one on the right, with a green "
    "attention box around one of the objects. The objects remain stationary and unchanged "
    "throughout. Move the green attention box from its current object to the other object."
)


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-39", "00000007", "G-39_x/t/x_00000007/ground_truth.mp4", PROMPT, params)


def test_record_builds_and_validates() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 25 and rec.fps == 16.0
    assert rec.answer == {"start": "object_0", "end": "object_1", "direction": "left_to_right"}
    assert sum(e.kind == "attention_box_side" for e in rec.entities) == 4


def test_box_half_formula() -> None:
    # Measured: square half-side = size, box half = rotated extent + 30.
    sq = {"shape": "square", "size": 100, "angle": 0, "center": [500, 512]}
    assert abs(g39.box_half(sq) - 130) < 1e-6
    circ = {"shape": "circle", "size": 100, "angle": 20, "center": [500, 512]}
    assert g39.box_half(circ) == 130
    dia = {"shape": "diamond", "size": 100, "angle": 14, "center": [500, 512]}
    assert abs(g39.box_half(dia) - (100 * math.cos(math.radians(14)) + 30)) < 1e-6


def test_triangle_is_the_generator_wedge() -> None:
    tri = {"shape": "triangle", "size": 100, "angle": 0, "center": [500, 512]}
    v = g39.vertices(tri)
    ys = [y for _, y in v]
    assert max(ys) <= -49.9 and min(ys) >= -100.1  # all in the upper half (y down)


def test_box_slides_linearly_between_frames_5_and_19() -> None:
    rec = adapters.build(clip())
    box = rec.scene["box"]
    x0, x1 = PARAMS["objects"][0]["center"][0], PARAMS["objects"][1]["center"][0]
    assert all(abs(box[f][0] - x0) < 0.01 for f in range(g39.MOVE_START + 1))
    assert all(abs(box[f][0] - x1) < 0.01 for f in range(g39.MOVE_END, rec.frames))
    mid = box[12][0]
    assert abs(mid - (x0 + (x1 - x0) * 0.5)) < 0.01


def test_first_frame_is_answer_blind() -> None:
    # The end object (the answer) must not change the first frame.
    other = copy.deepcopy(PARAMS)
    other["objects"][1]["center"] = [700.0, 512.0]
    a = adapters.build(clip())
    b = adapters.build(clip(other))
    box0 = [e.state(0) for e in a.entities if e.kind == "attention_box_side"]
    box0b = [e.state(0) for e in b.entities if e.kind == "attention_box_side"]
    assert [(s["x"], s["y"], s["scale"]) for s in box0] == [
        (s["x"], s["y"], s["scale"]) for s in box0b
    ]
    # The rendered box on frame 0 surrounds the start object only.
    im = np.asarray(render(a, 0))
    h = g39.box_half(PARAMS["objects"][0])
    assert tuple(im[512, round(254.14 - h + 2)]) == g39.BOX_RGB
