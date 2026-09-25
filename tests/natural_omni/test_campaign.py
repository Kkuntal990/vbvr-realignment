"""Coverage and retry-state contracts for the full benchmark campaign."""

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

import pytest

from scripts.natural_omni.campaign import (
    Job,
    ManualVetoWatch,
    StateCache,
    dispatch_limits,
    execute,
    image_quality_count,
    image_worker,
    next_attempt,
    next_image_attempt,
    persist_drained_state,
    record_image_input,
    retry_policy,
)
from scripts.natural_omni.campaign_data import SPLITS, select_all
from scripts.natural_omni.client import write_json


def benchmark_files():
    return [
        f"{split}/G-{offset + family}_task/{number:05d}/ground_truth.mp4"
        for offset, split in zip((0, 50), SPLITS, strict=True)
        for family in range(50)
        for number in range(5)
    ]


def test_operational_dispatch_configuration_is_bounded_and_does_not_edit_manifest(tmp_path):
    assert dispatch_limits(tmp_path) == {"video": 8, "image": 2, "text": 6}
    write_json(tmp_path / "dispatch-limits.json", {"text": 12})
    assert dispatch_limits(tmp_path) == {"video": 8, "image": 2, "text": 12}
    assert not (tmp_path / "manifest.json").exists()
    write_json(tmp_path / "dispatch-limits.json", {"text": 25})
    with pytest.raises(ValueError, match="Dispatch limits"):
        dispatch_limits(tmp_path)


def test_all_original_ids_retained_instead_of_first_two_or_content_deduplication():
    selected = select_all(benchmark_files())
    assert len(selected) == 500
    assert Counter(s["split"] for s in selected) == {split: 250 for split in SPLITS}
    assert set(Counter(s["family"] for s in selected).values()) == {5}
    assert select_all(list(reversed(benchmark_files()))) == selected
    with pytest.raises(ValueError, match="Missing or duplicate"):
        select_all(benchmark_files()[:-1])


def test_unknown_provider_outcome_blocks_automatic_post(tmp_path):
    write_json(
        tmp_path / "attempt-01/response.json",
        {"status": "request_failed_or_unknown", "error": "Local deadline, no interaction ID"},
    )
    attempt, error = next_attempt(StateCache(), tmp_path, 3)
    assert attempt is None and "no interaction ID" in error
    assert not (tmp_path / "attempt-01/retry-decision.json").exists()


def test_explicit_supersession_preserves_old_media_and_queues_a_new_attempt(tmp_path):
    directory = tmp_path / "attempt-01"
    write_json(directory / "response.json", {"status": "completed", "kind": "video"})
    (directory / "raw.mp4").write_bytes(b"old output is retained")
    write_json(directory / "qa/verification.json", {"decode_passed": True})
    write_json(
        directory / "superseded.json", {"reason": "Reference geometry failed measured audit"}
    )
    cache = StateCache()
    assert cache.done(tmp_path, "videos") is None
    assert next_attempt(cache, tmp_path, 3) == (2, None)
    write_json(
        tmp_path / "attempt-02/response.json",
        {"status": "request_failed_or_unknown", "error": "Google HTTP 503: unavailable"},
    )
    assert (directory / "raw.mp4").read_bytes() == b"old output is retained"


def test_transient_retry_is_logged_delayed_and_bounded(tmp_path, monkeypatch):
    write_json(
        tmp_path / "attempt-01/response.json",
        {"status": "request_failed_or_unknown", "error": "Google HTTP 429: quota"},
    )
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    cache = StateCache()
    assert next_attempt(cache, tmp_path, 3)[0] is None
    assert (tmp_path / "attempt-01/retry-decision.json").exists()
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1301)
    assert next_attempt(cache, tmp_path, 3) == (2, None)
    write_json(
        tmp_path / "attempt-03/response.json",
        {"status": "request_failed_or_unknown", "error": "Google HTTP 503: unavailable"},
    )
    cache.invalidate(tmp_path)
    assert next_attempt(cache, tmp_path, 3)[0] is None


def test_invalid_completed_review_does_not_count_as_done(tmp_path):
    directory = tmp_path / "attempt-01"
    write_json(directory / "response.json", {"status": "completed", "kind": "text"})
    (directory / "raw.txt").write_text("{}")
    write_json(directory / "review.json", {})
    write_json(directory / "validation-error.json", {"error": "Missing intermediate checks"})
    cache = StateCache()
    assert cache.done(tmp_path, "source-contract") is None
    assert next_attempt(cache, tmp_path, 3) == (2, None)
    assert (directory / "raw.txt").read_text() == "{}"


def test_completed_raw_video_without_qa_reuses_attempt_for_local_repair(tmp_path):
    directory = tmp_path / "attempt-01"
    write_json(directory / "response.json", {"status": "completed", "kind": "video"})
    (directory / "raw.mp4").write_bytes(b"raw complete")
    cache = StateCache()
    assert cache.done(tmp_path, "videos") is None
    assert next_attempt(cache, tmp_path, 3) == (1, None)
    write_json(directory / "postprocess-failure.json", {"error": "Invalid video"})
    cache.invalidate(tmp_path)
    assert next_attempt(cache, tmp_path, 3)[0] is None


