"""O-32 adapter and design invariants (rolling ball over a chain of platforms)."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o32
from think_gen.blender_train.blender.designs import o32 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "Animate the ball rolling along the trajectory path, smoothly transitioning from one "
    "platform to the next, landing on each platform in sequence, and coming to rest on the "
    "final platform."
)
DIRS = [[0.419, 0.908], [0.65, 0.76], [0.887, 0.461], [0.954, 0.3], [0.917, 0.399],
        [0.768, 0.64], [0.606, 0.796], [0.606, 0.796]]  # fmt: skip
POS = [[0.248, 0.298], [0.46, 0.588], [0.758, 0.785], [1.097, 0.91], [1.433, 1.045],
       [1.726, 1.253], [1.962, 1.526], [2.181, 1.814]]  # fmt: skip
# Staged clip 00000859 (8 platforms, "default" trajectory, k = 152.9).
P859 = {
    "num_platforms": 8,
    "trajectory_type": "default",
    "objects": [
        {"symbol": "ball", "radius": 0.04, "color": [255, 255, 0],
         "initial_center_3d": [0.248, 0.298, 0.215], "final_center_3d": [2.181, 1.814, 0.215]},
    ]
    + [
        {"symbol": "platform", "index": i, "position_3d": [*POS[i], 0.2],
         "direction": [*DIRS[i], 0.0], "length": 0.2, "width": 0.2, "thickness": 0.03,
         "color": [80, 200, 200]}
        for i in range(8)
    ],
}  # fmt: skip


def rec859():  # noqa: ANN201 - TaskRecord
    """The record of staged clip 00000859."""
    return adapters.build(SourceClip("O-32", "00000859", "O-32_x/859/ground_truth.mp4", V8, P859))


def test_projection_fit() -> None:
    """Similarity at atan(1/2), k = (1024/3) / (max span + 0.3), bbox centre at 511.5."""
    k, ctr = o32.projection(POS)
    assert k == pytest.approx((1024 / 3) / (1.933 + 0.3))
    x, y = o32.to_canvas(*ctr, k, ctr)
    assert (x, y) == (511.5, 511.5)
    # +x runs up-right at 26.57 degrees on screen.
    x1, y1 = o32.to_canvas(ctr[0] + 1, ctr[1], k, ctr)
    assert math.degrees(math.atan2(-(y1 - y), x1 - x)) == pytest.approx(26.565, abs=1e-3)


def test_route_rule() -> None:
    """Holds to frame 3, cubic ease-out over 52 frames, at rest on the last platform."""
    assert o32.route_u(3, 8) == 0.0
    assert o32.route_u(55, 8) == pytest.approx(7.0)
    assert o32.route_u(63, 8) == pytest.approx(7.0)
    us = [o32.route_u(f, 8) for f in range(64)]
    assert all(b >= a for a, b in zip(us, us[1:]))
    # Smoothstep inside a segment: settles on each platform.
    pts = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]
    assert o32.route_point(0.5, pts) == (0.5, 0.0)
    assert o32.route_point(0.1, pts)[0] == pytest.approx(0.028)


def test_record() -> None:
    """Ball starts on platform 0, ends on the last, drawn over the platforms."""
    rec = rec859()
    assert rec.frames == 64 and rec.fps == 16.0
    ball = rec.entity("ball")
    p0, p7 = rec.entity("platform_0").track[0], rec.entity("platform_7").track[0]
    assert (ball.track[0]["x"], ball.track[0]["y"]) == (p0["x"], p0["y"])
    assert (ball.track[-1]["x"], ball.track[-1]["y"]) == (p7["x"], p7["y"])
    assert rec.scene["rest_frame"] == 55
    assert [e.id for e in rec.entities][-2:] == ["ball", "ball_highlight"]
    # Measured ball centroids on the source first / final frame (this clip has the largest
    # projection residual of the 200 staged clips, ~6 px; the ball radius is 40 px).
    assert math.dist((ball.track[0]["x"], ball.track[0]["y"]), (428.1, 687.2)) < 7
    assert math.dist((ball.track[-1]["x"], ball.track[-1]["y"]), (590.0, 347.1)) < 7


def test_prompt_rules_match_v8() -> None:
    """Every rule matches the family's single v8 prompt."""
    out = V8
    for old, new in design.PROMPT_RULES:
        assert old in out
        out = out.replace(old, new)
    assert "platform" not in out


def test_design_pads() -> None:
    """One pad per platform, PAD_FRAC of the shortest spacing, never touching each other."""
    rec = rec859()
    pads = design.pads(rec)
    assert len(pads) == 8
    gaps = [math.dist(a["centre"], b["centre"]) for a, b in zip(pads, pads[1:])]
    assert pads[0]["side"] == pytest.approx(design.PAD_FRAC * min(gaps))
    assert all(g > pads[0]["side"] for g in gaps)  # a visible gap between neighbours
    p = design.eval_input(rec)
    assert len(p["bearing"]["path"]) == 64 and p["bearing"]["radius_px"] == 40.0
