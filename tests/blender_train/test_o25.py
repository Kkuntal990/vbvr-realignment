"""O-25 adapter and design invariants (LEGO assembly: callout brick onto a partial model)."""

from __future__ import annotations

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o25
from think_gen.blender_train.blender.designs import o25 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The scene shows a partial model on the right and a brick on the left in a callout box. "
    "Take the brick and attach it to the model at the position indicated by the red arrow. "
    "Move the brick smoothly from the callout to its destination, align it correctly, and snap "
    "it into place."
)


def brick(bt, color, pos, size, new, step, c2):  # noqa: ANN001, ANN201
    c3 = [pos[0] + size[0] / 2, pos[1] + size[1] / 2, pos[2] + size[2] / 2]
    return {"symbol": "brick", "brick_type": bt, "color": color, "position": pos,
            "center_3d": c3, "center_2d": c2, "rotation": 0 if size[0] <= size[1] else 90,
            "size": size, "is_new": new, "step_index": step}  # fmt: skip


# Staged clip 00000168: a blue 2x4 laid across two white 2x4s.
P168 = {
    "step": 2,
    "model_type": "base_add",
    "model_name": "Base2_Add3_5680",
    "new_brick_index": 2,
    "objects": [
        brick("2x4", "white", [4, 0, 0], [2, 4, 3], False, 0, [811, 827]),
        brick("2x4", "white", [6, 0, 0], [2, 4, 3], False, 1, [898, 877]),
        brick("2x4", "blue", [4, 0, 3], [4, 2, 3], True, 2, [898, 767]),
    ],
}
# Staged clip 00000008: an orange 1x1 beside... on top of a white 1x1.
P8 = {
    "step": 1,
    "model_type": "base_add",
    "model_name": "Base1_Add2_7893",
    "new_brick_index": 1,
    "objects": [
        brick("1x1", "white", [1, 7, 0], [1, 1, 3], False, 0, [422, 877]),
        brick("1x1", "orange", [1, 7, 3], [1, 1, 3], True, 1, [422, 817]),
    ],
}


def clip(params: dict, cid: str) -> SourceClip:
    return SourceClip("O-25", cid, f"O-25_x/t/x_{cid}/ground_truth.mp4", V8, params)


def test_projection_matches_center_2d() -> None:
    for p in (P168, P8):
        for o in p["objects"]:
            u, v = o25.project(*o["center_3d"])
            assert (u, v) == pytest.approx(o["center_2d"], abs=0.7)


def test_record_timing_and_order() -> None:
    rec = adapters.build(clip(P8, "00000008"))
    assert rec.frames == 46 and rec.fps == 16.0
    top = rec.entity("incoming_top")
    assert (top.state(0)["x"], top.state(0)["y"]) == pytest.approx(o25.CALLOUT_CENTRE)
    assert (top.state(27)["x"], top.state(27)["y"]) == pytest.approx((421.8, 816.9), abs=0.2)
    # Measured centroid fraction 0.297 on frame 15 (cosine ease over 8..27 gives 0.299).
    u = (top.state(15)["y"] - 406) / (816.9 - 406)
    assert u == pytest.approx(0.30, abs=0.015)
    assert rec.entity("dest_wire").state(17)["visible"]
    assert not rec.entity("dest_wire").state(18)["visible"]
    glow = rec.entity("glow")
    assert [bool(glow.state(f)["visible"]) for f in (34, 35, 36, 37)] == [True, False, True, False]
    # Selected brick drawn brighter while the glow is on.
    assert top.state(0)["color"] != top.state(40)["color"] == list(o25.COLORS["orange"])


def test_painter_order_follows_source() -> None:
    # The source draws by min-corner x + y, then z: the blue brick (4,0,3) goes before the
    # white (6,0,0), whose top then covers the blue's +x face (staged clip 00000168).
    rec = adapters.build(clip(P168, "00000168"))
    ids = [e.id for e in rec.entities if e.kind == "brick_face"]
    assert ids.index("incoming_top") < ids.index("brick_1_top")
    assert ids.index("brick_0_top") < ids.index("incoming_top")


def test_raster_first_and_last() -> None:
    rec = adapters.build(clip(P8, "00000008"))
    assert render(rec, 0).getpixel((160, 440))[0] > 150  # orange brick in the callout
    last = render(rec, 45)
    assert last.getpixel((422, 790)) == tuple(o25.COLORS["orange"])  # top face at the seat


def test_prompt_rules_match_v8() -> None:
    out = V8
    for old, new in design.PROMPT_RULES:
        assert old in out
        out = out.replace(old, new)
    assert "arrow" not in out and "callout" not in out


def test_design_motion_and_bricks() -> None:
    sc = adapters.build(clip(P168, "00000168")).scene
    bs = design.bricks(sc)
    assert bs[-1]["is_new"] and bs[-1]["corner"] == pytest.approx(
        (4 * design.S, 0.0, design.BASE_Z + design.BRICK_H)
    )
    assert design.motion(sc, 0) == design.start_corner(sc, bs[-1])
    assert design.motion(sc, 8) == design.motion(sc, 0)
    assert design.motion(sc, 27) == pytest.approx(bs[-1]["corner"])
    # The carry height clears the tallest brick of the model.
    top = max(q["corner"][2] + q["size"][2] for q in bs[:-1])
    assert design.motion(sc, 15)[2] > top
    x0, y0, x1, y1 = design.baseplate(sc)
    assert x0 < 4 * design.S and x1 > 8 * design.S and y0 < -4 * design.S


def test_register_excludes_unphysical_seats() -> None:
    # Bridge 00000217: the new 2x4 at (0, 4, 6) passes through the deck brick at (0, 1, 6).
    objs = [
        brick("2x2", "white", [0, 0, 0], [2, 2, 3], False, 0, [0, 0]),
        brick("2x4", "white", [0, 1, 6], [2, 4, 3], False, 1, [0, 0]),
        brick("2x4", "red", [0, 4, 6], [2, 4, 3], True, 2, [0, 0]),
    ]
    p = {
        "step": 2,
        "model_type": "bridge",
        "model_name": "x",
        "new_brick_index": 2,
        "objects": objs,
    }
    rec = adapters.build(clip(p, "00000217"))
    assert "new_brick_interpenetrates" in rec.flags and o25.EXCLUDED in rec.flags
    # Stairs 00000014: a 2x2 at (0, 8, 12) only touches the step below at an edge.
    objs = [
        brick("2x2", "white", [0, 6, 9], [2, 2, 3], False, 0, [0, 0]),
        brick("2x2", "red", [0, 8, 12], [2, 2, 3], True, 1, [0, 0]),
    ]
    p = {
        "step": 1,
        "model_type": "stairs",
        "model_name": "x",
        "new_brick_index": 1,
        "objects": objs,
    }
    rec = adapters.build(clip(p, "00000014"))
    assert "floating_new_brick" in rec.flags and o25.EXCLUDED in rec.flags
    assert o25.EXCLUDED not in adapters.build(clip(P168, "00000168")).flags


def test_start_is_screen_left_of_the_model_and_off_the_baseplate() -> None:
    sc = adapters.build(clip(P168, "00000168")).scene
    gx, gy = design.start_grid(sc)
    a = [o["position"][0] - o["position"][1] - o["size"][1] for o in P168["objects"]]
    assert gx - gy < min(a) - 3  # left of every model corner on screen
    x0, y0, x1, y1 = design.baseplate(sc)
    assert gx * design.S < x0 or -gy * design.S > y1  # not on the baseplate
