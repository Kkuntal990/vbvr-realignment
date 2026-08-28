"""Unit checks for the CCNF+ input builders: fit round-trip, conventions, detection."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import ccnf_build_force_csv as csvb  # noqa: E402
import ccnf_fit_plate as fitp  # noqa: E402
import ccnf_items as items  # noqa: E402
import ccnf_plate_layout as layout  # noqa: E402

# O-15 bench item 00 latent state and the renderer's verified bounce points (metadata px).
O15_PARAMETERS = {
    "num_bounces": 6,
    "objects": [
        {
            "initial_center": [111.109077, 322.124745],
            "final_center": [376.336339, 90],
            "radius": 30,
            "direction": -1.6558,
        }
    ],
}
O15_MANIFEST_BOUNCES = [
    [91.32995924370637, 90.0],
    [90.0, 105.60820124080112],
    [160.58643806374926, 934.0],
    [232.50283537120487, 90.0],
    [304.4192326786605, 934.0],
    [376.3356299861161, 90.0],
]


def _crop_fit() -> fitp.PlateFit:
    return fitp.compute_fit("O-24", "wood_dominoes", "plate.png", (1254, 1254), "crop", 180)


def _pad_fit() -> fitp.PlateFit:
    return fitp.compute_fit("O-15", "billiards_table", "plate.png", (1024, 1024), "pad", None)


def test_crop_fit_geometry_and_round_trip() -> None:
    fit = _crop_fit()
    assert fit.scaled_size == [832, 832]
    assert fit.crop == [0, 180, 832, 660]
    pts = np.array([[0.0, 0.0], [627.0, 627.0], [1254.0, 1254.0]])
    fitted = fitp.source_to_fitted(fit, pts)
    assert np.allclose(fitted[1], [416.0, 416.0 - 180.0])
    assert np.allclose(fitp.fitted_to_source(fit, fitted), pts)
    assert np.allclose(fitp.apply_affine(fitp.source_to_fitted_matrix(fit), pts), fitted)


def test_pad_fit_replicates_edges_and_round_trips() -> None:
    fit = _pad_fit()
    assert fit.scaled_size == [480, 480]
    assert fit.pad == [176, 0, 176, 0]
    source = np.zeros((1024, 1024, 3), dtype=np.uint8)
    source[:, :, 1] = 90
    source[:, :4] = (10, 200, 30)  # distinct left edge column
    source[:, -4:] = (200, 20, 40)  # distinct right edge column
    frame = fitp.fit_frame(source, fit)
    assert frame.shape == (480, 832, 3)
    assert np.array_equal(frame[:, 0], frame[:, 176])
    assert np.array_equal(frame[:, -1], frame[:, 176 + 479])
    assert not np.array_equal(frame[:, 0], frame[:, -1])
    pts = np.array([[512.0, 512.0], [0.0, 1024.0]])
    fitted = fitp.source_to_fitted(fit, pts)
    assert np.allclose(fitted[0], [416.0, 240.0])
    assert np.allclose(fitp.fitted_to_source(fit, fitted), pts)


def test_crop_fit_moves_a_marker_where_the_map_says() -> None:
    fit = _crop_fit()
    source = np.full((1254, 1254, 3), 40, dtype=np.uint8)
    cv2.circle(source, (900, 700), 12, (0, 0, 255), -1)
    frame = fitp.fit_frame(source, fit)
    red = (frame[:, :, 2] > 200) & (frame[:, :, 1] < 80)
    ys, xs = np.nonzero(red)
    predicted = fitp.source_to_fitted(fit, np.array([[900.0, 700.0]]))[0]
    assert abs(xs.mean() - predicted[0]) < 1.0
    assert abs(ys.mean() - predicted[1]) < 1.0


def test_fit_json_round_trip_and_composition() -> None:
    fit = _crop_fit()
    fit.abstract_to_source = {"kind": "affine", "matrix": [[3.0, 0.0, 10.0], [0.0, 3.0, 20.0]]}
    again = fitp.PlateFit.from_dict(fit.to_dict())
    assert again.to_dict() == fit.to_dict()
    abstract_pt = np.array([[100.0, 50.0]])
    source_pt = fitp.apply_affine(fit.abstract_to_source["matrix"], abstract_pt)
    expected = fitp.source_to_fitted(fit, source_pt)
    assert np.allclose(fitp.abstract_to_fitted(again, abstract_pt), expected)


def test_coordy_is_measured_from_the_bottom() -> None:
    assert csvb.coordy_from_top(203.0) == 277.0
    assert csvb.coordy_from_top(0.0) == 480.0
    assert csvb.y_from_top_from_coordy(csvb.coordy_from_top(123.5)) == 123.5


def test_angles_are_ccw_with_y_up() -> None:
    assert csvb.angle_yup_from_vector(1.0, 0.0) == pytest.approx(0.0)
    assert csvb.angle_yup_from_vector(0.0, -1.0) == pytest.approx(90.0)  # up on screen
    assert csvb.angle_yup_from_vector(-1.0, 0.0) == pytest.approx(180.0)
    assert csvb.angle_yup_from_vector(0.0, 1.0) == pytest.approx(270.0)  # down on screen
    assert csvb.vector_from_angle_yup(270.0) == pytest.approx((0.0, 1.0), abs=1e-9)
    assert csvb.vector_from_angle_yup(90.0) == pytest.approx((0.0, -1.0), abs=1e-9)
    # VBVR's O-15 direction is radians in the y-down image convention.
    assert csvb.angle_yup_from_ydown_radians(-1.6558) == pytest.approx(94.87, abs=0.01)
    assert csvb.angle_yup_from_ydown_radians(0.0) == pytest.approx(0.0)


def test_blob_travel_matches_goal_force_dataset() -> None:
    assert csvb.blob_travel_px(items.FORCE_MIN) == pytest.approx(832 / 8)
    assert csvb.blob_travel_px(items.FORCE_MAX) == pytest.approx(832 / 2)


def test_force_rows_follow_the_schema(tmp_path: Path) -> None:
    row = csvb.force_row(
        {"projectile_xy": [103.0, 202.75], "angle_deg": 0.0, "magnitude": 200.0}, "cap"
    )
    assert row.projectile_coordx == 103
    assert row.projectile_coordy == 277
    data = row.to_dict()
    assert list(data) == list(items.CSV_COLUMNS)
    assert data["target_indirect_force_angle"] == -1.0
    assert data["target_coordx"] == -1
    none = csvb.no_force_row("cap")
    assert not none.has_force
    assert none.to_dict()["projectile_force_magnitude"] == -1.0
    csvb.write_rows(tmp_path / "cause.csv", [row, none])
    back = csvb.read_rows(tmp_path / "cause.csv")
    assert list(back[0]) == list(items.CSV_COLUMNS)
    assert back[0]["projectile_coordy"] == "277"
    assert back[1]["projectile_force_magnitude"] == "-1.0"
    with pytest.raises(ValueError):
        csvb.force_row({"projectile_xy": [900.0, 10.0], "angle_deg": 0.0, "magnitude": 200.0}, "x")
    with pytest.raises(ValueError):
        csvb.force_row({"projectile_xy": [10.0, 10.0], "angle_deg": 0.0, "magnitude": 900.0}, "x")


def test_negative_prompt_suffix_and_o15_exception() -> None:
    o24 = items.get_item("O-24").negative_prompt
    o15 = items.get_item("O-15").negative_prompt
    assert o24.startswith(items.WAN_NEGATIVE_PROMPT)
    assert ", cue stick," in o24
    assert "cue stick" not in o15
    assert o15.endswith("extra objects")


def _synthetic_domino_row() -> tuple[np.ndarray, list[int]]:
    frame = np.empty((480, 832, 3), dtype=np.uint8)
    frame[:] = (60, 90, 130)  # walnut-ish BGR
    frame[:300] = (215, 215, 220)  # wall
    xs = [80, 160, 320, 400, 480, 560, 640, 720]  # gap after the 2nd domino
    for index, x in enumerate(xs, start=1):
        cv2.rectangle(frame, (x, 170), (x + 40, 310), (150, 90, 20), -1)  # blue BGR
        cv2.putText(
            frame, str(index), (x + 8, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2
        )
    cv2.arrowedLine(frame, (10, 200), (60, 200), (255, 255, 255), 2)  # abstract leftover
    return frame, xs


def test_synthetic_domino_row_is_detected_in_order() -> None:
    frame, xs = _synthetic_domino_row()
    spec = items.get_item("O-24").detectors[0]
    comps, _ = layout.find_components(frame, spec)
    assert len(comps) == 8
    for comp, x in zip(comps, xs):
        assert abs(comp.bbox[0] - x) <= 1 and abs(comp.bbox[2] - (x + 41)) <= 1
        assert comp.height == pytest.approx(141, abs=1)
    spacing = np.diff([c.centroid[0] for c in comps])
    assert int(np.argmax(spacing)) + 1 == 2
    obj = layout.LayoutObject(
        "domino_1", "projectile", comps[0].bbox, comps[0].centroid, [0, 0, 0], [0, 0, 0]
    )
    x, y = layout.anchor_point(obj, "upper_half")
    assert x == pytest.approx(100.5, abs=1)
    assert y == pytest.approx(170 + 0.25 * 141, abs=1)


def test_split_px_separates_touching_pieces() -> None:
    frame = np.full((120, 200, 3), 128, dtype=np.uint8)
    xs = [20, 60, 100, 140]
    for x in xs:
        cv2.rectangle(frame, (x, 40), (x + 34, 80), (150, 90, 20), -1)
    cv2.line(frame, (20, 60), (174, 60), (150, 90, 20), 2)  # thin bridges join the pieces
    blue = (items.HsvRange((95, 80, 40), (130, 255, 255)),)
    merged, _ = layout.find_components(
        frame, items.DetectorSpec("t", "static", blue, 100, count=0, fill_holes=False)
    )
    split, _ = layout.find_components(
        frame,
        items.DetectorSpec("t", "static", blue, 100, count=0, fill_holes=False, split_px=5),
    )
    assert len(merged) == 1
    assert len(split) == 4
    assert [c.bbox[0] for c in split] == xs
    assert all(c.bbox[2] - c.bbox[0] == 35 for c in split)


def test_o15_bounce_polyline_matches_the_renderer() -> None:
    points, walls = layout.o15_bounce_polyline(O15_PARAMETERS)
    assert len(points) == 7
    assert np.allclose(points[1:], O15_MANIFEST_BOUNCES, atol=1e-3)
    assert walls == ["top", "left", "bottom", "top", "bottom", "top"]
    assert np.allclose(points[-1], O15_PARAMETERS["objects"][0]["final_center"], atol=0.01)


def test_similarity_fit_recovers_scale_rotation_translation() -> None:
    rng = np.random.default_rng(0)
    src = rng.uniform(0, 500, size=(9, 2))
    theta = np.radians(2.5)
    scale = 2.7
    rot = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
    dst = (src @ rot.T) * scale + np.array([300.0, 150.0])
    matrix, stats = layout.fit_similarity(src, dst)
    assert stats["scale"] == pytest.approx(scale, abs=1e-9)
    assert stats["rotation_deg"] == pytest.approx(2.5, abs=1e-9)
    assert stats["rms_px"] < 1e-8
    assert np.allclose(fitp.apply_affine(matrix, src), dst)


def test_tangent_angle_reads_the_first_segment() -> None:
    path = [[0.0, 0.0], [10.0, -10.0], [20.0, -20.0], [200.0, 0.0]]
    assert layout.tangent_angle(path, fraction=0.05) == pytest.approx(45.0)


def test_blob_end_outside_frame_is_detected() -> None:
    """O-15's provisional magnitude 350 sends the blob 374 px up from y=156: off the top."""
    inside, end = csvb.blob_end_in_frame(241.2, 156.0, 94.87, 350.0)
    assert not inside and end[1] < 0
    inside, end = csvb.blob_end_in_frame(103.0, 202.75, 0.0, 200.0)
    assert inside and end[0] == pytest.approx(103.0 + csvb.blob_travel_px(200.0))