@pytest.mark.parametrize("publication", [None, {"already_written": True}])
def test_verified_comparison_publication_failure_is_repaired_without_api(
    tmp_path, monkeypatch, publication
):
    from scripts.natural_omni import selection_review

    base = tmp_path / "specialist-reviews/G-13/00000/comparison"
    directory = base / "attempt-01"
    write_json(directory / "response.json", {"status": "completed", "kind": "text"})
    (directory / "raw.txt").write_text("{}")
    write_json(directory / "review.json", {"validated": True})
    write_json(directory / "postprocess-failure.json", {"exit_code": 1})
    monkeypatch.setattr(selection_review, "latest_review", lambda *args: directory)
    monkeypatch.setattr(selection_review, "current_selection", lambda *args: publication)
    published = []
    monkeypatch.setattr(selection_review, "publish_selection", lambda *args: published.append(args))

    def forbid_provider(*args):
        pytest.fail("A publication repair must not launch a provider worker")

    monkeypatch.setattr("scripts.natural_omni.campaign.bounded_run", forbid_provider)
    cache = StateCache(tmp_path)
    assert cache.done(base, "comparison") is None
    assert next_attempt(cache, base, 3) == (1, None)
    result = execute(tmp_path, Job("comparison", "G-13", "00000", 1, base), False)
    assert result["provider_request"] is False
    assert published == [(tmp_path, "G-13", "00000", directory)]
    assert not (directory / "postprocess-failure.json").exists()
    assert (directory / "postprocess-failure-repaired.json").exists()


def image_attempt(base, attempt, *, completed=False, error="Google HTTP 500: high demand"):
    directory = base / f"attempt-{attempt:02d}"
    write_json(
        directory / "response.json",
        {
            "kind": "image",
            "status": "completed" if completed else "request_failed_or_unknown",
            "error": error,
        },
    )
    if completed:
        (directory / "raw.jpg").write_bytes(b"produced image")
        (directory / "reference.png").write_bytes(b"prepared image")
    return directory


def test_quality_limit_counts_three_produced_images_not_request_numbers(tmp_path):
    image_attempt(tmp_path, 1)
    image_attempt(tmp_path, 2)
    image_attempt(tmp_path, 3, completed=True)
    cache = StateCache()
    assert image_quality_count(cache, tmp_path) == 1
    assert next_image_attempt(cache, tmp_path, 3, allow_new=True) == (4, None)
    image_attempt(tmp_path, 4, completed=True)
    cache.invalidate(tmp_path)
    assert next_image_attempt(cache, tmp_path, 3, allow_new=True) == (5, None)
    image_attempt(tmp_path, 5, completed=True)
    cache.invalidate(tmp_path)
    assert image_quality_count(cache, tmp_path) == 3
    attempt, reason = next_image_attempt(cache, tmp_path, 3, allow_new=True)
    assert attempt is None and "quality allowance exhausted" in reason


def test_image_transport_has_six_retries_with_persistent_bounded_exponential_cooldown(
    tmp_path, monkeypatch
):
    clock = [1000]
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: clock[0])
    for index, expected_delay in enumerate([60, 120, 240, 480, 900, 900], start=1):
        directory = image_attempt(tmp_path, index)
        write_json(directory / "image-input-lineage.json", {"logical_input_origin_attempt": 1})
        assert next_image_attempt(StateCache(), tmp_path, 3)[0] is None
        decision = json.loads((directory / "image-transport-decision.json").read_text())
        assert decision["cooldown_seconds"] == expected_delay
        clock[0] += expected_delay + 1
        assert next_image_attempt(StateCache(), tmp_path, 3) == (index + 1, None)
        assert image_quality_count(StateCache(), tmp_path) == 0
    directory = image_attempt(tmp_path, 7)
    write_json(directory / "image-input-lineage.json", {"logical_input_origin_attempt": 1})
    attempt, error = next_image_attempt(StateCache(), tmp_path, 3)
    assert attempt is None and "6 retries" in error
    assert not (tmp_path / "attempt-08").exists()


def test_transport_copies_exact_correction_and_preserves_legacy_origin(tmp_path, monkeypatch):
    image_attempt(tmp_path, 1)
    failed = image_attempt(tmp_path, 2)
    (failed / "correction.txt").write_bytes(b"Move upwards.\nKeep object size.\n")
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    cache = StateCache()
    assert next_image_attempt(cache, tmp_path, 3)[0] is None
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 2000)
    assert next_image_attempt(cache, tmp_path, 3) == (3, None)
    assert (tmp_path / "attempt-03/correction.txt").read_bytes() == (
        failed / "correction.txt"
    ).read_bytes()
    metadata = json.loads((tmp_path / "attempt-03/image-transport-parent.json").read_text())
    assert metadata["logical_input_origin_attempt"] == 1
    assert metadata["transport_retry_number"] == 2
    assert (failed / "response.json").exists()


@pytest.mark.parametrize("with_id", [False, True])
def test_unknown_image_outcome_does_not_become_new_post(tmp_path, with_id):
    directory = image_attempt(tmp_path, 1, error="Local deadline, provider outcome unknown")
    if with_id:
        response = json.loads((directory / "response.json").read_text())
        response["interaction_id"] = "existing-provider-interaction"
        write_json(directory / "response.json", response)
    attempt, error = next_image_attempt(StateCache(), tmp_path, 3)
    assert attempt is None and "unknown" in error
    assert not (directory / "image-transport-decision.json").exists()


def test_completed_image_raw_is_reserved_for_local_repair_without_new_post(tmp_path):
    directory = image_attempt(tmp_path, 7, completed=True)
    (directory / "reference.png").unlink()
    assert next_image_attempt(StateCache(), tmp_path, 3) == (7, None)
    write_json(directory / "postprocess-failure.json", {"error": "Unexpected aspect ratio"})
    attempt, error = next_image_attempt(StateCache(), tmp_path, 3, allow_new=True)
    assert attempt is None and "local postprocessing repair" in error
    assert (directory / "local-repair-required.json").exists()
    assert (directory / "raw.jpg").read_bytes() == b"produced image"


def retry_input_case(tmp_path, *, legacy=False):
    base = tmp_path / "images/G-131/00003"
    parent, child = base / "attempt-01", base / "attempt-02"
    request = {"model": "image-model", "input": [{"type": "text", "text": "Exact original prompt"}]}
    fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    write_json(parent / "request.json", request)
    if not legacy:
        record_image_input(tmp_path, parent, request)
    write_json(
        child / "image-transport-parent.json",
        {
            "parent_attempt": 1,
            "parent_request_sha256": fingerprint,
            "transport_retry_number": 1,
            "logical_input_origin_attempt": 1,
        },
    )
    return parent, child, request


