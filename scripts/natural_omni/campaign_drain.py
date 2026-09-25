"""Offline reconciliation of a stale active-job count after a completed Kubernetes drain."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from .campaign_revision import DEFAULT_ROOT, atomic, encoded, read, safe, sha, sync_directory

VERSION = "campaign-offline-drain-v1"


def timestamp(value: str) -> float:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Kubernetes completion evidence needs an explicit timezone")
    return parsed.timestamp()


def validate_evidence(job: dict, pod: dict, state: dict, run_id: str) -> dict:
    metadata, status = job.get("metadata", {}), job.get("status", {})
    labels = metadata.get("labels", {})
    if (job.get("kind"), job.get("apiVersion")) != ("Job", "batch/v1"):
        raise ValueError("Expected an unmodified Kubernetes batch/v1 Job record")
    uid = metadata.get("uid", "")
    if not re.fullmatch(r"[A-Za-z0-9-]{8,100}", uid):
        raise ValueError("Job evidence lacks a usable immutable UID")
    if labels.get("role") != "controller" or labels.get("run") != run_id:
        raise ValueError("Completed Job is not the controller for this campaign")
    if not all(metadata.get(k) for k in ("name", "namespace", "resourceVersion")):
        raise ValueError("Job name, namespace and resourceVersion evidence are required")
    conditions = {c.get("type"): c.get("status") for c in status.get("conditions", [])}
    if (
        conditions.get("Complete") != "True"
        or conditions.get("Failed") == "True"
        or type(status.get("succeeded")) is not int
        or status["succeeded"] < 1
        or status.get("active", 0)
        or status.get("terminating", 0)
    ):
        raise ValueError("Job must be Complete with succeeded pods and no active/terminating pods")
    completed = timestamp(status["completionTime"])
    pod_meta, pod_status = pod.get("metadata", {}), pod.get("status", {})
    owners = pod_meta.get("ownerReferences", [])
    if (pod.get("kind"), pod.get("apiVersion")) != ("Pod", "v1"):
        raise ValueError("Expected an unmodified Kubernetes v1 Pod record")
    if (
        pod_meta.get("namespace") != metadata["namespace"]
        or not any(
            o.get("uid") == uid and o.get("kind") == "Job" and o.get("name") == metadata["name"]
            for o in owners
        )
        or pod_status.get("phase") != "Succeeded"
    ):
        raise ValueError("Pod must have succeeded and belong to the completed controller Job")
    containers = pod_status.get("containerStatuses", [])
    if not containers or not any(c.get("name") == "controller" for c in containers):
        raise ValueError("Missing controller container termination evidence")
    ended = []
    for container in containers:
        termination = container.get("state", {}).get("terminated", {})
        if termination.get("exitCode") != 0 or type(termination.get("exitCode")) is not int:
            raise ValueError(
                "Every controller Pod container must have terminated with exit code zero"
            )
        ended.append(timestamp(termination["finishedAt"]))
    finished = max(ended)
    if finished > completed:
        raise ValueError("Job completion predates the recorded container exit")
    updated = state.get("updated_unix")
    if type(updated) not in (int, float) or updated > finished:
        raise ValueError(
            "State is newer than this completed controller or lacks a snapshot timestamp"
        )
    if type(state.get("active_jobs")) is not int or state["active_jobs"] < 0:
        raise ValueError("Saved active_jobs must be a nonnegative integer")
    return {
        "job_uid": uid,
        "job_name": metadata["name"],
        "namespace": metadata["namespace"],
        "job_resource_version": metadata["resourceVersion"],
        "pod_uid": pod_meta.get("uid"),
        "pod_name": pod_meta.get("name"),
        "job_completion_time": status["completionTime"],
        "container_finished_unix": finished,
        "controller_exit_code": 0,
    }


def reconcile(root: Path, *, job_status: Path, pod_status: Path, controller_log: Path) -> dict:
    root = root.resolve()
    evidence_paths = {
        "job.json": job_status,
        "pod.json": pod_status,
        "controller.log": controller_log,
    }
    evidence = {}
    for name, supplied in evidence_paths.items():
        path = supplied.resolve()
        if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
            raise ValueError("Drain evidence files must be nonempty and within the campaign root")
        safe(root, str(path.relative_to(root)))
        evidence[name] = path
    with (root / "controller.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                "The controller lock is held; offline reconciliation is prohibited"
            ) from exc
        state_path = root / "campaign-state.json"
        original = state_path.read_bytes()
        state = json.loads(original)
        manifest = read(root / "manifest.json")
        provenance = validate_evidence(
            read(evidence["job.json"]),
            read(evidence["pod.json"]),
            state,
            manifest.get("run_id", root.name),
        )
        with evidence["controller.log"].open(errors="replace") as stream:
            if not any(
                line.rstrip().endswith("Controller drained and stopped.") for line in stream
            ):
                raise ValueError(
                    "Controller log does not contain the explicit completed-drain line"
                )
        hashes = {name: sha(path) for name, path in evidence.items()}
        operation_id = hashlib.sha256(
            encoded({"run_id": manifest.get("run_id", root.name), "evidence_sha256": hashes})
        ).hexdigest()
        archive_rel = "drain-attestations/" + provenance["job_uid"]
        archive = safe(root, archive_rel)
        if archive.exists():
            record = read(archive / "attestation.json")
            if record.get("operation_id") != operation_id:
                raise ValueError("This Job UID already has a different drain evidence archive")
            for name, expected in record["archive_sha256"].items():
                if sha(archive / name) != expected:
                    raise ValueError("Immutable drain archive changed")
            applied = state.get("paused_after_controller_drain", {})
            if applied.get("operation_id") == operation_id and state["active_jobs"] == 0:
                return {
                    "status": "already_reconciled",
                    "attestation": archive_rel + "/attestation.json",
                }
            if (
                hashlib.sha256(original).hexdigest()
                != record["archive_sha256"]["campaign-state.before.json"]
            ):
                raise ValueError(
                    "Current state changed after drain archival; refusing to overwrite it"
                )
            replacement = (archive / "campaign-state.after.json").read_bytes()
        else:
            state["active_jobs"] = 0
            state["paused_after_controller_drain"] = {
                "operation_id": operation_id,
                "attestation": archive_rel + "/attestation.json",
                "recorded_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                **provenance,
                "previous_active_jobs": json.loads(original)["active_jobs"],
                "source_snapshot_unchanged": True,
                "counts_unchanged": True,
                "provider_outcomes_unchanged": True,
                "basis": "Completed Kubernetes Job, matching exit-zero Pod, explicit drain log, "
                "and exclusive controller lock. Only local active_jobs was reconciled.",
            }
            replacement = encoded(state)
            copies = {
                **{name: path.read_bytes() for name, path in evidence.items()},
                "campaign-state.before.json": original,
                "campaign-state.after.json": replacement,
            }
            if any(
                hashlib.sha256(copies[name]).hexdigest() != expected
                for name, expected in hashes.items()
            ):
                raise ValueError("Drain evidence changed while it was being archived")
            record = {
                "version": VERSION,
                "operation_id": operation_id,
                **provenance,
                "evidence_original_paths": {
                    name: str(path.relative_to(root)) for name, path in evidence.items()
                },
                "archive_sha256": {
                    name: hashlib.sha256(value).hexdigest() for name, value in copies.items()
                },
                "original_snapshot_updated_unix": state["updated_unix"],
                "semantic_changes": ["active_jobs", "paused_after_controller_drain"],
                "provider_cancellation_claimed": False,
            }
            archive.parent.mkdir(parents=True, exist_ok=True)
            staging = archive.with_name(f".{archive.name}.{os.getpid()}.tmp")
            staging.mkdir()
            try:
                for name, value in {**copies, "attestation.json": encoded(record)}.items():
                    with (staging / name).open("xb") as stream:
                        stream.write(value)
                        stream.flush()
                        os.fsync(stream.fileno())
                sync_directory(staging)
                staging.rename(archive)
                sync_directory(archive.parent)
            finally:
                if staging.exists():
                    shutil.rmtree(staging)
        if state_path.read_bytes() != original:
            raise ValueError("Saved state changed while preparing the drain attestation")
        try:
            atomic(state_path, replacement)
        except BaseException:
            if state_path.read_bytes() == replacement:
                atomic(state_path, original)
            raise
        return {
            "status": "reconciled",
            "attestation": archive_rel + "/attestation.json",
            "previous_active_jobs": json.loads(original)["active_jobs"],
            "active_jobs": 0,
            "counts_and_timestamp_unchanged": True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--job-status", type=Path, required=True)
    parser.add_argument("--pod-status", type=Path, required=True)
    parser.add_argument("--controller-log", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            reconcile(
                args.root,
                job_status=args.job_status,
                pod_status=args.pod_status,
                controller_log=args.controller_log,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
