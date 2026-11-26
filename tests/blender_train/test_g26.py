"""G-26 adapter and design invariants (swap two objects, then mark one with an arrow)."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g26
from think_gen.blender_train.blender.designs import g26 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "The scene shows two objects, one on the left and one on the right. Swap the positions of "
    "the left and right objects. After the swap, draw an arrow below the object that was "
    "originally on the left, pointing up at it."
)
# Staged clip 00000001.
STAGED = {
    "object1": {"original_position": "left", "color": [213, 79, 209], "size": 110,
                "shape": "triangle"},
    "object2": {"original_position": "right", "color": [210, 178, 207], "size": 74,
                "shape": "square"},
    "arrow": "original_left",
}  # fmt: skip


def clip(params: dict, cid: str = "00000001", prompt: str = V8) -> SourceClip:
    return SourceClip("G-26", cid, f"G-26_x/t/x_{cid}/ground_truth.mp4", prompt, params)


def test_staged_record() -> None:
    rec = adapters.build(clip(STAGED))
    assert rec.frames == 80 and rec.fps == 16.0
    o1, o2, ar = rec.entity("object1"), rec.entity("object2"), rec.entity("arrow")
    # Measured: object1 at x 397, object2 at 627; linear swap over frames 10..49.
    assert (o1.state(0)["x"], o2.state(0)["x"]) == (397.0, 627.0)
    assert (o1.state(79)["x"], o2.state(79)["x"]) == (627.0, 397.0)
    assert o2.state(11)["x"] == pytest.approx(627 - 230 / 39, abs=0.01)  # measured 621
    # Arrow under object1's final place; measured tip 587, tail 675 on this clip.
    assert ar.state(79)["x"] == 627.0 and ar.state(79)["y"] == pytest.approx(587.75)
    # Measured fade-in: opacity 0.104 on frame 56 ... 0.893 on 63, opaque from 64.
    assert not ar.state(55)["visible"] and ar.state(56)["alpha"] == pytest.approx(1 / 9, abs=1e-3)
    assert ar.state(63)["alpha"] == pytest.approx(8 / 9, abs=1e-3)
    assert "alpha" not in ar.state(64)


def test_answer_override_moves_arrow() -> None:
    rec = g26.build(clip(STAGED), arrow="original_right")
    assert rec.entity("arrow").state(79)["x"] == 397.0
    assert rec.answer["target"] == "object2"


def test_shape_sizes() -> None:
    for shape in g26.SHAPES:
        pts = g26.outline(shape, 100)
        low = max(y for _, y in pts)
        assert low == pytest.approx(g26.bottom(shape, 100), abs=0.05)
    tri = g26.outline("triangle", 100)
    side = math.dist(tri[0], tri[1])
    assert side == pytest.approx(100, abs=0.05)


def test_prompt_rules() -> None:
    for t in (V8, V8.replace("originally on the left", "originally on the right")):
        out = t
        for old, new in design.PROMPT_RULES:
            assert old in out
            out = out.replace(old, new)
        assert "object" not in out


def test_runs_never_collide() -> None:
    # Two plates on opposite runs pass at the same x: their depth extents must not overlap.
    assert design.LANE_SEP > 2 * 140 * design.S + 0.3
    # Every plate fits on its run.
    assert 2 * 140 * design.S < design.LANE_W
    lanes = design.lanes(123)
    assert sorted(lanes.values()) == [0.0, design.LANE_SEP]


def test_plate_mesh_closed() -> None:
    for shape in g26.SHAPES:
        verts, faces = design.plate_mesh(g26.outline(shape, 60))
        edges: dict = {}
        for f in faces:
            for i in range(len(f)):
                e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
                edges[e] = edges.get(e, 0) + 1
        assert set(edges.values()) == {2}
        assert max(z for _, _, z in verts) == pytest.approx(design.PLATE_H + 0.012)


def test_design_reads_record_geometry() -> None:
    rec = adapters.build(clip(STAGED))
    tri = design.record_outline(rec.entity("object1"))
    assert tri == [tuple(p) for p in g26.outline("triangle", 110)]
    ar = rec.entity("arrow")
    assert [design.arrow_alpha(ar, f) for f in (55, 56, 64)] == pytest.approx(
        [0, 1 / 9, 1], abs=1e-3
    )
