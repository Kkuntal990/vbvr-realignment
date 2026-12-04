"""Acceptance cannot be rescued by aesthetics or by the desired color elsewhere."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("cv2")
pytest.importorskip("skimage")

from think_gen.verification.__main__ import load_items
from think_gen.verification.core import (
    GATES,
    QUALITIES,
    ball_endpoint,
    check,
    color_measurement,
    refracted_angle,
    validate_judgment,
    validate_observation,
    verdict,
)
from think_gen.verification.judge import sanitize
from think_gen.verification.states import inventory_checks, validate_inventory


def valid_evidence() -> tuple[dict, dict]:
    """Build a complete independent acceptance case."""
    gates = {k: check("PASS", "Observed", times=[0.0]) for k in ("file", "provenance", *GATES)}
    quality = {k: {"score": 5, "reason": "Clear"} for k in QUALITIES}
    return gates, quality


def test_quality_cannot_rescue_wrong_answer() -> None:
    gates, quality = valid_evidence()
    gates["final"] = check("FAIL", "Wrong destination", times=[5.0])
    assert verdict(gates, quality) == "FAIL"


def test_incomplete_observation_does_not_pass() -> None:
    gates, quality = valid_evidence()
    del gates["identity"]
    assert verdict(gates, quality) == "REVIEW"
    gates["identity"] = check("PASS", "Observed")
    quality["motion"]["score"] = None
    assert verdict(gates, quality) == "REVIEW"


def test_wrong_numeric_answer_vetoes_model_pass() -> None:
    gates, quality = valid_evidence()
    gates["final_color_numeric"] = check("FAIL", "Wrong measured color")
    assert verdict(gates, quality) == "FAIL"


def test_partial_quality_and_semantic_failure_are_separate() -> None:
    gates, quality = valid_evidence()
    assert verdict(gates, quality) == "PASS"
    quality["appearance"]["score"] = 3
    assert verdict(gates, quality) == "REVIEW"
    quality["appearance"]["score"] = 2
    assert verdict(gates, quality) == "FAIL"


def test_model_output_must_have_valid_evidence_times() -> None:
    gates, _ = valid_evidence()
    value = {"checks": {k: gates[k] for k in GATES}}
    value["checks"]["final"]["times"] = [float("nan")]
    with pytest.raises(ValueError, match="timestamps"):
        validate_judgment(value, 6.0)
    value["checks"]["final"]["times"] = []
    with pytest.raises(ValueError, match="timestamped"):
        validate_judgment(value, 6.0)
    value["checks"]["final"]["times"] = [6.5]
    with pytest.raises(ValueError, match="timestamps"):
        validate_judgment(value, 6.0)


def test_quality_schema_does_not_accept_boolean_as_rating() -> None:
    _, quality = valid_evidence()
    quality["clarity"]["score"] = True
    with pytest.raises(ValueError):
        validate_observation({"quality": quality})


def test_color_measurement_uses_object_not_matching_background() -> None:
    target = [0, 144, 161]
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    image[:] = target
    image[30:70, 30:70] = [210, 50, 30]
    result = color_measurement([image] * 3, [0.3, 0.3, 0.7, 0.7], target)
    assert result["status"] == "FAIL"
    # Same correct answer at a different location is evaluated when independently localized.
    result = color_measurement([image] * 3, [0.0, 0.0, 0.25, 0.25], target)
    assert result["status"] == "PASS"


def test_color_accepts_uniform_gray_and_abstains_on_ambiguous_region() -> None:
    image = np.full((100, 100, 3), 180, dtype=np.uint8)
    assert color_measurement([image] * 3, [0.2, 0.2, 0.8, 0.8], [180] * 3)["status"] == "PASS"
    image[50:] = [0, 0, 0]
    assert color_measurement([image] * 3, [0.2, 0.2, 0.8, 0.8], [180] * 3)["status"] == "REVIEW"


def test_late_color_reversal_is_not_averaged_away() -> None:
    good = np.full((80, 80, 3), [0, 144, 161], dtype=np.uint8)
    bad = np.full((80, 80, 3), [200, 70, 50], dtype=np.uint8)
    assert (
        color_measurement([good, good, bad], [0.1, 0.1, 0.9, 0.9], [0, 144, 161])["status"]
        == "REVIEW"
    )


def test_angle_rejects_wrong_direction_and_abstains_without_ray() -> None:
    import cv2

    image = np.full((300, 300, 3), 240, dtype=np.uint8)
    cv2.line(image, (150, 80), (164, 280), (255, 0, 0), 2)
    assert refracted_angle([image] * 3, [0.4, 0.25, 0.7, 0.99], 4.0)["status"] == "PASS"
    assert refracted_angle([image] * 3, [0.4, 0.25, 0.7, 0.99], 15.0)["status"] == "FAIL"
    image[:] = 240
    assert refracted_angle([image] * 3, [0.4, 0.25, 0.7, 0.99], 4.0)["status"] == "REVIEW"


def test_red_ray_measurement_excludes_warm_wood_background() -> None:
    import cv2

    image = np.full((300, 300, 3), [180, 110, 70], dtype=np.uint8)
    cv2.line(image, (150, 80), (178, 280), (255, 50, 50), 3)
    result = refracted_angle([image] * 3, [0.4, 0.25, 0.7, 0.99], 4.0)
    assert result["status"] == "FAIL"
    assert 7.5 < result["angles_degrees_from_downward_normal"][0] < 8.5


def test_family_comes_from_manifest_not_misnamed_gallery_video(tmp_path: Path) -> None:
    video = tmp_path / "053-O-17-example.mp4"
    video.touch()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"items": [{"id": "053", "family": "G-21", "video": video.name}]})
    )
    _, items = load_items(manifest)
    assert items[0]["family"] == "G-21"
    assert items[0]["video"] == str(video)


def test_request_cache_contains_media_hashes_not_payloads() -> None:
    assert sanitize({"type": "image", "data": "YWJj"}) == {
        "type": "image",
        "bytes": 3,
        "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    }


def test_ball_endpoint_preserves_xy_convention_and_letterboxing() -> None:
    import cv2

    image = np.zeros((512, 900, 3), np.uint8)
    image[:, 194:706] = 240
    cv2.circle(image, (194 + 188, 45), 15, (0, 128, 0), -1)
    parameters = {"objects": [{"final_center": [376, 90], "radius": 30}]}
    result = ball_endpoint([image] * 3, parameters)
    assert result["status"] == "PASS"
    # A different green object cannot be silently selected to fit the expected answer.
    cv2.circle(image, (194 + 350, 350), 15, (0, 128, 0), -1)
    assert ball_endpoint([image] * 3, parameters)["status"] == "REVIEW"


def test_ball_endpoint_detects_large_shift() -> None:
    import cv2

    image = np.full((512, 512, 3), 240, np.uint8)
    cv2.circle(image, (300, 45), 15, (0, 128, 0), -1)
    parameters = {"objects": [{"final_center": [376, 90], "radius": 30}]}
    assert ball_endpoint([image] * 3, parameters)["status"] == "FAIL"


def inventory_fixture(agents: int, rewards: int) -> dict:
    """An image inventory independent of the reference-comparison narrative."""

    def entity(role: str) -> dict:
        return {"role": role, "description": role, "color": "white", "bbox": [0.1, 0.1, 0.2, 0.2]}

    return {
        "opening": {
            "exhaustive": True,
            "entities": [entity("agent") for _ in range(agents)]
            + [entity("reward") for _ in range(rewards)],
            "agent_goal_relation": "off_goal",
        },
        "last": {
            "exhaustive": True,
            "entities": [entity("agent")],
            "agent_goal_relation": "centered",
        },
    }


def test_false_reference_pass_cannot_override_independent_extra_objects() -> None:
    gates, quality = valid_evidence()
    states = validate_inventory(inventory_fixture(2, 7))
    gates.update(inventory_checks(states, "G-12", 5.9))
    assert verdict(gates, quality) == "FAIL"


def test_inventory_off_goal_and_unobservable_are_not_passes() -> None:
    value = inventory_fixture(1, 3)
    assert inventory_checks(value, "G-12", 5.9)["state_inventory"]["status"] == "PASS"
    value["last"]["agent_goal_relation"] = "off_goal"
    assert inventory_checks(value, "G-12", 5.9)["state_inventory"]["status"] == "FAIL"
    value["last"]["agent_goal_relation"] = "unobservable"
    assert inventory_checks(value, "G-12", 5.9)["state_inventory"]["status"] == "REVIEW"


def test_uncertain_missing_objects_do_not_become_false_rejections() -> None:
    value = inventory_fixture(1, 2)
    value["opening"]["exhaustive"] = False
    assert inventory_checks(value, "G-12", 5.9)["state_inventory"]["status"] == "REVIEW"
    value["opening"]["entities"][0]["bbox"][0] = float("nan")
    with pytest.raises(ValueError, match="Invalid observed entity"):
        validate_inventory(value)


def test_transient_api_failures_have_persistent_bounded_retries(
    tmp_path: Path, monkeypatch
) -> None:
    import io
    from urllib.error import HTTPError

    from think_gen.verification import judge

    calls = []

    class Unavailable:
        def open(self, request, timeout):
            calls.append(request)
            raise HTTPError(request.full_url, 503, "busy", {}, io.BytesIO(b"busy"))

    monkeypatch.setenv("GEMINI_API_KEY", "test-only-key")
    monkeypatch.setattr(judge, "build_opener", lambda *args: Unavailable())
    monkeypatch.setattr(judge, "sleep", lambda seconds: None)
    request = {"model": "test", "input": []}
    with pytest.raises(RuntimeError, match="HTTP 503"):
        judge.call(request, tmp_path)
    assert len(calls) == 3
    with pytest.raises(RuntimeError, match="exhausted"):
        judge.call(request, tmp_path)
    assert len(calls) == 3
    records = list(tmp_path.glob("*/attempt-*.json"))
    assert len(records) == 3
    assert all("test-only-key" not in p.read_text() for p in records)


def test_report_includes_quality_rejection_and_additional_gates(tmp_path: Path) -> None:
    import csv

    from think_gen.verification.__main__ import summarize

    gates, quality = valid_evidence()
    quality["temporal"] = {"score": 2, "reason": "Robot doubles in size"}
    gates["state_inventory"] = check("PASS", "One robot")
    gates["path_certificate"] = check("REVIEW", "No measured path")
    result = {
        "id": "001",
        "family": "G-12",
        "video": "clip.mp4",
        "verdict": "FAIL",
        "checks": gates,
        "quality": quality,
        "errors": [],
    }
    summarize(tmp_path, [result], [result], {})
    assert "Robot doubles in size" in (tmp_path / "report.md").read_text()
    with (tmp_path / "results.csv").open() as handle:
        row = next(csv.DictReader(handle))
    assert row["state_inventory"] == "PASS" and row["path_certificate"] == "REVIEW"


def test_judge_failure_does_not_suppress_available_local_measurement(
    tmp_path: Path, monkeypatch
) -> None:
    import cv2
    from PIL import Image

    from think_gen.verification import __main__ as runner

    video = tmp_path / "fixture.mp4"
    video.write_bytes(b"decode is stubbed in this orchestration test")

    def inspect(video, evidence):
        evidence.mkdir(parents=True, exist_ok=True)
        pixels = np.full((512, 512, 3), 240, np.uint8)
        cv2.circle(pixels, (188, 45), 15, (0, 128, 0), -1)
        for i in range(3):
            Image.fromarray(pixels).save(evidence / f"terminal-{i}.png")
        return {"frames": 24, "decode": "fixture", "duration": 1.0}

    def unavailable(*args):
        raise RuntimeError("Provider unavailable")

    monkeypatch.setattr(runner, "inspect_video", inspect)
    monkeypatch.setattr(runner, "inventory", unavailable)
    item = {
        "id": "fixture",
        "family": "O-15",
        "video": str(video),
        "title": "fixture",
        "run": "test",
        "seed": None,
        "kind": "control",
    }
    contract = {
        "supported": True,
        "source": {
            "sha256": "source",
            "metadata": {"parameters": {"objects": [{"final_center": [376, 90], "radius": 30}]}},
        },
    }
    result = runner.evaluate(item, contract, {}, tmp_path / "run", "test", 24, True, "fixture")
    assert result["checks"]["final_position_numeric"]["status"] == "PASS"
    assert result["checks"]["file"]["status"] == "PASS"
    assert result["verdict"] == "REVIEW"
    assert result["errors"] == ["Provider unavailable"]
