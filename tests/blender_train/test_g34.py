"""G-34 adapter and design invariants (machine parts into a tote in a colour order)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g34
from think_gen.blender_train.blender.designs import g34 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "The scene shows objects on the left side and a container on the right side. Place the "
    "objects into the container one by one in the color order: {}. Each object must be placed "
    "individually in the exact order specified, and all objects must end up inside the "
    "container."
)
CONT = {"position": [716, 512], "size": 307}
# Staged clip 00004582 (31 frames, 5 objects, all five 3 + 2 slots).
C4582 = {"object_size": 81, "container": CONT,
         "color_order": ["orange", "purple", "pink", "green", "blue"], "objects": [
    {"color": "orange", "shape": "diamond", "position": [102, 409], "final_position": [614, 410]},
    {"color": "green", "shape": "triangle", "position": [224, 409], "final_position": [690, 410]},
    {"color": "blue", "shape": "square", "position": [347, 409], "final_position": [766, 410]},
    {"color": "pink", "shape": "star", "position": [163, 614], "final_position": [614, 486]},
    {"color": "purple", "shape": "circle", "position": [286, 614], "final_position": [690, 486]},
]}  # fmt: skip
# Staged clip 00000680 (31 frames, 2 objects).
C680 = {"object_size": 81, "container": CONT, "color_order": ["green", "red"], "objects": [
    {"color": "green", "shape": "circle", "position": [102, 409], "final_position": [614, 410]},
    {"color": "red", "shape": "square", "position": [224, 409], "final_position": [716, 410]},
]}  # fmt: skip


def clip(params: dict, cid: str) -> SourceClip:
    text = V8.format(" - ".join(params["color_order"]))
    return SourceClip("G-34", cid, f"G-34_x/t/x_{cid}/ground_truth.mp4", text, params)


@pytest.mark.parametrize("n,move,frames", [(2, 9, 31), (3, 6, 29), (4, 5, 31), (5, 4, 31)])
def test_timing_formula(n: int, move: int, frames: int) -> None:
    assert g34.move_frames(n) == move and g34.clip_frames(n) == frames


def test_source_and_natural_windows() -> None:
    rec = g34.g1_record(clip(C4582, "00004582"))
    rec.validate()
    assert [tuple(w) for w in rec.scene["windows"]] == [(1, 5), (6, 10), (11, 15), (16, 20),
                                                       (21, 25)]  # fmt: skip
    nat = adapters.build(clip(C4582, "00004582"))
    for (s0, s1), (n0, n1) in zip(g34.source_windows(5), g34.natural_windows(5)):
        assert n1 == s1 and s0 < n0 < n1  # same arrival frame, later departure
    assert nat.answer["order"] == ["part_orange", "part_purple", "part_pink", "part_green",
                                   "part_blue"]  # fmt: skip
    assert nat.flags == ["slots_overlap"]


def test_parts_end_in_their_slots() -> None:
    rec = adapters.build(clip(C680, "00000680"))
    for o in C680["objects"]:
        e = rec.entity(f"part_{o['color']}")
        assert [e.track[-1]["x"], e.track[-1]["y"]] == o["final_position"]
        assert [e.track[0]["x"], e.track[0]["y"]] == o["position"]


def test_prompt_rules_match_v8() -> None:
    text = clip(C4582, "x").prompt
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "orange - purple - pink - green - blue" in text
    assert "object" not in text and "container" not in text


def test_outlines_counter_clockwise_and_anchor_inside() -> None:
    rec = adapters.build(clip(C4582, "00004582"))
    for e in rec.entities:
        if e.role != "task":
            continue
        pts = design.outline_world(e)
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2
        assert area > 0
        ax, ay = design.anchor_offset(e)
        # Point-in-polygon (ray cast) and outside the magnet face.
        inside = False
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 > ay) != (y1 > ay) and ax < x0 + (ay - y0) * (x1 - x0) / (y1 - y0):
                inside = not inside
        assert inside, e.attrs["shape"]
        assert math.hypot(ax, ay) > design.MAGNET_R


def test_scara_reaches_every_pose_and_parts_lift_over_the_rim() -> None:
    for params, cid in ((C4582, "00004582"), (C680, "00000680")):
        rec = adapters.build(clip(params, cid))
        poses, tool = design.plan(rec)
        for x, y, _ in tool:
            design.scara_ik(x, y)
        assert tool[0] == design.HOME
        assert all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(tool[-1], design.HOME))
        for e in rec.entities:
            if e.role != "task":
                continue
            d0, d1 = e.attrs["depart"], e.attrs["arrive"]
            mid = [poses[e.id][f][2] for f in range(d0 + 1, d1)]
            assert all(z > design.TOTE_H for z in mid)
            assert math.isclose(poses[e.id][d1][2], design.TOTE_FLOOR)
            # The magnet sits on the part while it is carried.
            for f in range(d0, d1 + 1):
                assert math.isclose(tool[f][2], poses[e.id][f][2] + design.THICK[e.attrs["shape"]])


def test_answer_controls_change_the_record() -> None:
    sys.path.insert(0, str(Path(__file__).parents[2] / "scripts" / "blender_train"))
    import g34_answer_control as ctl

    rec = g34.g1_record(clip(C4582, "00004582"))
    for kind in ctl.KINDS:
        w = ctl.wrong(rec, kind)
        w.validate()
        assert any(a.track != b.track for a, b in zip(rec.entities, w.entities)), kind
