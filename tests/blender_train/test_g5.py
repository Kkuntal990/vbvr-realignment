"""G-5 adapter and design invariants (multi-object placement onto colour-matched stars)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g5
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g5.py"
V8 = (
    "The scene contains multiple colored objects and star markers. Keep all star markers "
    "unchanged in position. Move each colored object to the star marker with the same color "
    "using straight paths, aligning the center of each object with the center of its "
    "matching star marker."
)
# Staged clip 00000052 (48 frames).
STAGED = {
    "objects": [
        {"id": 0, "shape": "circle", "color": "yellow", "size": 56, "position": [701, 521]},
        {"id": 1, "shape": "rectangle", "color": "green", "size": 91, "position": [178, 431]},
    ],
    "markers": [
        {"id": 0, "color": "yellow", "size": 28, "position": [615, 316]},
        {"id": 1, "color": "green", "size": 28, "position": [386, 714]},
    ],
}


def clip(params: dict, cid: str = "00000052") -> SourceClip:
    return SourceClip("G-5", cid, f"G-5_x/t/x_{cid}/ground_truth.mp4", V8, params)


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
    assert rec.frames == 48 and rec.fps == 16.0
    ball, book = rec.entity("obj_0"), rec.entity("obj_1")
    assert (ball.state(0)["x"], ball.state(0)["y"]) == (701, 521)
    assert (ball.state(47)["x"], ball.state(47)["y"]) == (615, 316)
    assert ball.geom.params == {"r": 56}
    assert book.geom.params == {"w": 136.5, "h": 91}
    assert ball.color == (253, 254, 96) and book.color == (97, 255, 97)
    assert rec.entity("marker_yellow").color == ball.color
    assert rec.answer["placements"] == {"obj_0": [615, 316], "obj_1": [386, 714]}
    assert rec.flags == []


def test_linear_timing() -> None:
    # Measured: every object moves at once, u = f / 47 (tracked centres, 10 clips).
    rec = adapters.build(clip(STAGED))
    ball = rec.entity("obj_0")
    for f in (0, 12, 24, 47):
        u = f / 47
        assert ball.state(f)["x"] == pytest.approx(701 + (615 - 701) * u, abs=0.01)
        assert ball.state(f)["y"] == pytest.approx(521 + (316 - 521) * u, abs=0.01)


def test_marker_covered_only_on_arrival() -> None:
    rec = adapters.build(clip(STAGED))
    for name in ("marker_yellow", "marker_green"):
        m = rec.entity(name)
        assert m.state(0)["visible"] is True
        assert m.state(47)["visible"] is False  # under its own object, as in the source


def test_sparkle_marker_geometry() -> None:
    pts = g5.sparkle_points()
    assert len(pts) == 4 * g5.SPARKLE_SEG
    reach = max(math.hypot(x, y) for x, y in pts)
    assert reach == pytest.approx(g5.SPARKLE_R, abs=0.01)
    # Quadratic Bezier sides with the control point at the centre: each side's midpoint lies
    # at R * sqrt(2) / 4 from the centre (a straight-sided star would put it at R / sqrt(2)).
    assert min(math.hypot(x, y) for x, y in pts) == pytest.approx(
        g5.SPARKLE_R * 2**0.5 / 4, abs=0.02
    )


def test_crossing_paths_flagged() -> None:
    crossing = {
        "objects": [
            {"id": 0, "shape": "square", "color": "red", "size": 56, "position": [200, 500]},
            {"id": 1, "shape": "circle", "color": "blue", "size": 56, "position": [800, 500]},
        ],
        "markers": [
            {"id": 0, "color": "red", "size": 28, "position": [800, 200]},
            {"id": 1, "color": "blue", "size": 28, "position": [200, 200]},
        ],
    }
    assert "paths_cross" in adapters.build(clip(crossing)).flags


def test_answer_blind_first_frame() -> None:
    other = {
        "objects": STAGED["objects"],
        "markers": [dict(m, position=[m["position"][0] + 100, m["position"][1]])
                    for m in STAGED["markers"]],
    }  # fmt: skip
    a, b = adapters.build(clip(STAGED)), adapters.build(clip(other))
    for eid in ("obj_0", "obj_1"):
        assert a.entity(eid).state(0) == b.entity(eid).state(0)


def test_prompt_rules_match_v8_and_drop_abstract_nouns() -> None:
    out = phrase_map(V8, design_constant("PROMPT_RULES"))
    assert "marker" not in out and "object" not in out
    assert "star decal" in out and "craft item" in out
    assert "using straight paths" in out


def test_design_paints_every_colour_name_distinctly() -> None:
    paint = design_constant("PAINT")
    assert set(paint) == set(g5.PALETTE)
    cols = list(paint.values())
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            assert math.dist(a, b) > 60


def test_design_star_scale_keeps_decal_covered() -> None:
    # The scaled decal must stay under every footprint at arrival. The triangle is the
    # tightest case: its half-width at the decal's horizontal tips is 29.4 px, so the tips
    # may poke out by under 5 canvas px (2 px at 512^2, inside the pouch's tilt shadow).
    r = g5.SPARKLE_R * design_constant("STAR_SCALE")
    assert r - 29.4 < 5
    assert r < 45  # rectangle half-height, the next tightest
    assert r * 2 * 0.427 >= 24  # >= verifier span floor at 512^2 under the eval camera
