"""The unattended finisher must never export incomplete or stale current selections."""

import fcntl
import subprocess
import sys
import zipfile

import pytest

from scripts.natural_omni import campaign_finisher as finisher
from scripts.natural_omni import campaign_report as reporter


def put(path, value):
    return reporter.write_json(path, value)


def complete_fixture(tmp_path):
    root = tmp_path / "run"
    samples, entries = [], []
    for family in range(100):
        for number in range(5):
            item = {
                "family": f"G-{family}",
                "sample": f"{number:05d}",
                "source_sha256": "same-original-bytes-allowed",
            }
            samples.append(item)
            entries.append(
                {
                    **item,
                    "reference": "reference.png",
                    "selection": "selection.json",
                    "candidates": [
                        {
                            "seed": seed,
                            "video": "video.mp4",
                            "inventory": "inventory.json",
                            "review": "review.json",
                        }
                        for seed in range(5)
                    ],
                }
            )
    put(root / "manifest.json", {"samples": samples, "seeds": list(range(5))})
    put(
        root / "campaign-state.json",
        {
            "counts": dict(finisher.delivery.EXPECTED_COUNTS),
            "active_jobs": 0,
            "updated_unix": 1,
            "samples": entries,
        },
    )
    return root


def archive_fixture(root, ready=None):
    ready = ready or finisher.completion(root)
    metadata = {
        "manifest_sha256": ready["manifest_sha256"],
        "state_sha256": ready["state_sha256"],
        "selected_sources": 500,
        "current_seed_videos": 2500,
        "accepted_best_count": 0,
        "quality_certified": False,
        "review_publication_identity": reporter.publication_review_identity(root),
    }
    (root / "delivery").mkdir(exist_ok=True)
    for key, filename in (("selected", "selected-500.zip"), ("all_candidates", "all-2500.zip")):
        path = root / "delivery" / filename
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("fixture.txt", "tiny archive fixture; no production media claim")
        metadata[key] = {
            "path": filename,
            "sha256": finisher.file_hash(path),
            "bytes": path.stat().st_size,
            "zip_crc_passed": True,
        }
    put(root / "delivery/archives.json", metadata)
    return metadata


def forbidden(*_):
    raise AssertionError("The packager must not run while coverage or locks are incomplete")


@pytest.mark.parametrize(
    "problem", ["partial", "missing_inventory", "active_state", "controller_lock", "publisher_lock"]
)
def test_finisher_waits_without_touching_generation_or_packaging(tmp_path, monkeypatch, problem):
    root = complete_fixture(tmp_path)
    state = reporter.read(root / "campaign-state.json")
    if problem == "partial":
        state["counts"]["videos"] = 2499
    elif problem == "missing_inventory":
        state["samples"][0]["candidates"][0]["inventory"] = None
    elif problem == "active_state":
        state["active_jobs"] = 1
    put(root / "campaign-state.json", state)
    original = (root / "campaign-state.json").read_bytes()
    monkeypatch.setattr(finisher, "run_package", forbidden)
    name = "publisher.lock" if problem == "publisher_lock" else "controller.lock"
    with (root / name).open("a") as lock:
        if problem in {"controller_lock", "publisher_lock"}:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert finisher.wait(root, interval=0.001, max_polls=1)["status"] == "waiting"
    assert (root / "campaign-state.json").read_bytes() == original
    assert not list((root / "delivery").glob("*.zip"))
    assert not (root / "controller-events.jsonl").exists()


def test_success_packages_once_then_renders_final_links_and_keeps_rejections(tmp_path, monkeypatch):
    root = complete_fixture(tmp_path)
    calls = []

    def package(*_):
        calls.append("package")
        archive_fixture(root)
        return {"status": "packaged", "log": "delivery/package-attempt-001.log"}

    def render(_):
        calls.append("final_gallery")
        panel = reporter.delivery_panel(root)
        assert "Download 500 best-available videos" in panel
        assert "0/500" in panel
        assert "Rejected best-available videos remain included" in panel
        return {"status": "reported"}

    monkeypatch.setattr(finisher, "run_package", package)
    monkeypatch.setattr(finisher, "report", render)
    result = finisher.wait(root, max_polls=1)
    assert result["status"] == "completed" and result["accepted_best_count"] == 0
    assert result["quality_certified"] is False
    assert calls == ["package", "final_gallery"]
    assert finisher.wait(root, max_polls=1)["already_packaged"]
    assert calls == ["package", "final_gallery", "final_gallery"]


