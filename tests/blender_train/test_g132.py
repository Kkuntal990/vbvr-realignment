"""G-132 adapter (zoomed puzzle, candidate scale, growing ring) and design helpers."""

from __future__ import annotations

import math

import numpy as np
import pytest

from think_gen.blender_train import adapters, raster
from think_gen.blender_train.adapters import g132
from think_gen.blender_train.blender.designs import g132 as design
from think_gen.blender_train.params import SourceClip

PROMPT = (
    "The scene has two separated areas: a top PUZZLE area and a bottom CHOICES area. In the "
    "PUZZLE area, the center shape has a missing cut-out. In the CHOICES area, there are 4 "
    "candidate pieces. Select the one correct option that fits the missing cut-out exactly. "
    "Circle the correct option with a red circle and show the complete solution step by step."
)
# Staged clip G-132/00000000.
P0 = {
    "base_shape": {"type": "hexagon", "size": 208, "color": [0, 170, 0]},
    "cutout": {"type": "square", "size": 89},
    "candidates": [
        {"type": "square", "size": 89, "color": [0, 180, 180]},
        {"type": "square", "size": 64, "color": [0, 170, 0]},
        {"type": "square", "size": 40, "color": [255, 105, 180]},
        {"type": "square", "size": 90, "color": [0, 0, 255]},
    ],
    "correct_index": 0,
}


def clip(params: dict, cid: str = "00000000") -> SourceClip:
    return SourceClip("G-132", cid, f"G-132_x/t/x_{cid}/ground_truth.mp4", PROMPT, params)


def bbox(rec, eid: str, frame: int = 0) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(raster.entity_mask(rec, rec.entity(eid), frame))
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def test_layout_matches_measured_first_frame() -> None:
    rec = adapters.build(clip(P0))
    assert rec.frames == 36 and rec.fps == 16.0
    # Measured on the staged first frame (colour threshold, outline excluded, +-3 px).
    x0, y0, x1, y1 = bbox(rec, "base")
    assert abs((x1 - x0) - 360) <= 4 and abs((y1 - y0) - 414) <= 4
    # The hole (148 px including its dark outline) is its white interior plus the outline.
    x0, y0, x1, y1 = bbox(rec, "gap")
    assert abs((x1 - x0) - (148 - 2 * g132.EDGE_W)) <= 4 and abs((x0 + x1) / 2 - 511.5) <= 2
    x0, y0, x1, y1 = bbox(rec, "gap_edge")
    assert abs((x1 - x0) - 148) <= 4
    for eid, w in (("cand_0", 116), ("cand_1", 64), ("cand_2", 16), ("cand_3", 120)):
        x0, y0, x1, y1 = bbox(rec, eid)
        assert abs((x1 - x0) - w) <= 4, eid


def test_answer_is_the_unique_exact_piece_and_ring_grows_there() -> None:
    rec = adapters.build(clip(P0))
    mark = rec.entity("mark")
    assert mark.answer_dependent and mark.attrs["target"] == "cand_0"
    assert all(s.get("visible") is False for s in mark.track[: g132.MARK_ON])
    radii = [s["scale"] for s in mark.track[g132.MARK_ON :]]
    assert radii == sorted(radii) and radii[-1] == 1.0
    assert mark.track[g132.MARK_FULL]["scale"] == 1.0
    # Measured: finished outer radius 92.1 px around the 89-square.
    assert abs(mark.geom.params["r"] - 92.1) <= 2.0
    # A record whose answer is not the unique exact-size piece is refused.
    with pytest.raises(ValueError):
        adapters.build(clip({**P0, "correct_index": 1}))


def test_near_size_decoy_flag() -> None:
    assert "near_size_decoy" in adapters.build(clip(P0)).flags  # 89 vs 90
    far = {**P0, "candidates": [dict(c) for c in P0["candidates"]]}
    far["candidates"][3]["size"] = 76
    assert "near_size_decoy" not in adapters.build(clip(far)).flags


def test_puzzle_is_a_zoom_of_the_candidate_scale() -> None:
    rec = adapters.build(clip(P0))
    gap = rec.entity("gap")
    zoom = P0["base_shape"]["size"] / g132.B0
    inset = g132.EDGE_W / math.cos(math.pi / 4)  # square
    assert g132.hole_radius("square", 89, zoom) - inset == pytest.approx(
        max(math.hypot(*p) for p in gap.geom.params["points"]), rel=1e-3
    )
    assert rec.entity("gap_edge").attrs["g1_explain_only"]
    assert gap.attrs["r_canonical"] == rec.entity("cand_0").attrs["r_canonical"]
    # Measured holes of size 40 hexagons read circumradius 13.5 px at zooms 0.87-1.28.
    for z in (0.87, 1.09, 1.28):
        assert abs(g132.hole_radius("hexagon", 40, z) - 13.5) <= 2.0


def test_prompt_rules_match_the_v8_prompt_once_each() -> None:
    text = PROMPT
    for old, new in design.PROMPT_RULES:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert "stained-glass" in text and "red ring lamp" in text


def test_design_scale_fits_pieces_in_windows_and_gap_in_panel() -> None:
    rmax = design.K_SIZE * 90
    assert rmax < design.PORT_R < design.RING_R - design.RING_TUBE
    assert design.PITCH > 2 * (design.RING_R + design.RING_TUBE)
    for base in ("circle", "hexagon", "pentagon"):
        for cut in ("circle", "triangle", "square", "pentagon", "hexagon"):
            gap = design.offset_r(cut, rmax, 2 * design.CAME_R)
            inner = min(design.boundary_dist(base, design.PANEL_R, math.tau * k / 360)
                        for k in range(360))  # fmt: skip
            assert gap < inner, (base, cut)


def test_design_outline_orientation_matches_the_source() -> None:
    tri = design.outline("triangle", 1.0)
    assert max(tri, key=lambda p: p[0]) == pytest.approx((1.0, 0.0))  # points right
    hexa = design.outline("hexagon", 1.0)
    assert max(hexa, key=lambda p: p[1]) == pytest.approx((0.0, 1.0))  # vertex up (world +y)
    sq = np.array(design.outline("square", 1.0))
    assert np.ptp(sq[:, 0]) == pytest.approx(math.sqrt(2))  # axis-aligned