def test_wrong_arm_carries_the_cause_caption_by_default(tmp_path: Path) -> None:
    item = items.get_item("O-24")
    layout = {
        "cause": {"projectile_xy": [103.0, 202.75], "angle_deg": 0.0, "magnitude": 200.0},
        "wrong_cause": {"projectile_xy": [775.5, 204.0], "angle_deg": 180.0, "magnitude": 200.0},
    }
    (tmp_path / "O-24").mkdir()
    (tmp_path / "O-24" / "layout.json").write_text(json.dumps(layout))
    rows = csvb.build_item(item, tmp_path)
    assert rows["wrong"]["caption"] == rows["cause"]["caption"] == item.caption
    assert rows["nocause"]["caption"] == item.caption
    rows = csvb.build_item(item, tmp_path, wrong_caption_variant=True)
    assert rows["wrong"]["caption"] == item.wrong_caption != item.caption


# --------------------------------------------------------------------------------------
# 2026-08-27 re-stagings: O-32/physics_ramp, G-21/theatre_curtain, G-21/lab_scanner
# --------------------------------------------------------------------------------------

# Where ccnf_plate_layout.py put each new CAUSE on 2026-08-27 (fitted px, y from top) and the
# angle it derived.  The registry magnitudes were chosen against exactly these numbers, so a
# magnitude edit that pushes a blob out of frame fails here without needing the plates.
RESTAGE_CAUSE_GEOMETRY: dict[str, tuple[tuple[float, float], float]] = {
    "O-32__physics_ramp": ((266.520, 310.204), 337.716),
    "G-21__theatre_curtain": ((415.605, 122.787), 270.0),
    "G-21__lab_scanner": ((413.317, 125.250), 270.0),
}
RESTAGE_FIT = {
    "O-32__physics_ramp": ("pad", [480, 480], [176, 0, 176, 0], None),
    "G-21__theatre_curtain": ("crop", [832, 832], None, [0, 3, 832, 483]),
    "G-21__lab_scanner": ("crop", [832, 832], None, [0, 3, 832, 483]),
}
# Words that would hand the model the answer instead of describing the plate and the impulse.
OUTCOME_WORDS = (
    "leaves the frame",
    "out of frame",
    "off screen",
    "comes to rest",
    "at rest",
    "far end",
    "top of the rail",
    "reaches",
    "ends up",
    "finally",
    "blocking",
    "hidden",
)


