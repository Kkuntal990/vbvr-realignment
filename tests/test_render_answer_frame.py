"""Synthetic-fixture checks for the answer-frame renderer.

The real ``outputs/natural-alt/input`` items may not exist when this runs, so every family
reuses the synthetic 832x480 plate + ``layout.json`` + ``fit.json`` fixtures already built
for the gate tests (``tests/test_gate_ccnf``).  The claims exercised here are the ones the
endpoint-conditioning route depends on:

* the rendered frame really shows the answer (ball at the endpoint, dominoes flat, occluder
  gone) and leaves everything else where the plate had it;
* the same gate that will judge generated clips reads it as the answer (G3 PASS when the
  frame is substituted into the tail of a correct clip);
* the construction record names the crops, transforms and inpaint/fill regions used;
* rendering is deterministic and the CLI writes both files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import ccnf_make_natural_controls as make  # noqa: E402
import gate_ccnf as gate  # noqa: E402
import render_answer_frame as answer  # noqa: E402

from tests.test_gate_ccnf import (  # noqa: E402
    DOMINO_BOXES,
    DOOR_BOX,
    G21_OBJECTS,
    N_FRAMES,
    O15_POINTS,
    O32_PATH,
    make_item,
)

FAMILIES = ("O-24", "O-32", "G-21", "O-15")


# ---------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------


def item(tmp_path: Path, family: str) -> Path:
    """A synthetic item directory with a natural positive control already built."""
    input_dir = make_item(tmp_path, family)
    make.build_positive(input_dir, N_FRAMES, force=True)
    return input_dir


def object_mask(frame: np.ndarray, input_dir: Path, name: str) -> np.ndarray:
    """Colour mask of one layout object over a whole frame."""
    inputs = gate.load_inputs(input_dir)
    obj = inputs.object(name)
    assert obj is not None
    return gate.object_mask(frame, obj, inputs.family, abstract=False)


def centroid(mask: np.ndarray) -> tuple[float, float]:
    ys, xs = np.nonzero(mask)
    assert xs.size, "empty mask has no centroid"
    return float(xs.mean()), float(ys.mean())


# ---------------------------------------------------------------------------------------
# The frame shows the answer
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("family", FAMILIES)
def test_answer_frame_is_the_control_builders_last_frame(tmp_path: Path, family: str) -> None:
    """Reuse claim: the frame is exactly ``build_frames(...)[-1]``, not a second recipe."""
    input_dir = item(tmp_path, family)
    inputs = gate.load_inputs(input_dir)
    expected, _ = make.build_frames(inputs, make.NUM_FRAMES)
    built = answer.build_answer_frame(input_dir)
    assert np.array_equal(built.image, expected[-1])


@pytest.mark.parametrize("family", FAMILIES)
def test_answer_frame_is_a_fitted_still_image(tmp_path: Path, family: str) -> None:
    input_dir = item(tmp_path, family)
    image = answer.render_answer_frame(input_dir)
    assert isinstance(image, Image.Image)
    assert image.size == (gate.TARGET_WIDTH, gate.TARGET_HEIGHT)
    assert image.mode == "RGB"


@pytest.mark.parametrize("family", ("O-32", "O-15"))
def test_ball_moves_from_start_to_endpoint(tmp_path: Path, family: str) -> None:
    """The projectile is at ``expected.endpoint_xy`` and no longer where the plate had it."""
    input_dir = item(tmp_path, family)
    inputs = gate.load_inputs(input_dir)
    frame = answer.build_answer_frame(input_dir).image
    endpoint = np.asarray(inputs.expected["endpoint_xy"], dtype=np.float64)
    radius = float(
        inputs.expected.get("ball_radius_fitted_px") or gate.object_radius(inputs.object("ball"))
    )

    after = object_mask(frame, input_dir, "ball")
    assert np.linalg.norm(np.asarray(centroid(after)) - endpoint) <= 2.0

    start = np.asarray(inputs.object("ball")["centroid"], dtype=np.float64)
    start_disc = gate._rect_mask(frame.shape[:2], inputs.object("ball")["bbox"])
    before = object_mask(inputs.plate, input_dir, "ball")
    assert before[start_disc].any(), "fixture should put the ball at its layout bbox"
    if np.linalg.norm(start - endpoint) > 4.0 * radius:
        assert not after[start_disc].any(), "the start position was not vacated"


def test_o24_fallen_dominoes_are_flat_and_the_rest_untouched(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "O-24")
    inputs = gate.load_inputs(input_dir)
    frame = answer.build_answer_frame(input_dir).image
    for index in inputs.expected["fallen"]:
        box = DOMINO_BOXES[index - 1]
        mask = object_mask(frame, input_dir, f"domino_{index}")
        window = gate._rect_mask(frame.shape[:2], box, grow=160)
        comp, _ = gate.largest_component(mask & window, 200)
        assert comp is not None, f"domino {index} vanished"
        x0, y0, x1, y1 = comp["bbox"]
        assert (x1 - x0) > (y1 - y0), f"domino {index} is not lying flat"
    for index in inputs.expected["standing"]:
        box = DOMINO_BOXES[index - 1]
        crop = (slice(box[1], box[3]), slice(box[0], box[2]))
        assert np.array_equal(frame[crop], inputs.plate[crop])


@pytest.mark.parametrize("family", ("G-21",))
def test_g21_occluder_is_gone_and_objects_are_untouched(tmp_path: Path, family: str) -> None:
    input_dir = item(tmp_path, family)
    inputs = gate.load_inputs(input_dir)
    frame = answer.build_answer_frame(input_dir).image
    door_mask = object_mask(frame, input_dir, "door")
    before = object_mask(inputs.plate, input_dir, "door")
    assert before.sum() > 1000, "fixture should show the occluder on the plate"
    assert door_mask.sum() < 0.02 * before.sum(), "the occluder is still visible"
    for name, box in G21_OBJECTS.items():
        crop = (slice(box[1], box[3]), slice(box[0], box[2]))
        assert np.array_equal(frame[crop], inputs.plate[crop]), f"{name} was disturbed"


# ---------------------------------------------------------------------------------------
# The gate reads it as the answer
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("family", FAMILIES)
def test_self_check_passes_on_the_positive_tail(tmp_path: Path, family: str) -> None:
    """The decisive claim: G3 accepts a correct clip whose tail is our answer frame."""
    input_dir = item(tmp_path, family)
    frame = answer.build_answer_frame(input_dir)
    report = answer.self_check(input_dir, frame.image, n_frames=N_FRAMES)
    assert report["verdict"] == "PASS", report["positive_tail"]["G3"]["reason"]
    assert report["positive_tail"]["G3"]["status"] == gate.PASS
    assert report["positive_tail"]["G4"]["status"] in (gate.PASS, gate.SKIPPED)


def test_self_check_reports_no_positive_when_the_control_is_missing(tmp_path: Path) -> None:
    input_dir = make_item(tmp_path, "G-21")
    (input_dir / "controls" / make.POSITIVE_NAME).unlink(missing_ok=True)
    frame = answer.build_answer_frame(input_dir)
    report = answer.self_check(input_dir, frame.image, n_frames=N_FRAMES)
    assert report["verdict"] == "NO_POSITIVE"
    assert "positive_tail" not in report


def test_degenerate_check_passes_for_the_family_with_no_dynamic_assertion(
    tmp_path: Path,
) -> None:
    """G-21's G3 is pure final state, so ``[plate]*n + [answer]`` must pass outright."""
    input_dir = item(tmp_path, "G-21")
    frame = answer.build_answer_frame(input_dir)
    report = answer.self_check(input_dir, frame.image, n_frames=N_FRAMES)
    assert report["dynamic_g3_assertions"] == []
    assert report["degenerate"]["G3"]["status"] == gate.PASS


