"""Durable bounded orchestration for 500 sources, five seeds and specialist selection."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import signal
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .benchmark_pipeline import read
from .benchmark_run import image_selection
from .bounded import run as bounded_run
from .campaign_data import DEFAULT_ROOT
from .campaign_media import freeze
from .client import sha256, write_json

REVIEW_STAGES = {"source-contract", "inventory", "candidate", "comparison"}
IMAGE_TRANSPORT_RETRIES = 6
IMAGE_INPUT_VERSION = "image-input-lineage-v1"


def dispatch_limits(root: Path) -> dict[str, int]:
    """Operational concurrency can change without changing any frozen model request."""
    defaults = {"video": 8, "image": 2, "text": 6}
    path = root / "dispatch-limits.json"
    limits = {**defaults, **(read(path) if path.exists() else {})}
    if set(limits) != set(defaults) or any(
        type(limits[k]) is not int or not 1 <= limits[k] <= maximum
        for k, maximum in (("video", 8), ("image", 4), ("text", 24))
    ):
        raise ValueError("Dispatch limits must be video1–8, image1–4 and text1–24")
    return limits


def retry_policy(root: Path) -> dict | None:
    """Optional operational policy; absence preserves the previous run's limits."""
    path = root / "retry-policy.json"
    if not path.exists():
        return None
    value = read(path)
    allowed = {
        "version",
        "known_http_attempt_limit",
        "invalid_review_attempt_limit",
        "isolated_auth_retry_limit",
        "created_at_utc",
        "reason",
    }
    maximum = value.get("known_http_attempt_limit")
    if (
        set(value) - allowed
        or type(value.get("version")) is not int
        or value.get("version") != 1
        or type(maximum) is not int
        or not 1 <= maximum <= 12
        or type(value.get("invalid_review_attempt_limit")) is not int
        or value.get("invalid_review_attempt_limit") != 3
        or type(value.get("isolated_auth_retry_limit", 0)) is not int
        or not 0 <= value.get("isolated_auth_retry_limit", 0) <= 3
    ):
        raise ValueError("Retry policy requires version1, HTTP attempts1–12 and invalid reviews3")
    return {
        "version": 1,
        "known_http_attempt_limit": maximum,
        "invalid_review_attempt_limit": 3,
        "isolated_auth_retry_limit": value.get("isolated_auth_retry_limit", 0),
        "policy_sha256": sha256(path),
    }


@dataclass(frozen=True)
class Job:
    stage: str
    family: str
    number: str
    attempt: int
    base: Path
    seed: int | None = None

    @property
    def directory(self):
        return self.base / f"attempt-{self.attempt:02d}"


class StateCache:
    """Avoid repeatedly walking thousands of immutable artifacts on network storage."""

    def __init__(self, root: Path | None = None):
        self.entries = {}
        self.root = root
        self.auth_successes = {}
        self.auth_failure_observed = {}

    def observe_response(self, directory: Path, response: dict):
        """Only the active controller's completed futures may establish auth recovery."""
        if not self.root:
            return
        if "Google HTTP 401:" in response.get("error", ""):
            self.auth_failure_observed[directory] = time.time()
        if response.get("status") != "completed" or response.get("api_status") != "completed":
            return
        request_path = directory / "request.json"
        if not request_path.exists() or not response.get("output_sha256"):
            return
        request = read(request_path)
        if _request_fingerprint(request) != response.get("request_sha256"):
            return
        witness = {
            "response": _evidence_pin(self.root, directory / "response.json"),
            "request": _evidence_pin(self.root, request_path),
            "requested_model": request.get("model"),
            "started_at_utc": response.get("started_at_utc"),
            "observed_completed_unix": time.time(),
        }
        previous = self.auth_successes.get(request.get("model"))
        if not previous or _utc_unix(witness["started_at_utc"]) > _utc_unix(
            previous["started_at_utc"]
        ):
            self.auth_successes[request.get("model")] = witness

    def invalidate(self, base):
        self.entries.pop(base, None)

    def rows(self, base: Path):
        if base not in self.entries:
            rows = []
            for path in sorted(base.glob("attempt-*/response.json")):
                response = read(path)
                directory = path.parent
                kind = response.get("kind", "text")
                raw = directory / {"video": "raw.mp4", "image": "raw.jpg", "text": "raw.txt"}.get(
                    kind, "missing"
                )
                rows.append(
                    {
                        "path": directory,
                        "attempt": int(directory.name.split("-")[-1]),
                        "response": response,
                        "raw_exists": raw.exists(),
                        "reference_exists": (directory / "reference.png").exists(),
                        "qa_exists": (directory / "qa/verification.json").exists(),
                        "review_exists": (directory / "review.json").exists(),
                        "postprocess_failed": (directory / "postprocess-failure.json").exists(),
                        "validation_failed": (directory / "validation-error.json").exists(),
                        "superseded": (directory / "superseded.json").exists(),
                    }
                )
            self.entries[base] = rows
        return self.entries[base]

    def done(self, base: Path, stage: str):
        for row in reversed(self.rows(base)):
            if row.get("local_evidence_blocker"):
                return None
            if (
                row["response"].get("status") != "completed"
                or not row["raw_exists"]
                or row["validation_failed"]
                or row["superseded"]
            ):
                continue
            if stage == "images" and not row["reference_exists"]:
                continue
            if stage == "videos" and not row["qa_exists"]:
                continue
            if stage in REVIEW_STAGES and not row["review_exists"]:
                continue
            if stage in REVIEW_STAGES and self.root:
                if "validated_review" not in row:
                    from .manual_veto import ManualVetoError
                    from .selection_review import current_selection, latest_review

                    family, number, label = base.relative_to(self.root / "specialist-reviews").parts
                    seed = int(label.rsplit("-", 1)[1]) if "seed-" in label else None
                    try:
                        verified = latest_review(self.root, family, number, stage, seed)
                        row["validated_review"] = verified == row["path"]
                        row["review_stale"] = verified is None
                        if stage == "comparison" and row["validated_review"]:
                            row["publication_missing"] = (
                                current_selection(self.root, family, number) is None
                            )
                            row["local_publication_repair"] = (
                                row["publication_missing"] or row["postprocess_failed"]
                            )
                    except ManualVetoError as exc:
                        row["local_evidence_blocker"] = (
                            f"Local manual proof requires repair; no provider re-review: {exc}"
                        )
                        return None
                if not row["validated_review"] or row.get("publication_missing"):
                    continue
            if row["postprocess_failed"]:
                continue
            return row["path"]
        return None