def test_restage_keys_extend_the_registry_without_renumbering() -> None:
    assert items.SMOKE_KEYS == ("O-24", "O-32", "G-21", "O-15")
    assert items.ITEM_KEYS == items.SMOKE_KEYS + items.RESTAGE_KEYS
    assert len(set(items.ITEM_KEYS)) == len(items.ITEM_KEYS)
    for key in items.SMOKE_KEYS:
        item = items.get_item(key)
        assert item.key == item.family == key
        assert item.input_dir == items.INPUT_ROOT / key
    for key in items.RESTAGE_KEYS:
        item = items.get_item(key)
        assert item.key == key == f"{item.family}__{item.variant}"
        assert item.family in items.SMOKE_KEYS
        assert item.input_dir == items.INPUT_ROOT / key
    # The bare family keys still resolve to the ORIGINAL smoke stagings, not the re-stagings.
    assert items.get_item("O-32").variant == "tabletop_raceway"
    assert items.get_item("G-21").variant == "warehouse_door"
    with pytest.raises(KeyError):
        items.get_item("O-32__no_such_plate")


def test_restage_items_declare_the_fit_they_were_built_with() -> None:
    for key, (mode, scaled, pad, crop) in RESTAGE_FIT.items():
        item = items.get_item(key)
        assert item.fit_mode == mode
        fit = fitp.compute_fit(
            item.family, item.variant, str(item.plate), item.plate_size, mode, item.crop_y0
        )
        assert fit.scaled_size == scaled
        assert fit.pad == pad
        assert fit.crop == crop