def test_transport_input_guard_preserves_exact_hash_and_rejects_later_changes(tmp_path):
    _, child, request = retry_input_case(tmp_path)
    lineage = record_image_input(tmp_path, child, request)
    assert lineage["classification"] == "same_input_transport_retry"
    assert lineage["logical_input_origin_attempt"] == 1
    write_json(tmp_path / "reference-geometry-policy.json", {"enabled": True})
    with pytest.raises(ValueError, match="Transport retry request changed"):
        record_image_input(tmp_path, child, {**request, "model": "changed-model"})


def test_documented_legacy_policy_change_is_new_input_not_transport_retry(tmp_path):
    parent, child, request = retry_input_case(tmp_path, legacy=True)
    write_json(tmp_path / "reference-geometry-policy.json", {"enabled": True})
    write_json(tmp_path / "preflight/code-at-resume-r2.json", {"amendment": "new native layout"})
    lineage = record_image_input(tmp_path, child, {**request, "input": [{"text": "New geometry"}]})
    assert lineage["classification"] == "documented_legacy_policy_amendment"
    assert lineage["logical_input_origin_attempt"] == 2
    assert lineage["transport_retry_number"] == 0
    assert lineage["request_sha256"] != lineage["parent_request_sha256"]
    assert "preflight/code-at-resume-r2.json" in lineage["amendment_provenance"]
    assert json.loads((parent / "request.json").read_text()) == request


def test_request_guard_blocks_provider_before_changed_input_can_be_sent(tmp_path, monkeypatch):
    from scripts.natural_omni import benchmark_pipeline

    _, child, request = retry_input_case(tmp_path)
    calls = []
    monkeypatch.setattr(benchmark_pipeline, "generate", lambda *args: calls.append(args))

    def fake_worker(*args):
        benchmark_pipeline.generate(
            {**request, "model": "changed-model"}, child, "image", tmp_path / "ledger.json", 10
        )

    monkeypatch.setattr(benchmark_pipeline, "worker", fake_worker)
    with pytest.raises(ValueError, match="Transport retry request changed"):
        image_worker(tmp_path, "G-131", "00003", 2)
    assert calls == []


def test_three_current_technical_attempts_remain_after_superseded_revision(tmp_path, monkeypatch):
    for index in range(1, 4):
        directory = image_attempt(tmp_path, index)
        write_json(directory / "superseded.json", {"revision": "old"})
    assert next_attempt(StateCache(), tmp_path, 3) == (4, None)
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    for index in [4, 5]:
        image_attempt(tmp_path, index)
        cache = StateCache()
        assert next_attempt(cache, tmp_path, 3)[0] is None
        monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 5000)
        assert next_attempt(cache, tmp_path, 3) == (index + 1, None)
        monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    image_attempt(tmp_path, 6)
    assert next_attempt(StateCache(), tmp_path, 3)[0] is None


def test_drain_persists_zero_active_workers_without_claiming_counts_were_rescanned(tmp_path):
    state = {
        "active_jobs": 8,
        "counts": {"videos": 1},
        "updated_unix": 900,
        "samples": [{"id": "old"}],
    }
    write_json(tmp_path / "campaign-state.json", state)
    persist_drained_state(tmp_path)
    observed = json.loads((tmp_path / "campaign-state.json").read_text())
    assert observed["active_jobs"] == 0
    assert observed["controller_status"] == "drained"
    assert observed["counts"] == state["counts"]
    assert observed["samples"] == state["samples"]
    assert observed["updated_unix"] == 900
    assert "retain their last scan" in observed["drain_note"]


@pytest.mark.parametrize("explicit_new", [False, True])
def test_stale_completed_review_is_boundary_for_new_technical_retry_allowance(
    tmp_path, monkeypatch, explicit_new
):
    for index in range(1, 4):
        image_attempt(tmp_path, index)
    image_attempt(tmp_path, 4, completed=True)
    cache = StateCache()
    if not explicit_new:
        cache.rows(tmp_path)[-1]["review_stale"] = True
    assert next_attempt(cache, tmp_path, 3, allow_new=explicit_new) == (5, None)
    for index in [5, 6]:
        image_attempt(tmp_path, index)
        cache.invalidate(tmp_path)
        if not explicit_new:
            cache.rows(tmp_path)[3]["review_stale"] = True
        monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
        assert next_attempt(cache, tmp_path, 3, allow_new=explicit_new)[0] is None
        monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 5000)
        assert next_attempt(cache, tmp_path, 3, allow_new=explicit_new) == (index + 1, None)
    image_attempt(tmp_path, 7)
    cache.invalidate(tmp_path)
    if not explicit_new:
        cache.rows(tmp_path)[3]["review_stale"] = True
    assert next_attempt(cache, tmp_path, 3, allow_new=explicit_new)[0] is None


def operational_policy(root, maximum=12):
    write_json(
        root / "retry-policy.json",
        {"version": 1, "known_http_attempt_limit": maximum, "invalid_review_attempt_limit": 3},
    )
    return retry_policy(root)


def test_retry_policy_is_optional_bounded_and_reloadable(tmp_path):
    assert retry_policy(tmp_path) is None
    first = operational_policy(tmp_path)
    second = operational_policy(tmp_path, 6)
    assert first["known_http_attempt_limit"] == 12
    assert second["known_http_attempt_limit"] == 6
    assert second["policy_sha256"] != first["policy_sha256"]
    for invalid in [0, 13, True, "12"]:
        with pytest.raises(ValueError, match="Retry policy"):
            operational_policy(tmp_path, invalid)