class ManualVetoWatch:
    """Refresh only candidate/comparison decisions when sparse manual proof changes."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.previous = {}

    def signature(self, path):
        # Hash proof bytes even when mtime and size are preserved. A changed or
        # missing proof must reach strict review validation, never a cached pass.
        result = {"veto_sha256": None, "proofs": []}
        try:
            result["veto_sha256"] = sha256(path)
            value = read(path)
            for pin in value.get("evidence", []):
                proof = (self.root / pin["path"]).resolve()
                if not proof.is_relative_to(self.root):
                    result["proofs"].append({"path": pin["path"], "error": "outside root"})
                else:
                    result["proofs"].append(
                        {
                            "path": pin["path"],
                            "actual_sha256": sha256(proof) if proof.is_file() else None,
                        }
                    )
        except (AttributeError, KeyError, TypeError, ValueError, OSError) as exc:
            result["unreadable_evidence"] = str(exc)
        return result

    def refresh(self, cache, manual_blocks=None):
        base = self.root / "manual-review-vetoes"
        current = {path: self.signature(path) for path in base.glob("*/*/seed-*/*.json")}
        changed = [
            path
            for path in self.previous.keys() | current.keys()
            if self.previous.get(path) != current.get(path)
        ]
        self.previous = current
        affected = set()
        for path in changed:
            family, number, label, _ = path.relative_to(base).parts
            if label.removeprefix("seed-").isdigit():
                affected.add((family, number, int(label.removeprefix("seed-"))))
        for family, number, seed in affected:
            parent = self.root / "specialist-reviews" / family / number
            for review_base in (parent / f"seed-{seed}", parent / "comparison"):
                cache.invalidate(review_base)
                if manual_blocks is not None:
                    # These are pre-request local failures only. Retained API
                    # responses still control whether a provider retry is safe.
                    manual_blocks.pop(review_base, None)
        return [
            {"family": family, "sample": number, "seed": seed}
            for family, number, seed in sorted(affected)
        ]


def _utc_unix(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, TypeError, ValueError):
        return 0


def _request_fingerprint(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()


def _evidence_pin(root, path):
    return {"path": path.relative_to(root).as_posix(), "sha256": sha256(path)}


def _verified_evidence(root, pin):
    if Path(pin["path"]).is_absolute():
        raise ValueError("Authentication evidence paths must be campaign-relative")
    path = root / pin["path"]
    if not path.resolve().is_relative_to(root.resolve()) or sha256(path) != pin["sha256"]:
        raise ValueError("Authentication retry evidence changed or escaped the campaign")
    return path


def _auth_retry(cache, base, last, current, policy):
    """A 401 needs a one-use grant or strictly later same-model recovery evidence."""
    response = last["response"]
    error = response.get("error", "Prior authentication rejection")
    if (
        "Google HTTP 401:" not in error
        or response.get("interaction_id")
        or last["raw_exists"]
        or not cache.root
    ):
        return None, error
    directory = last["path"]
    destination = base / f"attempt-{last['attempt'] + 1:02d}"
    if (destination / "response.json").exists():
        return None, "Authentication retry grant already used; inspect its next response"
    current = [
        r for r in current if r["response"].get("request_sha256") == response.get("request_sha256")
    ]
    maximum = policy["known_http_attempt_limit"] if policy else 12
    if len(current) >= maximum:
        return None, f"exhausted: authentication retry exceeds overall {maximum}-attempt allowance"
    auth_retries = sum(
        read(r["path"] / "explicit-retry-parent.json").get("reason_category")
        == "isolated-authentication-401"
        for r in current
        if (r["path"] / "explicit-retry-parent.json").exists()
    )
    if auth_retries >= 3:
        return None, "exhausted: three isolated authentication retries for this input"
    grant_path = directory / "explicit-retry-grant.json"
    try:
        request_path = directory / "request.json"
        request = read(request_path)
        fingerprint = _request_fingerprint(request)
        if fingerprint != response.get("request_sha256"):
            raise ValueError("Authentication retry's saved request fingerprint changed")
        failure_end = _utc_unix(response.get("finished_at_utc")) or cache.auth_failure_observed.get(
            directory
        )
        if not grant_path.exists():
            auth_limit = (policy or {}).get("isolated_auth_retry_limit", 0)
            witness = cache.auth_successes.get(request.get("model"))
            if not auth_limit or not witness or not failure_end:
                return None, error
            if auth_retries >= auth_limit:
                return None, f"exhausted: isolated authentication retry allowance ({auth_limit})"
            if _utc_unix(witness["started_at_utc"]) <= failure_end:
                return None, "Authentication rejected; awaiting a later-started same-model success"
            grant = {
                "version": 1,
                "approved": True,
                "authorization": "opt-in isolated authentication recovery policy",
                "allowed_http_status": 401,
                "response_sha256": sha256(directory / "response.json"),
                "request_sha256": fingerprint,
                "requested_model": request["model"],
                "next_attempt": last["attempt"] + 1,
                "maximum_uses": 1,
                "failure_completed_unix": failure_end,
                "success_witness": witness,
                "evidence": [witness["response"], witness["request"]],
                "policy_sha256": policy["policy_sha256"],
                "cooldown_seconds": min(900, 60 * 2**auth_retries),
                "eligible_after_unix": time.time() + min(900, 60 * 2**auth_retries),
                "original_response_preserved": True,
            }
            _write_once(grant_path, grant)
        grant = read(grant_path)
        if grant.get("authorization") == "opt-in isolated authentication recovery policy":
            auth_limit = (policy or {}).get("isolated_auth_retry_limit", 0)
            if not auth_limit or auth_retries >= auth_limit:
                return None, "Isolated authentication recovery disabled or capped by current policy"
        if (
            grant.get("version") != 1
            or grant.get("approved") is not True
            or grant.get("allowed_http_status") != 401
            or grant.get("maximum_uses") != 1
            or grant.get("next_attempt") != last["attempt"] + 1
            or grant.get("request_sha256") != fingerprint
            or grant.get("requested_model") != request.get("model")
            or grant.get("response_sha256") != sha256(directory / "response.json")
            or not grant.get("evidence")
        ):
            raise ValueError("Exact authentication retry grant does not match retained failure")
        for pin in grant["evidence"]:
            _verified_evidence(cache.root, pin)
        witness = grant["success_witness"]
        success = read(_verified_evidence(cache.root, witness["response"]))
        successful_request = read(_verified_evidence(cache.root, witness["request"]))
        if (
            success.get("status") != "completed"
            or success.get("api_status") != "completed"
            or not success.get("output_sha256")
            or successful_request.get("model") != request.get("model")
            or _request_fingerprint(successful_request) != success.get("request_sha256")
            or _utc_unix(success.get("started_at_utc")) <= grant["failure_completed_unix"]
        ):
            raise ValueError("Authentication retry lacks a later-started same-model success")
        if time.time() < grant.get("eligible_after_unix", 0):
            return None, "cooldown: isolated authentication retry with verified recovery"
        if response.get("kind") == "image":
            old, new = directory / "correction.txt", destination / "correction.txt"
            if new.exists() and (not old.exists() or new.read_bytes() != old.read_bytes()):
                raise ValueError("Authentication image retry correction changed")
            if old.exists() and not new.exists():
                new.parent.mkdir(parents=True, exist_ok=True)
                new.write_bytes(old.read_bytes())
        _write_once(
            destination / "explicit-retry-parent.json",
            {
                "version": 1,
                "reason_category": "isolated-authentication-401",
                "request_sha256": fingerprint,
                "parent_response_sha256": grant["response_sha256"],
                "parent_attempt": last["attempt"],
                "next_attempt": grant["next_attempt"],
                "grant": _evidence_pin(cache.root, grant_path),
                "success_witness": witness,
                "maximum_uses": 1,
            },
        )
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return None, f"Authentication retry blocked: {exc}"
    return last["attempt"] + 1, None


def _reviewed_unknown_retry(cache, base, last, policy):
    """Explicit one-use recovery for reviewed image timeouts or incomplete video reads."""
    response = last["response"]
    error = response.get("error", "Provider outcome remains unknown")
    directory = last["path"]
    grant_path = directory / "reviewed-unknown-grant.json"
    if not grant_path.exists() or not cache.root:
        return None, error
    destination = base / f"attempt-{last['attempt'] + 1:02d}"
    if (destination / "response.json").exists():
        return None, "Reviewed unknown replacement grant already used; inspect its response"
    try:
        grant = read(grant_path)
        request = read(directory / "request.json")
        fingerprint = _request_fingerprint(request)
        image_timeout = (
            response.get("kind") == "image"
            and bool(response.get("local_deadline_seconds"))
            and "Provider outcome is unknown" in error
        )
        video_incomplete_read = (
            response.get("kind") == "video"
            and error == "IncompleteRead(0 bytes read)"
            and not response.get("http_error")
            and bool(response.get("finished_at_utc"))
            and (response.get("elapsed_s") or 0) > 0
            and grant.get("unknown_cause") == "video-incomplete-read"
        )
        if (
            not (image_timeout or video_incomplete_read)
            or response.get("status") != "request_failed_or_unknown"
            or response.get("interaction_id")
            or response.get("output_sha256")
            or last["raw_exists"]
            or any((directory / name).exists() for name in ("raw.jpg", "raw.mp4", "raw.txt"))
            or grant.get("version") != 1
            or grant.get("approved") is not True
            or grant.get("provider_outcome") != "unknown"
            or grant.get("possible_duplicate_work_acknowledged") is not True
            or grant.get("maximum_uses") != 1
            or grant.get("next_attempt") != last["attempt"] + 1
            or grant.get("response_sha256") != sha256(directory / "response.json")
            or grant.get("request_sha256") != fingerprint
            or fingerprint != response.get("request_sha256")
            or not grant.get("evidence")
        ):
            raise ValueError("Reviewed unknown grant does not match this retained unknown outcome")
        for pin in grant["evidence"]:
            _verified_evidence(cache.root, pin)
        stopped = read(_verified_evidence(cache.root, grant["stopped_worker_evidence"]))
        if (
            stopped.get("controller_stopped") is not True
            or stopped.get("workers_drained") is not True
            or stopped.get("active_jobs") != 0
            or stopped.get("provider_outcome") != "unknown"
            or stopped.get("request_directory") != str(directory.relative_to(cache.root))
            or stopped.get("response_sha256") != grant["response_sha256"]
            or (
                video_incomplete_read
                and (
                    stopped.get("raw_video_present") is not False
                    or stopped.get("resumable_interaction_id_present") is not False
                )
            )
        ):
            raise ValueError("Reviewed unknown replacement lacks stopped-worker evidence")
        same_input = [
            row
            for row in cache.rows(base)
            if not row["superseded"] and row["response"].get("request_sha256") == fingerprint
        ]
        if len(same_input) >= ((policy or {}).get("known_http_attempt_limit", 12)):
            return None, "exhausted: reviewed unknown replacement exceeds current-input allowance"
        if image_timeout:
            old, new = directory / "correction.txt", destination / "correction.txt"
            if not old.exists() or sha256(old) != grant.get("correction_sha256"):
                raise ValueError("Reviewed unknown replacement correction changed")
            if new.exists() and new.read_bytes() != old.read_bytes():
                raise ValueError("Reviewed unknown replacement destination correction changed")
            if not new.exists():
                new.parent.mkdir(parents=True, exist_ok=True)
                new.write_bytes(old.read_bytes())
        _write_once(
            destination / "explicit-retry-parent.json",
            {
                "version": 1,
                "reason_category": (
                    "reviewed-unknown-image-replacement"
                    if image_timeout
                    else "reviewed-unknown-video-incomplete-read-replacement"
                ),
                "request_sha256": fingerprint,
                "parent_response_sha256": grant["response_sha256"],
                "parent_attempt": last["attempt"],
                "next_attempt": grant["next_attempt"],
                "grant": _evidence_pin(cache.root, grant_path),
                "provider_outcome": "unknown",
                "possible_duplicate_work_acknowledged": True,
                "maximum_uses": 1,
            },
        )
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return None, f"Reviewed unknown replacement blocked: {exc}"
    return last["attempt"] + 1, None


def next_attempt(cache: StateCache, base: Path, limit: int, *, allow_new=False, policy=None):
    """Known transient HTTP responses get logged bounded retries; unknown outcomes block."""
    rows = cache.rows(base)
    if not rows:
        return 1, None
    for row in reversed(rows):
        if row.get("local_evidence_blocker"):
            return None, row["local_evidence_blocker"]
    last = rows[-1]
    response = last["response"]
    current = [row for row in rows if not row["superseded"]]
    boundary = max(
        (
            index + 1
            for index, row in enumerate(current)
            if row["response"].get("status") == "completed"
            and (row.get("review_stale") or (allow_new and not row["validation_failed"]))
        ),
        default=0,
    )
    current = current[boundary:]
    if policy and response.get("request_sha256"):
        current = [
            row
            for row in current
            if row["response"].get("request_sha256") == response["request_sha256"]
        ]
    used = len(current)
    if last["superseded"]:
        if used >= limit:
            return None, "Revised-input attempt allowance exhausted; inspect revision history"
        return last["attempt"] + 1, None
    if response.get("status") == "completed":
        if last.get("local_publication_repair") and last.get("validated_review"):
            return last["attempt"], None
        if last["validation_failed"] or last.get("review_stale"):
            invalid = sum(row["validation_failed"] for row in current)
            exhausted = (
                invalid >= policy["invalid_review_attempt_limit"] if policy else used >= limit
            )
            if exhausted:
                return (
                    None,
                    "exhausted: review validation/version retries; inspect retained response",
                )
            write_json(
                last["path"] / "retry-decision.json",
                {
                    "reason": "Completed review failed validation or refers to replaced evidence",
                    "original_raw_retained": True,
                    "next_attempt": last["attempt"] + 1,
                    "policy": "Explicit bounded review replacement; never invent missing checks.",
                },
            )
            return last["attempt"] + 1, None
        if allow_new:
            return (last["attempt"] + 1, None) if used < limit else (None, None)
        if last["postprocess_failed"]:
            return None, "Completed raw artifact needs manual postprocessing repair"
        return last["attempt"], None
    error = response.get("error", "Prior request is incomplete or unknown")
    if (last["path"] / "reviewed-unknown-grant.json").exists():
        return _reviewed_unknown_retry(cache, base, last, policy)
    if "Google HTTP 401:" in error:
        return _auth_retry(cache, base, last, current, policy)
    match = re.search(r"Google HTTP (429|500|502|503|504):", error)
    if policy:
        if not match or response.get("interaction_id") or last["raw_exists"]:
            return None, error
        maximum = policy["known_http_attempt_limit"]
        if used >= maximum:
            return (
                None,
                f"exhausted: known HTTP attempt allowance ({maximum}) for current input: {error}",
            )
        failures = sum(
            bool(re.search(r"Google HTTP (429|500|502|503|504):", row["response"].get("error", "")))
            for row in current
        )
        decision_path = last["path"] / "retry-policy-decision.json"
        if "retry_policy_decision" not in last:
            if decision_path.exists():
                decision = read(decision_path)
            else:
                delay = min(900, (300 if match[1] == "429" else 60) * 2 ** max(0, failures - 1))
                decision = {
                    "reason": f"Known Google HTTP {match[1]} under bounded operational policy",
                    "request_sha256": response.get("request_sha256"),
                    "policy_sha256": policy["policy_sha256"],
                    "current_input_attempts": used,
                    "known_http_failures": failures,
                    "attempt_limit": maximum,
                    "next_attempt": last["attempt"] + 1,
                    "cooldown_seconds": delay,
                    "eligible_after_unix": time.time() + delay,
                    "original_response_preserved": True,
                }
                write_json(decision_path, decision)
            last["retry_policy_decision"] = decision
        decision = last["retry_policy_decision"]
        if time.time() < decision["eligible_after_unix"]:
            return None, "cooldown: " + error
        return last["attempt"] + 1, None
    if not match or used >= limit:
        return None, error
    decision = last["path"] / "retry-decision.json"
    if "retry_decision" not in last:
        if decision.exists():
            last["retry_decision"] = read(decision)
        else:
            delay = (300 if match[1] == "429" else 45) * used
            record = {
                "reason": f"Bounded new attempt after observed Google HTTP {match[1]}",
                "original_outcome_preserved": True,
                "next_attempt": last["attempt"] + 1,
                "eligible_after_unix": time.time() + delay,
                "policy": "Known transient HTTP errors only; never repost no-ID local timeouts.",
            }
            write_json(decision, record)
            last["retry_decision"] = record
    if time.time() < last["retry_decision"]["eligible_after_unix"]:
        return None, "cooldown: " + error
    return last["attempt"] + 1, None


def image_quality_count(cache: StateCache, base: Path) -> int:
    """Count produced images, independently of request directory numbering."""
    return sum(
        row["response"].get("status") == "completed" and row["raw_exists"]
        for row in cache.rows(base)
        if not row["superseded"]
    )


def _write_once(path: Path, value: dict):
    if path.exists():
        if read(path) != value:
            raise ValueError(f"Immutable retry provenance changed: {path}")
    else:
        write_json(path, value)


def next_image_attempt(cache: StateCache, base: Path, limit: int, *, allow_new=False, policy=None):
    """Three produced references may each have six separate known transport retries."""
    rows = cache.rows(base)
    if not rows:
        return 1, None
    last = rows[-1]
    response = last["response"]
    produced = image_quality_count(cache, base)
    if last["superseded"]:
        return (
            (last["attempt"] + 1, None)
            if produced < limit
            else (None, "Reference quality allowance exhausted; inspect produced images")
        )
    if response.get("status") == "completed":
        if not last["raw_exists"] or last["postprocess_failed"]:
            _write_once(
                last["path"] / "local-repair-required.json",
                {
                    "stage": "images",
                    "response_preserved": True,
                    "raw_preserved": last["raw_exists"],
                    "automatic_new_provider_request": False,
                    "reason": (
                        "Completed image lacks valid local preparation; inspect postprocess failure"
                    ),
                    "resolution": (
                        "Repair reference.png locally and archive the active failure marker"
                    ),
                },
            )
            return None, "Completed raw image needs local postprocessing repair; no new POST"
        if not last["reference_exists"]:
            return last["attempt"], None
        if allow_new:
            return (
                (last["attempt"] + 1, None)
                if produced < limit
                else (None, "Reference quality allowance exhausted; inspect produced images")
            )
        return last["attempt"], None
    error = response.get("error", "Prior image request is incomplete or unknown")
    if (last["path"] / "reviewed-unknown-grant.json").exists():
        if produced >= limit:
            return None, "Reference quality allowance exhausted; inspect produced images"
        return _reviewed_unknown_retry(cache, base, last, policy)
    if "Google HTTP 401:" in error:
        if produced >= limit:
            return None, "Reference quality allowance exhausted; inspect produced images"
        current = [row for row in rows if not row["superseded"]]
        return _auth_retry(cache, base, last, current, policy)
    match = re.search(r"Google HTTP (429|500|502|503|504):", error)
    if not match or response.get("interaction_id") or last["raw_exists"]:
        return None, error
    if produced >= limit:
        return None, "Reference quality allowance exhausted; inspect produced images"
    lineage_path = last["path"] / "image-input-lineage.json"
    lineage = read(lineage_path) if lineage_path.exists() else {}
    origin = lineage.get("logical_input_origin_attempt")
    failures = 0
    for row in reversed(rows):
        if row["superseded"] or row["response"].get("status") == "completed":
            break
        if origin is not None and row["attempt"] < origin:
            break
        failures += 1
    # Failure 1 schedules retry 1; failure 7 means all six retries were used.
    maximum = policy["known_http_attempt_limit"] if policy else IMAGE_TRANSPORT_RETRIES + 1
    if failures >= maximum:
        return None, (
            f"exhausted: image transport allowance for this logical input "
            f"({maximum} attempts; {maximum - 1} retries)"
        )
    decision_path = last["path"] / "image-transport-decision.json"
    if "image_transport_decision" not in last:
        if decision_path.exists():
            decision = read(decision_path)
        else:
            delay = min(900, (300 if match[1] == "429" else 60) * 2 ** (failures - 1))
            decision = {
                "version": IMAGE_INPUT_VERSION,
                "reason": f"Known Google HTTP {match[1]}; no produced-image quality slot consumed",
                "parent_attempt": last["attempt"],
                "parent_request_sha256": response.get("request_sha256"),
                "logical_input_origin_attempt": origin or rows[-failures]["attempt"],
                "next_attempt": last["attempt"] + 1,
                "transport_retry_number": failures,
                "maximum_transport_retries": maximum - 1,
                "retry_policy_sha256": policy["policy_sha256"] if policy else None,
                "produced_images": produced,
                "cooldown_seconds": delay,
                "eligible_after_unix": time.time() + delay,
                "original_outcome_preserved": True,
            }
            write_json(decision_path, decision)
        last["image_transport_decision"] = decision
    decision = last["image_transport_decision"]
    if time.time() < decision["eligible_after_unix"]:
        return None, "cooldown: " + error
    destination = base / f"attempt-{last['attempt'] + 1:02d}"
    old_correction, correction = last["path"] / "correction.txt", destination / "correction.txt"
    if correction.exists() and (
        not old_correction.exists() or correction.read_bytes() != old_correction.read_bytes()
    ):
        return None, "Transport retry correction changed; inspect the new logical input"
    if old_correction.exists() and not correction.exists():
        correction.parent.mkdir(parents=True, exist_ok=True)
        correction.write_bytes(old_correction.read_bytes())
    _write_once(destination / "image-transport-parent.json", decision)
    return last["attempt"] + 1, None


def record_image_input(root: Path, directory: Path, request: dict):
    """Pin each logical image input; a transport retry must rebuild exactly it."""
    from .client import sanitized_request

    metadata = sanitized_request(request)
    fingerprint = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
    lineage = {
        "version": IMAGE_INPUT_VERSION,
        "request_sha256": fingerprint,
        "logical_input_origin_attempt": int(directory.name.split("-")[-1]),
        "classification": "new_quality_input",
    }
    parent_path = directory / "image-transport-parent.json"
    explicit_path = directory / "explicit-retry-parent.json"
    if explicit_path.exists():
        explicit = read(explicit_path)
        if explicit.get("request_sha256") != fingerprint:
            raise ValueError("Explicit image replacement request changed")
        prior_dir = directory.parent / f"attempt-{explicit['parent_attempt']:02d}"
        prior_lineage_path = prior_dir / "image-input-lineage.json"
        prior_lineage = read(prior_lineage_path) if prior_lineage_path.exists() else {}
        lineage.update(
            classification="same_input_" + explicit["reason_category"],
            logical_input_origin_attempt=prior_lineage.get(
                "logical_input_origin_attempt", explicit["parent_attempt"]
            ),
            parent_attempt=explicit["parent_attempt"],
            parent_request_sha256=fingerprint,
            parent_response_sha256=explicit["parent_response_sha256"],
        )
    if parent_path.exists():
        parent = read(parent_path)
        prior_dir = directory.parent / f"attempt-{parent['parent_attempt']:02d}"
        prior_request = read(prior_dir / "request.json")
        prior_hash = hashlib.sha256(json.dumps(prior_request, sort_keys=True).encode()).hexdigest()
        if parent.get("parent_request_sha256") != prior_hash:
            raise ValueError("Transport parent request does not match its preserved response")
        prior_lineage_file = prior_dir / "image-input-lineage.json"
        prior_lineage = read(prior_lineage_file) if prior_lineage_file.exists() else {}
        lineage.update(parent_attempt=parent["parent_attempt"], parent_request_sha256=prior_hash)
        if fingerprint == prior_hash:
            lineage.update(
                classification="same_input_transport_retry",
                logical_input_origin_attempt=prior_lineage.get(
                    "logical_input_origin_attempt", parent["logical_input_origin_attempt"]
                ),
                transport_retry_number=parent["transport_retry_number"],
            )
        else:
            policy = root / "reference-geometry-policy.json"
            # Legacy failed requests predate the documented r2 geometry/native-
            # input amendment. Its first changed request is a NEW logical input,
            # never mislabeled as a retry. Subsequent lineage is strictly pinned.
            if prior_lineage or not policy.exists() or read(policy).get("enabled") is not True:
                raise ValueError(
                    "Transport retry request changed; explicit input revision required"
                )
            provenance = {str(policy.relative_to(root)): sha256(policy)}
            for path in sorted((root / "preflight").glob("code-at-resume*.json")):
                provenance[str(path.relative_to(root))] = sha256(path)
            lineage.update(
                classification="documented_legacy_policy_amendment",
                amendment_provenance=provenance,
                transport_retry_number=0,
                reason="First changed input under the documented reference geometry policy",
            )
    _write_once(directory / "image-input-lineage.json", lineage)
    return lineage


def image_worker(root: Path, family: str, number: str, attempt: int):
    """Use the existing image worker with a pre-POST logical-input fingerprint guard."""
    from . import benchmark_pipeline

    original = benchmark_pipeline.generate

    def guarded(request, directory, kind, ledger, budget):
        record_image_input(root, directory, request)
        return original(request, directory, kind, ledger, budget)

    benchmark_pipeline.generate = guarded
    try:
        benchmark_pipeline.worker(root, "images", family, number, attempt)
    finally:
        benchmark_pipeline.generate = original


def persist_drained_state(root: Path):
    """Call only after every active worker future has been processed."""
    path = root / "campaign-state.json"
    state = read(path) if path.exists() else {}
    state.update(
        active_jobs=0,
        controller_status="drained",
        controller_drained_at_unix=time.time(),
        drain_note=(
            "All dispatched worker futures were processed. Counts and sample rows retain "
            "their last scan; only active_jobs and drain fields were refreshed."
        ),
    )
    write_json(path, state)


def execute(root: Path, job: Job, long_source: bool):
    job.directory.mkdir(parents=True, exist_ok=True)
    response = job.directory / "response.json"
    if job.stage == "comparison":
        from .selection_review import latest_review, publish_selection

        valid = latest_review(root, job.family, job.number, "comparison")
        if valid == job.directory:
            publish_selection(root, job.family, job.number, valid)
            # Only a verified comparison's local publication is repaired here.
            # Keep the failure history but remove its active blocking marker.
            failure = job.directory / "postprocess-failure.json"
            if failure.exists():
                failure.replace(job.directory / "postprocess-failure-repaired.json")
            return {
                "stage": job.stage,
                "family": job.family,
                "sample": job.number,
                "seed": job.seed,
                "attempt": job.attempt,
                "exit_code": 0,
                "directory": str(job.directory.relative_to(root)),
                "finished_unix": time.time(),
                "local_publication_repair": True,
                "provider_request": False,
            }
    arguments = [
        "--root",
        str(root),
        "--family",
        job.family,
        "--sample",
        job.number,
        "--attempt",
        str(job.attempt),
    ]
    if job.stage == "images":
        module = "scripts.natural_omni.campaign"
    elif job.stage in {"plans", "image-reviews"}:
        module = "scripts.natural_omni.benchmark_pipeline"
        arguments += ["--stage", job.stage]
    elif job.stage == "videos":
        module = "scripts.natural_omni.campaign_media"
        arguments += ["--seed", str(job.seed)]
    else:
        module = "scripts.natural_omni.selection_review"
        arguments += ["--stage", job.stage]
        if job.seed is not None:
            arguments += ["--seed", str(job.seed)]
    command = [
        sys.executable,
        "-m",
        module,
        "image-worker" if job.stage == "images" else "worker",
        *arguments,
    ]
    # Preserve the client's 1200-second HTTP bound plus processing time. Long
    # sources serialize two segment calls; r3's 2850-second grace covers drain.
    timeout = 2700 if job.stage == "videos" and long_source else 1350
    code = bounded_run(command, timeout, response)
    if code and response.exists() and read(response).get("status") == "completed":
        write_json(
            job.directory / "postprocess-failure.json",
            {
                "exit_code": code,
                "note": "Raw API artifact complete; repair locally before retrying.",
            },
        )
    return {
        "stage": job.stage,
        "family": job.family,
        "sample": job.number,
        "seed": job.seed,
        "attempt": job.attempt,
        "exit_code": code,
        "directory": str(job.directory.relative_to(root)),
        "finished_unix": time.time(),
    }


def run(root: Path, workers: int, phase: str = "all", stop_after: int | None = None):
    root = root.resolve()
    manifest = read(root / "manifest.json")
    approval = read(root / "preflight/domain-approval.json")
    if (
        approval.get("approved") is not True
        or approval["domain_catalog_sha256"] != manifest["domain_catalog_sha256"]
        or sha256(root / "domain-catalog.json") != manifest["domain_catalog_sha256"]
    ):
        raise ValueError("Natural-domain catalog must be reviewed and frozen before generation")
    if len(manifest["samples"]) != 500 or len(manifest["seeds"]) != 5:
        raise ValueError("Campaign requires 500 sources and five seeds")
    coverage = read(root / "preflight/coverage.json")
    if coverage["sources"] != 500 or coverage["videos"] != 2500:
        raise ValueError("Full source preparation must finish before generation")
    for item in manifest["samples"]:
        if not item["video_edit_eligible"]:
            segments = root / "segments" / item["family"] / item["sample"] / "manifest.json"
            if not segments.exists():
                raise ValueError("Long source segments must be prepared before seed workers start")
    from .selection_review import review_parent

    cache = StateCache(root)
    manual_veto_watch = ManualVetoWatch(root)
    manual_veto_watch.refresh(cache)
    selections = {}
    frozen = set()
    manual_blocks = {}
    configured_limits = dispatch_limits(root)
    configured_retry_policy = retry_policy(root)
    last_limits_check = time.monotonic()
    stop = [False]
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.__setitem__(0, True))
    with (root / "controller.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            active = {}
            last_report = 0
            idle_start = None
            video_limit = 8
            api_pause_until = 0
            while True:
                if time.monotonic() - last_limits_check >= 30:
                    refreshed = manual_veto_watch.refresh(cache, manual_blocks)
                    if refreshed:
                        with (root / "controller-events.jsonl").open("a") as output:
                            output.write(
                                json.dumps(
                                    {
                                        "stage": "manual-veto-cache-refresh",
                                        "affected_candidates": refreshed,
                                        "source_inventory_generation_reused": True,
                                        "finished_unix": time.time(),
                                    }
                                )
                                + "\n"
                            )
                    updated_limits = dispatch_limits(root)
                    updated_retry_policy = retry_policy(root)
                    if updated_limits != configured_limits:
                        with (root / "controller-events.jsonl").open("a") as output:
                            output.write(
                                json.dumps(
                                    {
                                        "stage": "dispatch-limits",
                                        "previous": configured_limits,
                                        "current": updated_limits,
                                        "finished_unix": time.time(),
                                    }
                                )
                                + "\n"
                            )
                        configured_limits = updated_limits
                    if updated_retry_policy != configured_retry_policy:
                        with (root / "controller-events.jsonl").open("a") as output:
                            output.write(
                                json.dumps(
                                    {
                                        "stage": "retry-policy",
                                        "previous": configured_retry_policy,
                                        "current": updated_retry_policy,
                                        "finished_unix": time.time(),
                                    }
                                )
                                + "\n"
                            )
                        configured_retry_policy = updated_retry_policy
                    last_limits_check = time.monotonic()
                for future in list(active):
                    if not future.done():
                        continue
                    job = active.pop(future)
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = {
                            "stage": job.stage,
                            "family": job.family,
                            "sample": job.number,
                            "seed": job.seed,
                            "attempt": job.attempt,
                            "error": str(exc),
                            "exit_code": 1,
                        }
                    cache.invalidate(job.base)
                    if job.stage in {"videos", "source-contract", "inventory", "candidate"}:
                        if job.stage == "source-contract":
                            for seed in manifest["seeds"]:
                                cache.invalidate(
                                    review_parent(root, job.family, job.number, "candidate", seed)
                                )
                        elif job.stage == "videos":
                            cache.invalidate(
                                review_parent(root, job.family, job.number, "inventory", job.seed)
                            )
                            cache.invalidate(
                                review_parent(root, job.family, job.number, "candidate", job.seed)
                            )
                        elif job.stage == "inventory":
                            cache.invalidate(
                                review_parent(root, job.family, job.number, "candidate", job.seed)
                            )
                        cache.invalidate(review_parent(root, job.family, job.number, "comparison"))
                    response_file = job.directory / "response.json"
                    if response_file.exists():
                        response = read(response_file)
                        cache.observe_response(job.directory, response)
                        if "Google HTTP 429:" in response.get("error", ""):
                            video_limit = max(2, video_limit // 2)
                            api_pause_until = max(api_pause_until, time.time() + 300)
                    elif result.get("exit_code"):
                        manual_blocks[job.base] = "Worker failed before request; inspect worker log"
                    with (root / "controller-events.jsonl").open("a") as output:
                        output.write(json.dumps(result) + "\n")
                    print(json.dumps(result), flush=True)
                    if job.stage in {"images", "videos"}:
                        domain = next(
                            s["natural_domain"]["domain_id"]
                            for s in manifest["samples"]
                            if (s["family"], s["sample"]) == (job.family, job.number)
                        )
                        with (root / "domain-use-events.jsonl").open("a") as output:
                            output.write(json.dumps({**result, "domain_id": domain}) + "\n")
                if stop[0]:
                    if not active:
                        persist_drained_state(root)
                        break
                    time.sleep(2)
                    continue
                busy = {job.base for job in active.values()}
                ready = []
                blocked = []
                records = []
                counts = Counter()

                def queue(base, stage, item, *, seed=None, allow_new=False, limit=None):
                    if base in busy:
                        return
                    if base in manual_blocks:
                        blocked.append(
                            {"path": str(base.relative_to(root)), "reason": manual_blocks[base]}
                        )
                        return
                    if stage == "images":
                        attempt, error = next_image_attempt(
                            cache,
                            base,
                            manifest["reference_attempt_limit"],
                            allow_new=allow_new,
                            policy=configured_retry_policy,
                        )
                    else:
                        attempt, error = next_attempt(
                            cache,
                            base,
                            limit or manifest["technical_attempt_limit"],
                            allow_new=allow_new,
                            policy=configured_retry_policy,
                        )
                    if error:
                        blocked.append({"path": str(base.relative_to(root)), "reason": error})
                    if attempt is not None:
                        ready.append(
                            (
                                Job(stage, item["family"], item["sample"], attempt, base, seed),
                                not item["video_edit_eligible"],
                            )
                        )

                for item in manifest["samples"]:
                    family, number = item["family"], item["sample"]
                    key = (family, number)
                    plan_base = root / "plans" / family / number
                    image_base = root / "images" / family / number
                    image_review_base = root / "image-reviews" / family / number
                    source_review_base = review_parent(root, family, number, "source-contract")
                    plan = cache.done(plan_base, "plans")
                    contract = cache.done(source_review_base, "source-contract")
                    if not plan:
                        queue(plan_base, "plans", item)
                    if not contract:
                        queue(source_review_base, "source-contract", item)
                    counts["plans"] += bool(plan)
                    counts["source_contracts"] += bool(contract)
                    selection_path = root / "selections" / family / f"{number}.json"
                    if key not in selections:
                        selections[key] = read(selection_path) if selection_path.exists() else None
                    selection = selections[key]
                    if plan and not selection and phase != "analysis":
                        image = cache.done(image_base, "images")
                        if image is None:
                            queue(image_base, "images", item)
                        else:
                            matching = []
                            for row in cache.rows(image_review_base):
                                evidence_path = row["path"] / "evidence.json"
                                if "evidence" not in row:
                                    row["evidence"] = (
                                        read(evidence_path) if evidence_path.exists() else {}
                                    )
                                if row["evidence"].get("image_attempt") == str(
                                    image.relative_to(root)
                                ):
                                    matching.append(row)
                            reviewed = next(
                                (
                                    row
                                    for row in reversed(matching)
                                    if row["response"].get("status") == "completed"
                                    and row["raw_exists"]
                                    and not row["validation_failed"]
                                    and not row["postprocess_failed"]
                                ),
                                None,
                            )
                            if reviewed is None:
                                queue(
                                    image_review_base,
                                    "image-reviews",
                                    item,
                                    allow_new=not matching,
                                    limit=12,
                                )
                            else:
                                if "assessment" not in reviewed:
                                    from .reference_assessment import assessment

                                    reviewed["assessment"] = assessment(
                                        root, reviewed["path"], item
                                    )
                                if (
                                    not reviewed["assessment"]["usable"]
                                    and image_quality_count(cache, image_base)
                                    < manifest["reference_attempt_limit"]
                                ):
                                    next_index = cache.rows(image_base)[-1]["attempt"] + 1
                                    correction = (
                                        image_base / f"attempt-{next_index:02d}/correction.txt"
                                    )
                                    if (
                                        image_base not in busy
                                        and cache.rows(image_base)[-1]["response"].get("status")
                                        == "completed"
                                        and not correction.exists()
                                    ):
                                        correction.parent.mkdir(parents=True, exist_ok=True)
                                        correction.write_text(reviewed["assessment"]["correction"])
                                    queue(
                                        image_base,
                                        "images",
                                        item,
                                        allow_new=True,
                                        limit=manifest["reference_attempt_limit"],
                                    )
                                else:
                                    selection = image_selection(root, family, number)
                                    if selection:
                                        write_json(selection_path, selection)
                                        selections[key] = selection
                    counts["references"] += bool(selection)
                    entry = {
                        "family": family,
                        "sample": number,
                        "task": item["task"],
                        "domain_id": item["natural_domain"]["domain_id"],
                        "reference": selection["image_attempt"] + "/reference.png"
                        if selection
                        else None,
                        "candidates": [],
                    }
                    if selection and phase == "all" and key not in frozen:
                        freeze(root, family, number)
                        frozen.add(key)
                    reviewed_count = 0
                    for seed in manifest["seeds"]:
                        base = root / "videos" / family / number / f"seed-{seed}"
                        video = cache.done(base, "videos")
                        inventory_base = review_parent(root, family, number, "inventory", seed)
                        inventory = cache.done(inventory_base, "inventory")
                        reviewer_base = review_parent(root, family, number, "candidate", seed)
                        review = cache.done(reviewer_base, "candidate")
                        counts["videos"] += bool(video)
                        counts["candidate_inventories"] += bool(inventory)
                        counts["candidate_reviews"] += bool(review)
                        reviewed_count += bool(review)
                        entry["candidates"].append(
                            {
                                "seed": seed,
                                "video": str((video / "raw.mp4").relative_to(root))
                                if video
                                else None,
                                "review": str((review / "review.json").relative_to(root))
                                if review
                                else None,
                                "inventory": str((inventory / "review.json").relative_to(root))
                                if inventory
                                else None,
                            }
                        )
                        if selection and phase == "all":
                            if not video:
                                queue(base, "videos", item, seed=seed)
                            elif not inventory:
                                queue(inventory_base, "inventory", item, seed=seed)
                            elif contract and not review:
                                queue(reviewer_base, "candidate", item, seed=seed)
                    comparison_base = review_parent(root, family, number, "comparison")
                    comparison = cache.done(comparison_base, "comparison")
                    counts["selections"] += bool(comparison)
                    if reviewed_count == 5 and not comparison and phase == "all":
                        queue(comparison_base, "comparison", item)
                    entry["selection"] = (
                        f"best-of-five/{family}/{number}.json" if comparison else None
                    )
                    records.append(entry)
                if phase == "analysis":
                    ready = [
                        (j, long) for j, long in ready if j.stage in {"plans", "source-contract"}
                    ]
                elif phase == "references":
                    ready = [
                        (j, long)
                        for j, long in ready
                        if j.stage in {"plans", "source-contract", "images", "image-reviews"}
                    ]
                priority = {
                    "comparison": 0,
                    "candidate": 1,
                    "inventory": 2,
                    "videos": 2,
                    "image-reviews": 3,
                    "images": 4,
                    "source-contract": 5,
                    "plans": 6,
                }
                categories = Counter(
                    "video" if j.stage == "videos" else "image" if j.stage == "images" else "text"
                    for j in active.values()
                )
                stage_counts = Counter(j.stage for j in active.values())
                for job, long in sorted(ready, key=lambda pair: priority[pair[0].stage]):
                    if len(active) >= workers or time.time() < api_pause_until:
                        break
                    category = (
                        "video"
                        if job.stage == "videos"
                        else "image"
                        if job.stage == "images"
                        else "text"
                    )
                    limit = (
                        min(video_limit, configured_limits["video"])
                        if category == "video"
                        else configured_limits[category]
                    )
                    if categories[category] >= limit or stage_counts[job.stage] >= (
                        limit if category != "text" else max(1, (limit + 1) // 2)
                    ):
                        continue
                    active[pool.submit(execute, root, job, long)] = job
                    categories[category] += 1
                    stage_counts[job.stage] += 1
                status = {
                    "updated_unix": time.time(),
                    "expected_videos": 2500,
                    "expected_selections": 500,
                    "counts": dict(counts),
                    "active_jobs": len(active),
                    "phase": phase,
                    "blocked": blocked,
                    "video_concurrency_limit": video_limit,
                    "configured_dispatch_limits": configured_limits,
                    "configured_retry_policy": configured_retry_policy,
                    "api_pause_until_unix": api_pause_until,
                    "quality_certified": False,
                    "samples": records,
                }
                if time.monotonic() - last_report >= 30:
                    write_json(root / "campaign-state.json", status)
                    print(
                        json.dumps(
                            {"counts": dict(counts), "active": len(active), "blocked": len(blocked)}
                        ),
                        flush=True,
                    )
                    last_report = time.monotonic()
                complete = (
                    counts["selections"] == 500
                    if phase == "all"
                    else (
                        counts["references"] == 500
                        if phase == "references"
                        else counts["plans"] == 500 and counts["source_contracts"] == 500
                    )
                )
                if complete or (stop_after and counts["videos"] >= stop_after):
                    write_json(root / "campaign-state.json", status)
                    stop[0] = True
                if not active and not ready:
                    if idle_start is None:
                        idle_start = time.monotonic()
                    if time.monotonic() - idle_start > 900:
                        write_json(root / "campaign-state.json", status)
                        print("No runnable work; preserved unresolved outcomes.", flush=True)
                        return
                else:
                    idle_start = None
                time.sleep(3)
    print("Controller drained and stopped.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "image-worker"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--workers", type=int, choices=range(1, 33), default=16)
    parser.add_argument("--phase", choices=["all", "analysis", "references"], default="all")
    parser.add_argument("--stop-after", type=int)
    parser.add_argument("--family")
    parser.add_argument("--sample")
    parser.add_argument("--attempt", type=int)
    args = parser.parse_args()
    if args.command == "image-worker":
        if not args.family or not args.sample or not args.attempt or args.attempt < 1:
            parser.error("image-worker requires --family, --sample and a positive --attempt")
        image_worker(args.root, args.family, args.sample, args.attempt)
    else:
        run(args.root, args.workers, args.phase, args.stop_after)


if __name__ == "__main__":
    main()