def test_restage_blobs_stay_inside_the_frame() -> None:
    """Every new CAUSE and WRONG blob ENDS inside 832x480 at its frozen magnitude."""
    for key, (xy, angle) in RESTAGE_CAUSE_GEOMETRY.items():
        item = items.get_item(key)
        for spec in (item.cause, item.wrong_cause):
            base = angle if spec.angle_rule != "fixed" else float(spec.angle_deg or 0.0)
            inside, end = csvb.blob_end_in_frame(
                xy[0], xy[1], (base + spec.angle_offset_deg) % 360.0, spec.magnitude
            )
            assert inside, f"{key} {spec.angle_rule} blob ends at {end}, outside 832x480"


def test_physics_ramp_magnitude_matches_the_ball_to_endpoint_chord() -> None:
    """322 delivers exactly the chord the ball must cover, and pad mode is what allows it.

    The rail tangent runs 22 deg below horizontal, so the blob's in-frame run is bounded by
    the BOTTOM edge.  In a width-fit crop the ball sits at fitted y~398 and that run is only
    ~216 px -- barely a third of the 608 px chord.  Pad mode lifts the ball to y~310 and
    shrinks the chord to ~351 px, which magnitude 322 delivers with the blob still inside.
    """
    xy, angle = RESTAGE_CAUSE_GEOMETRY["O-32__physics_ramp"]
    endpoint = (554.2, 108.3)  # layout.json expected.endpoint_xy, 2026-08-27
    chord = float(np.hypot(endpoint[0] - xy[0], endpoint[1] - xy[1]))
    cause = items.get_item("O-32__physics_ramp").cause
    assert csvb.blob_travel_px(cause.magnitude) == pytest.approx(chord, abs=2.0)
    assert csvb.blob_end_in_frame(xy[0], xy[1], angle, cause.magnitude)[0]
    # The rejected width-fit crop: same ball, same angle, 608 px chord, blob off the bottom.
    crop_xy = (157.4, 398.1)
    crop_chord = float(np.hypot(653.0 - crop_xy[0], 46.0 - crop_xy[1]))
    assert crop_chord > 600
    assert not csvb.blob_end_in_frame(crop_xy[0], crop_xy[1], angle, cause.magnitude)[0]


