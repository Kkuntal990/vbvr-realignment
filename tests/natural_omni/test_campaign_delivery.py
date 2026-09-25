"""Final delivery preserves rejected samples while rejecting broken evidence and archives."""

import copy
import json
import subprocess
import zipfile

import pytest

from scripts.natural_omni import campaign_delivery as delivery


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def complete_scope():
    samples, entries = [], []
    for family in range(100):
        for number in range(5):
            item = {
                "family": f"G-{family}",
                "sample": f"{number:05d}",
                "source_sha256": "same-bytes-allowed",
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
    return {"samples": samples, "seeds": list(range(5))}, {
        "counts": dict(delivery.EXPECTED_COUNTS),
        "active_jobs": 0,
        "samples": entries,
    }


def request_fixture(tmp_path):
    directory = tmp_path / "videos/G-13/00000/seed-202/attempt-01"
    prompt = "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1] follow source"
    request = {
        "model": "google-video",
        "input": [
            {
                "type": "user_input",
                "content": [
                    {"type": "video", "sha256": "source-sha", "bytes": 100},
                    {"type": "image", "sha256": "reference-sha", "bytes": 200},
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "generation_config": {"video_config": {"task": "edit"}, "seed": 202},
        "response_format": {"type": "video", "resolution": "720p"},
    }
    put(directory / "request.json", request)
    put(directory / "response.json", {"status": "completed", "request_sha256": "request-sha"})
    (directory / "prompt.txt").write_text(prompt)
    return directory, request


def test_exact_counts_and_each_original_id_are_required_but_byte_duplicates_remain():
    manifest, state = complete_scope()
    assert len(delivery.validate_coverage(manifest, state)) == 500
    state["samples"][0]["candidates"][0]["inventory"] = None
    with pytest.raises(ValueError, match="independent inventory"):
        delivery.validate_coverage(manifest, state)
    manifest, state = complete_scope()
    manifest["samples"][1]["sample"] = "00000"
    with pytest.raises(ValueError, match="five original IDs"):
        delivery.validate_coverage(manifest, state)
    manifest, state = complete_scope()
    state["counts"]["videos"] = 2499
    with pytest.raises(ValueError, match="incomplete"):
        delivery.validate_coverage(manifest, state)


def test_video_request_roles_and_frozen_inputs_are_checked(tmp_path):
    directory, request = request_fixture(tmp_path)
    cache = delivery.EvidenceCache(tmp_path)
    assert (
        delivery.check_video_request(
            cache, directory, {"video_model": "google-video"}, 202, "source-sha", "reference-sha"
        )
        == request
    )
    request["input"][0]["content"][0]["sha256"] = "different-source"
    put(directory / "request.json", request)
    with pytest.raises(ValueError, match="input hash mismatch"):
        delivery.check_video_request(
            cache, directory, {"video_model": "google-video"}, 202, "source-sha", "reference-sha"
        )


def test_seed_change_is_allowed_but_a_different_event_prompt_is_not(tmp_path):
    _, first = request_fixture(tmp_path)
    second = copy.deepcopy(first)
    second["generation_config"]["seed"] = 505
    assert delivery.request_fingerprint(first) == delivery.request_fingerprint(second)
    second["input"][0]["content"][2]["text"] += " different final state"
    assert delivery.request_fingerprint(first) != delivery.request_fingerprint(second)
    second = copy.deepcopy(first)
    second["input"][0]["content"][1].update(sha256="next-seed-final-frame", bytes=300)
    assert delivery.request_fingerprint(
        first, variable_reference=True
    ) == delivery.request_fingerprint(second, variable_reference=True)


def test_checksum_cache_detects_replaced_evidence(tmp_path):
    path = tmp_path / "evidence.txt"
    path.write_text("original")
    cache = delivery.EvidenceCache(tmp_path)
    before = cache.sha(path)
    path.write_text("modified")
    assert cache.sha(path) != before
    with pytest.raises(ValueError, match="checksum mismatch"):
        cache.pin("evidence.txt", before)


def test_full_decode_hashes_each_frame_and_rejects_truncation(tmp_path):
    video = tmp_path / "video.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=32x32:r=4:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(video),
        ],
        check=True,
    )
    decoded = delivery.full_decode(video, delivery.file_hash(video))
    assert decoded["decode_passed"] and decoded["decoded_frames"] == 4
    assert len(decoded["frame_hashes"]) == 4
    video.write_bytes(video.read_bytes()[:100])
    with pytest.raises(ValueError, match="Full decode failed"):
        delivery.full_decode(video, delivery.file_hash(video))


def test_segment_frame_comparison_detects_a_dropped_or_reordered_frame():
    stream = {"width": 32, "height": 32, "fps": 4, "codec": "h264"}
    data = {
        "a": {"stream": stream, "frame_hashes": ["f1", "f2"]},
        "b": {"stream": stream, "frame_hashes": ["f3", "f4"]},
        "all": {"stream": stream, "frame_hashes": ["f1", "f2", "f3", "f4"]},
    }
    candidate = {"video": "all", "segments": [{"path": "a"}, {"path": "b"}]}
    delivery.check_assembly_frames(candidate, data)
    data["all"]["frame_hashes"] = ["f1", "f3", "f4"]
    with pytest.raises(ValueError, match="exactly the generated segment frames"):
        delivery.check_assembly_frames(candidate, data)


def test_atomic_zip_preserves_existing_archive_when_artifact_hash_is_wrong(tmp_path):
    source = tmp_path / "video.mp4"
    source.write_bytes(b"real bytes")
    archive = tmp_path / "selected-500.zip"
    archive.write_bytes(b"previous archive")
    with pytest.raises(ValueError, match="changed during archive"):
        delivery.atomic_archive(archive, [(source, "G-13/00000.mp4", "wrong-hash")], {})
    assert archive.read_bytes() == b"previous archive"
    result = delivery.atomic_archive(
        archive,
        [(source, "G-13/00000.mp4", delivery.file_hash(source))],
        {"acceptance-manifest.json": b'{"quality_certified":false}'},
    )
    assert result["zip_crc_passed"]
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.read("G-13/00000.mp4") == b"real bytes"
    with pytest.raises(ValueError, match="unsafe archive"):
        delivery.atomic_archive(
            archive, [(source, "../escape.mp4", delivery.file_hash(source))], {}
        )


def test_rejected_best_available_is_retained_in_acceptance_manifest():
    best = {
        "seed": 202,
        "video": "raw.mp4",
        "video_sha256": "sha",
        "critical_failures": ["Wrong route"],
    }
    result = delivery.acceptance_manifest(
        {
            "review_publication_identity": {"fixture": True},
            "samples": [
                {
                    "family": "G-13",
                    "sample": "00000",
                    "best_available": best,
                    "accepted_best": None,
                    "all_failed_acceptance": True,
                    "source_sha256": "source",
                    "domain_id": "fresh",
                    "reference_sha256": "reference",
                    "selection": "selection.json",
                    "selection_sha256": "selection-sha",
                }
            ],
        }
    )
    assert result["source_count"] == 1 and result["accepted_best_count"] == 0
    assert result["samples"][0]["archive_path"] == "G-13/00000.mp4"
    assert result["samples"][0]["all_five_failed_acceptance"]
    assert not result["quality_certified"]


def test_provider_usage_counts_failed_attempts_without_calling_reservations_spend(tmp_path):
    first, request = request_fixture(tmp_path)
    put(
        first / "response.json",
        {
            "status": "completed",
            "model": "google-video",
            "kind": "video",
            "usage": {
                "total_input_tokens": 10,
                "total_output_tokens": 30,
                "output_tokens_by_modality": [{"modality": "video", "tokens": 30}],
            },
        },
    )
    other = first.parent / "attempt-02"
    put(other / "request.json", request)
    put(
        other / "response.json",
        {
            "status": "request_failed_or_unknown",
            "model": "google-video",
            "kind": "video",
            "error": "Google HTTP 503: unavailable",
        },
    )
    put(tmp_path / "ledger.json", [{"reserved_usd": 2}, {"reserved_usd": 2}])
    audit = delivery.provider_usage_audit(tmp_path, delivery.EvidenceCache(tmp_path))
    assert audit["recorded_request_attempts"] == 2
    assert audit["retained_failed_or_unknown_requests"] == 1
    assert audit["internal_reserved_usd"] == 4 and audit["actual_invoice_usd"] is None
    assert (
        audit["by_model_and_kind"][0]["provider_usage_scalar_totals"]["total_output_tokens"] == 30
    )


def test_minimal_final_verification_fixture_exercises_frozen_inputs_reviews_and_real_decode(
    tmp_path, monkeypatch
):
    """Production's 500-ID gate is tested separately; this fixture isolates per-source wiring."""
    from PIL import Image

    family, number, seeds = "G-13", "00000", [101, 202, 303, 404, 505]
    base = tmp_path / "inputs" / family / number
    base.mkdir(parents=True)
    video = base / "padded.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=32x32:r=4:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(video),
        ],
        check=True,
    )
    Image.new("RGB", (32, 32), "blue").save(base / "first.png")
    (base / "first-padded.png").write_bytes((base / "first.png").read_bytes())
    source = tmp_path / "source/split/task/00000"
    source.mkdir(parents=True)
    (source / "ground_truth.mp4").write_bytes(video.read_bytes())
    (source / "prompt.txt").write_text("Source task")
    image = tmp_path / "images/G-13/00000/attempt-01"
    image.mkdir(parents=True)
    Image.new("RGB", (32, 32), "green").save(image / "raw.jpg")
    Image.new("RGB", (32, 32), "green").save(image / "reference.png")
    reference = str((image / "reference.png").relative_to(tmp_path))
    first_sha, source_sha, ref_sha = map(
        delivery.file_hash, [base / "first.png", video, image / "reference.png"]
    )
    put(tmp_path / "domain-catalog.json", {"frozen": True})
    domain_sha = delivery.file_hash(tmp_path / "domain-catalog.json")
    plan = {
        "image_instruction": "Natural first frame",
        "video_instruction": "Follow exact route",
        "final_state": "Arrive right",
    }
    plan_path = "plans/G-13/00000/attempt-01/raw.txt"
    put(tmp_path / plan_path, plan)
    plan_sha = delivery.file_hash(tmp_path / plan_path)
    (image / "prompt.txt").write_text(plan["image_instruction"])
    put(image / "plan-used.json", plan)
    put(image / "input-policy.json", {"target": "inputs/G-13/00000/first.png", "sha256": first_sha})
    put(
        image / "request.json",
        {
            "model": "google-image",
            "response_format": {"type": "image"},
            "input": [
                {
                    "content": [
                        {"type": "image", "sha256": first_sha},
                        {"type": "text", "text": plan["image_instruction"]},
                    ]
                }
            ],
        },
    )
    put(
        image / "response.json",
        {
            "status": "completed",
            "kind": "image",
            "output_sha256": delivery.file_hash(image / "raw.jpg"),
        },
    )
    put(
        tmp_path / "selections/G-13/00000.json",
        {"image_attempt": str(image.relative_to(tmp_path)), "reference_sha256": ref_sha},
    )
    item = {
        "family": family,
        "sample": number,
        "task": "test_task",
        "source_prefix": "split/task/00000",
        "source_sha256": source_sha,
        "padded_sha256": source_sha,
        "native_first_sha256": first_sha,
        "first_sha256": first_sha,
        "source_prompt": "Source task",
        "natural_domain": {"domain_id": "fresh"},
        "box": {"canvas_width": 32, "canvas_height": 32},
        "video_edit_eligible": True,
        "stream": {"duration": 1, "frames": 4, "fps": 4},
    }
    manifest = {
        "samples": [item],
        "seeds": seeds,
        "domain_catalog_sha256": domain_sha,
        "video_model": "google-video",
        "image_model": "google-image",
    }
    put(tmp_path / "manifest.json", manifest)
    put(
        tmp_path / "source-checksums.json",
        [{"path": "split/task/00000/ground_truth.mp4", "sha256": source_sha}],
    )
    put(
        tmp_path / "preflight/domain-approval.json",
        {"approved": True, "domain_catalog_sha256": domain_sha},
    )
    put(
        tmp_path / "generation-specs/G-13/00000.json",
        {
            "family": family,
            "sample": number,
            "seeds": seeds,
            "domain_id": "fresh",
            "domain_catalog_sha256": domain_sha,
            "source_sha256": source_sha,
            "padded_sha256": source_sha,
            "reference": reference,
            "reference_sha256": ref_sha,
            "plan": plan_path,
            "plan_sha256": plan_sha,
            "same_reference_and_prompt_across_seeds": True,
        },
    )
    candidates, ranked, review_paths = [], [], {}
    for rank, seed in enumerate(seeds, 1):
        directory = tmp_path / f"videos/G-13/00000/seed-{seed}/attempt-01"
        directory.mkdir(parents=True)
        (directory / "raw.mp4").write_bytes(video.read_bytes())
        prompt = (
            "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1] "
            + plan["video_instruction"]
            + " "
            + plan["final_state"]
        )
        (directory / "prompt.txt").write_text(prompt)
        put(
            directory / "request.json",
            {
                "model": "google-video",
                "input": [
                    {
                        "content": [
                            {"type": "video", "sha256": source_sha},
                            {"type": "image", "sha256": ref_sha},
                            {"type": "text", "text": prompt},
                        ]
                    }
                ],
                "generation_config": {"video_config": {"task": "edit"}, "seed": seed},
                "response_format": {"type": "video"},
            },
        )
        put(
            directory / "response.json",
            {
                "status": "completed",
                "kind": "video",
                "request_sha256": "request",
                "output_sha256": source_sha,
            },
        )
        put(directory / "plan-provenance.json", {"path": plan_path, "sha256": plan_sha})
        put(directory / "plan-used.json", plan)
        put(directory / "qa/verification.json", {"sha256": source_sha, "decode_passed": True})
        entry = {"seed": seed, "video": str((directory / "raw.mp4").relative_to(tmp_path))}
        for stage, field in [("inventory", "inventory"), ("candidate", "review")]:
            path = tmp_path / f"specialist-reviews/G-13/00000/{stage}-{seed}/attempt-01"
            put(path / "review.json", {"fixture": True})
            entry[field] = str((path / "review.json").relative_to(tmp_path))
            review_paths[(stage, seed)] = path
        candidates.append(entry)
        ranked.append(
            {
                "rank": rank,
                "seed": seed,
                "video": entry["video"],
                "video_sha256": source_sha,
                "automated_acceptance": False,
                "critical_failures": ["Fixture rejected"],
            }
        )
    selection_path = "best-of-five/G-13/00000.json"
    selection = {
        "family": family,
        "sample": number,
        "source_sha256": source_sha,
        "reference_sha256": ref_sha,
        "ranking": ranked,
        "best_available": ranked[0],
        "accepted_best": None,
        "all_failed_acceptance": True,
        "comparison": "comparison.json",
        "comparison_sha256": "comparison",
    }
    policy = delivery.selection_review.annotation_geometry.policy_identity()["policy_sha256"]
    pins = {}
    for ranked_item in ranked:
        seed = ranked_item["seed"]
        path = review_paths[("candidate", seed)]
        measurement = path / "annotation-geometry.json"
        put(measurement, {"status": "abstain"})
        assessment = path / "assessment-with-annotation-geometry.json"
        technical = {"annotation_geometry": {"status": "abstain"}}
        manual = delivery.selection_review.manual_veto.evaluate(
            tmp_path, item, {"seed": seed, "video_sha256": source_sha}, ref_sha
        )
        technical["manual_veto"] = manual
        ranked_item["technical"] = technical
        put(
            assessment,
            {
                "measurement_artifact": str(measurement.relative_to(tmp_path)),
                "measurement_sha256": delivery.file_hash(measurement),
                "provider_review_preserved": True,
                "geometry_status": "abstain",
                "geometry_veto": False,
                "decision": {"automated_acceptance": False, "technical": technical},
                "inputs": delivery.selection_review.manual_veto.dependency_pins(manual),
            },
        )
        pins[str(seed)] = {
            "assessment": str(assessment.relative_to(tmp_path)),
            "assessment_sha256": delivery.file_hash(assessment),
            "measurement_sha256": delivery.file_hash(measurement),
        }
    selection["derived_measurements"] = {"policy_sha256": policy, "candidates": pins}
    put(tmp_path / selection_path, selection)
    entry = {
        "family": family,
        "sample": number,
        "reference": reference,
        "selection": selection_path,
        "candidates": candidates,
    }
    put(tmp_path / "campaign-state.json", {"samples": [entry]})
    put(
        tmp_path / "domain-usage-registry.json",
        {
            "catalog_sha256": domain_sha,
            "selected_domains": [
                {"domain_id": "fresh", "status": "selected_unused", "usage_events": []}
            ],
            "reserved_domains": [],
        },
    )
    monkeypatch.setattr(delivery, "validate_coverage", lambda *args: {(family, number): entry})
    monkeypatch.setattr(delivery.selection_review, "current_selection", lambda *args: selection)
    monkeypatch.setattr(
        delivery.selection_review,
        "latest_review",
        lambda root, family, number, stage, seed: review_paths[(stage, seed)],
    )
    verified = delivery.verify(tmp_path, workers=2)
    assert verified["status"] == "verified" and verified["accepted_best_count"] == 0
    assert len(verified["samples"][0]["candidates"]) == 5
    assert all(
        c["full_decode"]["decoded_frames"] == 4 for c in verified["samples"][0]["candidates"]
    )
    assert verified["duplicates"]["unique_reported_output_hashes"] == 1
    assert verified["provider_usage"]["domain_registry_reconciliation"]["domains_used"] == 1