def test_failed_package_exposes_failure_and_retained_log_without_success_links(
    tmp_path, monkeypatch
):
    root = complete_fixture(tmp_path)
    monkeypatch.setattr(
        finisher,
        "run_package",
        lambda *_: {
            "status": "failed",
            "error": "Stale source review",
            "log": "delivery/package-attempt-001.log",
        },
    )
    monkeypatch.setattr(finisher, "report", lambda _: {"status": "reported"})
    result = finisher.wait(root, max_polls=1)
    assert result["status"] == "failed"
    panel = reporter.delivery_panel(root)
    assert "Final delivery failed" in panel and "Stale source review" in panel
    assert "Retained delivery log" in panel
    assert "Download 500" not in panel
    assert not (root / "delivery/archives.json").exists()


def test_stale_or_corrupt_archives_are_not_treated_as_current_delivery(tmp_path):
    root = complete_fixture(tmp_path)
    ready = finisher.completion(root)
    archive_fixture(root, ready)
    assert finisher.archive_record(root, ready, check_bytes=True)
    path = root / "delivery/selected-500.zip"
    content = bytearray(path.read_bytes())
    content[40] ^= 0x10
    path.write_bytes(content)
    assert finisher.archive_record(root, ready, check_bytes=True) is None
    archive_fixture(root, ready)
    state = reporter.read(root / "campaign-state.json")
    state["updated_unix"] += 1
    put(root / "campaign-state.json", state)
    assert finisher.archive_record(root, finisher.completion(root), check_bytes=True) is None
    panel = reporter.delivery_panel(root)
    assert "current download links are withheld" in panel
    assert "Download 500" not in panel