def test_g21_restage_wrong_is_sideways_because_up_would_change_the_magnitude() -> None:
    """From an occluder at fitted y~123 only a magnitude <= 52 keeps an UPWARD blob in frame.

    warehouse_door's +90 WRONG would therefore have to be ~6x weaker than its CAUSE here,
    confounding direction with magnitude; a sideways push does not.
    """
    for key in ("G-21__theatre_curtain", "G-21__lab_scanner"):
        xy, _ = RESTAGE_CAUSE_GEOMETRY[key]
        item = items.get_item(key)
        assert not csvb.blob_end_in_frame(xy[0], xy[1], 90.0, item.cause.magnitude)[0]
        assert not csvb.blob_end_in_frame(xy[0], xy[1], 90.0, 60.0)[0]
        assert item.wrong_cause.angle_deg == 0.0
        assert item.wrong_cause.magnitude == item.cause.magnitude
        assert csvb.blob_end_in_frame(xy[0], xy[1], 0.0, item.wrong_cause.magnitude)[0]


def test_restage_occluders_keep_the_name_the_gate_presets_expect() -> None:
    """gate_ccnf.ABSTRACT_PRESETS keys the G-21 twin mask on the object name ``door``."""
    for key in ("G-21__theatre_curtain", "G-21__lab_scanner"):
        item = items.get_item(key)
        occluders = [d for d in item.detectors if d.role == "occluder"]
        assert [d.name for d in occluders] == ["door"]
        assert item.cause.target == item.wrong_cause.target == "door"
    ramp = items.get_item("O-32__physics_ramp")
    assert sorted(d.name for d in ramp.detectors) == ["ball", "track"]


def test_restage_captions_describe_the_scene_and_the_push_only() -> None:
    for key in items.RESTAGE_KEYS:
        item = items.get_item(key)
        for caption in (item.caption, item.wrong_caption):
            lowered = caption.lower()
            for word in OUTCOME_WORDS:
                assert word not in lowered, f"{key} caption leaks the outcome: {word!r}"
        assert item.caption != item.wrong_caption


def test_luma_window_separates_both_occluders_from_their_own_ground() -> None:
    """The one window finds a V~25 curtain on a V~2 stage AND a V~58 bar on a V~230 ground."""
    lo, hi = items._LUMA_OCCLUDER.lo, items._LUMA_OCCLUDER.hi
    assert lo[1] == 0, "a saturation floor would make gate_ccnf re-split this as the red wrap"
    for ground, occluder in ((2, 25), (230, 58)):
        frame = np.full((480, 832, 3), ground, dtype=np.uint8)
        frame[40:200, 100:700] = occluder
        spec = items.DetectorSpec(
            "door", "occluder", (items._LUMA_OCCLUDER,), min_area=20000, region=(0, 0, 1, 0.52)
        )
        comps, _ = layout.find_components(frame, spec)
        assert len(comps) == 1
        assert comps[0].bbox == [100, 40, 700, 200]
    assert lo[2] > 4 and hi[2] > 60