def test_superseded_video_cannot_fill_current_candidate_slot(tmp_path, monkeypatch):
    root = tmp_path / "run"
    put(root / "manifest.json", {})
    put(root / "campaign-state.json", {})
    directory = "videos/G-131/00003/seed-202/attempt-01"
    put(root / directory / "superseded.json", {"current_candidate": False})
    monkeypatch.setattr(
        delivery,
        "validate_coverage",
        lambda *_: {("G-131", "00003"): {"candidates": [{"video": directory + "/raw.mp4"}]}},
    )
    with pytest.raises(ValueError, match="Superseded output"):
        delivery._verify_locked(root, 1)


def test_final_delivery_pins_derived_veto_and_preserves_raw_review(tmp_path, monkeypatch):
    directory = tmp_path / "specialist-reviews/G-131/00003/seed-303-candidate/attempt-01"
    raw = directory / "review.json"
    put(raw, {"assessment": {"provider_claim": "retained"}})
    original = raw.read_bytes()
    measurement = directory / "annotation-geometry.json"
    put(measurement, {"status": "fail", "issues": ["Answer ring too small"]})
    cache = delivery.EvidenceCache(tmp_path)
    policy = delivery.selection_review.annotation_geometry.policy_identity()["policy_sha256"]
    technical = {"annotation_geometry": {"status": "fail", "policy_sha256": policy}}
    manual = delivery.selection_review.manual_veto.evaluate(
        tmp_path,
        {"family": "G-131", "sample": "00003"},
        {"seed": 303, "video_sha256": "a" * 64},
        "b" * 64,
    )
    technical["manual_veto"] = manual
    effective = {"automated_acceptance": False, "technical": technical}
    assessment = directory / "assessment-with-annotation-geometry.json"
    value = {
        "measurement_artifact": str(measurement.relative_to(tmp_path)),
        "measurement_sha256": cache.sha(measurement),
        "decision": effective,
        "provider_review_preserved": True,
        "geometry_status": "fail",
        "geometry_veto": True,
        "inputs": delivery.selection_review.manual_veto.dependency_pins(manual),
    }
    put(assessment, value)
    pin = {
        "assessment": str(assessment.relative_to(tmp_path)),
        "assessment_sha256": cache.sha(assessment),
        "measurement_sha256": cache.sha(measurement),
    }
    selection = {"derived_measurements": {"policy_sha256": policy, "candidates": {"303": pin}}}
    monkeypatch.setattr(
        delivery.selection_review, "effective_candidate_decision", lambda *_: effective
    )
    ranked = {"automated_acceptance": False, "technical": technical}
    result = delivery.check_effective_review(
        cache, "G-131", "00003", 303, directory, selection, ranked
    )
    assert result["geometry_veto"] is True and result["effective_automated_acceptance"] is False
    ranked["automated_acceptance"] = True
    with pytest.raises(ValueError, match="ignores the effective"):
        delivery.check_effective_review(cache, "G-131", "00003", 303, directory, selection, ranked)
    ranked["automated_acceptance"] = False
    measurement.write_text('{"tampered":true}')
    with pytest.raises(ValueError, match="checksum mismatch"):
        delivery.check_effective_review(cache, "G-131", "00003", 303, directory, selection, ranked)
    assert raw.read_bytes() == original


