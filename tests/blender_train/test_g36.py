"""G-36 record, occlusion table and design-geometry tests."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g36
from think_gen.blender_train.blender.designs import g36 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "The scene shows {n} stationary objects arranged horizontally on the right side of the "
    "frame, with a dark rectangular mask initially positioned on the left side. The mask is "
    "released and slides horizontally to the right until it leaves the frame, passing in front "
    "of the objects. Determine the resulting scene throughout this motion."
)
# 00000012 (staged): triangle 129 @ 558, pentagram 129 @ 706, square 147 @ 854.
C12 = [("triangle", 129, 558, [142, 56, 105]), ("pentagram", 129, 706, [229, 51, 214]),
       ("square", 147, 854, [69, 111, 146])]  # fmt: skip
# 00001444 (staged): pentagram 125 and square 177 overlap by 7 px (bboxes), then a square.
C1444 = [("pentagram", 125, 518, [118, 198, 75]), ("square", 177, 662, [136, 63, 92]),
         ("square", 179, 858, [165, 113, 72])]  # fmt: skip


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """``common.phrase_map`` without bpy: every rule must match."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def clip(objs: list[tuple]) -> SourceClip:
    p = {
        "objects": [
            {"shape": s, "size": z, "id": i + 1, "position": [x, 512], "color": c}
            for i, (s, z, x, c) in enumerate(objs)
        ]
    }
    return SourceClip("G-36", "00000012", "G-36_x/t/x_00000012/ground_truth.mp4",
                      V8.format(n=len(objs)), p)  # fmt: skip


def test_mask_timing_matches_measured() -> None:
    rec = adapters.build(clip(C12))
    mask = rec.entity("mask")
    assert rec.frames == 35 and rec.entities[-1] is mask
    measured = {0: 50, 5: 50, 6: 88, 7: 127, 15: 439, 29: 985}  # floor(left), staged clips
    for f, left in measured.items():
        assert math.floor(mask.track[f]["x"] - g36.MASK_W / 2) == left
    assert [s["visible"] for s in mask.track].index(False) == g36.GONE == 30
    assert rec.scene["mask_rows"] == [388, 636]  # staged 00000012: rows 388..636 (max 147)


def test_shapes_and_events() -> None:
    assert g36.shape_cols("triangle", 100) == (-42.0, 42.0)
    lo, hi = g36.shape_cols("pentagram", 100)
    assert math.isclose(hi, 50 * math.cos(math.radians(18)), rel_tol=1e-9) and math.isclose(lo, -hi)
    rec = adapters.build(clip(C12))
    assert rec.scene["first_contact"] == 10
    assert [e["frame"] for e in rec.events] == [5, 14, 16, 22, 31]
    table = g36.occlusion_table(rec)
    for e in rec.events:
        if e["type"].endswith("_hidden"):
            assert table[e["type"][:-7]][e["frame"]] == "hidden"
            assert g36.keyable(rec, e["frame"])


def test_overlap_flag() -> None:
    assert "source_objects_overlap" in adapters.build(clip(C1444)).flags
    assert "source_objects_overlap" not in adapters.build(clip(C12)).flags


@pytest.mark.parametrize("objs", [C12, C1444])
def test_candles_reproduce_record_states(objs: list[tuple]) -> None:
    rec = adapters.build(clip(objs))
    lay = design.layout(rec)
    assert design.check_states(rec, lay) == []
    top, bottom = design.flag_rows()
    for eid, p in lay.items():
        verts, _, _ = design.candle_mesh(p["kind"])
        us = [design.project(q)[0] for q in design.placed(verts, p["scale"], p["x"], p["y"])]
        assert abs(min(us) - p["cols"][0]) < 0.3 and abs(max(us) - p["cols"][1]) < 0.3
        assert top < p["rows"][0] and p["rows"][1] < bottom
    cols = sorted(p["cols"] for p in lay.values())
    assert all(a[1] < b[0] for a, b in zip(cols, cols[1:]))  # silhouettes never overlap


def test_flag_ease_joins_record() -> None:
    rec = adapters.build(clip(C1444))
    h, t = design.ease(rec)
    assert h + t <= rec.scene["first_contact"] and t == 2 * (g36.HOLD - h)
    for f in range(h + t, rec.frames):
        assert math.isclose(design.flag_left(rec, f), g36.mask_left(f))
    lefts = [design.flag_left(rec, f) for f in range(rec.frames)]
    assert all(b >= a for a, b in zip(lefts, lefts[1:]))


def test_projection_columns_depend_on_x_and_depth_only() -> None:
    for z in (0.0, 0.1, 0.3):
        u, _ = design.project((design.x_at(700.0, 0.0), 0.0, z))
        assert math.isclose(u, 700.0)
    _, v = design.project((0.0, 0.0, design.Z_MID))
    assert math.isclose(v, 512.0)


def test_candle_key_is_out_of_frame() -> None:
    """Every edge point of the key softbox is behind the camera or above the frame."""
    e = math.radians(design.KEY_ELEV_DEG)
    cx, cy, cz = design.key_location()
    ax, ay, az = design.KEY_AIM
    assert math.isclose(math.dist((cx, cy, cz), (ax, ay, az)), design.KEY_DIST)
    up = (0.0, math.sin(e), math.cos(e))  # local +Y of to_track_quat("-Z", "Y")
    h = design.KEY_SIZE / 2
    for i in range(-4, 5):
        for j in range(-4, 5):
            q = (cx + h * i / 4, cy + h * j / 4 * up[1], cz + h * j / 4 * up[2])
            assert q[1] <= design.CAM_Y or design.project(q)[1] < 0


def test_identity_cone_holds_the_front_faces_only() -> None:
    d = design.identity_direction()
    cos_min = math.cos(math.radians(design.IDENTITY_CONE_DEG))
    tilt = math.atan(0.5)  # square pyramid, base 1, height 1: faces 26.6 deg off vertical
    fronts = [(0.0, -1.0, 0.0), (0.0, -math.cos(tilt), math.sin(tilt))]
    others = [(0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0),
              (math.cos(tilt), 0.0, math.sin(tilt)), (0.0, 1.0, 0.0)]  # fmt: skip
    assert all(sum(a * b for a, b in zip(n, d)) >= cos_min + 0.03 for n in fronts)
    assert all(sum(a * b for a, b in zip(n, d)) < cos_min for n in others)


def test_prompt_rules_match() -> None:
    for n in (3, 4):
        text = phrase_map(V8.format(n=n), design.PROMPT_RULES)
        assert "candles" in text and "mask" not in text and "objects" not in text
