"""G-146 record, D6 re-solve, pixel-size supplement, wrong-answer controls and design tests."""

from __future__ import annotations

import copy
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g146
from think_gen.blender_train.blender.designs import g146 as design
from think_gen.blender_train.gate_g1 import compare_frame
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The scene shows axis-aligned squares and rectangles. A square has equal width and "
    "height, while a rectangle does not. First identify all squares, then draw one red "
    "circle around each square. Do not circle any rectangles. Show the complete circling "
    "process step by step."
)
PARAMS = {
    "shapes": [
        {"type": "rectangle", "color": [120, 120, 120], "center": [755.0, 340.0],
         "size": [70.0, 103.0]},
        {"type": "square", "color": [34, 197, 94], "center": [377.0, 548.0],
         "size": [94.0, 94.0]},
        {"type": "square", "color": [255, 215, 0], "center": [427.0, 352.0],
         "size": [191.0, 191.0]},
    ],
    "square_indices": [1, 2],
}  # fmt: skip
# Clip 00000163's defect: a 65 x 65 shape typed "rectangle" and left uncircled.
DEFECT = {
    "shapes": [
        {"type": "square", "color": [0, 0, 255], "center": [300.0, 300.0], "size": [120.0, 120.0]},
        {"type": "rectangle", "color": [30, 144, 255], "center": [700.0, 300.0],
         "size": [90.0, 160.0]},
        {"type": "rectangle", "color": [128, 0, 128], "center": [703.0, 675.0],
         "size": [65.0, 65.0]},
    ],
    "square_indices": [0],
}  # fmt: skip


def clip(params: dict = PARAMS, cid: str = "00000917") -> SourceClip:
    return SourceClip("G-146", cid, f"G-146_x/t/x_{cid}/ground_truth.mp4", V8, params)


