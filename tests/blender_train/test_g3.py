"""G-3 adapter, planner and design invariants (stable sort of six baking dishes)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g3
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g3.py"
V8 = (
    "The scene contains two types of shapes. Keep all shapes unchanged in appearance (type, "
    "size, and color). Only rearrange their positions: first group the shapes by type, then "
    "within each group, sort the shapes from smallest to largest (left to right), and arrange "
    "all shapes in a single horizontal line from left to right."
)
RED = [230, 105, 105]
# Staged clip 00000034 (parameters copied from outputs/omni-train/train-r1/source).
P34 = {
    "groups": [
        [
            {"type": "square", "size": 62, "color": RED, "initial_position": [173, 716],
             "final_position": [92, 512]},
            {"type": "square", "size": 104, "color": RED, "initial_position": [686, 341],
             "final_position": [195, 512]},
            {"type": "square", "size": 174, "color": RED, "initial_position": [227, 317],
             "final_position": [354, 512]},
        ],
        [
            {"type": "triangle", "size": 97, "color": RED, "initial_position": [494, 243],
             "final_position": [509, 512]},
            {"type": "triangle", "size": 145, "color": RED, "initial_position": [686, 770],
             "final_position": [650, 512]},
            {"type": "triangle", "size": 216, "color": RED, "initial_position": [349, 635],
             "final_position": [851, 512]},
        ],
    ],
    "type_order": ["square", "triangle"],
}  # fmt: skip


def clip(params: dict, cid: str = "00000034") -> SourceClip:
    return SourceClip("G-3", cid, f"G-3_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_staged_clip_record() -> None:
    rec = adapters.build(clip(P34))
    assert rec.frames == 96 and rec.fps == 12.0 and len(rec.entities) == 6
    big = rec.entity("dish_12")
    assert big.attrs["g1_skip_outline_sliver"]
    assert big.geom.type == "poly" and big.geom.params["points"][2] == [0.0, -108.0]
    assert big.state(0) == {"x": 349.0, "y": 635.0}
    assert big.state(g3.MOVE_START) == big.state(0)
    assert big.state(g3.MOVE_END) == {"x": 851.0, "y": 512.0}
    # Fitted on clip 00000051: t = (f - 18) / 59, e.g. 0.508 on frame 48 (measured 0.505-0.515).
    mid = big.state(48)
    assert mid["x"] == pytest.approx(349 + 502 * 30 / 59, abs=0.01)
    assert mid["y"] == pytest.approx(635 - 123 * 30 / 59, abs=0.01)
    assert big.state(77) == big.state(95) == {"x": 851.0, "y": 512.0}
    assert rec.entity("dish_00").geom.params == {"w": 62.0, "h": 62.0}
    assert [r[0] for r in rec.answer["row"]] == ["square"] * 3 + ["triangle"] * 3
    assert rec.flags == ["both_groups_same_colour"]
    assert rec.events == []
    # Paint order (raster list order) is parameter order, as the source draws them.
    assert [e.id for e in rec.entities] == ["dish_00", "dish_01", "dish_02", "dish_10",
                                            "dish_11", "dish_12"]  # fmt: skip


def test_planner_direct_order_matches_eval_planner() -> None:
    import sys

    vendor = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/vendor_eval_r2"
    sys.path.insert(0, str(vendor))
    try:
        from review_bakeware_motion import plan as eval_plan
    finally:
        sys.path.remove(str(vendor))
    rec = adapters.build(clip(P34))
    objs = g3.eval_objects(rec)
    ours = g3.pick_and_place_plan(objs, rec.frames)
    theirs = eval_plan({"objects": objs, "frames": rec.frames})
    assert ours["order"] == theirs["order"] and ours["parked"] == []
    for a, b in zip(ours["dish_paths"], theirs["dish_paths"]):
        flat = [v for q in a for v in q]
        assert flat == pytest.approx([v for q in b for v in q], abs=1e-3)
    # The arm only differs before the first pick (HOME instead of over the first dish).
    first_pick = 5 + int(0.12 * (rec.frames - 12) / 6) + 1
    for f in range(first_pick, rec.frames):
        assert ours["arm"][f]["position"] == pytest.approx(theirs["arm"][f]["position"], abs=1e-3)
    assert ours["arm"][0]["position"][:2] == list(g3.HOME)


def test_planner_parks_a_dish_in_a_cycle() -> None:
    # Two dishes swap places: each destination is under the other dish.
    def dish(kind, size, a, b):
        return {"type": kind, "size": size, "color": RED, "initial_position": a,
                "final_position": b}  # fmt: skip

    p = {
        "groups": [
            [dish("square", 150, [300, 512], [700, 512]),
             dish("square", 60, [150, 200], [100, 512]),
             dish("square", 70, [850, 850], [180, 512])],
            [dish("circle", 150, [700, 512], [300, 512]),
             dish("circle", 60, [150, 850], [450, 512]),
             dish("circle", 70, [850, 200], [880, 512])],
        ],
        "type_order": ["square", "circle"],
    }  # fmt: skip
    rec = adapters.build(clip(p))
    objs = g3.eval_objects(rec)
    plan = g3.pick_and_place_plan(objs, rec.frames, g3.counter_layout(objs)["obstacles"])
    assert len(plan["parked"]) == 1 and len(plan["moves"]) == 7
    # Every dish ends exactly at its destination and starts at its start.
    for o, path in zip(objs, plan["dish_paths"]):
        assert path[0][:2] == pytest.approx(list(g3.xy(o["path"][0])))
        assert path[-1][:2] == pytest.approx(list(g3.xy(o["path"][-1])))
    assert plan["minimum_clearance"] >= 0.01


def test_first_frame_is_answer_blind() -> None:
    a = adapters.build(clip(P34))
    q = {**P34, "groups": [[dict(o) for o in g] for g in P34["groups"]]}
    q["groups"][0][0]["final_position"] = [700, 512]
    b = adapters.build(clip(q))
    for ea, eb in zip(a.entities, b.entities):
        assert ea.state(0) == eb.state(0)
    pa = g3.pick_and_place_plan(g3.eval_objects(a), a.frames)
    lay_a, lay_b = g3.counter_layout(g3.eval_objects(a)), g3.counter_layout(g3.eval_objects(b))
    assert pa["arm"][0]["position"] == [*g3.HOME, g3.TOP]
    assert lay_a["linen_xy"] == lay_b["linen_xy"] and lay_a["pin_xy"] == lay_b["pin_xy"]


def test_prompt_rules_match_v8_and_drop_abstract_nouns() -> None:
    rules = design_constant("PROMPT_RULES")
    text = V8
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    assert "shape" not in text
    assert "baking dishes" in text and "gantry gripper" in text
    assert "from smallest to largest (left to right)" in text


def test_field_camera_keeps_the_smallest_dish_legible() -> None:
    # designs.g3.field_camera: orthographic along the eval's 52 deg view, fitted to FIELD.
    import math

    x0, y0, x1, y1, top = design_constant("FIELD")
    fill = design_constant("FILL")
    e = math.radians(52)
    scale = max(x1 - x0, (y1 - y0) * math.sin(e) + top * math.cos(e)) / fill
    px_per_unit = 512 / scale
    assert 60 * g3.S * px_per_unit >= 26.0  # verifier floor: 24 px span
    # Every dish footprint (start, park, end) lies inside the field.
    assert g3.PARK_X[1] <= x1 and g3.PARK_Y[0] >= y0
    assert (933 + 225 / 2 - 512) * g3.S <= x1
