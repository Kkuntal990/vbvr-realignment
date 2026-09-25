"""Gallery publication and usage evidence must not promote failed or stale candidates."""

import json
from pathlib import Path

import pytest

from scripts.natural_omni import campaign_report as report

SEEDS = [101, 202, 303, 404, 505]


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def campaign(tmp_path, families=("G-13",)):
    root = tmp_path / "run"
    items, records = [], []
    for family in families:
        item = {
            "family": family,
            "sample": "00000",
            "task": family + "_task",
            "source_prefix": "split/" + family + "/00000",
            "source_sha256": "a" * 64,
            "natural_domain": {
                "domain_id": family + "-fresh",
                "title": "Fresh <scene>",
                "scene": "Real room",
            },
        }
        entry = {
            "family": family,
            "sample": "00000",
            "task": item["task"],
            "domain_id": item["natural_domain"]["domain_id"],
            "reference": f"images/{family}/00000/attempt-01/reference.png",
            "selection": None,
            "candidates": [
                {
                    "seed": seed,
                    "video": f"videos/{family}/00000/seed-{seed}/attempt-01/raw.mp4",
                    "review": None,
                }
                for seed in SEEDS
            ],
        }
        items.append(item)
        records.append(entry)
    manifest = {
        "run_id": "test-run",
        "samples": items,
        "seeds": SEEDS,
        "domain_catalog_sha256": "catalog-hash",
    }
    state = {"updated_unix": 1, "counts": {}, "samples": records}
    put(root / "manifest.json", manifest)
    put(root / "campaign-state.json", state)
    registry = tmp_path / "registry.json"
    put(
        registry,
        {
            "catalog_sha256": "catalog-hash",
            "selected_domains": [
                {
                    "domain_id": item["natural_domain"]["domain_id"],
                    "status": "selected_unused",
                    "usage_events": [],
                }
                for item in items
            ],
            "reserved_domains": [],
        },
    )
    return root, state, registry


def select(root, entry, accepted=False):
    ranked = [
        {
            "rank": i + 1,
            "seed": c["seed"],
            "video": c["video"],
            "video_sha256": "d" * 64,
            "automated_acceptance": accepted and i == 0,
            "critical_failures": [] if accepted else ["Wrong route"],
            "critical_uncertainties": [],
            "fidelity_score": 1,
            "realism_score": 4,
        }
        for i, c in enumerate(entry["candidates"])
    ]
    value = {
        "family": entry["family"],
        "sample": entry["sample"],
        "ranking": ranked,
        "best_available": ranked[0],
        "accepted_best": ranked[0] if accepted else None,
        "all_failed_acceptance": not accepted,
    }
    policy = report.derived_policy()
    pins = {}
    item = next(
        s for s in report.read(root / "manifest.json")["samples"] if s["family"] == entry["family"]
    )
    for candidate, ranked_item in zip(entry["candidates"], ranked):
        directory = (
            root
            / f"specialist-reviews/{entry['family']}/{entry['sample']}"
            / f"seed-{candidate['seed']}-candidate/attempt-01"
        )
        review_path = directory / "review.json"
        candidate["review"] = str(review_path.relative_to(root))
        put(
            review_path,
            {
                "evidence": {
                    "source_sha256": item.get("padded_sha256"),
                    "source_prompt_sha256": report.digest(item.get("source_prompt")),
                    "candidate_sha256": {str(candidate["seed"]): "d" * 64},
                    "reference_sha256": "b" * 64,
                }
            },
        )
        put(
            root / Path(candidate["video"]).parent / "response.json",
            {"status": "completed", "output_sha256": "d" * 64},
        )
        inputs = {
            **policy,
            "provider_review_sha256": report.file_hash(review_path),
            "candidate_sha256": "d" * 64,
            "source_native_sha256": item["source_sha256"],
            "source_actual_sha256": item["source_sha256"],
            "active_box": item.get("box"),
            "supplement_sha256": None,
        }
        manual = report.gallery_manual_veto(
            root, item, candidate["seed"], "d" * 64, "b" * 64, policy, {}
        )
        inputs.update(manual.pop("pins"))
        measurement = directory / "annotation-geometry.json"
        put(measurement, {"inputs": inputs, "status": "abstain"})
        measurement_sha = report.file_hash(measurement)
        assessment = directory / "assessment-with-annotation-geometry.json"
        put(
            assessment,
            {
                "inputs": inputs,
                "measurement_artifact": str(measurement.relative_to(root)),
                "measurement_sha256": measurement_sha,
                "geometry_status": "abstain",
                "geometry_veto": False,
                "provider_review_preserved": True,
                "decision": {
                    "automated_acceptance": ranked_item["automated_acceptance"],
                    "technical": {
                        "manual_veto": manual,
                        "annotation_geometry": {
                            "measurement_sha256": measurement_sha,
                            "policy_sha256": policy["policy_sha256"],
                        },
                    },
                },
            },
        )
        pins[str(candidate["seed"])] = {
            "assessment": str(assessment.relative_to(root)),
            "assessment_sha256": report.file_hash(assessment),
            "measurement_sha256": measurement_sha,
        }
    value["derived_measurements"] = {"policy_sha256": policy["policy_sha256"], "candidates": pins}
    entry["selection"] = f"best-of-five/{entry['family']}/{entry['sample']}.json"
    put(root / entry["selection"], value)
    return value


