"""Answer-mark legibility, ground fidelity, domain diversity and world cues (2026-09-15).

Every case is taken from G-219/00003's production renders: the red answer ring vanished on d1's
dark pool while every gate passed, and four of five grounds ("black glass counter", "charcoal
laminate", "black tatami", "rain-darkened tarmac") resolved to the same white paper.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import compile_plans as cp  # noqa: E402
import engine_geometry as eg  # noqa: E402
import gate_controls as gc  # noqa: E402
import gate_render as gr  # noqa: E402
import presentation as pr  # noqa: E402

REAL_CARDS = REPO / "configs" / "bench500" / "families"
REAL_INDEX = REPO / "configs" / "bench500" / "asset_index.json"


# ------------------------------------------------------------------------------ presentation


def test_saturated_same_hue_binds_the_generator_red_to_the_card_red() -> None:
    assert pr.rgb_distance([251, 1, 1], [220, 40, 40]) > cp.COLOUR_BIND_MAX
    assert pr.colour_bind_distance([251, 1, 1], [220, 40, 40]) <= cp.COLOUR_BIND_MAX
    # a different ink, a pastel, and a near-identical colour keep their RGB distance
    assert pr.colour_bind_distance([230, 120, 30], [220, 40, 40]) > cp.COLOUR_BIND_MAX
    assert pr.colour_bind_distance([240, 180, 180], [220, 40, 40]) == pytest.approx(
        pr.rgb_distance([240, 180, 180], [220, 40, 40])
    )
    assert pr.colour_bind_distance([221, 41, 40], [220, 40, 40]) == pytest.approx(
        pr.rgb_distance([221, 41, 40], [220, 40, 40])
    )


def test_mark_presentation_lights_and_halos_a_mark_on_a_dark_ground() -> None:
    dark = pr.mark_presentation(
        rgb=[251, 1, 1], thickness_px=1.74, ground_rgb=[69, 92, 41], width=1024, height=1024
    )
    assert dark["ink"] == "emissive" and dark["halo"] is not None
    assert dark["halo"]["rgb"] == list(pr.HALO_LIGHT_RGB)
    assert dark["grow_px"] == 2 and dark["min_stroke_px"] == pytest.approx(5.12)
    light = pr.mark_presentation(
        rgb=[251, 1, 1], thickness_px=1.74, ground_rgb=[244, 243, 242], width=1024, height=1024
    )
    assert light["ink"] == "plain" and light["halo"] is None
    worded = pr.mark_presentation(
        rgb=[251, 1, 1],
        thickness_px=6.0,
        ground_rgb=[244, 243, 242],
        width=512,
        height=512,
        hint_text="emissive red LED ring under glass",
    )
    assert worded["ink"] == "emissive" and worded["grow_px"] == 0
    assert pr.stroke_presentation(1.0, 1024, 1024)["grow_px"] == 3  # ceil((5.12 - 1) / 2)
    assert pr.stroke_presentation(8.0, 1024, 1024) is None


def test_ground_words_give_lightness_finish_and_distinct_looks() -> None:
    words = cp.text_words("wet asphalt rain-wet tarmac darkened to near black")
    assert pr.ground_value_target(words) == pr.GROUND_VALUE_WORDS["black"]
    assert pr.ground_value_target(cp.text_words("pale grey stone")) == 85.0
    assert pr.ground_finish(cp.text_words("black glass counter"), set()) == "glass"
    assert pr.ground_finish(cp.text_words("oak floor under water"), {"oak"}) is None
    glass = pr.look_signature({"pbr": None, "finish": "glass", "expected_rgb": [31, 31, 31]})
    water = pr.look_signature({"pbr": None, "finish": "water", "expected_rgb": [23, 32, 35]})
    paper = pr.look_signature({"pbr": "Paper001", "expected_rgb": [244, 243, 242]})
    assert not pr.same_look(glass, water)
    assert pr.same_look(paper, pr.look_signature({"pbr": "Paper001", "expected_rgb": [230] * 3}))
    assert not pr.same_look(paper, pr.look_signature({"pbr": "Paper001", "expected_rgb": [90] * 3}))


# --------------------------------------------------------------------------------- compiler


def g219_like_state() -> dict[str, Any]:
    """G-219/00003 in miniature: shapes, a growing red ring, and its dark arcs over the square."""
    frames = 12

    def ring_box(f: int) -> list[float]:
        r = 20.0 + 6.0 * f
        return [411.0 - r, 232.0 - r, 411.0 + r, 232.0 + r]

    ring = [
        {"f": f, "cx": 411.0, "cy": 232.0, "area": 60.0 + 40.0 * f, "bbox": ring_box(f)}
        for f in range(frames)
    ]
    arc = [
        {"f": f, "cx": 400.0, "cy": 240.0, "area": 60.0, "bbox": [380.0, 230.0, 420.0, 250.0]}
        for f in range(6, frames)
    ]

    def shape(sid: str, rgb: list[int], box: list[int], shape_class: str) -> dict[str, Any]:
        x0, y0, x1, y1 = box
        return {
            "id": sid,
            "rgb": rgb,
            "shape_class": shape_class,
            "bbox": box,
            "area": (x1 - x0) * (y1 - y0),
            "thickness_px": 40.0,
            "polygons": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]],
        }

    return {
        "schema": "bench500-state/v1",
        "family": "G-219",
        "sample": "00003",
        "width": 1024,
        "height": 1024,
        "fps": 30.0,
        "frames": frames,
        "background": {"rgb": [251, 253, 250], "kind": "uniform"},
        "static_layers": [
            shape("s0", [245, 224, 70], [338, 159, 484, 305], "square"),
            shape("s1", [80, 116, 227], [615, 463, 753, 601], "square"),
            shape("s2", [169, 151, 150], [474, 745, 580, 851], "disc"),
            shape("s3", [93, 146, 154], [586, 56, 685, 143], "triangle"),
        ],
        "tracks": [
            {
                "id": "t0",
                "rgb": [251, 1, 1],
                "shape_class": "ring",
                "rigid": False,
                "thickness_px": 1.74,
                "frames": ring,
            },
            {
                "id": "t1",
                "rgb": [74, 76, 70],
                "shape_class": "curve",
                "rigid": False,
                "thickness_px": 1.0,
                "frames": arc,
            },
        ],  # fmt: skip
        "events": [],
        "roundtrip": {"mean_iou": 0.99, "min_iou": 0.98, "pass": True},
    }


@pytest.fixture(scope="module")
def g219_plans() -> dict[int, dict[str, Any]]:
    card = json.loads((REAL_CARDS / "G-219.json").read_text())
    index = json.loads(REAL_INDEX.read_text())
    return cp.compile_sample(card, g219_like_state(), index, state_ref="/s.json").plans


def test_g219_ring_binds_absorbs_its_arcs_and_is_presented(g219_plans) -> None:
    for plan in g219_plans.values():
        by = {b["layer"]: b for b in plan["bindings"]}
        assert by["t0"]["element"] == "e_mark_ring"
        assert by["t1"]["build"] is False and by["t1"]["absorbed_by"] == "t0"
        pres = by["t0"]["presentation"]
        assert pres["mark"] is True and pres["ink"] == "emissive"  # every domain calls it a light
        assert pres["merge_absorbed"] == ["t1"] and pres["grow_px"] == 2
        assert all(by[s]["presentation"] is None for s in ("s0", "s1", "s2", "s3"))


def test_g219_grounds_follow_the_card_and_differ(g219_plans) -> None:
    grounds = {d: p["ground"] for d, p in g219_plans.items()}
    assert grounds[0]["finish"] == "glass" and grounds[0]["pbr"] is None  # black glass counter
    assert grounds[1]["finish"] == "water"  # dark water over a black pool liner
    tags = {e["name"]: set(e.get("tags", [])) for e in json.loads(REAL_INDEX.read_text())["pbr"]}
    assert "asphalt" in tags[grounds[4]["pbr"]]  # rain-wet tarmac
    for d, ground in grounds.items():
        assert ground["clash"] is False
        # every one of the five asks for a black, charcoal or dark surface
        assert cp.lightness(ground["expected_rgb"]) <= 35.0, (d, ground)
        assert ground["pbr"] != "Paper001"
    for a, b in itertools.combinations(sorted(grounds), 2):
        assert not pr.same_look(grounds[a]["look"], grounds[b]["look"]), (a, b)
    boards = [p["surround"]["pbr"] for p in g219_plans.values() if p["surround"].get("board")]
    assert len(boards) == len(set(boards))


def test_g219_world_cues_name_each_world(g219_plans) -> None:
    kinds = [g219_plans[d]["world_cue"]["kind"] for d in range(5)]
    assert kinds == ["counter_plate", "pool_coping", "bedside_cup", "tatami_border", "road_kerb"]
    for plan in g219_plans.values():
        cue = plan["world_cue"]
        assert cue["enabled"] and cue["items"]
        taken = {plan["ground"]["pbr"], plan["surround"].get("pbr")} - {None}
        assert not taken & {item["pbr"] for item in cue["items"]}


# ---------------------------------------------------------------------------- engine helpers


def test_grow_mask_and_halo_levels_keep_the_centre() -> None:
    mask = np.zeros((64, 64), dtype=bool)
    cv2.circle(mask.view(np.uint8), (32, 32), 14, 1, 1)
    grown = eg.grow_mask(mask, 2)
    assert grown.sum() > 2.5 * mask.sum()
    ys, xs = np.nonzero(grown)
    assert abs(xs.mean() - 32) < 0.2 and abs(ys.mean() - 32) < 0.2
    levels = eg.halo_levels(mask, 2, 0.5)
    assert set(np.unique(levels).tolist()) == {0.0, 0.5, 1.0}
    assert (levels == 1.0).sum() == mask.sum()


def test_world_cue_primitives_stay_outside_the_play_area() -> None:
    mapping = eg.PlaneMapping(1024, 1024, "top_down")
    ha, hb = mapping.half_a, mapping.half_b
    for tilt in (0.0, 10.0):
        camera = eg.fit_camera(mapping, 105.0, tilt, coverage=0.82)
        for kind, items in pr.CUE_ITEMS.items():
            for item in items:
                prims = eg.cue_primitives(item, ha + 0.25, hb + 0.25, ha * 1.3, hb * 1.3, -0.12)
                assert prims, kind
                for prim in prims:
                    corners = eg.primitive_corners(prim)
                    outside = (np.abs(corners[:, 0]) >= ha + 0.25 - 1e-9) | (
                        np.abs(corners[:, 1]) >= hb + 0.25 - 1e-9
                    )
                    assert outside.all(), (kind, prim)
    camera = eg.fit_camera(mapping, 105.0, 0.0, coverage=0.82)
    inside = {"kind": "box", "lo": [-1.0, -1.0, 0.0], "hi": [1.0, 1.0, 0.1], "bevel": 0.0}
    assert eg.cue_intrudes(camera, inside, (ha, hb), 0.3, 1024, 1024)


# ------------------------------------------------------------------------------------ gates


def _ring_frame(ground: tuple, ink: tuple, thickness: int) -> tuple[np.ndarray, np.ndarray]:
    frame = np.zeros((1024, 1024, 3), dtype=np.uint8)
    frame[:] = ground[::-1]
    rng = np.random.default_rng(0)
    frame = np.clip(frame + rng.normal(0, 3, frame.shape), 0, 255).astype(np.uint8)
    mark = np.zeros((1024, 1024), dtype=np.uint8)
    cv2.circle(mark, (500, 480), 90, 1, 2)  # the state's ~1.7 px ring
    drawn = np.zeros_like(mark)
    cv2.circle(drawn, (500, 480), 90, 1, thickness)
    frame[drawn > 0] = ink[::-1]
    return frame, mark.astype(bool)


def test_mark_visibility_fails_a_thin_dark_red_ring_on_a_dark_pool() -> None:
    """Production G-219/00003 d1: red ink at the lightness of the pool, 1-2 px wide."""
    faint, mark = _ring_frame((34, 46, 22), (70, 12, 10), 2)
    seen = gr.mark_visibility(faint, mark, mark)
    assert seen is not None and seen["distinct_fraction"] < gr.MARK_VIEW_MIN_DISTINCT
    lit, mark = _ring_frame((34, 46, 22), (255, 110, 100), 6)
    grown = cv2.dilate(mark.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    seen = gr.mark_visibility(lit, mark, grown)
    assert seen is not None and seen["distinct_fraction"] >= 0.9


@pytest.fixture(scope="module")
def mark_controls(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp("mark_controls")
    paths = gc.build_fixture(root, gc.SyntheticSpec(mark=True))
    unit = paths["units"][0]
    result = gc.control_matrix(
        unit["render"],
        unit["plan"],
        root / "controls",
        root=root,
        kinds=["displaced", "invisible", "faint_mark"],
    )
    return {"root": root, "result": result}


def test_faint_mark_control_fails_visibility_only(mark_controls) -> None:
    rows = {r["control"]: r for r in mark_controls["result"]["rows"]}
    table = gc.format_matrix(mark_controls["result"])
    assert rows["clean"]["failed"] == [], table
    assert rows["faint_mark"]["informative"] and rows["faint_mark"]["failed"] == ["visibility"]
    assert rows["displaced"]["failed"] == ["placement"], table
    gate = json.loads(
        (mark_controls["root"] / "controls" / "gates" / "faint_mark.json").read_text()
    )
    ring = next(r for r in gate["hard"]["visibility"]["per_layer"] if r["layer"] == "s1")
    assert ring["mark_view"]["fraction"] < gr.VIS_MIN_FRAC


def test_faint_mark_is_skipped_on_a_plan_without_a_mark(tmp_path: Path) -> None:
    paths = gc.build_fixture(tmp_path, gc.SyntheticSpec(frames=12))
    unit = paths["units"][0]
    result = gc.control_matrix(
        unit["render"], unit["plan"], tmp_path / "controls", root=tmp_path, kinds=["faint_mark"]
    )
    row = next(r for r in result["rows"] if r["control"] == "faint_mark")
    assert row["ok"] and not row["informative"] and "skipped" in row["summary"]


def test_visibility_skips_a_non_mark_layer_that_yields_no_pixels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Production FAILed visibility with value None on 1 px slivers it never measured."""
    paths = gc.build_fixture(tmp_path, gc.SyntheticSpec(frames=12))
    unit = paths["units"][0]
    monkeypatch.setattr(gr, "COLOUR_MIN_PIXELS", 10**9)  # no frame isolates enough pixels
    loaded = gr.load_unit(unit["render"], unit["plan"], root=tmp_path)
    try:
        rec = gr.gate_unit(loaded)
    finally:
        loaded.masks.close()
    layers = {r["layer"]: r for r in rec["hard"]["visibility"]["per_layer"]}
    assert layers["t0"]["status"] == "SKIP" and "sub-resolution" in layers["t0"]["note"]
    assert "visibility" not in rec["failed"]


