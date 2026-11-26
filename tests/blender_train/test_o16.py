"""O-16 colour addition: adapter timing, overlap geometry, copied mixed colour, prompt rules."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o16
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import visible_masks

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o16.py"
PROMPTS = [
    "Two circular balls with different colors are positioned at different locations. Animate "
    "them moving toward each other at the same speed until they completely merge. When "
    "overlapping, the overlapping region displays the additive mixture of their colors. Stop "
    "when fully merged at the midpoint.",
    "Two colored circular balls start at separate positions. They move toward each other at "
    "equal speeds until fully overlapping and merging into one. The overlapping region and "
    "final merged ball show the additive mixture of their colors.",
]
# Staged clip 00000027 (80 frames).
PARAMS = {
    "objects": [
        {"symbol": "ball", "initial_center": [724, 300], "color": [202, 193, 184], "radius": 120},
        {"symbol": "ball", "initial_center": [357, 527], "color": [136, 199, 76], "radius": 120},
        {"symbol": "ball", "final_center": [540.5, 413.5], "color": [219, 255, 169],
         "radius": 120},
    ]
}  # fmt: skip


def clip(params: dict = PARAMS, prompt: str = PROMPTS[0]) -> SourceClip:
    return SourceClip("O-16", "00000027", "O-16_x/t/x_00000027/ground_truth.mp4", prompt, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"), {})  # noqa: S307
    raise KeyError(name)


def test_timing_holds_then_merges_at_midpoint() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 80 and rec.fps == 16.0
    a = rec.entity("pool_a")
    assert (a.state(0)["x"], a.state(0)["y"]) == (724, 300)
    assert a.state(o16.MOVE_START) == a.state(0)
    s = rec.entity("pool_mix").state(o16.MOVE_END)
    assert (s["x"], s["y"]) == (540.5, 413.5) and s["visible"]
    assert not a.state(o16.MOVE_END)["visible"] and a.state(o16.MOVE_END - 1)["visible"]


def test_mixed_colour_is_copied_not_recomputed() -> None:
    rec = adapters.build(clip())
    assert rec.entity("pool_mix").color == (219, 255, 169)
    assert rec.answer["mixed_color"] == [219, 255, 169]
    # The copy survives a parameter set where the rule and a physical sum disagree.
    p = {"objects": [dict(o) for o in PARAMS["objects"]]}
    p["objects"][2] = {**p["objects"][2], "color": [1, 2, 3]}
    assert adapters.build(clip(p)).entity("pool_mix").color == (1, 2, 3)


def test_lens_is_the_intersection() -> None:
    a, b, r = (300.0, 400.0), (420.0, 400.0), 120.0
    pts = np.array(o16.lens(a, b, r)) + a
    assert np.all(np.hypot(*(pts - a).T) <= r + 0.01)
    assert np.all(np.hypot(*(pts - b).T) <= r + 0.01)
    assert o16.lens(a, (a[0] + 241, a[1]), r) == []
    # Area against the closed form of two equal circles at distance d.
    d = 120.0
    exact = 2 * r * r * math.acos(d / (2 * r)) - d / 2 * math.sqrt(4 * r * r - d * d)
    x, y = pts.T
    area = 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
    assert abs(area - exact) / exact < 0.01


def test_raster_overlap_frame_shows_three_regions() -> None:
    rec = adapters.build(clip())
    f = next(e["frame"] for e in rec.events if e["type"] == "overlap")
    m = visible_masks(rec, f)
    assert all(m[k].sum() > 5000 for k in ("pool_a", "pool_b", "pool_mix"))
    assert not (m["pool_a"] & m["pool_mix"]).any()
    assert not visible_masks(rec, 0)["pool_mix"].any()


def test_answer_blind_first_frame() -> None:
    p = {"objects": [dict(o) for o in PARAMS["objects"]]}
    p["objects"][2] = {**p["objects"][2], "color": [10, 20, 30]}
    a, b = adapters.build(clip()), adapters.build(clip(p))
    assert visible_masks(a, 0)["pool_a"].sum() == visible_masks(b, 0)["pool_a"].sum()
    assert not a.entity("pool_mix").state(0)["visible"]


def test_prompt_rules_cover_both_wordings() -> None:
    for text in PROMPTS:
        rules = design_constant("PROMPT_RULES")
        if "merged ball" in text:
            rules = rules + design_constant("PROMPT_RULES_MERGED")
        for old, new in rules:
            assert old in text
            text = text.replace(old, new)
        assert "ball" not in text and "spotlight pools" in text


def test_lens_starts_inside_the_outlines() -> None:
    # The mixed region is the intersection of the fills (radius 118), so it appears only
    # once the centres are closer than 236 px; nearer contact only the outlines touch.
    rec = adapters.build(clip())
    a, b, mix = rec.entity("pool_a"), rec.entity("pool_b"), rec.entity("pool_mix")
    for f in range(rec.frames):
        d = math.dist((a.state(f)["x"], a.state(f)["y"]), (b.state(f)["x"], b.state(f)["y"]))
        assert bool(mix.state(f)["visible"]) == (d < 2 * (o16.RADIUS - o16.OUTLINE_W))
