"""G-8 adapter and design invariants (track the bordered object to below the starred one)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g8
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g8.py"
V8 = (
    "The object marked with a green border is the only object that moves. It moves "
    "horizontally to align directly below the object with a red star at its center. Track "
    "the movement with the green border as the object moves."
)
# Staged clip 00000013 (60 frames).
STAGED = {
    "objects": [
        {"x": 826, "y": 119, "size": 97, "shape": "heptagon", "color": [153, 53, 136],
         "is_target": True, "is_tracked": False},
        {"x": 740, "y": 357, "size": 111, "shape": "pentagon", "color": [229, 80, 185],
         "is_target": False, "is_tracked": True},
        {"x": 581, "y": 246, "size": 110, "shape": "triangle", "color": [191, 229, 45],
         "is_target": False, "is_tracked": False},
        {"x": 474, "y": 817, "size": 89, "shape": "octagon", "color": [153, 53, 111],
         "is_target": False, "is_tracked": False},
    ],
    "target_x": 826,
    "target_y": 357,
}  # fmt: skip


def clip(params: dict, cid: str = "00000013") -> SourceClip:
    return SourceClip("G-8", cid, f"G-8_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    """A module-level constant of the design (it imports bpy, so it is parsed, not run)."""
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            expr = compile(ast.Expression(node.value), str(DESIGN), "eval")
            return eval(expr, {"__builtins__": {}})  # noqa: S307 - literals and arithmetic
    raise KeyError(name)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map`` (every rule must match)."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_clip_record() -> None:
    rec = adapters.build(clip(STAGED))
    assert rec.frames == 60 and rec.fps == 16.0
    mover, border = rec.entity("obj_1"), rec.entity("border")
    assert mover.role == "task" and rec.entity("obj_0").role == "marker"
    assert rec.entity("star").attrs["on"] == "obj_0"
    assert mover.track == border.track
    assert rec.answer == {"final_x": 826, "y": 357, "dx": 86}
    assert "objects_overlap" in rec.flags  # the triangle overlaps the pentagon in the source
    assert "tiny_move" not in rec.flags


def test_timing_hold_move_hold() -> None:
    # Measured: frames 0-5 hold, constant speed to frame 54, hold to 59.
    rec = adapters.build(clip(STAGED))
    xs = [s["x"] for s in rec.entity("obj_1").track]
    assert xs[:6] == [740] * 6 and xs[54:] == [826] * 6
    assert xs[30] == pytest.approx(740 + 86 * 25 / 49, abs=0.01)
    assert {s["y"] for s in rec.entity("obj_1").track} == {357}


@pytest.mark.parametrize(
    ("shape", "extent"),
    [
        # Fill extents measured on isolated source objects (x0, x1, y0, y1) / size, outline
        # excluded (~0.02-0.03 inside the true edge).
        ("circle", (-0.473, 0.473, -0.474, 0.473)),
        ("square", (-0.474, 0.473, -0.475, 0.473)),
        ("rectangle", (-0.721, 0.722, -0.474, 0.472)),
        ("diamond", (-0.687, 0.677, -0.688, 0.678)),
        ("triangle", (-0.817, 0.813, -0.937, 0.473)),
        ("pentagon", (-0.921, 0.911, -0.962, 0.780)),
        ("hexagon", (-0.847, 0.837, -0.969, 0.965)),
        ("heptagon", (-0.881, 0.972, -0.949, 0.939)),
        ("octagon", (-0.904, 0.894, -0.905, 0.894)),
        ("star", (-0.883, 0.873, -0.917, 0.733)),
    ],
)
def test_shape_footprints_match_measured_extents(shape: str, extent: tuple) -> None:
    pts = g8.outline(shape, 1.0)
    if pts is None:
        x0, x1, y0, y1 = -0.5, 0.5, -0.5, 0.5
    else:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    # The 2 px black outline eats more of the fill at acute corners (60 deg triangle, 36 deg
    # star tips: 2 / sin(half angle) = 4-6.5 px, i.e. 0.04-0.07 of a size-100 shape).
    tol = {"triangle": 0.08, "star": 0.1}.get(shape, 0.05)  # star: IoU 0.975 is the fit
    for model, seen in zip((x0, x1, y0, y1), extent):
        assert abs(model - seen) < tol, (shape, model, seen)


def test_border_is_the_shape_at_1_1_stroked_inward() -> None:
    # Measured green extents: hexagon 103 vertices 110-114 px; circle 81 41-45 px.
    hexa = g8.border_geom("hexagon", 103)
    assert hexa.type == "outline"
    reach = max(math.hypot(*q) for q in hexa.params["points"])
    assert 110 < reach < 114
    ring = g8.border_geom("circle", 81)
    assert 41 < ring.params["r"] < 45
    rect = g8.border_geom("rectangle", 117).params["points"]
    assert 93 < max(q[0] for q in rect) < 98.5 and 60 < max(q[1] for q in rect) < 65.5


def test_tiny_move_flag_and_answer_blind_first_frame() -> None:
    near = dict(STAGED, target_x=750)
    rec = adapters.build(clip(near))
    assert "tiny_move" in rec.flags
    a = adapters.build(clip(STAGED))
    assert rec.entity("obj_1").state(0) == a.entity("obj_1").state(0)
    assert rec.entity("border").state(5) == a.entity("border").state(5)


def test_prompt_rules_match_v8_and_drop_abstract_nouns() -> None:
    out = phrase_map(V8, design_constant("PROMPT_RULES"))
    assert "object" not in out and "border" not in out
    assert "green frame" in out and "red star at its center" in out
    assert "moves horizontally to align directly below" in out


def test_design_star_legible_and_inside_smallest_target() -> None:
    r = design_constant("STAR_R")
    assert 2 * r * 0.951 * 36.4 >= 24  # px at 512^2 under the eval camera (36.4 px / unit)
    smallest_inradius = 0.4 * 80 * 12 / 1024  # star shape at size 80, world units
    assert r * design_constant("STAR_INNER") < smallest_inradius