def worker(root, *, stage="videos", outcome="completed", output=b"video", directory=None):
    directory = directory or (
        "videos/G-13/00000/seed-202/attempt-01"
        if stage == "videos"
        else "images/G-13/00000/attempt-01"
    )
    base = root / directory
    put(base / "request.json", {"model": "google-model", "input": [{"text": "exact prompt"}]})
    raw = base / ("raw.mp4" if stage == "videos" else "raw.jpg")
    if output is not None:
        raw.write_bytes(output)
    response = {
        "status": outcome,
        "request_sha256": "provider-request-hash",
        "started_at_utc": "2026-09-14T00:00:00Z",
    }
    if outcome == "completed":
        response["output_sha256"] = report.file_hash(raw)
    put(base / "response.json", response)
    row = {
        "family": "G-13",
        "sample": "00000",
        "seed": 202 if stage == "videos" else None,
        "attempt": 1,
        "stage": stage,
        "directory": directory,
        "exit_code": 0,
        "finished_unix": 1,
        "domain_id": "G-13-fresh",
    }
    with (root / "domain-use-events.jsonl").open("a") as output:
        output.write(json.dumps(row) + "\n")
    return row, base


def test_gallery_has_real_posters_all_five_seeds_and_first_sample_open(tmp_path):
    root, state, _ = campaign(tmp_path)
    state["samples"][0]["candidates"][0]["inventory"] = (
        "specialist-reviews/G-13/00000/seed-101-inventory/attempt-01/review.json"
    )
    put(root / "campaign-state.json", state)
    result = report.report(root)
    page = (root / "families/G-13.html").read_text()
    assert result["family_pages_written"] == 1
    assert '<details class="sample" id="sample-00000" open>' in page
    assert page.count('preload="none"') == 6
    assert 'poster="../videos/G-13/00000/seed-101/attempt-01/qa/first.png"' in page
    assert "Unanchored candidate inventory" in page
    assert "Fresh &lt;scene&gt;" in page
    assert "Open MP4" in page
    assert "autoplay" not in page