def control_module():  # noqa: ANN201
    path = Path(__file__).resolve().parents[2] / "scripts/blender_train/g146_answer_control.py"
    spec = importlib.util.spec_from_file_location("g146_answer_control", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def source_first_frame(rec) -> list[np.ndarray]:  # noqa: ANN001
    """Frame 0 as the source generator fills it (``pixel_span``; the PIL raster used by G1
    fills one more pixel at a half-integer left/top edge)."""
    im = np.zeros((1024, 1024, 3), np.uint8)
    im[:] = g146.BACKGROUND
    for e in rec.entities:
        if e.kind in ("square", "rectangle"):
            x0, x1 = g146.pixel_span(e.track[0]["x"], e.geom.params["w"])
            y0, y1 = g146.pixel_span(e.track[0]["y"], e.geom.params["h"])
            im[y0 : y1 + 1, x0 : x1 + 1] = e.color
    return [im]


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 60 and rec.fps == 16.0 and rec.flags == []
    rings = [e for e in rec.entities if e.kind == "answer_ring"]
    assert [r.attrs["target"] for r in rings] == ["shape_1", "shape_2"]
    r2 = rec.entity("ring_2")
    assert r2.geom.params == {"r": pytest.approx(191 / math.sqrt(2) + 15, abs=1e-3), "width": 10.0}
    assert [s["visible"] for s in r2.track].index(True) == g146.RING_START == 5
    assert r2.track[5]["scale"] == pytest.approx(1 / 26, abs=1e-3)
    assert r2.track[17]["scale"] == pytest.approx(13 / 26, abs=1e-3)
    assert all(s["scale"] == 1.0 for s in r2.track[30:])
    assert rec.answer == {"squares": [1, 2], "source_square_indices": [1, 2],
                          "resolved_squares": []}  # fmt: skip
    # Shapes come first: G1's drop control removes a shape, not a ring.
    assert rec.entities[0].id == "shape_0"
    assert rec.scene["g1_recolor_corner"] is True


def test_equal_sided_rectangle_is_resolved_but_g1_record_follows_source() -> None:
    rec = adapters.build(clip(DEFECT, "00000163"))
    src = g146.g1_record(clip(DEFECT, "00000163"))
    assert "equal_sided_rectangle" in rec.flags
    assert rec.answer["squares"] == [0, 2] and rec.answer["resolved_squares"] == [2]
    assert {e.id for e in rec.entities if e.kind == "answer_ring"} == {"ring_0", "ring_2"}
    assert {e.id for e in src.entities if e.kind == "answer_ring"} == {"ring_0"}
    assert rec.entity("shape_2").kind == "square"
    assert rec.entity("shape_2").attrs["source_type"] == "rectangle"


def test_near_square_rectangle_is_flagged_and_not_circled() -> None:
    p = copy.deepcopy(PARAMS)
    p["shapes"][0]["size"] = [65.0, 66.0]
    rec = adapters.build(clip(p))
    assert rec.flags == ["near_square_rectangle"]
    assert "ring_0" not in {e.id for e in rec.entities}


def test_pixel_span_follows_the_source_fill_rule() -> None:
    # Even sides at integer centres fill one extra pixel; odd sides fill exactly.
    assert g146.pixel_span(755.0, 70.0) == (720, 790)
    assert g146.pixel_span(340.0, 103.0) == (289, 391)
    rec = adapters.build(clip())
    assert g146.g1_check(rec, source_first_frame(rec)) == []


def test_size_check_rejects_a_record_that_makes_a_rectangle_square() -> None:
    p = copy.deepcopy(PARAMS)
    p["shapes"][0]["size"] = [65.0, 66.0]
    rec = adapters.build(clip(p))
    bad = copy.deepcopy(rec)
    bad.entity("shape_0").geom.params["h"] = 65.0
    reasons = g146.g1_check(bad, source_first_frame(rec))
    assert reasons == ["shape_0: drawn 65 x 67 px, record 65 x 65"]


def test_answer_blind_first_frame() -> None:
    rec = adapters.build(clip())
    bare = adapters.build(clip())
    bare.entities = [e for e in bare.entities if not e.answer_dependent]
    for f in range(g146.RING_START):
        assert np.array_equal(np.asarray(render(rec, f)), np.asarray(render(bare, f)))
    assert not np.array_equal(np.asarray(render(rec, 5)), np.asarray(render(bare, 5)))


@pytest.mark.parametrize("kind", ["ring_dropped", "ring_added", "ring_moved"])
def test_wrong_answers_differ_from_the_source(kind: str) -> None:
    rec = g146.g1_record(clip())
    bad = control_module().wrong(rec, kind)
    worst_blob, worst_agree = 0, 1.0
    for f in (17, 30, 59):
        agree, blob = compare_frame(bad, f, np.asarray(render(rec, f)))
        worst_blob = max(worst_blob, blob)
        worst_agree = min([worst_agree] + [v for v in agree.values() if v is not None])
    assert worst_blob > 150 or worst_agree < 0.6


def test_made_square_control_is_caught_by_the_size_check() -> None:
    rec = g146.g1_record(clip())
    bad = control_module().wrong(rec, "made_square")
    assert g146.g1_check(rec, source_first_frame(rec)) == []
    assert g146.g1_check(bad, source_first_frame(rec))


def test_no_rectangle_means_no_choice_control() -> None:
    p = copy.deepcopy(PARAMS)
    p["shapes"][0].update(type="square", size=[70.0, 70.0])
    p["square_indices"] = [0, 1, 2]
    rec = g146.g1_record(clip(p))
    mod = control_module()
    assert mod.wrong(rec, "ring_added") is None and mod.wrong(rec, "ring_dropped") is not None


def test_design_copies_agree_with_adapter() -> None:
    assert (design.RING_START, design.RING_FULL) == (g146.RING_START, g146.RING_FULL)
    assert all(design.ring_scale(f) == g146.ring_scale(f) for f in range(60))
    # Bays of neighbouring envelopes (>= 39 px apart in all 10,000 clips) never touch.
    assert 2 * (design.BAY_GAP + design.BAY_W) < 39.0
    # The steep camera foreshortens a square by at most 3.5 % (sin 75 deg).
    assert math.sin(math.radians(design.CAM_ELEV)) >= 0.965


def test_rounded_rect_and_bay_loops() -> None:
    pts = design.rounded_rect(1.0, 0.5, 0.1)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert max(xs) == pytest.approx(1.0) and min(ys) == pytest.approx(-0.5)
    inner, outer = design.bay_loops(1.0, 0.5, 0.06, 0.07)
    assert len(inner) == len(outer)
    assert max(p[0] for p in inner) == pytest.approx(1.06)
    assert max(p[0] for p in outer) == pytest.approx(1.13)


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "circle" not in text and "envelope" in text
    assert "A square has equal width and height, while a rectangle does not." in text
