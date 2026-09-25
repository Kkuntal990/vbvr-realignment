"""A stale active count may only be reconciled using matching successful drain evidence."""

import fcntl
import json

import pytest

from scripts.natural_omni import campaign_drain as drain


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(drain.encoded(value))


def fixture(tmp_path):
    root = tmp_path / "campaign"
    put(root / "manifest.json", {"run_id": "campaign"})
    put(
        root / "campaign-state.json",
        {
            "active_jobs": 8,
            "updated_unix": 100,
            "counts": {"videos": 1, "plans": 4},
            "samples": [{"id": 3}],
        },
    )
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "uid": "controller-job-uuid",
            "name": "controller-job",
            "namespace": "tests",
            "resourceVersion": "123",
            "labels": {"role": "controller", "run": "campaign"},
        },
        "status": {
            "succeeded": 1,
            "completionTime": "1970-01-01T00:03:20Z",
            "conditions": [{"type": "Complete", "status": "True"}],
        },
    }
    pod = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "uid": "pod-uuid",
            "name": "controller-pod",
            "namespace": "tests",
            "ownerReferences": [
                {"kind": "Job", "uid": "controller-job-uuid", "name": "controller-job"}
            ],
        },
        "status": {
            "phase": "Succeeded",
            "containerStatuses": [
                {
                    "name": "controller",
                    "state": {"terminated": {"exitCode": 0, "finishedAt": "1970-01-01T00:03:15Z"}},
                }
            ],
        },
    }
    job_path, pod_path, log = (
        root / "preflight" / name for name in ("job.json", "pod.json", "controller.log")
    )
    put(job_path, job)
    put(pod_path, pod)
    log.write_text("last old snapshot active=8\nController drained and stopped.\n")
    return root, {"job_status": job_path, "pod_status": pod_path, "controller_log": log}


def snapshots(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and p.name != "controller.lock"
    }


def test_only_active_count_and_drain_note_change_with_exact_evidence_archive(tmp_path):
    root, args = fixture(tmp_path)
    before = (root / "campaign-state.json").read_bytes()
    result = drain.reconcile(root, **args)
    state = drain.read(root / "campaign-state.json")
    annotation = state.pop("paused_after_controller_drain")
    assert annotation["previous_active_jobs"] == 8
    state["active_jobs"] = 8
    assert state == json.loads(before)
    archive = (root / result["attestation"]).parent
    assert (archive / "campaign-state.before.json").read_bytes() == before
    for name, source in (
        ("job.json", args["job_status"]),
        ("pod.json", args["pod_status"]),
        ("controller.log", args["controller_log"]),
    ):
        assert (archive / name).read_bytes() == source.read_bytes()
    current = snapshots(root)
    assert drain.reconcile(root, **args)["status"] == "already_reconciled"
    assert snapshots(root) == current


@pytest.mark.parametrize(
    "failure",
    [
        "active_lock",
        "job_incomplete",
        "wrong_owner",
        "pod_failed",
        "wrong_run",
        "missing_drain_log",
        "newer_state",
    ],
)
def test_unproven_drain_is_a_no_op(tmp_path, failure):
    root, args = fixture(tmp_path)
    job, pod = drain.read(args["job_status"]), drain.read(args["pod_status"])
    if failure == "job_incomplete":
        job["status"]["conditions"] = []
    elif failure == "wrong_owner":
        pod["metadata"]["ownerReferences"][0]["uid"] = "another-job"
    elif failure == "pod_failed":
        pod["status"]["containerStatuses"][0]["state"]["terminated"]["exitCode"] = 1
    elif failure == "wrong_run":
        job["metadata"]["labels"]["run"] = "another-campaign"
    elif failure == "missing_drain_log":
        args["controller_log"].write_text("still running\n")
    elif failure == "newer_state":
        state = drain.read(root / "campaign-state.json")
        state["updated_unix"] = 300
        put(root / "campaign-state.json", state)
    put(args["job_status"], job)
    put(args["pod_status"], pod)
    before = snapshots(root)
    with (root / "controller.lock").open("a") as lock:
        if failure == "active_lock":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError):
            drain.reconcile(root, **args)
    assert snapshots(root) == before


def test_failed_state_write_preserves_archive_and_resumes_without_new_snapshot(
    tmp_path, monkeypatch
):
    root, args = fixture(tmp_path)
    before = (root / "campaign-state.json").read_bytes()
    original_atomic = drain.atomic

    def fail(*_):
        raise OSError("injected write failure")

    monkeypatch.setattr(drain, "atomic", fail)
    with pytest.raises(OSError):
        drain.reconcile(root, **args)
    archive = root / "drain-attestations/controller-job-uuid"
    recorded = snapshots(archive)
    assert (root / "campaign-state.json").read_bytes() == before
    monkeypatch.setattr(drain, "atomic", original_atomic)
    assert drain.reconcile(root, **args)["status"] == "reconciled"
    assert snapshots(archive) == recorded


def test_previous_attestation_does_not_clear_new_activity_or_hide_changed_archive(tmp_path):
    root, args = fixture(tmp_path)
    result = drain.reconcile(root, **args)
    state = drain.read(root / "campaign-state.json")
    state["active_jobs"] = 2
    put(root / "campaign-state.json", state)
    before = snapshots(root)
    with pytest.raises(ValueError, match="Current state changed"):
        drain.reconcile(root, **args)
    assert snapshots(root) == before
    state["active_jobs"] = 0
    put(root / "campaign-state.json", state)
    (root / result["attestation"]).with_name("controller.log").write_text("changed history")
    with pytest.raises(ValueError, match="archive changed"):
        drain.reconcile(root, **args)