@pytest.mark.parametrize("family", ("O-24", "O-32", "O-15"))
def test_degenerate_check_is_bounded_by_the_dynamic_assertions(tmp_path: Path, family: str) -> None:
    """A still image cannot carry fall order / rest / reflection order -- record that."""
    input_dir = item(tmp_path, family)
    frame = answer.build_answer_frame(input_dir)
    report = answer.self_check(input_dir, frame.image, n_frames=N_FRAMES)
    assert report["dynamic_g3_assertions"], "this family should declare a dynamic assertion"


def test_a_wrong_answer_frame_is_rejected(tmp_path: Path) -> None:
    """The self-check must be able to fail: move the ball 200 px off the endpoint."""
    input_dir = item(tmp_path, "O-32")
    inputs = gate.load_inputs(input_dir)
    frame = answer.build_answer_frame(input_dir).image.copy()
    ball = inputs.object("ball")
    radius = gate.object_radius(ball)
    end = np.asarray(inputs.expected["endpoint_xy"], dtype=np.float64)
    disc = make.circle_mask(frame.shape[:2], end, radius + 2)
    patch = frame.copy()
    frame[disc] = make.inpaint(patch, disc)[disc]
    cv2.circle(frame, (int(end[0]) - 200, int(end[1]) + 60), int(radius), (30, 30, 210), -1)
    report = answer.self_check(input_dir, frame, n_frames=N_FRAMES)
    assert report["verdict"] == "FAIL"
    assert "endpoint" in report["positive_tail"]["G3"]["reason"]