def test_all_five_failures_still_show_best_available_without_acceptance(tmp_path):
    root, state, _ = campaign(tmp_path)
    select(root, state["samples"][0])
    put(root / "campaign-state.json", state)
    report.report(root)
    page = (root / "families/G-13.html").read_text()
    assert "All five failed automated acceptance" in page
    assert "Best available: seed 101" in page
    assert "Passes automated review: seed" not in page
    state["samples"][0]["candidates"][0]["video"] = "videos/G-13/00000/seed-101/attempt-02/raw.mp4"
    put(root / "campaign-state.json", state)
    report.report(root)
    page = (root / "families/G-13.html").read_text()
    assert "Selection is stale or incomplete" in page
    assert "Best available: seed" not in page


@pytest.mark.parametrize(
    "problem", ["missing", "stale_policy", "tampered_measurement", "raw_only", "veto"]
)
def test_gallery_withholds_stale_derived_acceptance_without_decoding_or_rewriting(
    tmp_path, monkeypatch, problem
):
    root, state, _ = campaign(tmp_path)
    entry = state["samples"][0]
    selected = select(root, entry, accepted=True)
    put(root / "campaign-state.json", state)
    report.report(root)
    assert "Passes automated review: seed 101" in (root / "families/G-13.html").read_text()
    pin = selected["derived_measurements"]["candidates"]["101"]
    assessment = root / pin["assessment"]
    raw = root / entry["candidates"][0]["review"]
    raw_bytes = raw.read_bytes()
    if problem == "missing":
        assessment.unlink()
    elif problem == "tampered_measurement":
        (assessment.parent / "annotation-geometry.json").write_text('{"changed":true}')
    elif problem == "raw_only":
        selected.pop("derived_measurements")
        put(root / entry["selection"], selected)
    else:
        value = report.read(assessment)
        if problem == "stale_policy":
            value["inputs"]["policy_sha256"] = "old-policy"
        else:
            value["decision"]["automated_acceptance"] = False
            value["geometry_veto"] = True
            value["geometry_status"] = "fail"
        put(assessment, value)
        pin["assessment_sha256"] = report.file_hash(assessment)
        put(root / entry["selection"], selected)
    from scripts.natural_omni import annotation_geometry

    monkeypatch.setattr(
        annotation_geometry, "measure", lambda *_: pytest.fail("Publisher decoded media")
    )
    report.report(root)
    page = (root / "families/G-13.html").read_text()
    assert "Passes automated review: seed" not in page
    assert "Best available: seed" not in page
    assert "pending or stale" in page
    assert raw.read_bytes() == raw_bytes


def test_unchanged_families_are_not_rewritten_and_new_candidate_updates_one_page(tmp_path):
    root, state, _ = campaign(tmp_path, ("G-13", "O-53"))
    assert report.report(root)["family_pages_written"] == 2
    assert report.report(root)["family_pages_written"] == 0
    state["samples"][0]["candidates"][0]["review"] = "specialist-reviews/example.json"
    put(root / "campaign-state.json", state)
    assert report.report(root)["family_pages_written"] == 1


def test_usage_requires_hash_verified_completion_and_is_idempotent(tmp_path):
    root, _, registry = campaign(tmp_path)
    _, base = worker(root, stage="images")
    assert report.synchronize_usage(root, registry)["new_events"] == 2
    value = report.read(registry)["selected_domains"][0]
    assert value["status"] == "reference_generated"
    assert value["usage_counts"] == {"request_attempted": 1, "reference_generated": 1}
    generated = next(e for e in value["usage_events"] if e["status"] == "reference_generated")
    assert generated["artifact_sha256_or_null"] == report.file_hash(base / "raw.jpg")
    assert report.synchronize_usage(root, registry)["new_events"] == 0
    assert report.read(root / "manifest.json")["domain_catalog_sha256"] == "catalog-hash"


