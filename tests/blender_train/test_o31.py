"""O-31 adapter and design invariants (ball eating: a black putty ball absorbs coloured balls)."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o31
from think_gen.blender_train.blender.designs import o31 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "In the scene, there is a black ball and several colored balls of different sizes. The "
    "black ball can eat balls that are smaller than itself. After eating a ball, the black "
    "ball grows larger. Find the correct sequence to eat all colored balls step by step."
)
# Staged clip 00000286 (2 prey, 84 frames).
P286 = {
    "growth_factor": 1.5,
    "eating_sequence": [0, 1],
    "objects": [
        {"symbol": "ball", "type": "predator", "color": [0, 0, 0], "initial_size": 81.96,
         "initial_center": [889.31, 216.85], "final_size": 184.41,
         "final_center": [489.62, 509.39]},
        {"symbol": "ball", "type": "prey", "id": 0, "color": [255, 140, 0],
         "color_name": "orange", "size": 48.04, "center": [241.67, 766.14], "is_eaten": True,
         "eaten_order": 0},
        {"symbol": "ball", "type": "prey", "id": 1, "color": [147, 112, 219],
         "color_name": "purple", "size": 91.44, "center": [489.62, 509.39], "is_eaten": True,
         "eaten_order": 1},
    ],
}  # fmt: skip
# Staged clip 00002382 (register: eats 133.62 at black 132.0; no order obeys the rule).
P2382 = {
    "growth_factor": 1.5,
    "eating_sequence": [0, 1, 2, 3, 4],
    "objects": [
        {"symbol": "ball", "type": "predator", "color": [0, 0, 0], "initial_size": 88.0,
         "initial_center": [548.42, 289.49], "final_size": 668.25,
         "final_center": [773.85, 341.0]},
        {"symbol": "ball", "type": "prey", "id": 0, "color": [255, 105, 180],
         "color_name": "pink", "size": 59.76, "center": [467.0, 196.04], "is_eaten": True,
         "eaten_order": 0},
        {"symbol": "ball", "type": "prey", "id": 1, "color": [255, 140, 0],
         "color_name": "orange", "size": 133.62, "center": [355.06, 767.32], "is_eaten": True,
         "eaten_order": 1},
        {"symbol": "ball", "type": "prey", "id": 2, "color": [220, 20, 60],
         "color_name": "red", "size": 158.71, "center": [653.73, 536.45], "is_eaten": True,
         "eaten_order": 2},
        {"symbol": "ball", "type": "prey", "id": 3, "color": [255, 140, 0],
         "color_name": "orange", "size": 198.0, "center": [162.86, 585.12], "is_eaten": True,
         "eaten_order": 3},
        {"symbol": "ball", "type": "prey", "id": 4, "color": [255, 215, 0],
         "color_name": "yellow", "size": 198.0, "center": [773.85, 341.0], "is_eaten": True,
         "eaten_order": 4},
    ],
}  # fmt: skip


def clip(params: dict, cid: str) -> SourceClip:
    """A source clip with the v8 prompt."""
    return SourceClip("O-31", cid, f"O-31_x/ball_eating_{cid}/ground_truth.mp4", V8, params)


def test_frame_count_formula() -> None:
    """Measured frame counts of the staged clips: 84 / 95 / 108 / 108 / 104 for 2..6 prey."""
    assert [o31.frame_count(n) for n in range(2, 7)] == [84, 95, 108, 108, 104]


def test_record_timing_and_end_state() -> None:
    """Move 25 frames from frame 4, grow 11 frames, prey hidden from its arrival frame."""
    rec = adapters.build(clip(P286, "00000286"))
    assert rec.frames == 84 and rec.fps == 16.0
    black = rec.entity("black_ball")
    assert (black.track[4]["x"], black.track[4]["y"]) == (889.31, 216.85)
    assert (black.track[29]["x"], black.track[29]["y"]) == (241.67, 766.14)
    assert black.track[30]["scale"] == 1.0 and black.track[41]["scale"] == 1.5
    assert black.track[42]["x"] == 241.67 and black.track[67]["x"] == 489.62
    assert math.isclose(81.96 * black.track[-1]["scale"], 81.96 * 1.5**2, rel_tol=1e-6)
    p0 = rec.entity("prey_0")
    assert p0.track[28]["visible"] and not p0.track[29]["visible"]
    assert [e["frame"] for e in rec.events] == [29, 41, 67, 79]
    assert rec.entities[-1].id == "black_ball"  # drawn over every prey
    assert rec.flags == []


def test_rule_breaking_clip_is_excluded_but_g1_keeps_it() -> None:
    """D6: no order obeys "smaller than itself", so the clip is refused; G1 still tests it."""
    c = clip(P2382, "00002382")
    with pytest.raises(ValueError, match="excluded"):
        adapters.build(c)
    rec = o31.g1_record(c)
    rec.validate()
    assert "eats_not_smaller" in rec.flags and "equal_prey_sizes" in rec.flags
    assert not o31.any_feasible(88.0, [59.76, 133.62, 158.71, 198.0, 198.0])


def test_prompt_rules_match_v8() -> None:
    """Every rule matches the family's single v8 prompt."""
    out = V8
    for old, new in design.PROMPT_RULES:
        assert old in out
        out = out.replace(old, new)
    assert "black putty ball" in out and "colored putty balls" in out
    assert "clay modeling workbench" in out


def test_design_layout_keeps_order_and_clears_balls() -> None:
    """+DELTA diameters keep every comparison; enlarged starting balls never touch."""
    rec = o31.g1_record(clip(P2382, "00002382"))
    lay = design.layout(rec)
    black = rec.entity("black_ball")
    assert lay["diam"][0] == pytest.approx(88.0 + design.DELTA)
    assert lay["diam"][-1] == pytest.approx(88.0 * black.track[-1]["scale"] + design.DELTA)
    balls = [(lay["path"][0], lay["diam"][0])] + [(p["rest"], p["diam"]) for p in lay["pieces"]]
    for i in range(len(balls)):
        for j in range(i + 1, len(balls)):
            (a, da), (b, db) = balls[i], balls[j]
            assert math.dist(a, b) >= (da + db) / 2 + design.MIN_GAP - 1e-3
    for p in lay["pieces"]:
        assert p["diam"] >= 40 + design.DELTA
        # Hidden from the record's arrival frame on.
        e = rec.entity(p["id"])
        assert p["death"] == next(f for f, s in enumerate(e.track) if not s["visible"]) - 1


def test_relax_pushes_touching_balls_apart() -> None:
    """Two 40 px balls 5 px apart (the generator's minimum gap) are separated."""
    pts, shift = design.relax([[300.0, 300.0], [345.0, 300.0]], [40.0, 40.0])
    need = 40 + design.DELTA + design.MIN_GAP
    assert math.dist(*pts) >= need - 1e-3
    assert 0 < shift <= (need - 45) / 2 + 0.01


def test_props_avoid_the_swept_balls() -> None:
    """A prop is never placed where a ball passes; the eval spot is used when free."""
    rec = adapters.build(clip(P286, "00000286"))
    lay = design.layout(rec)
    occ = design.swept(lay)
    spot = design.free_spot(occ, design.ROLLER_SPOTS, design.ROLLER)
    assert spot is not None
    # The roller's spot is now taken: the scraper cannot be put on it.
    assert design.free_spot(occ, [spot], design.SCRAPER) is None
    full = occ | True
    assert design.free_spot(full, design.ROLLER_SPOTS, design.ROLLER) is None