# ---------------------------------------------------------------------------------------
# Provenance record
# ---------------------------------------------------------------------------------------


def test_o24_construction_records_pivots_and_inpaints(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "O-24")
    record = answer.construction_record(gate.load_inputs(input_dir))
    assert [c["name"] for c in record["source_crops"]] == ["domino_1", "domino_2"]
    for transform, index in zip(record["transforms"], (1, 2)):
        x0, y0, x1, y1 = DOMINO_BOXES[index - 1]
        assert transform["kind"] == "rotate"
        assert transform["pivot_xy"] == [float(x1), float(y1)]
        assert transform["angle_deg"] == pytest.approx(-make.FALL_END_ANGLE_DEG)
    assert [r["name"] for r in record["inpaint_regions"]] == ["domino_1", "domino_2"]
    assert record["untouched"] == [f"domino_{i}" for i in range(3, 9)]


def test_g21_construction_records_the_door_travel_and_fill(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "G-21")
    record = answer.construction_record(gate.load_inputs(input_dir))
    transform = record["transforms"][0]
    assert transform["kind"] == "translate"
    assert transform["delta_xy"] == [0.0, float(gate.TARGET_HEIGHT - DOOR_BOX[1])]
    fill = record["fill_regions"][0]
    assert fill["kind"] == "tile_fill"
    assert fill["region_bbox"] == [float(v) for v in DOOR_BOX]
    assert sorted(record["untouched"]) == sorted(G21_OBJECTS)
    assert record["inpaint_regions"] == []


@pytest.mark.parametrize(
    ("family", "path"),
    (("O-32", O32_PATH), ("O-15", O15_POINTS)),
)
def test_ball_construction_records_the_translation(
    tmp_path: Path, family: str, path: list[list[float]]
) -> None:
    input_dir = item(tmp_path, family)
    record = answer.construction_record(gate.load_inputs(input_dir))
    crop = record["source_crops"][0]
    assert crop["kind"] == "circle"
    transform = record["transforms"][0]
    assert transform["kind"] == "translate"
    assert transform["to_xy"] == pytest.approx(path[-1])
    assert record["path_end_vs_declared_endpoint_px"] == pytest.approx(0.0, abs=1e-6)
    assert record["inpaint_regions"][0]["kind"] == "circle"


def test_unknown_family_has_no_construction(tmp_path: Path) -> None:
    input_dir = make_item(tmp_path, "O-32")
    layout = json.loads((input_dir / "layout.json").read_text())
    layout["family"] = "G-999"
    (input_dir / "layout.json").write_text(json.dumps(layout))
    with pytest.raises(ValueError, match="G-999"):
        answer.build_answer_frame(input_dir)


# ---------------------------------------------------------------------------------------
# Disk + CLI
# ---------------------------------------------------------------------------------------


def test_write_answer_frame_writes_png_and_json(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "O-15")
    record = answer.write_answer_frame(input_dir, n_frames=N_FRAMES)
    png = input_dir / answer.PNG_NAME
    meta = json.loads((input_dir / answer.JSON_NAME).read_text())
    assert png.exists()
    assert cv2.imread(str(png)).shape == (gate.TARGET_HEIGHT, gate.TARGET_WIDTH, 3)
    assert meta["schema"] == answer.SCHEMA
    assert meta["family"] == "O-15"
    assert meta["sha256"] == record.sha256
    assert meta["builder"] == answer.BUILDER
    assert meta["self_check"]["verdict"] == "PASS"
    assert meta["construction"]["source_crops"]


def test_rendering_is_deterministic(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "O-32")
    first = answer.build_answer_frame(input_dir).image
    second = answer.build_answer_frame(input_dir).image
    assert np.array_equal(first, second)


def test_cli_renders_selected_keys(tmp_path: Path) -> None:
    root = tmp_path / "input"
    root.mkdir()
    for family in ("O-32", "G-21"):
        item(root, family)
    report = tmp_path / "report.json"
    code = answer.main(
        [
            "--input-root",
            str(root),
            "--key",
            "O-32",
            "--frames",
            str(N_FRAMES),
            "--report",
            str(report),
        ]
    )
    assert code == 0
    assert (root / "O-32" / answer.PNG_NAME).exists()
    assert not (root / "G-21" / answer.PNG_NAME).exists()
    items = json.loads(report.read_text())["items"]
    assert [i["key"] for i in items] == ["O-32"]