def test_delivery_pins_manual_proofs_and_cannot_promote_an_applied_rejection(tmp_path, monkeypatch):
    directory = tmp_path / "specialist-reviews/G-131/00000/candidate-303/attempt-01"
    put(directory / "review.json", {"assessment": "Retained provider acceptance"})
    original = (directory / "review.json").read_bytes()
    proof = tmp_path / "preflight/manual-proof.json"
    put(proof, {"observed": "Objects doubled in size"})
    veto = tmp_path / "manual-review-vetoes/G-131/00000/seed-303" / ("a" * 64 + ".json")
    put(veto, {"disposition": "reject", "fixture": True})
    manual = {
        "status": "applied",
        "veto_file": str(veto.relative_to(tmp_path)),
        "veto_sha256": delivery.file_hash(veto),
        "evidence": [
            {"path": str(proof.relative_to(tmp_path)), "sha256": delivery.file_hash(proof)}
        ],
        "issues": [{"severity": "critical", "observation": "Objects doubled in size"}],
    }
    effective = {"automated_acceptance": False, "technical": {"manual_veto": manual}}
    measured = directory / "annotation-geometry.json"
    put(measured, {"status": "abstain"})
    assessed = directory / "assessment-with-annotation-geometry.json"
    value = {
        "measurement_artifact": str(measured.relative_to(tmp_path)),
        "measurement_sha256": delivery.file_hash(measured),
        "decision": effective,
        "provider_review_preserved": True,
        "geometry_status": "abstain",
        "geometry_veto": False,
        "inputs": delivery.selection_review.manual_veto.dependency_pins(manual),
    }
    put(assessed, value)
    pin = {
        "assessment": str(assessed.relative_to(tmp_path)),
        "assessment_sha256": delivery.file_hash(assessed),
        "measurement_sha256": delivery.file_hash(measured),
    }
    selection = {
        "derived_measurements": {
            "policy_sha256": delivery.selection_review.annotation_geometry.policy_identity()[
                "policy_sha256"
            ],
            "candidates": {"303": pin},
        }
    }
    ranked = {"automated_acceptance": False, "technical": effective["technical"]}
    monkeypatch.setattr(
        delivery.selection_review, "effective_candidate_decision", lambda *_: effective
    )
    cache = delivery.EvidenceCache(tmp_path)
    result = delivery.check_effective_review(
        cache, "G-131", "00000", 303, directory, selection, ranked
    )
    assert result["manual_veto"]["status"] == "applied"
    assert proof.resolve() in cache.hashes and veto.resolve() in cache.hashes
    effective["automated_acceptance"] = ranked["automated_acceptance"] = True
    put(assessed, value)
    pin["assessment_sha256"] = delivery.file_hash(assessed)
    with pytest.raises(ValueError, match="cannot positively certify"):
        delivery.check_effective_review(cache, "G-131", "00000", 303, directory, selection, ranked)
    effective["automated_acceptance"] = ranked["automated_acceptance"] = False
    put(assessed, value)
    pin["assessment_sha256"] = delivery.file_hash(assessed)
    proof.write_text('{"tampered":true}')
    with pytest.raises(ValueError, match="checksum mismatch"):
        delivery.check_effective_review(cache, "G-131", "00000", 303, directory, selection, ranked)
    assert (directory / "review.json").read_bytes() == original
