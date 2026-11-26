"""G-43 record, fade model, furniture layout, calibration and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g43
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g43.py"
V8 = (
    "The scene shows a floorplan with multiple rooms. Identify the kitchen and draw a green "
    "rectangular box around it to highlight it."
)
V8_LIVING = V8.replace("the kitchen", "the living room")
FOUR = {
    "rooms": [
        {"rect": [60, 60, 551.453748, 387.15539], "type": "kitchen"},
        {"rect": [551.453748, 60, 964, 387.15539], "type": "bathroom"},
        {"rect": [60, 387.15539, 551.453748, 964], "type": "storage"},
        {"rect": [551.453748, 387.15539, 964, 964], "type": "bedroom"},
    ],
    "target_index": 0,
    "target_type": "kitchen",
}


def nine(target: int = 4, kind: str = "living") -> dict:
    """A 3 x 3 plan with the smallest rooms the parameters allow (240 px)."""
    xs, ys = [60, 300, 540, 964], [60, 300, 724, 964]
    types = ["bedroom", "kitchen", "bathroom", "storage", kind, "storage", "bathroom",
             "bedroom", "kitchen"]  # fmt: skip
    rooms = [
        {"rect": [xs[c], ys[r], xs[c + 1], ys[r + 1]], "type": types[3 * r + c]}
        for r in range(3)
        for c in range(3)
    ]
    return {"rooms": rooms, "target_index": target, "target_type": kind}


def clip(params: dict = FOUR, prompt: str = V8, cid: str = "00000033") -> SourceClip:
    return SourceClip("G-43", cid, f"G-43_x/t/x_{cid}/ground_truth.mp4", prompt, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def test_fade_model_matches_measurement() -> None:
    measured = {4: 0.032, 8: 0.259, 12: 0.49, 16: 0.709, 20: 0.939, 21: 0.991}
    for f, a in measured.items():
        assert abs(g43.box_alpha(f) - a) < 0.01, f
    assert [g43.box_alpha(f) for f in range(4)] == [0.0] * 4
    assert all(g43.box_alpha(f) == 1.0 for f in range(21, 28))
    assert g43.first_box_frame() == 4


def test_record_entities_answer_and_events() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 28 and rec.fps == 16.0
    assert [e.id for e in rec.entities][-1] == "box"  # drawn on top
    assert sum(e.kind == "room" for e in rec.entities) == 4
    box = rec.entity("box")
    assert box.answer_dependent and box.attrs["target"] == "room_0"
    assert [s["visible"] for s in box.track[:5]] == [False] * 4 + [True]
    assert rec.answer["target_type"] == "kitchen"
    assert [e["frame"] for e in rec.events] == [3, 4, 21]


def test_raster_draws_walls_inward_and_box_outside() -> None:
    rec = adapters.build(clip())
    final = np.asarray(render(rec, 27)).astype(int)
    first = np.asarray(render(rec, 0)).astype(int)
    col = 300
    # kitchen top wall 60..69, box band 44..59, background above
    assert (first[60:70, col] == g43.WALL).all()
    assert (first[44:60, col] == g43.BACKGROUND).all()
    assert (final[45:59, col] == g43.GREEN).all()
    assert (final[40, col] == g43.BACKGROUND).all()
    # the band covers the bathroom's left wall (x 552..567) at the kitchen's height
    assert (final[223, 555:566] == g43.GREEN).all()
    # mid-fade: composited, i.e. between the wall and green over the wall
    mid = np.asarray(render(rec, 12)).astype(int)[223, 558]
    a = g43.box_alpha(12)
    want = np.asarray(g43.WALL) + a * (np.asarray(g43.GREEN) - np.asarray(g43.WALL))
    assert np.abs(mid - want).max() <= 2


def test_prompt_rule_matches_both_templates() -> None:
    rules = design_constant("PROMPT_RULES")
    for text in (V8, V8_LIVING):
        for old, _new in rules:
            assert old in text


def test_furniture_layout_clean_at_extremes() -> None:
    for params in (FOUR, nine(4, "living"), nine(0, "bedroom"), nine(2, "bathroom")):
        for cid in ("00000001", "00009999"):
            rooms = g43.furniture(params["rooms"], cid)
            assert g43.layout_problems(rooms) == []
            assert [r["kind"] for r in rooms] == [r["type"] for r in params["rooms"]]


def test_layout_problems_catches_overlap() -> None:
    rooms = g43.furniture(FOUR["rooms"], "x")
    bed = next(it for it in rooms[3]["items"] if it["type"] == "bed")
    wardrobe = next(it for it in rooms[3]["items"] if it["type"] == "wardrobe")
    wardrobe["bbox"] = list(bed["bbox"])
    assert any("overlaps" in p for p in g43.layout_problems(rooms))


def test_calibrate_masks_icons_not_walls() -> None:
    rec = adapters.build(clip())
    frame = np.asarray(render(rec, 0)).copy()
    frame[200:260, 200:300] = (180, 160, 140)  # a furniture icon in the kitchen
    frame[62:68, 400:460] = (200, 220, 255)  # an icon crossing the top wall
    rec = g43.calibrate(rec, frame)
    cover = np.zeros(frame.shape[:2], bool)
    for x0, y0, x1, y1 in rec.scene["g1_ignore"]:
        cover[y0:y1, x0:x1] = True
    assert cover[200:260, 200:300].all() and cover[62:68, 400:460].all()
    # the walls themselves stay checked
    assert not cover[60:70, 100:380].any()
    assert not cover[100:370, 60:70].any()


def test_design_box_radius_is_half_the_band() -> None:
    assert abs(design_constant("BOX_RADIUS") - 8 * 12 / 1024) < 1e-9
