"""G-11 record, visibility and design-geometry tests."""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g11
from think_gen.blender_train.blender.designs import g11 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "There is an object in the center. Move the object {d} off-screen, then return along the "
    "same path to the center."
)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """``common.phrase_map`` without bpy: every rule must match."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def clip(direction: str, shape: str, size: int, color=(200, 168, 197)) -> SourceClip:
    p = {"direction": direction, "shape": shape, "size": size, "color": list(color)}
    return SourceClip("G-11", "00000002", "G-11_x/t/x_00000002/ground_truth.mp4",
                      V8.format(d=direction), p)  # fmt: skip


def test_timing_matches_measured_clip() -> None:
    # 00000002: right, square 160; bbox measured on the staged video.
    rec = adapters.build(clip("right", "square", 160))
    t = rec.entity("object").track
    assert rec.frames == 80 and rec.fps == 16.0
    assert abs(t[19]["x"] - 926) <= 1.0  # bbox 846..1006
    assert abs(t[27]["x"] - 1100) <= 1.5  # left edge 1020
    for f in range(31, 63):
        assert t[f] == t[62 - f] or abs(t[f]["x"] - t[62 - f]["x"]) < 1e-6
    assert all(s["x"] == 512 and s["y"] == 512 for s in t[62:])
    off = [f for f, s in enumerate(t) if s["visible"] is False]
    assert off == list(range(28, 35))
    small = adapters.build(clip("down", "square", 84)).entity("object").track
    assert [f for f, s in enumerate(small) if s["visible"] is False] == list(range(29, 34))


def test_events_avoid_slivers() -> None:
    for d in g11.DIRS:
        for size in (81, 184):
            rec = adapters.build(clip(d, "rectangle", size))
            vis = g11.visibility(rec)
            frames = {e["type"]: e["frame"] for e in rec.events}
            assert vis[frames["off_screen"]] == "off"
            for k in ("outbound", "inbound", "back_at_centre"):
                assert vis[frames[k]] == "in"


def test_shape_conventions() -> None:
    hept = np.array(g11.shape_points("heptagon", 160))
    assert np.isclose(hept[:, 0].max(), 80) and hept[:, 0].min() > -73  # vertex points right
    pent = np.array(g11.shape_points("pentagon", 106))
    assert np.isclose(pent[:, 1].min(), -53)  # vertex up
    tri = np.array(g11.shape_points("triangle", 175))
    assert np.isclose(tri[:, 1].min(), -tri[:, 1].max())  # bounding box centred
    assert g11.extent("rectangle", 100) == (-75.0, 75.0, -50.0, 50.0)


def test_low_contrast_flag() -> None:
    rec = adapters.build(clip("down", "circle", 124, (220, 205, 211)))
    assert "low_contrast_source" in rec.flags
    assert not adapters.build(clip("down", "circle", 124)).flags


def test_camera_round_trip_and_lid_mapping() -> None:
    cam = design.camera_spec()
    for u, v in ((0, 0), (512, 512), (1000, 30), (300, 900)):
        p = design.unproject(u, v, 0.07, cam)
        assert math.isclose(p[2], 0.07)
        pu, pv = design.project(p, cam)
        assert abs(pu - u) < 1e-6 and abs(pv - v) < 1e-6
    s, h = design.box_dims(184, cam)
    assert 0.0010 < s < 0.0012 and math.isclose(h, design.BOX_H * 184 * s, rel_tol=1e-3)


def test_eased_track_joins_record() -> None:
    rec = adapters.build(clip("left", "star", 120))
    rt = rec.entity("object").track
    nat = design.eased_track(rec)
    assert nat[0] == (512.0, 512.0)
    for f in list(range(design.EASE, g11.BACK - design.EASE + 1)) + list(range(g11.BACK, 80)):
        assert nat[f] == (rt[f]["x"], rt[f]["y"])
    # monotone out and back inside the eased windows
    xs = [p[0] for p in nat]
    assert all(a >= b for a, b in zip(xs[: design.EASE + 1], xs[1 : design.EASE + 2]))


def test_box_visibility_follows_record() -> None:
    cam = design.camera_spec()
    for d in g11.DIRS:
        for shape, size in (("rectangle", 184), ("diamond", 81), ("star", 140), ("circle", 184)):
            rec = adapters.build(clip(d, shape, size))
            s, h = design.box_dims(size, cam)
            outline = design.world_outline(shape, size, s)
            assert design.check_visibility(rec, outline, h, cam) == []


def test_world_outline_and_ribbon_reach() -> None:
    ol = design.world_outline("star", 150, 0.001)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ol, ol[1:] + ol[:1]))
    assert area > 0
    reach = design.ray_extent(ol, 0.0, 1.0, 0.0)
    assert math.isclose(reach, 0.075, rel_tol=1e-6)  # the top point of the star


def test_prompt_rules_match_every_direction() -> None:
    for d in g11.DIRS:
        text = phrase_map(V8.format(d=d), design.PROMPT_RULES)
        assert "gift box" in text and "object" not in text
