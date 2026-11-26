"""G-141 record, G1 side-count supplement and design-constant tests."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g141
from think_gen.blender_train.blender.designs import g141 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

V8 = "Circle the shape with the most sides among several shapes placed side by side."
PARAMS = {
    "shapes": [
        {"type": "polygon", "color": [174, 227, 165], "center": [204.8, 512.0], "num_edges": 8,
         "size": 52.35},
        {"type": "polygon", "color": [173, 176, 152], "center": [409.6, 512.0], "num_edges": 7,
         "size": 55.52},
        {"type": "polygon", "color": [191, 196, 217], "center": [614.4, 512.0], "num_edges": 4,
         "size": 78.81},
        {"type": "polygon", "color": [153, 230, 195], "center": [819.2, 512.0], "num_edges": 9,
         "size": 41.2},
    ],
    "target_index": 3,
}  # fmt: skip


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("G-141", "00000851", "G-141_x/t/x_00000851/ground_truth.mp4", V8, params)


def frames_of(rec) -> list[np.ndarray]:  # noqa: ANN001
    return [np.asarray(render(rec, f)) for f in range(rec.frames)]


def test_record_timing_and_answer() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 36 and rec.fps == 16.0 and rec.flags == []
    ring = rec.entity("ring")
    assert ring.attrs["target"] == "shape_3" and ring.answer_dependent
    assert [s["visible"] for s in ring.track].index(True) == g141.RING_START == 8
    assert ring.geom.params["r"] == pytest.approx(1.3 * 41.2)
    assert ring.track[8]["scale"] == pytest.approx(1 / 12, abs=1e-3)
    assert ring.track[13]["scale"] == pytest.approx(6 / 12, abs=1e-3)
    assert all(ring.track[f]["scale"] == 1.0 for f in range(19, 36))
    assert rec.answer == {"target_index": 3, "num_edges": [8, 7, 4, 9]}


def test_polygon_vertex_up_and_circumradius() -> None:
    pts = g141.polygon(4, 50.0)
    assert pts[0] == [pytest.approx(0.0, abs=1e-3), -50.0]  # vertex straight up (y down)
    assert all(math.hypot(x, y) == pytest.approx(50.0, abs=1e-3) for x, y in pts)
    assert len(g141.polygon(9, 41.0)) == 9


def test_answer_blind_first_frame() -> None:
    a = adapters.build(clip())
    b = adapters.build(clip(dict(PARAMS, target_index=0)))
    assert "target_not_most_sides" in b.flags
    assert np.array_equal(np.asarray(render(a, 0)), np.asarray(render(b, 0)))
    assert np.array_equal(np.asarray(render(a, 7)), np.asarray(render(b, 7)))
    assert not np.array_equal(np.asarray(render(a, 35)), np.asarray(render(b, 35)))


def test_side_count_check_reads_every_polygon() -> None:
    rec = adapters.build(clip())
    frames = frames_of(rec)
    assert g141.g1_check(rec, frames) == []
    for n in (3, 5, 6, 7, 8, 9):
        got = g141.read_sides(
            np.asarray(render(adapters.build(clip(_with_sides(0, n))), 0)), (204.8, 512.0), 52.35
        )
        assert got["read"] == n


@pytest.mark.parametrize("delta", [-1, 1])
def test_side_count_check_rejects_a_wrong_record(delta: int) -> None:
    rec = adapters.build(clip())
    frames = frames_of(rec)
    bad = copy.deepcopy(rec)
    e = bad.entity("shape_1")
    e.geom.params["points"] = g141.polygon(7 + delta, 55.52)
    assert g141.g1_check(bad, frames) == [f"shape_1: sides read 7, record {7 + delta}"]


def _with_sides(i: int, n: int) -> dict:
    p = copy.deepcopy(PARAMS)
    p["shapes"][i]["num_edges"] = n
    return p


def test_design_copies_agree_with_adapter() -> None:
    assert (design.RING_START, design.RING_FULL) == (g141.RING_START, g141.RING_FULL)
    assert all(design.ring_scale(f) == g141.ring_scale(f) for f in range(36))
    # The ring light clears the largest gasket (circumradius 81.92 px) and neighbours do not touch.
    assert design.RING_IN > 81.92 * design.S
    assert 2 * design.RING_OUT < 204.8 * design.S


def test_gasket_outline_matches_record_polygon() -> None:
    # Vertex up in the source = +y in the world; the boundary model returns the circumradius
    # at the vertices and the apothem between them.
    for n in range(3, 10):
        r = 0.5
        assert design.boundary_r(n, r, math.pi / 2) == pytest.approx(r)
        assert design.boundary_r(n, r, math.pi / 2 + math.pi / n) == pytest.approx(
            r * math.cos(math.pi / n)
        )
        verts = [math.pi / 2 + 2 * math.pi * k / n for k in range(n)]
        angles = design.gasket_angles(n)

        def gap(a: float, v: float) -> float:
            d = (a - v) % (2 * math.pi)
            return min(d, 2 * math.pi - d)

        assert all(any(gap(a, v) < 1e-5 for a in angles) for v in verts)


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert "shape" not in text and "gasket" in text


def test_inventory_check_sees_a_dropped_pale_polygon() -> None:
    # A polygon this pale lies within G1's 60 RGB background tolerance (the drop control
    # passed on one staged clip); the supplement's inventory must still see it missing.
    p = copy.deepcopy(PARAMS)
    p["shapes"][0]["color"] = [224, 228, 222]
    rec = adapters.build(clip(p))
    frames = frames_of(rec)
    bad = copy.deepcopy(rec)
    bad.entities = [e for e in bad.entities if e.id != "shape_0"]
    reasons = g141.g1_check(bad, frames)
    assert any("missing from the record" in r for r in reasons)
