"""G-19 adapter: outlines, source timing, the pick-and-place plan and the arm timeline."""

from __future__ import annotations

import copy
import math

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g19
from think_gen.blender_train.params import SourceClip

# Source clip 00001334 (fitting set): four stars sorted small to large in a row.
PARAMS = {
    "objects": [
        {"id": 1, "shape": "star", "color": "red", "size": 0.051382,
         "initial_position": [0.766946, 0.63781], "target_position": [0.095691, 0.5]},
        {"id": 2, "shape": "star", "color": "lime", "size": 0.083077,
         "initial_position": [0.377985, 0.14563], "target_position": [0.281869, 0.5]},
        {"id": 3, "shape": "star", "color": "pink", "size": 0.13502,
         "initial_position": [0.373548, 0.830099], "target_position": [0.509866, 0.5]},
        {"id": 4, "shape": "star", "color": "brown", "size": 0.233656,
         "initial_position": [0.815165, 0.316373], "target_position": [0.825106, 0.5]},
    ],
    "arrange": "left-right",
    "sort": "small-big",
}  # fmt: skip
PROMPT = (
    "The scene shows objects of different sizes. Arrange the objects in a horizontal row "
    "from left to right, smallest to largest."
)


def phrase_map(text: str, rules: list) -> str:
    """``blender.common.phrase_map`` semantics (that module needs bpy)."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-19", "00001334", "G-19_x/t/x_00001334/ground_truth.mp4", PROMPT, params)


def test_record_builds_with_source_timing() -> None:
    rec = adapters.build(clip())
    objs = g19.objects(rec.entities)
    assert rec.frames == 64 and rec.fps == 16.0 and len(objs) == 4 and len(rec.entities) == 8
    assert objs[1].color == (50, 205, 50)  # the generator's lime, not CSS lime
    assert rec.entities[1].attrs["part_of"] == "object_0"  # outline drawn over its fill
    e = objs[0]
    x0, x1 = 0.766946 * 1024, 0.095691 * 1024
    assert all(abs(e.track[f]["x"] - x0) < 0.01 for f in range(g19.MOVE_START + 1))
    assert all(abs(e.track[f]["x"] - x1) < 0.01 for f in range(g19.MOVE_END, 64))
    mid = e.track[31]["x"] + (e.track[32]["x"] - e.track[31]["x"]) / 2
    assert abs(mid - (x0 + x1) / 2) < 0.6  # half way at frame 31.5
    assert rec.answer["order"] == ["object_0", "object_1", "object_2", "object_3"]


def test_outlines_match_the_measured_extents() -> None:
    s = 200.0
    star = g19.outline("star", s)
    assert abs(min(y for _, y in star) + 100) < 1e-9  # apex up at R = size / 2
    assert abs(max(y for _, y in star) - 100 * math.cos(math.radians(36))) < 1e-6
    tri = g19.outline("triangle", s)
    assert abs(max(x for x, _ in tri) - min(x for x, _ in tri) - s) < 1e-9
    assert abs(max(y for _, y in tri) - min(y for _, y in tri) - s * math.sqrt(3) / 2) < 1e-9
    assert g19.outline("circle", s) is None
    # Record geometry is the coloured fill: the drawn outline less the 4 px black band.
    assert g19.geom("circle", s).params["r"] == s / 2 - g19.OUTLINE
    sq = g19.geom("square", s).params["points"]
    assert abs(max(x for x, _ in sq) - (s / 2 - g19.OUTLINE)) < 1e-6


def test_plan_never_sets_down_on_an_object_in_place() -> None:
    rec = adapters.build(clip())
    pl = g19.plan(rec)
    assert sorted(m[0] for m in pl["moves"]) == [e.id for e in g19.objects(rec.entities)]
    assert pl["parked"] == []


def test_cycle_is_resolved_by_parking() -> None:
    # Two equal-footprint swaps: each target lies on the other's start.
    p = {
        "objects": [
            {"id": 1, "shape": "square", "color": "red", "size": 0.2,
             "initial_position": [0.3, 0.5], "target_position": [0.7, 0.5]},
            {"id": 2, "shape": "square", "color": "blue", "size": 0.24,
             "initial_position": [0.7, 0.5], "target_position": [0.3, 0.5]},
        ],
        "arrange": "left-right",
        "sort": "big-small",
    }  # fmt: skip
    rec = adapters.build(clip(p))
    pl = g19.plan(rec)
    assert len(pl["parked"]) == 1 and len(pl["moves"]) == 3
    tl = g19.timeline(rec, pl)
    assert len(tl["cup"]) == rec.frames


def test_timeline_starts_and_ends_on_the_record_and_never_collides() -> None:
    rec = adapters.build(clip())
    tl = g19.timeline(rec)  # raises on reach, collision or a key-frame mismatch
    assert len(tl["cup"]) == 64
    assert tl["cup"][0] == (*g19.PARK_XY, g19.TRAVEL_Z) == tl["cup"][-1]
    assert min(tl["arch_frames"]) >= g19.MIN_ARCH
    for e in g19.objects(rec.entities):
        assert tl["objects"][e.id][0] == (*g19.world(e.track[0]["x"], e.track[0]["y"]), 0.0)


def test_first_frame_is_answer_blind() -> None:
    other = copy.deepcopy(PARAMS)
    for o, t in zip(other["objects"], ([0.9, 0.5], [0.7, 0.5], [0.45, 0.5], [0.15, 0.5])):
        o["target_position"] = t
    a, b = adapters.build(clip()), adapters.build(clip(other))
    assert [e.track[0] for e in a.entities] == [e.track[0] for e in b.entities]
    ta, tb = g19.timeline(a), g19.timeline(b)
    assert ta["cup"][0] == tb["cup"][0]
    assert all(ta["objects"][k][0] == tb["objects"][k][0] for k in ta["objects"])


def test_scara_ik_round_trip_and_rest_pose_behind_the_slab() -> None:
    for x, y in ((0.0, 5.4), (-5.4, -5.4), (5.4, -5.4), (3.0, 0.0)):
        q1, q2 = g19.scara_ik(x, y, g19.park_elbow())
        fx, fy = g19.scara_fk(q1, q2)
        assert abs(fx - x) < 1e-9 and abs(fy - y) < 1e-9
    q1, _ = g19.scara_ik(*g19.PARK_XY, g19.park_elbow())
    assert g19.BASE_XY[1] + g19.L1 * math.sin(q1) > 12  # elbow well behind the slab


def test_prompt_rules_map_the_four_templates() -> None:
    for axis in ("a vertical column from top to bottom", "a horizontal row from left to right"):
        for order in ("largest to smallest", "smallest to largest"):
            text = (
                "The scene shows objects of different sizes. "
                f"Arrange the objects in {axis}, {order}."
            )
            out = phrase_map(text, g19.PROMPT_RULES)
            assert "object" not in out and out.count("chocolates") == 2
