"""The long-lived gallery owns only its children and requires an explicit publisher handoff."""

import fcntl
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from scripts.natural_omni import campaign_gallery as gallery
from scripts.natural_omni.campaign_delivery import archive_files

POD_UID = "12345678-1234-1234-1234-123456789abc"
POD_NAME = "natural-omni-fixture-gallery-abcde"


def fixture(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    (root / "index.html").write_text("<html>Current campaign</html>")
    (root / "clip.mp4").write_bytes(b"not-real-video-but-real-http-range-fixture" * 100)
    gallery.atomic_json(root / "manifest.json", {"run_id": "fixture-run"})
    evidence = {
        "run_id": "fixture-run",
        "previous_publisher_stopped": True,
        "child_writers_drained": True,
        "publisher_lock_released": True,
        "previous_publisher_pod": "fixture-staging-abcde",
        "previous_publisher_pid": 1234,
    }
    gallery.atomic_json(root / "preflight/drain.json", evidence)
    return root


def activate(root):
    return gallery.activate(
        root, pod_uid=POD_UID, pod_name=POD_NAME, drain_evidence="preflight/drain.json"
    )


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_activation_is_atomic_idempotent_and_bound_to_pod_and_evidence(tmp_path):
    root = fixture(tmp_path)
    result = activate(root)
    original = (root / gallery.ACTIVATION).read_bytes()
    assert result["idempotent"] is False
    assert activate(root)["idempotent"] is True
    assert (root / gallery.ACTIVATION).read_bytes() == original
    assert gallery.activation(root, POD_UID, POD_NAME)
    assert gallery.activation(root, "different-pod-uid", POD_NAME) is None
    gallery.atomic_json(root / "preflight/drain.json", {"run_id": "changed"})
    with pytest.raises(ValueError, match="evidence changed"):
        gallery.activation(root, POD_UID, POD_NAME)
    assert not list((root / "preflight").glob("*.tmp"))


@pytest.mark.parametrize("problem", ["busy", "undrained", "outside", "uid"])
def test_invalid_or_busy_handoff_does_not_publish_activation(tmp_path, problem):
    root = fixture(tmp_path)
    kwargs = dict(pod_uid=POD_UID, pod_name=POD_NAME, drain_evidence="preflight/drain.json")
    if problem == "undrained":
        evidence = gallery.read(root / "preflight/drain.json")
        evidence["child_writers_drained"] = False
        gallery.atomic_json(root / "preflight/drain.json", evidence)
    elif problem == "outside":
        kwargs["drain_evidence"] = "../outside.json"
    elif problem == "uid":
        kwargs["pod_uid"] = "../../outside"
    with (root / "publisher.lock").open("a") as lock:
        if problem == "busy":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError):
            gallery.activate(root, **kwargs)
    assert not (root / gallery.ACTIVATION).exists()


def test_duplicate_supervisor_does_not_change_owner_status(tmp_path):
    root = fixture(tmp_path)
    logs = tmp_path / "logs"
    logs.mkdir()
    status = root / "delivery/gallery-supervisor" / (POD_UID + ".json")
    gallery.atomic_json(status, {"owner": "original"})
    original = status.read_bytes()
    with (logs / "supervisor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            gallery.supervise(root, pod_uid=POD_UID, pod_name=POD_NAME, log_directory=logs)
    assert status.read_bytes() == original


@pytest.mark.parametrize("publisher_exit", [0, 1])
def test_real_http_survives_publisher_exit_and_cleanup_leaves_unrelated_process(
    tmp_path, monkeypatch, publisher_exit
):
    root = fixture(tmp_path)
    activate(root)
    port = free_port()
    original_popen = subprocess.Popen
    original_sleep = time.sleep
    owned = []
    checks = []
    unrelated = original_popen([sys.executable, "-c", "import time; time.sleep(30)"])

    def popen(command, **kwargs):
        if "scripts.natural_omni.campaign_report" in command:
            status = root / "publisher-status.json"
            payload = json.dumps({"publisher_exit": "complete_coverage_and_controller_stopped"})
            command = [
                sys.executable,
                "-c",
                f"from pathlib import Path; Path({str(status)!r}).write_text({payload!r}); "
                f"raise SystemExit({publisher_exit})",
            ]
        child = original_popen(command, **kwargs)
        owned.append(child)
        return child

    def check_then_sleep(seconds):
        if (root / "publisher-status.json").exists() and gallery.http_ready(port):
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/clip.mp4", headers={"Range": "bytes=0-7"}
            )
            with urllib.request.urlopen(req, timeout=1) as response:
                checks.append((response.status, len(response.read())))
        original_sleep(seconds)

    monkeypatch.setattr(gallery.subprocess, "Popen", popen)
    monkeypatch.setattr(gallery.time, "sleep", check_then_sleep)
    try:
        result = gallery.supervise(
            root,
            pod_uid=POD_UID,
            pod_name=POD_NAME,
            log_directory=tmp_path / "logs",
            port=port,
            lifetime=1.8,
            poll_interval=0.03,
            activation_interval=0.03,
            heartbeat_interval=0.2,
            cleanup_grace=0.3,
        )
        assert checks and all(item == (206, 8) for item in checks)
        assert result["owned_children_stopped"] is True
        assert result["publisher_state"] == ("completed" if publisher_exit == 0 else "exited")
        assert all(child.poll() is not None for child in owned)
        assert unrelated.poll() is None
        assert not any("gallery-supervisor" in str(path) for path in archive_files(root))
    finally:
        unrelated.terminate()
        unrelated.wait(timeout=3)


def test_server_only_does_not_contend_with_active_old_publisher(tmp_path, monkeypatch):
    root = fixture(tmp_path)
    original = subprocess.Popen
    commands = []

    def popen(command, **kwargs):
        commands.append(command)
        return original(command, **kwargs)

    monkeypatch.setattr(gallery.subprocess, "Popen", popen)
    with (root / "publisher.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = gallery.supervise(
            root,
            pod_uid=POD_UID,
            pod_name=POD_NAME,
            log_directory=tmp_path / "logs",
            port=free_port(),
            lifetime=0.4,
            poll_interval=0.03,
            activation_interval=0.03,
            heartbeat_interval=0.2,
        )
    assert result["publisher_state"] == "awaiting_explicit_activation"
    assert len(commands) == 1 and "scripts.natural_omni.serve" in commands[0]


def test_job_has_eight_days_separate_role_no_credentials_and_exact_bootstrap():
    import yaml

    base = Path(__file__).resolve().parents[2] / "infra/natural-omni-500x5"
    job = yaml.safe_load((base / "gallery-job.yaml").read_text())
    config = yaml.safe_load((base / "gallery-configmap.yaml").read_text())
    assert job["spec"]["activeDeadlineSeconds"] == 8 * 24 * 3600
    spec = job["spec"]["template"]["spec"]
    assert spec["automountServiceAccountToken"] is False
    assert job["spec"]["template"]["metadata"]["labels"]["role"] == "gallery"
    container = spec["containers"][0]
    assert container["resources"]["requests"] == container["resources"]["limits"]
    assert "exec" in container["readinessProbe"]
    assert "secret" not in json.dumps(spec).lower()
    assert config["data"]["gallery-bootstrap.sh"] == (base / "gallery-bootstrap.sh").read_text()
