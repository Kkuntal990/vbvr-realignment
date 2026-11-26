"""G-6 adapter and design invariants (resize a shape to match the reference shape)."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g6
from think_gen.blender_train.blender.designs import g6 as design
from think_gen.blender_train.params import SourceClip

V8 = "Resize the bottom object so its size matches the top reference object. Only change size."
TEMPLATES = [
    V8,
    "Resize the top object so its size matches the bottom reference object. Only change size.",
    "Resize the left object so its size matches the right reference object. Only change size.",
    "Resize the right object so its size matches the left reference object. Only change size.",
]
# Staged clip 00000001.
STAGED = {
    "layout": "vertical",
    "shape": "octagon",
    "color": [215, 229, 114],
    "source_size": 53,
    "target_size": 89,
    "reference_side": "top",
}


def clip(params: dict, cid: str = "00000001", prompt: str = V8) -> SourceClip:
    return SourceClip("G-6", cid, f"G-6_x/t/x_{cid}/ground_truth.mp4", prompt, params)


def test_staged_record_timing_and_layout() -> None:
    rec = adapters.build(clip(STAGED))
    assert rec.frames == 30 and rec.fps == 16.0
    res, ref = rec.entity("resizable"), rec.entity("reference")
    assert (res.state(0)["x"], res.state(0)["y"]) == (512.0, 732.0)
    assert (ref.state(0)["x"], ref.state(0)["y"]) == (512.0, 292.0)
    assert [res.state(f)["scale"] for f in (0, 5, 24, 29)] == [53, 53, 89, 89]
    # Linear between frames 5 and 24 (measured progress 0.47 on frame 14).
    assert res.state(14)["scale"] == pytest.approx(53 + 36 * 9 / 19, abs=1e-3)
    assert all(ref.state(f)["scale"] == 89 for f in range(30))


def test_shapes_unit_size() -> None:
    for shape in g6.SHAPES:
        pts = g6.unit_outline(shape)
        r = max(math.hypot(x, y) for x, y in pts)
        if shape in ("square", "cross"):  # rounded square half side 1; cross arm length 1
            assert max(abs(c) for p in pts for c in p) == pytest.approx(1.0)
        elif shape == "diamond":  # drawn as an axis-aligned square, circumradius 1
            assert max(abs(x) for x, _ in pts) == pytest.approx(math.sqrt(0.5), abs=1e-5)
            assert r == pytest.approx(1.0)
        else:
            assert r == pytest.approx(1.0, abs=1e-5)


def test_horizontal_layout_divider() -> None:
    p = dict(STAGED, layout="horizontal", reference_side="right", source_size=140, target_size=40)
    rec = adapters.build(clip(p))
    assert (rec.entity("reference").state(0)["x"], rec.entity("resizable").state(0)["x"]) == (
        732.0,
        292.0,
    )
    assert rec.entity("panel_divider").state(0)["angle"] == 90.0
    assert rec.flags == ["shrinks"]


def test_prompt_rules_cover_all_templates() -> None:
    for t in TEMPLATES:
        out = t
        for old, new in design.PROMPT_RULES:
            assert old in out
            out = out.replace(old, new)
        assert "object" not in out and "balloon" in out


def test_decal_projects_to_shape() -> None:
    for shape in g6.SHAPES:
        rec = adapters.build(clip(dict(STAGED, shape=shape)))
        pts = design.unit_points(rec.entity("resizable"))
        assert pts[0] == pytest.approx(g6.unit_outline(shape)[0])
        verts, faces = design.decal_mesh(pts)
        assert all(len(f) in (3, 4) for f in faces)
        for x, y, z in verts:
            assert math.sqrt(x * x + y * y + z * z) == pytest.approx(design.DECAL_LIFT, abs=1e-6)
            assert y < 0  # on the front (camera) hemisphere
        # Seen along the board normal the emblem's farthest point is at 1/K of the balloon.
        r = max(math.hypot(x, z) for x, _, z in verts) / design.DECAL_LIFT
        assert r == pytest.approx(1 / design.K_BALLOON, rel=1e-3)
        # Dense enough that no chord cuts into the body (g6-probe2 tore at the edges).
        ring = verts[-len(verts) // design.DECAL_RINGS :]
        step = max(math.dist(a, b) for a, b in zip(ring, ring[1:]))
        assert step**2 / 8 < design.DECAL_LIFT - 1


def test_balloons_never_touch_and_fit() -> None:
    r = design.radius(156, design.rmax(g6.unit_outline("square")))  # the largest balloon
    offset = 220 * design.S * design.SPREAD
    assert 2 * r < 2 * offset  # both bays at the largest size
    assert offset + r < design.BOARD_HALF
    assert design.on_board(512, 512) == pytest.approx(design.basis()[0])


def test_anchor_on_front_pole() -> None:
    c, _, _, n = design.basis()
    p = design.front_pole(512, 512, 100, 1.0)
    d = [p[i] - c[i] for i in range(3)]
    along = sum(d[i] * n[i] for i in range(3))
    want = design.OUTLET_LEN + design.NECK_LEN + 2 * design.radius(100) * design.DECAL_LIFT
    assert along == pytest.approx(want)


def test_states_carry_the_fill_inside_the_outline() -> None:
    rec = adapters.build(clip(STAGED))  # octagon, 53 -> 89
    for f, size in ((0, 53.0), (29, 89.0)):
        st = rec.entity("resizable").state(f)
        pts = st["points"]
        # Each fill edge lies OUTLINE_PX (canvas px) inside the octagon's edge.
        a, b = pts[0], pts[1]
        mid = math.hypot((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) * size
        assert mid == pytest.approx(math.cos(math.pi / 8) * size - g6.OUTLINE_PX, abs=0.01)
    # The nominal outline the design prints is unchanged.
    assert rec.entity("resizable").geom.params["points"][0] == pytest.approx(
        list(g6.unit_outline("octagon")[0])
    )
