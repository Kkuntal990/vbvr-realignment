"""Offline credential isolation, project routing, and resumable-request checks."""

import base64
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.natural_omni import client, credentials


def pool(tmp_path):
    path = tmp_path / "private" / "keys.json"
    credentials.add_credential(path, "project-a", "a", "test-a-" + "x" * 30)
    credentials.add_credential(path, "project-b", "b", "test-b-" + "y" * 30)
    return path


def result():
    return {
        "id": "saved-interaction",
        "status": "completed",
        "steps": [
            {
                "type": "model_output",
                "content": [
                    {
                        "type": "video",
                        "mime_type": "video/mp4",
                        "data": base64.b64encode(b"test video").decode(),
                    }
                ],
            }
        ],
    }


def test_private_append_and_duplicate_never_clobbers(tmp_path):
    path = pool(tmp_path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Duplicate"):
        credentials.add_credential(path, "project-c", "new", "test-a-" + "x" * 30)
    assert path.read_bytes() == before
    path.chmod(0o644)
    with pytest.raises(ValueError, match="private"):
        credentials.read_credentials(path)


def test_cli_accepts_keys_without_project_ids(tmp_path, monkeypatch, capsys):
    path = tmp_path / "private" / "keys.json"
    keys = ["test-first-" + "a" * 30, "test-second-" + "b" * 30]
    values = iter(keys)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(credentials.getpass, "getpass", lambda prompt: next(values))
    monkeypatch.setattr(sys, "argv", ["credentials.py", "add", "--file", str(path)])
    credentials.main()
    credentials.main()
    entries = credentials.read_credentials(path)
    assert [e.api_key for e in entries] == keys
    assert {e.project for e in entries} == {credentials.UNKNOWN_PROJECT}
    assert [e.name for e in entries] == ["key-01", "key-02"]
    monkeypatch.setattr(sys, "argv", ["credentials.py", "list", "--file", str(path)])
    credentials.main()
    output = capsys.readouterr().out
    assert "0 known projects" in output
    assert "2 keys without project IDs" in output
    assert all(key not in output for key in keys)


def test_errors_and_repr_do_not_expose_secret(tmp_path):
    path = pool(tmp_path)
    for entry in credentials.read_credentials(path):
        assert entry.api_key not in repr(entry)
        assert entry.api_key not in json.dumps(entry.provenance())
    path.write_text('{"api_key": "private-value-this-must-not-appear"')
    with pytest.raises(ValueError) as caught:
        credentials.read_credentials(path)
    assert "private-value" not in str(caught.value)


def test_extra_same_project_keys_do_not_increase_project_share(tmp_path):
    path = pool(tmp_path)
    before = [credentials.select_credential(path, f"attempt-{i}").project for i in range(60)]
    credentials.add_credential(path, "project-a", "a2", "test-a2-" + "z" * 30)
    after = [credentials.select_credential(path, f"attempt-{i}").project for i in range(60)]
    assert before == after
    assert set(after) == {"project-a", "project-b"}


def test_saved_key_affinity_and_auth_alternative(tmp_path):
    path = pool(tmp_path)
    entry = credentials.select_credential(path, "attempt-1")
    assert credentials.select_credential(path, "different", prior=entry.provenance()) == entry
    alternate = credentials.select_credential(path, "attempt-1", avoid_identifier=entry.identifier)
    assert alternate.identifier != entry.identifier
    with pytest.raises(ValueError, match="unavailable"):
        credentials.select_credential(
            path, "x", prior={**entry.provenance(), "credential_project": "wrong"}
        )


def test_generate_pins_key_for_post_media_and_ledger(tmp_path, monkeypatch):
    path = pool(tmp_path)
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(path))
    monkeypatch.setattr(client, "api_key", lambda: pytest.fail("Legacy key must not be used"))
    calls = []
    monkeypatch.setattr(
        client, "request_json", lambda url, key, body=None: calls.append(key) or result()
    )
    original_save = client.save_media

    def save(part, destination, key):
        calls.append(key)
        original_save(part, destination, key)

    monkeypatch.setattr(client, "save_media", save)
    dest, ledger = tmp_path / "attempt-01", tmp_path / "ledger.json"
    record = client.generate({"model": client.VIDEO_MODEL, "input": []}, dest, "video", ledger)
    assert len(calls) == 2 and calls[0] == calls[1]
    entry = next(e for e in credentials.read_credentials(path) if e.api_key == calls[0])
    assert record["credential_id"] == entry.identifier
    assert json.loads(ledger.read_text())[0]["credential_id"] == entry.identifier
    for artifact in (dest / "response.json", dest / "request.json", ledger):
        assert all(
            e.api_key not in artifact.read_text() for e in credentials.read_credentials(path)
        )


