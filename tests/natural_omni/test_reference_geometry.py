"""Behavioral tests for the optional selector geometry veto, without API calls."""

import hashlib

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from scripts.natural_omni import reference_geometry as geometry

BLUE = (0, 0, 250)
COLORS = ((250, 0, 0), (0, 250, 0), BLUE)
BOX = {
    "x": 280,
    "y": 0,
    "width": 720,
    "height": 720,
    "canvas_width": 1280,
    "canvas_height": 720,
    "source_width": 1024,
    "source_height": 1024,
}


def symbols(*, candidates=3, multicolor=False, top_y=256, big_scale=1, blue=BLUE):
    image = Image.new("RGB", (1024, 1024), "white")
    draw = ImageDraw.Draw(image)
    sizes = [20, 40, round(60 * big_scale)]
    for index, size in enumerate(sizes):
        x, y = 256 * (index + 1), top_y
        color = COLORS[index] if multicolor else blue
        draw.polygon(
            [(x, y - size // 2), (x - size // 2, y + size // 2), (x + size // 2, y + size // 2)],
            fill=color,
        )
    for index in range(candidates):
        x, y = round(1024 * (index + 1) / (candidates + 1)), 768
        color = COLORS[index % 3] if multicolor else blue
        size = [60, 80, 60, 40][index]
        if index == 0:
            draw.ellipse((x - size // 2, y - size // 2, x + size // 2, y + size // 2), fill=color)
        else:
            draw.polygon(
                [
                    (x, y - size // 2),
                    (x - size // 2, y + size // 2),
                    (x + size // 2, y + size // 2),
                ],
                fill=color,
            )
    return image


def canvas(image):
    natural = Image.new("RGB", (1280, 720), "black")
    natural.paste(image.resize((720, 720), Image.Resampling.LANCZOS), (280, 0))
    return natural


def setup_case(tmp_path, source=None, reference=None, family="G-131"):
    source = source if source is not None else symbols()
    reference = reference if reference is not None else canvas(source)
    video = tmp_path / "native.mkv"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"FFV1"), 30, source.size)
    assert writer.isOpened()
    writer.write(cv2.cvtColor(np.asarray(source), cv2.COLOR_RGB2BGR))
    writer.release()
    reference_path = tmp_path / "reference.png"
    reference.save(reference_path)
    item = {
        "family": family,
        "sample": "fixture",
        "source_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
        "box": dict(BOX),
    }
    reference_hash = hashlib.sha256(reference_path.read_bytes()).hexdigest()
    return video, reference_path, item, reference_hash


def measure(case):
    video, reference, item, digest = case
    return geometry.measure(video, reference, item, reference_sha256=digest)


@pytest.mark.parametrize(
    "family,candidates,multicolor", [("G-131", 3, False), ("G-131", 4, True), ("G-134", 3, True)]
)
def test_native_layout_is_invariant_to_resize_and_authoritative_padding(
    tmp_path, family, candidates, multicolor
):
    result = measure(
        setup_case(
            tmp_path, source=symbols(candidates=candidates, multicolor=multicolor), family=family
        )
    )
    assert result["status"] == "within_tolerance"
    assert result["source_eligible"] and result["confident"]
    assert len(result["matches"]) == 3 + candidates
    assert "no realism" in result["scope"]
    assert result["correction"] == ""


def test_observed_bakery_error_vetoes_shifted_row_and_enlarged_triangle(tmp_path):
    # Reproduces the measured geometry of the bad G-131/00003 reference without
    # depending on a generated user asset or any external API.
    result = measure(setup_case(tmp_path, reference=canvas(symbols(top_y=574, big_scale=1.84))))
    assert result["status"] == "fail"
    assert result["failed_object_ids"] == ["sequence-1", "sequence-2", "sequence-3"]
    assert result["matches"][0]["center_delta"][1] == pytest.approx(0.31, abs=0.002)
    assert result["matches"][2]["size_ratio"][0] > 1.75
    assert result["matches"][2]["size_outside_tolerance"]
    assert not any(row["position_outside_tolerance"] for row in result["matches"][3:])
    assert "orthographic overhead" in result["correction"]
    assert "unused native image areas" in result["correction"]
    assert "(0.2500, 0.2500)" in result["correction"]


def test_blue_material_hue_shift_does_not_invent_a_geometry_error(tmp_path):
    reference = canvas(symbols(blue=(15, 110, 180)))
    result = measure(setup_case(tmp_path, reference=reference))
    assert result["status"] == "within_tolerance"


def test_extra_same_color_background_detail_requires_abstention(tmp_path):
    reference = canvas(symbols())
    ImageDraw.Draw(reference).rectangle((310, 40, 325, 55), fill=BLUE)
    result = measure(setup_case(tmp_path, reference=reference))
    assert result["status"] == "abstain"
    assert result["source_eligible"]
    assert result["abstention_stage"] == "reference_geometry"
    assert not result["confident"]
    assert "Set sequence-1" in result["correction"]


def test_desaturated_object_is_not_ignored_or_marked_as_passing(tmp_path):
    reference = canvas(symbols(blue=(140, 160, 190)))
    result = measure(setup_case(tmp_path, reference=reference))
    assert result["status"] == "abstain"
    assert result["source_eligible"]


def test_threshold_sensitive_colored_fringe_abstains(tmp_path):
    reference = canvas(symbols())
    draw = ImageDraw.Draw(reference)
    # A low-saturation extension merges with a candidate at low thresholds but
    # disappears at high thresholds, so its measured width is not trustworthy.
    draw.rectangle((425, 532, 448, 548), fill=(140, 170, 220))
    result = measure(setup_case(tmp_path, reference=reference))
    assert result["status"] == "abstain"
    assert result["source_eligible"]


def test_color_correspondence_ambiguity_abstains(tmp_path):
    source = symbols(multicolor=True)
    reference = canvas(symbols())
    result = measure(setup_case(tmp_path, source=source, reference=reference))
    assert result["status"] == "abstain"
    assert "color-preserving" in result["reason"]


@pytest.mark.parametrize("change", ["source_pin", "reference_pin", "canvas", "unsupported"])
def test_fail_closed_pinning_canvas_and_family_scope(tmp_path, change):
    video, reference, item, digest = setup_case(tmp_path)
    if change == "source_pin":
        item["source_sha256"] = "wrong"
    elif change == "reference_pin":
        digest = "wrong"
    elif change == "canvas":
        item["box"]["canvas_width"] = 1024
    else:
        item["family"] = "G-999"
    result = geometry.measure(video, reference, item, reference_sha256=digest)
    assert result["status"] == "abstain"
    assert not result["confident"]
    if change in ("source_pin", "reference_pin", "unsupported"):
        assert not result["source_eligible"]


def test_supported_family_with_nonflat_native_source_is_ineligible(tmp_path):
    source = symbols()
    ImageDraw.Draw(source).rectangle((0, 0, 1023, 200), fill=(80, 70, 60))
    result = measure(setup_case(tmp_path, source=source))
    assert result["status"] == "abstain"
    assert not result["source_eligible"]
    assert result["abstention_stage"] == "source_geometry"


def test_unsupported_source_color_is_not_treated_as_codec_noise(tmp_path):
    source = symbols()
    ImageDraw.Draw(source).rectangle((50, 50, 70, 70), fill=(250, 140, 0))
    result = measure(setup_case(tmp_path, source=source))
    assert result["status"] == "abstain"
    assert not result["source_eligible"]
    assert "unsupported foreground colors" in result["reason"]


def test_source_layout_is_available_before_reference_and_retains_neutral_props(tmp_path):
    video, reference, item, _ = setup_case(tmp_path)
    reference.unlink()
    item["natural_domain"] = {
        "background_details": ["a pastry display case", "folded bakery boxes", "a cooling rack"]
    }
    result = geometry.source_layout(video, item)
    assert result["source_eligible"]
    assert len(result["source_objects"]) == 6
    assert "(0.2500, 0.2500)" in result["correction"]
    assert "neutral cream, gray and brown" in result["correction"]
    assert "a pastry display case, folded bakery boxes, a cooling rack" in result["correction"]
    item["source_sha256"] = "wrong"
    assert not geometry.source_layout(video, item)["source_eligible"]