# ------------------------------------------------------------- thin marks vs bodies (2026-09-15b)


def test_filled_body_separates_solids_from_strokes() -> None:
    """G-3/00001's 124 px square came out ``polyline`` at 2.82 px and was gated as a thin mark."""
    square = [([515, 456, 639, 580], 11648)]
    assert pr.filled_body(square, 1024)
    assert pr.filled_body([([0, 0, 39, 199], 8000)], 1024)  # a 40 px bar is a body
    assert not pr.filled_body([([100, 100, 179, 179], 754)], 1024)  # ring, stroke 3
    assert not pr.filled_body([([100, 100, 177, 177], 1872)], 1024)  # square outline, 6 px
    assert not pr.filled_body([([100, 100, 112, 112], 92)], 1024)  # 13 px ring marker
    assert not pr.filled_body([([100, 100, 122, 122], 400)], 1024)  # small filled dot stays
    assert not pr.filled_body([], 1024) and not pr.filled_body([(None, 10)], 1024)
    # Tracks take the median frame: one outline-like frame does not make a square a stroke.
    frames = [([515, 456, 639, 580], 11648)] * 4 + [([515, 456, 639, 580], 900)]
    assert pr.filled_body(frames, 1024)
    binding = {"build": True, "answer_bearing": True, "archetype": "decal_paint"}
    binding["shape_class"] = "polyline"
    assert pr.is_answer_mark(binding, None, 2.82)
    assert not pr.is_answer_mark(binding, None, 2.82, body=True)


