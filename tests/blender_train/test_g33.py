"""G-33 adapter and design invariants (Jenga tower taken apart top first)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g33
from think_gen.blender_train.blender.designs import g33 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "The scene shows objects stacked vertically. Extract the objects one by one from top to "
    "bottom in order, moving each object out of the frame before extracting the next one. "
    "Continue until all objects have been removed from the frame."
)


def block(w: int, color: list[int], y: int, final: list[int], order: int) -> dict:
    return {"width": w, "height": 146, "color": color, "initial_position": [512, y],
            "final_position": final, "order": order}  # fmt: skip


# Staged clip 00000785 (61 frames): D (wide, through the stack), U, D (bottom, wide).
C785 = {"number": 3, "blocks": [
    block(290, [186, 116, 225], 366, [512, 1314], 1),
    block(146, [147, 202, 95], 512, [512, -146], 2),
    block(279, [145, 208, 231], 658, [512, 1303], 3),
]}  # fmt: skip
# Staged clip 00000034 (92 frames): L, L, L, U, L; all square.
C034 = {"number": 5, "blocks": [
    block(146, [201, 231, 212], 220, [-146, 512], 1),
    block(146, [215, 77, 57], 366, [-146, 512], 2),
    block(146, [59, 110, 69], 512, [-146, 512], 3),
    block(146, [143, 143, 118], 658, [512, -146], 4),
    block(146, [67, 119, 238], 804, [-146, 512], 5),
]}  # fmt: skip


def clip(params: dict, cid: str) -> SourceClip:
    return SourceClip("G-33", cid, f"G-33_x/t/x_{cid}/ground_truth.mp4", V8, params)


def test_frame_counts_match_staged_clips() -> None:
    assert g33.timing(3)[2] == 61 and g33.timing(4)[2] == 79 and g33.timing(5)[2] == 92
    assert adapters.build(clip(C785, "00000785")).frames == 61
    assert adapters.build(clip(C034, "00000034")).frames == 92


def test_g1_record_follows_source_exits() -> None:
    rec = g33.g1_record(clip(C785, "00000785"))
    rec.validate()
    top = rec.entity("block_1")
    assert top.attrs["exit"] == "D"
    t, starts, _ = g33.timing(3)
    assert top.track[starts[0] + t]["y"] == 1314  # recorded end point
    # Top block drawn last (over the blocks it crosses on a downward exit).
    assert rec.entities[-1].id == "block_1"


def test_register_resolves_down_and_sinking_exits() -> None:
    rec = adapters.build(clip(C785, "00000785"))
    assert set(rec.flags) == {"down_exit_through_stack", "down_exit_bottom"}
    assert rec.answer["exits"] == {"block_1": "U", "block_2": "U", "block_3": "U"}
    rec34 = adapters.build(clip(C034, "00000034"))
    assert rec34.flags == ["side_exit_sinks"]
    # Level slide for blocks above the middle, followed rise for the bottom block.
    b1, b5 = rec34.entity("block_1"), rec34.entity("block_5")
    assert {s["y"] for s in b1.track} == {220}
    assert min(s["y"] for s in b5.track) < 804


def test_natural_timing_keeps_order_and_gone_frames() -> None:
    for params, cid in ((C785, "00000785"), (C034, "00000034")):
        nat = adapters.build(clip(params, cid))
        src = g33.g1_record(clip(params, cid))
        ents = sorted((e for e in nat.entities), key=lambda e: e.attrs["stack_index"])
        prev_gone = -1
        for e in ents:
            start, gone = e.attrs["move_start"], e.attrs["gone"]
            assert e.attrs["source_start"] <= start <= e.attrs["source_start"] + g33.MAX_DELAY
            assert start > prev_gone + 2  # the gripper has frames to come down
            assert e.track[gone - 1]["visible"] and not e.track[gone]["visible"]
            # Same disappearance frame as the source would have on this exit line.
            assert e.track[start]["y"] == e.track[0]["y"]
            prev_gone = gone
        assert [e["entity"] for e in nat.events] == nat.answer["order"]
        assert nat.frames == src.frames


def test_design_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "object" not in text and "Jenga tower" in text


def test_rest_pose_stacks_blocks_on_the_table() -> None:
    rec = adapters.build(clip(C034, "00000034"))
    zs = [design.rest_pose(rec, e)[2] for e in design.tower(rec)]
    assert zs == sorted(zs, reverse=True)  # top first
    assert math.isclose(zs[-1], design.BH / 2)
    for a, b in zip(zs, zs[1:]):
        assert math.isclose(a - b, design.BH)
    # Square source blocks lie end-on (long axis towards the camera).
    assert all(design.rest_pose(rec, e)[3] == math.pi / 2 for e in design.tower(rec))


def test_answer_controls_change_the_record() -> None:
    sys.path.insert(0, str(Path(__file__).parents[2] / "scripts" / "blender_train"))
    import g33_answer_control as ctl

    rec = g33.g1_record(clip(C034, "00000034"))
    for kind in ctl.KINDS:
        w = ctl.wrong(rec, kind)
        w.validate()
        assert any(a.track != b.track for a, b in zip(rec.entities, w.entities)), kind