def test_cli_out_override_requires_a_single_key(tmp_path: Path) -> None:
    root = tmp_path / "input"
    root.mkdir()
    for family in ("O-32", "G-21"):
        item(root, family)
    assert answer.main(["--input-root", str(root), "--out", str(tmp_path / "x.png")]) == 1


def test_cli_out_override_writes_where_asked(tmp_path: Path) -> None:
    root = tmp_path / "input"
    root.mkdir()
    item(root, "G-21")
    out = tmp_path / "elsewhere" / "frame.png"
    assert answer.main(["--input-root", str(root), "--key", "G-21", "--out", str(out)]) == 0
    assert out.exists()
    assert (out.parent / answer.JSON_NAME).exists()


# ---------------------------------------------------------------------------------------
# Fill modes
# ---------------------------------------------------------------------------------------


def _shadow_plate(input_dir: Path) -> None:
    """Paint a shadow ramp into the 24 rows under the occluder, as the real plates have."""
    plate = cv2.imread(str(input_dir / "images" / "plate.png"))
    x0, y0, x1, y1 = DOOR_BOX
    for k in range(24):
        plate[y1 + k, x0:x1] = np.clip(
            plate[y1 + k, x0:x1].astype(np.int32) - (150 - 6 * k), 0, 255
        ).astype(np.uint8)
    cv2.imwrite(str(input_dir / "images" / "plate.png"), plate)


def test_control_fill_mode_is_the_default_and_unchanged(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "G-21")
    default = answer.build_answer_frame(input_dir)
    explicit = answer.build_answer_frame(input_dir, fill_mode="control")
    assert default.fill_mode == "control"
    assert np.array_equal(default.image, explicit.image)
    assert "clean_band_fill" not in default.construction


def test_clean_band_fill_skips_the_shadow_ramp(tmp_path: Path) -> None:
    """The chosen band must sit below the ramp and repaint only the occluder footprint."""
    input_dir = item(tmp_path, "G-21")
    _shadow_plate(input_dir)
    control = answer.build_answer_frame(input_dir, fill_mode="control")
    clean = answer.build_answer_frame(input_dir, fill_mode="clean_band")
    record = clean.construction["clean_band_fill"]
    assert record["applied"] is True
    assert record["band_offset_px"] >= 24, "the band still overlaps the shadow ramp"
    assert record["band_flatness"] < record["band_flatness_at_offset_0"]
    assert not np.array_equal(clean.image, control.image)
    x0, y0, x1, y1 = DOOR_BOX
    outside = np.ones(clean.image.shape[:2], dtype=bool)
    outside[y0:y1, x0:x1] = False
    assert np.array_equal(clean.image[outside], control.image[outside])


def test_clean_band_fill_still_passes_the_self_check(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "G-21")
    _shadow_plate(input_dir)
    frame = answer.build_answer_frame(input_dir, fill_mode="clean_band")
    report = answer.self_check(input_dir, frame.image, n_frames=N_FRAMES)
    assert report["verdict"] == "PASS", report["positive_tail"]["G3"]["reason"]


@pytest.mark.parametrize("family", ("O-24", "O-32", "O-15"))
def test_clean_band_fill_is_a_no_op_off_g21(tmp_path: Path, family: str) -> None:
    input_dir = item(tmp_path, family)
    control = answer.build_answer_frame(input_dir, fill_mode="control")
    clean = answer.build_answer_frame(input_dir, fill_mode="clean_band")
    assert clean.construction["clean_band_fill"]["applied"] is False
    assert np.array_equal(clean.image, control.image)


def test_unknown_fill_mode_is_refused(tmp_path: Path) -> None:
    input_dir = item(tmp_path, "G-21")
    with pytest.raises(ValueError, match="fill_mode"):
        answer.build_answer_frame(input_dir, fill_mode="magic")


def test_cli_records_the_fill_mode(tmp_path: Path) -> None:
    root = tmp_path / "input"
    root.mkdir()
    item(root, "G-21")
    _shadow_plate(root / "G-21")
    assert (
        answer.main(["--input-root", str(root), "--key", "G-21", "--fill-mode", "clean_band"]) == 0
    )
    meta = json.loads((root / "G-21" / answer.JSON_NAME).read_text())
    assert meta["fill_mode"] == "clean_band"
    assert meta["construction"]["clean_band_fill"]["applied"] is True
