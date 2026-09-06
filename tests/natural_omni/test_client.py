"""Offline checks for billed-request safety and explicit source/reference roles."""

import base64
import fcntl
import json
from urllib.request import Request

import pytest

from scripts.natural_omni import client
from scripts.natural_omni.smoke import fit_box, pad_image


def test_video_edit_keeps_source_and_reference_distinct(tmp_path):
    source, reference = tmp_path / "source.mp4", tmp_path / "reference.png"
    source.write_bytes(b"source sequence")
    reference.write_bytes(b"appearance image")
    request = client.video_request(source, reference, "Preserve motion.", 4.375)
    assert [part["type"] for part in request["input"]] == ["video", "image", "text"]
    assert "Sources <VIDEO_0>@Video1" in request["input"][-1]["text"]
    assert "References <IMAGE_REF_0>@Image1" in request["input"][-1]["text"]
    assert "duration" not in request["response_format"]  # Rejected by live edit endpoint.
    control = client.video_request(source, None, "Preserve motion.", 4.375)
    assert [part["type"] for part in control["input"]] == ["video", "text"]
    assert "IMAGE_REF" not in control["input"][-1]["text"]
    clean = client.sanitized_request(request)
    assert "data" not in clean["input"][0]
    assert clean["input"][0]["sha256"] == client.sha256(source)
    with pytest.raises(ValueError):
        client.video_request(source, reference, "", 10.1)


def test_parser_never_returns_input_or_thought_media():
    response = {
        "steps": [
            {"type": "user_input", "content": [{"type": "video", "data": "input"}]},
            {"type": "thought", "content": [{"type": "video", "data": "thought"}]},
        ]
    }
    with pytest.raises(RuntimeError, match="no final video"):
        client.output_media(response, "video")
    response["steps"].append(
        {"type": "model_output", "content": [{"type": "video", "data": "generated"}]}
    )
    assert client.output_media(response, "video")["data"] == "generated"


def test_success_resumes_without_billing_and_detects_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: "private-key")
    calls = []

    def respond(url, key, body=None):
        calls.append(body)
        return {
            "id": "test-id",
            "status": "completed",
            "steps": [
                {
                    "type": "model_output",
                    "content": [
                        {
                            "type": "video",
                            "mime_type": "video/mp4",
                            "data": base64.b64encode(b"output").decode(),
                        }
                    ],
                }
            ],
        }

    monkeypatch.setattr(client, "request_json", respond)
    request = {"model": client.VIDEO_MODEL, "input": [{"type": "text", "text": "edit"}]}
    directory, ledger = tmp_path / "request", tmp_path / "ledger.json"
    client.generate(request, directory, "video", ledger)
    client.generate(request, directory, "video", ledger)
    assert len(calls) == 1
    assert len(json.loads(ledger.read_text())) == 1
    assert "private-key" not in (directory / "response.json").read_text()
    (directory / "raw.mp4").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="checksum changed"):
        client.generate(request, directory, "video", ledger)


def test_unknown_post_is_not_automatically_repeated(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: "private-key")
    calls = []

    def fail(*args):
        calls.append(True)
        raise TimeoutError("timeout private-key")

    monkeypatch.setattr(client, "request_json", fail)
    request = {"model": client.VIDEO_MODEL, "input": []}
    directory, ledger = tmp_path / "request", tmp_path / "ledger.json"
    with pytest.raises(TimeoutError):
        client.generate(request, directory, "video", ledger)
    with pytest.raises(RuntimeError, match="Unresolved prior request"):
        client.generate(request, directory, "video", ledger)
    assert len(calls) == 1
    assert "private-key" not in (directory / "response.json").read_text()


def test_reservation_limit_stops_before_network(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: "private-key")
    monkeypatch.setattr(client, "request_json", lambda *args: pytest.fail("Unexpected API call"))
    with pytest.raises(RuntimeError, match="budget reached"):
        client.generate(
            {"model": client.VIDEO_MODEL, "input": []},
            tmp_path / "r",
            "video",
            tmp_path / "ledger.json",
            budget=1,
        )


def test_cross_host_redirect_strips_credential():
    request = Request(client.API + "/files/x", headers={"x-goog-api-key": "private-key"})
    redirected = client.SafeRedirect().redirect_request(
        request, None, 302, "Found", {}, "https://storage.googleapis.com/result"
    )
    assert not redirected.has_header("X-goog-api-key")


def test_existing_interaction_resumes_by_get_without_new_reservation(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: "private-key")
    request = {"model": client.VIDEO_MODEL, "input": []}
    directory, ledger = tmp_path / "request", tmp_path / "ledger.json"
    calls = []

    def respond(url, key, body=None):
        calls.append((url, body))
        output = (
            []
            if body is not None
            else [
                {
                    "type": "model_output",
                    "content": [{"type": "video", "data": base64.b64encode(b"resumed").decode()}],
                }
            ]
        )
        return {"id": "known-id", "status": "completed", "steps": output}

    monkeypatch.setattr(client, "request_json", respond)
    with pytest.raises(RuntimeError, match="no final video"):
        client.generate(request, directory, "video", ledger)
    client.generate(request, directory, "video", ledger)
    assert calls[-1] == (client.API + "/interactions/known-id", None)
    assert len(json.loads(ledger.read_text())) == 1
    assert (directory / "raw.mp4").read_bytes() == b"resumed"


def test_concurrent_same_attempt_fails_before_network(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: pytest.fail("Should stop before credentials"))
    directory = tmp_path / "request"
    directory.mkdir()
    with (directory / "request.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(RuntimeError, match="already running"):
            client.generate(
                {"model": client.VIDEO_MODEL, "input": []},
                directory,
                "video",
                tmp_path / "ledger.json",
            )


def test_padding_preserves_square_content_and_rejects_changed_aspect(tmp_path):
    from PIL import Image

    source, destination = tmp_path / "image.png", tmp_path / "padded.png"
    Image.new("RGB", (1024, 1024), "red").save(source)
    box = fit_box(1024, 1024)
    pad_image(source, destination, box)
    image = Image.open(destination)
    assert image.size == (1280, 720)
    assert image.getpixel((279, 360)) == (0, 0, 0)
    assert image.getpixel((280, 360)) == (255, 0, 0)
    assert image.getpixel((999, 360)) == (255, 0, 0)
    assert image.getpixel((1000, 360)) == (0, 0, 0)
    Image.new("RGB", (1024, 512), "red").save(source)
    with pytest.raises(ValueError, match="aspect ratio"):
        pad_image(source, destination, box)


def test_text_review_saves_only_final_text_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda: "private-key")
    calls = []

    def respond(*args):
        calls.append(True)
        return {
            "id": "review-id",
            "status": "completed",
            "steps": [
                {"type": "thought", "content": [{"type": "text", "text": "not final"}]},
                {"type": "model_output", "content": [{"type": "text", "text": '{"usable":true}'}]},
            ],
        }

    monkeypatch.setattr(client, "request_json", respond)
    request = {"model": "review-model", "input": []}
    directory, ledger = tmp_path / "request", tmp_path / "ledger.json"
    for _ in range(2):
        client.generate(request, directory, "text", ledger)
    assert len(calls) == 1
    assert json.loads((directory / "raw.txt").read_text()) == {"usable": True}
    assert json.loads(ledger.read_text())[0]["reserved_usd"] == 0.25
