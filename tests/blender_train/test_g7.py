"""G-7 return to correct bin: record, timing, slots, refusal, gantry plan and prompt."""

from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g7
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/g7.py"
BLENDER_STUBS = ("bpy", "bmesh", "mathutils", "render_designs", "stage")
V8 = (
    "Move each item into the bin that matches its color. Only move items, do not change "
    "anything else."
)
# Staged clip 00000002.
PARAMS = {
    "bins": [
        {"id": 0, "color": [190, 225, 207], "x": 256, "y": 204},
        {"id": 1, "color": [254, 177, 178], "x": 512, "y": 204},
        {"id": 2, "color": [10, 63, 60], "x": 768, "y": 204},
    ],
    "items": [
        {"color": [190, 225, 207], "shape": "square", "bin_index": 0, "size": 60,
         "initial_x": 454, "initial_y": 871, "final_x": 209, "final_y": 202},
        {"color": [254, 177, 178], "shape": "square", "bin_index": 1, "size": 60,
         "initial_x": 64, "initial_y": 945, "final_x": 473, "final_y": 213},
        {"color": [10, 63, 60], "shape": "square", "bin_index": 2, "size": 60,
         "initial_x": 864, "initial_y": 415, "final_x": 726, "final_y": 207},
        {"color": [10, 63, 60], "shape": "circle", "bin_index": 2, "size": 60,
         "initial_x": 778, "initial_y": 716, "final_x": 761, "final_y": 202},
    ],
}  # fmt: skip


def clip(params: dict = PARAMS, cid: str = "00000002") -> SourceClip:
    v = f"G-7_return_to_correct_bin_data-generator/t/return_to_correct_bin_{cid}/x.mp4"
    return SourceClip("G-7", cid, v, V8, params)


def design_module(name: str = "g7"):
    """Import a design module with Blender stubbed (pure geometry and motion only)."""
    with mock.patch.dict(sys.modules, {k: mock.MagicMock() for k in BLENDER_STUBS}):
        for mod in ("g4", name):
            sys.modules.pop(f"think_gen.blender_train.blender.designs.{mod}", None)
        out = importlib.import_module(f"think_gen.blender_train.blender.designs.{name}")
        for mod in ("g4", name):
            sys.modules.pop(f"think_gen.blender_train.blender.designs.{mod}", None)
        return out


def test_record_frames_and_timing() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 42 == g7.frames_for(4) and rec.fps == 16.0
    assert [ev["frame"] for ev in rec.events] == [12, 20, 28, 36]
    it = rec.entity("item_1").track
    assert (it[13]["x"], it[13]["y"]) == (64, 945)  # waits for its turn
    assert it[14]["x"] == pytest.approx(64 + (512 - 64) / 7, abs=0.01)  # 1/7 on frame 14
    assert rec.answer["bins"] == {"item_0": "bin_0", "item_1": "bin_1", "item_2": "bin_2",
                                  "item_3": "bin_2"}  # fmt: skip


def test_shipped_slots_versus_source_finals() -> None:
    shipped, src = adapters.build(clip()), g7.g1_record(clip())
    assert (shipped.entity("item_2").track[-1]["x"], shipped.entity("item_3").track[-1]["x"]) == (
        768 - g7.SLOT_DX, 768 + g7.SLOT_DX)  # fmt: skip
    assert shipped.entity("item_0").track[-1]["x"] == 256  # alone in its bin: centred
    assert (src.entity("item_3").track[-1]["x"], src.entity("item_3").track[-1]["y"]) == (761, 202)
    # Starts and timing are shared.
    for k in range(4):
        a, b = shipped.entity(f"item_{k}").track, src.entity(f"item_{k}").track
        assert a[0] == b[0] and a[5 + 8 * k] == b[5 + 8 * k]


