"""O-44 adapter: fixed 2 x 2 layout, clockwise angle convention, quadratic-ease timing."""

from __future__ import annotations

import copy

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o44
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_polygons

PROMPT = (
    "Each square can be rotated in place about its center. Rotate the squares so that all "
    "pipe paths connect to form one closed loop. Keep the camera view fixed in the top-down "
    "perspective and maintain all square positions unchanged. Stop the video when all pipes "
    "are connected and the puzzle is solved."
)


def params() -> dict:
    """Clip 00000030's parameters (three tiles turn, one is already solved)."""

    def tile(i, pos, pat, init, rot):
        return {
            "symbol": f"square_{i}",
            "index": i,
            "position": pos,
            "center": [pos[0] + 110.0, pos[1] + 110.0],
            "pipe_pattern": {s: s in pat for s in ("top", "right", "bottom", "left")},
            "initial_angle": init,
            "target_angle": 0,
            "rotation_angle": rot,
        }

    return {
        "difficulty": "medium",
        "square_size": 220,
        "pipe_color": [244, 63, 94],
        "num_squares": 4,
        "objects": [
            tile(0, [277, 277], ("right", "bottom"), 113, -113),
            tile(1, [527, 277], ("bottom", "left"), 242, 118),
            tile(2, [277, 527], ("top", "right"), 0, 0),
            tile(3, [527, 527], ("top", "left"), 263, 97),
        ],
    }


def clip(p: dict) -> SourceClip:
    return SourceClip("O-44", "00000030", "O-44_x/t/x_00000030/ground_truth.mp4", PROMPT, p)


def test_timing_is_quadratic_ease_16_to_80() -> None:
    assert o44.progress(0) == o44.progress(16) == 0.0
    assert o44.progress(48) == pytest.approx(0.5)
    assert o44.progress(32) == pytest.approx(0.125)  # 2 u^2 at u = 1/4
    assert o44.progress(80) == o44.progress(96) == 1.0


def test_record_angles_and_events() -> None:
    rec = adapters.build(clip(params()))
    assert rec.frames == 97 and rec.fps == 16.0
    pipes = [e for e in rec.entities if e.kind == "pipe_elbow"]
    assert len(pipes) == 4 and all(e.role == "task" for e in pipes)
    # Record angle is counter-clockwise on screen: -initial at the start, 0 mod 360 at the end.
    assert pipes[0].state(0)["angle"] == -113
    for e in pipes:
        assert e.state(96)["angle"] % 360 == pytest.approx(0, abs=1e-6)
    assert not pipes[2].answer_dependent and pipes[0].answer_dependent
    assert [ev["frame"] for ev in rec.events] == [16, 48, 80]


def test_solved_elbows_form_the_ring() -> None:
    """At angle 0 every elbow's legs point at the board centre's neighbours (one loop)."""
    rec = adapters.build(clip(params()))
    centre = (512, 512)
    for e in rec.entities:
        if e.kind != "pipe_elbow":
            continue
        ((_, pts),) = entity_polygons(e, e.state(96))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        # Leg tips sit 103 px from the tile centre (387 / 637): 22 px short of the board's
        # centre lines on both axes, i.e. every elbow points at the board centre.
        assert min(abs(x - centre[0]) for x in xs) == pytest.approx(22, abs=1.0)
        assert min(abs(y - centre[1]) for y in ys) == pytest.approx(22, abs=1.0)


def test_clockwise_convention_matches_source_frame() -> None:
    """Clip 00000030 frame 0: tile 0 (right + bottom at 113 deg cw) has its right leg pointing
    down-left and its bottom leg pointing left (measured on the source frame)."""
    rec = adapters.build(clip(params()))
    ((_, pts),) = entity_polygons(rec.entity("pipe_0"), rec.entity("pipe_0").state(0))
    cx, cy = 387, 387
    far = max(pts, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
    assert far[0] < cx  # both legs end on the left half
    lowest = max(pts, key=lambda q: q[1])
    assert lowest[1] - cy > 80 and lowest[0] < cx  # one leg ends low and left (347, 480)


@pytest.mark.parametrize("bad", ["layout", "pattern"])
def test_refuses_other_layouts(bad: str) -> None:
    p = copy.deepcopy(params())
    if bad == "layout":
        p["num_squares"] = 9
    else:
        p["objects"][0]["pipe_pattern"]["top"] = True
    with pytest.raises(ValueError):
        adapters.build(clip(p))