def test_known_http_policy_allows_twelve_total_attempts_not_twelve_retries(tmp_path, monkeypatch):
    policy = operational_policy(tmp_path)
    clock = [1000]
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: clock[0])
    for index in range(1, 12):
        directory = tmp_path / f"attempt-{index:02d}"
        write_json(
            directory / "response.json",
            {
                "status": "request_failed_or_unknown",
                "error": "Google HTTP 500: high demand",
                "request_sha256": "same-logical-input",
            },
        )
        attempt, error = next_attempt(StateCache(), tmp_path, 3, policy=policy)
        assert attempt is None and error.startswith("cooldown:")
        decision = json.loads((directory / "retry-policy-decision.json").read_text())
        assert decision["cooldown_seconds"] == min(900, 60 * 2 ** (index - 1))
        assert decision["current_input_attempts"] == index
        clock[0] += decision["cooldown_seconds"] + 1
        assert next_attempt(StateCache(), tmp_path, 3, policy=policy) == (index + 1, None)
    write_json(
        tmp_path / "attempt-12/response.json",
        {
            "status": "request_failed_or_unknown",
            "error": "Google HTTP 503: capacity",
            "request_sha256": "same-logical-input",
        },
    )
    attempt, error = next_attempt(StateCache(), tmp_path, 3, policy=policy)
    assert attempt is None and error.startswith("exhausted:")
    assert "12" in error
    assert not (tmp_path / "attempt-13").exists()


def test_policy_counts_current_request_hash_and_preserves_old_failures(tmp_path, monkeypatch):
    policy = operational_policy(tmp_path)
    for index in range(1, 4):
        write_json(
            tmp_path / f"attempt-{index:02d}/response.json",
            {
                "status": "request_failed_or_unknown",
                "error": "Google HTTP 500: capacity",
                "request_sha256": "new-input" if index == 3 else "old-input",
            },
        )
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    assert next_attempt(StateCache(), tmp_path, 3, policy=policy)[0] is None
    decision = json.loads((tmp_path / "attempt-03/retry-policy-decision.json").read_text())
    assert decision["current_input_attempts"] == 1
    assert decision["request_sha256"] == "new-input"
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1061)
    assert next_attempt(StateCache(), tmp_path, 3, policy=policy) == (4, None)
    assert (tmp_path / "attempt-01/response.json").exists()


def test_policy_keeps_three_invalid_reviews_separate_from_capacity_failures(tmp_path):
    policy = operational_policy(tmp_path)
    for index in [1, 2]:
        write_json(
            tmp_path / f"attempt-{index:02d}/response.json",
            {
                "status": "request_failed_or_unknown",
                "error": "Google HTTP 500: capacity",
                "request_sha256": "same-input",
            },
        )
    for index in [3, 4, 5]:
        directory = tmp_path / f"attempt-{index:02d}"
        write_json(
            directory / "response.json",
            {
                "status": "completed",
                "kind": "text",
                "request_sha256": "same-input",
            },
        )
        (directory / "raw.txt").write_text("invalid structured review")
        write_json(directory / "validation-error.json", {"error": "Required checks absent"})
        attempt, error = next_attempt(StateCache(), tmp_path, 3, policy=policy)
        if index < 5:
            assert (attempt, error) == (index + 1, None)
        else:
            assert attempt is None and error.startswith("exhausted:")
    assert (tmp_path / "attempt-03/raw.txt").read_text() == "invalid structured review"


@pytest.mark.parametrize(
    "error", ["Local deadline, no interaction ID", "Google HTTP 401: authentication"]
)
def test_policy_never_globally_retries_unknown_outcomes_or_authentication(tmp_path, error):
    policy = operational_policy(tmp_path)
    write_json(
        tmp_path / "attempt-01/response.json",
        {
            "status": "request_failed_or_unknown",
            "error": error,
        },
    )
    assert next_attempt(StateCache(), tmp_path, 3, policy=policy) == (None, error)
    assert not (tmp_path / "attempt-01/retry-policy-decision.json").exists()


def test_image_transport_uses_policy_while_quality_limit_remains_three(tmp_path, monkeypatch):
    policy = operational_policy(tmp_path)
    for index in range(1, 8):
        directory = image_attempt(tmp_path, index)
        write_json(directory / "image-input-lineage.json", {"logical_input_origin_attempt": 1})
    assert next_image_attempt(StateCache(), tmp_path, 3)[0] is None
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    assert next_image_attempt(StateCache(), tmp_path, 3, policy=policy)[0] is None
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1901)
    assert next_image_attempt(StateCache(), tmp_path, 3, policy=policy) == (8, None)
    for index in [8, 9, 10]:
        image_attempt(tmp_path, index, completed=True)
    assert image_quality_count(StateCache(), tmp_path) == 3
    assert next_image_attempt(StateCache(), tmp_path, 3, allow_new=True, policy=policy)[0] is None


def auth_artifact(
    directory, *, completed=False, model="same-model", started=100, finished=200, kind="text"
):
    request = {"model": model, "input": "same exact input"}
    response = {
        "status": "completed" if completed else "request_failed_or_unknown",
        "api_status": "completed" if completed else None,
        "request_sha256": hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest(),
        "model": model,
        "kind": kind,
        "started_at_utc": datetime.fromtimestamp(started, timezone.utc).isoformat(),
        "finished_at_utc": datetime.fromtimestamp(finished, timezone.utc).isoformat(),
    }
    if completed:
        response["output_sha256"] = "real output hash is preserved by client"
    else:
        response["error"] = "Google HTTP 401: authentication rejected"
    write_json(directory / "request.json", request)
    write_json(directory / "response.json", response)
    return response


