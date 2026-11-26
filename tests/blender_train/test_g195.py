"""G-195 record, size supplement, wrong-answer controls and design-helper tests."""

from __future__ import annotations

import copy
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g195
from think_gen.blender_train.blender.designs import g195 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The scene shows several rectangles with different widths and heights. A rectangle matches "
    "a 2:1 aspect ratio if its longer side is about twice its shorter side, regardless of "
    "orientation. First compare all rectangles and determine which single rectangle is "
    "closest to a 2:1 aspect ratio, then draw one red circle around that rectangle. Do not "
    "circle any other rectangles. Show the complete solution step by step."
)
PARAMS = {
    "rectangles": [
        {"width": 180, "height": 91, "color": [100, 149, 237], "position": [149, 773]},
        {"width": 136, "height": 180, "color": [255, 105, 180], "position": [487, 632]},
        {"width": 123, "height": 149, "color": [52, 73, 94], "position": [677, 376]},
    ],
    "closest_rect_index": 0,
}
ROOT = Path(__file__).resolve().parents[2]


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-195", "00000641", "G-195_x/t/x_00000641/ground_truth.mp4", V8,
                      copy.deepcopy(params))  # fmt: skip


def frames_of(rec) -> list[np.ndarray]:  # noqa: ANN001
    return [np.asarray(render(rec, f)) for f in range(rec.frames)]


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0 and rec.flags == []
    ring = rec.entity("ring")
    assert ring.attrs["target"] == "rect_0" and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g195.RING_VISIBLE == 7
    assert ring.geom.params["r"] == pytest.approx(math.hypot(180, 91) / 2 + 19, abs=1e-3)
    assert ring.track[7]["scale"] == pytest.approx(1 / 29, abs=1e-3)
    assert all(ring.track[f]["scale"] == 1.0 for f in range(35, 48))
    assert (ring.track[0]["x"], ring.track[0]["y"]) == (239.0, 818.5)
    assert rec.answer["target_index"] == 0
    assert min(range(3), key=rec.answer["ratio_error"].__getitem__) == 0


def test_answer_blind_first_frames() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(dict(PARAMS, closest_rect_index=1)))
    assert "target_not_nearest_2to1" in b.flags
    for f in (0, g195.RING_START):
        assert np.array_equal(np.asarray(render(a, f)), np.asarray(render(b, f)))
    assert not np.array_equal(np.asarray(render(a, 47)), np.asarray(render(b, 47)))


def test_register_flags() -> None:
    p = copy.deepcopy(PARAMS)
    p["rectangles"][0]["position"] = [32, 900]
    p["rectangles"][1]["position"] = [230, 760]
    flags = adapters.build(clip(p)).flags
    assert "ring_beyond_canvas" in flags and "ring_over_rect" in flags


def test_size_check_accepts_the_record_and_rejects_a_resized_rectangle() -> None:
    rec = adapters.build(clip())
    frames = frames_of(rec)
    assert g195.g1_check(rec, frames) == []
    bad = copy.deepcopy(rec)
    bad.entity("rect_1").geom.params["w"] += 6
    assert any(r.startswith("rect_1: source box") for r in g195.g1_check(bad, frames))
    bad = copy.deepcopy(rec)
    bad.entities = [e for e in bad.entities if e.id != "rect_2"]
    assert any("missing from the record" in r for r in g195.g1_check(bad, frames))


def _control_module():  # noqa: ANN202
    path = ROOT / "scripts" / "blender_train" / "g195_answer_control.py"
    spec = importlib.util.spec_from_file_location("g195_answer_control", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_wrong_answer_controls_fail_the_size_check_or_the_picture() -> None:
    ctl = _control_module()
    rec = adapters.build(clip())
    frames = frames_of(rec)
    rival = ctl.wrong(rec, "rival_2to1")
    assert g195.g1_check(rival, frames)  # rival recorded 2:1 is caught on the first frame
    for kind in ("ring_moved", "ring_dropped"):
        bad = ctl.wrong(rec, kind)
        assert not np.array_equal(np.asarray(render(bad, 47)), frames[47]), kind


def test_design_copies_agree_with_adapter() -> None:
    assert (design.RING_START, design.RING_FULL, design.RING_VISIBLE) == (
        g195.RING_START, g195.RING_FULL, g195.RING_VISIBLE)  # fmt: skip
    assert all(design.ring_scale(f) == g195.ring_scale(f) for f in range(48))
    assert design.ratio_error(180, 91) == g195.ratio_error(180, 91)


def test_apparent_answer_reads_projected_faces() -> None:
    def quad(w: float, h: float, k: float = 1.0) -> list[tuple[float, float]]:
        return [(0, 0), (w, 0), (w, h * k), (0, h * k)]

    rects = [(180, 91), (136, 180), (123, 149)]
    seen, margin, errs = design.apparent_answer([quad(w, h) for w, h in rects])
    assert seen == 0 and margin > 0.3 and errs[0] == pytest.approx(design.ratio_error(180, 91))
    # The design's elevation keeps the answer; a grazing view would flip this pair.
    k = math.sin(math.radians(design.CAM_ELEV))
    pair = [(200, 100), (100, 160)]
    assert design.apparent_answer([quad(w, h, k) for w, h in pair])[0] == 0
    assert design.apparent_answer([quad(w, h, 0.5) for w, h in pair])[0] == 1


def test_band_points_are_a_pil_circle_outline() -> None:
    band = design.band_points(0.0, 0.0, 1.0, 0.09, n=4)
    assert band[0] == ((1.0, 0.0), (pytest.approx(0.91), 0.0))
    band = design.band_points(0.0, 0.0, 0.05, 0.09, n=4)
    assert all(i == (0.0, 0.0) for _, i in band)  # smaller than its stroke: a filled disc


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "rectangles" not in text and "offcut" in text and "2:1" in text