def test_duplicate_finisher_never_overwrites_the_owner_status(tmp_path):
    root = complete_fixture(tmp_path)
    put(root / "delivery/finisher-status.json", {"status": "packaging", "owner": "first"})
    before = (root / "delivery/finisher-status.json").read_bytes()
    with (root / "delivery/finisher.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(finisher.FinisherAlreadyRunning):
            finisher.wait(root, max_polls=1)
    assert (root / "delivery/finisher-status.json").read_bytes() == before


def test_actual_strict_package_failure_is_retained_in_a_log(tmp_path):
    root = tmp_path / "run"
    (root / "delivery").mkdir(parents=True)
    put(root / "manifest.json", {"samples": [], "seeds": [101, 202, 303, 404, 505]})
    put(root / "campaign-state.json", {})
    result = finisher.run_package(root, 1, 20, [False])
    assert result["status"] == "failed" and result["exit_code"] != 0
    assert "500 original source IDs" in (root / result["log"]).read_text()
    assert not list((root / "delivery").glob("*.zip"))


def test_package_timeout_stops_only_its_own_process_group(tmp_path, monkeypatch):
    root = tmp_path / "run"
    (root / "delivery").mkdir(parents=True)
    popen = subprocess.Popen
    unrelated = popen([sys.executable, "-c", "import time; time.sleep(20)"])
    owned = []

    def sleeping_package(_command, **kwargs):
        child = popen([sys.executable, "-c", "import time; time.sleep(20)"], **kwargs)
        owned.append(child)
        return child

    monkeypatch.setattr(finisher.subprocess, "Popen", sleeping_package)
    try:
        result = finisher.run_package(root, 1, 0.05, [False])
        assert result["status"] == "failed" and "deadline" in result["error"]
        assert owned[0].poll() is not None
        assert unrelated.poll() is None
    finally:
        unrelated.terminate()
        unrelated.wait()


def test_publisher_finishes_only_after_successful_stable_complete_publication(
    tmp_path, monkeypatch
):
    root = complete_fixture(tmp_path)
    outcomes = iter(
        [
            {
                "status": "completed",
                "result": {"gallery": {"status": "reported"}, "usage": {"status": "error"}},
            },
            {
                "status": "completed",
                "result": {"gallery": {"status": "reported"}, "usage": {"status": "synchronized"}},
            },
        ]
    )
    monkeypatch.setattr(reporter, "_bounded_publish", lambda *_: next(outcomes))
    result = reporter.watch(root, root / "registry.json", interval=0.001, max_ticks=2)
    assert result == {"status": "completed", "ticks": 2}
    assert (
        reporter.read(root / "publisher-status.json")["publisher_exit"]
        == "complete_coverage_and_controller_stopped"
    )
    assert finisher.lock_free(root, "publisher.lock")
    assert (root / "publication-errors.jsonl").exists()


def test_publisher_does_not_exit_on_a_state_change_during_publication(tmp_path, monkeypatch):
    root = complete_fixture(tmp_path)

    def changing_tick(*_):
        state = reporter.read(root / "campaign-state.json")
        state["updated_unix"] += 1
        put(root / "campaign-state.json", state)
        return {"status": "completed", "result": {"gallery": {"status": "reported"}}}

    monkeypatch.setattr(reporter, "_bounded_publish", changing_tick)
    assert reporter.watch(root, root / "registry.json", max_ticks=1)["status"] == "stopped"
    assert "publisher_exit" not in reporter.read(root / "publisher-status.json")


def test_failed_final_gallery_is_not_reported_as_completed(tmp_path, monkeypatch):
    root = complete_fixture(tmp_path)
    archive_fixture(root)

    def fail(_):
        raise OSError("gallery volume unavailable")

    monkeypatch.setattr(finisher, "report", fail)
    result = finisher.wait(root, max_polls=1)
    assert result["status"] == "failed"
    assert result["final_gallery_error"] == "gallery volume unavailable"
    assert reporter.read(root / "delivery/finisher-status.json")["status"] == "failed"


def test_failed_redelivery_hides_prior_download_links(tmp_path):
    root = complete_fixture(tmp_path)
    archive_fixture(root)
    put(root / "delivery/finisher-status.json", {"status": "failed", "error": "Changed input hash"})
    panel = reporter.delivery_panel(root)
    assert "Final delivery failed" in panel
    assert "Download 500" not in panel


def test_finisher_job_has_no_credentials_and_matches_reviewed_bootstrap():
    from pathlib import Path

    import yaml

    base = Path(__file__).resolve().parents[2] / "infra/natural-omni-500x5"
    job = yaml.safe_load((base / "finisher-job.yaml").read_text())
    config = yaml.safe_load((base / "finisher-configmap.yaml").read_text())
    assert job["spec"]["backoffLimit"] == 0
    pod = job["spec"]["template"]["spec"]
    assert pod["automountServiceAccountToken"] is False
    assert len(pod["containers"]) == 1
    container = pod["containers"][0]
    assert container["name"] == "finisher"
    assert container["resources"]["requests"] == container["resources"]["limits"]
    assert all("valueFrom" not in env for env in container["env"])
    assert all("secret" not in volume for volume in pod["volumes"])
    assert config["data"]["finisher-bootstrap.sh"] == (base / "finisher-bootstrap.sh").read_text()
    assert "scripts.natural_omni.campaign_finisher" in config["data"]["finisher-bootstrap.sh"]
    assert "scripts.natural_omni.campaign run" not in config["data"]["finisher-bootstrap.sh"]


@pytest.mark.parametrize("change", ["new_veto", "changed_proof", "review_policy"])
def test_completed_archives_are_stale_after_manual_evidence_or_review_policy_changes(
    tmp_path, monkeypatch, change
):
    root = complete_fixture(tmp_path)
    proof = root / "preflight/manual-proof.json"
    put(proof, {"observation": "Exact-media rejection evidence"})
    veto = root / "manual-review-vetoes/G-131/00000/seed-303" / ("a" * 64 + ".json")
    if change == "changed_proof":
        put(
            veto,
            {
                "disposition": "reject",
                "evidence": [
                    {"path": str(proof.relative_to(root)), "sha256": reporter.file_hash(proof)}
                ],
            },
        )
    archive_fixture(root)
    ready = finisher.completion(root)
    assert finisher.archive_record(root, ready, check_bytes=True)
    if change == "new_veto":
        put(veto, {"disposition": "reject", "evidence": []})
    elif change == "changed_proof":
        put(proof, {"observation": "Evidence changed"})
    else:
        policy = reporter.derived_policy()
        monkeypatch.setattr(
            reporter, "derived_policy", lambda: {**policy, "policy_sha256": "new-policy"}
        )
    assert finisher.archive_record(root, ready, check_bytes=True) is None
    assert "Download 500 best-available videos" not in reporter.delivery_panel(root)
    assert "current download links are withheld" in reporter.delivery_panel(root)