def auth_policy(root, limit=3):
    value = {
        "version": 1,
        "known_http_attempt_limit": 12,
        "invalid_review_attempt_limit": 3,
        "isolated_auth_retry_limit": limit,
    }
    write_json(root / "retry-policy.json", value)
    return retry_policy(root)


def manual_auth_grant(root, base):
    from scripts.natural_omni.campaign import _evidence_pin

    response = auth_artifact(base / "attempt-01")
    success_dir = root / "witness/attempt-01"
    auth_artifact(success_dir, completed=True, started=201, finished=250)
    witness = {
        "response": _evidence_pin(root, success_dir / "response.json"),
        "request": _evidence_pin(root, success_dir / "request.json"),
    }
    grant = {
        "version": 1,
        "approved": True,
        "allowed_http_status": 401,
        "response_sha256": hashlib.sha256(
            (base / "attempt-01/response.json").read_bytes()
        ).hexdigest(),
        "request_sha256": response["request_sha256"],
        "requested_model": "same-model",
        "next_attempt": 2,
        "maximum_uses": 1,
        "failure_completed_unix": 200,
        "success_witness": witness,
        "evidence": [witness["response"], witness["request"]],
    }
    write_json(base / "attempt-01/explicit-retry-grant.json", grant)
    return grant


def test_exact_manual_auth_grant_is_one_use_and_pins_client_request(tmp_path):
    base = tmp_path / "target"
    grant = manual_auth_grant(tmp_path, base)
    cache = StateCache(tmp_path)
    assert next_attempt(cache, base, 3) == (2, None)
    marker = json.loads((base / "attempt-02/explicit-retry-parent.json").read_text())
    assert marker["request_sha256"] == grant["request_sha256"]
    assert marker["parent_response_sha256"] == grant["response_sha256"]
    auth_artifact(base / "attempt-02", started=300, finished=400)
    # Even a stale cached parent may not reuse the grant after any child response.
    assert "already used" in next_attempt(cache, base, 3)[1]
    cache.invalidate(base)
    assert next_attempt(cache, base, 3)[0] is None


@pytest.mark.parametrize("changed", ["response", "request", "witness", "model", "time"])
def test_auth_grants_reject_changed_failure_request_or_recovery_evidence(tmp_path, changed):
    base = tmp_path / "target"
    grant = manual_auth_grant(tmp_path, base)
    if changed in {"response", "request"}:
        path = base / f"attempt-01/{changed}.json"
        value = json.loads(path.read_text())
        value["changed"] = True
        write_json(path, value)
    elif changed == "witness":
        write_json(tmp_path / "witness/attempt-01/response.json", {"status": "completed"})
    else:
        grant["requested_model" if changed == "model" else "failure_completed_unix"] = (
            "different-model" if changed == "model" else 999
        )
        write_json(base / "attempt-01/explicit-retry-grant.json", grant)
    attempt, error = next_attempt(StateCache(tmp_path), base, 3)
    assert attempt is None and "blocked:" in error
    assert not (base / "attempt-02/explicit-retry-parent.json").exists()


def test_auth_policy_requires_later_same_requested_model_observed_by_this_controller(
    tmp_path, monkeypatch
):
    base = tmp_path / "target"
    auth_artifact(base / "attempt-01")
    policy = auth_policy(tmp_path)
    cache = StateCache(tmp_path)
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    # Reading a historical success into rows cannot establish live recovery.
    witness = tmp_path / "witness/attempt-01"
    success = auth_artifact(witness, completed=True, started=201, finished=250)
    cache.rows(witness.parent)
    assert next_attempt(cache, base, 3, policy=policy)[0] is None
    early = auth_artifact(witness, completed=True, started=199, finished=250)
    cache.observe_response(witness, early)
    assert "later-started" in next_attempt(cache, base, 3, policy=policy)[1]
    wrong = auth_artifact(
        witness, completed=True, model="different-model", started=201, finished=250
    )
    cache.observe_response(witness, wrong)
    assert next_attempt(cache, base, 3, policy=policy)[0] is None
    auth_artifact(witness, completed=True, started=201, finished=250)
    cache.observe_response(witness, success)
    assert next_attempt(cache, base, 3, policy=policy)[1].startswith("cooldown:")
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1061)
    assert next_attempt(cache, base, 3, policy=auth_policy(tmp_path, 0))[0] is None
    assert not (base / "attempt-02/explicit-retry-parent.json").exists()
    assert next_attempt(cache, base, 3, policy=policy) == (2, None)
    assert (base / "attempt-01/response.json").exists()


def test_auth_recovery_remains_opt_in_and_blocked_without_later_success(tmp_path, monkeypatch):
    base = tmp_path / "target"
    auth_artifact(base / "attempt-01")
    cache = StateCache(tmp_path)
    witness = tmp_path / "witness/attempt-01"
    cache.observe_response(witness, auth_artifact(witness, completed=True, started=201))
    assert next_attempt(cache, base, 3, policy=operational_policy(tmp_path))[0] is None
    assert not (base / "attempt-01/explicit-retry-grant.json").exists()
    for invalid in [-1, 4, True]:
        with pytest.raises(ValueError):
            auth_policy(tmp_path, invalid)


def test_auth_policy_caps_three_retries_and_twelve_total_lineage_attempts(tmp_path, monkeypatch):
    base = tmp_path / "target"
    policy = auth_policy(tmp_path)
    clock = [1000]
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: clock[0])
    cache = StateCache(tmp_path)
    for index in range(1, 5):
        auth_artifact(base / f"attempt-{index:02d}", started=index * 100, finished=index * 100 + 20)
        witness = tmp_path / f"witness/attempt-{index:02d}"
        cache.observe_response(
            witness, auth_artifact(witness, completed=True, started=index * 100 + 21)
        )
        cache.invalidate(base)
        attempt, error = next_attempt(cache, base, 3, policy=policy)
        if index == 4:
            assert attempt is None and "exhausted: three" in error
            break
        assert attempt is None and error.startswith("cooldown:")
        clock[0] += 901
        assert next_attempt(cache, base, 3, policy=policy) == (index + 1, None)
    other = tmp_path / "overall"
    for index in range(1, 13):
        response = auth_artifact(other / f"attempt-{index:02d}")
        if index != 12:
            response["error"] = "Google HTTP 500: capacity"
            write_json(other / f"attempt-{index:02d}/response.json", response)
    assert "overall 12-attempt" in next_attempt(cache, other, 3, policy=policy)[1]