def test_unknown_outcome_later_completes_without_double_counting_request(tmp_path):
    root, _, registry = campaign(tmp_path)
    _, base = worker(root, outcome="request_failed_or_unknown", output=None)
    assert report.synchronize_usage(root, registry)["pending_workers"] == 1
    response = report.read(base / "response.json")
    (base / "raw.mp4").write_bytes(b"arrived later")
    response.update(status="completed", output_sha256=report.file_hash(base / "raw.mp4"))
    put(base / "response.json", response)
    assert report.synchronize_usage(root, registry)["pending_workers"] == 0
    value = report.read(registry)["selected_domains"][0]
    assert value["usage_counts"]["request_attempted"] == 1
    assert value["usage_counts"]["request_unknown"] == 1
    assert value["usage_counts"]["video_generated"] == 1


def test_wrong_artifact_hash_never_marks_video_generated(tmp_path):
    root, _, registry = campaign(tmp_path)
    _, base = worker(root)
    (base / "raw.mp4").write_bytes(b"tampered")
    result = report.synchronize_usage(root, registry)
    value = report.read(registry)["selected_domains"][0]
    assert result["pending_workers"] == 1
    assert value["status"] == "request_attempted"
    assert value["usage_counts"]["artifact_integrity_failed"] == 1
    assert "video_generated" not in value["usage_counts"]


def test_partial_journal_line_is_not_lost_and_known_http_failure_is_not_success(tmp_path):
    root, _, registry = campaign(tmp_path)
    row, base = worker(root, outcome="request_failed_or_unknown", output=None)
    response = report.read(base / "response.json")
    response["error"] = "Google HTTP 503: unavailable"
    put(base / "response.json", response)
    journal = root / "domain-use-events.jsonl"
    journal.write_text(json.dumps(row))
    assert report.synchronize_usage(root, registry)["new_events"] == 0
    with journal.open("a") as output:
        output.write("\n")
    result = report.synchronize_usage(root, registry)
    value = report.read(registry)["selected_domains"][0]
    assert result["pending_workers"] == 0
    assert value["usage_counts"] == {"request_attempted": 1, "request_failed": 1}


def test_unregistered_domain_and_path_escape_are_rejected(tmp_path):
    root, _, registry = campaign(tmp_path)
    row, _ = worker(root)
    row["domain_id"] = "new-unreviewed-theme"
    (root / "domain-use-events.jsonl").write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="unregistered"):
        report.synchronize_usage(root, registry)
    with pytest.raises(ValueError, match="escapes"):
        report.safe_path(root, "../outside.mp4")


def test_segment_requests_are_logged_without_inflating_full_video_count(tmp_path):
    root, _, registry = campaign(tmp_path)
    children = []
    for index in (1, 2):
        directory = f"segments/G-13/00000/seed-202/chunk-{index:02d}/attempt-01"
        _, child = worker(root, directory=directory)
        children.append({"path": str((child / "raw.mp4").relative_to(root))})
    aggregate = root / "videos/G-13/00000/seed-202/attempt-01"
    aggregate.mkdir(parents=True)
    (aggregate / "raw.mp4").write_bytes(b"assembled full video")
    put(
        aggregate / "response.json",
        {
            "status": "completed",
            "kind": "video",
            "provider_request": False,
            "assembly": "consecutive_segments",
            "output_sha256": report.file_hash(aggregate / "raw.mp4"),
        },
    )
    put(aggregate / "assembly.json", {"selected_outputs": children})
    row = {
        "family": "G-13",
        "sample": "00000",
        "seed": 202,
        "attempt": 1,
        "stage": "videos",
        "directory": str(aggregate.relative_to(root)),
        "exit_code": 0,
        "finished_unix": 1,
        "domain_id": "G-13-fresh",
    }
    (root / "domain-use-events.jsonl").write_text(json.dumps(row) + "\n")
    report.synchronize_usage(root, registry)
    counts = report.read(registry)["selected_domains"][0]["usage_counts"]
    assert counts == {"request_attempted": 2, "video_generated": 1, "video_segment_generated": 2}


