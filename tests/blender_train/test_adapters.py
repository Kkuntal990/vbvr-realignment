"""Adapter invariants for G-15, O-23 and O-12 on synthetic parameter sets."""

from __future__ import annotations

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import grid, o12, o23
from think_gen.blender_train.params import SourceClip


def clip(family: str, params: dict, prompt: str = "p") -> SourceClip:
    return SourceClip(
        family, "00000007", f"{family}_x/t/x_00000007/ground_truth.mp4", prompt, params
    )


def test_bfs_order_breaks_ties_left_first() -> None:
    # From (5,5) to (3,3) with no obstacles every monotone path is shortest; LUDR goes
    # left before up, so the route leaves along the row.
    path = grid.bfs_path((5, 5), (3, 3), [], "LUDR")
    assert len(path) == 5 and path[1] == (4, 5)
    assert grid.count_shortest((5, 5), (3, 3), []) == 6


def test_g15_frames_route_and_answer_blind_start() -> None:
    p = {"start": [3, 7], "end": [8, 6], "obstacles": [[0, 2], [5, 4], [7, 7]]}
    rec = adapters.build(clip("G-15", p))
    moves = rec.answer["moves"]
    assert moves == 6 and rec.frames == 20 + 5 * moves
    agent = rec.entity("agent")
    assert (agent.state(0)["x"], agent.state(0)["y"]) == grid.centre((3, 7))
    assert (agent.state(rec.frames - 1)["x"], agent.state(rec.frames - 1)["y"]) == grid.centre(
        (8, 6)
    )
    # A different goal must not change where anything is on the first frame except the goal.
    other = adapters.build(clip("G-15", {**p, "end": [9, 9]}))
    assert agent.state(0) == other.entity("agent").state(0)


def o23_params(blocked: bool) -> dict:
    objs = [
        {
            "id": "START",
            "center": [80, 500],
            "branch": "trunk",
            "color": [90, 170, 50],
            "will_fall": True,
        },
        {
            "id": "T1",
            "center": [215, 500],
            "branch": "trunk",
            "color": [75, 75, 80],
            "will_fall": True,
        },
        {
            "id": "A1",
            "center": [350, 400],
            "branch": "A",
            "color": [210, 90, 150],
            "will_fall": True,
        },
        {
            "id": "A2",
            "center": [485, 380],
            "branch": "A",
            "color": [210, 90, 150],
            "will_fall": True,
        },
        {
            "id": "B1",
            "center": [350, 600],
            "branch": "B",
            "color": [50, 140, 230],
            "will_fall": True,
        },
        {
            "id": "B2",
            "center": [485, 620],
            "branch": "B",
            "color": [50, 140, 230],
            "will_fall": not blocked,
        },
        {
            "id": "B3",
            "center": [620, 640],
            "branch": "B",
            "color": [50, 140, 230],
            "will_fall": not blocked,
        },
    ]
    p = {"objects": objs}
    if blocked:
        p.update(blocked_branch="B", block_after_index=0)
    return p


def test_o23_timing_outcome_and_gap() -> None:
    rec = adapters.build(clip("O-23", o23_params(blocked=True)))
    # Trunk 2 + longest falling run (A: 2) -> 30 + 4 * 4 frames.
    assert rec.frames == 46
    assert rec.answer["standing"] == ["B2", "B3"]
    t1 = rec.entity("T1")
    start = o23.FIRST_FALL + o23.STEP * 1
    assert t1.state(start - 1)["angle"] == 0
    assert t1.state(start)["angle"] == pytest.approx(-20.0)
    assert t1.state(start + 3)["angle"] == pytest.approx(o23.REST_ANGLE)
    assert rec.entity("B2").state(rec.frames - 1)["angle"] == 0
    gap = rec.entity("gap_mark")
    assert gap.attrs["between"] == ["B1", "B2"] and rec.entities[0] is gap
    assert "gap_is_a_mark_not_a_distance" in rec.flags
    open_rec = adapters.build(clip("O-23", o23_params(blocked=False)))
    assert open_rec.frames == 30 + 4 * (2 + 3)


def test_o12_library_covers_all_symbols_and_timing() -> None:
    lib = o12.shapes()
    assert len(lib) == 20 and all(len(v) >= 3 for v in lib.values())
    objs = [
        {"symbol": "star", "center": c, "color": col, "scale": s}
        for c, col, s in [
            ([180, 341], [10, 20, 30], 1.0),
            ([518, 341], [200, 0, 0], 1.0),
            ([856, 341], [200, 0, 0], 1.8),
            ([180, 682], [10, 20, 30], 1.0),
            ([518, 682], [200, 0, 0], 1.0),
            ([856, 682], [200, 0, 0], 1.8),
        ]
    ]
    p = {"transformation_type": "color_then_scale", "objects": objs}
    rec = adapters.build(clip("O-12", p))
    e, f = rec.entity("cell_E"), rec.entity("cell_F")
    assert not e.state(o12.APPEAR_B - 1)["visible"] and e.state(o12.APPEAR_B)["visible"]
    assert e.state(o12.APPEAR_B)["color"] == [10, 20, 30]
    assert e.state(o12.COLOR_END)["color"] == [200, 0, 0]
    assert not f.state(o12.APPEAR_C - 1)["visible"]
    assert f.state(o12.APPEAR_C)["scale"] == pytest.approx(1.0)
    assert f.state(o12.SCALE_END)["scale"] == pytest.approx(1.8)
    # Answer-dependent cells are invisible on the first frame: the first frame is answer-blind.
    assert not any(x.state(0).get("visible", True) for x in rec.entities if x.answer_dependent)