def test_image_auth_retry_preserves_correction_and_does_not_consume_quality(tmp_path, monkeypatch):
    base = tmp_path / "images"
    response = auth_artifact(base / "attempt-01", kind="image")
    (base / "attempt-01/correction.txt").write_text("exact correction")
    cache = StateCache(tmp_path)
    witness = tmp_path / "witness/attempt-01"
    cache.observe_response(
        witness, auth_artifact(witness, completed=True, started=201, kind="image")
    )
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1000)
    policy = auth_policy(tmp_path)
    assert next_image_attempt(cache, base, 3, policy=policy)[0] is None
    monkeypatch.setattr("scripts.natural_omni.campaign.time.time", lambda: 1061)
    assert next_image_attempt(cache, base, 3, policy=policy) == (2, None)
    assert (base / "attempt-02/correction.txt").read_text() == "exact correction"
    assert image_quality_count(cache, base) == 0
    marker = json.loads((base / "attempt-02/explicit-retry-parent.json").read_text())
    assert marker["request_sha256"] == response["request_sha256"]


@pytest.mark.parametrize(
    "stage,long_source,expected",
    [
        ("images", False, 1350),
        ("plans", False, 1350),
        ("source-contract", False, 1350),
        ("videos", False, 1350),
        ("videos", True, 2700),
    ],
)
def test_worker_deadline_leaves_time_for_client_http_outcome(
    tmp_path, monkeypatch, stage, long_source, expected
):
    observed = []
    monkeypatch.setattr(
        "scripts.natural_omni.campaign.bounded_run",
        lambda command, timeout, response: observed.append(timeout) or 0,
    )
    execute(tmp_path, Job(stage, "G-13", "00000", 1, tmp_path / "attempts", seed=101), long_source)
    assert observed == [expected]
    assert expected + 5 < 2850


def reviewed_unknown_grant(root, base):
    from scripts.natural_omni.campaign import _evidence_pin

    response = auth_artifact(base / "attempt-01", kind="image")
    response.update(
        local_deadline_seconds=600,
        error="Local wall-clock deadline. Provider outcome is unknown; no automatic POST retry.",
    )
    directory = base / "attempt-01"
    write_json(directory / "response.json", response)
    (directory / "correction.txt").write_text("preserve the exact correction")
    stopped = {
        "controller_stopped": True,
        "workers_drained": True,
        "active_jobs": 0,
        "provider_outcome": "unknown",
        "request_directory": str(directory.relative_to(root)),
        "response_sha256": hashlib.sha256((directory / "response.json").read_bytes()).hexdigest(),
    }
    evidence = root / "preflight/stopped-worker.json"
    write_json(evidence, stopped)
    grant = {
        "version": 1,
        "approved": True,
        "provider_outcome": "unknown",
        "possible_duplicate_work_acknowledged": True,
        "maximum_uses": 1,
        "next_attempt": 2,
        "response_sha256": stopped["response_sha256"],
        "request_sha256": response["request_sha256"],
        "correction_sha256": hashlib.sha256(
            (directory / "correction.txt").read_bytes()
        ).hexdigest(),
        "stopped_worker_evidence": _evidence_pin(root, evidence),
        "evidence": [_evidence_pin(root, evidence)],
    }
    write_json(directory / "reviewed-unknown-grant.json", grant)
    return grant


def test_explicit_unknown_replacement_preserves_uncertainty_input_and_one_use(tmp_path):
    base = tmp_path / "images"
    grant = reviewed_unknown_grant(tmp_path, base)
    cache = StateCache(tmp_path)
    assert next_image_attempt(cache, base, 3) == (2, None)
    marker = json.loads((base / "attempt-02/explicit-retry-parent.json").read_text())
    assert marker["provider_outcome"] == "unknown"
    assert marker["possible_duplicate_work_acknowledged"] is True
    assert marker["parent_response_sha256"] == grant["response_sha256"]
    assert marker["request_sha256"] == grant["request_sha256"]
    request = json.loads((base / "attempt-01/request.json").read_text())
    lineage = record_image_input(tmp_path, base / "attempt-02", request)
    assert lineage["logical_input_origin_attempt"] == 1
    assert lineage["classification"] == "same_input_reviewed-unknown-image-replacement"
    assert image_quality_count(cache, base) == 0
    response = auth_artifact(base / "attempt-02", kind="image")
    response.update(local_deadline_seconds=1350, error="Provider outcome is unknown")
    write_json(base / "attempt-02/response.json", response)
    assert "already used" in next_image_attempt(cache, base, 3)[1]
    cache.invalidate(base)
    assert next_image_attempt(cache, base, 3)[0] is None


