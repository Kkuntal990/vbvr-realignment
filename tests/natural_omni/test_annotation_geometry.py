"""Conservative geometric evidence, independent of Google scores and task counts."""

import cv2
import numpy as np
import pytest

from scripts.natural_omni import annotation_geometry as geometry
from scripts.natural_omni.client import sha256, write_json


def frames(radius=60, thickness=6, center=(360, 540)):
    opening = np.full((720, 720, 3), 235, np.uint8)
    ending = opening.copy()
    cv2.circle(ending, center, radius, (10, 10, 235), thickness, cv2.LINE_AA)
    return opening, ending


def measurement():
    return {"center_native_px": [360, 540], "final_bbox_native_px": [297, 477, 127, 127]}


@pytest.mark.parametrize("radius,thickness", [(79, 18), (60, 18)])
def test_confident_oversized_or_thick_ring_is_a_major_veto(radius, thickness):
    value = geometry.compare_frames(*frames(), *frames(radius, thickness), measurement())
    assert value["status"] == "fail"
    assert value["confident"]
    assert all(issue["severity"] == "major" for issue in value["issues"])
    assert any("thickness" in issue["observation"] for issue in value["issues"])


def test_small_raster_and_band_differences_have_no_extra_veto():
    value = geometry.compare_frames(*frames(), *frames(61, 8), measurement())
    assert value["status"] == "within_tolerance"
    assert value["issues"] == []
    assert "automated_acceptance" not in value


def test_confident_ring_translation_is_measured_without_registering_away_error():
    value = geometry.compare_frames(*frames(), *frames(center=(378, 540)), measurement())
    assert value["status"] == "fail"
    assert any("center" in issue["observation"] for issue in value["issues"])


@pytest.mark.parametrize("ambiguity", ["filled_disk", "broken_arc", "extra_component", "no_change"])
def test_ambiguous_pixels_abstain_instead_of_inventing_pass(ambiguity):
    first, last = frames()
    if ambiguity == "filled_disk":
        cv2.circle(last, (360, 540), 60, (10, 10, 235), -1)
    elif ambiguity == "broken_arc":
        last[535:546, 290:310] = first[535:546, 290:310]
    elif ambiguity == "extra_component":
        cv2.circle(last, (448, 540), 5, (10, 10, 235), -1)
    else:
        first = last.copy()
    with pytest.raises(geometry.Abstain):
        geometry.compare_frames(*frames(), first, last, measurement())


def test_family_and_unvetted_source_abstentions_are_explicit(tmp_path):
    result = geometry.measure(tmp_path, {"family": "G-158"}, tmp_path / "absent.mp4")
    assert result["status"] == "abstain" and not result["source_eligible"]
    result = geometry.measure(
        tmp_path, {"family": "G-131", "sample": "00000"}, tmp_path / "absent.mp4"
    )
    assert result["status"] == "abstain" and "vetted" in result["reason"]


def test_corrupted_measurement_pin_is_a_hard_error(tmp_path):
    artifact = tmp_path / "measurement.json"
    measured = {
        "version": "native-static-annotation-v3",
        "kind": "expanding_red_answer_ring",
        "status": "measured",
        "static_outside_annotation_at_tolerance": True,
    }
    write_json(artifact, measured)
    write_json(
        tmp_path / "inputs/G-131/00000/recovered-geometry.json",
        {
            "static_annotation_measurement": measured,
            "measurement_artifact": "measurement.json",
            "measurement_sha256": sha256(artifact),
        },
    )
    write_json(artifact, {**measured, "changed": True})
    with pytest.raises(ValueError, match="Pinned source-ring measurement changed"):
        geometry.measure(tmp_path, {"family": "G-131", "sample": "00000"}, tmp_path / "video.mp4")


def test_policy_identity_pins_actual_tolerances_and_implementation(monkeypatch):
    before = geometry.policy_identity()
    monkeypatch.setitem(geometry.POLICY, "extent_relative_tolerance", 0.2)
    after = geometry.policy_identity()
    assert before["policy_sha256"] != after["policy_sha256"]
    assert before["implementation_sha256"] == after["implementation_sha256"]