def test_watch_retries_publisher_errors_without_touching_generation(tmp_path, monkeypatch):
    root, _, registry = campaign(tmp_path)
    outcomes = iter(
        [
            {"status": "error", "error": "temporary publisher failure"},
            {"status": "completed", "result": {"gallery": {"status": "reported"}}},
        ]
    )
    monkeypatch.setattr(report, "_bounded_publish", lambda *args: next(outcomes))
    assert report.watch(root, registry, interval=0.001, tick_timeout=1, max_ticks=2)["ticks"] == 2
    assert report.read(root / "publisher-status.json")["status"] == "completed"
    assert "temporary publisher failure" in (root / "publication-errors.jsonl").read_text()
    assert not (root / "controller-events.jsonl").exists()


def test_usage_processes_large_journals_in_bounded_batches(tmp_path):
    root, _, registry = campaign(tmp_path)
    for attempt in range(1, 4):
        worker(root, directory=f"videos/G-13/00000/seed-202/attempt-{attempt:02d}")
    report.synchronize_usage(root, registry, max_rows=1)
    assert report.read(registry)["selected_domains"][0]["usage_counts"]["video_generated"] == 1
    report.synchronize_usage(root, registry, max_rows=1)
    assert report.read(registry)["selected_domains"][0]["usage_counts"]["video_generated"] == 2


def test_final_usage_scan_recovers_a_completed_artifact_missing_from_controller_journal(tmp_path):
    root, _, registry = campaign(tmp_path)
    worker(root)
    (root / "domain-use-events.jsonl").unlink()
    result = report.reconcile_usage(root, registry)
    assert result["discovered_attempt_directories"] == 1
    assert report.read(registry)["selected_domains"][0]["usage_counts"]["video_generated"] == 1
    assert report.reconcile_usage(root, registry)["new_events"] == 0


def test_identical_outputs_are_reported_without_collapsing_source_ids_or_seeds():
    sources = [
        {"family": "G-13", "sample": "00000", "source_sha256": "same"},
        {"family": "G-13", "sample": "00001", "source_sha256": "same"},
    ]
    outputs = [
        {"family": "G-13", "sample": number, "seed": seed, "sha256": "identical-video"}
        for number, seed in [("00000", 101), ("00000", 202), ("00001", 101)]
    ]
    result = report.duplicate_groups(sources, outputs)
    assert result["current_outputs_with_reported_hash"] == 3
    assert result["unique_reported_output_hashes"] == 1
    assert len(result["within_source_output_groups"]) == 1
    assert len(result["across_source_output_groups"]) == 1
    assert len(result["original_source_groups"][0]["members"]) == 2


def test_gallery_index_exposes_terminal_delivery_failure_and_actual_log(tmp_path):
    root, _, _ = campaign(tmp_path)
    put(
        root / "delivery/finisher-status.json",
        {
            "status": "failed",
            "error": "Candidate checksum changed before packaging",
            "log": "delivery/package-attempt-001.log",
        },
    )
    report.report(root)
    page = (root / "index.html").read_text()
    assert "Final delivery failed" in page
    assert "Candidate checksum changed before packaging" in page
    assert 'href="delivery/package-attempt-001.log"' in page
    assert "Download 500" not in page


def veto_fixture(root, family="G-13", seed=101):
    proof = root / "preflight/manual-proof.json"
    put(proof, {"observed": "Task objects doubled in size and top row shifted down"})
    path = root / f"manual-review-vetoes/{family}/00000/seed-{seed}" / ("d" * 64 + ".json")
    value = {
        "version": "manual-candidate-veto-v1",
        "disposition": "reject",
        "family": family,
        "sample": "00000",
        "seed": seed,
        "source_native_sha256": "a" * 64,
        "reference_sha256": "b" * 64,
        "video_sha256": "d" * 64,
        "reviewer": "fixture specialist",
        "observed_at_utc": "2026-09-15T00:00:00Z",
        "issues": [
            {
                "severity": "critical",
                "start_s": 0,
                "end_s": 2,
                "observation": "Task objects doubled in size and top row shifted down",
            }
        ],
        "evidence": [{"path": str(proof.relative_to(root)), "sha256": report.file_hash(proof)}],
    }
    put(path, value)
    return path, proof, value


