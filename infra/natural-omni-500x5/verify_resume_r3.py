"""Independent read-only checks before r3; writes verification results, never API calls."""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import fcntl
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def verify_pin(base, pin):
    path = base / pin["path"]
    assert not Path(pin["path"]).is_absolute() and path.resolve().is_relative_to(base.resolve())
    assert sha(path) == pin["sha256"], str(path)
    if "bytes" in pin:
        assert path.stat().st_size == pin["bytes"], str(path)
    return path


def check_grants(root):
    summary = read(root / "preflight/authentication-r2/grant-summary-final.json")
    verified = []
    for row in summary["grants"]:
        grant_path = verify_pin(root, row["grant"])
        guard_path = verify_pin(root, row["guard"])
        grant, guard = read(grant_path), read(guard_path)
        parent = grant_path.parent
        response = read(parent / "response.json")
        request = read(parent / "request.json")
        assert response["status"] == "request_failed_or_unknown"
        assert "Google HTTP 401:" in response["error"] and not response.get("interaction_id")
        assert grant["response_sha256"] == sha(parent / "response.json")
        assert grant["request_sha256"] == response["request_sha256"] == fingerprint(request)
        assert grant["approved"] is True and grant["allowed_http_status"] == 401
        assert grant["maximum_uses"] == guard["maximum_uses"] == 1
        assert grant["next_attempt"] == int(parent.name.split("-")[-1]) + 1
        assert grant["next_attempt"] == int(guard_path.parent.name.split("-")[-1])
        assert not (guard_path.parent / "response.json").exists(), "Grant already used"
        assert guard["request_sha256"] == grant["request_sha256"]
        assert guard["parent_response_sha256"] == grant["response_sha256"]
        assert verify_pin(root, guard["grant"]) == grant_path
        for pin in grant["evidence"]:
            verify_pin(root, pin)
        witness = grant["success_witness"]
        success = read(verify_pin(root, witness["response"]))
        successful_request = read(verify_pin(root, witness["request"]))
        assert success["status"] == success["api_status"] == "completed"
        assert success["output_sha256"]
        assert fingerprint(successful_request) == success["request_sha256"]
        assert successful_request["model"] == request["model"] == grant["requested_model"]
        start = dt.datetime.fromisoformat(success["started_at_utc"].replace("Z", "+00:00"))
        assert start.timestamp() > grant["failure_completed_unix"]
        verified.append({"grant": row["grant"], "guard": row["guard"], "verified": True})
    unknown_summary = read(root / "preflight/retry-grant-summary-r3.json")
    path = verify_pin(root, unknown_summary["reviewed_unknown_grant"])
    guard_path = verify_pin(root, unknown_summary["unknown_guard"])
    grant, guard = read(path), read(guard_path)
    parent = path.parent
    response, request = read(parent / "response.json"), read(parent / "request.json")
    assert response["status"] == "request_failed_or_unknown" and response["kind"] == "image"
    assert "Provider outcome is unknown" in response["error"]
    assert response["local_deadline_seconds"] == 600 and not response.get("interaction_id")
    assert not (parent / "raw.jpg").exists()
    assert grant["approved"] and grant["provider_outcome"] == guard["provider_outcome"] == "unknown"
    assert grant["possible_duplicate_work_acknowledged"] is True
    assert guard["possible_duplicate_work_acknowledged"] is True
    assert grant["maximum_uses"] == guard["maximum_uses"] == 1
    assert grant["next_attempt"] == 3 and not (guard_path.parent / "response.json").exists()
    assert grant["response_sha256"] == sha(parent / "response.json")
    assert grant["request_sha256"] == response["request_sha256"] == fingerprint(request)
    assert guard["parent_response_sha256"] == grant["response_sha256"]
    assert guard["request_sha256"] == grant["request_sha256"]
    assert verify_pin(root, guard["grant"]) == path
    assert grant["correction_sha256"] == sha(parent / "correction.txt")
    assert (guard_path.parent / "correction.txt").read_bytes() == (
        parent / "correction.txt"
    ).read_bytes()
    for pin in grant["evidence"]:
        verify_pin(root, pin)
    stopped = read(verify_pin(root, grant["stopped_worker_evidence"]))
    assert (
        stopped["controller_stopped"] and stopped["workers_drained"] and stopped["active_jobs"] == 0
    )
    assert stopped["response_sha256"] == grant["response_sha256"]
    assert stopped["request_directory"] == parent.relative_to(root).as_posix()
    for pin in stopped["evidence"]:
        verify_pin(root, pin)
    return {
        "authentication": verified,
        "reviewed_unknown": {"grant": unknown_summary["reviewed_unknown_grant"], "verified": True},
        "blocked_without_later_witness": summary["blocked_without_later_witness"],
    }


