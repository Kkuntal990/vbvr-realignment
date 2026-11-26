"""G-166 record, ellipse raster, wrong-answer controls and design-helper tests."""

from __future__ import annotations

import copy
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g166
from think_gen.blender_train.blender.designs import g166 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = (
    "The image contains several straight lines, including horizontal and vertical lines.\n"
    "Circle every horizontal line.\nDo not circle any vertical line."
)
LINES = [
    {"x": 583, "y": 792, "length": 137, "thickness": 4, "is_horizontal": False},
    {"x": 601, "y": 244, "length": 123, "thickness": 4, "is_horizontal": True},
    {"x": 515, "y": 427, "length": 208, "thickness": 8, "is_horizontal": False},
    {"x": 78, "y": 556, "length": 338, "thickness": 12, "is_horizontal": True},
    {"x": 747, "y": 81, "length": 204, "thickness": 8, "is_horizontal": True},
]
ROOT = Path(__file__).resolve().parents[2]


def clip(lines: list[dict] = LINES) -> SourceClip:
    return SourceClip("G-166", "00000487", "G-166_x/t/x_00000487/ground_truth.mp4", V8,
                      {"lines": copy.deepcopy(lines)})  # fmt: skip


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 35 and rec.fps == 30.0 and rec.flags == []
    assert rec.answer == {"horizontal": [1, 3, 4], "n_lines": 5}
    ring = rec.entity("ring_3")
    assert ring.attrs["target"] == "line_3" and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g166.RING_VISIBLE == 6
    # t = 12: PAD_X = 24, PAD_Y = 36, stroke 6; linear growth from frame 5 to frame 29.
    assert ring.geom.params == {"rx": 169 + 24, "ry": 36, "width": 6}
    assert ring.track[17]["rx"] == pytest.approx(169 + 12) and ring.track[17]["ry"] == 18
    assert all(ring.track[f]["ry"] == 36 for f in range(29, 35))
    assert (ring.track[0]["x"], ring.track[0]["y"]) == (78 + 169, 556)
    # t = 4: the measured minimum pads (10, 13) and stroke 3.
    assert g166.pads(4) == (10.0, 13.0, 3.0) and g166.pads(9) == (18.0, 27.0, 4.0)


def test_vertical_lines_point_down_the_canvas() -> None:
    rec = adapters.build(clip())
    im = np.asarray(render(rec, 0))
    assert (im[427:636, 515] < 50).all()  # line_2 runs from y = 427 to 635 at x = 515
    assert (im[556, 78:417] < 50).all()  # line_3 runs from x = 78 to 416 at y = 556


def test_no_mark_before_the_ellipses_grow() -> None:
    rec = adapters.build(clip())
    for f in range(g166.RING_VISIBLE):
        im = np.asarray(render(rec, f)).astype(int)
        assert not ((im[..., 0] > 200) & (im[..., 1] < 60)).any()
    im = np.asarray(render(rec, 34)).astype(int)
    assert ((im[..., 0] > 200) & (im[..., 1] < 60)).sum() > 1000


def test_ellipse_raster_is_pil_outline() -> None:
    rec = adapters.build(clip())
    ref = Image.new("RGB", (1024, 1024), (255, 255, 255))
    d = ImageDraw.Draw(ref)
    for e in rec.entities:
        if e.kind == "line":
            s = e.track[0]
            x1 = s["x"] + (e.attrs["length"] if e.attrs["horizontal"] else 0)
            y1 = s["y"] + (0 if e.attrs["horizontal"] else e.attrs["length"])
            d.line((s["x"], s["y"], x1, y1), fill=(0, 0, 0), width=e.attrs["thickness"])
    for e in rec.entities:
        if e.kind == "answer_ellipse":
            s = e.track[20]
            d.ellipse((s["x"] - s["rx"], s["y"] - s["ry"], s["x"] + s["rx"], s["y"] + s["ry"]),
                      outline=(255, 0, 0), width=int(e.geom.params["width"]))  # fmt: skip
    assert np.array_equal(np.asarray(render(rec, 20)), np.asarray(ref))


def test_register_flags() -> None:
    cross = copy.deepcopy(LINES)
    cross[0] = {"x": 650, "y": 200, "length": 100, "thickness": 6, "is_horizontal": False}
    assert "lines_cross" in adapters.build(clip(cross)).flags
    off = copy.deepcopy(LINES)
    off[4]["x"] = 900
    assert "line_beyond_canvas" in adapters.build(clip(off)).flags


