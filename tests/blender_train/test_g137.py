"""G-137 adapter (intersection solver, translucent drawing, outline fade) and design helpers."""

from __future__ import annotations

import math

import numpy as np
import pytest

from think_gen.blender_train import adapters, raster
from think_gen.blender_train.adapters import g137
from think_gen.blender_train.blender.designs import g137 as design
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip

PROMPT = (
    "The scene shows two translucent shapes that partially overlap. First locate the region "
    "covered by both shapes (their intersection), then outline the exact boundary of that "
    "overlapping region with a red line. Show the complete outlining process step by step."
)
# Staged clip G-137/00000362 (two diamonds).
P362 = {
    "shape_a": {"type": "diamond", "color": [110, 168, 57],
                "vertices": [[209.0, 294.0], [326.0, 411.0], [209.0, 528.0], [92.0, 411.0]],
                "center": [209.0, 411.0], "size": [234.0, 234.0]},
    "shape_b": {"type": "diamond", "color": [161, 88, 148],
                "vertices": [[267.0, 117.0], [418.0, 268.0], [267.0, 419.0], [116.0, 268.0]],
                "center": [267.0, 268.0], "size": [302.0, 302.0]},
}  # fmt: skip


def clip(params: dict, cid: str = "00000362") -> SourceClip:
    return SourceClip("G-137", cid, f"G-137_x/t/x_{cid}/ground_truth.mp4", PROMPT, params)


def test_record_structure_and_timing() -> None:
    rec = adapters.build(clip(P362))
    assert rec.frames == 30 and rec.fps == 16.0
    assert [e.id for e in rec.entities] == ["shape_a", "shape_b", "overlap", "outline"]
    line = rec.entity("outline")
    assert line.answer_dependent
    assert all(s.get("visible") is False for s in line.track[: g137.REVEAL])
    alphas = [s["alpha"] for s in line.track]
    assert alphas[g137.REVEAL] == pytest.approx(1 / 17, abs=1e-3)
    assert alphas[g137.FULL] == 1.0 and alphas[-1] == 1.0 and alphas == sorted(alphas)


def test_intersection_of_two_diamonds() -> None:
    rec = adapters.build(clip(P362))
    inter = rec.answer["intersection"]
    # Measured on the staged frame: intersection area 6,130 px (raster of this polygon).
    assert rec.answer["area"] == pytest.approx(6130, rel=0.02)
    # Every intersection vertex lies inside (or on) both diamonds.
    for x, y in inter:
        for s in (P362["shape_a"], P362["shape_b"]):
            cx, cy = s["center"]
            assert abs(x - cx) + abs(y - cy) <= s["size"][0] / 2 + 1e-6


def test_circle_radius_ellipse_semi_axes_rectangle_full_size() -> None:
    circ = g137.outline({"type": "circle", "center": [500, 500], "size": 100.0})
    assert max(math.dist(p, (500, 500)) for p in circ) == pytest.approx(100.0)
    ell = np.array(g137.outline({"type": "ellipse", "center": [0, 0], "size": [220.0, 149.0]}))
    assert np.ptp(ell[:, 0]) == pytest.approx(440.0) and np.ptp(ell[:, 1]) == pytest.approx(298.0)
    rect = np.array(g137.outline({"type": "rectangle", "center": [0, 0], "size": [240.0, 306.0]}))
    assert np.ptp(rect[:, 0]) == 240.0 and np.ptp(rect[:, 1]) == 306.0


def test_overlap_drawn_b_over_a_and_anchors_inside_own_region() -> None:
    rec = adapters.build(clip(P362))
    a, b, ov = rec.entity("shape_a"), rec.entity("shape_b"), rec.entity("overlap")
    da = g137.displayed(tuple(a.color), g137.NOMINAL_ALPHA)
    assert tuple(ov.color) == g137.displayed(tuple(b.color), g137.NOMINAL_ALPHA, da)
    masks = raster.visible_masks(rec, 0)
    for e in (a, b, ov):
        x, y = (int(round(v)) for v in e.attrs["anchor"])
        assert masks[e.id][y, x], e.id


def test_calibrate_reads_alpha_from_a_synthetic_frame() -> None:
    rec = adapters.build(clip(P362))
    truth = adapters.build(clip(P362))
    for e, al in ((truth.entity("shape_a"), 0.40), (truth.entity("shape_b"), 0.66)):
        for s in e.track:
            s["color"] = list(g137.displayed(tuple(e.color), al))
    truth.entity("overlap").color = g137.displayed(
        tuple(truth.entity("shape_b").color), 0.66,
        g137.displayed(tuple(truth.entity("shape_a").color), 0.40),
    )  # fmt: skip
    frame = np.asarray(raster.render(truth, 0))
    cal = g137.calibrate(rec, frame)
    assert cal.scene["alphas"]["shape_a"] == pytest.approx(0.40, abs=0.01)
    assert cal.scene["alphas"]["shape_b"] == pytest.approx(0.66, abs=0.01)
    # A control that dropped a shape is left as it is (no crash).
    assert g137.calibrate(perturb(rec, "drop"), frame) is not None


def test_prompt_rules_match_the_v8_prompt_once_each() -> None:
    text = PROMPT
    for old, new in design.PROMPT_RULES:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert "red line of the registration laser" in text and "translucent inks" in text


def test_design_placement_centres_and_scales_the_union() -> None:
    rec = adapters.build(clip(P362))
    cx, cy, s = design.placement(rec)
    pts = [design.world_xy(x, y, (cx, cy, s)) for e in ("shape_a", "shape_b")
           for x, y in design.canvas_points(rec.entity(e))]  # fmt: skip
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert max(max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx(design.UNION_WORLD)
    assert (min(xs) + max(xs)) / 2 == pytest.approx(0.0) and (
        min(ys) + max(ys)
    ) / 2 == pytest.approx(0.0)
    assert max(map(abs, xs + ys)) <= design.SHEET / 2  # the print fits on the proof


def test_overprint_is_darker_than_either_ink() -> None:
    ta, tb = design.ink((110, 168, 57)), design.ink((161, 88, 148))
    to = design.overprint(ta, tb)
    assert all(o <= min(x, y) for o, x, y in zip(to, ta, tb))
