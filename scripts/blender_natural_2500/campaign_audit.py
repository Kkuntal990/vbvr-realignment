#!/usr/bin/env python3
"""Audit all 2,500 campaign units; stale-claim reconciliation is opt-in.

Default operation reads Kubernetes and the campaign PVC and writes only a local
JSON report. --apply removes only selected-bundle claims whose exact owner pod is
terminal or absent on a fresh API read. It never deletes outputs or steals live
leases. Submitted jobs and successful pod exits are not completion evidence.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import time
from pathlib import Path

NAMESPACE = "svcl-self-improve"
ROOT = "/outputs/blender-natural-2500-20260917"
STATE_ROOT = "/outputs/bench500-blender/state"
TERMINAL = {"Succeeded", "Failed"}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            digest.update(part)
    return digest.hexdigest()


def read(path):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        return {"audit_read_error": str(exc)}


def expected_keys(inventory):
    families = inventory["families"]
    samples = [(f["family_id"], s["sample_id"]) for f in families for s in f["samples"]]
    keys = [f"{family}/{sample}/{variant}" for family, sample in samples for variant in range(5)]
    if len(families) != 100 or len(samples) != 500 or len(set(keys)) != 2500:
        raise ValueError("Audit requires the frozen 100-family / 500-sample / 2500-unit inventory")
    if any(not re.fullmatch(r"(?:G|O)-\d+/\d{5}/[0-4]", key) for key in keys):
        raise ValueError("Unexpected inventory key format")
    return keys


def safe_root(value):
    if not re.fullmatch(r"/outputs/blender-natural-2500-[a-zA-Z0-9_-]+", value):
        raise ValueError("Audit is restricted to an isolated natural campaign directory")
    return Path(value)


def claim_disposition(owner, pods):
    if not isinstance(owner, dict) or not owner.get("owner"):
        return "unreconciled_owner_missing"
    name = owner.get("pod_name") or owner.get("pod")
    if not isinstance(name, str) or not re.fullmatch(r"bn2500-[a-z0-9-]+", name):
        return "unreconciled_owner_invalid"
    pod = pods.get(name)
    if pod is None:
        aliases = [p for p in pods.values() if p.get("hostname") == name]
        if aliases:
            if any(p.get("phase") not in TERMINAL for p in aliases):
                return "inflight_hostname_alias"
            return "unreconciled_hostname_alias"
        # Indexed Jobs set HOSTNAME to job-index, not metadata.name. An absent
        # hostname cannot establish that the actual owner pod has disappeared.
        if owner.get("pod_uid") or owner.get("pod_name_source") == "downward_api":
            return "candidate_pod_missing"
        return "unreconciled_missing_name_provenance"
    if owner.get("pod_uid") and owner["pod_uid"] != pod.get("uid"):
        return "unreconciled_pod_uid_mismatch"
    if pod.get("phase") in TERMINAL:
        return "candidate_pod_terminal"
    return "inflight"  # Pending/Running/Unknown/terminating are all protected.


def source_fingerprint(root, state_root, family, sample, routes):
    source = root / "state" / family / sample
    if not (source / "state.json").is_file():
        source = Path(state_root) / family / sample
    paths = {name: source / name for name in ("state.json", "masks.npz")}
    contract = {
        "G-273": "buoyancy.json",
        "O-23": "toppling_contract.json",
        "O-25": "modular-scene.json",
        "O-44": "tiles.json",
        "O-55": "O55geometry.json",
    }.get(family)
    if contract:
        paths["geometry_contract"] = root / "state" / family / sample / contract
    before = {
        key: (path.stat().st_size, path.stat().st_mtime_ns) if path.exists() else None
        for key, path in paths.items()
    }
    result = {key: sha(path) if path.is_file() else None for key, path in paths.items()}
    after = {
        key: (path.stat().st_size, path.stat().st_mtime_ns) if path.exists() else None
        for key, path in paths.items()
    }
    if before != after:
        raise RuntimeError(f"Source changed during hashing: {family}/{sample}; repeat audit")
    if family == "O-32":
        result["geometry_contract"] = routes.get(sample)
    return result


def files_valid(directory, marker, verify_hashes):
    errors = []
    files = marker.get("files")
    if not isinstance(files, dict) or not files:
        return ["completion marker has no artifact manifest"]
    for name, expected in files.items():
        if Path(name).name != name:
            errors.append(f"unsafe artifact name: {name}")
            continue
        if not isinstance(expected, dict):
            errors.append(f"invalid artifact metadata: {name}")
            continue
        path = directory / name
        if not path.is_file() or path.stat().st_size != expected.get("bytes"):
            errors.append(f"missing or size-mismatched artifact: {name}")
        elif verify_hashes and sha(path) != expected.get("sha256"):
            errors.append(f"artifact hash mismatch: {name}")
    return errors


def scan(config):
    """PVC-side read-only audit; no Blender, local outputs or claim mutation."""
    scan_started = time.time()
    root = safe_root(config["campaign_root"])
    bundle = config["bundle_id"]
    archive = root / "source" / bundle / "bundle.tar.gz"
    if sha(archive) != bundle:
        raise RuntimeError("Selected immutable bundle hash does not match its archive")
    routes = {}
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            match = re.fullmatch(r"configs/blender_natural_2500/routes/(\d{5})\.json", member.name)
            if match:
                routes[match[1]] = hashlib.sha256(tar.extractfile(member).read()).hexdigest()
    fingerprints = {}
    for key in config["keys"]:
        family, sample, _ = key.split("/")
        unit = f"{family}/{sample}"
        if unit not in fingerprints:
            fingerprints[unit] = source_fingerprint(
                root, config["state_root"], family, sample, routes
            )
    claims = []
    claim_root = root / "claims" / config["phase"]
    # Include old bundles in the report, but only the selected bundle is eligible
    # for --apply. Empty claims lacking owner.json are never silently deleted.
    for path in sorted(claim_root.glob("*/*/*/*")):
        if not path.is_dir():
            continue
        relative = path.relative_to(claim_root)
        if len(relative.parts) != 4:
            continue
        claim_bundle, family, sample, variant = relative.parts
        owner_path = path / "owner.json"
        owner = read(owner_path)
        claim = {
            "path": str(path),
            "bundle_id": claim_bundle,
            "key": f"{family}/{sample}/{variant}",
            "owner": owner,
            "owner_sha256": sha(owner_path) if owner_path.is_file() else None,
            "disposition": claim_disposition(owner, config["pods"]),
            "selected_bundle": claim_bundle == bundle,
        }
        claim["eligible_for_apply"] = (
            claim["selected_bundle"]
            and claim["disposition"].startswith("candidate_")
            and claim["key"] in config["keys"]
            and owner.get("key") == claim["key"]
        )
        claims.append(claim)
    live_keys = {
        c["key"] for c in claims if c["selected_bundle"] and c["disposition"].startswith("inflight")
    }
    counts, bundle_counts, units = (
        collections.Counter(),
        collections.defaultdict(collections.Counter),
        [],
    )
    for key in config["keys"]:
        family, sample, _ = key.split("/")
        expected = fingerprints[f"{family}/{sample}"]
        directory = root / ("videos" if config["phase"] == "full" else "probes") / key
        complete = read(directory / "complete.json")
        failure = read(directory / "failure.json")
        blocked = read(directory / "blocked.json")
        accepted = read(directory / "accepted.json")
        review = read(directory / "review.json")
        marker = complete or {}
        identity_current = (
            marker.get("bundle_id") == bundle
            and marker.get("source_fingerprint") == expected
            and all(value is not None for value in expected.values())
        )
        errors = (
            files_valid(directory, marker, config["verify_artifact_hashes"]) if complete else []
        )
        phase_status = "rendered" if config["phase"] == "full" else "probe"
        complete_current = identity_current and marker.get("status") == phase_status and not errors
        if config["phase"] == "full" and complete_current:
            complete_current = bool(marker.get("video_verified")) and "video.mp4" in marker["files"]
            if not complete_current:
                errors.append("full completion lacks verified MP4 evidence")
        acceptance_current = bool(
            complete_current
            and accepted
            and accepted.get("status") in {"accepted", "PASS"}
            and accepted.get("bundle_id") == bundle
            and accepted.get("source_fingerprint") == expected
        )
        exact_video_review = bool(
            complete_current
            and config["phase"] == "full"
            and review
            and review.get("accepted") is True
            and review.get("bundle_id") == bundle
            and review.get("artifact_sha256")
            == marker.get("files", {}).get("video.mp4", {}).get("sha256")
        )
        if exact_video_review:
            # Acceptance pins bytes, not just a path or the publisher's claim.
            exact_video_review = sha(directory / "video.mp4") == review["artifact_sha256"]
        acceptance_current = acceptance_current or exact_video_review
        if complete_current:
            status = "completed_current"
        elif key in live_keys:
            status = "inflight"
        elif failure and failure.get("bundle_id") == bundle:
            status = (
                "failed_current"
                if failure.get("source_fingerprint") == expected
                else "failed_bundle_source_unverified"
            )
        elif blocked and blocked.get("bundle_id") == bundle:
            status = (
                "blocked_current"
                if blocked.get("source_fingerprint") == expected
                else "blocked_bundle_source_unverified"
            )
        elif complete:
            status = "stale_or_invalid_completion"
        else:
            status = "unrendered"
        counts[status] += 1
        counts["accepted_current"] += acceptance_current
        if complete:
            bundle_counts[str(marker.get("bundle_id", "unknown"))]["completion_markers"] += 1
            bundle_counts[str(marker.get("bundle_id", "unknown"))]["current_source_hashes"] += (
                marker.get("source_fingerprint") == expected
            )
        units.append(
            {
                "key": key,
                "status": status,
                "accepted_current": acceptance_current,
                "expected_source_fingerprint": expected,
                "completed_bundle_id": marker.get("bundle_id"),
                "completed_source_fingerprint": marker.get("source_fingerprint"),
                "marker_status": marker.get("status"),
                "artifact_errors": errors,
                "failure": failure,
                "blocked": blocked,
                "inflight_source_fingerprint": "not recorded in claim"
                if key in live_keys
                else None,
                "acceptance_marker_present": bool(accepted),
                "manual_review_present": bool(review),
                "exact_video_review_accepted": exact_video_review,
            }
        )
    return {
        "schema": "natural-campaign-audit/v1",
        "namespace": NAMESPACE,
        "campaign_root": str(root),
        "bundle_id": bundle,
        "phase": config["phase"],
        "expected_units": len(config["keys"]),
        "audited_unix": time.time(),
        "source_hash_scan_started_unix": scan_started,
        "dry_run": True,
        "counts": dict(counts),
        "completion_markers_by_bundle": {k: dict(v) for k, v in bundle_counts.items()},
        "remaining_keys": [u["key"] for u in units if u["status"] != "completed_current"],
        "unrendered_keys": [u["key"] for u in units if u["status"] == "unrendered"],
        "eligible_claims": sum(c["eligible_for_apply"] for c in claims),
        "claims": claims,
        "units": units,
        "artifact_validation": "SHA256" if config["verify_artifact_hashes"] else "size_manifest",
        "completion_rule": (
            "Current bundle + source hashes + artifact manifest + phase-specific verified output; "
            "submission and pod success do not count"
        ),
        "acceptance_rule": (
            "Current completion plus accepted.json pinned to bundle/source, "
            "or accepted review.json "
            "pinned to bundle and independently verified video SHA256"
        ),
    }


def remove_claim(config):
    root = safe_root(config["campaign_root"])
    claim = config["claim"]
    path = Path(claim["path"])
    expected = root / "claims" / config["phase"] / config["bundle_id"] / claim["key"]
    if (
        path != expected
        or path.is_symlink()
        or not path.resolve().is_relative_to((root / "claims").resolve())
    ):
        raise RuntimeError("Claim path is outside the selected bundle")
    if config["fresh_pod_phase"] not in TERMINAL | {"Missing"}:
        raise RuntimeError("Claim owner is not freshly confirmed terminal or missing")
    owner = path / "owner.json"
    if not path.exists():
        return {"key": claim["key"], "action": "already_absent"}
    if sha(owner) != claim["owner_sha256"] or read(owner) != claim["owner"]:
        raise RuntimeError("Claim owner changed; refusing reconciliation")
    if set(p.name for p in path.iterdir()) != {"owner.json"}:
        raise RuntimeError("Claim contains unexpected files; refusing recursive deletion")
    owner.unlink()
    path.rmdir()
    return {
        "key": claim["key"],
        "action": "claim_removed",
        "owner": claim["owner"],
        "fresh_pod_phase": config["fresh_pod_phase"],
    }


def kubectl(context, *args):
    return subprocess.check_output(
        ["kubectl", "--context", context, "-n", NAMESPACE, *args], text=True
    )


def compact_pods(document):
    return {
        p["metadata"]["name"]: {
            "phase": p.get("status", {}).get("phase", "Unknown"),
            "uid": p["metadata"]["uid"],
            "deletion_timestamp": p["metadata"].get("deletionTimestamp"),
            "hostname": p.get("spec", {}).get("hostname"),
        }
        for p in document["items"]
    }


def refresh_claims(result, pods):
    """Use a fresh post-I/O API snapshot; hashing large PVC inputs can take minutes."""
    live_keys = set()
    for claim in result["claims"]:
        claim["disposition"] = claim_disposition(claim["owner"], pods)
        claim["eligible_for_apply"] = bool(
            claim["selected_bundle"]
            and claim["disposition"].startswith("candidate_")
            and (claim["owner"] or {}).get("key") == claim["key"]
            and any(u["key"] == claim["key"] for u in result["units"])
        )
        if claim["selected_bundle"] and claim["disposition"].startswith("inflight"):
            live_keys.add(claim["key"])
    for unit in result["units"]:
        if unit["status"] == "completed_current":
            continue
        if unit["key"] in live_keys:
            unit["status"] = "inflight"
        elif unit["status"] == "inflight":
            failure, blocked = unit.get("failure") or {}, unit.get("blocked") or {}
            if failure.get("bundle_id") == result["bundle_id"]:
                unit["status"] = "failed_bundle_source_unverified"
            elif blocked.get("bundle_id") == result["bundle_id"]:
                unit["status"] = "blocked_bundle_source_unverified"
            elif unit["completed_bundle_id"]:
                unit["status"] = "stale_or_invalid_completion"
            else:
                unit["status"] = "unrendered"
    counts = collections.Counter(u["status"] for u in result["units"])
    counts["accepted_current"] = sum(u["accepted_current"] for u in result["units"])
    result.update(
        counts=dict(counts),
        eligible_claims=sum(c["eligible_for_apply"] for c in result["claims"]),
        unrendered_keys=[u["key"] for u in result["units"] if u["status"] == "unrendered"],
        pod_snapshot=pods,
        pod_snapshot_refreshed_unix=time.time(),
    )


def remote(context, pod, mode, config):
    code = Path(__file__).read_text()
    result = subprocess.check_output(
        [
            "kubectl",
            "--context",
            context,
            "-n",
            NAMESPACE,
            "exec",
            "-i",
            pod,
            "--",
            "python3",
            "-c",
            code,
            mode,
        ],
        input=json.dumps(config),
        text=True,
    )
    return json.loads(result)


def main():
    if len(sys.argv) == 2 and sys.argv[1] in {"--remote-scan", "--remote-remove"}:
        namespace = (
            Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace").read_text().strip()
        )
        if namespace != NAMESPACE:
            raise RuntimeError("PVC audit must execute in svcl-self-improve")
        config = json.load(sys.stdin)
        print(json.dumps(scan(config) if sys.argv[1] == "--remote-scan" else remove_claim(config)))
        return
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--phase", choices=("full", "probe"), default="full")
    parser.add_argument("--campaign-root", default=ROOT)
    parser.add_argument("--state-root", default=STATE_ROOT)
    parser.add_argument(
        "--inventory",
        type=Path,
        default=repo / "outputs/blender-natural-2500-20260917/planning/family-inventory.json",
    )
    parser.add_argument("--context", default="nautilus")
    parser.add_argument("--pod", default="bn2500-stage-20260917")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--verify-artifact-hashes", action="store_true")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Remove only freshly confirmed terminal/missing-owner claims",
    )
    args = parser.parse_args()
    safe_root(args.campaign_root)
    if not re.fullmatch(r"[0-9a-f]{64}", args.bundle_id):
        raise ValueError("Expected immutable bundle SHA256")
    pods = compact_pods(json.loads(kubectl(args.context, "get", "pods", "-o", "json")))
    config = {
        "campaign_root": args.campaign_root,
        "state_root": args.state_root,
        "bundle_id": args.bundle_id,
        "phase": args.phase,
        "keys": expected_keys(read(args.inventory)),
        "pods": pods,
        "verify_artifact_hashes": args.verify_artifact_hashes,
    }
    result = remote(args.context, args.pod, "--remote-scan", config)
    fresh_pods = compact_pods(json.loads(kubectl(args.context, "get", "pods", "-o", "json")))
    refresh_claims(result, fresh_pods)
    result["reconciliation"] = []
    if args.apply:
        for claim in result["claims"]:
            if not claim["eligible_for_apply"]:
                continue
            owner_pod = claim["owner"].get("pod_name") or claim["owner"]["pod"]
            live = kubectl(
                args.context, "get", "pod", owner_pod, "--ignore-not-found", "-o", "json"
            )
            current = json.loads(live) if live.strip() else None
            phase = current.get("status", {}).get("phase", "Unknown") if current else "Missing"
            if (
                current
                and claim["owner"].get("pod_uid")
                and current["metadata"]["uid"] != claim["owner"]["pod_uid"]
            ):
                result["reconciliation"].append(
                    {"key": claim["key"], "action": "kept_pod_uid_mismatch"}
                )
                continue
            if phase not in TERMINAL | {"Missing"}:
                result["reconciliation"].append(
                    {"key": claim["key"], "action": "kept_live_owner", "phase": phase}
                )
                continue
            result["reconciliation"].append(
                remote(
                    args.context,
                    args.pod,
                    "--remote-remove",
                    {**config, "claim": claim, "fresh_pod_phase": phase},
                )
            )
        result["dry_run"] = False
        result["note"] = (
            "Counts are the pre-reconciliation snapshot; "
            "rerun read-only audit for updated queue status"
        )
    out = (
        args.out
        or repo
        / "outputs/blender-natural-2500-20260917/planning"
        / f"campaign-audit-{args.phase}-{args.bundle_id[:12]}.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "report": str(out),
                "expected_units": result["expected_units"],
                "counts": result["counts"],
                "eligible_claims": result["eligible_claims"],
                "dry_run": result["dry_run"],
                "remaining_units": len(result["remaining_keys"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