def test_unknown_outcome_never_fails_over_or_reposts(tmp_path, monkeypatch):
    path = pool(tmp_path)
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(path))
    calls = []

    def fail(url, key, body=None):
        calls.append(key)
        raise TimeoutError("Unknown provider result")

    monkeypatch.setattr(client, "request_json", fail)
    request = {"model": client.VIDEO_MODEL, "input": []}
    dest, ledger = tmp_path / "attempt-01", tmp_path / "ledger.json"
    with pytest.raises(TimeoutError):
        client.generate(request, dest, "video", ledger)
    with pytest.raises(RuntimeError, match="Unresolved"):
        client.generate(request, dest, "video", ledger)
    assert len(calls) == 1


def test_resume_uses_original_key_even_when_other_keys_added(tmp_path, monkeypatch):
    path = pool(tmp_path)
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(path))
    request = {"model": client.VIDEO_MODEL, "input": []}
    entry = credentials.read_credentials(path)[0]
    dest = tmp_path / "attempt-01"
    import hashlib

    fingerprint = hashlib.sha256(
        json.dumps(client.sanitized_request(request), sort_keys=True).encode()
    ).hexdigest()
    client.write_json(
        dest / "response.json",
        {
            "request_sha256": fingerprint,
            "interaction_id": "existing",
            "status": "received",
            **entry.provenance(),
        },
    )
    credentials.add_credential(path, "project-c", "c", "test-c-" + "z" * 30)

    def get(url, key, body=None):
        assert body is None
        assert key == entry.api_key
        return result()

    monkeypatch.setattr(client, "request_json", get)
    client.generate(request, dest, "video", tmp_path / "ledger.json")
    assert not (tmp_path / "ledger.json").exists()


def test_missing_saved_key_blocks_before_network(tmp_path, monkeypatch):
    path = pool(tmp_path)
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(path))
    entry = credentials.read_credentials(path)[0]
    with pytest.raises(ValueError, match="unavailable"):
        credentials.select_credential(
            path, "x", prior={**entry.provenance(), "credential_id": "removed"}
        )


def test_401_is_one_post_with_no_inline_rotation(tmp_path, monkeypatch):
    path = pool(tmp_path)
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(path))
    calls = []

    def fail(url, key, body=None):
        calls.append(key)
        raise client.GoogleAPIError("Google HTTP 401: denied", {"http_status": 401})

    monkeypatch.setattr(client, "request_json", fail)
    with pytest.raises(client.GoogleAPIError):
        client.generate(
            {"model": client.VIDEO_MODEL, "input": []},
            tmp_path / "attempt-01",
            "video",
            tmp_path / "ledger.json",
        )
    assert len(calls) == 1


@pytest.mark.parametrize("server_failure", [False, True])
def test_kubernetes_uploader_uses_stdin_and_never_echoes_keys(
    tmp_path, monkeypatch, capsys, server_failure
):
    path = pool(tmp_path)
    script = Path(__file__).resolve().parents[2] / "infra/natural-omni-500x5/credentials.py"
    spec = importlib.util.spec_from_file_location("key_uploader", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    entries = credentials.read_credentials(path)
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        assert all(e.api_key not in " ".join(args) for e in entries)
        if "get" in args:
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        payload = json.loads(kwargs["input"])
        assert payload["metadata"]["name"] == "natural-omni-500x5-v1-google-pool"
        assert len(json.loads(payload["stringData"]["keys.json"])["keys"]) == 2
        return subprocess.CompletedProcess(
            args, 1 if server_failure else 0, stdout=entries[0].api_key,
            stderr=entries[1].api_key,
        )

    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(sys, "argv", [str(script), "--pool-file", str(path)])
    if server_failure:
        with pytest.raises(SystemExit) as error:
            module.main()
        assert all(e.api_key not in str(error.value) for e in entries)
    else:
        module.main()
    captured = capsys.readouterr()
    assert all(e.api_key not in captured.out + captured.err for e in entries)
    assert len(calls) == 2
