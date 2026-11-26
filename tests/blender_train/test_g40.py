"""G-40 adapter and design invariants (touching shapes turn about their centres, then slide)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters, raster
from think_gen.blender_train.adapters import g40
from think_gen.blender_train.blender.designs import g40 as design
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g40.py"
V8 = (
    "The scene shows objects on the left side and dashed target outlines on the right side. "
    "The dashed target outlines remain completely stationary. For each object, first rotate "
    "it in place to match the orientation of its corresponding dashed target outline, then "
    "move it horizontally to the right so that it aligns exactly with and fits within its "
    "corresponding dashed target outline."
)
# Staged clip 00000869 (35 frames): a triangle under a circle, stacked, touching.
OBJECTS = [
    {"shape": "triangle", "color": [120, 175, 235], "size": 93, "start_angle": 53,
     "target_angle": -45, "start_center": [277.711786, 611.0],
     "target_center": [653.799781, 611.0]},
    {"shape": "circle", "color": [120, 175, 235], "size": 99, "start_angle": 64,
     "target_angle": -78, "start_center": [277.711786, 419.693208],
     "target_center": [861.675177, 419.693208]},
]  # fmt: skip


def clip(objects: list[dict] = OBJECTS) -> SourceClip:
    return SourceClip("G-40", "00000869", "G-40_x/t/x_00000869/ground_truth.mp4", V8,
                      {"objects": objects})  # fmt: skip


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_clip_record_timing() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 35 and rec.fps == 16.0
    circ = rec.entity("object_1")
    # Measured on the video: split angle 26 deg (= 90 - 64) to frame 3, 168 deg from frame 15.
    assert circ.state(0)["angle"] == -64 and circ.state(3)["angle"] == -64
    assert circ.state(15)["angle"] == 78 and circ.state(34)["angle"] == 78
    assert circ.state(9)["angle"] == pytest.approx(-64 + 142 * 6 / 12, abs=1e-3)
    # Centre x measured 277.0 at frame 15, 310.1 at 16, 860.9 at 33.
    assert circ.state(15)["x"] == pytest.approx(277.71, abs=0.01)
    assert circ.state(16)["x"] == pytest.approx(277.71 + 583.96 / 18, abs=0.01)
    assert circ.state(33)["x"] == pytest.approx(861.68, abs=0.01)
    assert rec.entity("object_1_light").attrs["part_of"] == "object_1"
    assert "triangle_obtuse" in rec.flags and "circle_rotation_unspecified" in rec.flags
    assert "colour_repeated" in rec.flags and "objects_overlap" not in rec.flags


def test_triangle_is_three_vertices_60_degrees_apart() -> None:
    # Measured on clip 00000869 frame 0: vertices at 37.7 / 93.7 / 341.4 deg (y up), radius
    # ~89 inside a 1 px edge; the source angle 53 turns the shape clockwise.
    rec = adapters.build(clip())
    tri = rec.entity("object_0")
    s = tri.state(0)
    pts = [(x, y) for x, y in raster.entity_polygons(tri, s)[0][1]]
    angs = sorted(
        round(math.degrees(math.atan2(-(y - s["y"]), x - s["x"])) % 360, 1) for x, y in pts
    )
    assert angs == pytest.approx([37.0, 97.0, 337.0], abs=0.2)
    assert all(math.hypot(x - s["x"], y - s["y"]) == pytest.approx(93, abs=0.01) for x, y in pts)


def test_circle_dark_half_faces_90_minus_angle() -> None:
    rec = adapters.build(clip())
    dark = raster.entity_mask(rec, rec.entity("object_1"), 0)
    ys, xs = np.nonzero(dark)
    s = rec.entity("object_1").state(0)
    ang = math.degrees(math.atan2(-(ys.mean() - s["y"]), xs.mean() - s["x"]))
    assert ang == pytest.approx(90 - 64, abs=1.5)  # raster pixel-centre offset ~1 deg
    assert rec.entity("object_1_light").color == (144, 210, 255)


def test_answer_blind_first_frame() -> None:
    other = [dict(o, target_angle=-o["target_angle"],
                  target_center=[o["target_center"][0] + 20, o["target_center"][1]])
             for o in OBJECTS]  # fmt: skip
    a, b = adapters.build(clip()), adapters.build(clip(other))
    for eid in ("object_0", "object_1", "object_1_light", "object_1_rim"):
        assert a.entity(eid).state(0) == b.entity(eid).state(0)


def test_prompt_rules_match_v8() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PROMPT_RULES"
    )  # fmt: skip
    out = phrase_map(V8, rules)
    assert "object" not in out and "cement floor tiles" in out and "For each tile" in out
    assert "dashed target outlines" in out


def test_side_by_side_pass_lifts_the_later_tile() -> None:
    # Side by side on y = 512; the left hexagon goes to the far target, so it passes the
    # circle while sliding (the source draws it over): it lifts over and lands again.
    objs = [
        {"shape": "circle", "color": [180, 180, 180], "size": 88, "start_angle": -36,
         "target_angle": 63, "start_center": [343.3, 512.0], "target_center": [660.0, 512.0]},
        {"shape": "hexagon", "color": [235, 120, 120], "size": 95, "start_angle": 0,
         "target_angle": 30, "start_center": [160.3, 512.0], "target_center": [880.0, 512.0]},
    ]  # fmt: skip
    rec = adapters.build(clip(objs))
    assert "objects_overlap" in rec.flags
    lift = design.lift_plan(rec)
    assert not any(lift[0]) and max(lift[1]) >= design.T_TILE
    assert lift[1][0] == 0 and lift[1][-1] == 0
    for f in range(rec.frames):
        if (
            design.penetration(
                design.footprint(design.tiles(rec)[0], f), design.footprint(design.tiles(rec)[1], f)
            )
            > 2 * design.S
        ):
            assert lift[1][f] >= design.T_TILE  # fmt: skip


def test_triangle_anchor_is_on_the_tile_not_the_pivot() -> None:
    rec = adapters.build(clip())
    tri = design.tiles(rec)[0]
    x, y, z = design.anchor_xyz(tri, 0, 0.0)
    X, Y = design.world_xy(tri.state(0)["x"], tri.state(0)["y"])
    # Centroid of a 30-30-120 triangle of circumradius r is 2r/3 from the pivot.
    assert math.hypot(x - X, y - Y) == pytest.approx(2 / 3 * 93 * design.S, rel=1e-3)
    assert z == pytest.approx(design.T_TILE)


def test_inset_and_dashes() -> None:
    sq = design.local_outline("square", 100)
    inner = design.inset(sq, 0.01)
    assert max(abs(v) for p in inner for v in p) == pytest.approx(0.15 - 0.01, abs=1e-9)
    segs = design.dashes(design.local_outline("hexagon", 100))
    drawn = sum(math.dist(a, b) for a, b in segs)
    assert drawn / (6 * 0.15) == pytest.approx(design.DASH / (design.DASH + design.GAP), rel=0.05)


def test_overlap_flag_matches_design_lift() -> None:
    rec = adapters.build(clip())
    assert g40.overlaps(OBJECTS) == {} and not any(any(v) for v in design.lift_plan(rec))