def test_new_manual_rejection_invalidates_cached_acceptance_then_displays_pinned_veto(
    tmp_path, monkeypatch
):
    root, state, _ = campaign(tmp_path, families=("G-13", "G-14"))
    entry = state["samples"][0]
    selected = select(root, entry, accepted=True)
    put(root / "campaign-state.json", state)
    report.report(root)
    assert "Passes automated review: seed 101" in (root / "families/G-13.html").read_text()
    raw = root / entry["candidates"][0]["review"]
    original = raw.read_bytes()
    prior_selection = (root / entry["selection"]).read_bytes()
    path, proof, _ = veto_fixture(root)
    real_hash = report.file_hash

    def no_media_hash(target):
        assert target.suffix != ".mp4", "Publication read full media for a manual veto"
        return real_hash(target)

    monkeypatch.setattr(report, "file_hash", no_media_hash)
    result = report.report(root)
    assert result["family_pages_written"] == 1
    page = (root / "families/G-13.html").read_text()
    assert "Passes automated review: seed" not in page and "pending or stale" in page
    assert (
        raw.read_bytes() == original and (root / entry["selection"]).read_bytes() == prior_selection
    )
    item = report.read(root / "manifest.json")["samples"][0]
    manual = report.gallery_manual_veto(
        root, item, 101, "d" * 64, "b" * 64, report.derived_policy(), report.manual_veto_index(root)
    )
    assessed_path = raw.parent / "assessment-with-annotation-geometry.json"
    measured_path = raw.parent / "annotation-geometry.json"
    assessed, measured = report.read(assessed_path), report.read(measured_path)
    assessed["inputs"].update(manual.pop("pins"))
    measured["inputs"] = assessed["inputs"]
    put(measured_path, measured)
    assessed["measurement_sha256"] = report.file_hash(measured_path)
    assessed["decision"]["technical"]["annotation_geometry"]["measurement_sha256"] = assessed[
        "measurement_sha256"
    ]
    assessed["decision"]["technical"]["manual_veto"] = manual
    assessed["decision"]["automated_acceptance"] = False
    put(assessed_path, assessed)
    selected["derived_measurements"]["candidates"]["101"].update(
        assessment_sha256=report.file_hash(assessed_path),
        measurement_sha256=assessed["measurement_sha256"],
    )
    selected["ranking"][0]["automated_acceptance"] = False
    selected.update(accepted_best=None, all_failed_acceptance=True)
    put(root / entry["selection"], selected)
    report.report(root)
    page = (root / "families/G-13.html").read_text()
    assert "Rejected by pinned manual evidence" in page
    assert str(path.relative_to(root)) in page and str(proof.relative_to(root)) in page
    assert "Passes automated review: seed" not in page
    assert "Best available: seed 101" in page and raw.read_bytes() == original
    proof.write_text('{"tampered":true}')
    report.report(root)
    assert "Best available: seed" not in (root / "families/G-13.html").read_text()


def test_manual_evidence_has_no_positive_certification_path_and_reference_changes_abstain(tmp_path):
    root, state, _ = campaign(tmp_path)
    select(root, state["samples"][0], accepted=True)
    path, _, value = veto_fixture(root)
    item = report.read(root / "manifest.json")["samples"][0]
    manual = report.gallery_manual_veto(
        root, item, 101, "d" * 64, "c" * 64, report.derived_policy(), report.manual_veto_index(root)
    )
    assert manual["status"] == "not_applicable" and manual["issues"] == []
    value["disposition"] = "accept"
    put(path, value)
    with pytest.raises(ValueError, match="not a rejection"):
        report.gallery_manual_veto(
            root,
            item,
            101,
            "d" * 64,
            "b" * 64,
            report.derived_policy(),
            report.manual_veto_index(root),
        )