def calibrate(root):
    from scripts.natural_omni import annotation_geometry
    from scripts.natural_omni.selection_review import decision

    proof = root / "preflight/annotation-geometry-calibration-r3"
    proof_manifest = read(proof / "proof-manifest.json")
    for entry in proof_manifest["files"]:
        verify_pin(proof, entry)
    expected = read(proof / "calibration.json")
    assert annotation_geometry.policy_identity() == expected["policy"]
    item = read(proof / "manifest.json")["samples"][0]
    contract = read(proof / "specialist-reviews/G-131/00003/source/attempt-02/review.json")[
        "assessment"
    ]
    output = root / "preflight/resume-r3-calibration"
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for row in expected["results"]:
        seed = row["seed"]
        review_path = proof / f"specialist-reviews/G-131/00003/seed-{seed}/attempt-01/review.json"
        video = proof / f"videos/G-131/00003/seed-{seed}/attempt-02/raw.mp4"
        review = read(review_path)
        assert sha(review_path) == row["provider_review_sha256"]
        measured = annotation_geometry.measure(proof, item, video)
        candidate = next(iter(review["evidence"]["candidates"].values()))
        technical = copy.deepcopy(candidate["technical"])
        technical["annotation_geometry"] = measured
        technical["issues"] += measured["issues"]
        effective = decision(review["assessment"], contract, technical)
        assert measured["status"] == row["geometry_status"], (seed, measured)
        assert effective["automated_acceptance"] == row["effective_automated_acceptance"]
        assert effective["major_failures"] == row["major_failures"]
        assert sha(review_path) == row["provider_review_sha256"]
        assert sha(video) == row["video_sha256"]
        record = {
            "seed": seed,
            "geometry": measured,
            "effective_decision": effective,
            "retained_provider_review_unchanged": True,
            "google_api_calls": 0,
        }
        path = output / f"seed-{seed}.json"
        path.write_text(json.dumps(record, indent=2) + "\n")
        results.append(
            {
                "seed": seed,
                "status": measured["status"],
                "effective_automated_acceptance": effective["automated_acceptance"],
                "result": str(path.relative_to(root)),
                "sha256": sha(path),
            }
        )
    return {"proof_artifacts_verified": len(proof_manifest["files"]), "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--snapshot-sha256", required=True)
    parser.add_argument("--staging-sha256", required=True)
    parser.add_argument("--amendment-sha256", required=True)
    args = parser.parse_args()
    root, workspace = args.root.resolve(), args.workspace.resolve()
    sys.path.insert(0, str(workspace))
    result = {
        "observed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "google_api_calls": 0,
        "ready": False,
        "failures": [],
    }
    try:
        snapshot_path = root / "preflight/code-at-resume-r3.json"
        assert sha(snapshot_path) == args.snapshot_sha256, "Code snapshot hash differs"
        snapshot = read(snapshot_path)
        for entry in snapshot["files"]:
            verify_pin(workspace, entry)
        result["code_snapshot_sha256"] = sha(snapshot_path)
        result["snapshot_files_verified"] = len(snapshot["files"])
        actual_modules = {
            str(path.relative_to(workspace))
            for path in (workspace / "scripts/natural_omni").glob("*.py")
        }
        assert actual_modules == {entry["path"] for entry in snapshot["files"]}
        for entry in snapshot["policies"] + snapshot["infrastructure"]:
            verify_pin(workspace, entry)
        result["operational_files_verified"] = len(snapshot["policies"])
        result["infrastructure_files_verified"] = len(snapshot["infrastructure"])
        result["test_files"] = "Local provenance only, not required in the remote workspace"
        staging_path = root / "preflight/staging-r3-manifest.json"
        assert sha(staging_path) == args.staging_sha256
        staging = read(staging_path)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda entry: verify_pin(workspace, entry), staging["files"]))
        result["staged_files_verified"] = len(staging["files"])
        result["staging_manifest_sha256"] = sha(staging_path)
        amendment_path = root / "preflight/amendment-002.json"
        assert sha(amendment_path) == args.amendment_sha256
        amendment = read(amendment_path)
        for name in ("code_snapshot", "r2_drain", "calibration"):
            verify_pin(root, amendment[name])
        result["amendment_sha256"] = sha(amendment_path)
        manifest = read(root / "manifest.json")
        assert (
            sha(root / "manifest.json")
            == "d6920f694d261359704e05947b21b382fdd0a0ec274c03b26bbe1a144571b1d6"
        )
        catalog_hash = "5024f2e81b900aa727de1ea1ad32eb7c8372fb65afc9f0d51ccfa348dd61295a"
        assert (
            sha(root / "domain-catalog.json") == catalog_hash == manifest["domain_catalog_sha256"]
        )
        assert (
            read(root / "preflight/domain-approval.json")["domain_catalog_sha256"] == catalog_hash
        )
        assert read(root / "preflight/domain-approval.json")["approved"] is True
        assert len(manifest["samples"]) == 500 and len(manifest["seeds"]) == 5
        assert len({item["family"] for item in manifest["samples"]}) == 100
        result["frozen_dataset_verified"] = True
        policy = read(root / "retry-policy.json")
        assert policy["known_http_attempt_limit"] == 12
        assert policy["invalid_review_attempt_limit"] == policy["isolated_auth_retry_limit"] == 3
        assert read(root / "dispatch-limits.json") == {"video": 4, "image": 3, "text": 12}
        result["policy_sha256"] = sha(root / "retry-policy.json")
        result["grants"] = check_grants(root)
        state = read(root / "campaign-state.json")
        assert state["controller_status"] == "drained" and state["active_jobs"] == 0
        with (root / "controller.lock").open("r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock, fcntl.LOCK_UN)
        result["controller_lock_released"] = True
        result["calibration"] = calibrate(root)
        result["ready"] = True
    except Exception as exc:
        result["failures"].append({"type": type(exc).__name__, "error": str(exc)})
    destination = root / "preflight/resume-r3-verification.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["ready"] else 1)


if __name__ == "__main__":
    main()