def _control_module():  # noqa: ANN202
    path = ROOT / "scripts" / "blender_train" / "g166_answer_control.py"
    spec = importlib.util.spec_from_file_location("g166_answer_control", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_wrong_answer_controls_change_the_picture() -> None:
    ctl = _control_module()
    rec = adapters.build(clip())
    good = np.asarray(render(rec, 34))
    for kind in ctl.KINDS:
        bad = ctl.wrong(rec, kind)
        bad.validate()
        assert not np.array_equal(np.asarray(render(bad, 34)), good), kind
    only_h = [ln for ln in LINES if ln["is_horizontal"]]
    assert ctl.wrong(adapters.build(clip(only_h)), "ring_added") is None


def test_design_copies_agree_with_adapter() -> None:
    assert (design.RING_START, design.RING_FULL, design.RING_VISIBLE) == (
        g166.RING_START, g166.RING_FULL, g166.RING_VISIBLE)  # fmt: skip
    assert all(design.ring_scale(f) == g166.ring_scale(f) for f in range(35))


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "line" not in text and "pencil" in text and "Circle every horizontal" in text


def test_pencil_sizes_keep_thickness_order_and_clear_the_ellipse() -> None:
    sizes = [design.pencil_d(t) for t in range(4, 13)]
    assert sizes == sorted(sizes) and 0.06 < sizes[0] and sizes[-1] < 0.1
    for t in range(4, 13):
        _, pad_y, w = g166.pads(t)
        corner = design.pencil_d(t) / 2 * 2 / math.sqrt(3)
        assert (pad_y - w) * design.S > corner  # the full band's inner edge clears the pencil


def test_crossing_pencils_stack_in_draw_order() -> None:
    lower = design.Pencil("line_0", 500, 300, 300, 8, False)
    upper = design.Pencil("line_1", 400, 400, 300, 8, True)
    pairs = design.stack([lower, upper])
    assert pairs == [("line_1", "line_0")]
    assert lower.slope == 0.0 and upper.slope != 0.0
    u, _ = upper.local(lower.p0[0], upper.p0[1])
    assert upper.axis_z(u) - upper.a >= lower.axis_z(0) + lower.a - 1e-9
    low_end = 0.0 if upper.slope > 0 else upper.length
    assert upper.axis_z(low_end) == pytest.approx(upper.a)  # one end rests on the board
    assert abs(u - low_end) >= upper.length / 2  # centre of mass between end and support
    with pytest.raises(ValueError):
        design.stack([design.Pencil("a", 100, 100, 200, 8, True),
                      design.Pencil("b", 150, 104, 200, 8, True)])  # fmt: skip


def test_laser_band_follows_pil_outline() -> None:
    band = design.ring_band(0.0, 0.0, 1.0, 0.02, 0.03, n=8)
    assert all(abs(i[1]) < 1e-12 for _, i in band)  # flatter than its stroke: filled
    band = design.ring_band(0.0, 0.0, 1.0, 0.5, 0.1, n=4)
    assert band[0] == ((1.0, 0.0), (0.9, 0.0))
    assert band[1][0][1] == pytest.approx(0.5) and band[1][1][1] == pytest.approx(0.4)


def test_pencil_surface_profile() -> None:
    p = design.Pencil("line_0", 512, 512, 300, 8, True)
    p.tip_at_start = True
    x, y = p.point(p.length / 2)
    assert p.top_z(x, y) == pytest.approx(2 * p.a)  # flat face up
    assert p.top_z(x, y + p.a * 1.2) is None  # beside it
    tx, ty = p.point(0.001)
    assert p.top_z(tx, ty) < 2 * p.a  # the sharpened point is lower
    assert design.surface_z([p], x, y) == pytest.approx(2 * p.a)
    assert design.surface_z([p], x, y + 1.0) == 0.0


def test_design_ring_clears_the_pencils_sight_shadow() -> None:
    # The full band's inner far edge must lie beyond the board strip the pencil hides from
    # the camera, for every thickness; thick lines need no offset.
    for t in range(4, 13):
        _, pad_y, w = g166.pads(t)
        d = design.pencil_d(t)
        shadow = d / math.sqrt(3) / 2 + d / math.tan(math.radians(design.CAM_ELEV))
        inner = pad_y * design.S + design.ring_offset(t, w) - design.band_width(w)
        assert inner >= shadow
    assert design.ring_offset(12, 6) == 0.0 and design.ring_offset(4, 3) > 0.0
    assert design.band_width(3) == design.MIN_BAND and design.band_width(6) == 6 * design.S
