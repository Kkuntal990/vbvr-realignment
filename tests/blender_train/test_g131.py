"""G-131 / G-134 adapters (shared layout) and the size-floor rule of their designs."""

from __future__ import annotations

import math

import numpy as np
import pytest

from think_gen.blender_train import adapters, raster
from think_gen.blender_train.adapters import g131
from think_gen.blender_train.params import SourceClip

PROMPT = (
    "The scene has two separated areas: a top SEQUENCE area and a bottom CHOICES area. In "
    "the SEQUENCE area, the shapes form a sequence. Select the one correct option (out of 4) "
    "in the CHOICES area that continues the same pattern. Circle the correct option with a "
    "red circle and show the full process step by step."
)


def clip(family: str, params: dict) -> SourceClip:
    return SourceClip(
        family, "00000005", f"{family}_x/t/x_00000005/ground_truth.mp4", PROMPT, params
    )


def item(shape: str, size: int, color: tuple = (0, 0, 0)) -> dict:
    return {"shape": shape, "color": list(color), "size": size}


# Staged clip G-131/00000005.
G131 = {
    "sequence": [item("square", 55), item("square", 81), item("square", 107)],
    "candidates": [
        item("square", 133, (0, 128, 255)),
        item("square", 133),
        item("square", 185),
        item("triangle", 133),
    ],
    "correct_index": 1,
}
# Staged clip G-134/00000002.
TEAL, PINK = (0, 128, 128), (211, 54, 130)
G134 = {
    "sequence": [item("circle", 130, TEAL), item("circle", 50, TEAL), item("circle", 130, TEAL)],
    "candidates": [
        item("circle", 50, TEAL),
        item("pentagon", 50, TEAL),
        item("circle", 130, TEAL),
        item("circle", 50, PINK),
    ],
    "correct_index": 0,
}


def bbox(rec, eid: str, frame: int = 0) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(raster.entity_mask(rec, rec.entity(eid), frame))
    return xs.min(), ys.min(), xs.max(), ys.max()


def test_g131_layout_and_fit_scale_match_measured_frame() -> None:
    rec = adapters.build(clip("G-131", G131))
    assert rec.frames == 60 and rec.fps == 16.0
    # Measured on the staged first frame: seq_0 is 33 px wide at x 225..257, can_2 109 px.
    x0, y0, x1, y1 = bbox(rec, "seq_0")
    assert abs((x1 - x0 + 1) - 33) <= 1 and abs(x0 - 225) <= 1 and abs(y0 - 321) <= 1
    x0, y0, x1, y1 = bbox(rec, "can_2")
    assert abs((x1 - x0 + 1) - 109) <= 1 and abs(x0 - 572) <= 1 and abs(y0 - 810) <= 1


def test_g131_regular_polygons_and_star() -> None:
    pent = g131.OUTLINES["G-131"]["pentagon"]
    assert min(y for _, y in pent) == pytest.approx(-0.55)
    assert max(y for _, y in pent) == pytest.approx(0.55 * math.cos(math.radians(36)))
    star = g131.OUTLINES["G-131"]["star"]
    assert len(star) == 10 and min(math.hypot(*p) for p in star) == pytest.approx(0.275)


def poly_area(pts: list) -> float:
    return 0.5 * abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])))


@pytest.mark.parametrize(
    ("family", "shape", "measured"),
    [
        ("G-131", "pentagon", 0.718),
        ("G-131", "hexagon", 0.780),
        ("G-131", "star", 0.452),
        ("G-134", "pentagon", 0.655),
        ("G-134", "hexagon", 0.745),
    ],
)
def test_outline_areas_match_source(family: str, shape: str, measured: float) -> None:
    # Median mask area / eff^2 over the staged clips (shapes drawn larger than 60 px).
    assert poly_area(g131.OUTLINES[family][shape]) == pytest.approx(measured, abs=0.012)


def test_mark_hidden_before_onset_and_grows_on_answer() -> None:
    rec = adapters.build(clip("G-134", G134))
    mark = rec.entity("mark")
    assert mark.answer_dependent and mark.attrs["target"] == "can_0"
    assert all(s.get("visible") is False for s in mark.track[: g131.MARK_ON])
    assert mark.track[g131.MARK_ON].get("visible", True)
    assert (mark.track[-1]["x"], mark.track[-1]["y"]) == (166.0, 854.0)
    radii = [g131.mark_radius(f, "G-134", 0.0) for f in range(g131.MARK_ON, rec.frames)]
    assert radii == sorted(radii) and radii[-1] == mark.geom.params["r"] == 71.8
    # Measured per frame on G-134/00000002 (99th-percentile radius of the red pixels,
    # about 0.5 px inside the true edge): frames 5, 17 and 29.
    for f, measured in ((5, 6.7), (17, 38.3), (29, 71.3)):
        assert abs(g131.mark_radius(f, "G-134", 0.0) - measured) <= 1.2
    # A different answer moves only the mark: every other entity is identical.
    other = adapters.build(clip("G-134", {**G134, "correct_index": 2}))
    for e in rec.entities:
        if e.id != "mark":
            assert e.track == other.entity(e.id).track


def test_g131_mark_radius_scales_with_answer() -> None:
    rec = adapters.build(clip("G-131", G131))
    # G-131/00000005: answer eff 78.4 px, finished ring 99th-percentile radius 60.4 px.
    assert abs(rec.entity("mark").geom.params["r"] - 60.4) <= 1.0


def test_g134_squashed_hexagon_fills_unit_box() -> None:
    hexagon = g131.OUTLINES["G-134"]["hexagon"]
    xs, ys = [p[0] for p in hexagon], [p[1] for p in hexagon]
    assert (min(xs), max(xs), min(ys), max(ys)) == (-0.5, 0.5, -0.5, 0.5)


def test_near_colour_decoy_flag() -> None:
    p = {**G131, "candidates": [dict(c) for c in G131["candidates"]]}
    p["candidates"][0]["color"] = [20, 10, 25]  # 33 RGB from black
    assert "near_colour_decoy" in adapters.build(clip("G-131", p)).flags
    assert "near_colour_decoy" not in adapters.build(clip("G-131", G131)).flags


def test_size_offset_keeps_equal_steps_and_order() -> None:
    rec = adapters.build(clip("G-131", G131))
    add = g131.size_offset(rec, 60.0)
    effs = [rec.entity(f"seq_{i}").attrs["eff"] + add for i in range(3)]
    assert min(e.attrs["eff"] for e in rec.entities if "eff" in e.attrs) + add >= 60.0
    assert effs[1] - effs[0] == pytest.approx(effs[2] - effs[1])
    answer = rec.entity("can_1").attrs["eff"] + add
    assert answer - effs[2] == pytest.approx(effs[1] - effs[0])


def test_recolor_control_is_far_for_mid_grey() -> None:
    from think_gen.blender_train.gate_g1 import perturb

    grey = (128, 128, 128)
    p = {**G134, "sequence": [dict(s, color=list(grey)) for s in G134["sequence"]]}
    rec = adapters.build(clip("G-134", p))
    bad = perturb(rec, "recolor")
    assert math.dist(bad.entities[0].color, grey) > 200
    # Without the opt-in the control keeps its old behaviour (and is vacuous here).
    rec.scene.pop("g1_recolor_corner")
    assert math.dist(perturb(rec, "recolor").entities[0].color, grey) < 5
