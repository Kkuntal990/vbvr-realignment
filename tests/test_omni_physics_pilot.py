"""Input routing and request-recovery checks; no live API calls."""

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from think_gen.omni_photoreal import client, prepare
from think_gen.omni_photoreal import physics_pilot as pilot


@pytest.fixture
def scene() -> dict:
    return json.loads((pilot.REPO / "configs/omni-physics-pilot-20260928.json").read_text())[
        "scenes"
    ][0]


@pytest.mark.parametrize("arm", pilot.ARMS)
def test_request_routes_only_one_video_and_correct_image_role(
    tmp_path: Path, scene: dict, arm: str
) -> None:
    for name in (
        "first.png",
        "blender.mp4",
        "vbvr.mp4",
        "blender-reference.mp4",
        "vbvr-reference.mp4",
    ):
        (tmp_path / name).write_bytes(name.encode())
    body = pilot.build_request(scene, tmp_path, arm, "detailed")
    parts = body["input"][0]["content"]
    videos = [p for p in parts if p["type"] == "video"]
    images = [p for p in parts if p["type"] == "image"]
    assert len(videos) == (0 if arm == "i2v" else 1)
    assert len(images) == (0 if arm.startswith("edit") else 1)
    assert body["store"] is True
    if arm.startswith("edit"):
        assert "duration" not in body["response_format"]
        assert "aspect_ratio" not in body["response_format"]
    else:
        assert body["response_format"]["duration"] == "8s"
        assert "<FIRST_FRAME>@Image1" in parts[-1]["text"]
    if "-ref-" in arm:
        assert "<VIDEO_REF_0>@Video1" in parts[-1]["text"]
        assert "time-compressed" in parts[-1]["text"]


def test_reference_contains_late_event_not_just_opening(tmp_path: Path) -> None:
    # A red event appears only in the last second of a 5-second source.
    frames = [
        np.full((96, 160, 3), (0, 0, 220) if i >= 40 else (100, 100, 100), np.uint8)
        for i in range(50)
    ]
    source, target = tmp_path / "source.mp4", tmp_path / "ref.mp4"
    prepare.write_video(frames, source, fps=10)
    record = pilot.make_reference(source, target)
    assert record["duration_s"] <= 3
    cap = cv2.VideoCapture(str(target))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) - 1)
    ok, last = cap.read()
    cap.release()
    assert ok and float(last[:, :, 2].mean()) > 170 and float(last[:, :, 0].mean()) < 30


def test_unknown_submission_is_recorded_and_cannot_be_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def uncertain(*args: object, **kwargs: object) -> None:
        calls.append(kwargs)
        raise client.UnknownOutcomeError("connection lost after submission")

    monkeypatch.setattr(client, "interact", uncertain)
    folder = tmp_path / "attempt"
    result = pilot.send({"input": "test"}, folder, client.Key("test", "secret"), {})
    assert result["status"] == "unknown_outcome"
    assert calls == [{"timeout": 900, "attempts": 1}]
    with pytest.raises(FileExistsError):
        pilot.send({"input": "test"}, folder, client.Key("test", "secret"), {})
    assert len(calls) == 1
    assert "secret" not in (folder / "result.json").read_text()


def test_decode_failure_retains_interaction_for_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "interact", lambda *a, **k: ({"id": "stored-id"}, {}))
    monkeypatch.setattr(client, "output_bytes", lambda *a, **k: b"not-a-video")

    def bad_probe(path: Path) -> None:
        raise ValueError("bad video")

    monkeypatch.setattr(pilot, "media_info", bad_probe)
    result = pilot.send({}, tmp_path / "attempt", client.Key("test", "secret"), {})
    assert result["status"] == "processing_error"
    assert result["interaction_id"] == "stored-id"
    assert result["review_status"] == "unreviewed"


def test_followup_omits_strict_task_constraints() -> None:
    body = client.continue_request("parent-id", "Keep the six distant pieces upright.")
    assert body["previous_interaction_id"] == "parent-id"
    assert "video_config" not in body["generation_config"]
    assert body["store"] is True


def test_manifest_model_is_honored(tmp_path: Path, scene: dict) -> None:
    (tmp_path / "first.png").write_bytes(b"image")
    scene["model"] = "gemini-omni-flash-preview"
    body = pilot.build_request(scene, tmp_path, "i2v", "compact")
    assert body["model"] == "gemini-omni-flash-preview"
