"""G-4 identify objects: record, dissolve timing, source register, design layout and prompt."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g4
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_mask, render

ROOT = Path(__file__).parents[2]
SOURCE = ROOT / "outputs/blender-train-1m/source/G-4"
BLENDER_STUBS = ("bpy", "bmesh", "mathutils", "render_designs", "stage")
V8 = (
    "Keep all objects unchanged in their shape, color, size, and position. Identify all orange "
    "hexagons and mark them by adding a thick blue outline around each one."
)
# Clip 00000000 plus an orange hexagon: shape + colour focus, one seed object.
PARAMS = {
    "objects": [
        {"shape": "triangle", "color": "blue", "size": 108, "position": [428, 386],
         "is_target": False},
        {"shape": "rectangle", "color": "red", "size": 120, "position": [741, 124],
         "is_target": False},
        {"shape": "hexagon", "color": "orange", "size": 84, "position": [217, 109],
         "is_target": True},
        {"shape": "hexagon", "color": "orange", "size": 100, "position": [600, 700],
         "is_target": False},
    ],
    "target_criteria": {"shape": "hexagon", "color": "orange", "focus": "both"},
    "type": "specific_combination",
    "outline_color": [0, 0, 255],
}  # fmt: skip


def clip(params: dict = PARAMS, prompt: str = V8, cid: str = "00000000") -> SourceClip:
    v = f"G-4_identify_objects_data-generator/identify_objects_task/identify_objects_{cid}/x.mp4"
    return SourceClip("G-4", cid, v, prompt, params)


def design_module(name: str = "g4"):
    """Import a design module with Blender stubbed (pure geometry functions only)."""
    with mock.patch.dict(sys.modules, {k: mock.MagicMock() for k in BLENDER_STUBS}):
        mod = f"think_gen.blender_train.blender.designs.{name}"
        sys.modules.pop(mod, None)
        out = importlib.import_module(mod)
        sys.modules.pop(mod, None)
        return out


def test_record_targets_are_the_asked_kind_not_is_target() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 50 and rec.fps == 16.0
    assert rec.answer == {"targets": ["obj_2", "obj_3"], "outline_color": "blue"}
    assert "is_target_label" in rec.flags  # obj_3 is asked but not is_target
    bands = [e for e in rec.entities if e.kind == "outline_band"]
    assert [e.attrs["target"] for e in bands] == ["obj_2", "obj_3"]
    assert all(e.answer_dependent for e in bands)


def test_dissolve_timing() -> None:
    assert [g4.fade(f) for f in (0, 10, 11, 39, 49)] == [0.0, 0.0, pytest.approx(1 / 29), 1.0, 1.0]
    band = adapters.build(clip()).entity("outline_2")
    assert band.track[10]["visible"] is False and band.track[11]["visible"] is True
    assert [ev["frame"] for ev in adapters.build(clip()).events] == [11, 39]


def test_footprints_match_measured_extents() -> None:
    for shape, (w, h) in {"triangle": (0.866, 0.75), "pentagon": (0.951, 0.905),
                          "hexagon": (1.0, 0.866), "rectangle": (1.15, 1.0)}.items():  # fmt: skip
        pts = np.array(g4.outline_points(shape, 100))
        assert np.ptp(pts[:, 0]) == pytest.approx(100 * w, abs=0.6)
        assert np.ptp(pts[:, 1]) == pytest.approx(100 * h, abs=0.6)
    tri = np.array(g4.outline_points("triangle", 100))
    assert tri.mean(axis=0) == pytest.approx([0, 0], abs=1e-6)  # centroid on ``position``


def test_outline_band_lies_inside_the_boundary() -> None:
    rec = adapters.build(clip())
    obj, band = rec.entity("obj_3"), rec.entity("outline_3")
    m_obj, m_band = entity_mask(rec, obj, 45), entity_mask(rec, band, 45)
    assert (m_band & ~m_obj).sum() < 0.02 * m_band.sum()
    # Hexagon R = 50 minus its 10 px inset (inradius 43.3 -> 33.3): 2,654 px^2, plus about
    # half a pixel along both rasterised edges (perimeters 300 + 231 px).
    assert m_band.sum() == pytest.approx(2654 + 0.5 * 531, rel=0.05)


def test_g1_record_redraws_target_rectangles_only() -> None:
    p = dict(PARAMS, target_criteria={"shape": "rectangle", "color": "red", "focus": "both"})
    shipped, src = adapters.build(clip(p)), g4.g1_record(clip(p))
    assert "rectangle_target_resized" in shipped.flags
    assert [e.id for e in shipped.entities if e.attrs.get("xfade")] == []
    assert {e.id: e.attrs["xfade"] for e in src.entities if e.attrs.get("xfade")} == {
        "obj_1": "before", "outline_1": "after", "redraw_1": "after"}  # fmt: skip
    assert src.entity("redraw_1").geom.params == {"w": 160.0, "h": 100.0}
    # Without a rectangle target the source record is the shipped one.
    assert g4.g1_record(clip()).to_dict() == adapters.build(clip()).to_dict()


def test_raster_fades_the_band_in() -> None:
    rec = adapters.build(clip())
    x, y = 600, 662  # inside the band under the hexagon's flat top edge (y 656.7)
    before, mid, after = (np.asarray(render(rec, f))[y, x] for f in (5, 25, 45))
    assert tuple(before) == g4.PALETTE["orange"] and tuple(after) == (0, 0, 255)
    assert 0 < mid[2] < 255


def test_perturbations_change_the_record() -> None:
    rec = adapters.build(clip())
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_dict() != rec.to_dict()


def test_register_counts_over_all_clips() -> None:
    pytest.importorskip("pyarrow")
    from think_gen.blender_train.params import iter_family

    try:
        clips = list(iter_family("G-4"))
    except FileNotFoundError:
        pytest.skip("parquet not available")
    counts = dict.fromkeys(g4.REGISTER, 0)
    for c in clips:
        for f in g4.build(c).flags:
            counts[f] += 1
    assert counts == g4.REGISTER


def test_prompt_rules_match_every_v8_prompt() -> None:
    pytest.importorskip("pyarrow")
    from think_gen.blender_train.params import iter_family

    d = design_module()
    try:
        clips = list(iter_family("G-4"))
    except FileNotFoundError:
        pytest.skip("parquet not available")
    misses = 0
    for c in clips:
        rec = g4.build(c)
        text = rec.prompt
        for old, new in d.prompt_rules(rec):
            if old not in text:
                misses += 1
            text = text.replace(old, new)
        assert "objects" not in text and "gemstones" in text
    assert misses == 0


def test_spread_gives_every_rim_room() -> None:
    d = design_module()
    objs = [{"shape": "rectangle", "size": 120, "position": [300, 300]},
            {"shape": "square", "size": 100, "position": [430, 300]},
            {"shape": "circle", "size": 80, "position": [300, 420]}]  # fmt: skip
    pos, moved = d.spread(objs)
    shapes = [d.stone_outline(o["shape"], o["size"]) for o in objs]
    for i in range(3):
        for j in range(i + 1, 3):
            assert d._gap(shapes[i] + pos[i], shapes[j] + pos[j]) >= d.CLEAR - 0.5
    assert 0 < moved < 40
    far = [{"shape": "circle", "size": 80, "position": [200, 200]},
           {"shape": "circle", "size": 80, "position": [600, 600]}]  # fmt: skip
    assert d.spread(far)[1] == 0.0


def test_rim_offset_keeps_point_count() -> None:
    d = design_module()
    tri = d.stone_outline("triangle", 100) * d.S
    a, b_ = d.offset_round(tri, 0.05), d.offset_round(tri, 0.2)
    assert len(a) == len(b_) == 15
    assert np.ptp(b_[:, 0]) == pytest.approx(np.ptp(tri[:, 0]) + 0.4, abs=1e-6)


@pytest.mark.skipif(not SOURCE.exists(), reason="staged source clips not available")
def test_g1_on_one_staged_clip() -> None:
    from think_gen.blender_train.params import iter_family

    cid = sorted(p.name for p in SOURCE.iterdir())[0]
    c = next(iter_family("G-4", ids={cid}))
    video = SOURCE / cid / "ground_truth.mp4"
    assert check_clip(g4.g1_record(c), video).passed
    assert not check_clip(perturb(g4.g1_record(c), "late"), video).passed


def test_framing_keeps_every_stone_above_the_span_floor() -> None:
    d = design_module()
    rec = adapters.build(clip())
    objs, centres, _ = d.layout(rec)
    pts, stones = list(d.FRAME_POINTS), []
    for o, cp in zip(objs, centres):
        cx, cy = d.xy(*cp)
        P = d.stone_outline(o["shape"], o["size"])
        Pw = np.stack([P[:, 0] * d.S, -P[:, 1] * d.S], axis=1)
        ring = d.offset_round(Pw, (d.PAD_GAP + d.RIM) * d.S)
        pts += [(cx + q[0], cy + q[1], z) for q in ring for z in (0.0, 0.4)]
        stones.append(np.array([(cx + q[0], cy + q[1], 0.35) for q in Pw]))
    fit = d.camera_fit(np.array(pts), d.ELEVATION - 1.5, d.LENS, d.MARGIN)
    assert np.abs(d.project(np.array(pts), fit)).max() <= 0.5 - d.MARGIN + 1e-6
    spans = [np.ptp(d.project(w, fit) * 512, axis=0).max() for w in stones]
    assert min(spans) >= 28  # verifier floor 24 px


def test_table_facet_has_no_specular_layer() -> None:
    """The colour-identity part must not reflect the softbox (g4-v1 failed 11 % of the pilot).

    A front table mirrors the overhead softbox and a back one does not, so any specular on
    the table adds a near-neutral term to front stones only, which moves the chromaticity
    of saturated paints (red, green) by 0.035-0.06 between same-paint stones.
    """
    from types import SimpleNamespace

    d = design_module()
    names = ("Specular IOR Level", "Coat Weight", "Subsurface Weight", "Subsurface Radius")
    inputs = {k: SimpleNamespace(default_value=None) for k in names}
    bsdf = SimpleNamespace(inputs=inputs)
    mat = SimpleNamespace(node_tree=SimpleNamespace(nodes={"Principled BSDF": bsdf}))
    d.b = SimpleNamespace(mat=lambda *a, **k: mat)
    assert d.table_material("red", d.PAINT["red"]) is mat
    assert inputs["Specular IOR Level"].default_value == 0.0
    assert inputs["Coat Weight"].default_value is None  # no coat on the table either