@pytest.mark.parametrize(
    "changed",
    ["response", "correction", "live_worker", "unknown_not_acknowledged", "interaction_id"],
)
def test_unknown_replacement_requires_exact_evidence_and_stopped_worker(tmp_path, changed):
    base = tmp_path / "images"
    grant = reviewed_unknown_grant(tmp_path, base)
    if changed == "correction":
        (base / "attempt-01/correction.txt").write_text("different correction")
    elif changed == "live_worker":
        from scripts.natural_omni.campaign import _evidence_pin

        p = tmp_path / "preflight/stopped-worker.json"
        evidence = json.loads(p.read_text())
        evidence["workers_drained"] = False
        write_json(p, evidence)
        grant["stopped_worker_evidence"] = _evidence_pin(tmp_path, p)
        grant["evidence"] = [grant["stopped_worker_evidence"]]
        write_json(base / "attempt-01/reviewed-unknown-grant.json", grant)
    elif changed == "unknown_not_acknowledged":
        grant["possible_duplicate_work_acknowledged"] = False
        write_json(base / "attempt-01/reviewed-unknown-grant.json", grant)
    else:
        p = base / "attempt-01/response.json"
        response = json.loads(p.read_text())
        response["interaction_id" if changed == "interaction_id" else "changed"] = "different"
        write_json(p, response)
    attempt, error = next_image_attempt(StateCache(tmp_path), base, 3)
    assert attempt is None and "blocked:" in error
    assert not (base / "attempt-02/explicit-retry-parent.json").exists()


def reviewed_unknown_video_grant(root, base, change=None):
    from scripts.natural_omni.campaign import _evidence_pin

    directory = base / "attempt-01"
    response = auth_artifact(directory, kind="video", model="gemini-omni-1.1-flash")
    response.update(error="IncompleteRead(0 bytes read)", elapsed_s=606.74)
    changes = {
        "known_500": {"error": "Google HTTP 500: high demand"},
        "known_401": {"error": "Google HTTP 401: authentication"},
        "known_504": {"error": "Google HTTP 504: timeout"},
        "http_metadata": {"http_error": {"http_status": 500}},
        "other_unknown": {"error": "Local wall-clock deadline; Provider outcome is unknown"},
        "interaction_id": {"interaction_id": "resumable-provider-id"},
        "output_hash_without_file": {"output_sha256": "a" * 64},
        "text_kind": {"kind": "text"},
        "no_finish": {"finished_at_utc": None},
        "no_elapsed": {"elapsed_s": None},
    }
    response.update(changes.get(change, {}))
    write_json(directory / "response.json", response)
    stopped = {
        "controller_stopped": True,
        "workers_drained": change != "live_worker",
        "active_jobs": 0,
        "provider_outcome": "unknown",
        "request_directory": str(directory.relative_to(root)),
        "response_sha256": _evidence_pin(root, directory / "response.json")["sha256"],
        "raw_video_present": False,
        "resumable_interaction_id_present": False,
    }
    proof = root / "preflight/stopped-worker.json"
    write_json(proof, stopped)
    grant = {
        "version": 1,
        "approved": True,
        "unknown_cause": "other" if change == "wrong_cause" else "video-incomplete-read",
        "provider_outcome": "unknown",
        "possible_duplicate_work_acknowledged": change != "not_acknowledged",
        "maximum_uses": 1,
        "next_attempt": 2,
        "response_sha256": stopped["response_sha256"],
        "request_sha256": response["request_sha256"],
        "stopped_worker_evidence": _evidence_pin(root, proof),
        "evidence": [_evidence_pin(root, proof)],
    }
    write_json(directory / "reviewed-unknown-grant.json", grant)
    if change == "partial_output":
        (directory / "raw.mp4").write_bytes(b"partial retained media")
    if change == "changed_request":
        write_json(directory / "request.json", {"model": "different request"})
    return grant


def test_reviewed_unknown_video_requires_exact_one_use_guard_and_preserves_parent(tmp_path):
    base = tmp_path / "videos/G-131/00003/seed-101"
    grant = reviewed_unknown_video_grant(tmp_path, base)
    original = (base / "attempt-01/response.json").read_bytes()
    cache = StateCache(tmp_path)
    assert next_attempt(cache, base, 3, policy=operational_policy(tmp_path)) == (2, None)
    marker = json.loads((base / "attempt-02/explicit-retry-parent.json").read_text())
    assert marker["reason_category"] == "reviewed-unknown-video-incomplete-read-replacement"
    assert marker["provider_outcome"] == "unknown"
    assert marker["possible_duplicate_work_acknowledged"] is True
    assert marker["maximum_uses"] == 1
    assert marker["request_sha256"] == grant["request_sha256"]
    assert marker["parent_response_sha256"] == grant["response_sha256"]
    assert (base / "attempt-01/response.json").read_bytes() == original
    response = auth_artifact(base / "attempt-02", kind="video")
    response.update(error="IncompleteRead(0 bytes read)", elapsed_s=700)
    write_json(base / "attempt-02/response.json", response)
    assert "already used" in next_attempt(cache, base, 3)[1]
    cache.invalidate(base)
    assert next_attempt(cache, base, 3, policy=operational_policy(tmp_path))[0] is None
    assert not (base / "attempt-03").exists()


@pytest.mark.parametrize(
    "changed",
    [
        "known_500",
        "known_401",
        "known_504",
        "http_metadata",
        "other_unknown",
        "interaction_id",
        "output_hash_without_file",
        "text_kind",
        "no_finish",
        "no_elapsed",
        "live_worker",
        "wrong_cause",
        "not_acknowledged",
        "partial_output",
        "changed_request",
    ],
)
def test_unknown_video_replacement_rejects_mismatched_or_recoverable_evidence(tmp_path, changed):
    base = tmp_path / "videos/G-131/00003/seed-101"
    reviewed_unknown_video_grant(tmp_path, base, changed)
    attempt, error = next_attempt(
        StateCache(tmp_path), base, 3, policy=operational_policy(tmp_path)
    )
    assert attempt is None and "Reviewed unknown replacement blocked" in error
    assert not (base / "attempt-02").exists()


def test_unknown_video_without_reviewed_grant_never_automatically_replays(tmp_path):
    base = tmp_path / "videos/G-131/00003/seed-101"
    reviewed_unknown_video_grant(tmp_path, base)
    (base / "attempt-01/reviewed-unknown-grant.json").unlink()
    attempt, error = next_attempt(
        StateCache(tmp_path), base, 3, policy=operational_policy(tmp_path)
    )
    assert attempt is None and error == "IncompleteRead(0 bytes read)"
    assert not (base / "attempt-02").exists()


