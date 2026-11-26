"""G-48 multiple bounces: invariants, constant-speed timing, trail, arrow, prompt."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g48
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g48.py"
PROMPT = (
    "A black ball starts with the shown initial direction arrow. It moves in straight lines and "
    "reflects off the two vertical walls following the law of reflection. Follow the trajectory "
    "until the ball hits one of the red hollow circle targets in the lower-right area. Identify "
    "which target circle is hit and show the full trajectory step by step."
)
YS6 = [403.748571, 469.577143, 535.405714, 601.234286, 667.062857, 732.891429]


def targets(x: float) -> list[dict]:
    return [{"id": i + 1, "x": x, "y": y, "color": [255, 0, 0]} for i, y in enumerate(YS6)]


CLIPS = {
    "00000028": {"ball": {"x": 486, "y": 205.025765, "color": [0, 0, 0]},
                 "targets": targets(538), "hit_target_id": 1,
                 "bounce_points": [[486.0, 205.025765], [543, 269.384856], [481, 339.389481],
                                   [538.0, 403.748571]], "wall_distance": 88},
    # Narrowest lane: seven contacts, the last on the right wall (settles back 5 px).
    "00000696": {"ball": {"x": 500, "y": 208.17842, "color": [0, 0, 0]},
                 "targets": targets(524), "hit_target_id": 1,
                 "bounce_points": [[500.0, 208.17842], [529, 232.008396], [495, 259.946989],
                                   [529, 287.885582], [495, 315.824176], [529, 343.762769],
                                   [495, 371.701362], [529, 399.639955], [524.0, 403.748571]],
                 "wall_distance": 60},
    "00001258": {"ball": {"x": 338, "y": 299.363097, "color": [0, 0, 0]},
                 "targets": targets(686), "hit_target_id": 4,
                 "bounce_points": [[338.0, 299.363097], [686.0, 601.234286]],
                 "wall_distance": 384},
}  # fmt: skip


def clip(cid: str) -> SourceClip:
    return SourceClip("G-48", cid, f"G-48_x/t/x_{cid}/ground_truth.mp4", PROMPT, CLIPS[cid])


def test_constant_speed_rest_and_hold() -> None:
    rec = adapters.build(clip("00000028"))
    assert rec.frames == 96
    xy = np.array([[s["x"], s["y"]] for s in rec.entity("ball").track])
    step = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    assert np.allclose(step[: g48.REST], 0)
    moving = step[g48.REST : g48.REST + g48.MOVE]
    assert np.ptp(moving) < 0.6  # chords at the contacts only
    assert np.allclose(xy[g48.REST + g48.MOVE :], [538.0, 403.748571], atol=0.01)
    assert [e["frame"] for e in rec.events if e["type"] == "stop"] == [92]


def test_flags_and_walls() -> None:
    rec = adapters.build(clip("00000696"))
    assert rec.flags == ["rebound_into_target"]
    assert rec.answer["walls"] == ["right", "left"] * 3 + ["right"]
    assert adapters.build(clip("00001258")).flags == ["no_wall_hit"]
    assert adapters.build(clip("00000028")).flags == []


def test_trail_grows_with_the_ball() -> None:
    rec = adapters.build(clip("00000028"))
    trail = [e for e in rec.entities if e.kind == "trail"]
    assert len(trail) == 3
    assert not any(t.state(2)["visible"] for t in trail)
    assert all(t.state(95)["scale"] == 1.0 for t in trail)
    mid = rec.frames // 2
    drawn = sum(t.state(mid)["scale"] * t.geom.params["length"] for t in trail)
    total = rec.scene["route_length"]
    assert abs(drawn - total * (mid - g48.REST) / g48.MOVE) < 0.5


def test_arrow_on_first_frames_along_first_leg() -> None:
    rec = adapters.build(clip("00000028"))
    s = rec.entity("arrow_shaft")
    assert s.state(2)["visible"] and not s.state(3)["visible"]
    d = np.array([543 - 486, -(269.384856 - 205.025765)])
    assert abs(s.state(0)["angle"] - np.degrees(np.arctan2(d[1], d[0]))) < 1e-3


def test_invariants_refuse_bad_params() -> None:
    bad = dict(CLIPS["00000028"], ball={"x": 470, "y": 205.025765, "color": [0, 0, 0]})
    c = SourceClip("G-48", "x", "v", PROMPT, bad)
    with pytest.raises(ValueError):
        adapters.build(c)


def test_controls_break_the_record() -> None:
    rec = adapters.build(clip("00000028"))
    assert all(e.id != "ball" for e in perturb(rec, "drop").entities)
    assert perturb(rec, "recolor").entity("ball").color == (255, 255, 255)


def test_prompt_rules_match() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        eval(compile(ast.Expression(n.value), str(DESIGN), "eval"), {})  # noqa: S307
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "PROMPT_RULES" for t in n.targets)
    )
    text = PROMPT
    for old, new in rules:
        assert old in text
        text = text.replace(old, new)
    assert "walls" not in text and "target circle" not in text
    assert "lower-right area" in text and "step by step" in text