def _dashed_ring(ground: tuple, ink: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    frame = np.zeros((1024, 1024, 3), dtype=np.uint8)
    frame[:] = ground[::-1]
    rng = np.random.default_rng(1)
    frame = np.clip(frame + rng.normal(0, 3, frame.shape), 0, 255).astype(np.uint8)
    drawn = np.zeros((1024, 1024), dtype=np.uint8)
    cv2.circle(drawn, (500, 480), 90, 1, 3)
    yy, xx = np.mgrid[0:1024, 0:1024]
    gaps = (np.degrees(np.arctan2(yy - 480, xx - 500)) % 360) % 20 > 12  # 8 deg gaps
    drawn[gaps] = 0
    frame[drawn > 0] = ink[::-1]
    mark = drawn.astype(bool)
    return frame, mark, cv2.dilate(drawn, np.ones((3, 3), np.uint8)).astype(bool)


def test_mark_visibility_reads_the_dashes_of_a_dashed_ring() -> None:
    """O-27's dashed target rings: the gaps are not cells of the mark, so they cost nothing."""
    legible, mark, support = _dashed_ring((30, 31, 31), (101, 137, 172))
    seen = gr.mark_visibility(legible, mark, support)
    assert seen is not None and seen["distinct_fraction"] >= 0.95
    faint, mark, support = _dashed_ring((30, 31, 31), (40, 33, 30))
    seen = gr.mark_visibility(faint, mark, support)
    assert seen is not None and seen["distinct_fraction"] < gr.MARK_VIEW_MIN_DISTINCT


def test_mark_visibility_excludes_neighbours_of_the_marks_own_abstract_colour() -> None:
    """G-240/00001's shape-coloured rim tracks lie on the shape they border (d3/d4 read 0.00)."""
    frame = np.zeros((1024, 1024, 3), dtype=np.uint8)
    frame[:] = (40, 40, 40)
    shape = np.zeros((1024, 1024), dtype=np.uint8)
    cv2.circle(shape, (500, 500), 120, 1, -1)
    rim = np.zeros_like(shape)
    cv2.circle(rim, (500, 500), 120, 1, 6)
    pink = (153, 134, 204)  # BGR of the abstract (204, 134, 153)
    frame[shape > 0] = pink
    frame[rim > 0] = pink
    mark = rim.astype(bool)
    support = cv2.dilate(rim, np.ones((3, 3), np.uint8)).astype(bool)
    inside = (shape > 0) & ~support
    plain = gr.mark_visibility(frame, mark, support)
    excluded = gr.mark_visibility(frame, mark, support, inside)
    assert plain is not None and plain["distinct_fraction"] < gr.MARK_VIEW_MIN_DISTINCT
    assert excluded is not None and excluded["distinct_fraction"] >= 0.95


def test_gate_does_not_apply_the_thin_mark_test_to_a_filled_body(tmp_path: Path) -> None:
    """The gate mirrors ``filled_body``: a body whose plan still says mark gets the ring test."""
    paths = gc.build_fixture(tmp_path, gc.SyntheticSpec(mark=True))
    unit = paths["units"][0]
    rec = gr.gate_unit(gr.load_unit(unit["render"], unit["plan"], root=tmp_path))
    ring = next(r for r in rec["hard"]["visibility"]["per_layer"] if r["layer"] == "s1")
    assert "mark_view" in ring
    state = json.loads(paths["state"].read_text())
    s1 = next(x for x in state["static_layers"] if x["id"] == "s1")
    x0, y0, x1, y1 = s1["bbox"]
    s1["area"] = int(0.9 * (x1 - x0 + 1) * (y1 - y0 + 1))  # the same box, filled
    if max(x1 - x0, y1 - y0) + 1 < 40:
        pytest.skip("synthetic ring too small to read as a body")
    paths["state"].write_text(json.dumps(state))
    rec = gr.gate_unit(gr.load_unit(unit["render"], unit["plan"], root=tmp_path))
    body = next(r for r in rec["hard"]["visibility"]["per_layer"] if r["layer"] == "s1")
    assert "mark_view" not in body and body.get("note") != "unmeasurable answer mark"