def test_manual_veto_watch_invalidates_only_candidate_and_comparison_on_add_change_remove(tmp_path):
    root = tmp_path
    cache = StateCache(root)
    watch = ManualVetoWatch(root)
    assert watch.refresh(cache) == []
    parent = root / "specialist-reviews/G-131/00002"
    candidate, comparison = parent / "seed-202", parent / "comparison"
    untouched = [
        parent / "source",
        parent / "inventory-seed-202",
        parent / "seed-303",
        root / "videos/G-131/00002/seed-202",
        root / "images/G-131/00002",
    ]
    veto = root / "manual-review-vetoes/G-131/00002/seed-202" / ("a" * 64 + ".json")
    proof = root / "preflight/manual-proof.json"
    proof.parent.mkdir(parents=True)
    proof.write_text('{"observation":"wrong sizes"}')
    write_json(
        veto,
        {
            "evidence": [
                {
                    "path": "preflight/manual-proof.json",
                    "sha256": hashlib.sha256(proof.read_bytes()).hexdigest(),
                }
            ]
        },
    )
    for action in ["add", "change", "remove"]:
        for base in [candidate, comparison, *untouched]:
            cache.entries[base] = ["cached"]
        blocks = {
            candidate: "local failure",
            comparison: "local failure",
            untouched[0]: "unrelated",
        }
        if action == "change":
            write_json(veto, {"evidence": [], "changed": True})
        if action == "remove":
            veto.unlink()
        assert watch.refresh(cache, blocks) == [{"family": "G-131", "sample": "00002", "seed": 202}]
        assert candidate not in cache.entries and comparison not in cache.entries
        assert all(cache.entries[base] == ["cached"] for base in untouched)
        assert (
            candidate not in blocks
            and comparison not in blocks
            and blocks[untouched[0]] == "unrelated"
        )
        assert watch.refresh(cache) == []


def test_manual_proof_byte_tamper_is_detected_even_with_same_stat_metadata(tmp_path):
    import os

    cache = StateCache(tmp_path)
    watch = ManualVetoWatch(tmp_path)
    proof = tmp_path / "proof.json"
    proof.write_text("first")
    veto = tmp_path / "manual-review-vetoes/G-131/00002/seed-202" / ("b" * 64 + ".json")
    write_json(
        veto,
        {
            "evidence": [
                {"path": "proof.json", "sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}
            ]
        },
    )
    assert watch.refresh(cache)
    stat = proof.stat()
    proof.write_text("other")
    os.utime(proof, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    candidate = tmp_path / "specialist-reviews/G-131/00002/seed-202"
    cache.entries[candidate] = ["previous acceptance"]
    assert watch.refresh(cache) and candidate not in cache.entries
    proof.unlink()
    assert watch.refresh(cache)


@pytest.mark.parametrize("malformed", [[], {"evidence": None}, {"evidence": [None]}])
def test_malformed_manual_veto_invalidates_for_local_validation(tmp_path, malformed):
    cache = StateCache(tmp_path)
    watch = ManualVetoWatch(tmp_path)
    candidate = tmp_path / "specialist-reviews/G-131/00002/seed-202"
    cache.entries[candidate] = ["prior acceptance"]
    veto = tmp_path / "manual-review-vetoes/G-131/00002/seed-202" / ("b" * 64 + ".json")
    write_json(veto, malformed)
    assert watch.refresh(cache) == [{"family": "G-131", "sample": "00002", "seed": 202}]
    assert candidate not in cache.entries
    assert "unreadable_evidence" in watch.previous[veto]


@pytest.mark.parametrize("stage", ["candidate", "comparison"])
def test_invalid_manual_proof_blocks_local_evidence_repair_without_google_rereview(
    tmp_path, monkeypatch, stage
):
    from scripts.natural_omni import selection_review
    from scripts.natural_omni.manual_veto import ManualVetoError

    base = (
        tmp_path
        / "specialist-reviews/G-131/00002"
        / ("seed-202" if stage == "candidate" else "comparison")
    )
    directory = base / "attempt-01"
    write_json(directory / "response.json", {"status": "completed", "kind": "text"})
    (directory / "raw.txt").write_text("original provider judgment")
    write_json(directory / "review.json", {})

    def invalid(*args, **kwargs):
        raise ManualVetoError("Pinned frame proof changed")

    if stage == "candidate":
        monkeypatch.setattr(selection_review, "latest_review", invalid)
    else:
        monkeypatch.setattr(selection_review, "latest_review", lambda *args, **kwargs: directory)
        monkeypatch.setattr(selection_review, "current_selection", invalid)
    cache = StateCache(tmp_path)
    assert cache.done(base, stage) is None
    attempt, error = next_attempt(cache, base, 3, policy=operational_policy(tmp_path))
    assert attempt is None and "Local manual proof requires repair" in error
    assert not (base / "attempt-02").exists()
    assert (directory / "raw.txt").read_text() == "original provider judgment"
    # A change to the sparse proof record invalidates the blocker and allows a
    # repaired, existing review to be used locally without any provider request.
    veto = tmp_path / "manual-review-vetoes/G-131/00002/seed-202" / ("c" * 64 + ".json")
    write_json(veto, {"evidence": []})
    ManualVetoWatch(tmp_path).refresh(cache)
    monkeypatch.setattr(selection_review, "latest_review", lambda *args, **kwargs: directory)
    monkeypatch.setattr(selection_review, "current_selection", lambda *args, **kwargs: {})
    assert cache.done(base, stage) == directory
    assert next_attempt(cache, base, 3) == (1, None)