def test_bin_drawing_matches_measured_profile() -> None:
    rec = g7.g1_record(clip())
    im = np.asarray(render(rec, 0))
    col = im[204 - 110 : 204 + 110, 256]
    lit = [i - 110 for i, c in enumerate(col) if tuple(c) == (190, 225, 207)]
    # Measured column through a bin: strokes at -101..-98, -82..-79, 79..82, 98..101.
    for lo, hi in ((-101, -98), (-82, -79), (79, 82), (98, 101)):
        assert any(lo - 1 <= v <= hi + 1 for v in lit)
    row = im[204, 256 - 100 : 256 + 100]
    side = [i - 100 for i, c in enumerate(row) if tuple(c) == (190, 225, 207)]
    assert min(side) == pytest.approx(-83, abs=1.5) and max(side) == pytest.approx(84, abs=1.5)


def test_near_colour_bins_are_refused() -> None:
    p = dict(PARAMS)
    p["bins"] = [dict(PARAMS["bins"][0]), dict(PARAMS["bins"][1], color=[200, 230, 210]),
                 dict(PARAMS["bins"][2])]  # fmt: skip
    with pytest.raises(g7.Refused):
        adapters.build(clip(p))
    assert "near_colour_bins" in g7.g1_record(clip(p)).flags


def test_perturbations_change_the_record() -> None:
    rec = adapters.build(clip())
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_dict() != rec.to_dict()


def test_prompt_rules_match_v8() -> None:
    rules = None
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "PROMPT_RULES" for t in node.targets
        ):
            rules = ast.literal_eval(node.value)
    text = V8
    for old, new in rules:
        assert old in text
        text = text.replace(old, new)
    assert "item" not in text and "plastic pot" in text and "recycling bin" in text


def test_gantry_plan_agrees_with_record_on_key_frames() -> None:
    d = design_module()
    rec = adapters.build(clip())
    cup, pots = d.plan(rec)
    assert len(cup) == rec.frames
    assert cup[0] == pytest.approx(d.HOME) and cup[-1] == pytest.approx(d.HOME)
    for f in [0, *(ev["frame"] for ev in rec.events), rec.frames - 1]:
        for e in rec.entities:
            if e.role != "task":
                continue
            assert pots[e.id][f][:2] == pytest.approx(d.xy(e.track[f]["x"], e.track[f]["y"]))
    # On every landing frame the cup has risen clear of the pot it set down.
    assert all(cup[ev["frame"]][2] == pytest.approx(d.RISE_Z) for ev in rec.events)
    # Exactly one pot is off its rest position at a time, and only while the cup holds it.
    for f in range(rec.frames):
        moving = [k for k, t in pots.items() if 0 < t[f][2] and t[f][2] != d.TOTE_FLOOR]
        assert len(moving) <= 1


def test_paint_lifts_near_black_keeping_hue() -> None:
    d = design_module()
    assert d.paint((10, 63, 60)) == (10, 63, 60)
    assert d.paint((2, 20, 10)) == (4, 45, 22)
    assert max(d.paint((0, 0, 0))) == d.MIN_CHANNEL


def test_register_count_over_all_clips() -> None:
    pytest.importorskip("pyarrow")
    from think_gen.blender_train.params import iter_family

    try:
        clips = list(iter_family("G-7"))
    except FileNotFoundError:
        pytest.skip("parquet not available")
    near = sum(g7.min_bin_distance(c.parameters) < g7.NEAR_RGB for c in clips)
    assert near == g7.REGISTER["near_colour_bins"]
    assert all(c.prompt == V8 for c in clips)


def test_g1_record_draws_the_black_item_outlines() -> None:
    src = g7.g1_record(clip())
    outlines = [e for e in src.entities if e.kind == "item_outline"]
    assert [e.attrs["part_of"] for e in outlines] == [f"item_{k}" for k in range(4)]
    assert all(e.color == (0, 0, 0) for e in outlines)
    assert [e for e in adapters.build(clip()).entities if e.kind == "item_outline"] == []
    # ``drop`` removes the first item together with its outline.
    dropped = perturb(src, "drop")
    assert {"item_0", "item_0_outline"}.isdisjoint(e.id for e in dropped.entities)
